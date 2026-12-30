#!/usr/bin/env python3
"""Compare OpenTerasKasi's C routines with the US game from your own disc.

    python3 -B tools/motk_port.py setup --us /path/to/SLUS_005.62 /path/to/disc.cue
    python3 -B tools/motk_port.py coverage
    python3 -B tools/motk_port.py picks --roster /path/to/roster
    python3 -B tools/motk_port.py picks --roster /path/to/roster --native
    python3 -B tools/motk_port.py capture --jobs 1
    python3 -B tools/motk_port.py fights --roster /path/to/roster jerec bossk

OTK_PORT_WORK selects a private work directory outside the checkout. See
docs/port.md and psyq-recomp/docs/port.md for the other comparison commands.
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_headless as headless  # noqa: E402

ROOT, KIT = headless.ROOT, headless.toolkit()
sys.path.insert(0, str(KIT / "tools"))
sys.path.insert(0, str(KIT))
import port  # noqa: E402

WORK = Path(os.getenv("OTK_PORT_WORK") or ROOT.parent / "otk-port-work").expanduser().resolve()
DISC = json.loads((ROOT / "data" / "disc-us.json").read_text(encoding="utf-8"))
NOTE = WORK / "files.json"


def outside_checkout(folder: Path) -> None:
    if any((p / ".git").exists() or p == ROOT for p in (folder, *folder.parents)):
        raise SystemExit("Set OTK_PORT_WORK to a private directory outside Git checkouts.")


def setup(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="tools/motk_port.py setup")
    parser.add_argument("--us", required=True, nargs=2, type=Path, metavar=("EXE", "DISC"),
                        help="SLUS_005.62 and the US disc's CUE or Track 01 BIN")
    exe, disc = (p.expanduser().resolve(strict=True) for p in parser.parse_args(argv).us)
    if not exe.is_file() or hashlib.sha256(exe.read_bytes()).hexdigest() != DISC["boot"]["sha256"]:
        parser.error("The executable must be the US SLUS_005.62.")
    if not disc.is_file() or disc.suffix.lower() not in (".bin", ".cue"):
        parser.error("Supply a US CUE or Track 01 BIN.")
    images = headless.overlays(KIT, str(disc), WORK / "us" / "overlays")
    WORK.mkdir(parents=True, exist_ok=True)
    NOTE.write_text(json.dumps({"exe": str(exe), "disc": str(disc)}, indent=2) + "\n", encoding="utf-8")
    print(f"US boot executable and {len(images)} fighter overlays checked. Private files in {WORK}")
    return 0


def files() -> dict:
    try:
        return json.loads(NOTE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"Use tools/motk_port.py setup --us EXE DISC first. OTK_PORT_WORK is {WORK}") from None


def overlays():
    return headless.overlays(KIT, files()["disc"], WORK / "us" / "overlays")


class CardRun(list):
    """Each replay sees an independent blank card. Never open a player's save."""

    def __iter__(self):
        card = Path(self[-1])
        card.parent.mkdir(parents=True, exist_ok=True)
        blank = card.with_suffix(f".{os.getpid()}.tmp")
        blank.write_bytes(bytes(128 * 1024))
        blank.replace(card)
        return super().__iter__()


def runs() -> list:
    manifest = json.loads((ROOT / "data" / "runs-us.json").read_text(encoding="utf-8"))
    user = files()
    result = []
    # Exercise all four records pages against the disc itself. These extra
    # comparisons do not overwrite the packaged player's pinned checks.
    extra = [{"name": "records-1550", "input": "runs/records.txt", "frames": 1550}]
    for case in manifest["cases"] + extra:
        name = case["name"]
        args = [user["exe"], "--stack", "0x" + DISC["system_cnf"]["STACK"], "--waits", "0",
                "--frames", str(case["frames"]), "--disc", user["disc"],
                "--disable-device", ",".join(manifest["disable_devices"])]
        if case.get("input"):
            args += ["--input", str(ROOT / case["input"])]
        if case.get("card"):
            args = CardRun([*args, "--card", str(WORK / "us" / "cards" / f"{name}.mcd")])
        result.append((name, args))
    return result


def sources() -> list[Path]:
    return [*(KIT / "runtime" / name for name in headless.RUNTIME_SOURCES), *sorted((ROOT / "src").glob("*.c"))]


# _start at 80065a44 follows the game's code. Its gp setup at 80065ac0
# loads 800b0000 and adds the signed immediate ae04. PutDispEnv shows a frame.
US = port.Edition(name="us", exe_sha256=DISC["boot"]["sha256"], config="config/slus_00562.json",
                  code=((0x80010000, 0x80065A44),), gp=0x800AAE04,
                  exe=lambda: Path(files()["exe"]), overlays=overlays, runs=runs, shows=(0x8006F1DC,))
GAME = port.Game(name="OpenTerasKasi", root=ROOT, script="tools/motk_port.py", work=WORK,
                 sources=sources, editions=(US,))


def fights(argv: list[str]) -> int:
    """Use the same clock on both sides. Compare a fresh reference for every user pack."""
    import check_roster_audio as audio
    from port.check import folder_of

    parser = argparse.ArgumentParser(prog="tools/motk_port.py fights")
    parser.add_argument("--roster", required=True, type=Path)
    parser.add_argument("--jobs", default=1, type=int)
    parser.add_argument("fighter", nargs="+", help="one or more fighter IDs, or all")
    args = parser.parse_args(argv)
    folder = args.roster.expanduser().resolve(strict=True)
    roster = audio.audit(folder)
    fighters = list(roster) if "all" in args.fighter else list(dict.fromkeys(args.fighter))
    if not all(key in roster for key in fighters):
        parser.error("unknown fighter id")
    user = files()
    base = [user["exe"], "--disc", user["disc"], "--stack", "0x" + DISC["system_cnf"]["STACK"]]
    cases = [("jk-" + name, base + audio.inputs(name, folder, roster)[1]) for name in fighters]
    edition = dataclasses.replace(US, runs=lambda: cases)
    game = dataclasses.replace(GAME, editions=(edition,))
    result = port.main(game, ["runs", "--sound", "--jobs", str(args.jobs)])
    if result:
        return result
    logs = folder_of(game, edition) / "follow"
    for name in fighters:
        frames = audio.inputs(name, folder, roster)[0]
        streams = []
        for ending in ("-reference", ""):
            stem = "jk-" + name + ending
            report = (logs / (stem + ".report")).read_text(errors="replace")
            if f"{frames} frames run" not in report:
                raise SystemExit(f"{stem} did not reach frame {frames}")
            text = (logs / (stem + ".log")).read_text(errors="replace")
            audio.trace(text, roster[name]["slots"])
            streams.append([line for line in text.splitlines() if line.startswith("roster-audio play ")])
        if streams[0] != streams[1]:
            raise SystemExit(f"{name} had different imported sound events")
        print(f"{name} matched {len(streams[0])} mixer starts across both sides")
    return 0


def native_picks(cases: list[tuple[str, list[str]]]) -> Path:
    """Run the two menu scripts on a build with no translation or forced IDs."""
    import native_input

    logs = WORK / "us/native-picks"
    logs.mkdir(parents=True, exist_ok=True)
    binary = headless.build_paths(False, True)[1] / ("motk-headless.exe" if os.name == "nt" else "motk-headless")
    if not binary.is_file():
        raise SystemExit(f"Build tools/build_headless.py --native first. Missing {binary}")
    for case, options in cases:
        report = logs / (case + ".report")
        report.unlink(missing_ok=True)
        command = [str(binary), *options, "--report", str(report)]
        first = command.index("--input") + 1
        command[first] = str(native_input.without_logos(Path(command[first]), logs))
        if "--disable-device" not in command:
            command += ["--disable-device", "sio0,cdrom,gpu,mdec,spu,dma,irq,timers"]
        with (logs / (case + ".log")).open("wb") as log:
            run = subprocess.run(command, cwd=logs, stdout=log, stderr=subprocess.STDOUT, timeout=420)
        if run.returncode != 6 or not report.is_file():
            raise SystemExit(f"{case} stopped early. See {logs / (case + '.log')}")
    return logs


def picks(argv: list[str]) -> int:
    """Use the actual picker and both controller ports. No forced match IDs."""
    import check_roster_audio as audio
    from port.check import folder_of

    parser = argparse.ArgumentParser(prog="tools/motk_port.py picks")
    parser.add_argument("--roster", required=True, type=Path)
    parser.add_argument("--case", choices=["practice", "versus", "both"], default="both")
    parser.add_argument("--native", action="store_true", help="exercise the standalone C player without a reference")
    args = parser.parse_args(argv)
    folder = args.roster.expanduser().resolve(strict=True)
    user = files()
    roster = audio.audit(folder)
    base = [user["exe"], "--disc", user["disc"], "--stack", "0x" + DISC["system_cnf"]["STACK"],
            "--waits", "0", "--option", "roster=" + str(folder), "--option", "roster_audio_trace=1",
            "--option", "roster_select_trace=1"]
    cases = []
    if args.case != "versus":
        cases.append(("jk-picks", base + ["--frames", "2980", "--input", str(ROOT / "runs/roster-select.txt")]))
    if args.case != "practice":
        devices = json.loads((ROOT / "data/runs-us.json").read_text(encoding="utf-8"))["disable_devices"]
        cases.append(("jk-versus", base + ["--frames", "6980", "--disable-device", ",".join(devices),
                                           "--input", str(ROOT / "runs/roster-vs-p1.txt"),
                                           "--input2", str(ROOT / "runs/roster-vs-p2.txt")]))
    opponents = {"jk-picks": "bossk", "jk-versus": "maw"}
    for case, _ in cases:
        if not {"jerec", opponents[case]} <= set(roster):
            parser.error("use the standard Jedi Knight roster for the recorded selections")
    if args.native:
        logs = native_picks(cases)
    else:
        edition = dataclasses.replace(US, runs=lambda: cases)
        game = dataclasses.replace(GAME, editions=(edition,))
        result = port.main(game, ["runs", "--sound", "--jobs", "1"])
        if result:
            return result
        logs = folder_of(game, edition) / "follow"
    for case, options in cases:
        opponent = opponents[case]
        frames = options[options.index("--frames") + 1]
        streams = []
        for stem in ([case] if args.native else [case + "-reference", case]):
            if f"{frames} frames run" not in (logs / (stem + ".report")).read_text(errors="replace"):
                raise SystemExit(f"{stem} did not reach frame {frames}")
            text = (logs / (stem + ".log")).read_text(errors="replace")
            events = [line.removeprefix("roster-select ") for line in text.splitlines()
                      if line.startswith("roster-select ")]
            p1, p2 = (audio.trace(text, roster[key]["slots"], side) for side, key in enumerate(("jerec", opponent)))
            wanted = ["page 1 cursors 0 8", "confirm 0 0 1 jerec"]
            if case == "jk-picks":
                wanted += ["undo 0 0", "confirm 0 0 1 jerec", "page 2 cursors 1 1",
                           "confirm 1 0 1 bossk", "fight 0 jerec", "fight 1 bossk"]
                if not any(e["slot"] == 132 for e in p1):
                    raise SystemExit(f"{stem} missed the special attack")
            else:
                wanted += ["confirm 1 0 8 maw", "fight 0 jerec", "fight 1 maw", "confirm 0 0 1 -"]
                messages = [line.split(" frame=")[0] for line in text.splitlines() if line.startswith("roster-bout ")]
                round_events = ["message 2", "message 11", "message 3", "message 7", "wins jerec"]
                if messages != ["roster-bout " + event for event in ["select 3", *round_events, *round_events, "select 3"]]:
                    raise SystemExit(f"{stem} missed a ring-out, custom win or rematch: {messages}")
            if events != wanted or not any(e["slot"] in (3, 4) for e in p2):
                raise SystemExit(f"unexpected selection or missing P2 hit reaction in {stem}: {events}")
            streams.append([line for line in text.splitlines() if line.startswith(("roster-audio play ", "roster-bout "))])
        if not args.native and streams[0] != streams[1]:
            raise SystemExit(f"{case} had different message timing or imported sounds")
        result_text = "native selection and messages OK" if args.native else "matched selection and messages"
        print(f"{case}: {result_text}, Jerec ({len(p1)} starts), {opponent} ({len(p2)} starts)")
    return 0


if __name__ == "__main__":
    outside_checkout(WORK)
    if sys.argv[1:2] == ["picks"]:
        sys.exit(picks(sys.argv[2:]))
    if sys.argv[1:2] == ["fights"]:
        sys.exit(fights(sys.argv[2:]))
    sys.exit(setup(sys.argv[2:]) if sys.argv[1:2] == ["setup"] else port.main(GAME))
