"""check_window of a branch of the toolkit, on published launchers: launchers.py TOOLKIT FOLDER-OF-ZIPS"""
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile

sys.path.insert(0, str(Path(sys.argv[1]).resolve() / "tests"))
import check_package

zips = Path(sys.argv[2]).resolve()
for version in ("v0.4.0", "v0.4.1"):
    with zipfile.ZipFile(zips / version / "OpenTerasKasi-US-win64.zip") as z:
        z.extractall(zips / version)


def attempt(name, launcher):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        try:
            check_package.check_window(launcher, Path(work))
            print(f"-> {name}: passed", flush=True)
        except SystemExit as error:
            print(f"-> {name}: {error}", flush=True)


new = zips / "v0.4.1/OpenTerasKasi/OpenTerasKasi.exe"
attempt("v0.4.0, which opens off the middle", zips / "v0.4.0/OpenTerasKasi/OpenTerasKasi.exe")
attempt("v0.4.1", new)
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
    first = subprocess.Popen([new], cwd=work)
    time.sleep(6)
    attempt("v0.4.1 while another one runs", new)
    first.kill()
    first.wait()
