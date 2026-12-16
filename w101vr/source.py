"""Import the voice archives of one language from a source the user supplies.

A source is a folder (e.g. an old European Wizard101 installation or a backup of it) or an archive file
(.7z / .zip) containing such files. The tool looks for Locale_<lang>-*.wad anywhere inside and keeps only
those that really contain voice recordings. Nothing is downloaded; this project ships no game files.
"""
import fnmatch
import os
import shutil
import tempfile
import zipfile

from . import wad


def _pattern(lang):
    return f'Locale_{lang}-*.wad'


def _recordings(path):
    """Number of MP3 entries with valid data in a WAD (0 if it is not a usable voice archive)."""
    try:
        entries, _ = wad.read_index(path)
    except (OSError, ValueError):
        return 0
    voices = [e for e in entries if wad.norm(e['name']).lower().endswith('.mp3')]
    with open(path, 'rb') as f:
        valid = 0
        for e in voices:
            f.seek(e['off'])
            valid += wad.kcrc(f.read(wad.stored_length(e))) == e['crc']
    return valid


def _from_folder(folder, lang):
    hits = []
    for root, _, files in os.walk(folder):
        hits += [os.path.join(root, f) for f in files if fnmatch.fnmatch(f, _pattern(lang))]
    return hits


def _from_archive(path, lang, tmp):
    if path.lower().endswith('.zip'):
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if fnmatch.fnmatch(os.path.basename(n), _pattern(lang))]
            z.extractall(tmp, members=names)
    elif path.lower().endswith('.7z'):
        import py7zr
        with py7zr.SevenZipFile(path, 'r') as z:
            names = [n for n in z.getnames() if fnmatch.fnmatch(os.path.basename(n), _pattern(lang))]
        if names:
            with py7zr.SevenZipFile(path, 'r') as z:
                z.extract(path=tmp, targets=names)
    else:
        raise SystemExit(f'Unsupported archive type: {path} (use a folder, .7z or .zip)')
    return [os.path.join(tmp, n) for n in names]


def import_source(paths, source):
    """Copy every usable Locale_<lang>-*.wad from `source` into the voices folder."""
    if not os.path.exists(source):
        raise SystemExit(f'Source not found: {source}')
    lang = paths.lang
    with tempfile.TemporaryDirectory(dir=paths.data) as tmp:
        if os.path.isdir(source):
            paths.log(f'Searching {source} for Locale_{lang}-*.wad ...')
            found = _from_folder(source, lang)
        else:
            paths.log(f'Reading {source} ...')
            found = _from_archive(source, lang, tmp)
        kept, total = 0, 0
        for f in found:
            n = _recordings(f)
            if not n:
                continue  # text-only locale archive or damaged file
            shutil.copyfile(f, os.path.join(paths.voices, os.path.basename(f)))
            kept += 1
            total += n
    if not kept:
        raise SystemExit(f'No {lang} voice recordings found in {source}.\n'
                         f'Needed: Locale_{lang}-*.wad files with voice lines from a European client '
                         f'of your language from before the voice-over was removed.')
    paths.log(f'Imported {kept} voice archives with {total} recordings into {paths.voices}')
