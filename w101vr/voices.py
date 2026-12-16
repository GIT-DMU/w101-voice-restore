"""Index of the 2018 voice recordings of one language, plus content-matched aliases."""
import json
import os

from . import wad

ALIASES_FILE = os.path.join(os.path.dirname(__file__), 'data', 'aliases.json')


def load_aliases():
    """New file name -> 2018 file name with the same English line (>= 95 % text match, see README).
    File names are identical across languages, so the list works for every language."""
    if not os.path.exists(ALIASES_FILE):
        return {}
    with open(ALIASES_FILE, encoding='utf-8') as f:
        return json.load(f)['aliases']


def _suffix(path):
    """'.../Locale_de-Sound_Dialogue_GEN-WorldData.wad' -> 'Sound_Dialogue_GEN-WorldData.wad'"""
    return os.path.basename(path).split('-', 1)[1]


class VoiceIndex:
    """name (e.g. 'Sound/Dialogue/Gamma_QST_01.mp3') -> (source WAD path, entry).

    A few names exist in more than one voice archive with different recordings; `same_archive` keeps the one
    from Locale_<lang>-<game archive name>, which is the one the old client played for that archive."""

    def __init__(self, voices_dir):
        self.by_name = {}
        self.same_archive = {}  # (voice archive suffix, name) -> (path, entry) for names with several sources
        for f in sorted(os.listdir(voices_dir)):
            if not f.endswith('.wad'):
                continue
            p = os.path.join(voices_dir, f)
            for e in wad.read_index(p)[0]:
                n = wad.norm(e['name'])
                if n.lower().endswith('.mp3'):  # only recordings, never the 2018 texts
                    if n in self.by_name:
                        first = self.by_name[n]
                        self.same_archive.setdefault((_suffix(first[0]), n), first)
                        self.same_archive[(_suffix(p), n)] = (p, e)
                    else:
                        self.by_name[n] = (p, e)
        self.direct = len(self.by_name)
        for new, old in load_aliases().items():
            if old in self.by_name:
                self.by_name.setdefault(new, self.by_name[old])
        # bump the leading number when the way recordings are chosen changes, so existing builds are redone
        self.version = f'2:{self.direct}:{len(self.by_name)}'

    def __contains__(self, name):
        return name in self.by_name

    def __len__(self):
        return len(self.by_name)

    def recording(self, name, archive=None):
        """(data, size, zsize, comp) of the recording for a file name, preferring the voice archive that
        belongs to the game archive `archive` (e.g. 'Sound_Dialogue_GEN-WorldData.wad')."""
        src, e = self.same_archive.get((archive, name)) or self.by_name[name]
        return wad.read_entry(src, e), e['size'], e['zs'], e['comp']
