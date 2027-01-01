"""Read the PC game's SDATA without loading a DLL or importing the graphics packages."""

from __future__ import annotations

from contextlib import closing
from pathlib import Path
import struct
import sys

# The game packages put the toolkit beside the game tools. Source checkouts use the submodule.
if __package__:
    toolkit = str(Path(__file__).resolve().parents[2] / "psyq-recomp/tools")
    if toolkit not in sys.path:
        sys.path.insert(0, toolkit)
import psxdisc  # noqa: E402

PROGRAM, SDATA = "SHADOWS.EXE", "SDATA"
IMAGES = (".cue", ".iso", ".bin", ".img")


def _directory(path: Path) -> dict[str, Path]:
    """Allow either SDATA itself or its parent, including mixed case on Linux."""
    for depth in range(2):
        names = {entry.name.upper(): entry for entry in path.iterdir()}
        if PROGRAM in names and names[PROGRAM].is_file():
            return names
        if depth or SDATA not in names or not names[SDATA].is_dir():
            break
        path = names[SDATA]
    return {}


class Files:
    """One directory on disk or inside a CD image. Keep the image open only for the import."""

    def __init__(self, path: Path) -> None:
        self._disc: psxdisc.Disc | None = None
        if path.is_dir():
            self._entries = _directory(path)
        else:
            self._disc = psxdisc.Disc(str(path))
            try:
                self._entries = {name: entry for entry in self._disc.entries()
                                 for folder, _, name in [entry.path.upper().rpartition("/")]
                                 if folder.rsplit("/", 1)[-1] == SDATA}
            except BaseException:
                self.close()
                raise
        if PROGRAM not in self._entries:
            self.close()
            raise FileNotFoundError(f"No {SDATA}/{PROGRAM} in {path}")

    def read(self, name: str) -> bytes:
        entry = self._entries.get(name.upper())
        if entry is None:
            raise KeyError(f"Shadows of the Empire has no {name}")
        if self._disc is not None:
            return self._disc.read_file(entry)
        return entry.read_bytes()

    def close(self) -> None:
        if self._disc is not None:
            self._disc.close()
            self._disc = None


def is_copy(path: Path) -> bool:
    """Recognize a folder or a selected image. Do not open arbitrary files as CD images."""
    try:
        if path.is_dir():
            return bool(_directory(path))
        if path.suffix.lower() in IMAGES and path.is_file():
            with closing(Files(path)):
                return True
    except (OSError, ValueError, IndexError, struct.error, psxdisc.DiscError):
        pass
    return False
