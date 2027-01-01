"""Build a player for this computer offline from the user's verified US disc.

Adapted by Coda (Codex, OpenAI) from OpenMKSF launcher/setup_game.py,
Copyright 2026 Andrei Kiralv. See NOTICE, LICENSE and LICENSE-ADDENDUM.md.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

APP = Path(__file__).resolve().parent
KIT = APP / "psyq-recomp"
ENGINE = APP / "engine"
sys.path[:0] = [str(APP), str(APP / "tools"), str(KIT / "tools")]
import picture  # noqa: E402
import psxhost  # noqa: E402  what differs between Windows and Linux
import roster_setup  # noqa: E402

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PROJECT = "OpenTerasKasi"
DISC = "disc.cue"
MEDIA = (DISC, *(f"track{n:02d}.bin" for n in range(1, 18)))
TARGETS = ("slus_00562",)
PAGES = ("setup", "ready", "online", "controls", "picture", "roster", "update", "working")     # psyq-recomp/tests/check_package.py
MODULES = ("numpy", "PIL")                                        # draws the pages, looks for these, which the roster needs,
ASKS = (("&Fighters", "Nothing is built yet"),)                   # and presses this in the Windows launcher
MOVIE = "fmv-220"
BUILD = 34_000_000                                                # bytes that setup needs beside its copy of the disc
FINISHED = ("motk-native",)                                         # prebuilt C player without translated code
ROSTER = "roster"                                                 # optional extra fighters, a folder beside the game


def player(target):
    return psxhost.program("motk-play")


def executable(manifest, target):
    return Path(manifest["boot"]["path"]).name.upper()


def collect_overlays(target, disc, build):
    import build_headless
    if not (APP / "data/overlays-us.tsv").is_file():
        raise ValueError("Missing the fighter overlay table. Extract the complete launcher ZIP.")
    return build_headless.overlays(KIT, str(disc), build / "overlays")


def home():
    """The folder of the installed game, its saves and settings."""
    return psxhost.data_folder() / PROJECT / "us"


def say(message):
    print(message, flush=True)


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def invoke(command, work, env, stage, *, timeout=240, expected=0):
    result = subprocess.run(command, cwd=work, env=env, capture_output=True, timeout=timeout,
                            creationflags=NO_WINDOW, text=True, encoding="utf-8", errors="replace")
    if result.returncode != expected:
        details = (result.stderr or result.stdout).strip()
        if details:
            say(details[-2200:])
        raise RuntimeError(f"{stage} failed (exit {result.returncode}). See setup.log for details.")
    return result.stdout


def compile_target(target, disc, manifest, *, output=None):
    with tempfile.TemporaryDirectory(prefix="compile-", dir=disc.parent) as temp:
        build = Path(temp)
        cc = psxhost.Compiler(APP, build)
        boot = disc.parent / executable(manifest, target)
        command = [sys.executable, "-I", "-B", "-X", "utf8", KIT / "recomp/psxrecomp.py",
                   boot, "--out", build, "--config", APP / "config" / f"{target}.json"]
        say(f"Translating {boot.name} and checking its overlays...")
        for name, path, base in collect_overlays(target, disc, build):
            command += ["--overlay", f"{name}={path}@{base:#x}"]
        invoke(command, build, cc.env, f"Translating {target}")
        units = sorted([*build.glob("recomp_*.c"), *build.glob("ovl_*.c")])
        if not (build / "recomp_000.c").is_file() or not (build / "recomp_table.c").is_file():
            raise RuntimeError(f"No translated functions for {boot.name}.")

        def compile_one(source):
            step = cc.compile(str(source) if source.parent != build else source.name)
            invoke(step, build, cc.env, f"Compiling {target}/{source.name}")

        say(f"Compiling {target} (0 of {len(units)})...")
        workers = max(1, min(int(os.environ.get("OTK_JOBS") or os.cpu_count() or 1), psxhost.JOBS))
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            jobs = [pool.submit(compile_one, source) for source in units]
            for i, job in enumerate(concurrent.futures.as_completed(jobs), 1):
                job.result()
                say(f"Compiling {target} ({i} of {len(units)})...")
        say(f"Linking {target}...")
        destination = output if output is not None else disc.parent
        invoke(cc.link(target, destination / player(target), [source.name for source in units]),
               build, cc.env, f"Linking {target}")


def player_command(directory, manifest, target, stack=None):
    # Narrow C file I/O only sees relative ASCII names, even under a Unicode profile.
    return [directory / player(target), executable(manifest, target), "--disc", DISC,
            "--stack", "0x" + (stack or manifest["system_cnf"]["STACK"]),
            "--disable-device", "sio0,cdrom,gpu,mdec,spu,dma,irq,timers"]


def controls(args):
    options = ["--kb-layout", args.kb_layout]
    if args.stick_dpad:
        options.append("--stick-dpad")
    if args.host or args.join or args.relay:
        for key in ("host", "join", "relay", "room", "input_delay"):
            value = getattr(args, key)
            if value is not None:
                options += ["--" + key.replace("_", "-"), str(value)]
        if args.relay_host:
            options.append("--relay-host")
    else:
        options += ["--card", "../save.mcd", "--card2", "../save2.mcd"]
        if args.mode == "two":
            options.append("--p2")
        elif args.mode == "mixed":
            options += ["--gamepad-port", "2"]
    return options


def picture_options(scale, widescreen):
    """For the MCP adapter's graphics check: what this launcher shows, and at 1x the console's own picture."""
    args = ["--res-scale", str(scale)]
    if widescreen:
        args.append("--widescreen")
    if scale == 1:
        args.append("--plain-3d")
    return picture.player_options(parse_args(args))


def roster_options(directory, *, textures=True):
    """The player's options for the extra fighters that have been built for the game in `directory`."""
    roster = directory.parent / ROSTER
    if not (roster / "roster.tsv").is_file():
        raise ValueError("The extra fighters are not built yet. Choose Fighters in the launcher.")
    options = ["--option", f"roster=../{ROSTER}"]
    if textures and (roster / "textures").is_dir():
        options += ["--texture-pack", f"../{ROSTER}/textures"]
    return options


def agent_command(folder, entry, version, cwd):
    """Start only an installed, verified engine. Never add Classic or attach saves from MCP."""
    target = entry["target"]
    if target not in TARGETS + FINISHED:
        raise ValueError("Unknown player.")
    game = folder / "game"
    manifest = json.loads((APP / "data/disc-us.json").read_text(encoding="utf-8"))
    ready = installed_state(game, manifest, version)
    if not ready:
        raise RuntimeError("Set up this release in the launcher first. No installed game was changed.")
    if target in TARGETS and ready["native_only"]:
        raise RuntimeError("Choose the native preset, or turn off Native C in the launcher to add Classic.")
    cmd = player_command(game, manifest, TARGETS[0])
    if target in FINISHED:
        cmd[0] = game / native_player()
    # The adapter puts its private working folder beside game and roster.
    cmd[1] = "../game/" + cmd[1]
    cmd[cmd.index("--disc") + 1] = "../game/" + DISC
    if entry.get("roster"):
        cmd.extend(roster_options(game, textures=False))
    return [*cmd, "--agent"]


def play(directory, manifest, args):
    cmd = player_command(directory, manifest, TARGETS[0]) + picture.player_options(args) + controls(args)
    if args.port:
        cmd[0] = directory / native_player()
    if args.skip_movies and not (args.host or args.join or args.relay):     # online, both see the same
        cmd += ["--option", "movies=off"]
    if args.roster:
        cmd += roster_options(directory)
    say("PLAYING")
    result = subprocess.run(cmd, cwd=directory, creationflags=NO_WINDOW)
    if result.returncode not in (0, 5):
        raise RuntimeError(f"Player stopped with exit {result.returncode}.")


def check_player(directory, manifest, reference=False, *, native=False, binary=None):
    """A short startup check, or the separate pinned movie case requested by the user."""
    import psxruns
    env = dict(os.environ, SDL_VIDEO_DRIVER="dummy", SDL_AUDIO_DRIVER="dummy")
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        folder = Path(Path(temp).name)
        neutral = folder / "neutral.txt"
        (directory / neutral).write_bytes(b"")
        opts = ["--renderer", "cpu", "--unthrottled", "--input", neutral]
        frames = 3
        if reference:
            pins = "native-runs-us.json" if native else "runs-us.json"
            runs = json.loads((APP / "data" / pins).read_text(encoding="utf-8"))
            cases = {case["name"]: case for case in runs["cases"]}
            case = cases[MOVIE]
            frames = case["frames"]
        cmd = player_command(directory, manifest, TARGETS[0])
        if native:
            cmd[0] = directory / native_player()
        if binary is not None:
            cmd[0] = binary
        report, frame = folder / "report.txt", folder / "frame.ppm"
        invoke([*cmd, *opts, "--frames", str(frames), "--report", report, "--frame", frame],
               directory, env, "Local player check", expected=6)
        text = (directory / report).read_text(encoding="utf-8", errors="replace")
        got = psxruns.parse_report(text) if reference else psxruns.parse_stop(text)
        got["frame_sha256"] = psxruns.frame_hash(directory / frame)
        if got["stop"] != psxruns.STOPS[6] or got["frames"] != frames or not got["cycles"]:
            raise RuntimeError(f"Local player did not reach frame {frames}.")
        if reference:
            say(f"{MOVIE}: {got['xa_played']} XA sectors, {got['cdda_played']} CD-DA sectors, "
                f"{got['samples_mixed']} samples mixed.")
            # SDL plays into a dummy audio device. This checks counters, not a recorded WAV.
            for key, value in case["expected"].items():
                if key != "sound_sha256" and got.get(key) != value:
                    raise RuntimeError(f"{MOVIE}: {key} was {got.get(key)}, expected {value}.")
            say(f"{MOVIE} verified the frame hash and counters. Audio waveform was not checked.")
        say(f"Verified {frames} frames at {got['cycles']} cycles.")


def native_player():
    return psxhost.program(FINISHED[0])


def installed_files(manifest, native_only=False):
    names = [*MEDIA, *(executable(manifest, t) for t in TARGETS), native_player(), psxhost.SDL]
    if not native_only:
        names += [player(t) for t in TARGETS]
    return names


def receipt(directory, manifest, version, native_only=False):
    # Every track includes its pregap. Both players use the very same files.
    return {"project": PROJECT, "version": version, "native_only": native_only,
            "files": {name: digest(directory / name) for name in installed_files(manifest, native_only)}}


def installed_state(directory, manifest, version):
    try:
        record = json.loads((directory / "ready.json").read_text(encoding="utf-8"))
        if record["version"] == version and isinstance(record["native_only"], bool):
            if record == receipt(directory, manifest, version, record["native_only"]):
                return record
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def cached(directory, manifest, version):
    return installed_state(directory, manifest, version) is not None


def move(folder, place):
    """Rename a folder. A virus scanner may still be reading what is new in it, so try for some seconds."""
    for wait in (.1, .3, 1, 2, 4):
        try:
            return folder.rename(place)
        except PermissionError:
            time.sleep(wait)
    return folder.rename(place)


def retire(directory, name):
    """Remove only known, unchanged setup files. Preserve any additions or edits."""
    try:
        marker = directory / "ready.json"
        record = json.loads(marker.read_text(encoding="utf-8"))
        if record["project"] != PROJECT or not isinstance(record["files"], dict):
            raise ValueError("Unknown setup receipt")
        for path in sorted(directory.rglob("*"), reverse=True):   # a folder comes after what is in it
            if path.is_symlink():
                continue
            if path.is_dir():
                if not any(path.iterdir()):
                    path.rmdir()
            elif digest(path) == record["files"].get(path.relative_to(directory).as_posix()):
                path.unlink()
        marker.unlink()
        directory.rmdir()
    except (OSError, ValueError, KeyError, TypeError):
        preserved = Path(tempfile.mkdtemp(prefix="preserved-", dir=directory.parent)) / name
        move(directory, preserved)
        say(f"Additional or modified files were preserved in {preserved}.")


def promote(new, current, old):
    """Put `new` in the place of `current`, which stays whole until that has succeeded."""
    if current.exists():
        move(current, old)
    try:
        move(new, current)
    except OSError:
        if old.exists():
            move(old, current)
        raise
    if old.exists():
        retire(old, current.name)


def check_space(folder, needed, what):
    free = shutil.disk_usage(folder).free
    if free < needed:
        raise ValueError(f"{what} {needed // 10**6} MB of space on {folder.drive or folder} but only {free // 10**6} MB are free.")


def install(source, folder, manifest, version, *, native_only=False):
    from disc_setup import stage_disc
    current, old = folder / "game", folder / "previous"
    if old.exists() or (current.exists() and not (current / "ready.json").is_file()):
        raise RuntimeError(f"Please check the existing setup folders in {folder} before retrying.")
    disc_size = manifest["image"]["bytes"] + sum(track["bytes"] for track in manifest.get("audio", []))
    check_space(folder, disc_size + BUILD, "Setup needs")
    with tempfile.TemporaryDirectory(prefix="setup-", dir=folder) as staging:
        game = Path(staging) / "game"
        game.mkdir()
        disc = stage_disc(source, game, manifest, say)
        shutil.copyfile(ENGINE / psxhost.SDL, game / psxhost.SDL)
        shutil.copy(ENGINE / native_player(), game / native_player())      # not copy2, which hangs under Wine
        say("Checking the native player...")
        check_player(game, manifest, native=True)
        if not native_only:
            for target in TARGETS:
                compile_target(target, disc, manifest)
            say("Checking the classic player...")
            check_player(game, manifest)
        record = receipt(game, manifest, version, native_only)
        (game / "ready.json").write_text(json.dumps(record), encoding="utf-8")
        promote(game, current, old)                               # the cards are one level up
    say("Setup complete.")


def add_classic(directory, manifest, ready):
    """Add the translated player on demand without copying any tracks."""
    check_space(directory.parent, BUILD, "The classic player needs")
    target = TARGETS[0]
    name = player(target)
    current = directory / name
    if current.exists() or current.is_symlink():
        raise RuntimeError(f"An unrecognized player already exists at {current}. Please check it before retrying.")
    with tempfile.TemporaryDirectory(prefix="classic-", dir=directory.parent) as staging:
        new = Path(staging)
        shutil.copyfile(directory / psxhost.SDL, new / psxhost.SDL)
        compile_target(target, directory / DISC, manifest, output=new)
        check_player(directory, manifest, binary=new / name)
        record = {**ready, "native_only": False, "files": {**ready["files"], name: digest(new / name)}}
        marker = new / "ready.json"
        marker.write_text(json.dumps(record), encoding="utf-8")
        (new / name).rename(current)
        try:
            marker.replace(directory / "ready.json")
        except OSError:
            current.rename(new / name)
            raise
    say("The classic player is ready.")


def install_roster(args, folder):
    """Make fighters and arenas from the player's own PC games, for the game that is installed."""
    games = {key: roster_setup.game_folder(path, key) for key in roster_setup.GAMES if (path := getattr(args, key))}
    games = games or roster_setup.find_games()
    if not games:
        raise ValueError("Choose Jedi Knight, Mysteries of the Sith or Shadows of the Empire for PC.")
    current, old = folder / ROSTER, folder / f"previous-{ROSTER}"
    if old.exists():                                              # the last time was interrupted
        retire(old, ROSTER) if current.exists() else move(old, current)
    check_space(folder, roster_setup.space(games), "The fighters need")
    with tempfile.TemporaryDirectory(prefix="setup-", dir=folder) as staging:
        new = Path(staging) / ROSTER
        roster_setup.build(folder / "game" / DISC, new, games, say)
        files = {path.relative_to(new).as_posix(): digest(path) for path in new.rglob("*") if path.is_file()}
        (new / "ready.json").write_text(json.dumps({"project": PROJECT, "files": files}), encoding="utf-8")
        promote(new, current, old)
    say(roster_setup.describe(current))


def parse_args(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--disc", type=Path, help="verify and build from your original US disc")
    parser.add_argument("--setup-only", action="store_true")
    parser.add_argument("--port", "--native", action="store_true", help="use Native C instead of Classic")
    parser.add_argument("--skip-movies", action="store_true", help="start at the title and leave out the endings, except online")
    parser.add_argument("--smoke-test", action="store_true", help="check local startup and exit")
    parser.add_argument("--verify-reference", action="store_true", help="check the pinned movie and exit")
    parser.add_argument("--mode", choices=("solo", "two", "mixed"), default="solo")
    parser.add_argument("--kb-layout", choices=("classic", "wasd"), default="classic")
    parser.add_argument("--stick-dpad", action=argparse.BooleanOptionalAction, default=True)
    picture.add_options(parser)
    group = parser.add_argument_group("optional fighters and arenas")
    group.add_argument("--roster", action="store_true", help="play with them")
    group.add_argument("--build-roster", action="store_true", help="build from your own PC games and exit")
    for key, game in roster_setup.GAMES.items():
        help_text = ("Shadows of the Empire PC folder, SDATA, CD drive or CUE, ISO, BIN or IMG file" if key == "sote"
                     else f"where {game.name} is installed (default: look for it)")
        group.add_argument("--" + key, type=Path, metavar="PATH" if key == "sote" else "FOLDER", help=help_text)
    group.add_argument("--roster-state", action="store_true", help="for the launchers: where the games are, and what is built")
    online = parser.add_mutually_exclusive_group()
    online.add_argument("--host")
    online.add_argument("--join")
    online.add_argument("--relay")
    parser.add_argument("--room", type=int)
    parser.add_argument("--relay-host", action="store_true")
    parser.add_argument("--input-delay", type=int, choices=range(1, 31))
    args = parser.parse_args(argv)
    if args.mode != "solo" and (args.host or args.join or args.relay):
        parser.error("Choose solo local controls for online play.")
    if not args.relay and (args.room is not None or args.relay_host):
        parser.error("--room and --relay-host require --relay.")
    if args.room is not None and not 1 <= args.room <= 999999:
        parser.error("Room codes must be between 1 and 999999.")
    if args.input_delay is not None and not (args.host or args.relay_host):
        parser.error("--input-delay requires --host or --relay-host.")
    if args.roster and (args.host or args.join or args.relay):
        parser.error("Online matches use the original roster.")
    if any(getattr(args, key) for key in roster_setup.GAMES) and not args.build_roster:
        parser.error("--jkdf2, --mots and --sote require --build-roster.")
    return args


def main(argv=None):
    args = parse_args(argv)
    manifest = json.loads((APP / "data/disc-us.json").read_text(encoding="utf-8"))
    version = (APP / "version.txt").read_text(encoding="ascii").strip()
    folder = home()
    folder.mkdir(parents=True, exist_ok=True)
    current, old = folder / "game", folder / "previous"
    if args.roster_state:
        for line in roster_setup.state(folder / ROSTER):
            say(line)
        return 0
    if not current.exists() and (old / "ready.json").is_file():
        old.rename(current)
    if args.disc is None and not (current / DISC).is_file():
        return 10
    if args.build_roster and args.disc is None:
        install_roster(args, folder)
        return 0
    say("Checking the disc and local installation...")
    ready = installed_state(current, manifest, version) if args.disc is None else None
    needs_classic = not args.port
    if ready is None:
        install(args.disc or current / DISC, folder, manifest, version, native_only=not needs_classic)
    elif ready["native_only"] and needs_classic:
        add_classic(current, manifest, ready)
    elif args.smoke_test:
        check_player(current, manifest, native=args.port)
    if args.verify_reference:
        check_player(current, manifest, reference=True, native=args.port)
    if args.build_roster:
        install_roster(args, folder)
        return 0
    if not (args.setup_only or args.smoke_test or args.verify_reference):
        play(current, manifest, args)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired) as error:
        print(str(error).replace("\n", " "), file=sys.stderr, flush=True)
        sys.exit(1)
