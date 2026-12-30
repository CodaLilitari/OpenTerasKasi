"""Arenas made of Jedi Knight's textures and props: the tools that the designs in arenas.py are built with.

The game keeps an arena in one file of 0x39800 bytes, loaded to 0x800DA000:

  +0x00000  sounds
  +0x0E000  backdrop: 256 colors, one page of 256 x 256 texels in 8 bits, a map of 64 x 16 tiles
  +0x1F000  model, in the fighters' format: 32 palettes of 16 colors, two pages of 4 bits, then the parts
  +0x35800  the model's movements, a library as a fighter's

A design works in metres: x to the right and y up, with z towards the camera at the start of a fight. The picture
of a fight is 512 dots by 240 lines, and the game halves a model's heights when it draws it (f_8002576C), so a metre
upwards has more units than one on the ground. The camera stands 2.3 to 4.9 metres high, 9 to 20 metres from the nearer
fighter, and always looks 3 degrees down. It never sees much above 15 metres, and it can stand behind what is around
the ring. So a prop only has the faces that can be seen from the ring: when the camera is behind it, it is not in the
way.

The game lights an arena evenly. Here each corner has its own light: the arena's third light shines straight down,
and what stands for a corner's normal says how much of it the corner gets.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import struct
from typing import Callable, Sequence

import numpy as np
from PIL import Image

from .anim import STAY, Frame, Library
from .bmd import quantize_mat_to_4bpp, serialize_bmd
from .sith import SithAssets, decode_mat, parse_3do
from .texpack import TextureAliases, encode_png_rgba, fnv1a_64
from .tk_disc import ParsedBmdNode, ParsedPolyGroup
from .types import MatTexture

ACROSS, UP = 670.0, 838.0           # units in a metre, on the ground and upwards; a fighter falls half of the latter
FARTHEST = 32000                    # a corner is kept in 16 bits
SCALE = 4                           # the texture pack's pages are this much larger than the console's
FULL_LIGHT = 2.0                    # what a corner with a whole normal gets; 1 shows a texture as it is
PART_CORNERS = 66                   # of a part, the scratchpad has no room for more

BACKDROP_BYTES, MODEL_BYTES, MOVES_BYTES = 0x11000, 0x16800, 0x4000
# What the game makes of an arena lies in 124,928 bytes, 17,000 of which are for other things. The throne room fills all
# but 1,700 of them, and during a match nothing is added.
POOL_BYTES, SKY_BYTES = 104000, 31500

TEXTURED, SHADED, FOUR, LISTED, GLOWS, BOTH_SIDES = 0x100, 0x200, 0x400, 0x800, 0x2000, 0x4000
SCENERY = 0x8000                    # our own, for roster_arenas.c

Point = Sequence[float]


def _whole(value: float) -> int:
    """The nearest whole number. The last digits of a sine are not the same on every computer: they do not decide."""
    return round(round(float(value), 4))


def _p(*xyz: float) -> np.ndarray:
    return np.array(xyz, float)


@dataclass
class Skin:
    """A texture as an arena uses it. `cell` is its room on the console's page, `crop` the part of it to use."""

    mat: str
    cell: tuple[int, int] = (64, 64)
    crop: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
    tint: tuple[float, float, float] = (1.0, 1.0, 1.0)
    game: str = "jkdf2"
    palette: str = ""
    glows: bool = False             # shown as it is, whatever the light
    clear: int | None = None        # the console's way of mixing: 0 half and half, 1 adds, 2 takes away, 3 adds a quarter
    both_sides: bool = False
    repeats: bool = True            # its left edge goes on at its right one
    over: int = 0                   # what lies flat on something else has to be drawn after it
    behind: int = 0                 # scenery that nobody can walk around, such as walls and the ground outside: drawn before
                                    # everything else, however far away, the largest number first; 0: the game sorts it
    made: Callable[[], np.ndarray] | None = None        # a picture of our own instead, rows of RGBA
    edit: Callable[[np.ndarray], np.ndarray] | None = None      # or something done to Jedi Knight's


@dataclass
class Sky:
    """What is behind an arena in the open: a texture that goes on at its sides, twice around the horizon."""

    mat: str
    tint: tuple[float, float, float] = (1.0, 1.0, 1.0)
    haze: float = 0.0                                   # how far it fades towards the horizon, into its brighter colors;
                                                        # with more than 1 there is nothing else a little above it
    below: tuple[int, int, int] = (40, 36, 34)          # what shines through between two pieces of the ground


@dataclass
class Face:
    skin: str
    at: np.ndarray                  # three or four corners, counterclockwise as seen from its front
    uv: np.ndarray                  # 0 to 1 within the skin, v downwards
    normals: np.ndarray             # for the light
    light: np.ndarray = field(default_factory=lambda: np.zeros(0))
    group: int = 0                  # faces of one group round off their edges


def read_texture(assets: SithAssets, name: str, game: str, palette: str) -> np.ndarray:
    """A MAT's first picture as rows of RGBA."""
    mat = decode_mat(assets.read_mat(name, prefer=game), assets.palette(palette), name)
    return np.frombuffer(mat.rgba, np.uint8).reshape(mat.height, mat.width, 4)


def _turn(degrees: float) -> np.ndarray:
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def _cut(rows: np.ndarray, column: int, bound: float, above: bool) -> np.ndarray:
    """The part of a convex polygon where one of its columns is above or below a bound. A row is x, y, z, u, v."""
    out = []
    for a, b in zip(rows, np.roll(rows, -1, axis=0)):
        da, db = a[column] - bound, b[column] - bound
        if not above:
            da, db = -da, -db
        if da >= -1e-9:
            out.append(a)
        if (da > 1e-9 and db < -1e-9) or (da < -1e-9 and db > 1e-9):
            out.append(a + (b - a) * (da / (da - db)))
    return np.array(out)


class Stage:
    """The faces of an arena while it is being built."""

    def __init__(self, assets: SithAssets, skins: dict[str, Skin]) -> None:
        self.assets, self.skins, self.faces = assets, skins, []
        self._textures: dict[str, np.ndarray] = {}
        self._groups = 0

    # ---- shapes ------------------------------------------------------------------------------------
    def quad(self, skin: str, a: Point, b: Point, c: Point, d: Point | None = None,
             uv: Sequence[Sequence[float]] = ((0, 1), (1, 1), (1, 0), (0, 0)), group: int = 0) -> None:
        """Lower left, lower right, upper right, upper left as seen from the front; three corners make a triangle."""
        at = np.array([p for p in (a, b, c, d) if p is not None], float)
        uv = np.array(uv[:len(at)], float)
        turned = np.cross(at - at[0], np.roll(at, -1, axis=0) - at[0])
        normal = turned.sum(0)
        size = float(np.linalg.norm(normal))
        if size < 1e-6:
            return
        normal /= size

        def area(i: int, j: int, k: int) -> float:
            return float(np.cross(at[j] - at[i], at[k] - at[i]) @ normal)

        if len(at) == 4:
            # The console draws a four as two threes and leaves both out if the first looks away or has no size on the
            # screen. So the edge between them goes where both have some, and with a thin one they are separate.
            first, second = min(area(0, 1, 3), area(1, 2, 3)), min(area(1, 2, 0), area(2, 3, 0))
            if max(first, second) <= 0.08 * size:
                for corners in ((0, 1, 2), (0, 2, 3)):
                    if area(*corners) > 0.01 * size:
                        self.faces.append(Face(skin, at[list(corners)], uv[list(corners)], np.tile(normal, (3, 1)), group=group))
                return
            if second > first + 1e-9:
                at, uv = np.roll(at, -1, axis=0), np.roll(uv, -1, axis=0)
        self.faces.append(Face(skin, at, uv, np.tile(normal, (len(at), 1)), group=group))

    def sheet(self, skin: str, a: Point, b: Point, c: Point, d: Point, across: int = 1, up: int = 1,
              repeat: tuple[float, float] = (1.0, 1.0), shift: tuple[float, float] = (0.0, 0.0)) -> None:
        """A quad in pieces: at least `across` by `up`, and one for each repeat of its texture."""
        def lines(pieces: int, times: float, first: float) -> list[float]:
            at = {i / pieces for i in range(pieces + 1)}
            if times:
                for k in range(math.floor(first), math.ceil(first + times) + 1):
                    if 0 < (t := (k - first) / times) < 1:
                        at.add(t)
            out: list[float] = []
            for t in sorted(at):
                if not out or t - out[-1] > 0.02:
                    out.append(t)
            out[-1] = 1.0
            return out

        a, b, c, d = (np.array(p, float) for p in (a, b, c, d))

        def point(s: float, t: float) -> np.ndarray:
            return (a * (1 - s) + b * s) * (1 - t) + (d * (1 - s) + c * s) * t

        ss, ts = lines(across, repeat[0], shift[0]), lines(up, repeat[1], shift[1])
        for s0, s1 in zip(ss, ss[1:]):
            for t0, t1 in zip(ts, ts[1:]):
                u0, u1 = shift[0] + s0 * repeat[0], shift[0] + s1 * repeat[0]
                v0, v1 = shift[1] + t0 * repeat[1], shift[1] + t1 * repeat[1]
                iu, iv = math.floor((u0 + u1) / 2), math.floor((v0 + v1) / 2)
                u0, u1, v0, v1 = u0 - iu, u1 - iu, v0 - iv, v1 - iv
                self.quad(skin, point(s0, t0), point(s1, t0), point(s1, t1), point(s0, t1),
                          ((u0, 1 - v0), (u1, 1 - v0), (u1, 1 - v1), (u0, 1 - v1)))

    def polygon(self, skin: str, corners: Sequence[Point], uv: Sequence[Sequence[float]], group: int = 0) -> None:
        """A convex polygon whose texture may repeat: cut along the repeats, then into fours and threes."""
        pieces = [np.column_stack([np.array(corners, float), np.array(uv, float)])]
        for column in (3, 4):
            cut = []
            for piece in pieces:
                first = math.floor(piece[:, column].min() + 1e-6)
                for k in range(first, max(first + 1, math.ceil(piece[:, column].max() - 1e-6))):
                    part = _cut(piece, column, k, True)
                    part = _cut(part, column, k + 1, False) if len(part) >= 3 else part
                    if len(part) >= 3:
                        cut.append(part - np.eye(5)[column] * k)
            pieces = cut
        for piece in pieces:
            self._fan(skin, piece[:, :3], np.clip(piece[:, 3:], 0, 1), group)

    def tiles(self, skin: str | Callable[[int, int], str], corners: Sequence[Point], size: float,
              middle: tuple[float, float] = (0.0, 0.0), cut: int = 1) -> None:
        """A level convex polygon in squares of `size` metres, each with one texture and in `cut` by `cut` pieces. The
        squares are counted from `middle` to the right and to the back; `skin` may choose for each."""
        rows = [np.column_stack([np.array(corners, float), [((p[0] - middle[0]) / size, (middle[1] - p[2]) / size) for p in corners]])]
        for column in (3, 4):
            pieces = []
            for piece in rows:
                for k in range(math.floor(piece[:, column].min() * cut + 1e-6), math.ceil(piece[:, column].max() * cut - 1e-6)):
                    part = _cut(piece, column, k / cut, True)
                    part = _cut(part, column, (k + 1) / cut, False) if len(part) >= 3 else part
                    if len(part) >= 3:
                        pieces.append(part)
            rows = pieces
        for piece in rows:
            u, v = (math.floor(piece[:, 3 + axis].mean()) for axis in (0, 1))
            uv = np.clip(np.column_stack([piece[:, 3] - u, 1 - (piece[:, 4] - v)]), 0, 1)
            self._fan(skin if isinstance(skin, str) else skin(u, v), piece[:, :3], uv)

    def _fan(self, skin: str, at: np.ndarray, uv: np.ndarray, group: int = 0) -> None:
        """A convex polygon as fours and threes."""
        for i in range(1, len(at) - 1, 2):
            some = [0, *range(i, min(i + 3, len(at)))]
            corners = [at[k] for k in some] + ([None] if len(some) == 3 else [])
            self.quad(skin, *corners, uv=[uv[k] for k in some], group=group)

    def around(self, sides: int, part: Callable[["Stage", int], None], first: float = 0.0) -> None:
        """What `part` builds at the back (towards -z), turned around the middle `sides` times."""
        for i in range(sides):
            before = len(self.faces)
            part(self, i)
            turn = _turn(first + 360.0 / sides * i)
            for face in self.faces[before:]:
                face.at = face.at @ turn.T
                face.normals = face.normals @ turn.T

    def drop_unseen(self, first: int) -> None:
        """Of the faces from number `first` on, forget those that nobody in the ring can see."""
        self.faces[first:] = [face for face in self.faces[first:] if seen_from_ring(face.at, face.normals[0])]

    def box(self, skin: str, low: Point, high: Point, rows: int = 1, top: bool = False) -> None:
        """An upright box from its lowest to its highest corner, only its sides that the ring sees."""
        (x0, y0, z0), (x1, y1, z1) = low, high
        first = len(self.faces)
        for i in range(rows):
            y, z = y0 + (y1 - y0) * i / rows, y0 + (y1 - y0) * (i + 1) / rows
            for (ax, az), (bx, bz) in (((x0, z1), (x1, z1)), ((x1, z1), (x1, z0)), ((x1, z0), (x0, z0)), ((x0, z0), (x0, z1))):
                self.quad(skin, (ax, y, az), (bx, y, bz), (bx, z, bz), (ax, z, az))
        if top:
            self.quad(skin, (x0, y1, z1), (x1, y1, z1), (x1, y1, z0), (x0, y1, z0))
        self.drop_unseen(first)

    def prop(self, name: str, skins: dict[str, str] | str, at: Point, turn: float = 0.0, size: float = 1.0,
             tall: float = 1.0, sunk: float = 0.0, lean: float = 0.0, game: str = "jkdf2",
             keep: Callable[[np.ndarray, np.ndarray], bool] | None = None, whole: bool = False, smooth: bool = True) -> None:
        """A model of Jedi Knight's. It stands on `at` and faces the camera's first place; `turn` turns it to its left.

        `skins` says which skin stands for which of its textures (`*` for the others). `sunk` metres of it are in the
        ground and cut off. Faces that nobody in the ring could see are left out, unless it is to be `whole`.
        """
        model = parse_3do(self.assets.read_3do(name, prefer=game))
        table = {"*": skins} if isinstance(skins, str) else {k.lower(): v for k, v in skins.items()}
        meshes = {mesh.idx: mesh for mesh in model.geoset0_meshes}
        shapes: list[tuple[str, np.ndarray, np.ndarray]] = []
        for node in model.nodes:
            mesh = meshes.get(node.mesh_idx)
            if mesh is None or not mesh.verts:
                continue
            offset = np.array(node.pivot, float)
            above = node.idx
            while above >= 0:                           # the props have no turned nodes
                offset = offset + np.array(model.nodes[above].pos, float)
                above = model.nodes[above].parent_idx
            places = np.array(mesh.verts, float) + offset
            for face in mesh.faces:
                if face.geo_mode == 0 or face.mat_idx < 0:
                    continue
                mat = model.materials[face.mat_idx].lower()
                skin = table.get(mat, table.get("*", ""))
                if not skin:
                    continue
                texture = self.texture(skin, whole=True)
                uv = np.array([mesh.uvs[k] if 0 <= k < len(mesh.uvs) else (0, 0) for k in face.uv_idxs], float)
                shapes.append((skin, places[face.vert_idxs], uv / (texture.shape[1], texture.shape[0])))
        everything = np.concatenate([p for _, p, _ in shapes])
        low, high = everything.min(0), everything.max(0)
        middle = np.array([(low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]])
        self._groups += 1
        place = _turn(turn) @ np.array([[1, 0, 0], [0, math.cos(math.radians(lean)), -math.sin(math.radians(lean))],
                                        [0, math.sin(math.radians(lean)), math.cos(math.radians(lean))]])
        first = len(self.faces)
        for skin, corners, uv in shapes:
            jk = (corners - middle) * 10.0 * size       # a unit of Jedi Knight's is ten metres
            world = np.column_stack([jk[:, 0], jk[:, 2] * tall, -jk[:, 1]]) @ place.T + np.array(at, float) - _p(0, sunk, 0)
            normal = np.cross(world[1] - world[0], world[2] - world[0])
            if np.linalg.norm(normal) < 1e-9:
                continue
            normal = normal / np.linalg.norm(normal)
            if not whole and not seen_from_ring(world, normal):
                continue
            if keep is not None and not keep(world, normal):
                continue
            rows = np.column_stack([world, uv])
            if sunk:
                rows = _cut(rows, 1, float(at[1]), True)
                if len(rows) < 3:
                    continue
            self.polygon(skin, rows[:, :3], rows[:, 3:] - np.floor(rows[:, 3:].min(0) + 1e-6), group=self._groups if smooth else 0)
        if smooth:
            self._round_off(self.faces[first:])

    @staticmethod
    def _round_off(faces: list[Face], within: float = 62.0) -> None:
        """Neighbours that bend little share the light at their common corners."""
        limit = math.cos(math.radians(within))
        at_corner: dict[tuple[int, int, int], list[np.ndarray]] = {}
        for face in faces:
            for p, n in zip(face.at, face.normals):
                at_corner.setdefault(tuple(int(v) for v in np.rint(p * 200)), []).append(n)
        for face in faces:
            own = face.normals[0].copy()
            for i, p in enumerate(face.at):
                near = [n for n in at_corner[tuple(int(v) for v in np.rint(p * 200))] if float(n @ own) > limit]
                total = np.sum(near, axis=0)
                face.normals[i] = total / np.linalg.norm(total)

    # ---- light --------------------------------------------------------------------------------------
    def light(self, how: Callable[[np.ndarray, np.ndarray, str], float]) -> None:
        """Ask `how` for the light at each corner, by its place, its normal and the skin; 1 shows a texture as it is."""
        for face in self.faces:
            face.light = np.array([max(0.0, min(FULL_LIGHT, how(p, n, face.skin))) for p, n in zip(face.at, face.normals)])

    # ---- textures -----------------------------------------------------------------------------------
    def texture(self, skin: str, whole: bool = False) -> np.ndarray:
        """The skin's texture as rows of RGBA, cropped and tinted, or the `whole` one as it is."""
        s = self.skins[skin]
        if s.mat not in self._textures and s.made is not None:
            self._textures[s.mat] = s.made()
        elif s.mat not in self._textures:
            self._textures[s.mat] = read_texture(self.assets, s.mat, s.game, s.palette)
        full = self._textures[s.mat]
        if whole:
            return full
        full = full if s.edit is None else s.edit(full)
        h, w = full.shape[:2]
        x0, y0, x1, y1 = (round(v) for v in (s.crop[0] * w, s.crop[1] * h, s.crop[2] * w, s.crop[3] * h))
        part = full[y0:y1, x0:x1].astype(float)
        part[..., :3] = np.clip(part[..., :3] * np.array(s.tint), 0, 255)
        return part.astype(np.uint8)

    def _fitted(self, skin: str, scale: int) -> np.ndarray:
        """The texture in its cell, with a border of one of the console's texels for the picture's filter."""
        s = self.skins[skin]
        w, h = (s.cell[0] - 2) * scale, (s.cell[1] - 2) * scale
        picture = Image.fromarray(self.texture(skin), "RGBA")
        smaller = w < picture.width
        color = np.asarray(picture.convert("RGB").resize((w, h), Image.Resampling.BOX if smaller else Image.Resampling.BICUBIC))
        alpha = np.asarray(picture.getchannel("A").resize((w, h), Image.Resampling.BOX))
        inner = np.dstack([color, np.where(alpha >= 128, 255, 0).astype(np.uint8)])
        return np.pad(inner, ((scale, scale), (scale, scale), (0, 0)), mode="wrap" if s.repeats else "edge")

    def _place(self) -> dict[str, tuple[int, int, int]]:
        """Page and corner of each skin that is used. Cells have powers of two, so halving what is free leaves no gaps."""
        used = [name for name in self.skins if any(face.skin == name for face in self.faces)]
        if len(used) > 32:
            raise ValueError(f"{len(used)} textures, but an arena has 32 palettes")
        used.sort(key=lambda name: (-max(self.skins[name].cell), -min(self.skins[name].cell), name))
        free = [(page, 0, 0, 256, 256) for page in (0, 1)]
        out: dict[str, tuple[int, int, int]] = {}
        for name in used:
            w, h = self.skins[name].cell
            fits = [f for f in free if f[3] >= w and f[4] >= h]
            if not fits:
                raise ValueError(f"no room for {name} on the arena's two pages")
            best = min(fits, key=lambda f: (f[3] * f[4], f))
            free.remove(best)
            page, x, y, wide, high = best
            while wide > w or high > h:
                if wide > w and (wide >= high or high == h):
                    wide //= 2
                    free.append((page, x + wide, y, wide, high))
                else:
                    high //= 2
                    free.append((page, x, y + high, wide, high))
            out[name] = (page, x, y)
        return out

    # ---- the model ----------------------------------------------------------------------------------
    def build(self, name: str, sky: bool = False) -> "BuiltArena":
        places = self._place()
        numbers = {skin: i for i, skin in enumerate(places)}
        pages = [bytearray(0x8000), bytearray(0x8000)]
        full = [np.zeros((256 * SCALE, 256 * SCALE, 4), np.uint8) for _ in range(2)]
        cluts: list[tuple[int, ...]] = []
        for skin, (page, x, y) in places.items():
            small = self._fitted(skin, 1)
            h, w = small.shape[:2]
            indices, clut = quantize_mat_to_4bpp(MatTexture(skin, w, h, small.tobytes()))
            if self.skins[skin].clear is not None:
                clut = tuple(c | 0x8000 if c else 0 for c in clut)
            cluts.append(clut)
            for row in range(h):
                for col in range(0, w, 2):
                    pages[page][(y + row) * 128 + (x + col) // 2] = indices[row * w + col] | indices[row * w + col + 1] << 4
            full[page][y * SCALE:(y + h) * SCALE, x * SCALE:(x + w) * SCALE] = self._fitted(skin, SCALE)
        while len(cluts) < 32:
            cluts.append((0x8000,) * 16)

        nodes = self._parts(places, numbers)
        root = ParsedBmdNode(0x1000, (0, 0, 0), 0, 0, 0, 0, [], [], [], nodes)
        model = serialize_bmd(name[:15], cluts, [bytes(p) for p in pages], root)
        if len(model) > MODEL_BYTES:
            raise ValueError(f"the arena's model has {len(model)} bytes, {MODEL_BYTES} fit")
        faces = sum(g.num_polys for n in nodes for g in n.groups)
        size = {(True, True): 52, (True, False): 40, (False, True): 40, (False, False): 32}
        pool = sum(0xB4 + len(n.verts) * 32 // 3 + sum((2 * size[bool(g.flags & FOUR), bool(g.flags & SHADED)] + 4) * g.num_polys + 16
                                                       for g in n.groups) for n in nodes)
        if pool > (limit := POOL_BYTES - (SKY_BYTES if sky else 0)):
            raise ValueError(f"the arena's parts take {pool} bytes, {limit} are safe ({faces} faces, {len(nodes)} parts)")
        pictures = []
        for skin, (page, x, y) in places.items():
            w, h = self.skins[skin].cell
            only = np.zeros_like(full[page])
            box = np.s_[y * SCALE:(y + h) * SCALE, x * SCALE:(x + w) * SCALE]
            only[box] = full[page][box]
            pictures.append((page, numbers[skin], only))
        return BuiltArena(name, model, still(), [bytes(p) for p in pages], cluts, pictures,
                          {"faces": faces, "parts": len(nodes), "corners": sum(len(n.verts) for n in nodes),
                           "bytes": len(model), "pool": pool, "textures": len(places)})

    def _parts(self, places: dict[str, tuple[int, int, int]], numbers: dict[str, int]) -> list[ParsedBmdNode]:
        """The faces as parts: one texture and at most 66 corners each. Near ones come first, what lies on something before
        that, and scenery last: of two faces that are equally far for the game's sorting, it draws the later one first."""
        def far(faces: list[Face]) -> float:
            return round(float(np.mean([np.hypot(f.at[:, 0], f.at[:, 2]).mean() for f in faces])), 5)

        def around(face: Face) -> tuple[int, float, float]:
            """Its ring, its direction and its height."""
            x, y, z = (round(float(v), 4) + 0.0 for v in face.at.mean(0))
            return _whole(far([face]) / 9), round(math.atan2(x, z), 4), y

        parts: list[tuple[tuple[int, int, float], ParsedBmdNode]] = []
        for skin, (page, x0, y0) in places.items():
            s = self.skins[skin]
            faces = sorted((f for f in self.faces if f.skin == skin), key=around)
            w, h = s.cell[0] - 2, s.cell[1] - 2
            mark = LISTED | TEXTURED | (GLOWS if s.glows else 0) | (BOTH_SIDES if s.both_sides else 0) | (SCENERY if s.behind else 0)
            mixing = 0 if s.clear is None else s.clear + 1      # of the whole part
            batch: list[Face] = []
            corners: dict[tuple[int, int, int, int], int] = {}
            groups: dict[int, list[tuple[int, int, int]]] = {}

            def close() -> None:
                nonlocal batch, corners, groups
                if not batch:
                    return
                verts = [k[:3] for k in corners]
                normals = [k[3] & 0x7FF for k in corners]
                while len(verts) % 3:
                    verts.append(verts[-1])
                    normals.append(normals[-1])
                listed = [ParsedPolyGroup(flags, len(c) // (4 if flags & FOUR else 3), len(c), c) for flags, c in sorted(groups.items())]
                parts.append(((s.behind, -s.over, far(batch)), ParsedBmdNode(0x0, (0, 0, 0), 0, page, mixing, numbers[skin], verts, normals, listed, [])))
                batch, corners, groups = [], {}, {}

            for face in faces:
                light = face.light if len(face.light) else np.ones(len(face.at))
                steps = [_whole(v / FULL_LIGHT * 1023) for v in light]
                if max(steps) - min(steps) <= 12:
                    steps = [steps[0]] * len(steps)
                keys = []
                for p, step in zip(face.at, steps):
                    at = tuple(map(_whole, (p[0] * ACROSS, p[1] * UP, p[2] * ACROSS)))
                    if max(abs(v) for v in at) > FARTHEST:
                        raise ValueError(f"{skin} reaches {at}, farther than {FARTHEST} units")
                    keys.append((*at, step))
                if len({k[:3] for k in keys}) < len(keys):
                    continue
                if len(corners) + sum(k not in corners for k in set(keys)) > PART_CORNERS:
                    close()
                batch.append(face)
                for k in keys:
                    corners.setdefault(k, len(corners))
                shaded = len(set(steps)) > 1 and not s.glows
                flags = mark | (SHADED if shaded else 0) | (FOUR if len(keys) == 4 else 0)
                listed = [(corners[k], x0 + 1 + _whole(uv[0] * w), y0 + 1 + _whole(uv[1] * h)) for k, uv in zip(keys, face.uv)]
                # The console draws a four in the order of a Z: two corners of one side, then two of the other.
                order = (0, 3, 1, 2) if len(keys) == 4 else (0, 1, 2)
                groups.setdefault(flags, []).extend(listed[i] for i in order)
            close()
        parts.sort(key=lambda part: part[0])
        return [node for _, node in parts]


@dataclass
class Backdrop:
    data: bytes                     # as the arena's file has it
    page: bytes                     # 256 x 256 texels of 8 bits
    clut: tuple[int, ...]           # 256 colors
    picture: np.ndarray             # the page in full color, SCALE times as large


SKY_ROWS, SKY_FIRST = 7, 2          # rows of tiles with sky, and which of the map's is the first of them


def backdrop(sky: Sky, texture: np.ndarray) -> Backdrop:
    """The sky as the game wants it: 256 colors, one page, and a map of 64 x 16 tiles of 16 x 16 texels, which is once
    around. Two screens are. The map does not move up or down: the screen begins 30 lines below its upper edge, and
    the horizon is at the screen's line 100 or higher. So seven rows of 32 tiles are enough for the sky. On the page
    its left half is above its right one, so that a texel's neighbors are those that it has on the screen. The game
    draws nothing where the map has tile 0, and the page's first row stays empty."""
    wide, high = 512, 16 * SKY_ROWS

    def picture(scale: int) -> np.ndarray:
        """512 x 112, `scale` times as large, as floats. A screen's dots are 0.625 times as wide as high. The clouds
        get flatter towards the horizon."""
        h, w = texture.shape[:2]
        source = np.pad(texture[..., :3].astype(float), ((0, 1), (0, 1), (0, 0)), mode="wrap")
        t = (np.arange(high * scale) + 0.5) / (high * scale)
        v = (0.7 * t + 0.75 * t * t) * high * h / 256 % h
        u = (np.arange(wide * scale) + 0.5) / (wide * scale) * w % w
        y, x = v.astype(int), u.astype(int)
        fy, fx = (v - y)[:, None, None], (u - x)[None, :, None]
        upper, lower = (source[row][:, x] * (1 - fx) + source[row][:, x + 1] * fx for row in (y, y + 1))
        out = upper * (1 - fy) + lower * fy
        light = np.percentile(texture[..., :3].reshape(-1, 3), 90, axis=0)
        share = np.minimum(1, sky.haze * t[:, None, None] ** 2)
        return np.clip((out * (1 - share) + light * share) * np.array(sky.tint), 0, 255)

    def paged(rows: np.ndarray, below: Sequence[float], scale: int) -> np.ndarray:
        """A picture's two halves as the page has them, and under them one row of tiles for the ground."""
        half = 256 * scale
        ground = np.broadcast_to(np.array(below, rows.dtype), (16 * scale, half, rows.shape[2]))
        return np.vstack([rows[:, :half], rows[:, half:], ground])

    small = picture(1)
    # The console has 32 steps of a color. An ordered pattern hides them, and it goes on at the sides.
    pattern = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 15 / 32
    steps = np.clip(np.rint(small / 255 * 31 + np.tile(pattern, (high // 4, wide // 4))[..., None] * 0.6), 0, 31)
    steps = paged(steps, [v * 31 / 255 for v in sky.below], 1).astype(np.uint8)
    reduced = Image.fromarray(steps * 8).quantize(255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    colors = np.array(reduced.getpalette()[:765], np.uint8).reshape(-1, 3) // 8
    clut = [0x8000] + [(int(r) | int(g) << 5 | int(b) << 10) or 0x8000 for r, g, b in colors]
    clut += [0x8000] * (256 - len(clut))
    page = np.zeros((256, 256), np.uint8)
    page[16:] = np.asarray(reduced) + 1
    tiles = []
    for row in range(16):
        for column in range(64):
            at = max(0, row - SKY_FIRST)
            tiles.append((1 + at + SKY_ROWS * (column // 16 % 2) if at < SKY_ROWS else 15) * 16 + column % 16)
    data = struct.pack("<4I256HHH", 0xC, 0x210, 0x10214, 1, *clut, 1, 1) + page.tobytes() + struct.pack("<HBB1024H", 1, 64, 16, *tiles)
    large = np.full((256 * SCALE, 256 * SCALE, 4), 255, np.uint8)
    large[:16 * SCALE] = 0
    large[16 * SCALE:, :, :3] = np.rint(paged(picture(SCALE), sky.below, SCALE))
    return Backdrop(data.ljust(BACKDROP_BYTES, b"\0"), page.tobytes(), tuple(clut), large)


RING = [_p(r * math.sin(a), y, r * math.cos(a)) for r in (0.0, 7.0, 12.6) for a in np.linspace(0, 2 * math.pi, 9)[:-1] for y in (0.5, 5.0)]


def seen_from_ring(corners: np.ndarray, normal: np.ndarray) -> bool:
    """Whether somebody in the ring, up to the camera's height, is on the face's front side."""
    middle = corners.mean(0)
    return any(float((p - middle) @ normal) > 0.05 * float(np.linalg.norm(p - middle)) for p in RING)


@dataclass
class BuiltArena:
    name: str
    model: bytes
    moves: bytes
    pages: list[bytes]
    cluts: list[tuple[int, ...]]
    pictures: list[tuple[int, int, np.ndarray]]     # page, palette, the page in full color with that palette's cells
    counts: dict[str, int]
    backdrop: Backdrop | None = None


def page_hash(page: bytes, clut: Sequence[int], depth: int = 0) -> int:
    """What the player calls a page with a palette when it looks for a replacement (gpu_hw.c)."""
    raw = np.frombuffer(page, np.uint8)
    if depth == 0:
        raw = np.column_stack([raw & 15, raw >> 4]).reshape(-1)
    texels = np.array(clut, "<u2")[raw]
    return fnv1a_64(texels.tobytes(), seed=fnv1a_64(struct.pack("<HHB", 256, 256, depth)))


def write_textures(built: BuiltArena, folder, seen: set[int] | None = None,
                   aliases: TextureAliases | None = None) -> int:
    """The texture pack's pictures of an arena, named as the player looks for them. Answers how many there are."""
    total = 0
    folder.mkdir(parents=True, exist_ok=True)
    pictures = [(page_hash(built.pages[page], built.cluts[clut]), clut, picture) for page, clut, picture in built.pictures]
    if built.backdrop is not None:
        pictures.append((page_hash(built.backdrop.page, built.backdrop.clut, depth=1), 0, built.backdrop.picture))
    for number, clut, picture in pictures:
        if seen is not None:
            if number in seen:
                continue
            seen.add(number)
        data = encode_png_rgba(picture.tobytes(), picture.shape[1], picture.shape[0])
        if aliases is not None and aliases.alias(number, data):
            continue
        (folder / f"{number:016x}_{built.name}_c{clut:02d}_256x256.png").write_bytes(data)
        total += 1
    return total


def still(joints: int = 2, frames: int = 3) -> bytes:
    """A library with one movement in which nothing moves, as the game's own arenas without machinery have it."""
    library = Library(joints, [])
    library.add([Frame((0, 0, 0), [(0, 0, 0)] * joints, root_marks=0x102 if i == 0 else STAY) for i in range(frames)])
    data = library.write()
    return data + bytes(MOVES_BYTES - len(data))


# ---- the file --------------------------------------------------------------------------------------------
LOOKS_AT, LOOKS_BYTES = 0x110, 0x88                # of the arena's entry in the game's table, 408 bytes each from 0x8008E330


@dataclass
class Looks:
    """An arena's entry in the game's table: colors and lights. It starts as one of the game's own arenas has it."""

    data: bytearray

    def color(self, at: int, rgb: Sequence[int]) -> "Looks":
        self.data[at - LOOKS_AT:at - LOOKS_AT + 3] = bytes(rgb)
        return self

    def numbers(self, at: int, values: Sequence[int]) -> "Looks":
        struct.pack_into(f"<{len(values)}h", self.data, at - LOOKS_AT, *values)
        return self

    def own_light(self, behind: Sequence[int] = (0, 0, 0), backdrop: bool = False) -> "Looks":
        """The arena is lit by what each corner says and by nothing else: no even light, and the third light, which
        only shines on the arena, comes straight from above. `behind` is the color where nothing is drawn. Of the
        flags at +0x194, 0x08 and 0x10 draw two gradients and 0x40 the backdrop."""
        self.color(0x13C, (0, 0, 0)).color(0x134, behind).numbers(0x170, (0, 0x4000, 0))
        for at in (0x148, 0x14E, 0x154):
            self.numbers(at, (round(FULL_LIGHT * 0x400),))
        flags = struct.unpack_from("<I", self.data, 0x194 - LOOKS_AT)[0] & ~0x58
        struct.pack_into("<I", self.data, 0x194 - LOOKS_AT, flags | (0x40 if backdrop else 0))
        return self


FLAME, MIST = 1, 2
HEADER_BYTES, MAX_FIRES = 0x200, 16


def arena_file(built: BuiltArena, title: str, place: int, ring: tuple[int, int, int], looks: Looks, backdrop: bytes = b"",
               fires: Sequence[tuple[int, Point]] = (), rounds: int = 0, others: int = 0, every: int = 0) -> bytes:
    """<arena>.bin, "OARN" version 1, as src/roster_arenas.c describes it. `ring` is its size in units, 1 for a round
    one, and how far a fighter falls beside it. `fires` are FLAME or MIST with a place in metres. Of the arena's sounds
    the first `rounds` go on all the time, and one of the `others` comes about every so many frames."""
    if len(looks.data) != LOOKS_BYTES or not 0 <= place < 9 or len(backdrop) > BACKDROP_BYTES or len(title) > 31 or len(fires) > MAX_FIRES:
        raise ValueError("not an arena")
    body = backdrop.ljust(BACKDROP_BYTES, b"\0") + built.model.ljust(MODEL_BYTES, b"\0") + built.moves
    head = struct.pack("<4sIII", b"OARN", 1, HEADER_BYTES + len(body), place) + struct.pack("<hhi", *ring)
    head += struct.pack("<4H", rounds, others, every, len(fires))
    head += title.encode("ascii").ljust(32, b"\0") + bytes(looks.data)
    head = head.ljust(0xD0, b"\0")
    for kind, (x, y, z) in fires:                       # they are in the world, where heights are halved already
        head += struct.pack("<Iiii", kind, _whole(x * ACROSS), _whole(y * UP / 2), _whole(z * ACROSS))
    return head.ljust(HEADER_BYTES, b"\0") + body
