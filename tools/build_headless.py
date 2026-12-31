#!/usr/bin/env python3
"""Build the US headless runner and optionally run it.

    python -B tools/build_headless.py --native

The standalone player builds from source alone. Set OTK_WORK to place output on another disk.
Classic builds from the user's files instead.

    python -B tools/build_headless.py --exe ../psx-work/motk/extracted/SLUS_005.62 --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi (Track 01).bin" --run

1. checks the executable against data/disc-us.json (the US disc's SLUS_005.62);
2. recompiles it with psyq-recomp into generated/slus_00562/ (never committed: it is derived
   from the game), using config/slus_00562.json;
3. compiles the generated C, psyq-recomp's runtime and src/ into build/motk-headless;
4. with --run, runs it with the stack SYSTEM.CNF names, writing build/report.txt and, with
   --trace, every BIOS call and register access.

Needs Python 3.10+ and a C11 compiler: gcc or clang. Without --cc or $CC the script takes the
first of gcc and clang that compiles C11, then LLVM's default install on Windows.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def work_folder(checkout: Path, override: str | None) -> Path:
    """Keep builds and captures beside the checkout, separate for Windows and Linux."""
    if override:
        return Path(override).expanduser().resolve()
    return (checkout.parent / (checkout.name + "-work") / platform.system().lower()).resolve()


WORK = work_folder(ROOT, os.environ.get("OTK_WORK"))


def build_jobs() -> int:
    return max(1, int(os.environ.get("OTK_JOBS") or os.cpu_count() or 2))


RUNTIME_SOURCES = ["cpu.c", "memory.c", "bios.c", "gte.c", "time.c", "irq.c", "timers.c", "gpu.c", "dma.c",
                   "cdrom.c", "spu.c", "audio_pack.c", "sio0.c", "mdec.c", "fiber.c", "card.c", "libapi.c", "libetc.c",
                   "libcd_direct.c", "libgpu_direct.c", "libpad.c", "libmcrd.c", "libpress.c", "libspu.c",
                   "net.c", "port.c", "psyq_api.c", "psyq_gpu.c", "psyq_gte.c", "psyq_press.c", "psyq_spu.c",
                   "headless.c"]


def toolkit() -> Path:
    for candidate in (ROOT / "psyq-recomp", ROOT.parent / "psyq-recomp"):
        if (candidate / "recomp" / "psxrecomp.py").exists():
            return candidate
    raise SystemExit("psyq-recomp not found: run `git submodule update --init`, or put it next to OpenTerasKasi")


def runner_tools():
    """Load the shared checks from the same toolkit as the C runtime."""
    folder = toolkit() / "tools"
    if not (folder / "psxruns.py").is_file():
        raise SystemExit("psyq-recomp is out of date: run git submodule update --init")
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
    import psxruns
    return psxruns


def find_cc() -> str | None:
    """$CC, else the first of gcc and clang that compiles C11, else LLVM's default install on Windows."""
    if os.environ.get("CC"):
        return os.environ["CC"]
    candidates = [shutil.which("gcc"), shutil.which("clang")]
    if platform.system() == "Windows":
        candidates.append(r"C:\Program Files\LLVM\bin\clang.exe")
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / "probe.c"
        probe.write_text("#include <stdint.h>\n#include <string.h>\nint main(void) { uint32_t x = 0; return (int)x; }\n")
        for cc in candidates:
            if cc and Path(cc).exists():
                result = subprocess.run([cc, "-std=c11", "-c", str(probe), "-o", str(Path(tmp) / "probe.o")],
                                        capture_output=True)
                if result.returncode == 0:
                    return cc
    return None


def compile_one(cc: str, flags: list[str], source: Path, obj: Path, newest_header: float) -> str | None:
    if obj.exists() and obj.stat().st_mtime >= max(source.stat().st_mtime, newest_header):
        return None
    result = subprocess.run([cc, *flags, "-c", str(source), "-o", str(obj)], capture_output=True, text=True)
    if result.returncode:
        return f"error: {source.name}:\n{result.stderr}"
    if result.stderr.strip() and "-w" not in flags:
        return f"warning: {source.name}:\n{result.stderr}"
    return None


def resolve_track01_bin(disc_image: str) -> str:
    """When given a multi-track .cue sheet, resolve its Track 01 .bin path for ISO/WFF reads."""
    p = Path(disc_image)
    if p.suffix.lower() != ".cue":
        return disc_image
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if s.upper().startswith("FILE "):
            rest = s[5:].strip()
            name = rest.split('"')[1] if rest.startswith('"') else rest.split()[0]
            return str(p.parent / name)
    return disc_image


def overlays(kit: Path, disc_image: str | None, out: Path) -> list[tuple[str, Path, int]]:
    """The 18 fighter code overlays from data/overlays-us.tsv, sliced from /FILE.WFF on the user's disc image."""
    table = ROOT / "data" / "overlays-us.tsv"
    if not table.exists():
        return []
    with open(table, encoding="utf-8", newline="") as handle:
        wanted = [
            (r["name"], int(r["wff_offset"], 0), int(r["bytes"]), r["sha256"], int(r["load_address"], 16))
            for r in csv.DictReader(handle, delimiter="\t")
        ]
    def ready(name: str, digest: str) -> bool:
        path = out / f"{name}.bin"
        return path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == digest
    if not all(ready(name, digest) for name, _, _, digest, _ in wanted):
        if not disc_image:
            print("no --disc: building without the fighter overlays", flush=True)
            return []
        sys.path.insert(0, str(kit / "tools"))
        import psxdisc  # noqa: E402
        with psxdisc.Disc(resolve_track01_bin(disc_image)) as disc:
            wff = disc.read_file(disc.find("/FILE.WFF"))
        out.mkdir(parents=True, exist_ok=True)
        for name, wff_off, size, digest, _ in wanted:
            blob = wff[wff_off:wff_off + size]
            got = hashlib.sha256(blob).hexdigest()
            if got != digest:
                raise SystemExit(f"{name}: sha256 {got} does not match data/overlays-us.tsv ({digest})")
            (out / f"{name}.bin").write_bytes(blob)
    return [(name, out / f"{name}.bin", base) for name, _, _, _, base in wanted]


def build_paths(use_port: bool, native: bool = False) -> tuple[Path, Path]:
    """Keep translated, mixed comparison and all-C player objects separate."""
    root = WORK / "native" if native else WORK / "port" if use_port else WORK
    return root / "generated" / "slus_00562", root / "build"


def native_overlays() -> tuple[tuple[str, int, int], ...]:
    """Names and sizes for address dispatch. No image or extracted code is read."""
    with (ROOT / "data/overlays-us.tsv").open(encoding="utf-8", newline="") as handle:
        return tuple((row["name"], int(row["bytes"], 0), int(row["load_address"], 0))
                     for row in csv.DictReader(handle, delimiter="\t"))


def native_glue(kit: Path, generated: Path) -> None:
    command = [sys.executable, "-B", str(kit / "recomp" / "psxport.py"), str(ROOT / "port"),
               "--out", str(generated), "--config", str(ROOT / "config/slus_00562.json")]
    for name, length, base in native_overlays():
        command += ["--overlay", f"{name}={length}@{base:#x}"]
    subprocess.run(command, check=True)


def checked_boot(parser: argparse.ArgumentParser, args: argparse.Namespace, disc: dict) -> Path | None:
    if args.force and (args.port or args.native):
        parser.error("Only a translated build accepts --force")
    if args.port and any(value is not None for value in (args.host, args.join, args.relay)):
        parser.error("Use --native or Classic for online play. The mixed build is for comparisons.")
    if args.native and args.run and not args.disc:
        parser.error("--native --run needs --disc with the game data")
    if args.exe is None:
        if args.native and not args.run:
            return None
        parser.error("--exe is required to translate or play the game")
    exe = Path(args.exe)
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    if digest != disc["boot"]["sha256"] and not args.force:
        raise SystemExit(f"{exe}: sha256 {digest} is not the US boot executable ({disc['boot']['sha256']})")
    return exe


def generate(kit: Path, exe: Path | None, disc: str | None, use_port: bool, generated: Path, build: Path,
             native: bool = False) -> None:
    if native:
        native_glue(kit, generated)
        return
    if exe is None:
        raise ValueError("no executable for translation")
    command = [sys.executable, "-B", str(kit / "recomp" / "psxrecomp.py"), str(exe), "--out", str(generated),
               "--config", str(ROOT / "config" / "slus_00562.json")]
    if use_port:
        command += ["--port", str(ROOT / "port")]
    images = overlays(kit, disc, build / "overlays")
    if use_port and not images:
        raise SystemExit("The C port needs --disc for the fighter overlays.")
    for name, path, base in images:
        command += ["--overlay", f"{name}={path}@{base:#x}"]
    sys.stdout.flush()
    subprocess.run(command, check=True)


def port_jobs(generated: Path, objects: Path, flags: list[str]) -> list[tuple[Path, Path, list[str]]]:
    folder = ROOT / "port"
    sources = [generated / "port_glue.c", *sorted(folder.glob("*.c"))]
    return [(src, objects / f"port_{src.stem}.o", [*flags, "-I", str(folder), "-O2", "-Wall"])
            for src in sources]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--exe", help="US SLUS_005.62 (optional for --native without --run)")
    parser.add_argument("--disc", help="your disc's Track 01 .bin (raw 2352-byte sectors) for --run")
    parser.add_argument("--input", help="with --run: buttons for the pad in slot 1, by frame")
    parser.add_argument("--input2", help="with --run: buttons for the pad in slot 2, by frame (offline 2P)")
    parser.add_argument("--p2", action="store_true", help="with --run: connect Port 2 controller offline")
    parser.add_argument("--host", help="with --run: host 2P online match on UDP [ADDR:]PORT (default 7845)")
    parser.add_argument("--join", help="with --run: join 2P online match at HOST[:PORT]")
    parser.add_argument("--relay", help="with --run: connect via NAT-friendly UDP Relay at HOST[:PORT]")
    parser.add_argument("--room", type=int, help="with --relay: numeric room code (default 1999)")
    parser.add_argument("--relay-host", action="store_true", help="with --relay: register as Player 1 (host)")
    parser.add_argument("--input-delay", type=int, help="with --host/--relay-host: input delay in frames (1..30)")
    parser.add_argument("--net-log", help="with --run: write 30-frame online state fingerprints here")
    parser.add_argument("--cc", help="the C compiler (default: $CC, else gcc or clang, whichever compiles C11)")
    parser.add_argument("--opt", default="-O1", help="optimisation for the generated C (default -O1)")
    parser.add_argument("--jobs", type=int, default=build_jobs())
    parser.add_argument("--run", action="store_true", help="run it after building")
    parser.add_argument("--trace", help="with --run: write every BIOS call and register access here")
    parser.add_argument("--waits", type=int, default=0, help="with --run: waits to log and run past before stopping")
    parser.add_argument("--budget", type=int, default=0, help="with --run: stop after this many cycles")
    parser.add_argument("--frames", type=int, default=0, help="with --run: stop after this many frames")
    parser.add_argument("--frame", help="with --run: write the display area as a binary PPM here when the run ends")
    parser.add_argument("--sound", help="with --run: write the SPU mix as a WAV here while the run goes")
    parser.add_argument("--ram", help="with --run: write the 2 MB of guest RAM here when the run ends")
    parser.add_argument("--watch", help="with --run: log RAM words per frame (FILE:ADDR[,ADDR...])")
    parser.add_argument("--card", help="with --run: memory card image for slot 1 (created formatted if missing)")
    parser.add_argument("--card2", help="with --run: memory card image for slot 2")
    parser.add_argument("--disable-device", help="with --run: comma-separated device models to switch off")
    parser.add_argument("--instant-cd", action="store_true", help="with --run: skip drive latency on non-streaming direct-disc CD reads")
    parser.add_argument("--roster", help="with --run: optional enhanced fighter roster pack directory")
    parser.add_argument("--option", action="append", default=[], help="with --run: pass --option NAME=VALUE to the game")
    engine = parser.add_mutually_exclusive_group()
    engine.add_argument("--port", action="store_true", help="mixed C and translated comparison build")
    engine.add_argument("--native", action="store_true", help="the player in C, with nothing translated")
    parser.add_argument("--force", action="store_true", help="build even if the executable's hash is not the known one")
    args = parser.parse_args(argv)

    disc = json.loads((ROOT / "data" / "disc-us.json").read_text(encoding="utf-8"))
    exe = checked_boot(parser, args, disc)
    kit = toolkit()
    generated, build = build_paths(args.port, args.native)
    objects_dir = build / "obj"
    objects_dir.mkdir(parents=True, exist_ok=True)

    generate(kit, exe, args.disc, args.port, generated, build, args.native)

    cc = args.cc or find_cc()
    if not cc:
        raise SystemExit("no C11 compiler found: install gcc or clang, or give --cc")
    flags = ["-std=c11", "-fwrapv", "-fno-strict-aliasing", "-g", "-I", str(kit / "runtime"), "-I", str(generated)]
    if platform.system() == "Windows":
        flags.append("-D_CRT_SECURE_NO_WARNINGS")
    if args.native:
        flags.append("-DPSYQ_PORT_ONLY=1")
    generated_c = ([generated / "recomp_table.c"] if args.native else
                   sorted([*generated.glob("recomp_*.c"), *generated.glob("ovl_*.c")]))
    jobs = [(source, objects_dir / f"gen_{source.stem}.o", flags + [args.opt, "-w"]) for source in generated_c]
    jobs += [(kit / "runtime" / name, objects_dir / f"rt_{Path(name).stem}.o", flags + ["-O2", "-Wall"])
             for name in RUNTIME_SOURCES]
    jobs += [(source, objects_dir / f"src_{source.stem}.o", flags + ["-O2", "-Wall"])
             for source in sorted((ROOT / "src").glob("*.c"))]
    headers = [*(kit / "runtime").glob("*.h"), *generated.glob("*.h"), *(ROOT / "src").glob("*.h")]
    if args.port or args.native:
        jobs += port_jobs(generated, objects_dir, flags)
        headers += list((ROOT / "port").glob("*.h"))
    newest_header = max(h.stat().st_mtime for h in headers)
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        messages = [m for m in pool.map(lambda j: compile_one(cc, j[2], j[0], j[1], newest_header), jobs) if m]
    if messages:
        print("\n".join(messages), file=sys.stderr, flush=True)
    if any(m.startswith("error:") for m in messages):
        return 1
    binary = build / ("motk-headless.exe" if platform.system() == "Windows" else "motk-headless")
    link = [cc, *[str(obj) for _, obj, _ in jobs], "-o", str(binary)]
    if platform.system() == "Linux":
        link += ["-rdynamic", "-lm"]
    elif platform.system() == "Windows":
        link.append("-lws2_32")
    subprocess.run(link, check=True)
    print(f"built {binary} from {len(jobs)} sources with {cc}", flush=True)
    if not args.run:
        return 0

    stack = (disc.get("system_cnf") or {}).get("STACK") or f"{int(disc['boot']['s_addr'], 16) - 0xF0:08x}"
    report = build / "report.txt"
    command = [str(binary), str(exe), "--stack", "0x" + stack, "--waits", str(args.waits)]
    if args.trace:
        command += ["--trace", args.trace]
    if args.budget:
        command += ["--budget", str(args.budget)]
    if args.frames:
        command += ["--frames", str(args.frames)]
    if args.frame:
        command += ["--frame", args.frame]
    if args.sound:
        command += ["--sound", args.sound]
    if args.ram:
        command += ["--ram", args.ram]
    if args.watch:
        command += ["--watch", args.watch]
    if args.card:
        command += ["--card", args.card]
    if args.card2:
        command += ["--card2", args.card2]
    if args.disable_device:
        command += ["--disable-device", args.disable_device]
    if args.instant_cd:
        command += ["--instant-cd"]
    if args.roster:
        command += ["--option", f"roster={args.roster}"]
    for opt in args.option:
        command += ["--option", opt]
    if args.disc:
        command += ["--disc", args.disc]
    if args.input:
        command += ["--input", args.input]
    if args.input2:
        command += ["--input2", args.input2]
    if args.p2:
        command += ["--p2"]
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
    return runner_tools().run_guest(command, report)


if __name__ == "__main__":
    sys.exit(main())
