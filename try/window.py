"""A look at the launcher's window on a real Windows desktop: where does it open, and which clicks does it take?

    python window.py LAUNCHER.exe PICTURE.png
"""
import ctypes
from ctypes import wintypes as w
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

user = ctypes.WinDLL("user32", use_last_error=True)
HANDLE = ctypes.c_void_p
user.WindowFromPoint.argtypes, user.WindowFromPoint.restype = [w.POINT], HANDLE
user.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                 ctypes.c_int, HANDLE, HANDLE, HANDLE, HANDLE]
user.CreateWindowExW.restype = HANDLE
user.MonitorFromWindow.argtypes, user.MonitorFromWindow.restype = [HANDLE, w.DWORD], HANDLE
for name, args in dict(GetWindowRect=[HANDLE, ctypes.POINTER(w.RECT)], GetWindowTextW=[HANDLE, w.LPWSTR, ctypes.c_int],
                       GetClassNameW=[HANDLE, w.LPWSTR, ctypes.c_int], IsWindowVisible=[HANDLE], IsIconic=[HANDLE],
                       ShowWindow=[HANDLE, ctypes.c_int], DestroyWindow=[HANDLE], SetForegroundWindow=[HANDLE],
                       SetLayeredWindowAttributes=[HANDLE, w.DWORD, w.BYTE, w.DWORD], GetDpiForWindow=[HANDLE],
                       GetWindowThreadProcessId=[HANDLE, ctypes.POINTER(w.DWORD)],
                       SetWindowPos=[HANDLE, HANDLE, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.UINT],
                       PeekMessageW=[ctypes.POINTER(w.MSG), HANDLE, w.UINT, w.UINT, w.UINT],
                       PostMessageW=[HANDLE, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t]).items():
    getattr(user, name).argtypes = args
EACH = ctypes.WINFUNCTYPE(w.BOOL, HANDLE, w.LPARAM)
user.EnumWindows.argtypes = [EACH, w.LPARAM]
user.EnumChildWindows.argtypes = [HANDLE, EACH, w.LPARAM]


class Monitor(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("all", w.RECT), ("work", w.RECT), ("flags", w.DWORD)]


user.GetMonitorInfoW.argtypes = [HANDLE, ctypes.POINTER(Monitor)]


def pump(seconds):
    end, message = time.monotonic() + seconds, w.MSG()
    while time.monotonic() < end:
        while user.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
            user.TranslateMessage(ctypes.byref(message))
            user.DispatchMessageW(ctypes.byref(message))
        time.sleep(.01)


def text(window):
    buffer = ctypes.create_unicode_buffer(200)
    user.GetWindowTextW(window, buffer, 200)
    return buffer.value


def kind(window):
    buffer = ctypes.create_unicode_buffer(200)
    user.GetClassNameW(window, buffer, 200)
    return buffer.value


def rect(window):
    r = w.RECT()
    user.GetWindowRect(window, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def windows(pid):
    found = []

    @EACH
    def one(window, _):
        owner = w.DWORD()
        user.GetWindowThreadProcessId(window, ctypes.byref(owner))
        if owner.value == pid and user.IsWindowVisible(window) and text(window):
            found.append(window)
        return True
    user.EnumWindows(one, 0)
    return found


def child(window, title):
    found = []

    @EACH
    def one(inner, _):
        if text(inner) == title:
            found.append(inner)
        return True
    user.EnumChildWindows(window, one, 0)
    return found[0] if found else None


PROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, HANDLE, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t)
user.DefWindowProcW.argtypes, user.DefWindowProcW.restype = [HANDLE, w.UINT, ctypes.c_size_t, ctypes.c_ssize_t], ctypes.c_ssize_t


class Class(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("proc", PROC), ("a", ctypes.c_int), ("b", ctypes.c_int), ("instance", HANDLE),
                ("icon", HANDLE), ("cursor", HANDLE), ("brush", HANDLE), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]


answer = [1]                                                 # what the overlay says about a point in it: 1 client area, -1 not mine


@PROC
def react(window, message, a, b):
    if message == 0x84:
        return answer[0]
    return user.DefWindowProcW(window, message, a, b)


CLASS = Class(0, react, 0, 0, None, None, None, HANDLE(6), None, "an overlay")
if not user.RegisterClassW(ctypes.byref(CLASS)):
    raise SystemExit("no window class")


def overlay(box, style, alpha=1, hit=1):
    answer[0] = hit
    x, y, x2, y2 = box
    made = user.CreateWindowExW(style | 0x08000088, "an overlay", "overlay", 0x80000000, x, y, x2 - x, y2 - y, None, None, None, None)
    if style & 0x80000:
        user.SetLayeredWindowAttributes(made, 0, alpha, 2)
    user.ShowWindow(made, 4)
    user.SetWindowPos(made, HANDLE(-1), 0, 0, 0, 0, 0x13)
    return made


def asked(spot, button):
    """What another program hears from WindowFromPoint, as the launcher is one."""
    child = subprocess.Popen([sys.executable, "-c", "import ctypes; from ctypes import wintypes as w; u=ctypes.WinDLL('user32'); "
                              "u.SetProcessDPIAware(); u.WindowFromPoint.argtypes=[w.POINT]; u.WindowFromPoint.restype=ctypes.c_void_p; "
                              "print(u.WindowFromPoint(w.POINT(%d,%d)) or 0)" % spot], stdout=subprocess.PIPE, text=True)
    while child.poll() is None:
        pump(.05)
    at = int(child.stdout.read())
    return "the button" if at == button else f"{kind(at)} {text(at)!r}" if at else "nothing"


def main():
    launcher, picture = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    user.SetProcessDPIAware()
    screen = user.GetSystemMetrics(0), user.GetSystemMetrics(1)
    print(f"screen {screen}, system dpi {user.GetDpiForSystem()}")
    with tempfile.TemporaryDirectory(prefix="window ", ignore_cleanup_errors=True) as temp:
        process = subprocess.Popen([launcher], cwd=temp, env=dict(os.environ, LOCALAPPDATA=temp))
        try:
            for _ in range(100):
                pump(.2)
                if windows(process.pid):
                    break
            else:
                raise SystemExit("no window")
            pump(2)
            window = windows(process.pid)[0]
            box, info = rect(window), Monitor(ctypes.sizeof(Monitor))
            user.GetMonitorInfoW(user.MonitorFromWindow(window, 2), ctypes.byref(info))
            work = info.work.left, info.work.top, info.work.right, info.work.bottom
            middle = [(box[i] + box[i + 2]) / 2 - (work[i] + work[i + 2]) / 2 for i in (0, 1)]
            print(f"{text(window)!r} {kind(window)} at {box}, {box[2] - box[0]}x{box[3] - box[1]}, dpi {user.GetDpiForWindow(window)}; "
                  f"free area {work}; off the middle by {middle}")
            subprocess.run(["powershell", "-NoProfile", "-Command", "Add-Type -A System.Windows.Forms,System.Drawing; "
                            "$s=[Windows.Forms.SystemInformation]::VirtualScreen; $b=New-Object Drawing.Bitmap $s.Width,$s.Height; "
                            "$g=[Drawing.Graphics]::FromImage($b); $g.CopyFromScreen($s.X,$s.Y,0,0,$b.Size); $b.Save('%s')" % picture])
            button = child(window, "\u2212")
            if not button:
                raise SystemExit("no button to minimize the window")

            user.SetWindowPos(window, None, work[0] + (work[2] - work[0] - box[2] + box[0]) // 2,
                              work[1] + (work[3] - work[1] - box[3] + box[1]) // 2, 0, 0, 0x15)
            pump(.5)
            box = rect(window)
            print("moved to", box)

            def click(name, before=None, between=None):
                user.ShowWindow(window, 9)
                user.SetForegroundWindow(window)
                pump(.5)
                x, y, x2, y2 = rect(button)
                spot = (x + x2) // 2, (y + y2) // 2
                made = [before()] if before else []
                pump(.3)
                user.SetCursorPos(*spot)
                pump(.3)
                seen = asked(spot, button)
                user.mouse_event(2, 0, 0, 0, 0)
                pump(.3)
                if between:
                    made.append(between())
                    pump(.3)
                    seen += ", at the release " + asked(spot, button)
                user.mouse_event(4, 0, 0, 0, 0)
                pump(1)
                print(f"{name:58} WindowFromPoint: {seen:50} -> {'taken' if user.IsIconic(window) else 'IGNORED'}")
                for one in made:
                    user.DestroyWindow(one)
                pump(.3)

            click("nothing on top")
            click("layered and transparent on top", lambda: overlay(box, 0x80020))
            click("the same, fully clear", lambda: overlay(box, 0x80020, 0))
            click("the same, solid", lambda: overlay(box, 0x80020, 255))
            click("layered only, says that it is not hit", lambda: overlay(box, 0x80000, 1, -1))
            click("layered only, fully clear", lambda: overlay(box, 0x80000, 0))
            click("transparent only", lambda: overlay(box, 0x20))
            click("solid window comes up while pressed", None, lambda: overlay(box, 0))
            click("layered and transparent comes up while pressed", None, lambda: overlay(box, 0x80020))
            click("layered only comes up while pressed", None, lambda: overlay(box, 0x80000))
            click("nothing on top again")
        finally:
            process.kill()
            process.wait()


if __name__ == "__main__":
    main()
