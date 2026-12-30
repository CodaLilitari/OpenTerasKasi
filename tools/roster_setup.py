"""The fighters from Jedi Knight for an installed game: where the player's own games are, and building the roster.

launcher/setup_game.py uses this for the launchers' Fighters page (docs/roster.md). The converter is import_jk_roster.py.
It needs numpy and Pillow, which the packages bring. Finding the games and saying what has been built needs neither.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import traceback

from jk_roster import VERSION
from jk_roster.sith import find_archive

SPACE = 130_000_000                 # bytes. A roster has 103 MB in about 1,800 small files


@dataclass(frozen=True)
class Source:
    name: str
    archive: str                    # the importer cannot do without this one
    sounds: str                     # a small installation from the CD leaves this one there


GAMES = {"jkdf2": Source("Jedi Knight: Dark Forces II", "Res2.gob", "Res1hi.gob"),
         "mots": Source("Mysteries of the Sith", "JKMRES.GOO", "JKMSNDLO.GOO")}


# ---- finding the games

def has(folder, key):
    """Whether one of the games is in this folder."""
    try:
        return find_archive(Path(folder), GAMES[key].archive) is not None
    except OSError:                 # no access, or a drive without a disc in it
        return False


def subfolders(folder, name=""):
    """The folders in `folder`, or those with `name` in theirs, whatever is written between its letters."""
    try:
        return [p for p in sorted(folder.iterdir()) if name in re.sub("[^a-z0-9]", "", p.name.casefold()) and p.is_dir()]
    except OSError:
        return []


def registry(path, value, depth=0):
    """What Windows' registry has under this name in a key and in the keys below it, from 32-bit programs and the user's."""
    import winreg
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(root, path, 0, winreg.KEY_READ | winreg.KEY_WOW64_32KEY) as key:
                keys, values, _ = winreg.QueryInfoKey(key)
                below = [winreg.EnumKey(key, i) for i in range(keys)] if depth else []
                found = [text for name, text, _ in (winreg.EnumValue(key, i) for i in range(values))
                         if name.casefold() == value.casefold() and isinstance(text, str)]     # GOG has path and PATH
        except OSError:
            continue
        yield from found
        for name in below:
            yield from registry(rf"{path}\{name}", value, depth - 1)


def steam_games(steam):
    """The folders of Jedi Knight games in all the libraries of a Steam installation."""
    libraries = [steam]
    try:
        text = (steam / "steamapps/libraryfolders.vdf").read_text(encoding="utf-8", errors="replace")
        libraries += [Path(path.replace("\\\\", "\\")) for path in re.findall(r'"path"\s+"([^"]+)"', text)]
    except OSError:
        pass
    for library in libraries:
        yield from subfolders(library / "steamapps/common", "jediknight")


def places():
    """Where the games may be, from what shops, installers and OpenJKDF2 have written down. No drive is searched."""
    if os.name == "nt":
        yield from map(Path, registry(r"SOFTWARE\GOG.com\Games", "path", 1))
        for software in ("SOFTWARE", r"SOFTWARE\Classes\VirtualStore\MACHINE\SOFTWARE\WOW6432Node"):
            for company in ("LucasArts Entertainment Company", "LucasArts Entertainment Company LLC"):
                yield from map(Path, registry(rf"{software}\{company}", "Install Path", 2))
        steam = {Path(path) for value in ("InstallPath", "SteamPath") for path in registry(r"SOFTWARE\Valve\Steam", value)}
        data = [Path(os.environ[name]) for name in ("APPDATA", "LOCALAPPDATA") if os.environ.get(name)]
    else:
        home = Path.home()
        steam = [home / name for name in (".local/share/Steam", ".steam/steam", ".steam/root", "snap/steam/common/.local/share/Steam",
                                          ".var/app/com.valvesoftware.Steam/.local/share/Steam")]
        data = [home / ".local/share"]
        for name in ("Games", "Games/Heroic", "GOG Games"):
            yield from subfolders(home / name, "jediknight")
    for folder in steam:
        yield from steam_games(folder)
    for folder in data:
        for engine in subfolders(folder, "openjk"):
            yield engine
            yield from subfolders(engine, "openjk")


def find_games(known=()):
    """{key: folder} of the player's games: first where they were the last time."""
    found = {}
    for folder in (*known, *places()):
        for key in GAMES:
            if key not in found and has(folder, key):
                found[key] = Path(folder)
        if len(found) == len(GAMES):
            break
    return found


def game_folder(path, key):
    """The folder that the player has chosen for one of the games. He may also have chosen a file in it."""
    for folder in (path.expanduser(), path.expanduser().parent):
        if has(folder, key):
            return folder
    raise ValueError(f"No {GAMES[key].archive} there. Choose the folder where {GAMES[key].name} is installed, not {path}.")


# ---- what has been built

def contents(roster):
    """The importer's own record of a roster, or an empty one."""
    try:
        made = json.loads((roster / "manifest.json").read_text(encoding="utf-8"))
        return made if (roster / "roster.tsv").is_file() and isinstance(made, dict) else {}
    except (OSError, ValueError):
        return {}


def describe(roster):
    made = contents(roster)
    if not made:
        return "Nothing is built yet. It takes a few minutes and 130 MB of space."
    arenas, voices = len(made.get("arenas", ())), {}
    for fighter in made.get("fighters", ()):
        key = fighter["spec"]["source_game"]
        voices[key] = voices.get(key, 0) + fighter["voice_bytes"]
    text = f"{made.get('fighter_count', 0)} fighters and {arenas} arena{'s' * (arenas != 1)} are ready."
    if made.get("version", 0) < VERSION:
        return text + " This release makes better ones: build them again."
    missing = " and ".join(GAMES[key].sounds for key, size in voices.items() if not size)
    return text + f" Some are silent, for want of {missing}." * bool(missing)


def state(roster):
    """For the launchers' page: a line for each game with its folder, and one about the roster."""
    games = find_games(contents(roster).get("games", {}).values())
    return [*(f"{key}={games.get(key, '')}" for key in GAMES), f"roster={describe(roster)}"]


# ---- building it

def build(disc, roster, games, say):
    """Make a roster in the folder `roster` from the installed game's disc and the `games`, a line for each part of it."""
    import import_jk_roster                                       # numpy is loaded here
    words = ["--disc", str(disc), "--out", str(roster)]
    for key, folder in games.items():
        words += ["--" + key, str(folder)]
    now = "the fighters"

    def progress(name, number, total):
        nonlocal now
        now = name
        say(f"Building {name} ({number} of {total})...")

    try:
        failed = import_jk_roster.run_import(import_jk_roster.build_parser().parse_args(words), lambda line: None, progress)
    except Exception as error:                                    # the player's files can be other than anyone has seen
        traceback.print_exc()                                     # for setup.log
        raise RuntimeError(f"Could not build {now}: {error}") from error
    if failed or not contents(roster):
        raise RuntimeError(f"Could not build {now}. See setup.log for details.")
