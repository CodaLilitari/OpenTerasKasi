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
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build_headless as headless  # noqa: E402
import build_play as play_tool  # noqa: E402

CONFIG_FILE = ROOT / "build" / "gui-config.json"
DEFAULT_WORK = (ROOT.parent / "psx-work" / "motk").resolve()
ALL_DEVICES = "sio0,cdrom,gpu,mdec,spu,dma"


def default_config() -> dict:
    return {
        "disc_path": "",
        "work_dir": str(DEFAULT_WORK),
        "sdl_dir": os.environ.get("SDL3_DIR", ""),
        "disable_devices": True,
        "extract_all": False,
        "instant_cd": False,
        "mute": False,
        "scale": 3,
    }


def load_config() -> dict:
    cfg = default_config()
    if CONFIG_FILE.exists():
        try:
            saved = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                cfg.update({k: v for k, v in saved.items() if k in cfg})
        except (OSError, json.JSONDecodeError):
            pass
    return cfg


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
    """Prefer .cue (preserves 16 Red Book CD-DA tracks), then Track 01 .bin, then .iso."""
    cues = sorted(folder.rglob("*.cue"))
    if cues:
        return cues[0]
    bins = sorted(folder.rglob("*.bin"))
    if bins:
        for b in bins:
            if "track 01" in b.name.lower() or "track01" in b.name.lower():
                return b
        return bins[0]
    isos = sorted(folder.rglob("*.iso"))
    return isos[0] if isos else None


def safe_unpack_zip(archive: Path, dest: Path, log: Callable[[str], None]) -> Path:
    """Safely unpack a user's .zip disc backup into <work_dir>/disc/ (zip-slip guarded)."""
    dest.mkdir(parents=True, exist_ok=True)
    base = dest.resolve()
    log(f"Unpacking ZIP archive {archive.name} -> {dest} ...")
    with zipfile.ZipFile(archive, "r") as zf:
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
    found = find_disc_in_dir(base)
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
            if op.exists() and op.stat().st_size == int(r["bytes"]):
                ovl_ok_count += 1
    overlays_ok = ovl_ok_count == len(ovl_rows)
    overlays_detail = f"{ovl_ok_count}/{len(ovl_rows)} fighter overlays ready"

    cc = headless.find_cc()
    sdl_ok, sdl_detail = detect_sdl3(cfg.get("sdl_dir", ""))
    play_bin = ROOT / "build" / ("motk-play.exe" if platform.system() == "Windows" else "motk-play")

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
        if not cfg.get("disable_devices", True):
            cmd += ["--disable-device", ""]
        return cmd
    if action in ("build_play", "play"):
        cmd = [sys.executable, "-B", str(ROOT / "tools" / "build_play.py"),
               "--exe", str(exe), "--disc", str(disc), "--scale", str(cfg.get("scale", 3))]
        if cfg.get("sdl_dir", "").strip():
            cmd += ["--sdl", cfg["sdl_dir"].strip()]
        if cfg.get("disable_devices", True):
            cmd += ["--disable-device", ALL_DEVICES]
        if cfg.get("instant_cd"):
            cmd.append("--instant-cd")
        if cfg.get("mute"):
            cmd.append("--mute")
        if action == "play":
            cmd.append("--run")
        return cmd
    raise ValueError(f"Unknown action: {action}")


class TaskManager:
    """Runs long-lived setup/extract/build/play tasks on a worker thread with streaming logs."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._logs: list[str] = []
        self._running = False
        self._action = ""
        self._last_rc: int | None = None
        self._proc: subprocess.Popen | None = None
        self._cancel = False

    def log(self, line: str) -> None:
        with self._lock:
            self._logs.append(line)
            if len(self._logs) > 2000:
                self._logs = self._logs[-2000:]

    def snapshot(self, since: int = 0) -> dict:
        with self._lock:
            return {
                "running": self._running,
                "action": self._action,
                "last_rc": self._last_rc,
                "total": len(self._logs),
                "lines": self._logs[since:],
            }

    def cancel(self) -> None:
        with self._lock:
            self._cancel = True
            proc = self._proc
        if proc and proc.poll() is None:
            proc.terminate()
            self.log("[cancelled by user]")

    def _run_subprocess(self, cmd: list[str]) -> int:
        self.log("$ " + " ".join(cmd))
        proc = subprocess.Popen(
            cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, bufsize=1,
        )
        with self._lock:
            self._proc = proc
        assert proc.stdout is not None
        for line in proc.stdout:
            self.log(line.rstrip("\r\n"))
            if self._cancel:
                proc.terminate()
                break
        rc = proc.wait()
        with self._lock:
            self._proc = None
        return rc

    def start(self, action: str, cfg: dict) -> tuple[bool, str]:
        with self._lock:
            if self._running:
                return False, f"Already running: {self._action}"
            self._running = True
            self._action = action
            self._last_rc = None
            self._cancel = False
            self._logs.clear()
        save_config(cfg)
        thread = threading.Thread(target=self._worker, args=(action, dict(cfg)), daemon=True)
        thread.start()
        return True, f"Started {action}"

    def _worker(self, action: str, cfg: dict) -> None:
        rc = 0
        try:
            work_dir = validate_work_dir(Path(cfg.get("work_dir") or DEFAULT_WORK))
            disc = resolve_disc_source(cfg.get("disc_path", ""), work_dir, self.log)
            exe = work_dir / "extracted" / "SLUS_005.62"

            if action == "verify_disc":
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
                    rc = self._run_subprocess(build_action_command(action, cfg, disc, exe))
            elif action == "setup_and_play":
                rc = self._run_subprocess(build_action_command("verify_disc", cfg, disc, exe))
                if rc == 0 and not self._cancel:
                    disc, exe = extract_assets(str(disc), str(work_dir), bool(cfg.get("extract_all")), self.log)
                if rc == 0 and not self._cancel:
                    rc = self._run_subprocess(build_action_command("play", cfg, disc, exe))
            else:
                raise ValueError(f"Unknown action: {action}")
            self.log(f"\n=== Completed '{action}' (exit {rc}) ===")
        except Exception as exc:
            rc = 1
            self.log(f"\nERROR: {exc}")
        finally:
            with self._lock:
                self._running = False
                self._last_rc = rc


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
  input[type=text] { flex:1; min-width:240px; padding:8px 10px; border-radius:6px; border:1px solid var(--border); background:#0d1117; color:var(--text); font-family:ui-monospace,Consolas,monospace; font-size:.85rem; }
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
    <div class="checks">
      <label><input id="disable_devices" type="checkbox" checked> Disable all 6 hardware device models (native port)</label>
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
let logIdx = 0, browseTarget = '', browseMode = 'file', browseCwd = '';
function getCfg() {
  return {
    disc_path: document.getElementById('disc_path').value,
    work_dir: document.getElementById('work_dir').value,
    sdl_dir: document.getElementById('sdl_dir').value,
    disable_devices: document.getElementById('disable_devices').checked,
    extract_all: document.getElementById('extract_all').checked,
    instant_cd: document.getElementById('instant_cd').checked,
    mute: document.getElementById('mute').checked,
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
  for (const k of ['disc_path','work_dir','sdl_dir']) document.getElementById(k).value = cfg[k] || '';
  for (const k of ['disable_devices','extract_all','instant_cd','mute']) document.getElementById(k).checked = !!cfg[k];
  await refreshStatus();
  setInterval(pollLogs, 400);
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
for (const id of ['disc_path','work_dir','sdl_dir']) document.getElementById(id).addEventListener('change', refreshStatus);
init();
</script>
</body>
</html>
"""


def make_web_handler(tasks: TaskManager):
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
            else:
                self._send_json({"error": "not found"}, 404)

    return Handler


def run_web_gui(port: int = 0, open_browser: bool = True) -> int:
    tasks = TaskManager()
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", port), make_web_handler(tasks))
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
        httpd.server_close()
    return 0


def run_tk_gui() -> int:
    import tkinter as tk
    from tkinter import filedialog, scrolledtext, ttk

    tasks = TaskManager()
    cfg = load_config()

    root = tk.Tk()
    root.title("OpenTerasKasi — Setup, Asset Extractor & Launcher (SLUS-00562)")
    root.geometry("860x660")
    root.minsize(720, 560)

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
    dis_var = tk.BooleanVar(value=bool(cfg["disable_devices"]))
    all_var = tk.BooleanVar(value=bool(cfg["extract_all"]))
    icd_var = tk.BooleanVar(value=bool(cfg["instant_cd"]))
    mute_var = tk.BooleanVar(value=bool(cfg["mute"]))

    def current_cfg() -> dict:
        return {
            "disc_path": disc_var.get(),
            "work_dir": work_var.get(),
            "sdl_dir": sdl_var.get(),
            "disable_devices": dis_var.get(),
            "extract_all": all_var.get(),
            "instant_cd": icd_var.get(),
            "mute": mute_var.get(),
            "scale": 3,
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
    ]):
        ttk.Label(form, text=label).grid(row=r_idx, column=0, sticky=tk.W, pady=3)
        ttk.Entry(form, textvariable=var, width=68).grid(row=r_idx, column=1, sticky=tk.EW, padx=6, pady=3)
        ttk.Button(form, text="Browse…", command=browse_fn).grid(row=r_idx, column=2, pady=3)
    form.columnconfigure(1, weight=1)

    opts = ttk.Frame(form)
    opts.grid(row=3, column=0, columnspan=3, sticky=tk.W, pady=(6, 0))
    ttk.Checkbutton(opts, text="Disable all 6 hardware devices (native port)", variable=dis_var).pack(side=tk.LEFT, padx=(0, 14))
    ttk.Checkbutton(opts, text="Also extract FILE.WFF & MOVIE.STR", variable=all_var).pack(side=tk.LEFT, padx=(0, 14))
    ttk.Checkbutton(opts, text="Instant CD loads", variable=icd_var).pack(side=tk.LEFT, padx=(0, 14))
    ttk.Checkbutton(opts, text="Mute", variable=mute_var).pack(side=tk.LEFT)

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
