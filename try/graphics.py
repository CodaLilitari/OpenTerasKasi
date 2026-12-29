"""The MCP adapter's graphics check on a Windows desktop: is the window seen, and who has the keyboard meanwhile?

    python graphics.py TOOLKIT OUT        SDL3_DIR and CC as for the toolkit's tests
"""
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time

here = Path(__file__).resolve().parent
kit, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
sys.path[:0] = [str(kit / "tests"), str(here)]
import test_frontends  # noqa: E402
import window as win  # noqa: E402

user = win.user
user.GetForegroundWindow.restype = win.HANDLE
out.mkdir(parents=True, exist_ok=True)

# What the MCP libraries hand on to a server by default.
KEPT = ("APPDATA HOMEDRIVE HOMEPATH LOCALAPPDATA PATH PROCESSOR_ARCHITECTURE SYSTEMDRIVE SYSTEMROOT TEMP USERNAME "
        "USERPROFILE").split()
bare = {k: v for k, v in os.environ.items() if k.upper() in KEPT}
bare['TEST_SCENE'] = '1'                 # the small program draws something then

Tests = test_frontends.Frontends
Tests.setUpClass()
app = Tests.work / "app"
(app / "data").mkdir(parents=True)
(Tests.work / "game").mkdir()
for name, text in {
        "edition.txt": "ExamplePort", "version.txt": "1", "buttons.txt": "3 cross\n", "data/disc-us.json": "{}",
        "agent.json": json.dumps({"scene": {"target": "loop", "input": "buttons.txt", "frames": 9},
                                  "long": {"target": "loop", "input": "buttons.txt", "frames": 9000}}),
        "setup_game.py": f"from pathlib import Path\nPROJECT = 'ExamplePort'\ndef home(): return Path({str(Tests.work)!r})\n"
                         f"def agent_command(*_): return [{str(Tests.play)!r}, '../loop.exe', '--agent']\n"}.items():
    (app / name).write_text(text, encoding="utf-8")
shutil.copyfile(kit / "tools/psxmcp.py", app / "psxmcp.py")


def look(stop, seen):
    """Every tenth of a second: the window in front, and the check's own."""
    shot = 0
    while not stop.is_set():
        front = user.GetForegroundWindow()
        mine = []

        @win.EACH
        def one(window, _):
            if user.IsWindowVisible(window) and "graphics check" in win.text(window):
                mine.append(window)
            return True
        user.EnumWindows(one, 0)
        for window in mine:
            seen.append((win.text(front), win.text(window), win.rect(window), front == window))
            if len(seen) == 12:
                shot += 1
                subprocess.run(["powershell", "-NoProfile", "-Command", "Add-Type -A System.Windows.Forms,System.Drawing; "
                                "$s=[Windows.Forms.SystemInformation]::VirtualScreen; $b=New-Object Drawing.Bitmap $s.Width,$s.Height; "
                                "$g=[Drawing.Graphics]::FromImage($b); $g.CopyFromScreen($s.X,$s.Y,0,0,$b.Size); $b.Save('%s')"
                                % (out / "desktop.png")])
        time.sleep(.1)


def ask(calls, env):
    server = subprocess.Popen([sys.executable, "-I", "-B", "-X", "utf8", app / "psxmcp.py"], env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    for i, args in enumerate(calls):
        stop, seen = threading.Event(), []
        watch = threading.Thread(target=look, args=(stop, seen))
        watch.start()
        begun = time.monotonic()
        server.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": "tools/call",
                                       "params": {"name": "graphics", "arguments": args}}) + "\n")
        server.stdin.flush()
        reply = json.loads(server.stdout.readline())["result"]
        stop.set()
        watch.join()
        print(f"\n{json.dumps(args)}: {time.monotonic() - begun:.1f} s, error {reply['isError']}", flush=True)
        for part in reply["content"]:
            if part["type"] == "image":
                (out / f"picture-{i}.png").write_bytes(base64.b64decode(part["data"]))
            elif reply["isError"]:
                print("  ", part["text"])
            else:
                print("\n".join(f"   {k}: {v}" for k, v in json.loads(part["text"]).items()))
        print(f"   seen {len(seen)} times: {sorted(set(seen))}", flush=True)
    server.stdin.close()
    print("server ended", server.wait(20))


# Somebody works in another program.
other = subprocess.Popen(["notepad.exe"])
for _ in range(50):
    win.pump(.2)
    if win.windows(other.pid):
        break
time.sleep(2)
front = user.GetForegroundWindow()
print("in front:", win.kind(front), repr(win.text(front)))
ask([{"preset": "scene", "scale": 1}, {"preset": "scene"}, {"preset": "scene", "driver": "vulkan"},
     {"preset": "long", "driver": "direct3d12", "scale": 2}, {"preset": "long", "scale": 8, "widescreen": True}], bare)
front = user.GetForegroundWindow()
print("in front at the end:", win.kind(front), repr(win.text(front)))
print("left behind:", [p.name for p in Tests.work.glob("local-agent-*")])
other.kill()
Tests.doClassCleanups()
