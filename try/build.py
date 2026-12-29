"""Compile v0.4.0's launcher and this one, each into a folder of its own."""
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "psyq-recomp/tools"))
import psxpackage  # noqa: E402

out = Path(sys.argv[1]).resolve()
for name, revision in (("old", "v0.4.0"), ("placed", "v0.4.0"), ("new", None)):
    source, folder, work = out / (name + "-source"), out / name, out / (name + "-work")
    shutil.copytree(ROOT / "launcher", source)
    folder.mkdir(parents=True)
    work.mkdir()
    if revision:
        text = subprocess.run(["git", "show", f"{revision}:launcher/Launcher.cs"], cwd=ROOT, check=True, capture_output=True).stdout
        if name == "placed":
            text = text.replace(b"            ClientSize=new Size(width,height);", b"            ClientSize=new Size(width,height); CenterToScreen();")
        (source / "Launcher.cs").write_bytes(text)
    psxpackage.build_gui(source, folder, work, "OpenTerasKasi", "TERAS")
    print("built", folder)
