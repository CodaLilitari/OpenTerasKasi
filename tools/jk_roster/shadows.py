"""Shadows of the Empire's files: models, animations, textures and sounds from the player's own copy for the PC.

Worked out from the program and the levels themselves. SDATA has them all: SHADOWS.EXE the textures, DATA00.DLL to
DATA31.DLL a level each, and .WAV files. A level is a DLL that is little more than its data. That begins with the word
`btSL`, and behind it are the addresses of its tables. Those with models in them:

  5, 6   parts that move, 72 bytes: type 0xD065 or 0xD064 in the low half, flags, -1, 0, how many parts hang on it,
         where their addresses are, then a turn (3 x 3) and a place (3), all as floats for row vectors, and a word
  7      groups, 20 bytes, type 0x5064; 8 choices, 24 bytes, 0x5065, the nearest view first; 9 meshes that belong
         together, 24 bytes, 0x3064. All have the count and the addresses at the same place
  10     meshes, 44 bytes: the address of the material at +36 and of what to draw at +40
  11     materials, 12 bytes, the address of a texture's entry at +8; 12 those entries, 16 bytes, its number at +8
  15     what the game does with all that, the animations too: big-endian words, for it comes from the Nintendo 64

What to draw is a list of five words each: 4 sets the corners (address, count), 7 a triangle, 6 a square of the corners
a b c d as a c b and a d c, 5 does nothing and 3 is the end. A corner has x, y, z, nothing, u, v as floats, then red,
green, blue and how opaque as whole numbers. The colors are the level's light, so only their tint is of use here.

The last table starts with its size and a bit for each word that is an address. The highest byte of such a word says
in which table: 0 in this one, 1 to 8 are 5 to 12 above, 9 a list in the program. An animation is there as

  address of its name, the frame it is at, frames a second, scale of the places, first channel, next animation, 0
  name:    four letters, 0, 0, 1.0, the frames as a float and as a whole number, 0
  channel: address of its track, 0, the part it moves, the next channel, three angles, a place
  track:   flags (in the third byte: 1 turns, 2 moves, 0x20 has curves), a 4 x 4 matrix with the part's own scale and
           place, 1.0, then the curves' addresses: three for the angles and, three words further on, three for the place

An angle or a coordinate without a curve stays what the channel says. The three angles, in degrees, turn about z, then
x, then y. Nothing here holds game data: it reads what the player's own copy has.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
import re
import struct
import sys

import numpy as np

from .types import MatTexture

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "psyq-recomp/tools"))
import psxdisc  # noqa: E402

PROGRAM, SDATA = "SHADOWS.EXE", "SDATA"
MOVING, GROUPED, CHOICE, BUNDLE = (0xD065, 0xD064), 0x5064, 0x5065, 0x3064
_STRIDES = {5: 72, 6: 72, 7: 20, 8: 24, 9: 24}
_TABLES = {1: (5, 72), 2: (6, 72), 3: (7, 20), 4: (8, 24), 5: (9, 24), 6: (10, 44), 7: (11, 12), 8: (12, 16)}
_TURNS, _MOVES, _CURVES = 1, 2, 0x20
ONE = np.vstack([np.eye(3), np.zeros(3)])


# ---- where the files are ---------------------------------------------------------------------------
def _folder(path: Path) -> Path | None:
    """The folder with the program in it: this one, or SDATA in it."""
    try:
        entries = {entry.name.upper(): entry for entry in path.iterdir()}
    except OSError:                                         # no access, or a drive without a disc
        return None
    if PROGRAM in entries:
        return path
    return _folder(entries[SDATA]) if SDATA in entries and entries[SDATA].is_dir() else None


def is_copy(path: Path) -> bool:
    """Whether the game's files are here: a folder, the CD's drive, or an image of the CD."""
    if path.is_dir():
        return _folder(path) is not None
    try:
        with psxdisc.Disc(str(path)) as disc:
            return any(entry.path.upper().endswith(f"/{SDATA}/{PROGRAM}") for entry in disc.entries())
    except (OSError, ValueError, IndexError, struct.error, psxdisc.DiscError):
        return False


class Files:
    """The files of SDATA by name, from a folder or an image of the disc."""

    def __init__(self, path: Path) -> None:
        self._disc: psxdisc.Disc | None = None
        if path.is_dir():
            folder = _folder(path)
            if folder is None:
                raise FileNotFoundError(f"No {SDATA}/{PROGRAM} in {path}")
            self._entries = {entry.name.upper(): entry for entry in folder.iterdir()}
        else:
            self._disc = psxdisc.Disc(str(path))
            self._disc.__enter__()
            self._entries = {entry.path.upper().rsplit("/", 1)[1]: entry for entry in self._disc.entries()
                             if f"/{SDATA}/" in entry.path.upper()}
            if PROGRAM not in self._entries:
                self.close()
                raise FileNotFoundError(f"No {SDATA}/{PROGRAM} on {path}")

    def read(self, name: str) -> bytes:
        entry = self._entries.get(name.upper())
        if entry is None:
            raise KeyError(f"Shadows of the Empire has no {name}")
        return self._disc.read_file(entry) if self._disc else entry.read_bytes()  # type: ignore[arg-type,union-attr]

    def close(self) -> None:
        if self._disc:
            self._disc.__exit__(None, None, None)
            self._disc = None


class Image:
    """A program or library as Windows lays it out in memory."""

    def __init__(self, data: bytes) -> None:
        at = struct.unpack_from("<I", data, 0x3C)[0] if data[:2] == b"MZ" else 0
        if not at or data[at:at + 4] != b"PE\0\0":
            raise ValueError("not a program for Windows")
        sections, optional = struct.unpack_from("<H12xH", data, at + 6)
        self.base = struct.unpack_from("<I", data, at + 24 + 28)[0]
        size, headers = struct.unpack_from("<II", data, at + 24 + 56)
        out = bytearray(size)
        out[:headers] = data[:headers]
        for i in range(sections):
            virtual, address, raw, where = struct.unpack_from("<4I", data, at + 24 + optional + 40 * i + 8)
            piece = data[where:where + min(raw, virtual or raw)]
            out[address:address + len(piece)] = piece
        self.data = bytes(out[:size])

    def words(self, at: int, count: int = 1, kind: str = "I") -> tuple:
        return struct.unpack_from(f"<{count}{kind}", self.data, at)

    def place(self, at: int) -> int | None:
        """The offset that an address in the image leads to, None if it leads elsewhere."""
        value = self.words(at)[0] - self.base
        return value if 0 < value < len(self.data) else None


# ---- a level ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Mesh:
    """What one mesh draws: its texture's number, and corners with their place, u and v, and color."""

    texture: int | None
    places: np.ndarray
    uvs: np.ndarray
    colors: np.ndarray
    triangles: list[tuple[int, int, int]]


@dataclass
class Track:
    """How one part moves. Angles and places are a number that stays or one for every frame."""

    matrix: np.ndarray                                      # the part's own scale and place
    angles: list[np.ndarray] | None                         # about z, x and y, in degrees; None if it does not turn
    places: list[np.ndarray] | None


@dataclass
class Animation:
    name: str
    frames: int
    fps: float
    tracks: dict[int, Track] = field(default_factory=dict)  # by the part's offset

    def pose(self, frame: float) -> dict[int, np.ndarray]:
        """The parts' matrices, four rows for row vectors, at a frame that is counted from 0."""
        low = min(int(frame), self.frames - 1)
        high, t = min(low + 1, self.frames - 1), frame - int(frame)

        def value(curve: np.ndarray, whole_turn: bool) -> float:
            a, b = float(curve[min(low, len(curve) - 1)]), float(curve[min(high, len(curve) - 1)])
            if whole_turn and abs(b - a) > 180:
                b += 360 if b < a else -360
            return a + (b - a) * t

        out = {}
        for part, track in self.tracks.items():
            matrix = track.matrix.copy()
            if track.angles:
                z, x, y = (value(curve, True) for curve in track.angles)
                matrix[:3] = turned("y", y) @ turned("x", x) @ turned("z", z) @ matrix[:3]
            if track.places:
                matrix[3] = [value(curve, False) for curve in track.places]
            out[part] = matrix
        return out


def turned(axis: str, degrees: float) -> np.ndarray:
    """A turn about an axis for row vectors."""
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return np.array({"x": [[1, 0, 0], [0, c, s], [0, -s, c]], "y": [[c, 0, -s], [0, 1, 0], [s, 0, c]],
                     "z": [[c, s, 0], [-s, c, 0], [0, 0, 1]]}[axis], float)


class Level:
    """The models and animations of a level."""

    def __init__(self, image: Image, shared: "Shadows | None" = None) -> None:
        self.image, self._shared = image, shared
        self.tables = self._find_tables()
        starts = sorted(set(self.tables.values()))
        self.ends = {number: next((s for s in starts if s > at), len(image.data)) for number, at in self.tables.items()}
        self.kinds: dict[int, int] = {}
        self.parts: dict[int, list[int]] = {}
        known = {*MOVING, GROUPED, CHOICE, 0x5066, 0xD066, BUNDLE}
        for number, stride in _STRIDES.items():
            for at in range(self.tables.get(number, 0), self.ends.get(number, 0) - stride + 1, stride):
                kind, _, _, count = image.words(at, 4)
                if kind & 0xFFFF in known:
                    where = image.place(at + 16)
                    self.kinds[at] = kind & 0xFFFF
                    self.parts[at] = [p - image.base for p in image.words(where, count)] if where and count < 4096 else []
        self._textures: dict[int, frozenset[int]] = {}
        self._moving: dict[int, int] = {}
        self._animations: list[Animation] | None = None

    def _find_tables(self) -> dict[int, int]:
        image, at = self.image, -1
        while (at := image.data.find(b"btSL", at + 1)) >= 0:
            if at % 4 == 0 and at + 128 <= len(image.data):
                tables = {i: p for i in range(1, 32) if (p := image.place(at + 4 * i)) is not None}
                if {5, 10, 11, 12, 15} <= tables.keys():
                    return tables
        raise ValueError("not a level of Shadows of the Empire")

    # -- the models -----------------------------------------------------------------------------------
    def is_mesh(self, at: int) -> bool:
        return self.tables[10] <= at < self.ends[10]

    def matrix(self, part: int) -> np.ndarray | None:
        if self.kinds.get(part) not in MOVING:
            return None
        return np.array(self.image.words(part + 20, 12, "f"), float).reshape(4, 3)

    def texture_of(self, mesh: int) -> int | None:
        material = self.image.place(mesh + 36)
        entry = self.image.place(material + 8) if material else None
        return self.image.words(entry + 8)[0] if entry else None

    def textures(self, part: int) -> frozenset[int]:
        """The numbers of all textures on a part and what hangs on it."""
        if part not in self._textures:
            self._textures[part] = frozenset()              # in case that it hangs on itself
            if self.is_mesh(part):
                number = self.texture_of(part)
                found = frozenset() if number is None else frozenset((number,))
            else:
                found = frozenset().union(*(self.textures(p) for p in self.parts.get(part, ())))
            self._textures[part] = found
        return self._textures[part]

    def moving(self, part: int) -> int:
        """How many moving parts a model has."""
        if part not in self._moving:
            self._moving[part] = 0
            self._moving[part] = (self.kinds.get(part) in MOVING) + sum(self.moving(p) for p in self.parts.get(part, ()))
        return self._moving[part]

    def find(self, textures: frozenset[int], joints: int) -> int | None:
        """The first model that wears just these textures, or more of them, and has so many moving parts."""
        for part in self.parts:
            if self.kinds[part] in MOVING and textures <= self.textures(part) and self.moving(part) == joints:
                return part
        return None

    def mesh(self, at: int) -> Mesh:
        image, step = self.image, self.image.place(at + 40)
        places, uvs, colors, triangles, first, total = [], [], [], [], 0, 0
        for _ in range(20000):
            if step is None:
                break
            kind, a, b, c, d = image.words(step, 5)
            if kind == 4:
                raw = np.frombuffer(image.data, "<f4", b * 10, a - image.base).reshape(b, 10)
                places.append(raw[:, :3].astype(float))
                uvs.append(raw[:, 4:6].astype(float))
                colors.append(np.frombuffer(image.data, "<u4", b * 10, a - image.base).reshape(b, 10)[:, 6:9].astype(float))
                first, total = total, total + b
            elif kind == 7:
                triangles.append((first + a, first + b, first + c))
            elif kind == 6:
                triangles += [(first + a, first + c, first + b), (first + a, first + d, first + c)]
            elif kind == 3:
                break
            elif kind != 5:
                raise ValueError(f"a mesh draws with {kind}, which nobody has seen yet")
            step += 20
        if not places:
            return Mesh(None, np.zeros((0, 3)), np.zeros((0, 2)), np.zeros((0, 3)), [])
        return Mesh(self.texture_of(at), np.vstack(places), np.vstack(uvs), np.vstack(colors), triangles)

    def joints(self, root: int) -> list["Joint"]:
        """The moving parts of a model, depth first, each with the meshes that move with it."""
        out: list[Joint] = []

        def walk(part: int, above: int, depth: int) -> None:
            if depth > 40:
                return
            if self.is_mesh(part):
                if above >= 0:
                    out[above].meshes.append(part)
                return
            matrix, below = self.matrix(part), self.parts.get(part, [])
            if matrix is not None:
                out.append(Joint(part, above, matrix, []))
                above = len(out) - 1
            for other in below[:1] if self.kinds.get(part) == CHOICE else below:
                walk(other, above, depth + 1)

        walk(root, -1, 0)
        return out

    # -- the animations -------------------------------------------------------------------------------
    def animations(self, root: int) -> dict[str, Animation]:
        """What a model can do, by name."""
        parts = {joint.part for joint in self.joints(root)}
        if self._animations is None:
            self._animations = list(self._read_animations())
        out: dict[str, Animation] = {}
        for animation in self._animations:
            if parts & animation.tracks.keys():
                out.setdefault(animation.name, animation)
        return out

    def _read_animations(self):
        data, start = self.image.data, self.tables[15]
        size = struct.unpack_from(">I", data, start)[0]
        bits = start + 4
        body = bits + ((size + 31) // 32 + 3) // 4 * 4
        links: dict[int, tuple[int, int]] = {}
        for at in range(0, size - 3, 4):
            if data[bits + at // 32] & 1 << (7 - at // 4 % 8):
                word = struct.unpack_from(">I", data, body + at)[0]
                links[at] = word >> 24, word & 0xFFFFFF

        def word(at: int) -> int:
            return struct.unpack_from(">I", data, body + at)[0]

        def number(at: int, count: int = 1) -> tuple[float, ...]:
            return struct.unpack_from(f">{count}f", data, body + at)

        def inside(at: int) -> int:
            kind, where = links.get(at, (0, 0))
            return where if kind == 0 else 0

        def curve(at: int, frames: int, still: float, scale: float) -> np.ndarray:
            kind, where = links.get(at, (0, 0))
            if kind == 0 and where and where + 4 * frames <= size:
                return np.array(number(where, frames)) * scale
            if kind == 9 and self._shared is not None:
                return self._shared.curve(where, frames) * scale
            return np.array([still]) * scale

        for at in sorted(links):
            name = inside(at)
            if not name or name + 28 > size or at + 28 > size or not (first := inside(at + 16)):
                continue
            tag, frames, length = data[body + name:body + name + 4], word(name + 20), number(name + 16)[0]
            _, fps, scale = number(at + 4, 3)
            if not re.fullmatch(rb"[ -~]{4}", tag) or not 0 < frames < 2000 or abs(length - frames) > 1 or not 0 < fps <= 120:
                continue
            made = Animation(tag.decode("ascii"), frames, fps if fps >= 1 else 15.0)     # a walk's is what he has slowed down to
            channel, seen = first, 0
            while channel and seen < 100:
                seen += 1
                track, (kind, part) = inside(channel), links.get(channel + 8, (0, 0))
                if track and kind == 1:
                    flags = word(track) >> 16
                    still = number(channel + 16, 6)
                    matrix = np.array(number(track + 4, 16)).reshape(4, 4)[:, :3]
                    made.tracks[self.tables[5] + 72 * part] = Track(
                        matrix,
                        [curve(track + 72 + 4 * i, frames, still[i], 1.0) for i in range(3)] if flags & _TURNS else None,
                        [curve(track + 96 + 4 * i, frames, matrix[3][i] / scale if still[3 + i] == -1000 else still[3 + i], scale)
                         for i in range(3)] if flags & _MOVES and scale else None)
                channel = inside(channel + 12)
            if made.tracks:
                yield made


@dataclass
class Joint:
    part: int
    parent: int                                             # its number in the list, -1 for the first
    matrix: np.ndarray
    meshes: list[int]


def world(joints: list[Joint], pose: dict[int, np.ndarray] | None = None) -> list[np.ndarray]:
    """Every joint's matrix in the model, as it stands in the level or in a pose."""
    out: list[np.ndarray] = []
    for joint in joints:
        own = (pose or {}).get(joint.part, joint.matrix)
        if joint.parent < 0:
            out.append(own)
            continue
        above, made = out[joint.parent], np.zeros((4, 3))
        made[:3] = own[:3] @ above[:3]
        made[3] = own[3] @ above[:3] + above[3]
        out.append(made)
    return out


# ---- the program: textures and curves ----------------------------------------------------------------
def _color(words: np.ndarray) -> np.ndarray:
    """16-bit colors, five bits each for red, green and blue and one for opaque, as four bytes."""
    words = words.astype(np.uint32)
    parts = [words >> shift & 31 for shift in (11, 6, 1)]
    return np.stack([(p * 255 + 15) // 31 for p in parts] + [(words & 1) * 255], axis=-1).astype(np.uint8)


class Shadows:
    """The player's copy of the game."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.files = Files(self.path)
        self._program: Image | None = None
        self._levels: dict[int, Level] = {}

    def close(self) -> None:
        self.files.close()

    def level(self, number: int) -> Level:
        if number not in self._levels:
            self._levels[number] = Level(Image(self.files.read(f"DATA{number:02d}.DLL")), self)
        return self._levels[number]

    def sound(self, name: str) -> bytes | None:
        """A recording by its name, with .wav or without. None if there is no such file."""
        plain = name.replace("\\", "/").rsplit("/", 1)[-1].upper()
        try:
            return self.files.read(plain if plain.endswith(".WAV") else plain + ".WAV")
        except KeyError:
            return None

    @property
    def program(self) -> Image:
        if self._program is None:
            self._program = Image(self.files.read(PROGRAM))
        return self._program

    @lru_cache(maxsize=None)
    def _table(self, pattern: bytes) -> int:
        """The offset of a list of addresses, from the place in the code that reads it."""
        found = {match[1] for match in re.finditer(pattern, self.program.data, re.DOTALL)}
        if len(found) != 1:
            raise ValueError("This version of Shadows of the Empire keeps its textures where nobody has looked yet.")
        return struct.unpack("<I", found.pop())[0] - self.program.base

    def curve(self, number: int, frames: int) -> np.ndarray:
        """One of the curves that all levels share, Dash's above all."""
        # mov eax, [ecx*4 + list]; mov [ebx], eax; mov eax, [ecx*4 + list]; push eax; call
        at = self.program.place(self._table(rb"\x8b\x04\x8d(....)\x89\x03\x8b\x04\x8d\1\x50\xe8") + 4 * number)
        if at is None:
            raise ValueError(f"Shadows of the Empire has no curve {number}")
        raw = self.program.data[at:at + 4 * frames]
        ways = [np.frombuffer(raw, kind).astype(float) for kind in (">f4", "<f4")]
        return next((way for way in ways if np.isfinite(way).all() and np.abs(way).max() < 1e5), np.zeros(frames))

    @lru_cache(maxsize=None)
    def texture(self, number: int) -> MatTexture:
        """A texture by its number, its colors as they are."""
        image = self.program
        # mov eax, [edx*4 + list]; mov [ecx], eax; mov ecx, [esi + 0x30]
        at = image.place(self._table(rb"\x8b\x04\x95(....)\x89\x01\x8b\x4e\x30") + 4 * number)
        kind = 0
        if at is not None and image.words(at)[0] == 0x12:   # what kind it is stands before the texture itself
            kind = image.words(at + 16)[0] & 0xFF
            at += 20
        if at is None or image.words(at)[0] != 0x10:
            raise KeyError(f"Shadows of the Empire has no texture {number}")
        size, where, palette = image.words(at + 8)[0], image.place(at + 12), image.place(at + 16)
        width, height = size >> 16, size & 0xFFFF
        if where is None or not 0 < width <= 512 or not 0 < height <= 512:
            raise ValueError(f"texture {number} is {width} by {height}")

        def pixels(bits: int) -> np.ndarray:
            row = (width * bits + 7) // 8
            raw = np.frombuffer(image.data, np.uint8, row * height, where).reshape(height, row)
            if bits == 4:
                return np.stack([raw >> 4, raw & 15], axis=-1).reshape(height, -1)[:, :width]
            return raw if bits == 8 else raw.reshape(height, width, bits // 8)

        if kind in (2, 4) and palette is not None:
            colors = _color(np.frombuffer(image.data, "<u2", 16 if kind == 2 else 256, palette))
            rgba = colors[pixels(4 if kind == 2 else 8)]
        elif kind in (0, 1):                                # shades of gray, four bits or eight
            gray = pixels(4) * 17 if kind == 0 else pixels(8)
            rgba = np.stack([gray, gray, gray, np.full_like(gray, 255)], axis=-1)
        elif kind == 5:
            rgba = _color(pixels(16).copy().view("<u2")[..., 0])
        elif kind == 6:
            rgba = pixels(32).copy()
        else:
            raise ValueError(f"texture {number} is of kind {kind}")
        return MatTexture(f"sote{number:04d}", width, height, rgba.astype(np.uint8).tobytes())
