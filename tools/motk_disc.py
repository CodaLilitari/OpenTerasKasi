#!/usr/bin/env python3
"""Check a disc image of Star Wars: Masters of Teräs Käsi against the US disc this project is built for.

Read-only; standard library only; Python 3.10 or newer. Uses psyq-recomp's
psxdisc.py from the submodule (or from a psyq-recomp checkout beside this one).

    python -B tools/motk_disc.py check "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue"

It hashes Track 01, SLUS_005.62 and FILE.WFF (and, with --audio, all 16 CD-DA
audio tracks) and compares them with data/disc-us.json. Exit status 0 when
everything matches.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for candidate in (os.path.join(ROOT, "psyq-recomp", "tools"), os.path.join(ROOT, "..", "psyq-recomp", "tools")):
    if os.path.exists(os.path.join(candidate, "psxdisc.py")):
        sys.path.insert(0, candidate)
        break
try:
    import psxdisc  # noqa: E402
except ImportError:
    sys.exit("psyq-recomp not found: run `git submodule update --init` (or keep a psyq-recomp checkout beside this one)")


def load_reference() -> dict:
    with open(os.path.join(ROOT, "data", "disc-us.json"), encoding="utf-8") as handle:
        return json.load(handle)


def check(image: str, check_audio: bool = False) -> int:
    reference = load_reference()
    failures = 0

    def report(label: str, got: str, want: str) -> None:
        nonlocal failures
        ok = got == want
        failures += 0 if ok else 1
        print(f"{'ok  ' if ok else 'FAIL'} {label:<22} {got}" + ("" if ok else f"  (expected {want})"))

    with psxdisc.Disc(image) as disc:
        track = disc.track
        hashes = psxdisc.file_hashes(track.path, track.start * track.sector_size, track.sectors * track.sector_size)
        report("track 01 mode", track.mode, reference["image"]["mode"])
        report("track 01 sectors", str(track.sectors), str(reference["image"]["sectors"]))
        report("track 01 SHA-256", hashes["sha256"], reference["image"]["sha256"])
        boot = disc.read_file(disc.find(reference["boot"]["path"]))
        report("SLUS_005.62 SHA-256", hashlib.sha256(boot).hexdigest(), reference["boot"]["sha256"])
        archive = disc.read_file(disc.find(reference["archive"]["path"]))
        report("FILE.WFF SHA-256", hashlib.sha256(archive).hexdigest(), reference["archive"]["sha256"])
        if check_audio:
            by_num = {t.number: t for t in disc.tracks if not t.is_data}
            for want in reference.get("audio", []):
                num = want["track"]
                t = by_num.get(num)
                if t is None:
                    report(f"track {num:02d} audio", "missing", want["sha256"])
                    continue
                th = psxdisc.file_hashes(t.path, t.start * t.sector_size, t.sectors * t.sector_size)
                report(f"track {num:02d} SHA-256", th["sha256"], want["sha256"])
    print("matches the US disc" if not failures else f"{failures} difference(s): not the disc this project is built for")
    return 0 if not failures else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("check", help="compare an image with data/disc-us.json")
    p.add_argument("image", help="a .cue sheet, or Track 01 .bin")
    p.add_argument("--audio", action="store_true", help="also verify the 16 CD-DA audio tracks")
    args = parser.parse_args(argv)
    try:
        return check(args.image, check_audio=args.audio)
    except (psxdisc.DiscError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
