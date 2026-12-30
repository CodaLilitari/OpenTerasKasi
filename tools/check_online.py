#!/usr/bin/env python3
"""End-to-end 2-process online multiplayer verification for OpenTerasKasi (US SLUS-00562).

Launches two independent headless processes (Host Player 1 + Guest Player 2) over real
localhost UDP, driving a full 2-player Versus match (Han Solo vs. Boba Fett) across:
  1. Direct P2P UDP (--host / --join) with simulated internet latency (PSX_NET_LAG), and
  2. NAT-friendly UDP Relay (--relay / --room) routed through tools/lobby_server.py.

Verifies for both transports:
  - 0 desyncs reported by runtime/net.c
  - 100% bit-identical 30-frame full-machine state fingerprints (--net-log)
  - 100% byte-for-byte identical final rendered Versus frames (host.ppm == guest.ppm)

Usage:
    python3 -B tools/check_online.py --exe ../psx-work/motk/extracted/SLUS_005.62 \\
        --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue"
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import tempfile
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_headless  # noqa: E402
import lobby_server  # noqa: E402
import native_input  # noqa: E402

build_headless.runner_tools()  # use the same toolkit as check_runs
import psxonline  # noqa: E402

parse_net_report = psxonline.parse_net_report
run_match = partial(psxonline.run_match, relay_factory=lobby_server.LobbyRelayServer)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exe", required=True, help="path to extracted SLUS_005.62")
    parser.add_argument("--disc", required=True, help="path to US MotK .cue or Track 01 .bin")
    parser.add_argument("--frames", type=int, default=1780, help="frames per match (minimum 30, default 1780)")
    parser.add_argument("--delay", type=int, default=4, help="input delay in frames (default 4)")
    parser.add_argument("--lag", default="25:5", help="PSX_NET_LAG one-way MS[:JITTER] (default 25:5)")
    parser.add_argument("--disable-device", default="sio0,cdrom,gpu,mdec,spu,dma,irq,timers")
    parser.add_argument("--save-frame", help="save verified online 2P Versus PPM frame here")
    engine = parser.add_mutually_exclusive_group()
    engine.add_argument("--port", action="store_true", help="use the mixed comparison build for both players")
    engine.add_argument("--native", action="store_true", help="use the native C player at both ends")
    args = parser.parse_args(argv)

    disc_meta = json.loads((ROOT / "data" / "disc-us.json").read_text(encoding="utf-8"))
    stack = (disc_meta.get("system_cnf") or {}).get("STACK") or "801ffff0"
    suffix = ".exe" if platform.system() == "Windows" else ""
    _, directory = build_headless.build_paths(args.port, args.native)
    binary = directory / f"motk-headless{suffix}"
    if not binary.exists():
        raise SystemExit(f"missing {binary}: run tools/build_headless.py first")

    if args.native:
        with tempfile.TemporaryDirectory(prefix="tk-online-") as keys:
            return matches(args, binary, stack, Path(keys))
    return matches(args, binary, stack)


def matches(args: argparse.Namespace, binary: Path, stack: str, keys: Path | None = None) -> int:
    p1 = ROOT / "runs" / "online-p1.txt"
    if keys is not None:
        p1 = native_input.without_logos(p1, keys)
    p2 = ROOT / "runs" / "online-p2.txt"
    save_ppm = Path(args.save_frame) if args.save_frame else None

    for mode in ("direct", "relay"):
        try:
            res = run_match(
                binary, Path(args.exe), Path(args.disc), stack, p1, p2,
                args.frames, args.delay, args.lag, mode, args.disable_device,
                save_ppm=save_ppm if mode == "direct" else None,
            )
        except (OSError, ValueError, RuntimeError) as err:
            print(f"FAIL {err}", file=sys.stderr)
            return 1
        extra = f", relayed={res['relayed_packets']} pkts" if mode == "relay" else ""
        print(
            f"PASS {mode:<6} frames={res['frames']} delay={res['delay']}f lag={res['lag']} "
            f"rtt={res['host_rtt_ms']}/{res['guest_rtt_ms']}ms "
            f"fingerprints={res['fingerprints_matched']}/{res['fingerprints_expected']} "
            f"(host verified {res['checks_verified']}, 0 desyncs) "
            f"frame_sha256={res['frame_sha256'][:16]}... ({res['elapsed_s']}s{extra})",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
