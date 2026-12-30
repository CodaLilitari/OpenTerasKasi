#!/usr/bin/env python3
"""Build the windowed runner (psyq-recomp's play front end, SDL3) and, with --run, play.

    python -B tools/build_play.py --exe ../psx-work/motk/extracted/SLUS_005.62 --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi (Track 01).bin" --sdl ../SDL3 --run

The same steps as tools/build_headless.py — check the executable, recompile it, compile — with
psyq-recomp's runtime/play.c in place of headless.c, linked against SDL3, into build/motk-play.
SDL3 (zlib licence) is not vendored: give its folder with --sdl (on Windows, an unpacked
SDL3-devel archive; its SDL3.dll is copied next to the program) or have pkg-config find it
(Linux and macOS).
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_headless as headless  # noqa: E402
import picture  # noqa: E402

ROOT = headless.ROOT
RUNTIME_SOURCES = [name if name != "headless.c" else "play.c" for name in headless.RUNTIME_SOURCES] + ["gpu_hw.c", "png_io.c"]


def find_sdl(given: str | None, cc: str) -> tuple[list[str], list[str], Path | None]:
    """(compile flags, link flags, the SDL3.dll to copy on Windows)."""
    if given:
        sdl = Path(given)
        cflags = ["-I", str(sdl / "include")]
        if platform.system() == "Windows":
            libdir = sdl / "lib" / "x64"
            dll = libdir / "SDL3.dll"
            if "gcc" in Path(cc).name:
                return cflags, ["-L", str(libdir), "-l:SDL3.dll"], dll
            return cflags, [str(libdir / "SDL3.lib")], dll
        return cflags, ["-L", str(sdl / "lib"), "-lSDL3"], None
    pkg = shutil.which("pkg-config")
    if pkg:
        out = subprocess.run([pkg, "--cflags", "--libs", "sdl3"], capture_output=True, text=True)
        if out.returncode == 0:
            flags = out.stdout.split()
            return [f for f in flags if f.startswith("-I")], [f for f in flags if not f.startswith("-I")], None
    raise SystemExit("SDL3 not found: give --sdl its folder (Windows: an unpacked SDL3-devel archive; "
                     "Linux/macOS: a prefix with include/ and lib/), or install the SDL3 development package")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--exe", required=True, help="the boot executable extracted from your disc (SLUS_005.62)")
    parser.add_argument("--disc", help="your disc's Track 01 .bin (raw 2352-byte sectors)")
    parser.add_argument("--sdl", help="the SDL3 folder (default: $SDL3_DIR, else pkg-config)")
    parser.add_argument("--cc", help="the C compiler (default: $CC, else gcc or clang, whichever compiles C11)")
    parser.add_argument("--opt", default="-O1", help="optimisation for the generated C (default -O1)")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    parser.add_argument("--run", action="store_true", help="run it after building")
    parser.add_argument("--input", help="with --run: script the pad by frame")
    parser.add_argument("--input2", help="with --run: script Port 2 pad by frame (offline 2P)")
    parser.add_argument("--p2", action="store_true", help="enable local P2 (second keyboard layout and second gamepad)")
    parser.add_argument("--gamepad-port", type=int, choices=(1, 2),
                        help="assign the first gamepad to P1 (default) or local P2 (implies --p2)")
    parser.add_argument("--kb-layout", choices=("classic", "wasd"), default="classic",
                        help="local keyboard layout (default: classic)")
    parser.add_argument("--stick-dpad", action=argparse.BooleanOptionalAction, default=True,
                        help="use the left stick for D-pad directions (default: on)")
    picture.add_options(parser)
    parser.add_argument("--display", choices=("new", "aurebesh", "basic", "original"),
                        help="with --run: life bars and lettering. new: lightsabers, names in Aurebesh with our letters "
                             "below; aurebesh: without ours; basic: only ours; original: the game's own "
                             "(default: new, and original with --res-scale 1)")
    parser.add_argument("--host", help="with --run: host 2P online match on UDP [ADDR:]PORT (default 7845)")
    parser.add_argument("--join", help="with --run: join 2P online match at HOST[:PORT]")
    parser.add_argument("--relay", help="with --run: connect via NAT-friendly UDP Relay at HOST[:PORT]")
    parser.add_argument("--room", type=int, help="with --relay: numeric room code (default 1999)")
    parser.add_argument("--relay-host", action="store_true", help="with --relay: register as Player 1 (host)")
    parser.add_argument("--input-delay", type=int, help="with --host/--relay-host: input delay in frames (1..30)")
    parser.add_argument("--net-log", help="with --run: write 30-frame online state fingerprints here")
    parser.add_argument("--trace", help="with --run: write every BIOS call and register access here")
    parser.add_argument("--waits", type=int, default=0, help="with --run: waits to log and run past before stopping")
    parser.add_argument("--budget", type=int, default=0, help="with --run: stop after this many cycles")
    parser.add_argument("--frames", type=int, default=0, help="with --run: stop after this many frames")
    parser.add_argument("--frame", help="with --run: write the display area as a binary PPM here when the run ends")
    parser.add_argument("--report", help="with --run: write the run report here when the run ends")
    parser.add_argument("--scale", type=int, default=3, help="with --run: the window's initial scale of 320x240")
    parser.add_argument("--mute", action="store_true", help="with --run: no sound")
    parser.add_argument("--unthrottled", action="store_true", help="with --run: no frame pacing (checks)")
    parser.add_argument("--card", help="with --run: memory card image for slot 1 (created formatted if missing)")
    parser.add_argument("--card2", help="with --run: memory card image for slot 2")
    parser.add_argument("--disable-device", help="with --run: comma-separated device models to switch off")
    parser.add_argument("--instant-cd", action="store_true", help="with --run: skip drive latency on non-streaming direct-disc CD reads")
    parser.add_argument("--roster", help="with --run: optional enhanced fighter roster pack directory")
    parser.add_argument("--texture-pack", help="with --run: optional HD RGBA PNG texture-pack directory")
    parser.add_argument("--option", action="append", default=[], help="with --run: pass --option NAME=VALUE to the game")
    parser.add_argument("--force", action="store_true", help="build even if the executable's hash is not the known one")
    args = parser.parse_args(argv)
    online = any(value is not None for value in (args.host, args.join, args.relay))
    if online and args.input2:
        parser.error("--input2 is for offline play; each peer uses --input for its own pad")
    if args.gamepad_port == 2 and (online or args.input2):
        parser.error("--gamepad-port 2 requires offline play without --input2")

    disc = json.loads((ROOT / "data" / "disc-us.json").read_text(encoding="utf-8"))
    exe = Path(args.exe)
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    if digest != disc["boot"]["sha256"] and not args.force:
        raise SystemExit(f"{exe}: sha256 {digest} is not the US boot executable "
                         f"({disc['boot']['sha256']}); use --force to build anyway")
    kit = headless.toolkit()
    generated = ROOT / "generated" / "slus_00562"
    config = ROOT / "config" / "slus_00562.json"
    build = ROOT / "build"
    objects_dir = build / "obj-play"
    objects_dir.mkdir(parents=True, exist_ok=True)

    recompile = [sys.executable, "-B", str(kit / "recomp" / "psxrecomp.py"), str(exe), "--out", str(generated),
                 "--config", str(config)]
    for name, path, base in headless.overlays(kit, args.disc, build / "overlays"):
        recompile += ["--overlay", f"{name}={path}@{base:#x}"]
    sys.stdout.flush()
    subprocess.run(recompile, check=True)

    cc = args.cc or headless.find_cc()
    if not cc:
        raise SystemExit("no C11 compiler found: install gcc or clang, or give --cc")
    sdl_cflags, sdl_libs, sdl_dll = find_sdl(args.sdl or os.environ.get("SDL3_DIR"), cc)
    flags = ["-std=c11", "-fwrapv", "-fno-strict-aliasing", "-g", "-I", str(kit / "runtime"),
             "-I", str(generated), *sdl_cflags]
    if platform.system() == "Windows":
        flags.append("-D_CRT_SECURE_NO_WARNINGS")
    jobs = [(source, objects_dir / f"gen_{source.stem}.o", flags + [args.opt, "-w"])
            for source in sorted([*generated.glob("recomp_*.c"), *generated.glob("ovl_*.c")])]
    jobs += [(kit / "runtime" / name, objects_dir / f"rt_{Path(name).stem}.o", flags + ["-O2", "-Wall"])
             for name in RUNTIME_SOURCES]
    jobs += [(source, objects_dir / f"src_{source.stem}.o", flags + ["-O2", "-Wall"])
             for source in sorted((ROOT / "src").glob("*.c"))]
    headers = [*(kit / "runtime").glob("*.h"), *generated.glob("*.h"), *(ROOT / "src").glob("*.h")]
    newest_header = max(h.stat().st_mtime for h in headers)
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        messages = [m for m in pool.map(lambda j: headless.compile_one(cc, j[2], j[0], j[1], newest_header), jobs) if m]
    if messages:
        print("\n".join(messages), file=sys.stderr, flush=True)
    if any(m.startswith("error:") for m in messages):
        return 1
    binary = build / ("motk-play.exe" if platform.system() == "Windows" else "motk-play")
    link = [cc, *[str(obj) for _, obj, _ in jobs], *sdl_libs, "-o", str(binary)]
    if platform.system() == "Linux":
        link += ["-rdynamic", "-pthread", "-lm"]
    elif platform.system() == "Darwin":
        link += ["-pthread"]
    elif platform.system() == "Windows":
        link += ["-lws2_32"]
    subprocess.run(link, check=True)
    if sdl_dll and sdl_dll.exists():
        shutil.copy2(sdl_dll, binary.parent / sdl_dll.name)
    print(f"built {binary.relative_to(ROOT)} from {len(jobs)} sources with {cc}", flush=True)
    if not args.run:
        return 0

    stack = (disc.get("system_cnf") or {}).get("STACK") or f"{int(disc['boot']['s_addr'], 16) - 0xF0:08x}"
    command = [str(binary), str(exe), "--stack", "0x" + stack, "--scale", str(args.scale), *picture.player_options(args)]
    if args.disc:
        command += ["--disc", args.disc]
    if args.input:
        command += ["--input", args.input]
    if args.input2:
        command += ["--input2", args.input2]
    if args.p2 and not online:
        command.append("--p2")
    if args.gamepad_port is not None:
        command += ["--gamepad-port", str(args.gamepad_port)]
    command += ["--kb-layout", args.kb_layout]
    if args.stick_dpad:
        command.append("--stick-dpad")
    if args.host:
        command += ["--host", args.host]
    if args.join:
        command += ["--join", args.join]
    if args.relay:
        command += ["--relay", args.relay]
    if args.room is not None:
        command += ["--room", str(args.room)]
    if args.relay_host:
        command += ["--relay-host"]
    if args.input_delay is not None:
        command += ["--input-delay", str(args.input_delay)]
    if args.net_log:
        command += ["--net-log", args.net_log]
    if args.trace:
        command += ["--trace", args.trace]
    if args.waits:
        command += ["--waits", str(args.waits)]
    if args.budget:
        command += ["--budget", str(args.budget)]
    if args.frames:
        command += ["--frames", str(args.frames)]
    if args.frame:
        command += ["--frame", args.frame]
    if args.mute:
        command += ["--mute"]
    if args.unthrottled:
        command += ["--unthrottled"]
    if args.card:
        command += ["--card", args.card]
    if args.card2:
        command += ["--card2", args.card2]
    if args.disable_device:
        command += ["--disable-device", args.disable_device]
    if args.instant_cd:
        command += ["--instant-cd"]
    display = args.display or ("original" if args.res_scale == 1 else "new")
    if display != "original":
        command += ["--option", f"hud={display}"]      # src/hud.c
    if args.roster and not online:
        command += ["--option", f"roster={args.roster}"]
        if not args.texture_pack:
            auto_tex = Path(args.roster) / "textures"
            if auto_tex.is_dir():
                command += ["--texture-pack", str(auto_tex)]
    if args.texture_pack:
        command += ["--texture-pack", args.texture_pack]
    for opt in args.option:
        command += ["--option", opt]
    report = Path(args.report) if args.report else None
    return headless.runner_tools().run_guest(command, report, windowed=True)


if __name__ == "__main__":
    sys.exit(main())
