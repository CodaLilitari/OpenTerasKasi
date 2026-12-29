"""Go through the launcher by mouse at several sizes and scales of the display, and keep a picture of the screen each time.

    python pages.py LAUNCHER.exe FOLDER
"""
import ctypes
from ctypes import wintypes as w
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import window as probe                                      # its functions, not its main()

user = probe.user
STEPS = [100, 125, 150, 175, 200, 225, 250, 300, 350, 400, 450, 500]


class LUID(ctypes.Structure):
    _fields_ = [("low", w.DWORD), ("high", w.LONG)]


class Header(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("size", w.UINT), ("adapter", LUID), ("id", w.UINT)]


class Scale(ctypes.Structure):
    _fields_ = [("header", Header), ("low", ctypes.c_int), ("now", ctypes.c_int), ("high", ctypes.c_int)]


class NewScale(ctypes.Structure):
    _fields_ = [("header", Header), ("value", ctypes.c_int)]


def source():
    paths, modes = w.UINT(), w.UINT()
    user.GetDisplayConfigBufferSizes(2, ctypes.byref(paths), ctypes.byref(modes))
    a, b = ctypes.create_string_buffer(72 * paths.value), ctypes.create_string_buffer(64 * modes.value)
    if user.QueryDisplayConfig(2, ctypes.byref(paths), a, ctypes.byref(modes), b, None):
        raise SystemExit("no display configuration")
    return LUID.from_buffer_copy(a[:8]), int.from_bytes(a[8:12], "little")


def scale(percent=None):
    adapter, number = source()
    get = Scale(Header(-3, ctypes.sizeof(Scale), adapter, number))
    print("scale:", user.DisplayConfigGetDeviceInfo(ctypes.byref(get)), get.low, get.now, get.high,
          "that is", STEPS[-get.low + get.now], "% of up to", STEPS[-get.low + get.high], "%")
    if percent:
        new = NewScale(Header(-4, ctypes.sizeof(NewScale), adapter, number), STEPS.index(percent) + get.low)
        print("set:", user.DisplayConfigSetDeviceInfo(ctypes.byref(new)))
        probe.pump(3)


def resolution(width, height):
    print(subprocess.run(["powershell", "-NoProfile", "-Command",
                          f"Set-DisplayResolution -Width {width} -Height {height} -Force; Start-Sleep 2; "
                          "Get-DisplayResolution"], capture_output=True, text=True).stdout.strip()[:200])


def shoot(picture):
    subprocess.run([sys.executable, "-c", "import ctypes,subprocess,sys; ctypes.windll.user32.SetProcessDPIAware(); print()"])
    script = ("Add-Type -TypeDefinition 'using System.Runtime.InteropServices; public class D { [DllImport(\"user32.dll\")] "
              "public static extern bool SetProcessDPIAware(); }'; [void][D]::SetProcessDPIAware(); "
              "Add-Type -A System.Windows.Forms,System.Drawing; $s=[Windows.Forms.SystemInformation]::VirtualScreen; "
              "$b=New-Object Drawing.Bitmap $s.Width,$s.Height; $g=[Drawing.Graphics]::FromImage($b); "
              "$g.CopyFromScreen($s.X,$s.Y,0,0,$b.Size); $b.Save('%s')" % picture)
    subprocess.run(["powershell", "-NoProfile", "-Command", script])


def tour(launcher, folder, name, clicks):
    with tempfile.TemporaryDirectory(prefix="pages ", ignore_cleanup_errors=True) as temp:
        game = Path(temp) / "OpenTerasKasi/us/game"
        game.mkdir(parents=True)
        (game / "ready.json").write_text("{}")                 # enough for the launcher to say Ready to play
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
            user.GetMonitorInfoW(user.MonitorFromWindow(window, 2), ctypes.byref(info))
            free = info.work.left, info.work.top, info.work.right, info.work.bottom
            print(f"{name}: window {box}, free area {free}, dpi {user.GetDpiForWindow(window)}, off by",
                  [(box[i] + box[i + 2] - free[i] - free[i + 2]) / 2 for i in (0, 1)])
            shoot(folder / f"{name}-0.png")
            for n, title in enumerate(clicks, 1):
                buttons = [b for b in probe_children(window, title) if user.IsWindowVisible(b)]
                if not buttons:
                    print(f"{name}: no button {title!r}")
                    continue
                x, y, x2, y2 = probe.rect(buttons[0])
                user.SetCursorPos((x + x2) // 2, (y + y2) // 2)
                probe.pump(.3)
                user.mouse_event(2, 0, 0, 0, 0)
                probe.pump(.1)
                user.mouse_event(4, 0, 0, 0, 0)
                probe.pump(.8)
                shoot(folder / f"{name}-{n}-{''.join(c for c in title if c.isalnum())}.png")
        finally:
            process.kill()
            process.wait()


def probe_children(window, title):
    found = []

    @probe.EACH
    def one(inner, _):
        if probe.text(inner).replace("&", "") == title:
            found.append(inner)
        return True
    user.EnumChildWindows(window, one, 0)
    return found


def main():
    user.SetProcessDPIAware()
    launcher, folder = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    tour(launcher, folder, "small", ["Controls", "WASD", "Back", "Online\u2026", "Relay join", "Back", "Picture",
                                     "Widescreen 16:9", "8\u00d7", "Back", "View log", "Back", "Two players", "Change disc",
                                     "Use installed"])
    scale()
    resolution(1920, 1080)
    scale(150)
    subprocess.run([sys.executable, __file__, str(launcher), str(folder), "large"])


def large():
    user.SetProcessDPIAware()
    launcher, folder = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    print("system dpi", user.GetDpiForSystem(), "screen", user.GetSystemMetrics(0), user.GetSystemMetrics(1))
    tour(launcher, folder, "large", ["Controls", "Back", "Picture"])
    tour(launcher.parents[1] / "old/OpenTerasKasi.exe", folder, "large-old", [])


if __name__ == "__main__":
    large() if len(sys.argv) > 3 else main()
