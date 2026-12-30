"""Finding the player's Jedi Knight games, with made-up folders and a made-up registry."""
from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import roster_setup  # noqa: E402

JK, MOTS = "Star Wars Jedi Knight", "Jedi Knight Mysteries of the Sith"


class Finding(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def game(self, folder, archive):
        path = self.root / folder
        (path / "resource").mkdir(parents=True)
        (path / "resource" / archive).write_bytes(b"")
        return path

    def test_steam_with_a_second_library(self):
        steam, other = self.root / "Steam", self.root / "More games"
        jk = self.game(f"Steam/steamapps/common/{JK}", "Res2.gob")
        mots = self.game(f"More games/steamapps/common/{MOTS}", "JKMRES.GOO")
        (steam / "steamapps/common/Star Wars Jedi Knight II").mkdir()          # another game: none of the archives
        text = '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n\t"1"\n\t{\n\t\t"path"\t\t"%s"\n\t}\n}\n'
        (steam / "steamapps/libraryfolders.vdf").write_text(text % tuple(str(p).replace("\\", "\\\\") for p in (steam, other)), encoding="utf-8")
        with mock.patch.object(roster_setup, "places", lambda: roster_setup.steam_games(steam)):
            self.assertEqual(roster_setup.find_games(), {"jkdf2": jk, "mots": mots})
            # What was used the last time comes first, if it is still there.
            mine = self.game("mine", "RES2.GOB")
            self.assertEqual(roster_setup.find_games([str(mine), str(self.root / "gone")]), {"jkdf2": mine, "mots": mots})
        self.assertEqual(list(roster_setup.steam_games(self.root / "nowhere")), [])

    @unittest.skipIf(os.name == "nt", "the folders of a Linux user")
    def test_places_on_linux(self):
        flatpak = self.game(f".var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/common/{JK}", "Res2.gob")
        engine = self.game(".local/share/OpenJKDF2/openjkmots", "jkmres.goo")
        gog = self.game("Games/star-wars-jedi-knight-dark-forces-ii", "res2.gob")
        with mock.patch.object(Path, "home", return_value=self.root):
            self.assertEqual(roster_setup.find_games(), {"jkdf2": gog, "mots": engine})
            (gog / "resource/res2.gob").unlink()
            self.assertEqual(roster_setup.find_games(), {"jkdf2": flatpak, "mots": engine})

    def test_the_registry(self):
        """The shops' and the old installers' keys, in a stand-in for the module that only Windows has."""
        keys = {
            ("HKLM", r"SOFTWARE\GOG.com\Games"): {},
            ("HKLM", r"SOFTWARE\GOG.com\Games\1422286819"): {"gameName": "Jedi Knight", "path": r"C:\GOG Games\JK", "ver": 3},
            ("HKLM", r"SOFTWARE\GOG.com\Games\1422286820"): {"GAMENAME": "Mysteries of the Sith", "PATH": r"D:\Old\MotS", "PATHS": "no"},
            ("HKLM", r"SOFTWARE\LucasArts Entertainment Company LLC\Mysteries of the Sith\v1.0"): {"Install Path": r"D:\MotS"},
            ("HKLM", r"SOFTWARE\LucasArts Entertainment Company\JediKnight\v1.0\more"): {"Install Path": "too deep"},
            ("HKCU", r"SOFTWARE\Valve\Steam"): {"SteamPath": "e:/steam"},
        }

        class Key(tuple):
            def __enter__(self):
                return self

            def __exit__(self, *error):
                pass

        def below(key):
            start = key[1] + "\\"
            return sorted({path[len(start):].split("\\")[0] for root, path in keys if root == key[0] and path.startswith(start)})

        def open_key(root, path, reserved, access):
            self.assertEqual(access, 0x20019 | 0x200)
            key = Key((root, path))
            if key not in keys and not below(key):
                raise FileNotFoundError(path)
            return key

        winreg = types.SimpleNamespace(
            HKEY_LOCAL_MACHINE="HKLM", HKEY_CURRENT_USER="HKCU", KEY_READ=0x20019, KEY_WOW64_32KEY=0x200, OpenKey=open_key,
            QueryInfoKey=lambda key: (len(below(key)), len(keys.get(key, ())), 0), EnumKey=lambda key, i: below(key)[i],
            EnumValue=lambda key, i: (*list(keys[key].items())[i], 1))
        with mock.patch.dict(sys.modules, {"winreg": winreg}):
            self.assertEqual(list(roster_setup.registry(r"SOFTWARE\GOG.com\Games", "path", 1)), [r"C:\GOG Games\JK", r"D:\Old\MotS"])
            company = r"SOFTWARE\LucasArts Entertainment Company"
            self.assertEqual(list(roster_setup.registry(company + " LLC", "Install Path", 2)), [r"D:\MotS"])
            self.assertEqual(list(roster_setup.registry(company, "Install Path", 2)), [])
            self.assertEqual(list(roster_setup.registry(r"SOFTWARE\Valve\Steam", "SteamPath")), ["e:/steam"])

    def test_this_computer_is_looked_at_without_an_error(self):
        for key, folder in roster_setup.find_games([self.root, "Z:/nothing here"]).items():
            self.assertTrue(roster_setup.has(folder, key))

    def test_a_folder_or_a_file_in_it(self):
        folder = self.game("game", "Res2.gob")
        (folder / "JK.EXE").write_bytes(b"")
        for chosen, found in ((folder, folder), (folder / "JK.EXE", folder), (folder / "resource", folder / "resource")):
            self.assertEqual(roster_setup.game_folder(chosen, "jkdf2"), found)
        with self.assertRaisesRegex(ValueError, "No JKMRES.GOO there. Choose the folder where Mysteries of the Sith is installed, not .*game"):
            roster_setup.game_folder(folder, "mots")


class Describing(unittest.TestCase):
    def test_silent_fighters(self):
        """After a small installation from the CD the sounds are still there, and only there."""
        def said(**voices):
            fighters = [dict(spec=dict(source_game=key), voice_bytes=size) for key, sizes in voices.items() for size in sizes]
            made = dict(version=roster_setup.VERSION, fighter_count=len(fighters), arenas=[1, 2], fighters=fighters)
            with mock.patch.object(roster_setup, "contents", return_value=made):
                return roster_setup.describe(Path())
        self.assertEqual(said(jkdf2=[0, 9], mots=[7]), "3 fighters and 2 arenas are ready.")
        self.assertEqual(said(jkdf2=[0, 0], mots=[7]), "3 fighters and 2 arenas are ready. Some are silent, for want of Res1hi.gob.")
        self.assertRegex(said(jkdf2=[0], mots=[0]), "for want of Res1hi.gob and JKMSNDLO.GOO.$")


class Building(unittest.TestCase):
    """What setup hands to the importer, and what it says about it."""

    def setUp(self):
        try:
            import import_jk_roster
        except ImportError as error:
            self.skipTest(f"needs numpy and Pillow: {error}")
        self.importer = import_jk_roster

    def build(self, run):
        said = []
        with mock.patch.object(self.importer, "run_import", run), mock.patch("sys.stderr"):
            try:
                roster_setup.build(Path("disc.cue"), Path("out"), {"mots": Path("a folder/MotS")}, said.append)
            except RuntimeError as error:
                said.append(str(error))
        return said

    def test_progress_and_failure(self):
        def broken(args, report, progress):
            self.assertEqual((args.disc, args.out, args.jkdf2, args.mots), (Path("disc.cue"), Path("out"), None, Path("a folder/MotS")))
            report("not for the player")
            progress("JEREC", 2, 40)
            raise KeyError("Missing 3DO")
        self.assertEqual(self.build(broken), ["Building JEREC (2 of 40)...", "Could not build JEREC: 'Missing 3DO'"])
        self.assertEqual(self.build(lambda *args: 1), ["Could not build the fighters. See setup.log for details."])


if __name__ == "__main__":
    unittest.main()
