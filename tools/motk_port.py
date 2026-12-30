#!/usr/bin/env python3
"""Compare OpenTerasKasi's C routines with the US game from your own disc.

    python3 -B tools/motk_port.py setup --us /path/to/SLUS_005.62 /path/to/disc.cue
    python3 -B tools/motk_port.py coverage
    python3 -B tools/motk_port.py picks --roster /path/to/roster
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
    for case in manifest["cases"]:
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


def picks(argv: list[str]) -> int:
    """Use the actual picker, including undo and a cross-page practice opponent."""
    import check_roster_audio as audio
    from port.check import folder_of

    parser = argparse.ArgumentParser(prog="tools/motk_port.py picks")
    parser.add_argument("--roster", required=True, type=Path)
    args = parser.parse_args(argv)
    folder = args.roster.expanduser().resolve(strict=True)
    user = files()
    roster = audio.audit(folder)
    if not {"bossk", "jerec"} <= set(roster):
        parser.error("use the standard Jedi Knight roster with Jerec and Bossk")
    frames = 2980
    options = [user["exe"], "--disc", user["disc"], "--stack", "0x" + DISC["system_cnf"]["STACK"],
               "--waits", "0", "--frames", str(frames), "--input", str(ROOT / "runs/roster-select.txt"),
               "--option", "roster=" + str(folder), "--option", "roster_audio_trace=1",
               "--option", "roster_select_trace=1"]
    edition = dataclasses.replace(US, runs=lambda: [("jk-picks", options)])
    game = dataclasses.replace(GAME, editions=(edition,))
    result = port.main(game, ["runs", "--sound", "--jobs", "1"])
    if result:
        return result
    logs = folder_of(game, edition) / "follow"
    expected = [
        "page 1 cursors 0 8", "confirm 0 0 1 jerec", "undo 0 0", "confirm 0 0 1 jerec",
        "page 2 cursors 1 1", "confirm 1 0 1 bossk", "fight 0 jerec", "fight 1 bossk",
    ]
    streams = []
    for stem in ("jk-picks-reference", "jk-picks"):
        if f"{frames} frames run" not in (logs / (stem + ".report")).read_text(errors="replace"):
            raise SystemExit(f"{stem} did not reach frame {frames}")
        text = (logs / (stem + ".log")).read_text(errors="replace")
        events = [line for line in text.splitlines() if line.startswith("roster-select ")]
        if events != ["roster-select " + step for step in expected]:
            raise SystemExit(f"unexpected selection in {stem}: {events}")
        p1, p2 = (audio.trace(text, roster[key]["slots"], side) for side, key in enumerate(("jerec", "bossk")))
        if not any(e["slot"] == 132 for e in p1) or not any(e["slot"] in (3, 4) for e in p2):
            raise SystemExit(f"{stem} missed the special or a dummy hit reaction")
        streams.append([line for line in text.splitlines() if line.startswith("roster-audio play ")])
    if streams[0] != streams[1]:
        raise SystemExit("different sound events after picking Jerec and Bossk")
    print(f"Matched page changes, undo, Jerec ({len(p1)} starts) and Bossk ({len(p2)} starts)")
    return 0


if __name__ == "__main__":
    outside_checkout(WORK)
    if sys.argv[1:2] == ["picks"]:
        sys.exit(picks(sys.argv[2:]))
    if sys.argv[1:2] == ["fights"]:
        sys.exit(fights(sys.argv[2:]))
    sys.exit(setup(sys.argv[2:]) if sys.argv[1:2] == ["setup"] else port.main(GAME))
