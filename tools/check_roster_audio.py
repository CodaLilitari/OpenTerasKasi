#!/usr/bin/env python3
"""Check an installed JK roster, optionally through the headless game's real mixer.

No assets are copied. Give --keep a directory outside the checkout for a local
listening copy of the full game mix, frame, report and event log.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import wave

import native_input

ROOT = Path(__file__).resolve().parents[1]
OWN = 128
MAX_BANK = 64 << 20
SLOTS = set(range(8))
HEADER = ("id", "name", "group", "template", "ambient_rgb", "saber_rgb", "flags")


def require(ok: object, message: str) -> None:
    if not ok:
        raise ValueError(message)


def read_file(path: Path) -> bytes:
    require(path.stat().st_size <= MAX_BANK, f"{path.name} is too large")
    return path.read_bytes()


def bank(data: bytes) -> dict[int, list[tuple[int, int]]]:
    """Describe each playable take using only its sample rate and frame count."""
    magic, ver, size, rows = struct.unpack_from("<4s3I", data)
    first = 16 + rows * 24
    require(magic == b"OSND" and ver == 1 and size == len(data) and 0 < rows <= 256 and first <= size,
            "invalid sounds.bin header")
    slots: dict[int, list[tuple[int, int]]] = {}
    previous, left = -1, 0
    for slot, rate, frames, volume, at, turns in struct.iter_unpack("<6I", data[16:first]):
        require(0 < rate and frames and 0 < volume <= 1024 and at % 2 == 0 and first <= at <= size - frames * 2,
                f"bad sample in slot {slot}")
        if left:
            require(slot == previous and turns == left, f"broken take order at slot {slot}")
        else:
            require(slot not in slots and turns, f"repeated or empty group at slot {slot}")
        previous, left = slot, turns - 1
        require(any(memoryview(data)[at:at + frames * 2]), f"silent take in slot {slot}")
        slots.setdefault(slot, []).append((rate, frames))
    require(not left, "missing last take")
    return slots


def overlay(data: bytes, budget: int | None) -> tuple[set[int], int]:
    magic, ver, mode, count, size = struct.unpack_from("<4s4I", data)
    start = 20 + count * 20
    require(magic == b"OWSF" and ver == 1 and mode == 1 and 0 < count <= 32 and start + size == len(data),
            "invalid voice.bin header")
    require(budget is None or size <= budget, "voice payload exceeds the template budget")
    slots: set[int] = set()
    for slot, at, length, volume, rate in struct.iter_unpack("<5I", data[20:start]):
        require(slot not in slots and slot in SLOTS and length and rate and volume and at % 16 == length % 16 == 0
                and at + length <= size, f"bad voice overlay at slot {slot}")
        slots.add(slot)
    return slots, size


def referenced(arms: bytes, moves: bytes) -> set[int]:
    """Every sound number reached from OARM shots and OMOV start/parry rows."""
    magic, version, size, count = struct.unpack_from("<4s3I", arms)
    start, end = struct.unpack_from("<2I", arms, 28)
    require(magic == b"OARM" and version == 1 and size == len(arms) and start == 44 and
            start + count * 156 == end <= size, "invalid arms.bin shot table")
    refs: set[int] = set()
    for shot in range(start, end, 156):
        for n in struct.unpack_from("<4i", arms, shot + 33 * 4):
            require(n >= -1, "invalid shot sound")
            if n != -1:
                refs.add(OWN + n)
    magic, version, size = struct.unpack_from("<4s2I", moves)
    start, length = struct.unpack_from("<2I", moves, 92)
    require(magic == b"OMOV" and version == 2 and size == len(moves) and length % 8 == 0 and
            (not length or 100 <= start <= size - length), "invalid moves.bin string table")
    for _, button, number, _ in struct.iter_unpack("<4H", moves[start:start + length]):
        if button in (0, 0x8000) and number != 0xffff:
            refs.add(OWN + number)
    return refs


def audit(pack: Path) -> dict:
    manifest = pack / "manifest.json"
    budgets = {}
    if manifest.exists():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        budgets = {item["spec"]["id"]: item.get("voice_budget") for item in data["fighters"]}
    result = {}
    with (pack / "roster.tsv").open(encoding="utf-8") as src:
        rows = csv.reader((line for line in src if not line.startswith("#") and line.strip()), delimiter="\t")
        require(tuple(next(rows, ())) == HEADER, "invalid roster header")
        for row in rows:
            require(len(row) == len(HEADER), "invalid roster row")
            name, flags = row[0], int(row[-1], 0)
            require(re.fullmatch(r"[a-zA-Z0-9_-]+", name) and name not in result, "invalid or duplicate fighter id")
            folder = pack / "fighters" / name
            try:
                slots = bank(read_file(folder / "sounds.bin"))
                refs = referenced(read_file(folder / "arms.bin"), read_file(folder / "moves.bin"))
                require(not refs.difference(slots), f"missing sound slots {sorted(refs.difference(slots))}")
                voices = SLOTS.intersection(slots)
                used = 0
                if flags & 2:
                    compact, used = overlay(read_file(folder / "voice.bin"), budgets.get(name))
                    require(voices == compact, "PCM and voice overlay use different vocal slots")
                result[name] = dict(slots=slots, voice_slots=len(voices), overlay_bytes=used, effects=len(refs))
            except (OSError, ValueError, struct.error) as exc:
                raise ValueError(f"{name}: {exc}") from exc
    require(result, "empty roster")
    return result


def trace(log: str, slots: dict[int, list[tuple[int, int]]], side: int = 0) -> list[dict[str, int]]:
    events = []
    for line in log.splitlines():
        if not line.startswith("roster-audio play "):
            continue
        event = {k: int(v) for k, v in (p.split("=") for p in line.split()[2:])}
        if event["side"] != side:
            continue
        group = slots.get(event["slot"], [])
        take = event["take"]
        require(0 <= take < len(group) and group[take] == (event["rate"], event["samples"]),
                f"unmatched fighter sample at frame {event['frame']}")
        require(event["handle"] > 0 and max(event["left"], event["right"]) > 0,
                f"silent or rejected sample at frame {event['frame']}")
        events.append(event)
    require(events, f"no mixer events for player {side + 1} (check the build and selectors)")
    return events


def inputs(name: str, roster: Path, installed: dict | None = None) -> tuple[int, list[str]]:
    """Same inputs for real playback and comparison at equal virtual time."""
    powered = name == "jerec"
    script = "roster-powers.txt" if powered else "roster-weapon.txt"
    frames = 2390 if powered else 2820
    other = "kyle_katarn" if name != "kyle_katarn" else "jerec"
    if installed is not None and other not in installed:
        other = next((key for key in installed if key != name), "dv")
    command = ["--disable-device", "sio0,cdrom,gpu,mdec,spu,dma,irq,timers", "--input", str(ROOT / "runs" / script),
               "--option", f"roster={roster}", "--option", f"roster_fight={name},{other}",
               "--option", "roster_audio_trace=1", "--frames", str(frames)]
    if powered:
        # Make the two power moves affordable without editing the fighter or the saved game.
        command += ["--poke", "1900:0x800ac278=0x1000", "--poke", "2080:0x800ac278=0x1000"]
    return frames, command


def replay(args: argparse.Namespace, name: str, fighters: dict, work: Path) -> list[dict[str, int]]:
    fighter = fighters[name]
    frames, buttons = inputs(name, args.roster, fighters)
    report, wav = work / f"{name}.report", work / f"{name}.wav"
    command = [str(args.binary), str(args.exe), "--disc", str(args.disc), "--stack", "0x801fff00",
               *buttons, "--report", str(report)]
    if args.native:
        pos = command.index("--input") + 1
        command[pos] = str(native_input.without_logos(Path(command[pos]), work))
    watch = work / f"{name}.mode"
    command += ["--watch", f"{watch.name}:0x800ac298"]
    if args.solo:
        command += ["--option", "roster_audio_solo=1"]
    if args.keep:
        command += ["--sound", str(wav), "--frame", str(work / f"{name}.ppm")]
    run = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=300, cwd=work)
    if args.keep:
        (work / f"{name}.log").write_text(run.stderr, encoding="utf-8")
    require(run.returncode in (0, 6) and report.is_file() and
            f"{frames} frames run" in report.read_text(errors="replace"), f"{name} did not finish. {run.stderr[-400:]}")
    # Getting a sound is not enough. Holding Start through the wrong
    # title sequence silently runs the moves against an Arcade opponent.
    mode = watch.read_text(encoding="ascii").splitlines()
    require(mode and (int(mode[-1].split()[1], 16) & 255) == 4, f"{name}: expected Practice mode")
    events = trace(run.stderr, fighter["slots"])
    if args.keep:
        with wave.open(str(wav), "rb") as sound:
            require(sound.getnframes() > 0 and sound.getframerate() == 44100, "bad mixer recording")
    return events


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--replay", action="append", metavar="ID", help="repeat for several IDs, or give all")
    parser.add_argument("--binary", type=Path, help="headless executable built with roster_audio_trace")
    parser.add_argument("--exe", type=Path, help="US SLUS_005.62")
    parser.add_argument("--disc", type=Path, help="US disc path")
    parser.add_argument("--keep", type=Path, help="new external folder for local reports, pictures and audio")
    parser.add_argument("--native", action="store_true", help="input for a --native build without movie playback")
    parser.add_argument("--solo", action="store_true", help="hear just the imported sounds in --keep recordings")
    args = parser.parse_args()
    if args.solo and not args.keep:
        parser.error("--solo needs --keep")
    for key in ("roster", "binary", "exe", "disc", "keep"):
        value = getattr(args, key)
        if value is not None:
            setattr(args, key, value.resolve())
    if args.replay and not all((args.binary, args.exe, args.disc)):
        parser.error("--replay needs --binary, --exe and --disc")
    if args.keep and (not args.replay or args.keep.is_relative_to(ROOT) or args.keep.exists()):
        parser.error("--keep needs --replay and a new directory outside the checkout")
    try:
        fighters = audit(args.roster)
        print(f"{len(fighters)} fighters, {sum(f['voice_slots'] for f in fighters.values())} vocal slots, "
              f"{sum(f['effects'] for f in fighters.values())} referenced effects")
        if not args.replay:
            return 0
        selected = list(fighters) if "all" in args.replay else list(dict.fromkeys(args.replay))
        require(all(k in fighters for k in selected), "unknown fighter id")
        if args.keep:
            args.keep.mkdir(parents=True)
        missing = []
        with tempfile.TemporaryDirectory() as scratch:
            for name in selected:
                fighter = fighters[name]
                events = replay(args, name, fighters, args.keep or Path(scratch))
                voices = sum(e["slot"] < 8 for e in events)
                effects = len(events) - voices
                print(f"{name} played {voices} voices and {effects} effects", flush=True)
                if fighter["voice_slots"] and not voices:
                    missing.append(f"{name} played no voice")
                if not effects:
                    missing.append(f"{name} played no weapon or contact effect")
        require(not missing, ", ".join(missing))
    except (OSError, ValueError, KeyError, struct.error, subprocess.TimeoutExpired, wave.Error) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
