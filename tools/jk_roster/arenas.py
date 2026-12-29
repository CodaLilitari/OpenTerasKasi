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


def _cliff(s: Stage, skin: str, line: list[tuple[float, float, float]], foot: float, high: float, lean: float = 0.0) -> None:
    """A rock face along a line of (angle, metres from the middle, top). Its texture is `high` metres high and goes
    once across each piece. At that height it leans back by `lean` metres."""
    for (a, r, top), (a1, r1, top1) in zip(line, line[1:]):
        s.polygon(skin, [_at(r1, a1, foot), _at(r, a, foot), _at(r + lean * (top - foot) / high, a, top),
                         _at(r1 + lean * (top1 - foot) / high, a1, top1)],
                  [(0, 1), (1, 1), (1, 1 - (top - foot) / high), (0, 1 - (top1 - foot) / high)])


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
    _cliff(s, "cliff", [*line, (360.0, *line[0][1:])], low, 11.0, lean=2.0)

    edge = [(112, 38, 2.6), (124, 34.5, 3.6), (137, 32.5, 4.0), (150, 33.5, 3.8), (164, 32.0, 4.1), (178, 33.5, 3.9), (192, 35.0, 3.4), (206, 38.5, 2.4)]
    _cliff(s, "dark", edge, low, 4.0, lean=0.4)
    for (a, r, top), (a1, r1, top1) in zip(edge, edge[1:]):
        s.quad("ground", _at(r1 + 0.4, a1, top1), _at(r + 0.4, a, top), _at(42, a, 4.6), _at(42, a1, 4.6))

    inner, outer, under, top = 21.6, 25.0, 5.6, 6.1
    pieces = [(-36 + 5.76 * i, -36 + 5.76 * (i + 1)) for i in range(10)]        # along the back, then to the right
    for a, b in pieces:
        s.quad("deck", (a, under, -outer), (b, under, -outer), (b, under, -inner), (a, under, -inner))
        s.quad("lamps", (a, under, -inner), (b, under, -inner), (b, top, -inner), (a, top, -inner))
    s.quad("deck", (inner, under, -outer), (outer, under, -outer), (outer, under, -inner), (inner, under, -inner))
    for i in range(10):
        a, b = -inner + 5.76 * i, -inner + 5.76 * (i + 1)
        s.quad("deck", (inner, under, a), (outer, under, a), (outer, under, b), (inner, under, b))
        s.quad("lamps", (inner, under, a), (inner, under, b), (inner, top, b), (inner, top, a))
    for x, z in [(x, -23.3) for x in (-24.5, -14.7, -4.9, 4.9, 14.7)] + [(23.3, z) for z in (-23.3, -13.5, -3.7, 6.1, 15.9, 25.7)]:
        s.box("column", (x - 0.8, water, z - 0.8), (x + 0.8, under, z + 0.8), rows=2)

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

    tops = [12, 12, 12, 11, 8.5, 6.0, 7.5, 10.5, 12.0, 9.5, 6.5, 5.5, 6.0, 8.5, 11.5, 12.5, 10.0, 7.0, 6.0, 7.5, 10.5, 12.0, 12, 12]
    out = [39, 39, 38, 36, 37.5, 38, 36, 34.5, 35.5, 37, 38, 37, 38, 36.5, 34.5, 36, 37, 38, 37, 35.5, 34.5, 36, 38, 39]
    line = [(15.0 * i, r, top) for i, (r, top) in enumerate(zip(out, tops))]
    _cliff(s, "cliff", [*line, (360.0, *line[0][1:])], low - 0.3, 12.5, lean=2.5)
    for towers in ([(75, 37, 5.5), (81, 31.0, 8.4), (89, 28.5, 8.9), (98, 28.0, 8.0), (105, 30.5, 6.4), (112, 37, 5.0)],
                   [(250, 37, 5.0), (257, 31.0, 6.6), (265, 28.5, 7.0), (274, 28.0, 9.2), (282, 30.5, 8.8), (288, 37, 6.0)]):
        _cliff(s, "dark cliff", towers, low, 9.5, lean=1.5)

    # The ship lies along the back and leans over. To the right it is torn off, and some of its ribs are left.
    keel = [(-35, -19), (-27.5, -24.5), (-19, -28), (-10, -30), (-1, -30.5), (8, -29.5), (16.5, -27), (23.5, -23)]
    high, over = (low - 0.2, 6.2, 11.5, 16.5), (0.0, 2.2, 3.3, 3.6)

    def hull(k: float, y: float) -> tuple[float, float, float]:
        i = min(int(k), len(keel) - 2)
        (x0, z0), (x1, z1) = keel[i], keel[i + 1]
        return (x0 + (x1 - x0) * (k - i), y, z0 + (z1 - z0) * (k - i) + float(np.interp(y, high, over)))

    for k in range(len(keel) - 1):
        for y0, y1 in zip(high, high[1:]):
            s.quad("hull", hull(k, y0), hull(k + 1, y0), hull(k + 1, y1), hull(k, y1))
    s.quad("hatch", *(tuple(np.add(hull(k, y), (0, 0, 0.06))) for k, y in ((3.2, low), (3.85, low), (3.85, 5.4), (3.2, 5.4))))
    for (x0, z0, t0), (x1, z1, t1) in zip(ribs := [(23.5, -23.0, 12.0), (28.0, -21.0, 8.0), (32.0, -18.0, 5.5), (35.0, -14.5, 1.5)], ribs[1:]):
        s.quad("ribs", (x0, low - 0.2, z0), (x1, low - 0.2, z1), (x1, t1, z1 + 0.35 * (t1 - low)), (x0, t0, z0 + 0.3 * (t0 - low)))
    for angle, r, wide, tall, slant in ((128, 23.5, 5.5, 4.2, 1.6), (152, 25.5, 4.0, 3.0, -1.2), (222, 24.0, 6.5, 5.0, -2.0), (318, 24.0, 5.0, 3.2, 1.4)):
        def plate(s: Stage, _: int) -> None:
            a, b = -wide / 2, wide / 2
            s.quad("hull", (a, low - 0.6, -r), (b, low - 0.6, -r - 1.0), (b + slant, tall, -r - 2.5), (a + slant, tall * 0.75, -r - 1.2))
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
        _valley, behind=(16, 8, 6), ring=(8650, 1, -640),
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
        _temple, behind=(14, 10, 16), ring=(8448, 1, -640), place=THRONE,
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
        _oasis, behind=(24, 24, 32), sky=Sky("13cnsky2.mat", haze=0.4, below=(44, 34, 30)), ring=(8448, 0, -256), place=CARBON,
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
        _battleground, behind=(44, 26, 20), sky=Sky("13cnsky2.mat", haze=0.4, below=(60, 36, 28)), ring=(8448, 1, -380), place=TUSKEN,
        fires=((FLAME, (25.0, 0.3, -21.0)), (FLAME, _at(22.8, 131, 0.2)), (FLAME, _at(23.2, 219, 0.3)), (FLAME, _at(23.2, 314, 0.1))),
        rounds=("00wind03.wav:60", "00river01.wav:40"),
        others=("16metalcreak01.wav:55", "16metalcreak02.wav:55", "16metalcreak05.wav:55", "16metalgroan01.wav:60", "16metalgroan03.wav:60",
                "16metalgroan04.wav:60"), every=420),
}


def available(has_jkdf2: bool, has_mots: bool) -> list[str]:
    """The arenas whose game is there."""
    return [name for name, design in ARENAS.items() if (has_jkdf2 if design.game == "jkdf2" else has_mots)]


def build(assets: SithAssets, name: str) -> BuiltArena:
    design = ARENAS[name]
    for skin in design.skins.values():
        skin.game, skin.palette = design.game, skin.palette or design.palette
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
