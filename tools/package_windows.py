"""Build the offline Windows x64 setup ZIP. No disc or previously built player is needed."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_play  # noqa: E402

TITLE = "OpenTerasKasi"
# What launcher/setup_game.py reads. The last ones make the fighters from Jedi Knight, with the two packages in WHEELS.
EXTRAS = ["data/overlays-us.tsv", "data/native-runs-us.json", "runs/arcade-fight.txt", "runs/practice-dropkick.txt", "runs/roster-select.txt",
          "tools/picture.py", "tools/roster_setup.py", "tools/import_jk_roster.py",
          *sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tools/jk_roster").glob("*.py"))]
WHEELS = ("numpy", "pillow")


def sources():
    """The same files the source build compiles, so a new one cannot be left out of a release."""
    return {"slus_00562": sorted(p.name for p in (ROOT / "src").glob("*.c"))}


def ports(kit):
    """Build the standalone C player from source in CI, without a disc or generated translations."""
    return {"motk-native": kit.Port(config="config/slus_00562.json",
                                    sources=tuple(sources()["slus_00562"]),
                                    overlays=build_play.headless.native_overlays())}


if __name__ == "__main__":
    sys.path.insert(0, str(build_play.headless.toolkit() / "tools"))
    import psxpackage
    psxpackage.main(ROOT, TITLE, "TERAS", build_play.RUNTIME_SOURCES, sources(), EXTRAS, ports=ports(psxpackage), wheels=WHEELS)
