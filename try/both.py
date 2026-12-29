"""check_window on v0.4.0's launcher, which has to fail, on that launcher with only the position repaired, and on the new one."""
from pathlib import Path
import sys
import tempfile
import check_package

out = Path(sys.argv[1]).resolve()
for name in ("old", "placed", "new"):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        try:
            check_package.check_window(out / name / "OpenTerasKasi.exe", Path(work))
        except SystemExit as error:
            print(f"{name}: {error}", flush=True)
        else:
            print(f"{name}: passed", flush=True)
