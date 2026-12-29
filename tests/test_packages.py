"""What the release packages are made of, checked without building them."""
from __future__ import annotations

import json
from pathlib import Path
import runpy
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_headless  # noqa: E402

sys.path.insert(0, str(build_headless.toolkit() / "tools"))
import psxpackage  # noqa: E402
import psxpackage_linux  # noqa: E402


class WindowsPackage(unittest.TestCase):
    def setUp(self):
        with mock.patch.object(psxpackage, "main") as main:
            runpy.run_path(str(ROOT / "tools/package_windows.py"), run_name="__main__")
        _, _, _, self.runtime, self.sources, self.extras = main.call_args.args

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

    def test_the_presets_have_their_input_scripts(self):
        cases = {c["name"]: c for c in json.loads((ROOT / "data/runs-us.json").read_text(encoding="utf-8"))["cases"]}
        presets = json.loads((ROOT / "launcher/agent.json").read_text(encoding="utf-8"))
        for name, preset in presets.items():
            case = cases[preset["case"]] if "case" in preset else {}
            for script in filter(None, (case.get("input"), case.get("input2"))):
                with self.subTest(preset=name):
                    self.assertIn(script, self.extras)

    def test_the_linux_package_has_the_same_contents(self):
        with mock.patch.object(psxpackage_linux, "main") as main:
            runpy.run_path(str(ROOT / "tools/package_linux.py"), run_name="__main__")
        self.assertEqual(main.call_args.args[2:], (self.runtime, self.sources, self.extras))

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
