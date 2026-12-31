#!/usr/bin/env python3
"""OpenTerasKasi GUI Setup, Asset Extractor & Launcher (US SLUS-00562).

Zero external dependencies (Python 3.10+ standard library only).
- Opens a native desktop window (tkinter/ttk) when Tk is available.
- Automatically falls back to a local browser UI (http://127.0.0.1) if Tk is
  not installed, or when invoked with `--web`.
- Read-only on your disc image (.cue, .bin, .iso, disc folder, or .zip backup);
  all extracted files and overlays go outside the git checkout.

Usage:
    python -B tools/gui.py
    python -B tools/gui.py --web
    python -B tools/gui.py --extract-only --disc "/path/to/game.cue" --work ../psx-work/motk
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import http.server
import json
import os
import platform
import shutil
import socketserver
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
import zipfile
from pathlib import Path
from typing import Callable, Iterable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_headless as headless  # noqa: E402
import build_play as play_tool  # noqa: E402
import lobby_server as lobby_mod  # noqa: E402

CONFIG_FILE = headless.WORK / "build" / "gui-config.json"
DEFAULT_WORK = (ROOT.parent / "psx-work" / "motk").resolve()
ALL_DEVICES = "sio0,cdrom,gpu,mdec,spu,dma,irq,timers"
GAME_ID = "SLUS-00562"

ONLINE_MODES = [
    ("offline", "Offline - one player, keyboard or gamepad"),
    ("local_2p", "Local 2P - shared keyboard or two gamepads"),
    ("local_pad2", "Local 2P - P1 keyboard and P2 gamepad"),
    ("host_direct", "Host Online — Direct P2P (UDP Port)"),
    ("join_direct", "Join Online — Direct P2P (HOST:PORT)"),
    ("host_relay", "Host Online — NAT-Friendly Relay Lobby"),
    ("join_relay", "Join Online — NAT-Friendly Relay Lobby"),
]
ONLINE_MODE_IDS = {m[0] for m in ONLINE_MODES}

CONTROLS = """P1 and each online player
Move with the arrow keys. Enter starts and Right Shift selects.
Z / X / A / S map to Cross / Circle / Square / Triangle.
Q / E are L1 / R1.  1 / 3 are L2 / R2.  C / V are L3 / R3.

Local P2
Move with I / J / K / L. Right Ctrl starts and Backspace selects.
N / M / U / O map to Cross / Circle / Square / Triangle.
Y / P are L1 / R1.  7 / 9 are L2 / R2.  B / H are L3 / R3.

Gamepads
Move with the D-pad or left stick. Use Start or Menu to start.
The bottom, right, left and top buttons match Cross, Circle, Square and Triangle.
With two gamepads, the first controls P1 and the second controls P2.
For a single gamepad on P2, choose P1 keyboard and P2 gamepad.

For a local fight, P1 chooses VS MODE from the main menu."""


def default_config() -> dict:
    return {
        "disc_path": "",
        "work_dir": str(DEFAULT_WORK),
        "sdl_dir": os.environ.get("SDL3_DIR", ""),
        "roster_dir": "",
        "use_port": True,
        "disable_devices": True,
        "extract_all": False,
        "instant_cd": False,
        "mute": False,
        "scale": 3,
        "online_mode": "offline",
        "net_port": 7845,
        "net_host": "127.0.0.1:7845",
        "relay_server": "127.0.0.1:7847",
        "room_code": 1999,
        "room_name": "OpenTerasKasi Arena",
        "input_delay": 2,
    }


def load_config() -> dict:
    cfg = default_config()
    source = CONFIG_FILE
    if not source.exists() and not os.environ.get("OTK_WORK"):
        source = ROOT / "build" / "gui-config.json"  # Read legacy preferences, never write back here.
    if source.exists():
        try:
            saved = json.loads(source.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                cfg["use_port"] = False                    # what was in use before there was a choice
                cfg.update({k: v for k, v in saved.items() if k in cfg})
        except (OSError, json.JSONDecodeError):
            pass
    if cfg.get("online_mode") not in ONLINE_MODE_IDS:
        cfg["online_mode"] = "offline"
    return cfg


def local_pad_flags(cfg: dict) -> list[str]:
    mode = cfg.get("online_mode")
    if mode == "local_pad2":
        return ["--p2", "--gamepad-port", "2"]
    return ["--p2"] if mode == "local_2p" else []


def build_online_flags(cfg: dict) -> list[str]:
    """Translate GUI online settings into runtime CLI flags."""
    mode = cfg.get("online_mode", "offline")
    delay = max(1, min(30, int(cfg.get("input_delay") or 2)))
    if mode == "host_direct":
        port = int(cfg.get("net_port") or 7845)
        return ["--host", str(port), "--input-delay", str(delay)]
    if mode == "join_direct":
        host = str(cfg.get("net_host") or "127.0.0.1:7845").strip() or "127.0.0.1:7845"
        return ["--join", host]
    if mode == "host_relay":
        srv = str(cfg.get("relay_server") or "127.0.0.1:7847").strip() or "127.0.0.1:7847"
        room = int(cfg.get("room_code") or 1999)
        return ["--relay", srv, "--room", str(room), "--relay-host", "--input-delay", str(delay)]
    if mode == "join_relay":
        srv = str(cfg.get("relay_server") or "127.0.0.1:7847").strip() or "127.0.0.1:7847"
        room = int(cfg.get("room_code") or 1999)
        return ["--relay", srv, "--room", str(room)]
    return []


def discover_lobbies(relay_server: str) -> list[dict]:
    """Combine LAN broadcast rooms (UDP 7846) and Lobby Server rooms (UDP 7847)."""
    rooms: list[dict] = []
    seen: set[tuple[str, int, int]] = set()
    if relay_server.strip():
        for r in lobby_mod.query_lobby_server(relay_server.strip(), game_id=GAME_ID):
            key = (r.get("host_ip", ""), int(r.get("direct_port", 0)), int(r.get("room_code", 0)))
            if key not in seen:
                seen.add(key)
                rooms.append(r)
    for r in lobby_mod.discover_lan_rooms(game_id=GAME_ID):
        key = (r.get("host_ip", ""), int(r.get("direct_port", 0)), int(r.get("room_code", 0)))
        if key not in seen:
            seen.add(key)
            rooms.append(r)
    return rooms


class LocalLobbyManager:
    """Starts and stops an in-process UDP Lobby Directory & NAT-Friendly Relay Server."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._server: lobby_mod.LobbyRelayServer | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._port = lobby_mod.DEFAULT_PORT

    def status(self) -> dict:
        with self._lock:
            return {"running": self._server is not None, "port": self._port}

    def start(self, port: int = lobby_mod.DEFAULT_PORT) -> tuple[bool, str]:
        with self._lock:
            if self._server is not None:
                return True, f"Lobby & Relay server already running on UDP {self._port}"
            try:
                srv = lobby_mod.LobbyRelayServer("0.0.0.0", port)
            except OSError as exc:
                return False, f"Cannot bind UDP port {port}: {exc}"
            self._server = srv
            self._port = srv.port
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._loop, args=(srv, self._stop), daemon=True)
            self._thread.start()
            return True, f"Local Lobby & Relay server started on UDP port {srv.port}"

    def _loop(self, srv: lobby_mod.LobbyRelayServer, stop: threading.Event) -> None:
        try:
            while not stop.is_set():
                srv.poll_once(0.1)
        finally:
            with self._lock:
                if self._server is srv:
                    self._server = self._thread = None
            srv.close()

    def stop(self) -> tuple[bool, str]:
        with self._lock:
            if self._server is None:
                return True, "Lobby server is not running"
            self._stop.set()
            thread = self._thread
            self._server = None
            self._thread = None
        if thread:
            thread.join(timeout=1.5)
        return True, "Local Lobby & Relay server stopped"


def save_config(cfg: dict) -> None:
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")


def validate_work_dir(work_dir: Path) -> Path:
    """Keep extracted retail assets outside the git repository checkout."""
    resolved = work_dir.expanduser().resolve()
    repo_root = ROOT.resolve()
    try:
        resolved.relative_to(repo_root)
    except ValueError:
        return resolved
    raise ValueError(
        f"Work folder ({resolved}) is inside the OpenTerasKasi git checkout ({repo_root}). "
        f"Choose an external folder such as {DEFAULT_WORK} so retail files are never committed."
    )


def find_disc_in_dir(folder: Path) -> Path | None:
    return _choose_disc(folder.rglob("*"))


def _choose_disc(paths: Iterable[Path]) -> Path | None:
    """Prefer a CUE over a bare disc, including uppercase extensions on Linux."""
    images = sorted(p for p in paths if p.suffix.lower() in (".cue", ".bin", ".iso", ".img") and p.is_file())
    for p in images:
        if p.suffix.lower() == ".cue":
            return p
    bins = [p for p in images if p.suffix.lower() == ".bin"]
    if bins:
        for b in bins:
            if "track 01" in b.name.lower() or "track01" in b.name.lower():
                return b
        return bins[0]
    return images[0] if images else None


def safe_unpack_zip(archive: Path, dest: Path, log: Callable[[str], None]) -> Path:
    """Safely unpack a user's .zip disc backup into <work_dir>/disc/ (zip-slip guarded)."""
    extracted: list[Path] = []
    with zipfile.ZipFile(archive, "r") as zf:
        # Isolate different backups so a CUE cannot pick up an old track of the same name.
        # The ZIP directory only selects a workspace. Disc verification still uses the data.
        entries = [(m.filename, m.file_size, m.CRC) for m in zf.infolist()]
        key = hashlib.sha256(json.dumps(entries).encode()).hexdigest()[:16]
        base = dest.resolve() / key
        log(f"Unpacking ZIP archive {archive.name} -> {base} ...")
        for member in zf.infolist():
            target = (base / member.filename).resolve()
            try:
                target.relative_to(base)
            except ValueError as exc:
                raise ValueError(f"Unsafe path in ZIP archive: {member.filename}") from exc
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member, "r") as src, target.open("wb") as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)
                extracted.append(target)
    found = _choose_disc(extracted)
    if not found:
        raise ValueError(f"No .cue, .bin, or .iso disc image found inside {archive.name}")
    log(f"Resolved disc image inside archive: {found}")
    return found


def resolve_disc_source(raw_path: str, work_dir: Path, log: Callable[[str], None]) -> Path:
    """Accept a .cue, .bin, .iso, disc folder, or .zip archive and return the disc image path."""
    if not raw_path.strip():
        raise ValueError("Select your Star Wars: Masters of Teras Kasi (.cue / .bin / .iso / .zip) disc image first.")
    p = Path(raw_path).expanduser().resolve()
    if not p.exists():
        raise ValueError(f"Disc path does not exist: {p}")
    if p.is_dir():
        found = find_disc_in_dir(p)
        if not found:
            raise ValueError(f"No .cue, .bin, or .iso image found in folder: {p}")
        return found
    if p.suffix.lower() == ".zip":
        return safe_unpack_zip(p, work_dir / "disc", log)
    if p.suffix.lower() not in (".cue", ".bin", ".iso", ".img"):
        raise ValueError(f"Unsupported disc file type '{p.suffix}' (expected .cue, .bin, .iso, folder, or .zip)")
    return p


def detect_sdl3(sdl_dir: str) -> tuple[bool, str]:
    given = sdl_dir.strip() or os.environ.get("SDL3_DIR", "")
    if given:
        p = Path(given).expanduser()
        if (p / "include" / "SDL3" / "SDL.h").exists():
            return True, str(p)
        return False, f"SDL.h not found under {p}"
    pkg = shutil.which("pkg-config")
    if pkg:
        r = subprocess.run([pkg, "--modversion", "sdl3"], capture_output=True, text=True)
        if r.returncode == 0:
            return True, f"pkg-config sdl3 ({r.stdout.strip()})"
    return False, "Set SDL3 folder (Windows) or install libsdl3-dev"


def inspect_status(cfg: dict) -> dict:
    disc_meta = json.loads((ROOT / "data" / "disc-us.json").read_text(encoding="utf-8"))
    with (ROOT / "data" / "overlays-us.tsv").open(encoding="utf-8") as fh:
        ovl_rows = list(csv.DictReader(fh, delimiter="\t"))

    raw_disc = cfg.get("disc_path", "").strip()
    disc_ok = False
    disc_detail = "Not selected"
    if raw_disc:
        p = Path(raw_disc).expanduser()
        if p.exists():
            if p.is_dir():
                found = find_disc_in_dir(p)
                disc_ok = found is not None
                disc_detail = f"Folder -> {found.name}" if found else "No .cue/.bin/.iso in folder"
            else:
                disc_ok = p.suffix.lower() in (".cue", ".bin", ".iso", ".img", ".zip")
                disc_detail = p.name if disc_ok else f"Unsupported ({p.suffix})"
        else:
            disc_detail = "Path not found"

    work = Path(cfg.get("work_dir") or DEFAULT_WORK).expanduser()
    exe = work / "extracted" / "SLUS_005.62"
    extracted_ok = False
    extracted_detail = "Not extracted yet"
    if exe.exists():
        digest = hashlib.sha256(exe.read_bytes()).hexdigest()
        if digest == disc_meta["boot"]["sha256"]:
            extracted_ok = True
            extracted_detail = "SLUS_005.62 verified (SHA-256 ok)"
        else:
            extracted_detail = "SLUS_005.62 SHA-256 mismatch"

    ovl_dir = work / "overlays"
    ovl_ok_count = 0
    if ovl_dir.exists():
        for r in ovl_rows:
            op = ovl_dir / f"{r['name']}.bin"
            if (op.is_file() and op.stat().st_size == int(r["bytes"])
                    and hashlib.sha256(op.read_bytes()).hexdigest() == r["sha256"]):
                ovl_ok_count += 1
    overlays_ok = ovl_ok_count == len(ovl_rows)
    overlays_detail = f"{ovl_ok_count}/{len(ovl_rows)} fighter overlays ready"

    cc = headless.find_cc()
    sdl_ok, sdl_detail = detect_sdl3(cfg.get("sdl_dir", ""))
    _, directory = headless.build_paths(False, native=bool(cfg.get("use_port")))
    play_bin = directory / ("motk-play.exe" if platform.system() == "Windows" else "motk-play")

    return {
        "game": "OpenTerasKasi",
        "serial": "SLUS-00562",
        "disc_ok": disc_ok,
        "disc_detail": disc_detail,
        "extracted_ok": extracted_ok,
        "extracted_detail": extracted_detail,
        "overlays_ok": overlays_ok,
        "overlays_detail": overlays_detail,
        "cc_ok": cc is not None,
        "cc_detail": cc or "No C11 compiler (gcc/clang) found",
        "sdl_ok": sdl_ok,
        "sdl_detail": sdl_detail,
        "play_built": play_bin.exists(),
        "play_bin": str(play_bin),
        "work_dir": str(work),
    }


def extract_assets(
    disc_path: str,
    work_dir_str: str,
    extract_all: bool = False,
    log: Callable[[str], None] = print,
) -> tuple[Path, Path]:
    """Extract SLUS_005.62 (+ optional disc files) and slice/verify all 18 FILE.WFF overlays."""
    work_dir = validate_work_dir(Path(work_dir_str))
    disc = resolve_disc_source(disc_path, work_dir, log)
    kit = headless.toolkit()
    disc_meta = json.loads((ROOT / "data" / "disc-us.json").read_text(encoding="utf-8"))

    extracted_dir = work_dir / "extracted"
    extracted_dir.mkdir(parents=True, exist_ok=True)
    files_to_extract = ["/SYSTEM.CNF", "/SLUS_005.62"]
    if extract_all:
        files_to_extract += ["/FILE.WFF", "/MOVIE.STR"]

    log(f"Extracting {', '.join(files_to_extract)} from {disc.name} -> {extracted_dir} ...")
    cmd = [sys.executable, "-B", str(kit / "tools" / "psxdisc.py"), "extract", str(disc), str(extracted_dir), *files_to_extract]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.stdout:
        for line in proc.stdout.splitlines():
            log(f"  {line}")
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"psxdisc extract failed (exit {proc.returncode})")

    exe = extracted_dir / "SLUS_005.62"
    digest = hashlib.sha256(exe.read_bytes()).hexdigest()
    if digest != disc_meta["boot"]["sha256"]:
        raise RuntimeError(f"SLUS_005.62 SHA-256 mismatch: got {digest}, expected {disc_meta['boot']['sha256']}")
    log(f"ok   SLUS_005.62 SHA-256 verified ({digest[:16]}...)")

    ovl_dir = work_dir / "overlays"
    ovl_dir.mkdir(parents=True, exist_ok=True)
    log(f"Slicing and SHA-256-verifying 18 fighter code overlays from /FILE.WFF -> {ovl_dir} ...")
    sliced = headless.overlays(kit, str(disc), ovl_dir)
    for name, path, base in sliced:
        log(f"  ok  {name:<6} {path.stat().st_size:>6} B @ {base:#010x}")

    manifest = {
        "serial": disc_meta["serial"],
        "disc": str(disc),
        "exe": str(exe),
        "overlays_dir": str(ovl_dir),
        "overlays": [name for name, _, _ in sliced],
    }
    (extracted_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    log(f"Done: extracted assets & {len(sliced)} verified overlays into {work_dir}")
    return disc, exe


def build_action_command(action: str, cfg: dict, disc: Path, exe: Path) -> list[str]:
    """Build the subprocess command line for verify_disc, verify_runs, or play."""
    if action == "verify_disc":
        cmd = [sys.executable, "-B", str(ROOT / "tools" / "motk_disc.py"), "check"]
        if disc.suffix.lower() == ".cue":
            cmd.append("--audio")
        cmd.append(str(disc))
        return cmd
    if action == "verify_runs":
        cmd = [sys.executable, "-B", str(ROOT / "tools" / "check_runs.py"),
               "--exe", str(exe), "--disc", str(disc)]
        if cfg.get("use_port"):
            cmd.append("--native")
        if not cfg.get("disable_devices", True):
            cmd += ["--disable-device", ""]
        return cmd
    if action in ("build_play", "play"):
        online_flags = build_online_flags(cfg) if action == "play" else []
        cmd = [sys.executable, "-B", str(ROOT / "tools" / "build_play.py"),
               "--exe", str(exe), "--disc", str(disc), "--scale", str(cfg.get("scale", 3))]
        if cfg.get("use_port"):
            cmd.append("--native")
        if cfg.get("sdl_dir", "").strip():
            cmd += ["--sdl", cfg["sdl_dir"].strip()]
        if cfg.get("disable_devices", True):
            cmd += ["--disable-device", ALL_DEVICES]
        if cfg.get("instant_cd"):
            cmd.append("--instant-cd")
        if cfg.get("mute"):
            cmd.append("--mute")
        if action == "play":
            if cfg.get("roster_dir", "").strip() and not online_flags:
                cmd += ["--roster", cfg["roster_dir"].strip()]
            cmd += local_pad_flags(cfg) + online_flags
            cmd.append("--run")
        return cmd
    raise ValueError(f"Unknown action: {action}")


class TaskManager:
    """Runs long-lived setup/extract/build/play tasks on a worker thread with streaming logs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._logs: list[str] = []
        self._log_count = 0
        self._running = False
        self._action = ""
        self._last_rc: int | None = None
        self._proc = None
        self._cancel = False

    def log(self, line: str) -> None:
        with self._lock:
            self._logs.append(line)
            self._log_count += 1
            if len(self._logs) > 2000:
                self._logs = self._logs[-2000:]

    def snapshot(self, since: int = 0) -> dict:
        with self._lock:
            first = self._log_count - len(self._logs)
            return {
                "running": self._running,
                "action": self._action,
                "last_rc": self._last_rc,
                "total": self._log_count,
                "lines": self._logs[max(0, since - first):],
            }

    def cancel(self) -> None:
        with self._lock:
            self._cancel = True
            proc = self._proc
        if proc and proc.poll() is None:
            try:
                proc.cancel()
                self.log("[cancelled by user]")
            except (OSError, subprocess.TimeoutExpired) as exc:
                self.log(f"[could not stop task: {exc}]")

    def _run_subprocess(self, cmd: list[str]) -> int:
        self.log("$ " + " ".join(cmd))
        tasks = headless.runner_tools()
        with self._lock:
            if self._cancel:
                return 130
            self._proc = proc = tasks.TaskProcess(cmd, ROOT)
        try:
            with proc:
                assert proc.stdout is not None
                for line in proc.stdout:
                    self.log(line.rstrip("\r\n"))
                return proc.wait()
        finally:
            with self._lock:
                self._proc = None

    def start(self, action: str, cfg: dict) -> tuple[bool, str]:
        with self._lock:
            if self._running:
                return False, f"Already running: {self._action}"
            self._running = True
            self._action = action
            self._last_rc = None
            self._cancel = False
            self._logs.clear()
            self._log_count = 0
        try:
            save_config(cfg)
            thread = threading.Thread(target=self._worker, args=(action, dict(cfg)), daemon=True)
            thread.start()
        except (OSError, RuntimeError, TypeError, ValueError) as exc:
            with self._lock:
                self._running = False
                self._last_rc = 1
            return False, f"Cannot start {action}: {exc}"
        return True, f"Started {action}"

    def _worker(self, action: str, cfg: dict) -> None:
        rc = 0
        try:
            work_dir = validate_work_dir(Path(cfg.get("work_dir") or DEFAULT_WORK))
            disc = resolve_disc_source(cfg.get("disc_path", ""), work_dir, self.log)
            exe = work_dir / "extracted" / "SLUS_005.62"

            if self._cancel:
                rc = 130
            elif action == "verify_disc":
                rc = self._run_subprocess(build_action_command("verify_disc", cfg, disc, exe))
            elif action == "extract":
                disc, exe = extract_assets(str(disc), str(work_dir), bool(cfg.get("extract_all")), self.log)
                rc = 0
            elif action == "verify_runs":
                if not exe.exists():
                    disc, exe = extract_assets(str(disc), str(work_dir), bool(cfg.get("extract_all")), self.log)
                if not self._cancel:
                    rc = self._run_subprocess(build_action_command("verify_runs", cfg, disc, exe))
            elif action in ("build_play", "play"):
                if not exe.exists():
                    disc, exe = extract_assets(str(disc), str(work_dir), bool(cfg.get("extract_all")), self.log)
                if not self._cancel:
                    announcer = self._start_announcer(cfg) if action == "play" else None
                    try:
                        rc = self._run_subprocess(build_action_command(action, cfg, disc, exe))
                    finally:
                        if announcer:
                            announcer.stop()
            elif action == "setup_and_play":
                rc = self._run_subprocess(build_action_command("verify_disc", cfg, disc, exe))
                if rc == 0 and not self._cancel:
                    disc, exe = extract_assets(str(disc), str(work_dir), bool(cfg.get("extract_all")), self.log)
                if rc == 0 and not self._cancel:
                    announcer = self._start_announcer(cfg)
                    try:
                        rc = self._run_subprocess(build_action_command("play", cfg, disc, exe))
                    finally:
                        if announcer:
                            announcer.stop()
            else:
                raise ValueError(f"Unknown action: {action}")
            if self._cancel:
                rc = 130
                self.log(f"\n=== Cancelled '{action}' ===")
            else:
                self.log(f"\n=== Completed '{action}' (exit {rc}) ===")
        except (Exception, SystemExit) as exc:
            # The command-line build helpers use SystemExit for setup and overlay errors.
            rc = 1
            self.log(f"\nERROR: {exc}")
        finally:
            with self._lock:
                self._running = False
                self._last_rc = rc

    def _start_announcer(self, cfg: dict) -> lobby_mod.RoomAnnouncer | None:
        omode = cfg.get("online_mode", "offline")
        if omode not in ("host_direct", "host_relay"):
            return None
        announcer = lobby_mod.RoomAnnouncer(
            room_code=int(cfg.get("room_code") or 1999),
            room_name=str(cfg.get("room_name") or "OpenTerasKasi Arena"),
            direct_port=int(cfg.get("net_port") or 7845),
            relay_mode=(omode == "host_relay"),
            delay=max(1, min(30, int(cfg.get("input_delay") or 2))),
            lobby_server=str(cfg.get("relay_server") or ""),
            game_id=GAME_ID,
        )
        announcer.start()
        self.log(f"[online] announcing room '{announcer.room_name}' (code {announcer.room_code}) on LAN & lobby server")
        return announcer


def list_directory_entries(path_str: str, mode: str = "file") -> dict:
    """List directory entries for the local web file/folder picker."""
    if not path_str.strip():
        for cand in (Path.home() / "Downloads", Path.home(), ROOT.parent):
            if cand.exists():
                p = cand.resolve()
                break
        else:
            p = Path("/").resolve()
    else:
        p = Path(path_str).expanduser().resolve()
        if p.is_file():
            p = p.parent
    if not p.exists() or not p.is_dir():
        p = Path.home().resolve()

    allowed_ext = {".cue", ".bin", ".iso", ".img", ".zip"}
    entries = []
    try:
        for child in sorted(p.iterdir(), key=lambda c: (not c.is_dir(), c.name.lower())):
            if child.name.startswith("."):
                continue
            is_dir = child.is_dir()
            if mode == "dir" and not is_dir:
                continue
            if mode == "file" and not is_dir and child.suffix.lower() not in allowed_ext:
                continue
            entries.append({"name": child.name, "path": str(child), "is_dir": is_dir})
    except PermissionError:
        pass
    parent = str(p.parent) if p.parent != p else ""
    return {"cwd": str(p), "parent": parent, "entries": entries}


PLAYER_OPTIONS_HTML = "\n".join(f'<option value="{mid}">{label}</option>' for mid, label in ONLINE_MODES)

WEB_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>OpenTerasKasi — Setup, Extractor &amp; Launcher</title>
<style>
  :root { --bg:#0d1117; --card:#161b22; --border:#30363d; --text:#e6edf3; --muted:#8b949e; --accent:#f0b429; --ok:#3fb950; --warn:#d29922; --err:#f85149; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); }
  .wrap { max-width:960px; margin:24px auto; padding:0 16px 32px; }
  h1 { margin:0 0 4px; font-size:1.55rem; color:var(--accent); }
  .sub { color:var(--muted); margin:0 0 18px; font-size:.92rem; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:10px; padding:16px; margin-bottom:14px; }
  .badges { display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:10px; }
  .badge { border:1px solid var(--border); border-radius:8px; padding:10px 12px; background:#0f141b; }
  .badge .k { font-size:.75rem; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; }
  .badge .v { font-size:.88rem; margin-top:4px; word-break:break-word; }
  .ok { border-color:rgba(63,185,80,.55); } .ok .k { color:var(--ok); }
  .warn { border-color:rgba(210,153,34,.45); } .warn .k { color:var(--warn); }
  .row { display:flex; gap:8px; align-items:center; margin-bottom:10px; flex-wrap:wrap; }
  label.fld { width:145px; font-size:.9rem; color:var(--muted); }
  input[type=text], input[type=number], select { flex:1; min-width:160px; padding:8px 10px; border-radius:6px; border:1px solid var(--border); background:#0d1117; color:var(--text); font-family:ui-monospace,Consolas,monospace; font-size:.85rem; }
  .online-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:8px 12px; margin-bottom:10px; }
  .online-grid label { display:flex; flex-direction:column; gap:4px; font-size:.8rem; color:var(--muted); }
  .lobby-list { border:1px solid var(--border); border-radius:6px; background:#090d12; max-height:140px; overflow:auto; margin-top:8px; }
  .lobby-row { display:flex; gap:10px; align-items:center; padding:7px 10px; border-bottom:1px solid #1c2128; font-size:.84rem; cursor:pointer; }
  .lobby-row:hover { background:#1f2937; }
  .pill { font-size:.72rem; padding:2px 7px; border-radius:99px; border:1px solid var(--border); color:var(--accent); }
  button { padding:8px 14px; border-radius:6px; border:1px solid var(--border); background:#21262d; color:var(--text); cursor:pointer; font-size:.88rem; font-weight:500; }
  button:hover:not(:disabled) { background:#30363d; }
  button.primary { background:var(--accent); color:#111; border-color:var(--accent); font-weight:700; }
  button.primary:hover:not(:disabled) { filter:brightness(1.08); }
  button.danger { border-color:var(--err); color:var(--err); }
  button:disabled { opacity:.45; cursor:not-allowed; }
  .checks { display:flex; gap:18px; flex-wrap:wrap; margin:8px 0 4px; font-size:.88rem; }
  .checks label { display:flex; align-items:center; gap:6px; cursor:pointer; }
  .actions { display:flex; gap:8px; flex-wrap:wrap; margin-top:10px; }
  pre#log { margin:0; height:290px; overflow:auto; background:#090d12; border:1px solid var(--border); border-radius:8px; padding:12px; font:12.5px/1.45 ui-monospace,SFMono-Regular,Consolas,monospace; white-space:pre-wrap; }
  .modal-bg { position:fixed; inset:0; background:rgba(0,0,0,.72); display:none; align-items:center; justify-content:center; z-index:99; }
  .modal { background:var(--card); border:1px solid var(--border); border-radius:10px; width:min(680px,94vw); max-height:80vh; display:flex; flex-direction:column; padding:14px; }
  .modal-list { overflow:auto; border:1px solid var(--border); border-radius:6px; background:#0d1117; margin:10px 0; max-height:48vh; }
  .item { padding:7px 10px; cursor:pointer; border-bottom:1px solid #1c2128; font-family:ui-monospace,Consolas,monospace; font-size:.84rem; }
  .item:hover { background:#1f2937; }
</style>
</head>
<body>
<div class="wrap">
  <h1>OpenTerasKasi — Setup, Asset Extractor &amp; Launcher</h1>
  <p class="sub">Star Wars: Masters of Teräs Käsi (US SLUS-00562) · Clean-room native PlayStation port (bring your own disc image)</p>

  <div class="card"><div class="badges" id="badges"></div></div>

  <div class="card">
    <div class="row">
      <label class="fld">Disc (.cue/.bin/.iso/.zip)</label>
      <input id="disc_path" type="text" placeholder="Select your .cue sheet (recommended for Red Book CD-DA), .bin, .iso, or .zip">
      <button onclick="openBrowser('disc_path','file')">Browse File…</button>
      <button onclick="openBrowser('disc_path','dir')">Folder…</button>
    </div>
    <div class="row">
      <label class="fld">Work / Extract Folder</label>
      <input id="work_dir" type="text" placeholder="External folder outside git checkout">
      <button onclick="openBrowser('work_dir','dir')">Browse…</button>
    </div>
    <div class="row">
      <label class="fld">SDL3 Folder (optional)</label>
      <input id="sdl_dir" type="text" placeholder="Windows SDL3-devel path (leave blank on Linux/macOS pkg-config)">
      <button onclick="openBrowser('sdl_dir','dir')">Browse…</button>
    </div>
    <div class="row">
      <label class="fld">Roster Pack Folder (optional)</label>
      <input id="roster_dir" type="text" placeholder="External OTK-ROSTER v1 folder (leave blank for vanilla Teräs Käsi)">
      <button onclick="openBrowser('roster_dir','dir')">Browse…</button>
    </div>
    <div class="checks">
      <label><input id="disable_devices" type="checkbox" checked> Disable all 8 hardware device models</label>
      <label><input id="use_port" type="checkbox"> Native C</label>
      <label><input id="extract_all" type="checkbox"> Also extract FILE.WFF &amp; MOVIE.STR</label>
      <label><input id="instant_cd" type="checkbox"> Instant CD loads</label>
      <label><input id="mute" type="checkbox"> Mute audio</label>
    </div>
    <div class="actions">
      <button class="primary" data-act="setup_and_play" onclick="runAct('setup_and_play')">★ Extract, Build &amp; Play</button>
      <button data-act="verify_disc" onclick="runAct('verify_disc')">1. Verify Disc</button>
      <button data-act="extract" onclick="runAct('extract')">2. Extract Assets &amp; Overlays</button>
      <button data-act="verify_runs" onclick="runAct('verify_runs')">3. Verify Device-Free Runs</button>
      <button data-act="build_play" onclick="runAct('build_play')">4. Build Windowed Player</button>
      <button data-act="play" onclick="runAct('play')">▶ Launch Game</button>
      <button class="danger" id="btnCancel" onclick="cancelAct()" disabled>Cancel</button>
    </div>
  </div>

  <div class="card">
    <div class="row" style="margin-bottom:8px">
      <strong style="color:var(--accent)">Players, Controls &amp; Online Lobbies</strong>
      <span id="srvBadge" class="pill" style="margin-left:auto">Lobby Server: Stopped</span>
    </div>
    <div class="row">
      <label class="fld">Multiplayer Mode</label>
      <select id="online_mode">{PLAYER_OPTIONS_HTML}</select>
    </div>
    <details style="margin-bottom:12px">
      <summary style="cursor:pointer">Keyboard &amp; gamepad controls · Start with Enter or Right Ctrl for local P2</summary>
      <div style="white-space:pre-line;font-size:.9rem;margin-top:8px">{CONTROLS}</div>
    </details>
    <div class="online-grid">
      <label>Direct Host UDP Port<input id="net_port" type="number" min="1" max="65535" value="7845"></label>
      <label>Direct Join Address (HOST:PORT)<input id="net_host" type="text" placeholder="127.0.0.1:7845"></label>
      <label>Lobby / Relay Server (HOST:PORT)<input id="relay_server" type="text" placeholder="127.0.0.1:7847"></label>
      <label>Room Code (Relay / Lobby)<input id="room_code" type="number" min="1" max="999999" value="1999"></label>
      <label>Room Name<input id="room_name" type="text" placeholder="OpenTerasKasi Arena"></label>
      <label>Input Delay (frames, 1–30)<input id="input_delay" type="number" min="1" max="30" value="2"></label>
    </div>
    <div class="actions" style="margin-top:4px">
      <button onclick="refreshLobbies()">↻ Refresh Lobbies (LAN + Server)</button>
      <button id="btnLobbySrv" onclick="toggleLobbyServer()">Start Local Lobby/Relay Server (UDP 7847)</button>
      <span style="color:var(--muted);font-size:.82rem;margin-left:6px">Click any discovered lobby below to auto-fill Join settings, then click Launch Game.</span>
    </div>
    <div class="lobby-list" id="lobbyList"><div class="lobby-row" style="color:var(--muted);cursor:default">No lobbies queried yet — click "Refresh Lobbies".</div></div>
  </div>

  <div class="card">
    <pre id="log">Ready. Pick your US SLUS-00562 disc image (.cue recommended for CD-DA soundtrack), then click "Extract Assets &amp; Overlays" or "Extract, Build &amp; Play".</pre>
  </div>
</div>

<div class="modal-bg" id="modalBg">
  <div class="modal">
    <div class="row" style="margin-bottom:4px">
      <strong id="modalTitle">Browse</strong>
      <span id="modalCwd" style="margin-left:auto;color:var(--muted);font-size:.82rem"></span>
    </div>
    <div class="modal-list" id="modalList"></div>
    <div class="row" style="justify-content:flex-end;margin:0">
      <button id="btnSelectDir" onclick="selectCurrentDir()">Select This Folder</button>
      <button onclick="closeBrowser()">Close</button>
    </div>
  </div>
</div>

<script>
let logIdx = 0, browseTarget = '', browseMode = 'file', browseCwd = '', localLobbyRunning = false;
function getCfg() {
  return {
    disc_path: document.getElementById('disc_path').value,
    work_dir: document.getElementById('work_dir').value,
    sdl_dir: document.getElementById('sdl_dir').value,
    roster_dir: document.getElementById('roster_dir').value,
    use_port: document.getElementById('use_port').checked,
    disable_devices: document.getElementById('disable_devices').checked,
    extract_all: document.getElementById('extract_all').checked,
    instant_cd: document.getElementById('instant_cd').checked,
    mute: document.getElementById('mute').checked,
    online_mode: document.getElementById('online_mode').value,
    net_port: parseInt(document.getElementById('net_port').value || '7845', 10),
    net_host: document.getElementById('net_host').value,
    relay_server: document.getElementById('relay_server').value,
    room_code: parseInt(document.getElementById('room_code').value || '1999', 10),
    room_name: document.getElementById('room_name').value,
    input_delay: parseInt(document.getElementById('input_delay').value || '2', 10),
  };
}
async function refreshStatus() {
  const r = await fetch('/api/status', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(getCfg())});
  const s = await r.json();
  const items = [
    ['Disc Image', s.disc_ok, s.disc_detail],
    ['Executable', s.extracted_ok, s.extracted_detail],
    ['Fighter Overlays', s.overlays_ok, s.overlays_detail],
    ['C11 Compiler', s.cc_ok, s.cc_detail],
    ['SDL3 Front End', s.sdl_ok, s.sdl_detail],
  ];
  document.getElementById('badges').innerHTML = items.map(([k,ok,v]) =>
    `<div class="badge ${ok?'ok':'warn'}"><div class="k">${k}</div><div class="v">${v}</div></div>`
  ).join('');
}
async function init() {
  const cfg = await (await fetch('/api/config')).json();
  for (const k of ['disc_path','work_dir','sdl_dir','roster_dir','online_mode','net_port','net_host','relay_server','room_code','room_name','input_delay']) {
    if (cfg[k] !== undefined) document.getElementById(k).value = cfg[k];
  }
  for (const k of ['use_port','disable_devices','extract_all','instant_cd','mute']) document.getElementById(k).checked = !!cfg[k];
  await refreshStatus();
  await refreshLobbies();
  setInterval(pollLogs, 400);
}
function updateSrvUi(st) {
  localLobbyRunning = !!(st && st.running);
  document.getElementById('srvBadge').textContent = localLobbyRunning ? ('Lobby Server: UDP ' + st.port) : 'Lobby Server: Stopped';
  document.getElementById('btnLobbySrv').textContent = localLobbyRunning ? 'Stop Local Lobby/Relay Server' : 'Start Local Lobby/Relay Server (UDP 7847)';
}
async function refreshLobbies() {
  const r = await fetch('/api/lobbies', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({relay_server: document.getElementById('relay_server').value})});
  const data = await r.json();
  updateSrvUi(data.local_server);
  const el = document.getElementById('lobbyList');
  if (!data.rooms || !data.rooms.length) {
    el.innerHTML = '<div class="lobby-row" style="color:var(--muted);cursor:default">No open lobbies found on LAN or Lobby Server.</div>';
    return;
  }
  el.innerHTML = data.rooms.map(rm => {
    const modeTag = rm.relay_mode ? 'RELAY' : 'DIRECT';
    const target = rm.relay_mode ? ('Room #' + rm.room_code) : (rm.host_ip + ':' + rm.direct_port);
    const payload = JSON.stringify(rm).replace(/"/g, '&quot;');
    return `<div class="lobby-row" onclick="selectLobby(${payload})"><span class="pill">${modeTag}</span><strong>${rm.room_name}</strong><span style="color:var(--muted)">${target} · delay ${rm.delay}f · ${rm.players}/2 · ${rm.source.toUpperCase()}</span></div>`;
  }).join('');
}
function selectLobby(rm) {
  if (rm.relay_mode) {
    document.getElementById('online_mode').value = 'join_relay';
    document.getElementById('room_code').value = rm.room_code;
    if (rm.server) document.getElementById('relay_server').value = rm.server;
  } else {
    document.getElementById('online_mode').value = 'join_direct';
    document.getElementById('net_host').value = rm.host_ip + ':' + rm.direct_port;
  }
  refreshStatus();
}
async function toggleLobbyServer() {
  const action = localLobbyRunning ? 'stop' : 'start';
  const r = await fetch('/api/lobby_server', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action})});
  const res = await r.json();
  updateSrvUi(res.local_server);
  document.getElementById('log').textContent = res.message || '';
  if (localLobbyRunning) await refreshLobbies();
}
async function runAct(act) {
  logIdx = 0;
  document.getElementById('log').textContent = '';
  const r = await fetch('/api/run', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({action:act, config:getCfg()})});
  const res = await r.json();
  if (!res.ok) document.getElementById('log').textContent = 'Error: ' + res.message;
}
async function cancelAct() { await fetch('/api/cancel', {method:'POST'}); }
let wasRunning = false;
async function pollLogs() {
  const data = await (await fetch('/api/logs?since=' + logIdx)).json();
  if (data.lines.length) {
    const el = document.getElementById('log');
    el.textContent += (el.textContent ? '\\n' : '') + data.lines.join('\\n');
    el.scrollTop = el.scrollHeight;
    logIdx = data.total;
  }
  document.querySelectorAll('button[data-act]').forEach(b => b.disabled = data.running);
  document.getElementById('btnCancel').disabled = !data.running;
  if (wasRunning && !data.running) refreshStatus();
  wasRunning = data.running;
}
async function openBrowser(targetId, mode) {
  browseTarget = targetId; browseMode = mode;
  document.getElementById('modalTitle').textContent = mode === 'dir' ? 'Select Folder' : 'Select Disc Image (.cue / .bin / .iso / .zip)';
  document.getElementById('btnSelectDir').style.display = mode === 'dir' ? 'inline-block' : 'none';
  document.getElementById('modalBg').style.display = 'flex';
  await loadDir(document.getElementById(targetId).value);
}
function closeBrowser() { document.getElementById('modalBg').style.display = 'none'; }
function selectCurrentDir() {
  document.getElementById(browseTarget).value = browseCwd;
  closeBrowser(); refreshStatus();
}
async function loadDir(p) {
  const d = await (await fetch('/api/browse?mode=' + browseMode + '&path=' + encodeURIComponent(p || ''))).json();
  browseCwd = d.cwd;
  document.getElementById('modalCwd').textContent = d.cwd;
  let html = '';
  if (d.parent) html += `<div class="item" onclick="loadDir(${JSON.stringify(d.parent).replace(/"/g,'&quot;')})">📁 ..</div>`;
  for (const e of d.entries) {
    const q = JSON.stringify(e.path).replace(/"/g,'&quot;');
    if (e.is_dir) html += `<div class="item" onclick="loadDir(${q})">📁 ${e.name}/</div>`;
    else html += `<div class="item" onclick="pickFile(${q})">💿 ${e.name}</div>`;
  }
  document.getElementById('modalList').innerHTML = html || '<div class="item" style="color:var(--muted)">(no matching files)</div>';
}
function pickFile(p) {
  document.getElementById(browseTarget).value = p;
  closeBrowser(); refreshStatus();
}
for (const id of ['use_port','disc_path','work_dir','sdl_dir','roster_dir','online_mode','net_port','net_host','relay_server','room_code','room_name','input_delay']) document.getElementById(id).addEventListener('change', refreshStatus);
init();
</script>
</body>
</html>
""".replace("{PLAYER_OPTIONS_HTML}", PLAYER_OPTIONS_HTML).replace("{CONTROLS}", CONTROLS)


def make_web_handler(tasks: TaskManager, local_lobby: LocalLobbyManager | None = None):
    if local_lobby is None:
        local_lobby = LocalLobbyManager()
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            return

        def _send_json(self, obj: dict, status: int = 200) -> None:
            body = json.dumps(obj).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict:
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8") or "{}")

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/":
                body = WEB_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif parsed.path == "/api/config":
                self._send_json(load_config())
            elif parsed.path == "/api/logs":
                qs = urllib.parse.parse_qs(parsed.query)
                since = int((qs.get("since") or ["0"])[0])
                self._send_json(tasks.snapshot(since))
            elif parsed.path == "/api/browse":
                qs = urllib.parse.parse_qs(parsed.query)
                path_str = (qs.get("path") or [""])[0]
                mode = (qs.get("mode") or ["file"])[0]
                self._send_json(list_directory_entries(path_str, mode))
            else:
                self._send_json({"error": "not found"}, 404)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/api/status":
                cfg = self._read_json()
                save_config({**load_config(), **cfg})
                self._send_json(inspect_status(cfg))
            elif parsed.path == "/api/run":
                req = self._read_json()
                ok, msg = tasks.start(req.get("action", ""), req.get("config") or load_config())
                self._send_json({"ok": ok, "message": msg}, 200 if ok else 409)
            elif parsed.path == "/api/cancel":
                tasks.cancel()
                self._send_json({"ok": True})
            elif parsed.path == "/api/lobbies":
                req = self._read_json()
                rooms = discover_lobbies(str(req.get("relay_server") or ""))
                self._send_json({"rooms": rooms, "local_server": local_lobby.status()})
            elif parsed.path == "/api/lobby_server":
                req = self._read_json()
                act = req.get("action", "start")
                port = int(req.get("port") or lobby_mod.DEFAULT_PORT)
                ok, msg = local_lobby.stop() if act == "stop" else local_lobby.start(port)
                self._send_json({"ok": ok, "message": msg, "local_server": local_lobby.status()})
            else:
                self._send_json({"error": "not found"}, 404)

    return Handler


def run_web_gui(port: int = 0, open_browser: bool = True) -> int:
    tasks = TaskManager()
    local_lobby = LocalLobbyManager()
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", port), make_web_handler(tasks, local_lobby))
    actual_port = httpd.server_address[1]
    url = f"http://127.0.0.1:{actual_port}/"
    print(f"OpenTerasKasi Setup & Launcher GUI running at {url} (Ctrl+C to stop)", flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        local_lobby.stop()
        httpd.server_close()
    return 0


def run_tk_gui() -> int:
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext, ttk

    tasks = TaskManager()
    local_lobby = LocalLobbyManager()
    cfg = load_config()

    root = tk.Tk()
    root.title("OpenTerasKasi — Setup, Asset Extractor & Online Launcher (SLUS-00562)")
    root.geometry("920x800")
    root.minsize(760, 680)

    style = ttk.Style()
    if "clam" in style.theme_names():
        style.theme_use("clam")

    main = ttk.Frame(root, padding=12)
    main.pack(fill=tk.BOTH, expand=True)

    ttk.Label(main, text="OpenTerasKasi — Star Wars: Masters of Teräs Käsi (US SLUS-00562)",
              font=("TkDefaultFont", 13, "bold")).pack(anchor=tk.W)
    ttk.Label(main, text="Clean-room native PlayStation port. Select your own disc image (.cue recommended for CD-DA), extract assets outside git, and play.").pack(anchor=tk.W, pady=(2, 10))

    status_frame = ttk.LabelFrame(main, text="Status", padding=8)
    status_frame.pack(fill=tk.X, pady=(0, 8))
    status_vars = {k: tk.StringVar(value="…") for k in ("disc", "exe", "ovl", "cc", "sdl")}
    for col, (k, title) in enumerate([("disc", "Disc"), ("exe", "Executable"), ("ovl", "Overlays"), ("cc", "Compiler"), ("sdl", "SDL3")]):
        cell = ttk.Frame(status_frame)
        cell.grid(row=0, column=col, sticky=tk.W, padx=(0, 14))
        ttk.Label(cell, text=title, font=("TkDefaultFont", 8, "bold")).pack(anchor=tk.W)
        ttk.Label(cell, textvariable=status_vars[k]).pack(anchor=tk.W)

    form = ttk.LabelFrame(main, text="Paths & Options", padding=8)
    form.pack(fill=tk.X, pady=(0, 8))

    disc_var = tk.StringVar(value=cfg["disc_path"])
    work_var = tk.StringVar(value=cfg["work_dir"])
    sdl_var = tk.StringVar(value=cfg["sdl_dir"])
    roster_var = tk.StringVar(value=cfg["roster_dir"])
    use_port_var = tk.BooleanVar(value=bool(cfg["use_port"]))
    dis_var = tk.BooleanVar(value=bool(cfg["disable_devices"]))
    all_var = tk.BooleanVar(value=bool(cfg["extract_all"]))
    icd_var = tk.BooleanVar(value=bool(cfg["instant_cd"]))
    mute_var = tk.BooleanVar(value=bool(cfg["mute"]))
    omode_labels = [lbl for _, lbl in ONLINE_MODES]
    omode_l2i = {lbl: mid for mid, lbl in ONLINE_MODES}
    omode_i2l = {mid: lbl for mid, lbl in ONLINE_MODES}
    omode_var = tk.StringVar(value=omode_i2l.get(cfg["online_mode"], omode_labels[0]))
    net_port_var = tk.StringVar(value=str(cfg["net_port"]))
    net_host_var = tk.StringVar(value=str(cfg["net_host"]))
    relay_var = tk.StringVar(value=str(cfg["relay_server"]))
    room_code_var = tk.StringVar(value=str(cfg["room_code"]))
    room_name_var = tk.StringVar(value=str(cfg["room_name"]))
    delay_var = tk.StringVar(value=str(cfg["input_delay"]))

    def current_cfg() -> dict:
        def _int(v: str, default: int) -> int:
            try:
                return int(v)
            except ValueError:
                return default
        return {
            "disc_path": disc_var.get(),
            "work_dir": work_var.get(),
            "sdl_dir": sdl_var.get(),
            "roster_dir": roster_var.get(),
            "use_port": use_port_var.get(),
            "disable_devices": dis_var.get(),
            "extract_all": all_var.get(),
            "instant_cd": icd_var.get(),
            "mute": mute_var.get(),
            "scale": 3,
            "online_mode": omode_l2i.get(omode_var.get(), "offline"),
            "net_port": _int(net_port_var.get(), 7845),
            "net_host": net_host_var.get(),
            "relay_server": relay_var.get(),
            "room_code": _int(room_code_var.get(), 1999),
            "room_name": room_name_var.get(),
            "input_delay": _int(delay_var.get(), 2),
        }

    def refresh_status() -> None:
        st = inspect_status(current_cfg())
        status_vars["disc"].set(("OK: " if st["disc_ok"] else "-- ") + st["disc_detail"])
        status_vars["exe"].set(("OK: " if st["extracted_ok"] else "-- ") + st["extracted_detail"])
        status_vars["ovl"].set(("OK: " if st["overlays_ok"] else "-- ") + st["overlays_detail"])
        status_vars["cc"].set(("OK: " if st["cc_ok"] else "-- ") + Path(st["cc_detail"]).name)
        status_vars["sdl"].set(("OK: " if st["sdl_ok"] else "-- ") + st["sdl_detail"])

    def browse_disc_file() -> None:
        p = filedialog.askopenfilename(
            title="Select Masters of Teras Kasi disc image",
            filetypes=[("PlayStation Disc / Backup", "*.cue *.bin *.iso *.img *.zip"), ("All files", "*.*")],
        )
        if p:
            disc_var.set(p)
            save_config(current_cfg())
            refresh_status()

    def browse_dir(var: tk.StringVar, title: str) -> None:
        p = filedialog.askdirectory(title=title)
        if p:
            var.set(p)
            save_config(current_cfg())
            refresh_status()

    for r_idx, (label, var, browse_fn) in enumerate([
        ("Disc (.cue/.bin/.iso/.zip):", disc_var, browse_disc_file),
        ("Work / Extract Folder:", work_var, lambda: browse_dir(work_var, "Select external work folder")),
        ("SDL3 Folder (optional):", sdl_var, lambda: browse_dir(sdl_var, "Select unpacked SDL3 folder")),
        ("Roster Pack Folder (optional):", roster_var, lambda: browse_dir(roster_var, "Select external OTK-ROSTER v1 folder")),
    ]):
        ttk.Label(form, text=label).grid(row=r_idx, column=0, sticky=tk.W, pady=3)
        ttk.Entry(form, textvariable=var, width=68).grid(row=r_idx, column=1, sticky=tk.EW, padx=6, pady=3)
        ttk.Button(form, text="Browse…", command=browse_fn).grid(row=r_idx, column=2, pady=3)
    form.columnconfigure(1, weight=1)

    opts = ttk.Frame(form)
    opts.grid(row=4, column=0, columnspan=3, sticky=tk.W, pady=(6, 0))
    ttk.Checkbutton(form, text="Native C", variable=use_port_var).grid(
        row=5, column=0, columnspan=3, sticky=tk.W)
    ttk.Checkbutton(opts, text="Disable all 8 hardware device models", variable=dis_var).pack(side=tk.LEFT, padx=(0, 14))
    ttk.Checkbutton(opts, text="Also extract FILE.WFF & MOVIE.STR", variable=all_var).pack(side=tk.LEFT, padx=(0, 14))
    ttk.Checkbutton(opts, text="Instant CD loads", variable=icd_var).pack(side=tk.LEFT, padx=(0, 14))
    ttk.Checkbutton(opts, text="Mute", variable=mute_var).pack(side=tk.LEFT)

    online_frame = ttk.LabelFrame(main, text="Players, Controls & Online Lobbies", padding=8)
    online_frame.pack(fill=tk.X, pady=(0, 8))
    ttk.Label(online_frame, text="Mode:").grid(row=0, column=0, sticky=tk.W, pady=2)
    player_row = ttk.Frame(online_frame)
    player_row.grid(row=0, column=1, columnspan=3, sticky=tk.EW, padx=(6, 0), pady=2)
    ttk.Combobox(player_row, textvariable=omode_var, values=omode_labels, state="readonly").pack(
        side=tk.LEFT, fill=tk.X, expand=True
    )
    ttk.Button(player_row, text="Keyboard & gamepad controls",
               command=lambda: messagebox.showinfo("Controls", CONTROLS, parent=root)).pack(side=tk.RIGHT, padx=(6, 0))
    ttk.Label(online_frame, text="Host UDP Port:").grid(row=1, column=0, sticky=tk.W, pady=2)
    ttk.Entry(online_frame, textvariable=net_port_var, width=14).grid(row=1, column=1, sticky=tk.EW, padx=6, pady=2)
    ttk.Label(online_frame, text="Join HOST:PORT:").grid(row=1, column=2, sticky=tk.W, pady=2)
    ttk.Entry(online_frame, textvariable=net_host_var, width=22).grid(row=1, column=3, sticky=tk.EW, padx=(6, 0), pady=2)
    ttk.Label(online_frame, text="Lobby/Relay Server:").grid(row=2, column=0, sticky=tk.W, pady=2)
    ttk.Entry(online_frame, textvariable=relay_var, width=22).grid(row=2, column=1, sticky=tk.EW, padx=6, pady=2)
    ttk.Label(online_frame, text="Room Code / Delay:").grid(row=2, column=2, sticky=tk.W, pady=2)
    rc_box = ttk.Frame(online_frame)
    rc_box.grid(row=2, column=3, sticky=tk.EW, padx=(6, 0), pady=2)
    ttk.Entry(rc_box, textvariable=room_code_var, width=10).pack(side=tk.LEFT, padx=(0, 6))
    ttk.Entry(rc_box, textvariable=delay_var, width=5).pack(side=tk.LEFT, padx=(0, 6))
    ttk.Entry(rc_box, textvariable=room_name_var).pack(side=tk.LEFT, fill=tk.X, expand=True)
    online_frame.columnconfigure(1, weight=1)
    online_frame.columnconfigure(3, weight=1)

    lobby_rows: list[dict] = []
    lobby_list = tk.Listbox(online_frame, height=3, font=("Courier", 9))
    lobby_list.grid(row=3, column=0, columnspan=4, sticky=tk.EW, pady=(6, 4))

    def on_pick_lobby(_evt=None) -> None:
        sel = lobby_list.curselection()
        if not sel or sel[0] >= len(lobby_rows):
            return
        rm = lobby_rows[sel[0]]
        if rm.get("relay_mode"):
            omode_var.set(omode_i2l["join_relay"])
            room_code_var.set(str(rm["room_code"]))
            if rm.get("server"):
                relay_var.set(rm["server"])
        else:
            omode_var.set(omode_i2l["join_direct"])
            net_host_var.set(f"{rm['host_ip']}:{rm['direct_port']}")

    lobby_list.bind("<<ListboxSelect>>", on_pick_lobby)

    def refresh_lobbies_tk() -> None:
        lobby_rows.clear()
        lobby_list.delete(0, tk.END)
        for rm in discover_lobbies(relay_var.get()):
            lobby_rows.append(rm)
            tag = "RELAY" if rm["relay_mode"] else "DIRECT"
            dest = f"Room #{rm['room_code']}" if rm["relay_mode"] else f"{rm['host_ip']}:{rm['direct_port']}"
            lobby_list.insert(tk.END, f"[{tag}] {rm['room_name']} ({dest}, delay {rm['delay']}f, {rm['players']}/2)")
        if not lobby_rows:
            lobby_list.insert(tk.END, "(No open lobbies found on LAN or Lobby Server)")

    lobby_btn_bar = ttk.Frame(online_frame)
    lobby_btn_bar.grid(row=4, column=0, columnspan=4, sticky=tk.W)
    ttk.Button(lobby_btn_bar, text="Refresh Lobbies (LAN + Server)", command=refresh_lobbies_tk).pack(side=tk.LEFT, padx=(0, 8))
    srv_btn_var = tk.StringVar(value="Start Local Lobby/Relay Server (UDP 7847)")

    def toggle_srv_tk() -> None:
        if local_lobby.status()["running"]:
            _, msg = local_lobby.stop()
            srv_btn_var.set("Start Local Lobby/Relay Server (UDP 7847)")
        else:
            ok, msg = local_lobby.start()
            if ok:
                srv_btn_var.set(f"Stop Local Lobby/Relay Server (UDP {local_lobby.status()['port']})")
        log_box.configure(state=tk.NORMAL)
        log_box.insert(tk.END, f"[lobby] {msg}\n")
        log_box.see(tk.END)
        log_box.configure(state=tk.DISABLED)

    ttk.Button(lobby_btn_bar, textvariable=srv_btn_var, command=toggle_srv_tk).pack(side=tk.LEFT)

    def on_close() -> None:
        local_lobby.stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    btns = ttk.Frame(main)
    btns.pack(fill=tk.X, pady=(0, 8))
    action_buttons: list[ttk.Button] = []
    log_box = scrolledtext.ScrolledText(main, wrap=tk.WORD, font=("Courier", 9), height=18)
    log_box.pack(fill=tk.BOTH, expand=True)
    log_box.insert(tk.END, "Ready. Pick your US SLUS-00562 disc image (.cue recommended for CD-DA), then click 'Extract, Build & Play'.\n")
    log_box.configure(state=tk.DISABLED)

    state = {"idx": 0, "was_running": False}

    def run_action(act: str) -> None:
        state["idx"] = 0
        log_box.configure(state=tk.NORMAL)
        log_box.delete("1.0", tk.END)
        log_box.configure(state=tk.DISABLED)
        ok, msg = tasks.start(act, current_cfg())
        if not ok:
            log_box.configure(state=tk.NORMAL)
            log_box.insert(tk.END, msg + "\n")
            log_box.configure(state=tk.DISABLED)

    for text, act in [
        ("Extract, Build & Play", "setup_and_play"),
        ("1. Verify Disc", "verify_disc"),
        ("2. Extract Assets", "extract"),
        ("3. Verify Runs", "verify_runs"),
        ("4. Build Player", "build_play"),
        ("Launch Game", "play"),
    ]:
        b = ttk.Button(btns, text=text, command=lambda a=act: run_action(a))
        b.pack(side=tk.LEFT, padx=(0, 6))
        action_buttons.append(b)
    cancel_btn = ttk.Button(btns, text="Cancel", command=tasks.cancel, state=tk.DISABLED)
    cancel_btn.pack(side=tk.RIGHT)

    def poll() -> None:
        snap = tasks.snapshot(state["idx"])
        if snap["lines"]:
            log_box.configure(state=tk.NORMAL)
            log_box.insert(tk.END, "\n".join(snap["lines"]) + "\n")
            log_box.see(tk.END)
            log_box.configure(state=tk.DISABLED)
            state["idx"] = snap["total"]
        for b in action_buttons:
            b.configure(state=tk.DISABLED if snap["running"] else tk.NORMAL)
        cancel_btn.configure(state=tk.NORMAL if snap["running"] else tk.DISABLED)
        if state["was_running"] and not snap["running"]:
            refresh_status()
        state["was_running"] = snap["running"]
        root.after(200, poll)

    refresh_status()
    root.after(200, poll)
    root.mainloop()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--web", action="store_true", help="launch the local browser GUI instead of tkinter")
    parser.add_argument("--port", type=int, default=0, help="port for --web (default: auto)")
    parser.add_argument("--no-browser", action="store_true", help="with --web: do not auto-open the browser")
    parser.add_argument("--extract-only", action="store_true", help="headless CLI extract & verify mode")
    parser.add_argument("--disc", help="with --extract-only: path to .cue, .bin, .iso, folder, or .zip")
    parser.add_argument("--work", help="with --extract-only: external destination work directory")
    parser.add_argument("--all-files", action="store_true", help="with --extract-only: also extract FILE.WFF and MOVIE.STR")
    args = parser.parse_args(argv)

    if args.extract_only:
        cfg = load_config()
        disc = args.disc or cfg["disc_path"]
        work = args.work or cfg["work_dir"]
        extract_assets(disc, work, extract_all=args.all_files, log=print)
        return 0
    if args.web:
        return run_web_gui(port=args.port, open_browser=not args.no_browser)
    try:
        return run_tk_gui()
    except Exception as exc:
        print(f"tkinter desktop UI unavailable ({exc}); falling back to local browser GUI...", flush=True)
        return run_web_gui(port=args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    sys.exit(main())
