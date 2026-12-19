#!/usr/bin/env python3
"""Run the pinned scripted runs (data/runs-us.json) and compare them with the recorded references.

    python -B tools/check_runs.py --exe ../psx-work/motk/extracted/SLUS_005.62 --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue"

Builds the headless runner (tools/build_headless.py, without --run), then runs each case straight
from the built binary into build/check-runs/<case>/. A case passes when the frame (and sound,
where the case asks for it) hashes and the report counters all match data/runs-us.json. The runs
are deterministic, so the same references hold on Windows and Linux; the frames and sound
themselves are game material and stay under build/, only their hashes are committed.

--update records the values just produced as the new references (after an intended behaviour
change; say why in the commit) only when every selected case completes. --case NAME runs one
case. Exit status 0 when every case run matches (or was recorded).
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "runs-us.json"
sys.path.insert(0, str(ROOT / "tools"))
import build_headless  # noqa: E402

psxruns = build_headless.runner_tools()
parse_report = psxruns.parse_report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exe", required=True, help="the boot executable extracted from your disc (SLUS_005.62)")
    parser.add_argument("--disc", required=True, help="your disc's .cue sheet (or Track 01 .bin)")
    parser.add_argument("--case", help="run only this case")
    parser.add_argument("--disable-device", help="comma-separated device models to switch off (overrides manifest)")
    parser.add_argument("--update", action="store_true", help="record the produced values as the references")
    args = parser.parse_args(argv)

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    cases = manifest["cases"]
    if args.case:
        cases = [c for c in cases if c["name"] == args.case]
        if not cases:
            print(f"no case named {args.case} in {MANIFEST}")
            return 2

    build = subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "build_headless.py"),
                            "--exe", args.exe, "--disc", args.disc])
    if build.returncode != 0:
        return build.returncode

    binary = ROOT / "build" / ("motk-headless.exe" if platform.system() == "Windows" else "motk-headless")
    disc = json.loads((ROOT / "data" / "disc-us.json").read_text(encoding="utf-8"))
    stack = "0x" + ((disc.get("system_cnf") or {}).get("STACK")
                    or f"{int(disc['boot']['s_addr'], 16) - 0xF0:08x}")

    runs = []
    for case in cases:
        command = [str(binary), args.exe, "--stack", stack, "--disc", args.disc]
        if case.get("input"):
            command += ["--input", str(ROOT / case["input"])]
        disabled = args.disable_device if args.disable_device is not None else manifest.get("disable_devices")
        if disabled:
            command += ["--disable-device", ",".join(disabled) if isinstance(disabled, list) else disabled]
        runs.append((case, command))
    return psxruns.check_cases(MANIFEST, manifest, runs, ROOT / "build" / "check-runs",
                               update=args.update, cdda=True)


if __name__ == "__main__":
    sys.exit(main())
