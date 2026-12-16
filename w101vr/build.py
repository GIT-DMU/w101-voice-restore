"""Build patched copies of game WADs: original bytes untouched, 2018 recordings appended.

Only the index entries of replaced recordings change (offset, size, CRC). Every other entry keeps its
offset, so the game keeps streaming English lines that are not downloaded yet, exactly as before.
WADs that are streamed piece by piece have a .utd file (list of downloaded entries); fully downloaded
WADs have none - the patched copy mirrors that.
"""
import json
import os
import shutil

from . import wad


class Builder:
    def __init__(self, paths, voices):
        self.p = paths
        self.voices = voices

    def meta(self, name):
        f = os.path.join(self.p.built, name + '.json')
        if not os.path.exists(f):
            return None
        with open(f, encoding='utf-8') as fh:
            return json.load(fh)

    @staticmethod
    def ours(m):
        """All index hashes we ever produced for this WAD (current and earlier builds)."""
        return set(m.get('built_hashes', [])) | {m['built_hash']}

    def capture_original(self, name):
        """Keep the WAD currently in the game as 'original' unless it is one of our builds.
        Fully downloaded WADs are only taken if every entry is valid (launcher may still be writing)."""
        src = os.path.join(self.p.game, name)
        dst = os.path.join(self.p.backup, name)
        _, h = wad.read_index(src)
        m = self.meta(name)
        if m and h in self.ours(m):
            return False
        if os.path.exists(dst) and wad.read_index(dst)[1] == h:
            return False
        if not os.path.exists(src + '.utd') and not wad.is_complete(src):
            raise OSError(f'{name}: not fully downloaded yet')
        shutil.copy2(src, dst + '.tmp')
        os.replace(dst + '.tmp', dst)
        if os.path.exists(src + '.utd'):
            shutil.copy2(src + '.utd', dst + '.utd')
        elif os.path.exists(dst + '.utd'):
            os.remove(dst + '.utd')
        self.p.log(f'{name}: original saved')
        return True

    def build(self, name, capture=True):
        if capture:
            self.capture_original(name)
        orig = os.path.join(self.p.backup, name)
        entries, orig_hash = wad.read_index(orig)
        repl = [(e, self.voices.recording(wad.norm(e['name']), name)) for e in entries if wad.norm(e['name']) in self.voices]
        out = os.path.join(self.p.built, name)
        shutil.copyfile(orig, out + '.tmp')
        moved = wad.append_replace(out + '.tmp', repl)
        os.replace(out + '.tmp', out)
        if os.path.exists(orig + '.utd'):
            replaced_offsets = {old_off for old_off, _, _, _ in moved}
            recs = [r for r in wad.read_utd(orig + '.utd') if r[1] not in replaced_offsets]
            wad.write_utd(out + '.utd', recs + [(0, new, ln, crc) for _, new, ln, crc in moved])
        elif os.path.exists(out + '.utd'):
            os.remove(out + '.utd')
        prev = self.meta(name)
        history = sorted(self.ours(prev)) if prev else []
        with open(out + '.json', 'w', encoding='utf-8') as f:
            json.dump(dict(orig_hash=orig_hash, built_hash=wad.read_index(out)[1], built_hashes=history,
                           replaced=len(repl), entries=len(entries), voices=self.voices.version), f)
        self.p.log(f'{name}: {len(repl)} {self.p.lang} recordings added ({len(entries)} entries)')
        return True
