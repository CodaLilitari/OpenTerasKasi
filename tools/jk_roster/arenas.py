"""The roster's arenas: places of Jedi Knight's as rings to fight in.

Each is an arena of its own, built here from the textures and props that its place has in Jedi Knight. The levels
themselves are not used: at the size of a fighter their rooms are too small for the ring, or far too large.
Everything is in metres; arena.py says how the camera sees it.

The console leaves out a piece that is more than 1,023 dots wide on the screen. The camera sees the ground from about
5.5 metres on, and what is that close belongs to the ring or lies up to 3 metres beside it. So up to there no piece is
much longer than 3 metres. Where the pieces of two surfaces do not have the same corners along the line where they
meet, there would be fine cracks in between: there one of the two goes on a little under the other.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Callable

import numpy as np
from PIL import Image

from .arena import FLAME, BuiltArena, Looks, Skin, Sky, Stage, arena_file, backdrop, read_texture
from .sith import SithAssets
from .sounds import Sounds

RING = 12.6                                     # metres from the middle to the edge, as in most of the game's arenas
LAP = 0.12                                      # how far a surface goes on under the next one
CARBON, RANCOR, TUSKEN, DEATH_STAR, THRONE = 3, 5, 6, 7, 8         # arenas of the game's by number


@dataclass
class Design:
    title: str                                  # as the character select shows it
    game: str                                   # whose files it needs
    palette: str
    skins: dict[str, Skin]
    build: Callable[[Stage], None]
    behind: tuple[int, int, int]                # the color where nothing is drawn, for what is left of such cracks
    scenery: tuple[str, ...] = ()               # skins that are drawn first and in this order, whatever the distance: walls,
                                                # the ground outside, all that nobody can get behind and still see
    sky: Sky | None = None                      # what is above; without one it is dark there
    ring: tuple[int, int, int] = (8448, 0, -640)        # size in units, 1 for a round one, how far one falls beside it
    # Whose place it takes, and with it the sound of steps: on metal or stone in Bespin, the Death Star and the throne
    # room, on something hollow in the carbon chamber and on Endor, on sand or snow with the others, in water on
    # Dagobah. Bespin and the Death Star have a ledge at one side of the ring, 512 and 640 units down.
    place: int = DEATH_STAR
    fires: tuple[tuple[int, tuple[float, float, float]], ...] = ()
    rounds: tuple[str, ...] = ()                # sounds that go on all the time, spelled as in sounds.py
    others: tuple[str, ...] = ()                # and some that come now and then, about every so many frames
    every: int = 400


def _octagon(apothem: float, y: float = 0.0, sides: int = 8) -> list[tuple[float, float, float]]:
    """Counterclockwise from above, with a side at the back."""
    r = apothem / math.cos(math.pi / sides)
    return [(r * math.sin(a), y, r * math.cos(a)) for a in (2 * math.pi * (i + 0.5) / sides for i in range(sides))]


def _half(apothem: float, sides: int = 8) -> float:
    return apothem * math.tan(math.pi / sides)


def _lamp(p: np.ndarray, n: np.ndarray, at: tuple[float, float, float], strength: float, reach: float, soft: float = 0.35) -> float:
    """The light of a lamp on a corner. `soft` lets it reach a little around edges."""
    way = np.array(at) - p
    distance = float(np.linalg.norm(way)) + 1e-6
    facing = (float(n @ way) / distance + soft) / (1 + soft)
    return strength * max(0.0, facing) / (1 + (distance / reach) ** 2)


def _at(r: float, angle: float, y: float = 0.0) -> tuple[float, float, float]:
    """`r` metres from the middle; the angle counts from the back to the left, as Stage.around turns."""
    return (-r * math.sin(math.radians(angle)), y, -r * math.cos(math.radians(angle)))


def _cliff(s: Stage, skin: str, line: list[tuple[float, float, float]], foot: float | Callable[[float, float], float], high: float,
           lean: float = 0.0) -> None:
    """A rock face along a line of (angle, metres from the middle, top). Its texture is `high` metres high and goes
    once across each piece. At that height it leans back by `lean` metres. The foot may follow the ground."""
    ground = foot if callable(foot) else lambda angle, r: foot
    low = min(ground(a, r) for a, r, _ in line)
    for (a, r, top), (a1, r1, top1) in zip(line, line[1:]):
        y, y1 = ground(a, r), ground(a1, r1)
        s.polygon(skin, [_at(r1, a1, y1), _at(r, a, y), _at(r + lean * (top - y) / high, a, top), _at(r1 + lean * (top1 - y1) / high, a1, top1)],
                  [(0, 1 - (y1 - low) / high), (1, 1 - (y - low) / high), (1, 1 - (top - low) / high), (0, 1 - (top1 - low) / high)])


def _sun(n: np.ndarray, even: float, strength: float, way: tuple[float, float, float] = (0.45, 0.75, 0.48)) -> float:
    """Daylight on a face: some from everywhere and some from high up on one side."""
    return even + strength * max(0.0, float(n @ np.array(way)) / math.hypot(*way))


def _column(s: Stage, r: float, angle: float, foot: float, skins: list[str], widths: list[float], heights: list[float]) -> None:
    """A square column at `r` metres from the middle, in as many pieces as there are skins: its front and its two sides."""
    def build(s: Stage, _: int) -> None:
        levels = [foot]
        for height in heights:
            levels.append(levels[-1] + height)
        for skin, w0, w1, y0, y1 in zip(skins, widths, widths[1:], levels, levels[1:]):
            a, b = w0 / 2, w1 / 2
            s.quad(skin, (-a, y0, -r + a), (a, y0, -r + a), (b, y1, -r + b), (-b, y1, -r + b))
            s.quad(skin, (a, y0, -r + a), (a, y0, -r - a), (b, y1, -r - b), (b, y1, -r + b))
            s.quad(skin, (-a, y0, -r - a), (-a, y0, -r + a), (-b, y1, -r + b), (-b, y1, -r - b))

    s.around(1, build, angle)


def _shaft() -> np.ndarray:
    """Light that falls from high up: brightest at the top and in the middle."""
    y, x = np.mgrid[0:128, 0:64]
    across = np.cos((x - 31.5) / 32 * math.pi / 2) ** 2
    ribs = 0.8 + 0.2 * np.sin(x * 0.9 + np.sin(x * 0.31) * 2)
    light = np.clip(across * ribs * (1 - y / 127) ** 0.8, 0, 1)
    return np.dstack([np.rint(light * c) for c in (255, 224, 160)] + [np.where(light > 0.03, 255, 0)]).astype(np.uint8)


# ---- the Valley of the Jedi --------------------------------------------------------------------------------
def _valley(s: Stage) -> None:
    inner, wall, low = 11.4, 35.0, -1.5
    s.tiles(lambda u, v: "seal" if u in (-1, 0) and v in (-1, 0) else "slab", _octagon(inner + LAP), (inner + LAP) / 4)

    def side(s: Stage, i: int) -> None:
        a, b, c = _half(inner), _half(RING), _half(wall)
        s.sheet("border", (-b, 0, -RING), (-a, 0, -inner), (a, 0, -inner), (b, 0, -RING), 1, 3, repeat=(1, 3))
        s.sheet("step", (b, low, -RING), (-b, low, -RING), (-b, 0, -RING), (b, 0, -RING), 3, 1, repeat=(3, 0.5), shift=(0, 0.5))
        for near, far, pieces in ((RING, 15.1, 4), (15.1, 18.5, 4), (18.5, 25.5, 2), (25.5, wall, 2)):
            far += LAP
            s.sheet("ground", (-_half(near), low, -near), (_half(near), low, -near), (_half(far), low, -far), (-_half(far), low, -far), pieces, 1,
                    repeat=(pieces, 1))
        lower, upper = low + 7.5, low + 15.0
        s.sheet("tablets", (-c, low, -wall), (c, low, -wall), (c, lower + LAP, -wall), (-c, lower + LAP, -wall), 2, 1, repeat=(2, 1))
        s.sheet("frieze", (-c, lower, -wall), (c, lower, -wall), (c, upper, -wall), (-c, upper, -wall), 4, 1, repeat=(4, 1))
        s.sheet("frieze", (-c, upper, -wall), (c, upper, -wall), (c, upper + 7.5, -wall), (-c, upper + 7.5, -wall), 4, 1, repeat=(4, 1))
        s.sheet("pillar", (c - 1.4, low, -wall + 0.2), (c + 0.7, low, -wall + 1.7), (c + 0.7, upper, -wall + 1.7), (c - 1.4, upper, -wall + 0.2),
                1, 2, repeat=(1, 2))

    s.around(8, side)
    for i, (name, letter, size, sunk) in enumerate((("bust3_2x.3do", "3", 0.44, 0.0), ("bust2_2x.3do", "2", 0.62, 4.4),
                                                    ("bust5_2x.3do", "5", 0.45, 1.8), ("bust4.3do", "4", 0.85, 0.0))):
        s.prop(name, {f"bust{letter}_f.mat": f"face{letter}", "bust4_f2.mat": "face4", "*": f"head{letter}"}, _at(28.0, 90 * i, low), 90.0 * i, size, sunk=sunk)
        for across, ahead in ((0.0, 4.5), (2.6, 6.0)):
            def beam(s: Stage, _: int) -> None:
                z = -28.0 + ahead
                s.quad("shaft", (across - 8, low, z), (across + 8, low, z), (across + 3.4, low + 23, z), (across - 3.4, low + 23, z))
            s.around(1, beam, 90.0 * i)
    for i in range(8):
        angle = 90 * (i // 2) + (32 if i % 2 else 58)
        s.prop("stat.3do", {"statfrnt.mat": "statue", "*": "robe"}, _at(22.0, angle, low), angle, 2.1)

    def light(p: np.ndarray, n: np.ndarray, skin: str) -> float:
        r = math.hypot(p[0], p[2])
        if p[1] > -0.01 and r < 13.9:
            return 1.75 - 0.6 * (r / 13.0) ** 2
        if skin == "shaft":
            return 0.5
        if skin.startswith(("face", "head")):
            return 0.55 + _lamp(p, n, (0, 9, 0), 2.6, 30)
        if skin in ("statue", "robe"):
            return 0.4 + _lamp(p, n, (0, 12, 0), 1.6, 26)
        shade = 0.35 + _lamp(p, n, (0, 6, 0), 1.3, 30)
        return shade * max(0.0, 1.0 - max(0.0, p[1] - 7.0) / 16.0)

    s.light(light)


# ---- the Sith temple on Dromund Kaas -----------------------------------------------------------------------
def _temple(s: Stage) -> None:
    sides, seal, inner, wall, low = 16, 5.0, 11.9, 30.0, -1.5
    flat = seal * math.cos(math.pi / sides)     # to the middle of one of its sides
    rows = ((RING, 15.6, 2), (15.6, 21.0, 1), (21.0, wall, 1))

    def quarter(s: Stage, _: int) -> None:
        """A quarter of the star, whose texture has the middle at its lower right."""
        rim = [(flat, 0.0), *((seal, 90 / 4 * (k + 0.5)) for k in range(4)), (flat, 90.0)]
        s.tiles("star", [(0.0, 0.0, 0.0), *(_at(r, a) for r, a in rim)], seal, cut=2)

    s.around(4, quarter)

    def side(s: Stage, i: int) -> None:
        def at(r: float, y: float, edge: int) -> tuple[float, float, float]:
            return (edge * r * math.tan(math.pi / sides), y, -r)

        s.tiles("floor", [at(flat - LAP, 0, -1), at(flat - LAP, 0, 1), at(inner, 0, 1), at(inner, 0, -1)], 3.6)
        s.sheet("rim", at(RING, 0, -1), at(inner, 0, -1), at(inner, 0, 1), at(RING, 0, 1), 1, 1, repeat=(1, 2))
        s.sheet("step", at(RING, low, 1), at(RING, low, -1), at(RING, 0, -1), at(RING, 0, 1), 2, 1, repeat=(2, 1))
        for near, far, pieces in rows:
            far += LAP
            s.sheet("ground", at(near, low, -1), at(near, low, 1), at(far, low, 1), at(far, low, -1), pieces, 1, repeat=(pieces, 1))
        if i % 4 == 0:                          # a gate with two warriors
            s.quad("warrior1", (-4.2, low, -wall + 0.6), (0, low, -wall + 0.6), (0, low + 9, -wall + 0.6), (-4.2, low + 9, -wall + 0.6))
            s.quad("warrior2", (0, low, -wall + 0.6), (4.2, low, -wall + 0.6), (4.2, low + 9, -wall + 0.6), (0, low + 9, -wall + 0.6))
            half = 1.7
            for near, far, _ in rows:
                s.sheet("carpet", (-half, low + 0.02, -near), (half, low + 0.02, -near), (half, low + 0.02, -far), (-half, low + 0.02, -far),
                        repeat=(1, max(1, round((far - near) / 5))))
        s.sheet("wall", at(wall, low - 0.3, -1), at(wall, low - 0.3, 1), at(wall, low + 10, 1), at(wall, low + 10, -1), 2, 1, repeat=(2, 1))
        s.sheet("glyphs", at(wall, low + 10, -1), at(wall, low + 10, 1), at(wall - 0.6, low + 12.5, 1), at(wall - 0.6, low + 12.5, -1), 2, 1,
                repeat=(2, 1))
        s.sheet("dome", at(wall - 0.6, low + 12.5 - LAP, -1), at(wall - 0.6, low + 12.5 - LAP, 1), at(21, low + 24, 1), at(21, low + 24, -1), 1, 1,
                repeat=(1, 1))

    s.around(sides, side)
    for i in range(8):
        shaft = "column1" if i % 2 else "column2"
        _column(s, 24.5, 45 * i + 22.5, low, [shaft, shaft], [2.6, 3.2, 2.5], [7.2, 7.2])
    for i in range(4):
        def bowl(s: Stage, _: int) -> None:
            z, foot, top = -22.55, 1.5, 2.35
            for (x0, z0), (x1, z1) in (((-0.75, -0.6), (-0.75, 0.6)), ((-0.75, 0.6), (0.75, 0.6)), ((0.75, 0.6), (0.75, -0.6))):
                s.quad("bowl", (x0 * 0.4, foot, z + z0), (x1 * 0.4, foot, z + z1 * 0.4), (x1, top, z + z1), (x0, top, z + z0))
        s.around(1, bowl, 90 * i + 67.5)
    for i in range(8):
        angle = 90 * (i // 2) + (13 if i % 2 else 77)
        s.prop("54stat.3do", {"54statft.mat": "statue", "*": "robe"}, _at(22.0, angle, low), angle, 2.0, game="mots")

    def light(p: np.ndarray, n: np.ndarray, skin: str) -> float:
        r = math.hypot(p[0], p[2])
        if skin == "glyphs":
            return 1.0
        if skin == "star":
            return 1.9
        if p[1] > -0.01 and r < 13.9:
            return 1.9 - 0.75 * (r / 13.0) ** 2
        if skin in ("statue", "robe"):
            return 0.35 + _lamp(p, n, (0, 10, 0), 1.7, 26)
        if skin == "bowl":
            return 1.6 if p[1] > 2 else 0.5
        if skin == "dome":
            return 0.9 if p[1] < 12 else 0.25
        near = 0.8 * max(0.0, 1 - abs(p[1] - 9.0) / 9.0)        # the glyphs shine on what is around them
        return 0.55 + _lamp(p, n, (0, 7, 0), 1.6, 28) + (near if skin in ("wall", "warrior1", "warrior2") else 0.0)

    s.light(light)


# ---- Canyon Oasis ------------------------------------------------------------------------------------------
def _oasis(s: Stage) -> None:
    water, pool, bank, low, deck = -0.61, 27.0, 30.0, 0.7, 12.0
    near = 18.9                                 # up to here a piece of the water is as large as one of the deck's
    s.tiles("deck", [(-deck, 0, deck), (deck, 0, deck), (deck, 0, -deck), (-deck, 0, -deck)], 2.4)

    def side(s: Stage, _: int) -> None:
        s.sheet("lamps", (-deck, 0, -deck), (deck, 0, -deck), (RING, 0, -RING), (-RING, 0, -RING), 10, 1, repeat=(5, 1))
        s.sheet("edge", (RING, water - LAP, -RING), (-RING, water - LAP, -RING), (-RING, 0, -RING), (RING, 0, -RING), 10, 1, repeat=(5, 1))
        a, b, c = pool / math.sqrt(2), _half(pool), near - 1.5       # it goes on under the near water
        s.tiles("far water", [(-c, water, -c), (c, water, -c), (a, water, -a), (b, water, -pool), (-b, water, -pool), (-a, water, -a)],
                9.45, (0.0, -c))

    s.around(4, side)
    for x0, x1, z0, z1 in ((-near, near, -near, -RING), (-near, near, RING, near), (-near, -RING, -RING, RING), (RING, near, -RING, RING)):
        s.tiles("water", [(x0, water, z1), (x1, water, z1), (x1, water, z0), (x0, water, z0)], 6.3, cut=2)

    def shore(s: Stage, _: int) -> None:
        def at(r: float, y: float, edge: int) -> tuple[float, float, float]:
            return (edge * _half(r), y, -r)

        s.sheet("bricks", at(pool - 0.25, water - 0.11, -1), at(pool - 0.25, water - 0.11, 1), at(bank, low, 1), at(bank, low, -1), 6, 1, repeat=(6, 1))
        s.sheet("ground", at(bank - LAP, low - 0.05, -1), at(bank - LAP, low - 0.05, 1), at(41, low + 1, 1), at(41, low + 1, -1), 3, 1, repeat=(3, 1))

    s.around(8, shore)

    tops = [9.5, 12, 13, 10, 7.5, 6.0, 7.0, 10.5, 12.5, 9.0, 6.5, 5.0, 5.5, 8.0, 11.0, 12.5, 9.0, 6.0, 5.5, 7.5, 11.0, 13.0, 11.5, 8.5]
    out = [37, 38.5, 36.5, 38, 39.5, 38, 36.5, 38.5, 37, 39, 40, 39, 39.5, 38, 36, 37.5, 39, 39.5, 38, 37, 39, 37.5, 36.5, 38]
    line = [(15.0 * i, r, top) for i, (r, top) in enumerate(zip(out, tops))]
    def ground(_: float, r: float) -> float:    # a little under it; the shore has eight sides
        return low - 0.1 + (r * math.cos(math.pi / 8) - bank) / (41 - bank)

    _cliff(s, "cliff", [*line, (360.0, *line[0][1:])], ground, 11.0, lean=2.0)

    edge = [(112, 37.7, 2.6), (124, 34.5, 3.6), (137, 32.5, 4.0), (150, 33.5, 3.8), (164, 32.0, 4.1), (178, 33.5, 3.9), (192, 35.0, 3.4), (206, 36.4, 2.4)]
    _cliff(s, "dark", edge, ground, 4.0, lean=0.4)

    # The gallery goes from rock to rock, along the back and then to the right.
    inner, outer, under, top = 21.6, 25.0, 5.6, 6.1
    left, right = (-33.0, -30.5), (30.2, 27.4)              # where its two edges meet the rock
    stops = [-30.24 + 5.76 * i for i in range(1, 10)]
    for a, b in zip([None, *stops], stops):
        (a0, a1) = left if a is None else (a, a)
        s.quad("deck", (a1, under, -outer), (b, under, -outer), (b, under, -inner), (a0, under, -inner))
        s.quad("lamps", (a0, under, -inner), (b, under, -inner), (b, top, -inner), (a0, top, -inner))
    s.quad("deck", (inner, under, -outer), (outer, under, -outer), (outer, under, -inner), (inner, under, -inner))
    stops = [-inner + 5.76 * i for i in range(9)]
    for a, b in zip(stops, [*stops[1:], None]):
        (b0, b1) = right if b is None else (b, b)
        s.quad("deck", (inner, under, a), (outer, under, a), (outer, under, b1), (inner, under, b0))
        s.quad("lamps", (inner, under, a), (inner, under, b0), (inner, top, b0), (inner, top, a))
    for x, z in [(x, -23.3) for x in (-24.5, -14.7, -4.9, 4.9, 14.7)] + [(23.3, z) for z in (-23.3, -13.5, -3.7, 6.1, 15.9, 25.7)]:
        off = max(abs(x), abs(z), (abs(x) + abs(z)) / math.sqrt(2))
        foot = max(water, float(np.interp(off - 1.2, (pool - 0.25, bank, 41), (water - 0.11, low, low + 1))) - 0.05)
        s.box("column", (x - 0.8, foot, z - 0.8), (x + 0.8, under, z + 0.8), rows=2)

    def light(p: np.ndarray, n: np.ndarray, skin: str) -> float:
        r = math.hypot(p[0], p[2])
        if skin == "lamps":
            return 1.5
        if skin == "deck":
            return 1.45 - 0.35 * (r / 17) ** 2 if p[1] < 1 else 0.75
        if skin in ("water", "far water"):
            return 1.25
        if skin == "edge":
            return 0.6
        if skin in ("cliff", "dark"):
            return _sun(n, 0.62, 0.95) * (0.8 + 0.2 * min(1.0, (p[1] - low) / 5))
        if skin == "ground":
            return 1.05 if r < 30 else 0.75 if p[1] < 2 else 0.95
        return _sun(n, 0.7, 0.75)

    s.light(light)


# ---- Battleground Jedi -------------------------------------------------------------------------------------
def _battleground(s: Stage) -> None:
    sides, low, wet, floor = 16, -0.9, -1.25, 11.9
    step = 360.0 / sides
    s.tiles("rock", _octagon(floor, sides=sides), floor / 2, cut=3)

    def rim(s: Stage, _: int) -> None:
        a, b, c = (_half(r, sides) for r in (floor - LAP, RING, 13.0))
        s.sheet("ledge", (-a, 0, LAP - floor), (a, 0, LAP - floor), (b, 0, -RING), (-b, 0, -RING), 2, 1, repeat=(1, 0.4))
        s.sheet("ledge", (c, low - 0.1, -13.0), (-c, low - 0.1, -13.0), (-b, 0, -RING), (b, 0, -RING), 2, 1, repeat=(1, 0.6), shift=(0, 0.4))

    s.around(sides, rim)

    # Around it the ground is a net of cells, and a stream runs through some of them.
    rings, heights = [12.9, 15.9, 20.5, 28.0, 41.0], (low, low, low + 0.2, low + 0.8, low + 1.8)
    stream = {(1, k) for k in range(3, 11)} | {(2, 3), (3, 3), (2, 10), (3, 10)}
    bends = (0.0, 0.8, -0.6, 0.9, -0.9, 0.3, -0.7, 0.8, 0.2, -0.9, 0.6, 0.7, -0.4, -0.8, 0.5, 0.9)

    def knot(i: int, k: int) -> tuple[float, float, float]:
        k %= sides
        by_water = any((a, b % sides) in stream for a in (i - 1, i) for b in (k, k + 1))
        bend = bends[(5 * i + k) % sides] if 0 < i < 4 else 0.0
        return _at(rings[i] / math.cos(math.radians(step / 2)) + bend, step * (k + 0.5) + 2 * bend, wet if by_water else heights[i])

    for i in range(4):
        for k in range(sides):                  # seen from the ring: near left, near right, far right, far left
            corners = knot(i, k), knot(i, k - 1), knot(i + 1, k - 1), knot(i + 1, k)
            skin = "stream" if (i, k) in stream else "rock" if i < 2 else "far rock"
            s.sheet(skin, *corners, 2, 1)

    def ground(angle: float, r: float) -> float:        # a little under it, and deeper where the stream comes out of the rock
        dry = all(abs((angle - step * k + 180) % 360 - 180) > step for i, k in stream if i == 3)
        return float(np.interp(r, rings, heights)) - 0.35 if dry else wet - 0.1

    tops = [12, 12, 12, 11, 8.5, 6.0, 7.5, 10.5, 12.0, 9.5, 6.5, 5.5, 6.0, 8.5, 11.5, 12.5, 10.0, 7.0, 6.0, 7.5, 10.5, 12.0, 12, 12]
    out = [39, 39, 38, 36, 37.5, 38, 36, 34.5, 35.5, 37, 38, 37, 38, 36.5, 34.5, 36, 37, 38, 37, 35.5, 34.5, 36, 38, 39]
    line = [(15.0 * i, r, top) for i, (r, top) in enumerate(zip(out, tops))]
    _cliff(s, "cliff", [*line, (360.0, *line[0][1:])], ground, 12.5, lean=2.5)
    for towers in ([(75, 37, 5.5), (81, 31.0, 8.4), (89, 28.5, 8.9), (98, 28.0, 8.0), (105, 30.5, 6.4), (112, 34.9, 5.0)],
                   [(250, 37, 5.0), (257, 31.0, 6.6), (265, 28.5, 7.0), (274, 28.0, 9.2), (282, 30.5, 8.8), (288, 35.2, 6.0)]):
        _cliff(s, "dark cliff", towers, ground, 9.5, lean=1.5)

    # The ship lies along the back and leans over. To the right it is torn off, and some of its ribs are left.
    keel = [(-32.6, -17.9), (-27.5, -24.0), (-19, -28), (-10, -30), (-1, -30.5), (8, -29.5), (16.5, -27), (23.5, -23)]
    high, over = (low - 0.2, 6.2, 11.5, 16.5), (0.0, 2.2, 3.3, 3.6)

    def hull(k: float, y: float) -> tuple[float, float, float]:
        i = min(int(k), len(keel) - 2)
        (x0, z0), (x1, z1) = keel[i], keel[i + 1]
        return (x0 + (x1 - x0) * (k - i), y, z0 + (z1 - z0) * (k - i) + float(np.interp(y, high, over)))

    foot = [ground(math.degrees(math.atan2(-x, -z)), math.hypot(x, z)) for x, z in keel]
    for k in range(len(keel) - 1):
        for y0, y1 in zip(high, high[1:]):
            s.quad("hull", hull(k, max(y0, foot[k])), hull(k + 1, max(y0, foot[k + 1])), hull(k + 1, y1), hull(k, y1))
    s.quad("hatch", *(tuple(np.add(hull(k, y), (0, 0, 0.06))) for k, y in ((3.2, foot[3]), (3.85, foot[3]), (3.85, 5.4), (3.2, 5.4))))
    for (x0, z0, t0), (x1, z1, t1) in zip(ribs := [(23.5, -23.0, 12.0), (27.0, -20.5, 8.0), (29.5, -17.5, 5.5), (30.8, -14.2, 1.5)], ribs[1:]):
        s.quad("ribs", (x0, ground(-90, math.hypot(x0, z0)), z0), (x1, ground(-90, math.hypot(x1, z1)), z1),
               (x1, t1, z1 + 0.35 * (t1 - low)), (x0, t0, z0 + 0.3 * (t0 - low)))
    for angle, r, wide, tall, slant in ((128, 23.5, 5.5, 4.2, 1.6), (152, 25.5, 4.0, 3.0, -1.2), (222, 24.0, 6.5, 5.0, -2.0), (318, 24.0, 5.0, 3.2, 1.4)):
        def plate(s: Stage, _: int) -> None:
            a, b = -wide / 2, wide / 2
            s.quad("hull", (a, ground(angle, r), -r), (b, ground(angle, r + 1), -r - 1.0), (b + slant, tall, -r - 2.5), (a + slant, tall * 0.75, -r - 1.2))
        s.around(1, plate, angle)

    def light(p: np.ndarray, n: np.ndarray, skin: str) -> float:
        r = math.hypot(p[0], p[2])
        if r < 13.5 and p[1] > -0.5:
            return 1.45 - 0.4 * (r / 12.6) ** 2 if skin == "rock" else 1.6
        if skin == "stream":
            return 1.35
        if skin in ("rock", "far rock"):
            return 0.95 if r < 30 else 0.75
        if skin in ("hull", "hatch"):
            return _sun(n, 1.0, 0.8) * (0.8 + 0.2 * min(1.0, (p[1] - low) / 6))
        if skin == "ribs":
            return 1.1
        return _sun(n, 0.85, 0.85) * (0.8 + 0.2 * min(1.0, (p[1] - low) / 5))

    s.light(light)


# ---- the landing pad ---------------------------------------------------------------------------------------
PLATE = 8.9                                     # metres from the middle of the pad to its raised edge
LIT = 10.95                                     # to the lights in that edge
PAD_SIDES = 24


def _on_pad(t: np.ndarray, x: np.ndarray, back: np.ndarray) -> np.ndarray:
    """Jedi Knight's landing pad at places in metres. Its texture is a quarter with the middle at the upper right."""
    column, row = 127 - np.abs(x) * 126 / RING, np.abs(back) * 126 / RING
    column, row = np.clip(column, 0, 126.999), np.clip(row, 0, 126.999)
    c, r = column.astype(int), row.astype(int)
    fc, fr = (column - c)[..., None], (row - r)[..., None]
    c1, r1 = np.minimum(c + 1, 127), np.minimum(r + 1, 127)
    full = t[..., :3].astype(float)
    return (full[r, c] * (1 - fc) + full[r, c1] * fc) * (1 - fr) + (full[r1, c] * (1 - fc) + full[r1, c1] * fc) * fr


def _smooth(x: np.ndarray, low: float, high: float) -> np.ndarray:
    s = np.clip((x - low) / (high - low), 0, 1)
    return s * s * (3 - 2 * s)


def _solid(color: np.ndarray) -> np.ndarray:
    return np.dstack([np.clip(np.rint(color), 0, 255), np.full(color.shape[:2], 255)]).astype(np.uint8)


def _plate(t: np.ndarray, size: int = 512) -> np.ndarray:
    """A quarter of the pad's plate, the middle at the lower right. The original has ten texels for a metre, so its lines
    are drawn anew, and its own metal lies on it a second time, four times as fine."""
    i, j = np.mgrid[0:size, 0:size]
    x, back = (1 - (j + 0.5) / size) * PLATE, (1 - (i + 0.5) / size) * PLATE
    r = np.hypot(x, back)
    metal = t[10:46, 66:104, :3].astype(float)              # a piece without lines
    grey = np.asarray(Image.fromarray((metal.mean(2) * 2).clip(0, 255).astype(np.uint8)).resize((96, 91), Image.Resampling.BICUBIC), float)
    fine = np.pad(grey / grey.mean(), ((0, 91), (0, 96)), mode="symmetric")
    fine = fine[i % 182, j % 192]
    even = np.median(metal.reshape(-1, 3), axis=0)
    old = np.maximum(_smooth(r, 7.7, 8.1), np.maximum(1 - _smooth(np.minimum(x, back), 0.6, 1.0), 1 - _smooth(r, 2.3, 2.8)))[..., None]
    color = (_on_pad(t, x, back) * (1 - old) + even * old) * (0.45 + 0.55 * fine)[..., None]
    seam = np.zeros(r.shape)
    for ring in (4.9, 8.75):
        seam = np.maximum(seam, 1 - _smooth(np.abs(r - ring), 0.015, 0.05))
    for spoke in (22.5, 45.0, 67.5):
        away = np.abs(x * math.cos(math.radians(spoke)) - back * math.sin(math.radians(spoke)))
        seam = np.maximum(seam, (1 - _smooth(away, 0.015, 0.045)) * (r > (4.9 if spoke != 45 else 2.15)))
    color *= (1 - 0.55 * seam)[..., None]
    arms = (1 - _smooth(np.minimum(x, back), 0.40, 0.44)) * _smooth(r, 2.08, 2.12) * (1 - _smooth(r, 7.55, 7.6))
    lines = np.maximum(arms, np.maximum(_smooth(r, 1.55, 1.59) * (1 - _smooth(r, 2.08, 2.12)),
                                        _smooth(r, 7.93, 7.96) * (1 - _smooth(r, 8.22, 8.25))))
    worn = np.clip(0.75 + 0.5 * (fine - 1), 0.45, 0.95)
    paint = np.array((168.0, 168.0, 172.0))
    return _solid(color * (1 - (lines * worn)[..., None]) + paint * (lines * worn)[..., None])


def _edge(t: np.ndarray, size: int = 512) -> np.ndarray:
    """One of the 24 pieces of the pad's edge with its light, as it is from above: outside is up."""
    half = _half(RING, PAD_SIDES)
    i, j = np.mgrid[0:size, 0:size]
    x, back = ((j + 0.5) / size * 2 - 1) * half, RING - (i + 0.5) / size * (RING - PLATE)
    r, angle = np.hypot(x, back), np.arctan2(x, back)
    steps = np.linspace(PLATE - 0.2, RING, 120)             # what the original has at each distance, without its lights
    turns = np.radians(np.linspace(4, 86, 160))
    around = _on_pad(t, steps[:, None] * np.sin(turns), steps[:, None] * np.cos(turns))
    profile = np.percentile(around, 38, axis=1)
    beside = (steps < LIT - 0.75) | (steps > LIT + 0.6)
    color = np.dstack([np.interp(r, steps[beside], profile[beside, c]) for c in range(3)]) * 1.15
    grain = t[90:122, 0:32, :3].astype(float).mean(2)
    grain = np.asarray(Image.fromarray((grain * 3).clip(0, 255).astype(np.uint8)).resize((256, 256), Image.Resampling.BICUBIC), float)
    color *= (0.75 + 0.25 * grain[i % 256, j % 256] / grain.mean())[..., None]
    border = np.abs(np.abs(x) - back * math.tan(math.pi / PAD_SIDES))
    color *= (1 - 0.6 * (1 - _smooth(border, 0.02, 0.06)))[..., None]
    for place, wide in ((9.62, 0.05), (12.05, 0.05)):       # two rounded lips
        color *= (1 + 0.55 * np.exp(-((r - place) / wide) ** 2) - 0.45 * np.exp(-((r - place + 0.12) / wide) ** 2))[..., None]
    slot = _smooth(r, 9.08, 9.12) * (1 - _smooth(r, 9.40, 9.44)) * (1 - _smooth(np.abs(x), 0.82, 0.86))
    color *= (1 - 0.92 * slot)[..., None]
    reach = 0.068                                           # half the light's length as an angle
    on = np.clip(angle, -reach, reach)
    away = np.hypot(x - LIT * np.sin(on), back - LIT * np.cos(on))
    color += (np.exp(-(away / 0.62) ** 2) * 95)[..., None] * np.array((1.0, 0.92, 0.55))
    rim, core = 1 - _smooth(away, 0.36, 0.39), 1 - _smooth(away, 0.21, 0.26)
    color = color * (1 - rim[..., None]) + np.array((255.0, 226.0, 20.0)) * rim[..., None]
    return _solid(color * (1 - core[..., None]) + np.array((255.0, 255.0, 236.0)) * core[..., None])


def _pad(s: Stage) -> None:
    """landpad.3do, brought to the size of a ring."""
    step = 360.0 / PAD_SIDES
    a, b, low = (_half(r, PAD_SIDES) for r in (PLATE, RING, RING - 0.5))

    def quarter(s: Stage, _: int) -> None:
        r = (PLATE + LAP) / math.cos(math.radians(step / 2))
        line = [(PLATE + LAP, 0.0), *((r, step * (k + 0.5)) for k in range(PAD_SIDES // 4)), (PLATE + LAP, 90.0)]
        s.tiles("plate", [(0.0, 0.0, 0.0), *(_at(*p) for p in line)], PLATE + LAP, cut=4)

    def side(s: Stage, i: int) -> None:
        middle = (PLATE + RING) / 2
        c = _half(middle, PAD_SIDES)

        def uv(x: float, z: float) -> tuple[float, float]:
            return ((x / b + 1) / 2, (RING - z) / (RING - PLATE))

        for w0, z0, w1, z1 in ((a, PLATE, c, middle), (c, middle, b, RING)):
            s.quad("edge", (-w0, 0, -z0), (w0, 0, -z0), (w1, 0, -z1), (-w1, 0, -z1), [uv(-w0, z0), uv(w0, z0), uv(w1, z1), uv(-w1, z1)])
        s.sheet("hull", (low, -2.7, 0.5 - RING), (-low, -2.7, 0.5 - RING), (-b, 0, -RING), (b, 0, -RING), repeat=(0.5, 1), shift=(0.5 * (i % 2), 0))

    s.around(4, quarter)
    s.around(PAD_SIDES, side)


def _pad_light(p: np.ndarray, skin: str) -> float | None:
    if skin == "plate":
        return 1.75 - 0.45 * (math.hypot(p[0], p[2]) / RING) ** 2
    return (1.3 if p[1] > -1 else 0.55) if skin == "hull" else None


def _catwalk(s: Stage, half: float, end: float, pieces: int, repeat: float) -> None:
    """From the pad to the back, a little lower than its edge."""
    y, start = -0.12, RING - 0.15
    s.sheet("catwalk", (-half, y, -start), (half, y, -start), (half, y, -end), (-half, y, -end), 1, pieces, repeat=(1, repeat))
    for x, z0, z1 in ((-half, end, start), (half, start, end)):
        for k in range(pieces):
            z2, z3 = (z0 + (z1 - z0) * q / pieces for q in (k, k + 1))
            s.quad("beam", (x, y - 0.35, -z2), (x, y - 0.35, -z3), (x, y, -z3), (x, y, -z2))


# ---- Jedi's High School ------------------------------------------------------------------------------------
# After the landing pad and the entrance of PeD_HeAd's level of 1999, which players knew as JHS. Nothing of the level is
# used: the pad, the catwalk and the walls are Jedi Knight's own textures, and the grass is that of the Katarns' farm.
def _lines(t: np.ndarray) -> np.ndarray:
    """The wall lies on its side in Jedi Knight's texture. From this far its lines of light have to be wider."""
    t = np.rot90(t).copy()
    wide = np.max([np.roll(t, k, axis=0) for k in range(-3, 4)], axis=0)
    lamps = wide[..., :3].min(2) > 150
    t[lamps] = wide[lamps]
    return np.tile(t, (1, 4, 1))


def _lawn(t: np.ndarray) -> np.ndarray:
    """The farm's grass without the bare earth between."""
    light = t[..., :3].astype(float).max(2)
    light = light / light.mean()
    return _solid(np.dstack([34 * light, 86 * light, 24 * light]))


def _haze(t: np.ndarray) -> np.ndarray:
    return np.percentile(t[..., :3].reshape(-1, 3), 90, axis=0)     # as arena.backdrop has it


def _mist(t: np.ndarray) -> np.ndarray:
    """What is around the pad below the horizon: the sky goes on, out of its haze into the dark."""
    down = (np.arange(256) + 0.5)[:, None, None] / 256
    clouds = t[np.arange(256) * 2 % len(t)][:, np.arange(256) % t.shape[1], :3].astype(float)
    share = np.clip(1 - down / 0.42, 0, 1) ** 1.2
    return _solid((clouds * (1 - share) + _haze(t) * share) * (1 - 0.62 * down))


def _school(s: Stage) -> None:
    shore, wall, front, corner, back = 20.4, 26.4, 27.3, 31.0, 44.0         # how far off things are, towards the school
    top, deep = 27.0, -34.0
    _pad(s)
    _catwalk(s, 1.4, shore + LAP, 3, 3)
    s.sheet("studs", (-15, 0, -shore), (15, 0, -shore), (15, 0, -wall - LAP), (-15, 0, -wall - LAP), 6, 1, repeat=(6, 1.25))
    s.sheet("front", (-15, -1.9, -shore), (15, -1.9, -shore), (15, 0, -shore), (-15, 0, -shore), 3, 1, repeat=(3, 1))
    for x, z0, z1 in ((-15, wall, shore), (15, shore, wall)):
        s.quad("front", (x, -1.9, -z0), (x, -1.9, -z1), (x, 0, -z1), (x, 0, -z0), ((0, 1), (0.6, 1), (0.6, 0), (0, 0)))

    # The town goes down below the lawn, its windows lit.
    s.sheet("windows", (-36, deep, -wall), (36, deep, -wall), (36, 0, -wall), (-36, 0, -wall), repeat=(8, 3.5), shift=(0, 0.5))

    # The lawn rises a little, so that something of it can be seen from the pad.
    def ground(z: float) -> float:
        return 0.15 + (z - front) / (back - front) * 1.65

    path, inside, outside = 4.0, 22.0, 30.0
    for x0, x1 in ((-outside, -path), (path, outside)):
        s.sheet("grey", (x0, -LAP, -wall), (x1, -LAP, -wall), (x1, 0.8, -wall), (x0, 0.8, -wall), 5, 1, repeat=(5, 0.16))
        s.sheet("grey", (x0, 0.8, -wall), (x1, 0.8, -wall), (x1, 0.8, -front), (x0, 0.8, -front), 5, 1, repeat=(5, 0.16))
    for x, z0, z1 in ((-path, front, wall), (path, wall, front)):
        s.quad("grey", (x, -LAP, -z1), (x, -LAP, -z0), (x, 0.8, -z0), (x, 0.8, -z1), ((0, 0.16), (0.16, 0.16), (0.16, 0), (0, 0)))
    s.sheet("path", (-path, 0, -wall), (path, 0, -wall), (path, ground(corner), -corner), (-path, ground(corner), -corner), 2, 1, repeat=(2, 1))
    s.sheet("path", (-path, ground(corner), -corner), (path, ground(corner), -corner), (path, ground(back), -back), (-path, ground(back), -back), 2, 3,
            repeat=(2, 3))
    for x0, x1, pieces in ((-outside, -path, 5), (path, outside, 5)):
        s.sheet("grass", (x0, ground(front), -front), (x1, ground(front), -front), (x1, ground(corner), -corner), (x0, ground(corner), -corner),
                pieces, 1, repeat=(pieces, 0.75))
    for x0, x1, pieces in ((-inside, -path, 4), (path, inside, 4)):
        s.sheet("grass", (x0, ground(corner), -corner), (x1, ground(corner), -corner), (x1, ground(back), -back), (x0, ground(back), -back),
                pieces, 1, repeat=(pieces, 3), shift=(0, 0.75))

    # The school around it: tall walls with lines of light, and in the middle the doors under their green arch.
    base = 1.6
    s.sheet("school", (-inside, base, -back), (inside, base, -back), (inside, top, -back), (-inside, top, -back),
            repeat=(44 / 9.6, (top - base) / 4.8), shift=(0.5 - 22 / 9.6 % 1, 0))
    for x, z0, z1 in ((-inside, corner, back), (inside, back, corner)):
        s.sheet("school", (x, 0.3, -z0), (x, 0.3, -z1), (x, top, -z1), (x, top, -z0), repeat=(13 / 9.6, (top - 0.3) / 4.8), shift=(0, -1.3 / 4.8))
    for x0, x1 in ((-outside, -inside), (inside, outside)):
        foot = ground(corner) - 0.05
        s.sheet("grey", (x0, foot, -corner), (x1, foot, -corner), (x1, top, -corner), (x0, top, -corner), 1, 3, repeat=(1, 3))
    for x, z0, z1 in ((-outside, wall, corner), (outside, corner, wall)):
        s.sheet("concrete", (x, -LAP, -z0), (x, -LAP, -z1), (x, top, -z1), (x, top, -z0), 1, 3, repeat=(0.5, 3))
    for x0, x1 in ((-36, -outside), (outside, 36)):
        s.sheet("concrete", (x0, -LAP, -wall), (x1, -LAP, -wall), (x1, top, -wall), (x0, top, -wall), 1, 3, repeat=(0.7, 3))
    for x, z0, z1 in ((-36, 16.5, wall), (36, wall, 16.5)):
        s.sheet("tower", (x, deep, -z0), (x, deep, -z1), (x, top, -z1), (x, top, -z0), 1, 6, repeat=(1, 6))
    z, foot = -back + 0.3, ground(back) - LAP
    s.quad("doors", (-3.9, foot, z), (3.9, foot, z), (3.9, 7.8, z), (-3.9, 7.8, z))
    s.quad("door", (-0.95, foot, z + 0.1), (0.95, foot, z + 0.1), (0.95, foot + 1.95, z + 0.1), (-0.95, foot + 1.95, z + 0.1))
    for x0, x1 in ((-5.0, -3.9), (3.9, 5.0)):
        for y0, y1 in ((foot, 5.5), (5.5, 9.3)):
            s.quad("arch", (x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))
    for x0, x1 in ((-3.9, 0.0), (0.0, 3.9)):
        s.quad("arch", (x0, 7.8, z), (x1, 7.8, z), (x1, 9.3, z), (x0, 9.3, z), ((0, 0), (0, 1), (1, 1), (1, 0)))

    # On all other sides there is nothing but the sky, above and below.
    first, last, pieces = 58.0, 302.0, 16
    for k in range(pieces):
        a0, a1 = (first + (last - first) * q / pieces for q in (k, k + 1))
        u0, u1 = 1 - (k % 4 + 1) / 4, 1 - (k % 4) / 4       # the angle grows to the left
        for y0, y1, v0, v1 in ((-9.0, 2.0, 0.31, 0.01), (deep, -9.0, 0.99, 0.31)):
            s.quad("mist", _at(46.0, a1, y0), _at(46.0, a0, y0), _at(46.0, a0, y1), _at(46.0, a1, y1), ((u0, v0), (u1, v0), (u1, v1), (u0, v1)))

    def light(p: np.ndarray, n: np.ndarray, skin: str) -> float:
        if (own := _pad_light(p, skin)) is not None:
            return own
        if skin in ("grass", "path"):
            return 1.15 + _lamp(p, n, (0, 6, 5 - back), 0.6, 9)
        if skin == "school":
            return 1.7 if abs(n[2]) > 0.5 else 1.35
        if skin == "tower":
            return 0.9 * max(0.35, 1 + min(0.0, p[1]) / 45)
        return 1.2 if skin in ("studs", "catwalk") else 1.0

    s.light(light)


# ---- the tower in the Valley -------------------------------------------------------------------------------
# The landing pad where Maw waits, the multiplayer's Valley of the Jedi Tower.
def _tower(s: Stage) -> None:
    deep, foot, roof, middle = -18.75, 28.9, 12.5, 46.0
    _pad(s)
    _catwalk(s, 1.4, foot + LAP, 6, 3)

    def wall(k: float, y: float, out: float = 0.0) -> tuple[float, float, float]:
        """The tower's wall at a corner's number, from left to right as seen from the pad. It gets wider below."""
        r = (16.0 + 4.0 * (roof - y) / 46.5 + out) / math.cos(math.radians(11.25))
        angle = math.radians(22.5 * (k - 3.5))
        return (r * math.sin(angle), y, r * math.cos(angle) - middle)

    rows = 4
    for i in range(rows):
        y0, y1 = (deep + (roof - deep) * q / rows for q in (i, i + 1))
        for k in range(7):
            s.quad("wall", wall(k, y0), wall(k + 1, y0), wall(k + 1, y1), wall(k, y1))
        for k in (2, 5):                                    # two girders on its edges
            s.quad("girder", wall(k - 0.17, y0, 0.5), wall(k + 0.17, y0, 0.5), wall(k + 0.17, y1, 0.5), wall(k - 0.17, y1, 0.5))
    y0, y1 = -0.2, 3.8
    s.quad("door", *((x, y, wall(3.5, y)[2] - 0.15) for x, y in ((-2, y0), (2, y0), (2, y1), (-2, y1))))

    # The cargo ship lies across the other side: its bow is to the right as seen from the pad, its engines to the left.
    #         x, z, its keel, the gap with the machines from and to, its top
    ship = [(-43.0, 5.0, 2.0, 5.0, 5.0, 8.0), (-37.0, 14.0, -4.5, 5.2, 5.2, 14.5), (-27.0, 21.0, -10.0, 5.4, 8.6, 21.0),
            (-10.0, 25.0, -13.0, 5.4, 11.0, 27.0), (8.0, 25.5, -13.0, 5.4, 11.0, 27.0), (24.0, 23.0, -12.0, 5.4, 11.0, 25.0),
            (34.0, 17.5, -9.0, 5.4, 11.0, 21.0), (41.0, 9.0, -5.0, 5.4, 9.0, 16.5)]

    def hull(k: int, line: int, out: float = 0.0) -> tuple[float, float, float]:
        x, z = ship[k][:2]
        return (x * (1 + out / 40), ship[k][line], z * (1 + out / 40))

    for k in range(len(ship) - 1):                          # seen from the pad the next one is to the left
        skin = "machines" if k == len(ship) - 2 else "ship"
        s.sheet(skin, hull(k + 1, 2, 0.4), hull(k, 2, 0.4), hull(k, 3), hull(k + 1, 3), 1, 1, repeat=(1, 1.6 if skin == "ship" else 2), shift=(k % 2 * 0.5, 0))
        gap = [1.6 if ship[q][3] < ship[q][4] else 0.0 for q in (k + 1, k)]
        if any(gap):
            s.quad("machines", hull(k + 1, 3, gap[0]), hull(k, 3, gap[1]), hull(k, 4, gap[1]), hull(k + 1, 4, gap[0]))
            s.quad("shadow", hull(k + 1, 4, gap[0]), hull(k, 4, gap[1]), hull(k, 4, -1.4 if gap[1] else 0), hull(k + 1, 4, -1.4 if gap[0] else 0))
        s.sheet(skin, *(hull(q, line, out if gap[i] else 0) for i, q, line, out in ((0, k + 1, 4, -1.4), (1, k, 4, -1.4), (1, k, 5, 2.5), (0, k + 1, 5, 2.5))),
                1, 1, repeat=(1, 1.4 if skin == "ship" else 1), shift=(0, 0.3 if skin == "ship" else 0))

    # The canyon. Its rim is broken off in steps: (angle, metres from the middle, height), a new list where it jumps.
    rim = [[(-14, 46, 27), (0, 47, 27), (13, 46, 27)], [(13, 46, 11), (22, 45, 9.5)], [(22, 45, 19), (31, 44, 21)], [(31, 44, 8), (40, 43, 7), (47, 43.5, 8)],
           [(47, 43.5, 23), (56, 42, 24)], [(56, 42, 10), (68, 43, 8.5)], [(68, 43, 15), (76, 42, 16)], [(76, 42, 7), (88, 43, 6), (98, 44, 7.5)],
           [(98, 44, 17), (108, 45, 16)], [(108, 45, 9), (124, 45, 9)], [(236, 45, 12), (250, 45, 11)], [(250, 45, 18), (262, 44, 20)],
           [(262, 44, 9.5), (273, 43, 8), (284, 42, 9)], [(284, 42, 27), (298, 42, 27), (310, 43, 27)], [(310, 43, 10), (322, 44, 8.5)],
           [(322, 44, 22), (333, 45, 20)], [(333, 45, 12), (346, 46, 11)]]
    ends = {(line[k][0], line[k][2]) for line in rim for k in (0, -1)}
    for line in rim:                                        # the lower of two neighbors goes on a little behind the other
        line = [(a + (0.5 if k else -0.5) * any(a1 == a and top1 > top for a1, top1 in ends), r, top) if k in (0, len(line) - 1) else (a, r, top)
                for k, (a, r, top) in enumerate(line)]
        _cliff(s, "cliff", line, deep, 11.5)
    for a, r, top in ((62, 37.5, 27), (279, 37, 27)):       # and two pillars in front of it
        _cliff(s, "pillar", [(a - 6, r + 5, top), (a - 2.5, r, top), (a + 2.5, r, top), (a + 6, r + 5, top)], deep, 11.5)

    def light(p: np.ndarray, n: np.ndarray, skin: str) -> float:
        if (own := _pad_light(p, skin)) is not None:
            return own
        down = max(0.1, 1 + min(0.0, p[1]) / 21)            # it gets dark in the canyon
        if skin in ("wall", "girder"):
            return _sun(n, 1.35, 1.0) * down
        if skin in ("cliff", "pillar"):
            return _sun(n, 1.6, 1.5) * down
        if skin == "ship":
            return _sun(n, 1.5, 0.7) * down
        return {"catwalk": 1.4, "machines": 1.9, "shadow": 0.35}.get(skin, 1.0)

    s.light(light)


ARENAS: dict[str, Design] = {
    "valley": Design(
        "VALLEY OF THE JEDI", "jkdf2", "20val",
        {
            "slab": Skin("21fslab1.mat"),
            "seal": Skin("00cglyf1.mat"),
            "border": Skin("00wtempl.mat"),
            "step": Skin("21wston1.mat"),
            "ground": Skin("20fstfl1.mat"),
            "tablets": Skin("21wglyf3.mat", (128, 64)),
            "frieze": Skin("20wjedi.mat", (64, 64)),
            "pillar": Skin("20wpilw5.mat", (32, 64)),
            "face3": Skin("bust3_f.mat", (128, 128), repeats=False), "head3": Skin("bust3_s.mat", (64, 64), repeats=False),
            "face2": Skin("bust2_f.mat", (128, 128), repeats=False), "head2": Skin("bust2_s.mat", (64, 64), repeats=False),
            "face5": Skin("bust5_f.mat", (128, 128), repeats=False), "head5": Skin("bust5_s.mat", (64, 64), repeats=False),
            "face4": Skin("bust4_f2.mat", (128, 128), repeats=False), "head4": Skin("bust4_s.mat", (64, 64), repeats=False),
            "shaft": Skin("shaft", (32, 64), made=_shaft, clear=1, glows=False, repeats=False),
            "statue": Skin("statfrnt.mat", (64, 128), repeats=False), "robe": Skin("statback.mat", (32, 64), repeats=False),
        },
        _valley, behind=(16, 8, 6), scenery=("frieze", "tablets", "pillar", "ground"), ring=(8650, 1, -640),
        rounds=("00rumbleamb03.wav:50",), others=("19stonedoor01.wav:60", "21forceabsorb1.wav:45"), every=600),
    "temple": Design(
        "DROMUND KAAS TEMPLE", "mots", "54sith",
        {
            "star": Skin("54elev1.mat", repeats=False),
            "floor": Skin("54fswirl.mat"),
            "rim": Skin("54wbord2.mat", (32, 32)),
            "step": Skin("54pilar1.mat", (64, 32)),
            "ground": Skin("54wpill1.mat"),
            "carpet": Skin("54frug1.mat", over=1),
            "warrior1": Skin("54door1a.mat", (64, 128), repeats=False), "warrior2": Skin("54door1b.mat", (64, 128), repeats=False),
            "wall": Skin("54whall1.mat", (64, 128)),
            "glyphs": Skin("54wlite1.mat", (64, 32), tint=(0.60, 0.52, 0.72), glows=True),
            "dome": Skin("54cdome1.mat"),
            "bowl": Skin("54wbord2.mat", (32, 16), crop=(0, 0, 1, 0.5)),
            "column1": Skin("54clm1.mat", (64, 128), repeats=False), "column2": Skin("54clm2.mat", (64, 128), repeats=False),
            "statue": Skin("54statft.mat", (64, 128), repeats=False), "robe": Skin("54statbk.mat", (32, 64), repeats=False),
        },
        _temple, behind=(14, 10, 16), scenery=("dome", "glyphs", "wall", "warrior1", "warrior2", "ground", "carpet"), ring=(8448, 1, -640), place=THRONE,
        fires=tuple((FLAME, _at(22.6, a, 2.6)) for a in (67.5, 157.5, 247.5, 337.5)),
        rounds=("sithtmplloop.wav:60",),
        others=("templdrip1.wav:60", "templdrip2.wav:60", "templghost2.wav:60", "templghost3.wav:60", "templwind.wav:70", "thunder1.wav:70",
                "thunder2.wav:60"), every=240),
    "oasis": Design(
        "CANYON OASIS", "jkdf2", "15maw",
        {
            "deck": Skin("00fdeck1.mat", (128, 128)),
            "lamps": Skin("00light1.mat", (64, 16), glows=True, edit=lambda t: np.tile(t[:32], (1, 8, 1))),
            "edge": Skin("00fdeck1.mat", (64, 16), crop=(0, 0, 1, 0.25)),
            "water": Skin("00twater2.mat", (128, 128), edit=lambda t: np.tile(t, (2, 2, 1))),
            "far water": Skin("00twater2.mat", (128, 128), edit=lambda t: np.tile(t, (3, 3, 1))),
            "bricks": Skin("00wglyf2.mat", (128, 128)),
            "column": Skin("00wglyf1.mat", (64, 128), crop=(0.25, 0, 0.75, 1)),
            "ground": Skin("14frock1.mat", (128, 128)),
            "cliff": Skin("14clif2a.mat", (128, 128)),
            "dark": Skin("14clif2b.mat", (128, 64), crop=(0, 0, 1, 0.5)),
        },
        _oasis, behind=(24, 24, 32), scenery=("ground", "cliff", "dark", "bricks", "far water", "water"), sky=Sky("13cnsky2.mat", haze=0.4, below=(44, 34, 30)), ring=(8448, 0, -256), place=CARBON,
        rounds=("00wind02.wav:60", "00river02.wav:40")),
    "battleground": Design(
        "BATTLEGROUND JEDI", "jkdf2", "17sarris",
        {
            "rock": Skin("14frock2.mat", (128, 128)),
            "far rock": Skin("14frock2.mat", (128, 128), edit=lambda t: np.tile(t, (2, 2, 1))),
            "ledge": Skin("15cliff3.mat", (128, 32), crop=(0, 0, 1, 0.5)),
            "stream": Skin("13fwater.mat", (128, 128)),
            "cliff": Skin("15cliff3.mat", (128, 64)),
            "dark cliff": Skin("15cliff2.mat", (64, 64), crop=(0, 0, 0.5, 1)),
            "hull": Skin("00whull1.mat", (128, 128)),
            "ribs": Skin("00wract1.mat", (32, 64)),
            "hatch": Skin("00whangr.mat", (64, 64), over=1, repeats=False),
        },
        _battleground, behind=(44, 26, 20), scenery=("far rock", "stream", "cliff", "dark cliff", "ribs", "hull", "hatch"), sky=Sky("13cnsky2.mat", haze=0.4, below=(60, 36, 28)), ring=(8448, 1, -380), place=TUSKEN,
        fires=((FLAME, (25.0, 0.3, -21.0)), (FLAME, _at(22.8, 131, 0.2)), (FLAME, _at(23.2, 219, 0.3)), (FLAME, _at(23.2, 314, 0.1))),
        rounds=("00wind03.wav:60", "00river01.wav:40"),
        others=("16metalcreak01.wav:55", "16metalcreak02.wav:55", "16metalcreak05.wav:55", "16metalgroan01.wav:60", "16metalgroan03.wav:60",
                "16metalgroan04.wav:60"), every=420),
    "tower": Design(
        "VALLEY OF THE JEDI TOWER", "jkdf2", "15maw",
        {
            "plate": Skin("landpad.mat", (128, 128), edit=_plate, repeats=False),
            "edge": Skin("landpad.mat", (128, 128), edit=_edge, repeats=False, glows=True),
            "hull": Skin("00engine.mat", (128, 32)),
            "catwalk": Skin("15c4x25.mat", (64, 128), repeats=False),
            "beam": Skin("15c4x25.mat", (32, 16), crop=(0.1, 0.05, 0.9, 0.12)),
            "wall": Skin("15wcone2.mat", (128, 128), edit=lambda t: np.tile(t, (2, 4, 1))),
            "girder": Skin("15wcone1.mat", (32, 128), edit=lambda t: np.tile(t, (2, 1, 1)), over=1),
            "door": Skin("d4x4.mat", (64, 64), over=1, repeats=False),
            "ship": Skin("00whull1.mat", (128, 128)),
            "machines": Skin("car1.mat", (128, 64), crop=(0, 0.5, 1, 1)),
            "shadow": Skin("car1.mat", (32, 32), crop=(0, 0, 0.5, 0.5)),
            "cliff": Skin("15cliff2.mat", (128, 128), edit=lambda t: np.tile(t, (4, 2, 1))),
            "pillar": Skin("15cliff2.mat", (32, 128), crop=(0, 0, 0.5, 1), edit=lambda t: np.tile(t, (4, 1, 1))),
        },
        _tower, behind=(6, 4, 3), scenery=("cliff", "pillar", "shadow", "machines", "ship", "wall", "girder", "door"),
        sky=Sky("13cnsky2.mat", haze=0.4, below=(6, 4, 3)), ring=(8448, 1, -8192), place=CARBON,
        rounds=("00wind02.wav:60", "00rumbleamb01.wav:45"),
        others=("16metalcreak01.wav:45", "16metalcreak05.wav:45", "16metalgroan03.wav:45", "00exhaustamb01.wav:45"), every=600),
    "school": Design(
        "JEDI HIGH SCHOOL", "jkdf2", "01narsh",
        {
            "plate": Skin("landpad.mat", (128, 128), edit=_plate, repeats=False),
            "edge": Skin("landpad.mat", (128, 128), edit=_edge, repeats=False, glows=True),
            "hull": Skin("00engine.mat", (128, 32)),
            "catwalk": Skin("walttred.mat"),
            "beam": Skin("walttred.mat", (64, 16), crop=(0, 0, 1, 0.12)),
            "studs": Skin("00fstud1.mat", edit=lambda t: np.tile(t, (4, 4, 1))),
            "front": Skin("00wract3.mat", (128, 32), edit=lambda t: np.tile(np.rot90(t)[8:100], (1, 4, 1))),
            "school": Skin("00wract3.mat", (128, 64), edit=_lines),
            "windows": Skin("00wcity1.mat", (128, 128), edit=lambda t: np.tile(t, (2, 4, 1)), glows=True),
            "grey": Skin("00_grey8.mat", (64, 64), edit=lambda t: np.tile(t, (4, 4, 1))),
            "concrete": Skin("09floor2.mat", (64, 64), edit=lambda t: np.tile(t, (3, 3, 1))),
            "tower": Skin("09wtech3.mat", (64, 64), edit=lambda t: np.tile(t, (3, 3, 1))),
            "grass": Skin("03fgrs02.mat", (64, 64), palette="03house", edit=_lawn),
            "path": Skin("05fcon3c.mat"),
            "doors": Skin("00wbig1.mat", (128, 64), edit=lambda t: np.tile(t, (2, 7, 1))[:320, 16:432], repeats=False),
            "door": Skin("d3x3_2.mat", (32, 32), over=1, repeats=False),
            "arch": Skin("00light5.mat", (32, 64), glows=True, edit=lambda t: np.tile(t, (2, 3, 1)), repeats=False),
            "mist": Skin("13cnsky2.mat", (128, 128), edit=_mist, glows=True),
        },
        _school, behind=(56, 58, 72),
        scenery=("mist", "windows", "tower", "concrete", "school", "doors", "arch", "door", "path", "grass", "grey", "studs", "front"),
        sky=Sky("13cnsky2.mat", haze=1.75, below=(70, 72, 88)), ring=(8448, 1, -8192), place=CARBON,
        rounds=("00wind03.wav:60", "00techamb03.wav:35"),
        others=("01shipflyby01.wav:45", "01shipflyby02.wav:45", "01shipflyby03.wav:45", "01shipflyby04.wav:45", "tieenginewhine01.wav:35"), every=700),
}


def available(has_jkdf2: bool, has_mots: bool) -> list[str]:
    """The arenas whose game is there."""
    return [name for name, design in ARENAS.items() if (has_jkdf2 if design.game == "jkdf2" else has_mots)]


def build(assets: SithAssets, name: str) -> BuiltArena:
    design = ARENAS[name]
    for name_of, skin in design.skins.items():
        skin.game, skin.palette = design.game, skin.palette or design.palette
        skin.behind = len(design.scenery) - design.scenery.index(name_of) if name_of in design.scenery else 0
    stage = Stage(assets, dict(design.skins))
    design.build(stage)
    built = stage.build(name, sky=design.sky is not None)
    if design.sky is not None:
        built.backdrop = backdrop(design.sky, read_texture(assets, design.sky.mat, design.game, design.palette))
    return built


def write_arena(assets: SithAssets, name: str, built: BuiltArena, looks: bytes, folder) -> None:
    """<name>.bin and <name>.snd. `looks` is the entry of one of the game's arenas in its table; what is said nowhere
    here stays as it is there."""
    design = ARENAS[name]
    colors = Looks(bytearray(looks)).own_light(design.behind, backdrop=built.backdrop is not None).color(0x140, (128, 128, 128))
    sounds = Sounds(assets, design.game)
    rounds = sum(sounds.number(sound, whole=True) >= 0 for sound in design.rounds)
    others = sum(sounds.number(sound) >= 0 for sound in design.others)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.bin").write_bytes(arena_file(
        built, design.title, design.place, design.ring, colors, built.backdrop.data if built.backdrop is not None else b"",
        fires=design.fires, rounds=rounds, others=others, every=design.every))
    (folder / f"{name}.snd").write_bytes(sounds.write())
