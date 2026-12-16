# w101-voice-restore

**Bring back the localized voice-over of Wizard101 on the European servers.**

> [!IMPORTANT]
> **Unofficial fan project.** Not affiliated with or endorsed by KingsIsle Entertainment or Gameforge.
> Wizard101 is a trademark of KingsIsle Entertainment. This repository contains **no game files** – you
> must supply the voice files yourself. Modifying game files is against KingsIsle's
> [Terms of Use](https://www.wizard101.com/patchClient/termsofuse) – **use at your own risk** (see Safety notes).

With a Summer Update on the European servers, KingsIsle removed the localized voice-over
([update notes](https://eu.wizard101.com/game/community/updatenotes/november2023),
section *Bug Fixes and Other Changes → Stability and Performance*):

> In order to ensure consistency and avoid errors in updating voice-over audio, we have consolidated the
> voice-over to just English on all localized game servers.

Older European clients still contain those recordings. If you have one in your language – for example an old
installation or a backup of it – this tool takes the recordings from it and puts them back into your current,
up-to-date game.

## What you get

| Part of the game | Restored |
|---|---|
| Wizard City → Polaris (Krokotopia, Marleybone, MooShu, Dragonspyre, Grizzleheim, Celestia, Zafaria, Avalon, Azteca, Khrysalis, Polaris) | ~96–100 % |
| Cutscenes, tutorials, school teachers, library books, character creation | yes |
| Unicorn Way (rewritten by KingsIsle after 2018) | English |
| Mirage, Empyrea, Karamelle, Lemuria, Novus, Wallaru, newer events | English – never voiced in other languages |

## Requirements

* Windows, Wizard101 installed from the **European** site in your language. The install is found automatically
  by its language files (`Data/GameData/Locale_<lang>-Root.wad`); otherwise pass `--game "<folder>"`.
* Python 3.10+ (`py -m pip install -r requirements.txt`)
* **The voice files of your language** (`Locale_<lang>-*.wad`) from a European Wizard101 client from before the
  voice-over was removed – e.g. your own old installation or a backup of it. They are not part of this
  project and are not downloaded by it.
* ~4 GB free disk space (voice files, backups of the original archives, patched copies)

## Usage

First get the tool: on GitHub click **Code → Download ZIP** and unpack it (or `git clone` the repository).
Open PowerShell **in that folder** (Explorer: *File → Open Windows PowerShell*, or right-click → *Open in Terminal*) –
the commands below only work from there.

```powershell
py -m pip install -r requirements.txt
py -m w101vr setup    --lang de --source "D:\Backup\Wizard101(DE)"   # once: import the voice files
py -m w101vr shortcut --lang de                                     # desktop shortcut "Wizard101 (Deutsch)"
```

Then always start the game with that shortcut (or `py -m w101vr start --lang de`):

1. The tool puts the launcher's original files back, so the launcher finds nothing to repair and only downloads real updates.
2. The **official launcher** opens – log in as usual.
3. When the launcher has finished updating, the tool patches the voice archives and checks every one of them.
   Click **PLAY** only once the tool's window says **"All voices restored"** – the launcher's PLAY button becomes
   active a few seconds earlier. If the game is started too early, the tool says so; just close and start again.

`--lang` is the language code of your game as it appears in its files `Locale_<code>-*.wad` – e.g. `de`, `fr`, `it`, `es`.
**So far only tested with German** – feedback for other languages is very welcome ([open an issue](../../issues)).

`--source` can be a folder (searched recursively) or a `.7z` / `.zip` archive. Only `Locale_<lang>-*.wad` files
that really contain voice lines are imported; everything else is ignored.

Other commands: `install` (one-off patch, launcher closed), `restore` (uninstall – back to the launcher's files), `status`.

## How it works

Wizard101 stores sounds in KIWAD archives (`Data/GameData/*.wad`). Older European clients shipped the voice lines of
each language as `Locale_<lang>-*.wad` with the **same file names** as the English lines. Today's client ignores
those locale archives for audio, so the tool patches the archives the game actually uses:

* The original archive stays byte for byte. The localized recordings are **appended** at the end and only their
  index entries (offset, size, CRC) are changed. All other entries keep their offsets, so the game keeps
  streaming not-yet-downloaded content as usual.
* Archives that are streamed piece by piece have a `.utd` file listing downloaded entries; the tool adds the
  appended recordings to it. Fully downloaded archives have no `.utd` and get none.
* The launcher resets modified archives. That is why the tool restores the originals before the launcher
  runs and re-applies the patch after the launcher has finished.
* Some lines were re-recorded under new names with identical text; `w101vr/data/aliases.json` maps 32 of
  them (found by transcribing both English versions and comparing, ≥ 95 % identical).

The tool downloads nothing, never talks to KingsIsle's servers and never touches your login.

## Safety notes – please read

* **This tool modifies files of the game client.** KingsIsle's [Terms of Use](https://www.wizard101.com/patchClient/termsofuse)
  (section *Software and Downloads*) state: *"You may not modify, adapt, reverse engineer, decompile,
  disassemble or otherwise attempt to discover the source code"* of the software. Under section *Accounts*,
  KingsIsle may suspend or terminate accounts for failing to comply with these terms. Replacing voice lines
  does not change gameplay, but **you use this at your own risk**.
* **Never open game files while the launcher or the game is patching** – the game wants exclusive access and
  quits with "Unable to connect to Wizard101". The tool only touches files after the launcher has
  finished, and never once the game is running.
* Use only the official launcher to log in. Do not use third-party login tools – KingsIsle can lock accounts
  after "unusual logins".
* To undo everything: `py -m w101vr restore --lang <xx>` or simply start the game with the official launcher.

## License

Copyright (C) 2026 w101-voice-restore contributors

This program is free software: you can redistribute it and/or modify it under the terms of the
[GNU General Public License v3.0](LICENSE). It is distributed WITHOUT ANY WARRANTY.
