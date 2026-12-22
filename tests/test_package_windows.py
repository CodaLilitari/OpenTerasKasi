"""What the Windows release ZIP is made of, checked without building it."""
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
            for function in {f for table in (config["overrides"], *overlays) for f in table.values()}:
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


if __name__ == "__main__":
    unittest.main()
