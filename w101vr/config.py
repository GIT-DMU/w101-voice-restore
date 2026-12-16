"""Languages, install locations and the per-language data folder."""
import os
import re
import time

# Display names of languages known to have had localized voice recordings. Any other language code
# works as well - the tool simply looks for Locale_<code>-*.wad files.
LANGUAGES = {
    'de': 'Deutsch',
    'fr': 'Français',
    'it': 'Italiano',
    'es': 'Español',
}

LANG_CODE = re.compile(r'^[a-z]{2,3}([_-][A-Za-z]{2})?$')


def lang_code(value):
    """argparse type: a language code as used in Locale_<code>-*.wad (e.g. de, fr, pl)."""
    if not LANG_CODE.match(value):
        raise ValueError(value)
    return value


def language_name(lang):
    return LANGUAGES.get(lang, lang.upper())


INSTALL_PARENTS = [
    r'C:\ProgramData\KingsIsle Entertainment',
    r'C:\Program Files (x86)\KingsIsle Entertainment',
    r'C:\Program Files\KingsIsle Entertainment',
]


def is_install(folder):
    return os.path.isfile(os.path.join(folder, 'Wizard101.exe')) and os.path.isdir(os.path.join(folder, 'Data', 'GameData'))


def install_language(folder):
    """Language of an install, read from its Data/GameData/Locale_<lang>-Root.wad (text of that language)."""
    langs = [f[len('Locale_'):-len('-Root.wad')] for f in os.listdir(os.path.join(folder, 'Data', 'GameData'))
             if f.startswith('Locale_') and f.endswith('-Root.wad')]
    return langs[0] if len(langs) == 1 else None


def find_game(lang, override=None):
    """Find the Wizard101 install of a language. Folder names differ (e.g. 'Wizard101(DE)'), so every
    Wizard101 folder under 'KingsIsle Entertainment' is checked for Locale_<lang>-Root.wad instead."""
    if override:
        if not is_install(override):
            raise SystemExit(f'{override} does not contain Wizard101.exe and Data\\GameData.')
        found = install_language(override)
        if found and found != lang:
            raise SystemExit(f'{override} is the "{found}" version, not "{lang}".')
        return override
    seen = []
    for parent in INSTALL_PARENTS:
        if not os.path.isdir(parent):
            continue
        for name in sorted(os.listdir(parent)):
            folder = os.path.join(parent, name)
            if name.lower().startswith('wizard101') and is_install(folder):
                found = install_language(folder)
                seen.append(f'{folder} ({found or "?"})')
                if found == lang:
                    return folder
    raise SystemExit(f'No Wizard101 install for "{lang}" found.\n'
                     + (f'Found: {", ".join(seen)}\n' if seen else '')
                     + 'Install the game from the European website in that language, or use --game "<folder>".')


class Paths:
    """Everything for one language lives in %LOCALAPPDATA%\\w101-voice-restore\\<lang> (or --data)."""

    def __init__(self, lang, game_root, data_root=None):
        self.lang = lang
        self.root = game_root
        self.game = os.path.join(game_root, 'Data', 'GameData')
        self.launcher = os.path.join(game_root, 'Wizard101.exe')
        self.launcher_log = os.path.join(game_root, 'PatchClient', 'BankA', 'WizardLauncher.Log.txt')
        base = data_root or os.path.join(os.environ.get('LOCALAPPDATA', os.path.expanduser('~')), 'w101-voice-restore')
        self.data = os.path.join(base, lang)
        self.voices = os.path.join(self.data, 'voices')      # imported Locale_<lang>-*.wad
        self.backup = os.path.join(self.data, 'originals')   # last WADs as delivered by the launcher
        self.built = os.path.join(self.data, 'built')        # patched WADs + .utd + .json
        self.state = os.path.join(self.data, 'state.json')
        self.logfile = os.path.join(self.data, 'w101vr.log')
        for d in (self.voices, self.backup, self.built):
            os.makedirs(d, exist_ok=True)

    def log(self, msg):
        line = time.strftime('%Y-%m-%d %H:%M:%S ') + msg
        print(line, flush=True)
        with open(self.logfile, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
