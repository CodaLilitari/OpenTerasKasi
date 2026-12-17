#!/usr/bin/env python3
"""Run the pinned scripted runs (data/runs-us.json) and compare them with the recorded references.

    python -B tools/check_runs.py --exe ../psx-work/motk/extracted/SLUS_005.62 --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue"

Builds the headless runner (tools/build_headless.py, without --run), then runs each case straight
from the built binary into build/check-runs/<case>/. A case passes when the frame (and sound,
where the case asks for it) hashes and the report counters all match data/runs-us.json. The runs
are deterministic, so the same references hold on Windows and Linux; the frames and sound
themselves are game material and stay under build/, only their hashes are committed.

--update records the values just produced as the new references (after an intended behaviour
change; say why in the commit). --case NAME runs one case. Exit status 0 when every case run
matches (or was recorded).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "runs-us.json"
FIELDS = ["stop", "cycles", "sectors_read", "xa_played", "cdda_played",
          "macroblocks", "samples_mixed", "voices_keyed"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_report(text: str) -> dict:
    out: dict = {}
    m = re.search(r"^stop: (.*?) at [0-9a-f]+", text, re.M)
    out["stop"] = m.group(1) if m else "?"
    m = re.search(r"virtual time: (\d+) cycles, (\d+) frames", text)
    out["cycles"] = int(m.group(1)) if m else -1
    m = re.search(r"CD-ROM: (\d+) sectors read, (\d+) XA audio sectors played(?: \(direct disc\))?(?:, (\d+) CD-DA sectors played)?", text)
    out["sectors_read"] = int(m.group(1)) if m else -1
    out["xa_played"] = int(m.group(2)) if m else -1
    out["cdda_played"] = int(m.group(3)) if (m and m.group(3)) else 0
    m = re.search(r"MDEC: (\d+) macroblocks decoded", text)
    out["macroblocks"] = int(m.group(1)) if m else -1
    m = re.search(r"SPU: (\d+) samples mixed, (\d+) voices keyed on", text)
    out["samples_mixed"] = int(m.group(1)) if m else -1
    out["voices_keyed"] = int(m.group(2)) if m else -1
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exe", required=True, help="the boot executable extracted from your disc (SLUS_005.62)")
    parser.add_argument("--disc", required=True, help="your disc's .cue sheet (or Track 01 .bin)")
    parser.add_argument("--case", help="run only this case")
    parser.add_argument("--disable-device", help="comma-separated device models to switch off (overrides manifest)")
    parser.add_argument("--update", action="store_true", help="record the produced values as the references")
    args = parser.parse_args()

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

    failures = 0
    for case in cases:
        out = ROOT / "build" / "check-runs" / case["name"]
        out.mkdir(parents=True, exist_ok=True)
        command = [str(binary), args.exe, "--stack", stack, "--disc", args.disc,
                   "--frames", str(case["frames"]), "--frame", str(out / "frame.ppm"),
                   "--report", str(out / "report.txt")]
        if case.get("input"):
            command += ["--input", str(ROOT / case["input"])]
        if case.get("sound"):
            command += ["--sound", str(out / "sound.wav")]
        disabled = args.disable_device if args.disable_device is not None else manifest.get("disable_devices")
        if disabled:
            command += ["--disable-device", ",".join(disabled) if isinstance(disabled, list) else disabled]
        result = subprocess.run(command, capture_output=True, text=True)

        got = parse_report((out / "report.txt").read_text(encoding="utf-8", errors="replace"))
        got["frame_sha256"] = sha256(out / "frame.ppm") if (out / "frame.ppm").exists() else "missing"
        if case.get("sound"):
            got["sound_sha256"] = sha256(out / "sound.wav") if (out / "sound.wav").exists() else "missing"
        if result.returncode not in (1, 2, 5, 6):
            got["stop"] = f"exit {result.returncode}: {got['stop']}"

        if args.update:
            case["expected"] = got
            print(f"{case['name']}: recorded ({got['cycles']} cycles, frame {got['frame_sha256'][:12]}...)")
            continue
        expected = case.get("expected")
        if not expected:
            print(f"{case['name']}: FAIL (no references recorded; run with --update once)")
            failures += 1
            continue
        diffs = [f"{f}: expected {expected.get(f)!r}, got {got.get(f)!r}"
                 for f in FIELDS + ["frame_sha256"] + (["sound_sha256"] if case.get("sound") else [])
                 if expected.get(f) != got.get(f)]
        if diffs:
            failures += 1
            print(f"{case['name']}: FAIL")
            for d in diffs:
                print(f"  {d}")
        else:
            print(f"{case['name']}: ok ({got['cycles']} cycles, {case['frames']} frames)")

    if args.update:
        MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {MANIFEST.relative_to(ROOT)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
