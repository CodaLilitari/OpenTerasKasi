#!/usr/bin/env python3
"""Run the pinned scripted runs (data/runs-us.json) and compare them with the recorded references.

    python -B tools/check_runs.py --exe ../psx-work/motk/extracted/SLUS_005.62 --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue"

Builds the headless runner (tools/build_headless.py, without --run), then runs each case straight
from the built binary into build/check-runs/<case>/. A case passes when the frame (and sound,
where the case asks for it) hashes and the report counters all match data/runs-us.json. The runs
are deterministic, so the same references hold on Windows and Linux; the frames and sound
themselves are game material and stay under build/, only their hashes are committed.

--native checks the independent standalone C pins in data/native-runs-us.json. The opening
movies do not run in this player. Input times from the title onward stay fixed.

--installed runs the cases on the player that the launcher built on this computer instead, for trying a
release's package. It needs no other option, and leaves out the sound, which goes to a silent device.

--update records the values just produced as the new references (after an intended behaviour
change; say why in the commit) only when every selected case completes. --case NAME runs one
case. Exit status 0 when every case run matches (or was recorded).
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "runs-us.json"
sys.path.insert(0, str(ROOT / "tools"))
import build_headless  # noqa: E402
import native_input  # noqa: E402

psxruns = build_headless.runner_tools()
parse_report = psxruns.parse_report


def replay_file(case: dict, native_keys: Path | None) -> str:
    if not case.get("input"):
        return os.devnull
    path = ROOT / case["input"]
    return str(native_input.without_logos(path, native_keys) if native_keys is not None else path)


def installed_runs(cases: list[dict], disc: dict, native_keys: Path | None = None) -> list[tuple[dict, list[str]]]:
    """The cases for the player in the launcher's `game` folder, which becomes the current folder."""
    sys.path.insert(0, str(ROOT / "launcher"))
    import setup_game
    game = setup_game.home() / "game"
    if not (game / "ready.json").is_file():
        raise SystemExit(f"no installed game in {game}: set it up with the launcher first")
    if native_keys is None and not (game / setup_game.player(setup_game.TARGETS[0])).is_file():
        raise SystemExit("Classic is missing. Use --installed --native, or launch Classic once to build it.")
    if native_keys is not None and not (game / setup_game.native_player()).is_file():
        raise SystemExit("Native C is missing. Set up the game with a launcher that includes it.")
    print(f"checking the player in {game}", flush=True)
    os.chdir(game)
    os.environ.update(SDL_VIDEO_DRIVER="dummy", SDL_AUDIO_DRIVER="dummy")
    runs = []
    for case in cases:
        command = setup_game.player_command(game, disc, setup_game.TARGETS[0]) + ["--renderer", "cpu", "--unthrottled"]
        if native_keys is not None:
            command[0] = game / setup_game.native_player()
        command += ["--input", replay_file(case, native_keys)]
        expected = {key: value for key, value in case["expected"].items() if key != "sound_sha256"}
        runs.append((dict(case, sound=False, expected=expected), [str(part) for part in command]))
    return runs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exe", help="the boot executable extracted from your disc (SLUS_005.62)")
    parser.add_argument("--disc", help="your disc's .cue sheet (or Track 01 .bin)")
    parser.add_argument("--installed", action="store_true", help="check the player that the launcher built instead")
    engine = parser.add_mutually_exclusive_group()
    engine.add_argument("--port", action="store_true", help="compare mixed-mode timing against the Classic pins")
    engine.add_argument("--native", action="store_true", help="check standalone C, including on --installed")
    parser.add_argument("--case", help="run only this case")
    parser.add_argument("--disable-device", help="comma-separated device models to switch off (overrides manifest)")
    parser.add_argument("--update", action="store_true", help="record the produced values as the references")
    args = parser.parse_args(argv)
    if args.installed and (args.exe or args.disc or args.disable_device or args.update or args.port):
        parser.error("--installed goes with --case and --native only")
    if args.port and args.update:
        parser.error("--port cannot replace the reference hashes")
    if not args.installed and not (args.exe and args.disc):
        parser.error("give --exe and --disc, or --installed")

    if args.native:
        with tempfile.TemporaryDirectory(prefix="otk-inputs-") as directory:
            return run(args, ROOT / "data/native-runs-us.json", Path(directory).resolve())
    return run(args, MANIFEST, None)


def run(args: argparse.Namespace, manifest_path: Path, keys: Path | None) -> int:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cases = manifest["cases"]
    if args.case:
        cases = [c for c in cases if c["name"] == args.case]
        if not cases:
            print(f"no case named {args.case} in {manifest_path}")
            return 2

    disc = json.loads((ROOT / "data" / "disc-us.json").read_text(encoding="utf-8"))
    if args.installed:
        out = build_headless.build_paths(False, args.native)[1] / "check-installed"
        return psxruns.check_cases(manifest_path, manifest, installed_runs(cases, disc, keys), out,
                                   update=False, cdda=True)

    _, directory = build_headless.build_paths(args.port, args.native)
    build = subprocess.run([sys.executable, "-B", str(ROOT / "tools" / "build_headless.py"),
                            "--exe", args.exe, "--disc", args.disc, *(["--native"] if args.native else ["--port"] if args.port else [])])
    if build.returncode != 0:
        return build.returncode

    binary = directory / ("motk-headless.exe" if platform.system() == "Windows" else "motk-headless")
    stack = "0x" + ((disc.get("system_cnf") or {}).get("STACK")
                    or f"{int(disc['boot']['s_addr'], 16) - 0xF0:08x}")

    runs = []
    for case in cases:
        command = [str(binary), args.exe, "--stack", stack, "--disc", args.disc]
        if case.get("input"):
            command += ["--input", replay_file(case, keys)]
        disabled = args.disable_device if args.disable_device is not None else manifest.get("disable_devices")
        if disabled:
            command += ["--disable-device", ",".join(disabled) if isinstance(disabled, list) else disabled]
        runs.append((case, command))
    return psxruns.check_cases(manifest_path, manifest, runs, directory / "check-runs",
                               update=args.update, cdda=True)


if __name__ == "__main__":
    sys.exit(main())
