"""OpenEhrgeiz's launcher, v0.8.0 and repaired, on a Windows desktop.

    python ehr.py EHRGEIZ-CHECKOUT FOLDER
"""
import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "psyq-recomp/tools")]
import check_package  # noqa: E402
import pages  # noqa: E402
import psxpackage  # noqa: E402
import window as probe  # noqa: E402

NAME = "OpenEhrgeiz"
CLICKS = ["Enhanced", "Files and options", "Fighter detail", "Arcade mixes", "Apply options", "Arcade \u00b7 World", "Arcade \u00b7 US",
          "Files and options", "Back", "PlayStation", "Controls", "WASD", "Back", "Online\u2026", "Relay join", "Back", "View log", "Back",
          "Two players"]


def fake(root):
    """Enough files for the launcher to say Installed. It only looks whether they are there."""
    for name in ("ready.json", "SDL3.dll", "disc.bin", *(f"ehrgeiz-play-{t}.exe" for t in ("boot", "top00", "ez00", "rpg00", "batflg00", "batpnl00"))):
        path = root / NAME / "us/game" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}")


def tour(launcher, folder, name, clicks):
    with tempfile.TemporaryDirectory(prefix="pages ", ignore_cleanup_errors=True) as temp:
        fake(Path(temp))
        process = subprocess.Popen([launcher], cwd=temp, env=dict(os.environ, LOCALAPPDATA=temp))
        try:
            for _ in range(100):
                probe.pump(.2)
                if probe.windows(process.pid):
                    break
            probe.pump(1.5)
            window = probe.windows(process.pid)[0]
            box = probe.rect(window)
            info = probe.Monitor(ctypes.sizeof(probe.Monitor))
            probe.user.GetMonitorInfoW(probe.user.MonitorFromWindow(window, 2), ctypes.byref(info))
            free = info.work.left, info.work.top, info.work.right, info.work.bottom
            print(f"{name}: window {box}, free area {free}, off by", [(box[i] + box[i + 2] - free[i] - free[i + 2]) / 2 for i in (0, 1)], flush=True)
            pages.shoot(folder / f"{name}-00.png")
            for n, title in enumerate(clicks, 1):
                buttons = [b for b in pages.probe_children(window, title) if probe.user.IsWindowVisible(b)]
                if not buttons:
                    print(f"{name}: no button {title!r}", flush=True)
                    continue
                x, y, x2, y2 = probe.rect(buttons[0])
                probe.user.SetCursorPos((x + x2) // 2, (y + y2) // 2)
                probe.pump(.3)
                probe.user.mouse_event(2, 0, 0, 0, 0)
                probe.pump(.1)
                probe.user.mouse_event(4, 0, 0, 0, 0)
                probe.pump(.8)
                pages.shoot(folder / f"{name}-{n:02d}-{''.join(c for c in title if c.isalnum())}.png")
        finally:
            process.kill()
            process.wait()


def build(checkout, out):
    made = {}
    for name, revision in (("old", "v0.8.0"), ("new", None)):
        source, folder, work = out / (name + "-source"), out / name, out / (name + "-work")
        shutil.copytree(checkout / "launcher", source)
        folder.mkdir(parents=True)
        work.mkdir()
        if revision:
            (source / "Launcher.cs").write_bytes(subprocess.run(["git", "show", f"{revision}:launcher/Launcher.cs"], cwd=checkout, check=True, capture_output=True).stdout)
        psxpackage.build_gui(source, folder, work, NAME, "EHRGEIZ")
        made[name] = folder / (NAME + ".exe")
    return made


def check(name, launcher):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        try:
            check_package.check_window(launcher, Path(work))
        except SystemExit as error:
            print(f"check, {name}: {error}", flush=True)
        else:
            print(f"check, {name}: passed", flush=True)


def main():
    checkout, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    shots = out / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    probe.user.SetProcessDPIAware()
    if len(sys.argv) > 3:
        made = {name: out / name / (NAME + ".exe") for name in ("old", "new")}
        print("system dpi", probe.user.GetDpiForSystem(), "screen", probe.user.GetSystemMetrics(0), probe.user.GetSystemMetrics(1), flush=True)
        for name, launcher in made.items():
            check(name + " at 150 %", launcher)
            tour(launcher, shots, name + "-large", [] if name == "old" else CLICKS[:2])
        return
    made = build(checkout, out)
    for name, launcher in made.items():
        check(name, launcher)
        for state in ("ready", "enhanced"):
            subprocess.run([launcher, "--preview", shots / f"preview-{name}-{state}.png", "--preview-state", state], check=True, cwd=out)
        tour(launcher, shots, name, [] if name == "old" else CLICKS)
    # A second launcher only shows a message box, which must not pass for the launcher's window.
    first = subprocess.Popen([made["new"]], cwd=out, env=dict(os.environ, LOCALAPPDATA=str(out / "nothing")))
    probe.pump(4)
    check("second one", made["new"])
    first.kill()
    first.wait()
    pages.scale()
    pages.resolution(1920, 1080)
    pages.scale(150)
    subprocess.run([sys.executable, __file__, str(checkout), str(out), "large"])


main()
