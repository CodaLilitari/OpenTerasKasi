"""Build the offline Windows x64 setup ZIP. No disc or previously built player is needed."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_play

if __name__ == "__main__":
    sys.path.insert(0, str(build_play.headless.toolkit() / "tools"))
    import psxpackage
    sources = {"slus_00562": ["motk_game.c", "libcd_direct_glue.c", "libetc_glue.c",
                              "libgpu_direct_glue.c", "libpress_glue.c", "libspu_glue.c"]}
    psxpackage.main(ROOT, "OpenTerasKasi", "TERAS", build_play.RUNTIME_SOURCES, sources,
                    ["data/overlays-us.tsv", "runs/arcade-fight.txt"])
