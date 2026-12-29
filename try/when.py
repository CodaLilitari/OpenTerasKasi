"""Since when do the front ends' tests fail on Windows? when.py TOOLKIT COMMIT..."""
import re, subprocess, sys
from pathlib import Path
kit = Path(sys.argv[1]).resolve()
for commit in sys.argv[2:]:
    tree = kit.parent / ("at-" + commit[:7])
    subprocess.run(["git", "-C", kit, "worktree", "add", "-q", "--detach", tree, commit], check=True)
    for turn in range(2):
        run = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-p", "test_frontends.py"], cwd=tree,
                             capture_output=True, text=True, errors="replace")
        print(f"\n=== {commit} turn {turn + 1}:", run.stderr.strip().splitlines()[-1], "|",
              "; ".join(sorted(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", run.stderr, re.M)))), flush=True)
    for part in run.stderr.split("=" * 70)[1:3]:
        print(part[:900])
