"""What the roster's weapons and Force powers send out: the shots, and the pictures of them.

A fighter's arms.bin carries both, and src/roster_shots.c plays them. The numbers start from the projectiles'
and explosions' templates in Jedi Knight's levels (damage, speed, range), brought to the scale of a fighting game:
a blaster bolt does 30 points of 100 there and 12 of 144 here. The pictures are the games' own, read from
the player's archives: explosions as they are, bolts as streaks in their models' colors, and things that are
thrown drawn from their models, turning.
"""
from __future__ import annotations

from dataclasses import dataclass, fields
import math
import struct
from types import SimpleNamespace

import numpy as np

from .portraits import _render_scene_rgba
from .sith import SithAssets, decode_mat
from .types import MatTexture, TriFace

MAGIC, VERSION = b"OARM", 1
SHEET, PAGE = 512, 256
WAYS = {"straight": 0, "lob": 1, "seek": 2, "blast": 3, "arc": 4, "mine": 5}
AGAIN, NO_FLASH, BOTH_HANDS, PULLS, BURNS, IN_TURN = 1, 2, 4, 8, 16, 32
HAND, OTHER_HAND, GRIP, MUZZLE, BARREL = 0x0D, 0x10, 0x11, 0x13, 0x3001
ARM, OTHER_ARM = 0x0C, 0x0F          # the forearms: a barrel from there to the hand
UNITS_PER_JKU = 16830.0             # a fighter of 0.18 stands 3030 tall


@dataclass(frozen=True)
class Shot:
    """One kind of shot. Pictures and sounds go by name: see Pictures.get and sounds.py."""

    way: str = "straight"           # straight, lob (thrown), seek, blast (at once, ahead), arc (lightning), mine
    speed: int = 0x200              # units a frame; for a blast how far ahead of the muzzle it is
    life: int = 40                  # frames
    damage: int = 12
    reaction: int = -1              # the victim's move, -1 for what his stance and the damage make of it
    level: int = 1                  # 1 low, 2 mid, 3 high
    push: int = 3
    heavy: int = 0                  # knocks through
    radius: int = 0x80              # added to the body's hit volumes; an arc's reach; when a mine goes off
    blast: int = 0                  # how far an explosion reaches, 0 for none
    blast_damage: int = 0
    blast_reaction: int = 49        # thrown back
    count: int = 1                  # shots from one pull
    every: int = 0                  # frames between them, 0 for all at once
    fan: int = 0                    # the angle between them, 4096 a turn; how far they stray if one after another
    power: int = 0                  # what it takes from the power bar, 0 to 256
    poor: str = ""                  # the shot to fall back on without that power; none clicks
    joint: int = MUZZLE             # where it leaves
    origin: int = BARREL            # the joint behind that one; 0 to aim at the opponent; an arc's second hand
    lift: int = 0                   # upwards at the start
    gravity: int = 0
    bounce: int = 0                 # what is left of the speed, of 256; 0 goes off on the ground
    turn: int = 0                   # how far a seeker turns in a frame, 4096 a turn
    image: str = ""
    length: int = 0                 # a bolt's; 0 for a picture that faces the camera
    width: int = 0x50               # half of it
    trail: str = ""
    trail_size: int = 0x100
    trail_life: int = 10
    burst: str = ""
    burst_size: int = 0x300
    glow: int = 0                   # its light, 0xBBGGRR
    glow_size: int = 0
    fire: str = ""
    hit: str = ""
    empty: str = ""
    fly: str = ""                   # a charge that ticks
    stick: int = 0                  # frames it sticks to the victim before it goes off
    flags: int = 0


def light(r: int, g: int, b: int) -> int:
    return r | g << 8 | b << 16


def _cels(data: bytes, colors: bytes, name: str) -> list[MatTexture]:
    """Every picture of a .mat; sith.decode_mat reads the first."""
    records, count = struct.unpack_from("<Ii", data, 12)
    bpp = struct.unpack_from("<I", data, 24)[0]
    head, at, out = data[:76 + 40 * records], 76 + 40 * records, []
    if struct.unpack_from("<i", data, 8)[0] != 2:
        return [decode_mat(data, colors, name)]
    for _ in range(count):
        w, h, _, _, _, levels = struct.unpack_from("<6i", data, at)
        out.append(decode_mat(head + data[at:], colors, name))
        at += 24 + sum(max(1, w >> k) * max(1, h >> k) for k in range(levels)) * max(1, bpp // 8)
    return out


def _rgba(mat: MatTexture) -> np.ndarray:
    return np.frombuffer(mat.rgba, np.uint8).reshape(mat.height, mat.width, 4).copy()


def glow_picture(size: int = 64) -> np.ndarray:
    """Light that fades towards the edge; it takes its color from the sprite."""
    d = (np.arange(size) + 0.5) / size * 2 - 1
    r = np.sqrt(d[None, :] ** 2 + d[:, None] ** 2)
    v = np.clip(1 - r, 0, 1) ** 1.6 * 255
    return np.dstack([v, v, v, np.full_like(v, 255)]).astype(np.uint8)


def bolt_picture(core: tuple[int, int, int], rim: tuple[int, int, int], w: int = 64, h: int = 16) -> np.ndarray:
    """A streak with a bright middle, thin at the tail and round at the head, in a bolt's two colors."""
    x, y = (np.arange(w) + 0.5) / w, np.abs((np.arange(h) + 0.5) / h * 2 - 1)
    body = np.minimum(np.clip(x / 0.75, 0, 1) ** 0.7, np.sqrt(np.clip((1 - x) / 0.12, 0, 1)))
    d = y[:, None] / np.maximum(body[None, :], 1e-3)
    white, inner, outer = np.clip(1 - d / 0.35, 0, 1), np.clip(1 - d / 0.65, 0, 1), np.clip(1 - d, 0, 1)
    out = np.zeros((h, w, 4), np.float32)
    for c in range(3):
        out[:, :, c] = np.clip(outer * rim[c] * 0.9 + inner * core[c] + white * 160, 0, 255)
    out[:, :, 3] = 255
    return out.astype(np.uint8)


def spark_picture(noise: np.ndarray, rim: tuple[int, int, int], count: int = 4, w: int = 32, h: int = 16) -> list[np.ndarray]:
    """Lightning to lay along a strip: a white core that flickers as the games' own picture does, and light around it."""
    grey = noise[:, :, :3].astype(np.float32).mean(2)
    y = np.abs((np.arange(h) + 0.5) / h * 2 - 1)[:, None]
    out = []
    for i in range(count):
        row = np.resize(grey[(i * grey.shape[0]) // count], w)
        flicker = 0.7 + 0.3 * row / max(1.0, float(row.max()))
        core, inner, outer = np.clip(1 - y / 0.22, 0, 1), np.clip(1 - y / 0.5, 0, 1), np.clip(1 - y, 0, 1) ** 2
        px = np.zeros((h, w, 4), np.float32)
        for c in range(3):
            px[:, :, c] = np.clip((core * 255 + inner * (90 + rim[c] * 0.5) + outer * rim[c] * 0.6) * flicker, 0, 255)
        px[:, :, 3] = 255
        out.append(px.astype(np.uint8))
    return out


def _tumbling(verts: np.ndarray, normals: np.ndarray, tris: list[TriFace], materials: dict[str, MatTexture],
              count: int = 12, size: int = 40) -> list[np.ndarray]:
    """A model as it is thrown: once head over heels."""
    verts = verts - (verts.min(0) + verts.max(0)) / 2
    reach = float(np.sqrt((verts ** 2).sum(1)).max())
    out = []
    for i in range(count):
        a = 2 * math.pi * i / count
        tumble = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
        tilt = np.array([[0.89, 0.45, 0], [-0.45, 0.89, 0], [0, 0, 1]])
        turn = tilt @ tumble
        part = SimpleNamespace(verts=(verts @ turn.T / reach).tolist(), normals=(normals @ turn.T).tolist(), tris=tris)
        model = SimpleNamespace(parts={0: part}, materials=materials)
        rgb, alpha = _render_scene_rgba(model, size, size, yaw_deg=0, cam_dist=8.0, cam_y=0, target_y=0, fov_y_deg=14.6)
        out.append(np.dstack([rgb, np.where(alpha > 100, 255, 0).astype(np.uint8)]))
    return out


def _box() -> tuple[np.ndarray, np.ndarray, list[TriFace]]:
    """A crate, a little longer than wide."""
    verts, normals, tris = [], [], []
    for axis in range(3):
        for side in (-1.0, 1.0):
            out = np.eye(3)[axis] * side
            right, up = np.eye(3)[(axis + 1) % 3] * side, np.eye(3)[(axis + 2) % 3]
            first = len(verts)
            for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)):
                verts.append((out + right * (2 * u - 1) + up * (2 * v - 1)) * (1.0, 0.8, 1.25))
                normals.append(out)
            for corners in ((0, 1, 2), (0, 2, 3)):
                uvs = tuple((((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))[k]) for k in corners)
                tris.append(TriFace(tuple(first + k for k in corners), uvs, "skin", True))      # type: ignore[arg-type]
    return np.array(verts), np.array(normals), tris


def _lump(seed: int = 7) -> tuple[np.ndarray, np.ndarray, list[TriFace]]:
    """A chunk with uneven sides: a ball of twelve corners, cut once, each corner pushed in or out."""
    g = (1 + math.sqrt(5)) / 2
    points = [np.array(p, float) for p in ((-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g),
                                           (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1))]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
             (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    middle: dict[tuple[int, int], int] = {}

    def between(a: int, b: int) -> int:
        key = (min(a, b), max(a, b))
        if key not in middle:
            middle[key] = len(points)
            points.append(points[a] + points[b])
        return middle[key]

    fine = []
    for a, b, c in faces:
        ab, bc, ca = between(a, b), between(b, c), between(c, a)
        fine += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
    push = np.random.default_rng(seed).uniform(0.72, 1.12, len(points))
    verts = np.array([p / np.linalg.norm(p) * k for p, k in zip(points, push)]) * (1.0, 0.8, 1.1)
    normals = np.array([v / np.linalg.norm(v) for v in verts])
    tris = [TriFace(f, tuple((float(np.clip(verts[i][0] * 0.45 + 0.5, 0, 1)), float(np.clip(verts[i][1] * 0.45 + 0.5, 0, 1))) for i in f),
                    "skin", True) for f in fine]            # type: ignore[arg-type]
    return verts, normals, tris


def _balls(body: tuple[int, int, int], lamp: tuple[int, int, int], count: int = 8, size: int = 32) -> list[np.ndarray]:
    """A round charge: a seam around it and a lamp that comes by as it turns."""
    d = (np.arange(size) + 0.5) / size * 2 - 1
    x, y = np.meshgrid(d, -d)
    inside = x * x + y * y < 0.94
    z = np.sqrt(np.clip(1 - x * x - y * y, 0, 1))
    shade = np.clip(0.25 + 0.75 * (0.45 * -x + 0.55 * y + 0.7 * z), 0.12, 1.0)
    shine = np.clip((0.35 * -x + 0.55 * y + 0.76 * z - 0.93) / 0.07, 0, 1)
    out = []
    for i in range(count):
        a = 2 * math.pi * i / count
        up, ahead = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
        px = np.zeros((size, size, 4), np.float32)
        seam, lit = np.abs(up) < 0.1, (ahead > 0.9)
        for c in range(3):
            px[:, :, c] = np.clip(body[c] * shade * np.where(seam, 0.4, 1.0) + 220 * shine, 0, 255)
            px[:, :, c] = np.where(lit, lamp[c], px[:, :, c])
        px[:, :, 3] = np.where(inside, 255, 0)
        out.append(px.astype(np.uint8))
    return out


class Pictures:
    """The square of video memory that a side has for its effects, 512 x 512 in full color.

    "glow"          light, always the first
    "bolt:NAME"     a streak in the colors of the projectile NAME.3do
    "streak:C-D"    a streak with C along its middle and D around it, RRGGBB each
    "turn:NAME"     the model NAME.3do, tumbling
    "spark:NAME"    lightning along a strip, with the flicker of the texture NAME.mat
    "NAME"          the texture NAME.mat, all its pictures; "NAME+" adds its light to what is behind
    "sote:A-B"      the textures A to B of Shadows of the Empire; "sote:A-B+" as light
    "box:N"         a crate with its texture N on every side, tumbling; "lump:N" a rock or a chunk of ice
    "ball:C-D"      a round charge of the color C with a light of the color D on it, turning
    "a/b"           b if the archives have no a
    """

    def __init__(self, assets: SithAssets) -> None:
        self.assets = assets
        self.names: list[str] = []
        self.images: list[tuple[int, int, int, int, int, int]] = []
        self.frames: list[tuple[int, int, int, int]] = []
        self.sheet = np.zeros((SHEET, SHEET), np.uint16)
        self._shelves: list[list[tuple[int, int, int]]] = [[], [], [], []]     # (y, height, x used)
        self.get("glow")

    def get(self, name: str) -> int:
        """The number of a picture, -1 for none."""
        if not name:
            return -1
        if name not in self.names:
            for other in name.split("/"):
                try:
                    frames, ticks, blend = self._make(other)
                    break
                except (FileNotFoundError, KeyError):
                    continue
            else:
                raise KeyError(f"no picture {name}")
            self._add(name, frames, ticks, blend)
        return self.names.index(name)

    def _make(self, name: str) -> tuple[list[np.ndarray], int, int]:
        """Its frames, how long each stays, and how it is laid over the scene: 0 covers it, 1 to 4 the console's ways."""
        if name == "glow":
            return [glow_picture()], 1, 2
        if name.startswith("bolt:"):
            side, top = self._bolt_colors(name[5:])
            return [bolt_picture(side, top)], 1, 2
        if name.startswith("streak:"):
            side, top = (tuple(bytes.fromhex(color)) for color in name[7:].split("-"))
            return [bolt_picture(side, top)], 1, 2          # type: ignore[arg-type]
        if name.startswith("sote:"):                        # pictures of Shadows of the Empire, by their numbers
            first, _, last = name[5:].rstrip("+").partition("-")
            return self._shadows(range(int(first), int(last or first) + 1)), 2, 2 if name.endswith("+") else 0
        if name.startswith(("box:", "lump:")):
            kind, _, number = name.partition(":")
            if self.assets.shadows is None:
                raise KeyError("Shadows of the Empire is not here")
            skin = self.assets.shadows.texture(int(number))
            return _tumbling(*(_box if kind == "box" else _lump)(), {"skin": skin}), 2, 0
        if name.startswith("ball:"):
            body, lamp = (tuple(bytes.fromhex(color)) for color in name[5:].split("-"))
            return _balls(body, lamp), 2, 0                 # type: ignore[arg-type]
        if name.startswith("turn:"):
            return self._turning(name[5:]), 2, 0
        if name.startswith("spark:"):
            return spark_picture(_rgba(decode_mat(self.assets.read_mat(name[6:] + ".mat"), self.assets.cmp_rgb, name)), (70, 100, 255)), 1, 2
        adds = name.endswith("+")
        cels = [_rgba(m) for m in _cels(self.assets.read_mat(name.rstrip("+") + ".mat"), self.assets.cmp_rgb, name)]
        return cels, 2, 2 if adds else 0

    def _shadows(self, numbers: range) -> list[np.ndarray]:
        if self.assets.shadows is None:
            raise KeyError("Shadows of the Empire is not here")
        return [_rgba(self.assets.shadows.texture(number)) for number in numbers]

    def _bolt_colors(self, name: str) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
        from .sith import parse_3do
        colors = []
        for mat in parse_3do(self.assets.read_3do(name + ".3do")).materials[:2]:
            px = _rgba(decode_mat(self.assets.read_mat(mat), self.assets.cmp_rgb, mat))
            colors.append((mat.lower(), tuple(int(v) for v in px[:, :, :3].reshape(-1, 3).mean(0))))
        side = next((c for n, c in colors if "side" in n), colors[0][1])
        top = next((c for n, c in colors if "top" in n), colors[-1][1])
        return side, top                                    # type: ignore[return-value]

    def _turning(self, name: str) -> list[np.ndarray]:
        from .weapons import load_model
        mesh = load_model(self.assets, name + ".3do")
        return _tumbling(np.array(mesh.part.verts), np.array(mesh.part.normals), mesh.part.tris, mesh.materials)

    def _add(self, name: str, frames: list[np.ndarray], ticks: int, blend: int) -> None:
        for page, shelves in enumerate(self._shelves):
            placed = self._place([f.shape[:2] for f in frames], shelves)
            if placed is None:
                continue
            spots, self._shelves[page] = placed
            ox, oy = (page & 1) * PAGE, (page >> 1) * PAGE
            self.names.append(name)
            self.images.append((page, len(self.frames), len(frames), ticks, blend, 0))
            for (x, y), f in zip(spots, frames):
                h, w = f.shape[:2]
                self.frames.append((x, y, w, h))
                px = f.astype(np.uint16) >> 3
                word = px[:, :, 0] | px[:, :, 1] << 5 | px[:, :, 2] << 10
                clear = f[:, :, 3] < 128
                word = np.where(clear, 0, word | 0x8000 if blend else np.where(word == 0, 0x8000, word))
                self.sheet[oy + y:oy + y + h, ox + x:ox + x + w] = word
            return
        raise ValueError(f"no room for the picture {name}")

    @staticmethod
    def _place(sizes: list[tuple[int, int]], shelves: list[tuple[int, int, int]]):
        now, spots = list(shelves), []
        for h, w in sizes:
            for i, (y, height, used) in enumerate(now):
                if h <= height and used + w <= PAGE:
                    spots.append((used, y))
                    now[i] = (y, height, used + w)
                    break
            else:
                y = now[-1][0] + now[-1][1] if now else 0
                if y + h > PAGE or w > PAGE:
                    return None
                spots.append((0, y))
                now.append((y, h, w))
        return spots, now


_ORDER = ("way speed life damage reaction level push heavy radius blast blast_damage blast_reaction count every fan power poor "
          "joint origin lift gravity bounce turn image length width trail trail_size trail_life burst burst_size glow glow_size "
          "fire hit empty fly stick flags").split()
assert sorted(_ORDER) == sorted(f.name for f in fields(Shot))


def write_arms(shots: dict[str, Shot], pictures: Pictures, sound_number) -> bytes:
    """arms.bin. `sound_number` answers a sound's number for its name, -1 for ""."""
    names = list(shots)
    rows = b""
    for shot in shots.values():
        values = []
        for key in _ORDER:
            v = getattr(shot, key)
            if key == "way":
                v = WAYS[v]
            elif key == "poor":
                v = names.index(v) + 1 if v else 0
            elif key in ("image", "trail", "burst"):
                v = pictures.get(v)
            elif key in ("fire", "hit", "empty", "fly"):
                v = sound_number(v)
            values.append(int(v))
        rows += struct.pack(f"<{len(values)}i", *values)
    images = b"".join(struct.pack("<6H", *i) for i in pictures.images)
    frames = b"".join(struct.pack("<4H", *f) for f in pictures.frames)
    used = np.nonzero(pictures.sheet.any(axis=1))[0]
    height = int(used[-1]) + 1 if len(used) else 0
    pixels = pictures.sheet[:height].astype("<u2").tobytes()
    at = [44]
    for part in (rows, images, frames, pixels):
        at.append(at[-1] + len(part))
    return (MAGIC + struct.pack("<10I", VERSION, at[4], len(shots), len(pictures.images), len(pictures.frames), height, *at[:4])
            + rows + images + frames + pixels)
