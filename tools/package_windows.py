"""Build the offline Windows x64 setup ZIP. No disc or previously built player is needed."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_play

if __name__ == "__main__":
    sys.path.insert(0, str(build_play.headless.toolkit() / "tools"))
    import psxpackage
    # The same files the source build compiles, so a new one cannot be left out of a release.
    sources = {"slus_00562": sorted(p.name for p in (ROOT / "src").glob("*.c"))}
    psxpackage.main(ROOT, "OpenTerasKasi", "TERAS", build_play.RUNTIME_SOURCES, sources,
                    ["data/overlays-us.tsv", "runs/arcade-fight.txt"])
