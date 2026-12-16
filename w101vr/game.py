"""Working with the live game folder: scan, install, restore, and the launcher-aware start.

Golden rule: never open a game file while the launcher or the game might write it. The game wants
exclusive access when patching and quits with "Unable to connect to Wizard101" if it cannot get it.
"""
import json
import os
import shutil
import subprocess
import time

from . import wad, window
from .build import Builder

QUIET = 10        # seconds without any write in the game folder (after the launcher is done) before we patch
SETTLE = 5        # per-file: seconds since its last change

# The launcher logs "Patch completed" once per package; only these lines mean the whole patch run is over.
LAUNCHER_DONE = ('Game patched successful',)


def running(*exe_names):
    out = subprocess.run(['tasklist', '/fo', 'csv', '/nh'], capture_output=True, text=True).stdout.lower()
    return [n for n in exe_names if n.lower() in out]


def touched(st):
    """Last change of a file incl. metadata/creation time - the launcher sometimes keeps old mtimes."""
    return max(st.st_mtime, st.st_ctime, getattr(st, 'st_birthtime', 0))


class Game:
    def __init__(self, paths, voices):
        self.p = paths
        self.voices = voices
        self.builder = Builder(paths, voices)
        self._seen = {}

    # ---------- which WADs contain recordings we have ----------

    def state(self):
        if os.path.exists(self.p.state):
            with open(self.p.state, encoding='utf-8') as f:
                return json.load(f)
        return {}

    def targets(self):
        return sorted(w for w in self.state().get('targets', {}) if os.path.exists(os.path.join(self.p.game, w)))

    def scan(self):
        """Find every game WAD with entries we have a recording for (index only; launcher/game must be closed)."""
        if running('WizardLauncher.exe', 'WizardGraphicalClient.exe'):
            self.p.log('Scan skipped: launcher or game is running.')
            return
        old = self.state()
        cache = old.get('cache', {}) if old.get('version') == self.voices.version else {}
        targets = {}
        for f in sorted(os.listdir(self.p.game)):
            if not f.endswith('.wad') or f.startswith('Locale_'):
                continue
            st = os.stat(os.path.join(self.p.game, f))
            sig = f'{st.st_size}:{st.st_mtime}'
            if f in cache and cache[f]['sig'] == sig:
                n = cache[f]['n']
            else:
                try:
                    entries, h = wad.read_index(os.path.join(self.p.game, f))
                except (OSError, ValueError):
                    continue
                m = self.builder.meta(f)
                n = m['replaced'] if m and h in Builder.ours(m) else sum(wad.norm(e['name']) in self.voices for e in entries)
                cache[f] = dict(sig=sig, n=n)
            if n:
                targets[f] = n
        new = sorted(set(targets) - set(old.get('targets', {})))
        with open(self.p.state, 'w', encoding='utf-8') as fh:
            json.dump(dict(version=self.voices.version, cache=cache, targets=targets), fh)
        self.p.log(f'Scan: {len(targets)} archives, {sum(targets.values())} recordings'
                   + (f' (new: {", ".join(new)})' if new else ''))

    # ---------- install / restore ----------

    def install_one(self, name, settle=SETTLE):
        src = os.path.join(self.p.game, name)
        st = os.stat(src)
        sig = (st.st_size, st.st_mtime, touched(st))
        if name in self._seen and self._seen[name][0] == sig:
            return self._seen[name][1]
        if time.time() - touched(st) < settle:
            return 'busy'
        try:
            res = self._install(name, src)
        except OSError as e:
            self.p.log(f'{name}: busy ({e}), retrying shortly')
            return 'busy'
        st = os.stat(src)
        self._seen[name] = ((st.st_size, st.st_mtime, touched(st)), res)
        return res

    def _install(self, name, src):
        m = self.builder.meta(name)
        _, h = wad.read_index(src)
        stale = bool(m) and m.get('voices') != self.voices.version
        if m and h == m['built_hash'] and not stale:
            return 'ok'
        if not (m and h in Builder.ours(m)) and (not m or h != m['orig_hash']):
            self.p.log(f'{name}: changed by an update -> rebuilding')
            self.builder.build(name)
            if wad.read_index(src)[1] != self.builder.meta(name)['orig_hash']:
                return 'busy'
        elif stale:
            self.p.log(f'{name}: voice files or tool changed -> rebuilding')
            self.builder.build(name, capture=False)
        b = os.path.join(self.p.built, name)
        shutil.copyfile(b, src + '.w101vr_tmp')
        os.replace(src + '.w101vr_tmp', src)
        if os.path.exists(b + '.utd'):
            shutil.copyfile(b + '.utd', src + '.utd')
        self.p.log(f'{name}: installed')
        return 'ok'

    def restore_originals(self):
        """Put the launcher's own files back, so it finds nothing to repair and only downloads real updates.
        Also the uninstall: afterwards the game is exactly as the launcher left it."""
        if running('WizardLauncher.exe', 'WizardGraphicalClient.exe'):
            self.p.log('Originals not restored: launcher or game is running.')
            return 0
        n = 0
        for name in self.targets():
            m = self.builder.meta(name)
            src, orig = os.path.join(self.p.game, name), os.path.join(self.p.backup, name)
            if not m or not os.path.exists(orig):
                continue
            if wad.read_index(src)[1] not in Builder.ours(m) or wad.read_index(orig)[1] != m['orig_hash']:
                continue
            shutil.copyfile(orig, src + '.w101vr_tmp')
            os.replace(src + '.w101vr_tmp', src)
            if os.path.exists(orig + '.utd'):
                shutil.copyfile(orig + '.utd', src + '.utd')
            elif os.path.exists(src + '.utd'):
                os.remove(src + '.utd')
            n += 1
        self.p.log(f'{n} originals restored.')
        return n

    def install_all(self):
        """One-off install (launcher and game must be closed)."""
        if running('WizardLauncher.exe', 'WizardGraphicalClient.exe'):
            raise SystemExit('Close the launcher and the game first.')
        res = {w: self.install_one(w, settle=0) for w in self.targets()}
        bad = {w: r for w, r in res.items() if r != 'ok'}
        self.p.log('All archives patched.' if not bad else f'Not patched: {bad}')

    # ---------- launcher-aware start ----------

    def last_activity(self):
        return max(touched(e.stat()) for e in os.scandir(self.p.game) if e.is_file())

    def launcher_finished(self, since):
        """True once the launcher has finished its whole patch run after `since` (it rewrites its log on every
        start). Until then nothing is touched: the launcher checks every file after login and would reset
        (and partly re-download) anything we changed before."""
        try:
            if os.path.getmtime(self.p.launcher_log) < since:
                return False
            with open(self.p.launcher_log, 'rb') as f:
                f.seek(max(0, os.path.getsize(self.p.launcher_log) - 200_000))
                tail = f.read().decode('latin1')
        except OSError:
            return False
        stamp = time.strftime('%m/%d/%y %H:%M:%S', time.localtime(since))
        return any(line[:17] >= stamp for line in tail.splitlines() if any(m in line for m in LAUNCHER_DONE))

    def not_patched(self, targets):
        """Archives in the game that are not our current build - checked in the files themselves, not cached."""
        bad = []
        for name in targets:
            m = self.builder.meta(name)
            try:
                if not m or wad.read_index(os.path.join(self.p.game, name))[1] != m['built_hash']:
                    bad.append(name)
            except (OSError, ValueError):
                bad.append(name)
        return bad

    def start(self):
        if running('WizardGraphicalClient.exe', 'WizardLauncher.exe'):
            raise SystemExit('Wizard101 or its launcher is already running - close it first.')
        self.scan()
        self.restore_originals()
        window.allow_foreground()
        subprocess.Popen([self.p.launcher], cwd=self.p.root)
        window.bring_to_front_later()
        self.watch()

    def watch(self):
        targets = self.targets()
        self.p.log(f'Waiting for the launcher - log in and let it finish ({len(targets)} archives to patch) ...')
        start, finished, ready = time.time(), False, False
        while True:
            if running('WizardGraphicalClient.exe'):
                if ready:
                    self.p.log(f'Game started with all {len(targets)} archives patched. Done.')
                else:
                    self.p.log('!!! The game was started before the voices were restored - it will be (partly) '
                               'English. Close the game and the launcher and start again with this tool. !!!')
                return
            if not finished:
                finished = self.launcher_finished(start)
                if finished:
                    self.p.log('Launcher finished - patching the voice archives (do not click PLAY yet) ...')
            elif not ready and time.time() - self.last_activity() > QUIET:
                # once ready, files are left alone: the game may open them any moment after PLAY
                for w in targets:
                    self.install_one(w)
                bad = self.not_patched(targets)
                if bad:
                    self.p.log(f'Still to patch: {len(bad)} archives ({", ".join(bad[:3])}{" ..." if len(bad) > 3 else ""})')
                else:
                    self.p.log(f'>>> All voices restored ({len(targets)} archives checked) - you can click PLAY now. <<<')
                ready = not bad
            time.sleep(2)
