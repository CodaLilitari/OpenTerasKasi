#!/usr/bin/env python3
"""The letters of the new display, as triangles: writes src/hud_font.h.

Two alphabets. Aurebesh is from the outlines of "Aurebesh AF" by AurekFonts, whose font file says "CC-0 public domain,
created by AurekFonts" (https://aurekfonts.github.io). The Latin letters, digits and signs are our own, drawn below as
lines of one width with cut corners, to stand beside it. The signs have the codes that the game's own small font gives
them: its arrows, the buttons of the gamepad and a few more are at places where other fonts have something else.

  python -B tools/make_hud_font.py AurebeshAF-Canon.otf

It needs fonttools, shapely and mapbox_earcut. The header is in the repository, so nobody else needs them.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import mapbox_earcut
import numpy as np
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from shapely import affinity
from shapely.geometry import LineString, MultiPolygon, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
HIGH, WIDE = 700, 132               # a capital's height, a line's width
H = WIDE / 2
T, B, M = HIGH - H, H, HIGH / 2     # the middle of the upper, the lower and the middle line
C = 96                              # how much of a corner is cut, along the middle of the line
FIRST, LAST = 33, 133               # codes
THIN = {"@": 80, "*": 62, "%": 112}


def round_line(x: float, y: float, r: float, start: float = 0, end: float = 360, steps: int = 20) -> list[tuple[float, float]]:
    angles = [math.radians(start + (end - start) * i / steps) for i in range(steps + 1)]
    line = [(x + r * math.cos(a), y + r * math.sin(a)) for a in angles]
    return [*line[:-1], line[0]] if end - start == 360 else line


def arrow(degrees: float) -> Polygon:
    """Within a square as high as a capital, to the right and then turned."""
    shape = Polygon([(20, 262), (330, 262), (330, 50), (680, 350), (330, 650), (330, 438), (20, 438)])
    return affinity.rotate(shape, degrees, origin=(350, 350))


def latin() -> dict[str, tuple[float, list]]:
    """Each letter: its width and its lines, or a shape. A line that ends where it began is closed."""
    def bowl(l: float, r: float, b: float, t: float) -> list[tuple[float, float]]:
        return [(l + C, b), (r - C, b), (r, b + C), (r, t - C), (r - C, t), (l + C, t), (l, t - C), (l, b + C), (l + C, b)]

    out: dict[str, tuple[float, list]] = {}
    w = 560
    L, R = H, w - H
    out["A"] = w, [[(L, 0), (L, T - C), (L + C, T), (R - C, T), (R, T - C), (R, 0)], [(L, 250), (R, 250)]]
    out["B"] = w, [[(L, B), (R - C, B), (R, B + C), (R, M - 74), (R - 74, M), (R - 34, M + 40), (R - 34, T - 80), (R - 114, T), (L, T), (L, B)],
                   [(L, M), (R - 60, M)]]
    out["C"] = 530, [[(530, T), (L + C, T), (L, T - C), (L, B + C), (L + C, B), (530, B)]]
    out["D"] = w, [[(L, B), (R - C, B), (R, B + C), (R, T - C), (R - C, T), (L, T), (L, B)]]
    out["E"] = 510, [[(510, T), (L, T), (L, B), (510, B)], [(L, M), (460, M)]]
    out["F"] = 500, [[(500, T), (L, T), (L, 0)], [(L, M - 10), (450, M - 10)]]
    out["G"] = w, [[(540, T), (L + C, T), (L, T - C), (L, B + C), (L + C, B), (R, B), (R, M - 6), (290, M - 6)]]
    out["H"] = w, [[(L, 0), (L, HIGH)], [(R, 0), (R, HIGH)], [(L, M), (R, M)]]
    out["I"] = WIDE, [[(H, 0), (H, HIGH)]]
    out["J"] = 500, [[(434, HIGH), (434, B + C), (434 - C, B), (L + C, B), (L, B + C), (L, 236)]]
    out["K"] = 550, [[(L, 0), (L, HIGH)], [(L, M), (236, M)], [(484, HIGH + 60), (484, 610), (226, M), (484, 90), (484, -60)]]
    out["L"] = 500, [[(L, HIGH), (L, B), (500, B)]]
    out["M"] = 720, [[(L, 0), (L, T), (150, T), (360, 330), (570, T), (654, T), (654, 0)]]
    out["N"] = 600, [[(L, 0), (L, T), (150, T), (450, B), (534, B), (534, HIGH)]]
    out["O"] = 580, [bowl(H, 580 - H, B, T)]
    out["P"] = 540, [[(L, 0), (L, T), (474 - C, T), (474, T - C), (474, 262 + C), (474 - C, 262), (L, 262)]]
    out["Q"] = 580, [bowl(H, 580 - H, B, T), [(330, 236), (560, -24)]]
    out["R"] = 550, [[(L, 0), (L, T), (484 - C, T), (484, T - C), (484, 282 + C), (484 - C, 282), (L, 282)], [(290, 282), (484, 60), (484, -40)]]
    out["S"] = 540, [[(510, T), (L + C, T), (L, T - C), (L, M + C), (L + C, M), (474 - C, M), (474, M - C), (474, B + C), (474 - C, B), (30, B)]]
    out["T"] = 540, [[(0, T), (540, T)], [(270, T), (270, 0)]]
    out["U"] = w, [[(L, HIGH), (L, B + C), (L + C, B), (R - C, B), (R, B + C), (R, HIGH)]]
    out["V"] = 580, [[(60, HIGH + 60), (60, 590), (240, B), (340, B), (520, 590), (520, HIGH + 60)]]
    out["W"] = 780, [[(L, HIGH), (L, 280), (190, B), (250, B), (390, 420), (530, B), (590, B), (714, 280), (714, HIGH)]]
    out["X"] = 570, [[(64, HIGH + 60), (64, 620), (506, 80), (506, -60)], [(506, HIGH + 60), (506, 620), (64, 80), (64, -60)]]
    out["Y"] = 560, [[(64, HIGH + 60), (64, 560), (280, 300), (496, 560), (496, HIGH + 60)], [(280, 320), (280, 0)]]
    out["Z"] = 540, [[(24, T), (474, T), (474, 560), (66, 140), (66, B), (516, B)]]
    out["0"] = 540, [bowl(H, 540 - H, B, T)]
    out["1"] = 330, [[(10, T), (220, T), (220, 0)]]
    out["2"] = 530, [[(24, T), (464 - C, T), (464, T - C), (464, M + C), (464 - C, M), (L + C, M), (L, M - C), (L, B), (506, B)]]
    out["3"] = 530, [[(24, T), (464 - C, T), (464, T - C), (464, B + C), (464 - C, B), (24, B)], [(130, M), (464, M)]]
    out["4"] = 550, [[(L, HIGH), (L, 254), (550, 254)], [(410, 480), (410, 0)]]
    out["5"] = 530, [[(500, T), (L, T), (L, M), (464 - C, M), (464, M - C), (464, B + C), (464 - C, B), (24, B)]]
    six = [[(480, T), (L + C, T), (L, T - C), (L, B + C), (L + C, B), (464 - C, B), (464, B + C), (464, M + 20 - C), (464 - C, M + 20), (L, M + 20)]]
    out["6"] = 530, six
    out["7"] = 510, [[(14, T), (444, T), (444, 520), (236, 180), (236, 0)]]
    out["8"] = 540, [bowl(H, 474, B, T), [(H, M), (474, M)]]
    out["9"] = 530, [[(530 - x, HIGH - y) for x, y in line] for line in six]
    out["-"] = 330, [[(20, M), (310, M)]]
    out["."] = WIDE, [[(H, 0), (H, WIDE)]]
    out[","] = WIDE, [[(H, -90), (H, WIDE)]]
    out[":"] = WIDE, [[(H, 90), (H, 90 + WIDE)], [(H, 470), (H, 470 + WIDE)]]
    out["!"] = WIDE, [[(H, 0), (H, WIDE)], [(H, 220), (H, HIGH)]]
    out["'"] = WIDE, [[(H, 470), (H, HIGH)]]
    out["/"] = 420, [[(60, -20), (360, 720)]]
    out["+"] = 440, [[(20, M), (420, M)], [(220, M - 200), (220, M + 200)]]
    out["?"] = 500, [[(20, T), (434 - C, T), (434, T - C), (434, M + 20 + C), (434 - C, M + 20), (240, M + 20), (240, 210)], [(240, 0), (240, WIDE)]]
    out["("] = 260, [[(240, T + 30), (150, T + 30), (H, T - 50), (H, B + 50), (150, B - 30), (240, B - 30)]]
    out[")"] = 260, [[(260 - x, y) for x, y in out["("][1][0]]]
    out["["] = 260, [[(250, T), (H, T), (H, B), (250, B)]]
    out["]"] = 260, [[(10, T), (194, T), (194, B), (10, B)]]
    out['"'] = 330, [[(H, 470), (H, HIGH)], [(330 - H, 470), (330 - H, HIGH)]]
    out[";"] = WIDE, [[(H, -90), (H, 90 + WIDE)], [(H, 470), (H, 470 + WIDE)]]
    out["%"] = 620, [round_line(130, 560, 92, steps=12), round_line(490, 140, 92, steps=12), [(110, 0), (510, 700)]]
    out["@"] = 760, [round_line(380, 350, 330), round_line(380, 350, 140, 50, 310, 10)]                            # copyright
    out["*"] = 760, [round_line(380, 350, 330), [(290, 170), (290, 520), (460, 520), (460, 350), (290, 350)], [(370, 350), (480, 170)]]
    out["&"] = 900, [round_line(210, 330, 160), round_line(690, 330, 160), [(330, 250), (570, 410)], [(330, 410), (570, 250)]]     # endless
    for sign, degrees in ((">", 0), ("#", 90), ("<", 180), ("$", 270), ("\x85", 45), ("\x84", 135), ("\x82", 225), ("\x83", 315)):
        out[sign] = 700, [arrow(degrees)]
    out["\\"] = 760, [round_line(380, 350, 310, steps=28)]                                                       # the gamepad's buttons
    out["^"] = 700, [[(H, B), (700 - H, B), (700 - H, T), (H, T), (H, B)]]
    out["_"] = 780, [[(100, B), (680, B), (390, 590), (100, B)]]
    out["`"] = 700, [[(70, 40), (630, 660)], [(70, 660), (630, 40)]]
    return out


def shape_of(lines: list, wide: float = WIDE) -> MultiPolygon:
    H = wide / 2
    if isinstance(lines[0], Polygon):
        return tidy(lines[0])
    parts = []
    for line in lines:
        if line[0] == line[-1]:
            ring = Polygon(line)
            parts.append(ring.buffer(H, join_style="mitre", mitre_limit=2.0).difference(ring.buffer(-H, join_style="mitre", mitre_limit=2.0)))
        else:
            parts.append(LineString(line).buffer(H, cap_style="flat", join_style="mitre", mitre_limit=2.0))
    whole = unary_union(parts)
    box = Polygon([(-50, -110), (1000, -110), (1000, HIGH), (-50, HIGH)])
    low = min(y for line in lines for _, y in line)
    if low < -20 and low > -90:                         # a slanted end is cut off level with the others
        box = Polygon([(-50, 0), (1000, 0), (1000, HIGH), (-50, HIGH)])
    return tidy(whole.intersection(box))


def tidy(shape) -> MultiPolygon:
    shape = shape.simplify(1.5)
    return MultiPolygon([p for p in (shape.geoms if hasattr(shape, "geoms") else [shape]) if isinstance(p, Polygon) and p.area > 50])


def curve(p0, control, p1, steps: int):
    """A quadratic or cubic curve, without its first point."""
    p = [np.array(q, float) for q in (p0, *control, p1)]
    for i in range(1, steps + 1):
        t, q = i / steps, p
        while len(q) > 1:
            q = [a * (1 - t) + b * t for a, b in zip(q, q[1:])]
        yield tuple(q[0])


def aurebesh(font: TTFont) -> dict[str, tuple[float, MultiPolygon]]:
    glyphs, names, out = font.getGlyphSet(), font.getBestCmap(), {}
    for sign in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-.":
        pen = DecomposingRecordingPen(glyphs)
        glyphs[names[ord(sign)]].draw(pen)
        rings, ring = [], []
        for what, at in pen.value:
            if what == "moveTo":
                ring = [at[0]]
            elif what == "lineTo":
                ring.append(at[0])
            elif what in ("curveTo", "qCurveTo"):
                ring += curve(ring[-1], at[:-1], at[-1], 7)
            elif what == "closePath":
                rings.append(ring)
        shape = Polygon()
        for ring in rings:                              # a ring in another one is a hole
            shape = shape.symmetric_difference(Polygon(ring).buffer(0))
        shape = tidy(shape)
        left, _, right, _ = shape.bounds
        out[sign] = right - left, affinity.translate(shape, -left)
    return out


def main() -> None:
    sets = [("ours", {k: (w, shape_of(lines, THIN.get(k, WIDE))) for k, (w, lines) in latin().items()}), ("Aurebesh", aurebesh(TTFont(sys.argv[1])))]
    points: list[tuple[int, int]] = []
    threes: list[int] = []
    rings: list[int] = []
    tables = []
    for name, glyphs in sets:
        rows = []
        for code in range(FIRST, LAST + 1):
            if chr(code) not in glyphs:
                rows.append((0, 0, 0, 0, 0, 0, 0))
                continue
            wide, shape = glyphs[chr(code)]
            first, first_three, first_ring = len(points), len(threes), len(rings)
            for polygon in shape.geoms:
                polygon = orient(polygon)               # its outside counterclockwise, holes the other way
                loops = [list(r.coords)[:-1] for r in (polygon.exterior, *polygon.interiors)]
                verts = np.array([p for loop in loops for p in loop], np.float64)
                ends = np.cumsum([len(loop) for loop in loops]).astype(np.uint32)
                base = len(points) - first
                threes += [int(i) + base for i in mapbox_earcut.triangulate_float64(verts, ends)]
                points += [(round(x), round(y)) for x, y in verts]
                rings += [len(loop) for loop in loops]
            rows.append((round(wide), first, len(points) - first, first_three, len(threes) - first_three, first_ring, len(rings) - first_ring))
        tables.append((name, rows))

    def block(numbers: list[str]) -> str:
        lines, line = [], "   "
        for n in numbers:
            if len(line) + len(n) + 2 > 118:
                lines.append(line)
                line = "   "
            line += f" {n},"
        return "\n".join([*lines, line])

    out = f"""/* The letters of the new display, as triangles. Written by tools/make_hud_font.py: do not edit.
 * Aurebesh from the outlines of "Aurebesh AF" by AurekFonts (CC0, public domain). The Latin letters are our own. */
#ifndef MOTK_HUD_FONT_H
#define MOTK_HUD_FONT_H

#include <stdint.h>

enum {{ HUD_HIGH = {HIGH}, HUD_FIRST = {FIRST}, HUD_LETTERS = {LAST - FIRST + 1} }};

typedef struct hud_glyph {{
    uint16_t wide, point, points, three, threes, ring, rings;       /* threes count corners, rings loops of points */
}} hud_glyph;

static const int16_t hud_points[{len(points)}][2] = {{
{block([f"{{{x}, {y}}}" for x, y in points])}
}};

static const uint8_t hud_threes[{len(threes)}] = {{
{block([str(i) for i in threes])}
}};

static const uint8_t hud_rings[{len(rings)}] = {{
{block([str(i) for i in rings])}
}};
"""
    assert max(threes) < 256 and max(rings) < 256
    out += "\n/* For each sign from HUD_FIRST on. One without a width is missing. */\nstatic const hud_glyph hud_glyphs[2][HUD_LETTERS] = {\n"
    for name, rows in tables:
        out += f"    {{   /* {name} */\n" + block(["{" + ", ".join(map(str, r)) + "}" for r in rows]) + "\n    },\n"
    out += "};\n\n#endif\n"
    target = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "src" / "hud_font.h"
    target.write_text(out, encoding="utf-8")
    print(f"{target}: {len(points)} points, {len(threes) // 3} triangles, {len(out)} bytes")


if __name__ == "__main__":
    main()
