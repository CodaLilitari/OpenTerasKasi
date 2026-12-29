"""What does SDL tell the player on Windows while the keyboard tests run? events.py TOOLKIT"""
import subprocess, sys
from pathlib import Path
kit = Path(sys.argv[1]).resolve()
p = kit / "runtime/play.c"; s = p.read_text(encoding="utf-8")
old = "        while (SDL_PollEvent(&event)) {\n"
assert s.count(old) == 1
p.write_text(s.replace(old, old + '            fprintf(stderr, "EVENT %x at %.1f ms, frame %llu, key %d %s\\n", (unsigned)event.type, (double)SDL_GetTicksNS() / 1e6, '
             '(unsigned long long)psx_frames, event.type == SDL_EVENT_KEY_DOWN || event.type == SDL_EVENT_KEY_UP ? (int)event.key.scancode : -1, '
             'SDL_GetKeyboardFocus() ? "focus" : "no focus");\n'), encoding="utf-8")
sys.path.insert(0, str(kit / "tests"))
import test_frontends as t
F = t.Frontends
F.setUpClass()
test = F("test_window_name_and_size")
for extra in (("--p2",), ("--p2", "--unthrottled"), ("--p2",)):
    cmd, env = test.command(F.play, "--frames", "90", *extra, keyboard="classic")
    run = subprocess.run(cmd, cwd=F.work, env=env, capture_output=True, text=True)
    print("\n===", extra, run.returncode)
    print("\n".join([line for line in run.stderr.splitlines() if "key -1" in line or "EVENT" not in line][19:]))
    print("\n".join(run.stderr.splitlines()[-14:]))
    print(" ".join(run.stdout.split("keys ")).replace("\n", ""))
F.doClassCleanups()
