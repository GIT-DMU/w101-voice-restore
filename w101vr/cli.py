"""Command line: python -m w101vr <command> --lang <code>"""
import argparse
import os
import subprocess
import sys

from . import __version__, config, source
from .game import Game
from .voices import VoiceIndex


def main(argv=None):
    ap = argparse.ArgumentParser(prog='w101vr', description='Restore the localized Wizard101 voice-over from voice files you supply.')
    ap.add_argument('--version', action='version', version=f'w101-voice-restore {__version__}')
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name, text in [
        ('setup', 'import the voice files of your language from a folder or archive you supply (once)'),
        ('start', 'start Wizard101 through the official launcher with restored voices (use this to play)'),
        ('install', 'patch the game once (launcher and game must be closed)'),
        ('restore', 'put the original files back (uninstall)'),
        ('status', 'show what is set up and patched'),
        ('shortcut', 'create a desktop shortcut for "start"'),
    ]:
        p = sub.add_parser(name, help=text)
        p.add_argument('--lang', required=True, type=config.lang_code, metavar='CODE',
                       help='language code of your game, e.g. de, fr, it, es (as in Locale_<code>-*.wad)')
        p.add_argument('--game', help='Wizard101 folder (contains Wizard101.exe); found automatically if omitted')
        p.add_argument('--data', help='where to keep voices, originals and builds (default: %%LOCALAPPDATA%%)')
        if name == 'setup':
            p.add_argument('--source', required=True,
                           help='folder (e.g. an old installation or backup) or .7z/.zip containing Locale_<lang>-*.wad')
    a = ap.parse_args(argv)

    paths = config.Paths(a.lang, config.find_game(a.lang, a.game), a.data)
    if a.cmd == 'setup':
        source.import_source(paths, a.source)
        game = Game(paths, VoiceIndex(paths.voices))
        game.scan()
        print('\nNext: close the launcher/game and run "start" (or "shortcut" for a desktop icon).')
        return
    if not any(f.endswith('.wad') for f in os.listdir(paths.voices)):
        raise SystemExit(f'No voices yet - run: python -m w101vr setup --lang {a.lang} --source <folder or archive>')
    game = Game(paths, VoiceIndex(paths.voices))
    if a.cmd == 'start':
        game.start()
    elif a.cmd == 'install':
        game.scan()
        game.install_all()
    elif a.cmd == 'restore':
        game.restore_originals()
    elif a.cmd == 'status':
        st = game.state().get('targets', {})
        built = [f for f in os.listdir(paths.built) if f.endswith('.json')]
        print(f'Game:      {paths.root}\nData:      {paths.data}\nRecordings: {len(game.voices)} '
              f'({game.voices.direct} by name)\nArchives:  {len(st)} with {sum(st.values())} recordings, '
              f'{len(built)} built\nLog:       {paths.logfile}')
    elif a.cmd == 'shortcut':
        make_shortcut(a.lang, paths)


def make_shortcut(lang, paths):
    desktop = os.path.join(os.path.expanduser('~'), 'Desktop')
    lnk = os.path.join(desktop, f'Wizard101 ({config.language_name(lang)}).lnk')
    args = f'-m w101vr start --lang {lang} --game "{paths.root}"'
    if paths.data != os.path.join(os.environ.get('LOCALAPPDATA', ''), 'w101-voice-restore', lang):
        args += f' --data "{os.path.dirname(paths.data)}"'
    ps = (f'$s=(New-Object -ComObject WScript.Shell).CreateShortcut("{lnk}");'
          f'$s.TargetPath="{sys.executable}";$s.Arguments=\'{args}\';'
          f'$s.WorkingDirectory="{os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}";'
          f'$s.IconLocation="{os.path.join(paths.root, "Wiz.ico")}";$s.Save()')
    subprocess.run(['powershell', '-NoProfile', '-Command', ps], check=True)
    print(f'Created {lnk}')


if __name__ == '__main__':
    main()
