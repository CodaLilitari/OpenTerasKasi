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
import hashlib
import json
import os
import platform
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import lobby_server  # noqa: E402

NET_RE = re.compile(
    r"netplay: slot (P\d) \((host|guest), (direct|relay[^)]*)\), delay (\d+) frames, "
    r"rtt (\d+) ms, frames (\d+), stalls (\d+), checks (\d+), desync (\S+)"
)


def free_udp_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def parse_net_report(text: str) -> dict:
    m = NET_RE.search(text)
    if not m:
        return {}
    return {
        "slot": m.group(1),
        "role": m.group(2),
        "transport": m.group(3),
        "delay": int(m.group(4)),
        "rtt_ms": int(m.group(5)),
        "frames": int(m.group(6)),
        "stalls": int(m.group(7)),
        "checks": int(m.group(8)),
        "desync": m.group(9),
    }


def run_match(
    binary: Path,
    exe: Path,
    disc: Path,
    stack: str,
    p1_inp: Path,
    p2_inp: Path,
    frames: int,
    delay: int,
    lag: str,
    mode: str,
    disable_device: str,
    save_ppm: Path | None = None,
) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"motk-online-{mode}-") as tmp:
        t = Path(tmp)
        env = {**os.environ}
        if lag:
            env["PSX_NET_LAG"] = lag

        relay_srv: lobby_server.LobbyRelayServer | None = None
        relay_stop = threading.Event()
        relay_thread: threading.Thread | None = None

        base = [str(binary), str(exe), "--stack", "0x" + stack, "--disc", str(disc), "--frames", str(frames)]
        if disable_device:
            base += ["--disable-device", disable_device]

        if mode == "direct":
            port = free_udp_port()
            host_net = ["--host", f"127.0.0.1:{port}", "--input-delay", str(delay)]
            guest_net = ["--join", f"127.0.0.1:{port}"]
        elif mode == "relay":
            relay_srv = lobby_server.LobbyRelayServer("127.0.0.1", 0)
            rport = relay_srv.port

            def _pump() -> None:
                try:
                    while not relay_stop.is_set():
                        relay_srv.poll_once(0.01)
                finally:
                    relay_srv.close()

            relay_thread = threading.Thread(target=_pump, daemon=True)
            relay_thread.start()
            host_net = ["--relay", f"127.0.0.1:{rport}", "--room", "1999", "--relay-host", "--input-delay", str(delay)]
            guest_net = ["--relay", f"127.0.0.1:{rport}", "--room", "1999"]
        else:
            raise ValueError(mode)

        h_cmd = [*base, *host_net, "--input", str(p1_inp), "--net-log", str(t / "host.log"),
                 "--frame", str(t / "host.ppm"), "--report", str(t / "host.rep")]
        g_cmd = [*base, *guest_net, "--input", str(p2_inp), "--net-log", str(t / "guest.log"),
                 "--frame", str(t / "guest.ppm"), "--report", str(t / "guest.rep")]

        t0 = time.monotonic()
        try:
            ph = subprocess.Popen(h_cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            time.sleep(0.15)
            pg = subprocess.Popen(g_cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            h_out, h_err = ph.communicate(timeout=180)
            g_out, g_err = pg.communicate(timeout=180)
        finally:
            if relay_srv is not None:
                relayed_count = relay_srv.relayed_packets
                relay_stop.set()
                assert relay_thread is not None
                relay_thread.join(timeout=2)
            else:
                relayed_count = 0
        elapsed = time.monotonic() - t0

        if ph.returncode not in (0, 5, 6) or pg.returncode not in (0, 5, 6):
            raise RuntimeError(
                f"{mode} failed: host rc={ph.returncode} ({h_err.strip()}), guest rc={pg.returncode} ({g_err.strip()})"
            )

        h_log = (t / "host.log").read_text(encoding="utf-8")
        g_log = (t / "guest.log").read_text(encoding="utf-8")
        h_ppm = (t / "host.ppm").read_bytes()
        g_ppm = (t / "guest.ppm").read_bytes()
        h_rep = parse_net_report((t / "host.rep").read_text(encoding="utf-8"))
        g_rep = parse_net_report((t / "guest.rep").read_text(encoding="utf-8"))

        if h_log != g_log:
            raise RuntimeError(f"{mode}: host and guest --net-log fingerprints diverged!")
        if h_ppm != g_ppm:
            raise RuntimeError(f"{mode}: host and guest final PPM frames differed!")
        if h_rep.get("desync") != "none" or g_rep.get("desync") != "none":
            raise RuntimeError(f"{mode}: desync reported ({h_rep} / {g_rep})")
        if save_ppm is not None:
            save_ppm.parent.mkdir(parents=True, exist_ok=True)
            save_ppm.write_bytes(h_ppm)

        lines = [ln for ln in h_log.splitlines() if ln.strip()]
        return {
            "mode": mode,
            "frames": frames,
            "delay": delay,
            "lag": lag or "0",
            "elapsed_s": round(elapsed, 2),
            "host_rtt_ms": h_rep.get("rtt_ms", 0),
            "guest_rtt_ms": g_rep.get("rtt_ms", 0),
            "host_stalls": h_rep.get("stalls", 0),
            "guest_stalls": g_rep.get("stalls", 0),
            "fingerprints_matched": len(lines),
            "checks_verified": h_rep.get("checks", 0),
            "relayed_packets": relayed_count,
            "frame_sha256": hashlib.sha256(h_ppm).hexdigest(),
        }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--exe", required=True, help="path to extracted SLUS_005.62")
    parser.add_argument("--disc", required=True, help="path to US MotK .cue or Track 01 .bin")
    parser.add_argument("--frames", type=int, default=1780, help="frames per match (default 1780)")
    parser.add_argument("--delay", type=int, default=4, help="input delay in frames (default 4)")
    parser.add_argument("--lag", default="25:5", help="PSX_NET_LAG one-way MS[:JITTER] (default 25:5)")
    parser.add_argument("--disable-device", default="sio0,cdrom,gpu,mdec,spu,dma")
    parser.add_argument("--save-frame", help="save verified online 2P Versus PPM frame here")
    args = parser.parse_args(argv)

    disc_meta = json.loads((ROOT / "data" / "disc-us.json").read_text(encoding="utf-8"))
    stack = (disc_meta.get("system_cnf") or {}).get("STACK") or "801ffff0"
    suffix = ".exe" if platform.system() == "Windows" else ""
    binary = ROOT / "build" / f"motk-headless{suffix}"
    if not binary.exists():
        raise SystemExit(f"missing {binary.relative_to(ROOT)}: run tools/build_headless.py first")

    p1 = ROOT / "runs" / "online-p1.txt"
    p2 = ROOT / "runs" / "online-p2.txt"
    save_ppm = Path(args.save_frame) if args.save_frame else None

    for mode in ("direct", "relay"):
        res = run_match(
            binary, Path(args.exe), Path(args.disc), stack, p1, p2,
            args.frames, args.delay, args.lag, mode, args.disable_device,
            save_ppm=save_ppm if mode == "direct" else None,
        )
        extra = f", relayed={res['relayed_packets']} pkts" if mode == "relay" else ""
        print(
            f"PASS {mode:<6} frames={res['frames']} delay={res['delay']}f lag={res['lag']} "
            f"rtt={res['host_rtt_ms']}/{res['guest_rtt_ms']}ms "
            f"fingerprints={res['fingerprints_matched']}/{res['fingerprints_matched']} "
            f"(host verified {res['checks_verified']}, 0 desyncs) "
            f"frame_sha256={res['frame_sha256'][:16]}... ({res['elapsed_s']}s{extra})",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
