"""What the release packages are made of, checked without building them."""
from __future__ import annotations

import ast
import json
from pathlib import Path
import re
import runpy
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_headless  # noqa: E402
from jk_roster.manifest import ROSTER_SPECS, SOTE_SPECS  # noqa: E402
import roster_setup  # noqa: E402

sys.path.insert(0, str(build_headless.toolkit() / "tools"))
import psxpackage  # noqa: E402
import psxpackage_linux  # noqa: E402


class WindowsPackage(unittest.TestCase):
    def setUp(self):
        with mock.patch.object(psxpackage, "main") as main:
            runpy.run_path(str(ROOT / "tools/package_windows.py"), run_name="__main__")
        _, _, _, self.runtime, self.sources, self.extras = main.call_args.args
        self.wheels = main.call_args.kwargs["wheels"]
        self.ports = main.call_args.kwargs["ports"]

    def test_every_native_function_the_configs_name_is_in_a_packaged_source(self):
        """Setup links what the config names against the objects in the ZIP, on the player's PC."""
        kit = build_headless.toolkit() / "runtime"
        runtime = "".join((kit / name).read_text(encoding="utf-8") for name in self.runtime)
        for target, names in self.sources.items():
            packaged = runtime + "".join((ROOT / "src" / name).read_text(encoding="utf-8") for name in names)
            config = json.loads((ROOT / f"config/{target}.json").read_text(encoding="utf-8"))
            overlays = config.get("overlay_overrides", {}).values()
            for function in {f for table in (config["overrides"], config["wrappers"], *overlays) for f in table.values()}:
                with self.subTest(target=target, function=function):
                    self.assertRegex(packaged, rf"\b{function}\b")

    def test_every_source_in_src_is_packaged(self):
        packaged = {name for names in self.sources.values() for name in names}
        self.assertEqual(packaged, {p.relative_to(ROOT / "src").as_posix() for p in (ROOT / "src").rglob("*.c")})

    def test_native_player_uses_only_c_sources_and_overlay_metadata(self):
        port = self.ports["motk-native"]
        self.assertEqual(port.sources, tuple(self.sources["slus_00562"]))
        self.assertEqual(port.config, "config/slus_00562.json")
        self.assertEqual(len(port.overlays), 18)
        self.assertEqual(len({name for name, _, _ in port.overlays}), 18)
        self.assertTrue(all(size > 0 and base > 0x80000000 for _, size, base in port.overlays))
        self.assertFalse(any(path.startswith("port/") for path in self.extras))

    def test_the_presets_have_their_input_scripts(self):
        cases = {c["name"]: c for c in json.loads((ROOT / "data/runs-us.json").read_text(encoding="utf-8"))["cases"]}
        presets = json.loads((ROOT / "launcher/agent.json").read_text(encoding="utf-8"))
        for name, preset in presets.items():
            case = cases[preset["case"]] if "case" in preset else preset
            for script in filter(None, (case.get("input"), case.get("input2"))):
                with self.subTest(preset=name):
                    self.assertIn(script, self.extras)

    def test_both_players_have_the_same_presets(self):
        entries = json.loads((ROOT / "launcher/agent.json").read_text(encoding="utf-8"))
        native = {name.removeprefix("native-"): entry for name, entry in entries.items() if entry["target"] in self.ports}
        classic = {name: entry for name, entry in entries.items() if entry["target"] in self.sources}
        self.assertEqual(len(native) + len(classic), len(entries))
        self.assertTrue(native["roster"]["roster"])
        for name, entry in classic.items():
            with self.subTest(preset=name):
                self.assertEqual(native["native" if name == "first" else name].get("case"), entry.get("case"))

    def test_the_linux_package_has_the_same_contents(self):
        with mock.patch.object(psxpackage_linux, "main") as main:
            runpy.run_path(str(ROOT / "tools/package_linux.py"), run_name="__main__")
        self.assertEqual(main.call_args.args[2:], (self.runtime, self.sources, self.extras))
        self.assertEqual(main.call_args.kwargs, {"wheels": self.wheels, "ports": self.ports})

    def test_both_launchers_offer_the_picture_options(self):
        """The same words in the setup script, in a source build and on the command line of both launchers."""
        import argparse
        import picture
        self.assertIn("tools/picture.py", self.extras)
        parser = argparse.ArgumentParser()
        picture.add_options(parser)
        flags = [flag for action in parser._actions for flag in action.option_strings if flag not in ("-h", "--help")]
        self.assertGreater(len(flags), 4)
        for launcher in (ROOT / "launcher/Launcher.cs", build_headless.toolkit() / "tools/linux/launcher.c"):
            text = launcher.read_text(encoding="utf-8")
            for flag in flags:
                with self.subTest(launcher=launcher.name, flag=flag):
                    self.assertIn(f'case "{flag}"' if launcher.suffix == ".cs" else f'{{"{flag}", &o->', text)   # understood
                    self.assertRegex(text, rf'(add(_value)?\("|args \+= " ){flag}')                              # and passed on
        self.assertIn("#define GAME_PICTURE", (ROOT / "launcher/linux/launcher.h").read_text(encoding="utf-8"))

    def test_the_importer_is_packaged_with_what_it_needs(self):
        """Every file of it, and the Python packages it imports."""
        for path in (ROOT / "tools/roster_setup.py", ROOT / "tools/import_jk_roster.py", *(ROOT / "tools/jk_roster").glob("*.py")):
            self.assertIn(path.relative_to(ROOT).as_posix(), self.extras)
        imported = set()
        for name in filter(lambda name: name.endswith(".py"), self.extras):
            # Walk statements so prose like "from the nine fighters" cannot look like a dependency.
            for node in ast.walk(ast.parse((ROOT / name).read_bytes(), filename=name)):
                if isinstance(node, ast.Import):
                    imported.update(alias.name.partition(".")[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                    imported.add(node.module.partition(".")[0])
        ours = {Path(name).stem for name in self.extras} | {"jk_roster", "psxdisc"}
        self.assertEqual(imported - ours - set(sys.stdlib_module_names), {"numpy", "PIL"})
        self.assertEqual(self.wheels, ("numpy", "pillow"))
        workflow = (ROOT / ".github/workflows/packages.yml").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"get_build_tools\.py (?:windows|linux) \S+ numpy pillow$", workflow, re.M)), 2)

    def test_both_launchers_have_the_same_page_for_the_fighters(self):
        header = (ROOT / "launcher/linux/launcher.h").read_text(encoding="utf-8")
        source = (ROOT / "launcher/Launcher.cs").read_text(encoding="utf-8").partition("#else\n        public const string Name = ")[2]
        for name in ("", "_TITLE", "_TEXT", "_USE", "_NOTE", "_USED", "_OFFLINE", "_READY", "_FILE"):
            text = re.search(rf'#define GAME_ADDON{name} "(.+)"', header)[1]
            with self.subTest(name=name):
                constant = "Addon" + name[1:].title()
                self.assertEqual(re.search(rf'\b{constant} = @?"([^"]+)"', source)[1].replace("\\", "/"), text)
        names = re.search(r"#define GAME_SOURCE_NAMES (.+)", header)[1]
        self.assertIn(names, source)
        self.assertEqual([name.upper() for name in (game.name for game in roster_setup.GAMES.values())], json.loads(f"[{names}]"))
        self.assertEqual(json.loads(f"[{re.search(r'#define GAME_SOURCES (.+)', header)[1]}]"), ["--" + key for key in roster_setup.GAMES])
        self.assertEqual(json.loads(f"[{re.search(r' Sources = . (.+) .;', source)[1]}]"), list(roster_setup.GAMES))
        self.assertIn(f'#define GAME_ADDON_READY "{len(ROSTER_SPECS) + len(SOTE_SPECS)} fighters and ', header)

    def test_the_picture_options_are_known_without_a_graphics_driver(self):
        """The player refuses an option that nobody asks for, and without a driver nothing of picture.c but this runs."""
        import argparse
        import picture
        parser = argparse.ArgumentParser()
        picture.add_options(parser)
        passed = {word.partition("=")[0] for word in picture.player_options(parser.parse_args([])) if "=" in word}
        source = (ROOT / "src/picture.c").read_text(encoding="utf-8")
        before = source.partition("void motk_picture_init(void) {")[2].partition("if (!psx_gpu_hw) return;")[0]
        self.assertEqual(set(re.findall(r'psx_picture_option\("(\w+)"\)', before)), passed)

    def test_the_linux_launcher_has_its_look_and_texts(self):
        folder = ROOT / "launcher/linux"
        for picture in ("banner.png", "icon.png"):
            self.assertEqual((folder / picture).read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        version = (ROOT / "launcher/release.txt").read_text(encoding="ascii").strip()
        for page in ("Start here.txt", "linux/Start here.txt"):
            text = (ROOT / "launcher" / page).read_text(encoding="utf-8")
            self.assertIn(version, text.splitlines()[0])
            self.assertIn(f"/blob/{version}/docs/", text)


if __name__ == "__main__":
    unittest.main()
