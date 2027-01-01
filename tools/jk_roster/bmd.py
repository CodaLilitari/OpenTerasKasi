"""OpenTerasKasi .bmd and shadow *S.bmd builder, retargeter, and validator.

Converts a clean-room `LoadedJkModel` + `FighterSpec` + extracted retail
`TemplateRig` into engine-valid:
  - `model.bmd`  (<= 92,160 B, 4bpp 2-tpage, 32 CLUTs, <= 66 verts/node)
  - `model2.bmd` (Costume 2 variant with tinted body CLUTs, weapon untouched)
  - `shadow.bmd` (<= 16,384 B, per-bone AABB prisms with flags=0x1C00)
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, replace
import math
import struct
from typing import Sequence

import numpy as np

from .tk_disc import (
    BODY_BONE_IDS,
    COSMETIC_STUB_IDS,
    ParsedBmdNode,
    ParsedPolyGroup,
    TemplateRig,
    TemplateWeaponTile,
    _strip_node_mesh,
    decode_psx16_to_rgba,
    parse_bmd_bytes,
)
from .types import (
    BMD_MAX_NODES_SAFE,
    BMD_MAX_POLYS_SAFE,
    BMD_MAX_SIZE,
    BMD_MAX_VERTS_PER_NODE,
    SHADOW_MAX_SIZE,
    FighterSpec,
    LoadedJkModel,
    MatTexture,
    MeshPart,
    TriFace,
)
from .sabers import SaberMesh
from .sith import CLOTH_JOINT, CLOTH_PARENTS, JK_NODE_TO_TK_BONE, JKU_TO_METERS
from .weapons import HOLDS, WeaponMesh, gun_axes, hang_mesh, held, stowed_place, turned

# Canonical 17-bone body hierarchy (parent -> ordered children).
# 0x1007 WAIST can carry the lower spine. It is empty on Jedi Knight's players.
BODY_TREE_CHILDREN: dict[int, tuple[int, ...]] = {
    0x1000: (0x1001, 0x1004, 0x1007),
    0x1001: (0x1002,),
    0x1002: (0x1003,),
    0x1003: (),
    0x1004: (0x1005,),
    0x1005: (0x1006,),
    0x1006: (),
    0x1007: (0x1008,),
    0x1008: (0x100B, 0x100E, 0x1009),
    0x1009: (0x100A,),
    0x100A: (),
    0x100B: (0x100C,),
    0x100C: (0x100D,),
    0x100D: (),
    0x100E: (0x100F,),
    0x100F: (0x1010,),
    0x1010: (),
}

# Primary limb child bone for segment-axis fitting & joint shear:
# bone_id -> (child_bone_id, axis_index, axis_sign)
_LIMB_SEGMENTS: dict[int, tuple[int, int, int]] = {
    0x1001: (0x1002, 1, -1),  # R_THIGH -> R_SHIN (-Y)
    0x1002: (0x1003, 1, -1),  # R_SHIN  -> R_FOOT (-Y)
    0x1004: (0x1005, 1, -1),  # L_THIGH -> L_SHIN (-Y)
    0x1005: (0x1006, 1, -1),  # L_SHIN  -> L_FOOT (-Y)
    0x100B: (0x100C, 0, -1),  # R_UARM  -> R_FARM (-X)
    0x100C: (0x100D, 0, -1),  # R_FARM  -> R_HAND (-X)
    0x100E: (0x100F, 0, +1),  # L_UARM  -> L_FARM (+X)
    0x100F: (0x1010, 0, +1),  # L_FARM  -> L_HAND (+X)
}


@dataclass(frozen=True)
class AtlasPlacement:
    """Placed material tile on tpage 0 (256x256)."""

    mat_name: str
    tpage: int
    clut_index: int
    u0: int
    v0: int
    width: int
    height: int
    padded: bool


@dataclass
class BuiltFighterBmd:
    """Complete built BMD outputs plus atlas metadata for texpack.py."""

    model_bmd: bytes
    model2_bmd: bytes
    shadow_bmd: bytes
    tpage0_4bpp: bytes
    tpage1_4bpp: bytes
    tpage0_rgba: bytes              # lossless 32-bit RGBA for model.bmd, 256x256 times tpage0_scale both ways
    tpage0_rgba_alt: bytes          # the same for model2.bmd
    cluts: list[tuple[int, ...]]    # 32 CLUTs for model.bmd
    cluts_alt: list[tuple[int, ...]]  # 32 CLUTs for model2.bmd
    used_body_cluts: list[int]      # Sorted body CLUT indices referenced on tpage 0
    placements: dict[str, AtlasPlacement]
    tpage0_scale: int = 1           # 2 or 4 when textures had to be made smaller for the console's page
    weapon_page: "FullPage | None" = None   # a Jedi Knight weapon's or lightsaber's textures


@dataclass
class FullPage:
    """Tpage 1 in full color, for the texture pack: 256x128 times `scale` both ways."""

    rgba: bytes
    scale: int
    cluts: list[int]                # the palettes that its faces use


def _clamp_int(val: int, lo: int, hi: int) -> int:
    return lo if val < lo else (hi if val > hi else val)


def _clamp_f(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else (hi if val > hi else val)


def rgb8_to_psx16(
    r8: int,
    g8: int,
    b8: int,
    stp: int = 0,
    transparent: bool = False,
) -> int:
    """Encode 8-bit RGB to PSX 16-bit BGR555+STP (opaque black -> 0x8000)."""
    if transparent:
        return 0x0000
    r5 = (_clamp_int(r8, 0, 255) * 31 + 127) // 255
    g5 = (_clamp_int(g8, 0, 255) * 31 + 127) // 255
    b5 = (_clamp_int(b8, 0, 255) * 31 + 127) // 255
    w = ((stp & 1) << 15) | (b5 << 10) | (g5 << 5) | r5
    return 0x8000 if w == 0x0000 else w


def pack_vert_triplet(
    v0: tuple[int, int, int],
    v1: tuple[int, int, int],
    v2: tuple[int, int, int],
) -> bytes:
    """Pack 3 signed 16-bit vertices into a 20-byte SoA GTE RTPT triplet."""
    x0, y0, z0 = (_clamp_int(c, -32768, 32767) & 0xFFFF for c in v0)
    x1, y1, z1 = (_clamp_int(c, -32768, 32767) & 0xFFFF for c in v1)
    x2, y2, z2 = (_clamp_int(c, -32768, 32767) & 0xFFFF for c in v2)
    w0 = x0 | (y0 << 16)
    w1 = x1 | (y1 << 16)
    w2 = x2 | (y2 << 16)
    w3 = z0 | (z1 << 16)
    w4 = z2
    return struct.pack("<5I", w0, w1, w2, w3, w4)


def pack_bmd_normal(nx: float, ny: float, nz: float) -> int:
    """Pack a unit normal into Teras Kasi's 32-bit normal word (f_80017A0C).

    Layout: bits [10:0] = ny_11 (scale 1024), [21:11] = nx_11 (scale 1024),
            bits [31:22] = nz_10 (scale 512).
    """
    mag = math.sqrt(nx * nx + ny * ny + nz * nz)
    if mag > 1e-8:
        nx, ny, nz = nx / mag, ny / mag, nz / mag
    else:
        nx, ny, nz = 0.0, 1.0, 0.0
    ny_11 = _clamp_int(int(round(ny * 1024.0)), -1024, 1023)
    nx_11 = _clamp_int(int(round(nx * 1024.0)), -1024, 1023)
    nz_10 = _clamp_int(int(round(nz * 512.0)), -512, 511)
    return (ny_11 & 0x7FF) | ((nx_11 & 0x7FF) << 11) | ((nz_10 & 0x3FF) << 22)


def unpack_bmd_normal(w: int) -> tuple[float, float, float]:
    """Exact mirror of SLUS_005.62 f_80017A0C normal unpacking into float [-1, 1]."""
    def sra32(val: int, sh: int) -> int:
        val &= 0xFFFFFFFF
        if val & 0x80000000:
            val -= 0x100000000
        return val >> sh

    nz = sra32(w, 19)
    nx = sra32((w << 10) & 0xFFFFFFFF, 19)
    ny = sra32((w << 21) & 0xFFFFFFFF, 19)
    return (nx / 4096.0, ny / 4096.0, nz / 4096.0)


def build_saber_clut(saber_rgb: tuple[int, int, int]) -> tuple[int, ...]:
    """Build a 16-entry BGR555 lightsaber blade glow CLUT matching retail ls/lsa/dv."""
    cr, cg, cb = saber_rgb

    def glow(scale: float, white_mix: float = 0.0) -> int:
        r = int(round((cr * scale) * (1.0 - white_mix) + 248.0 * white_mix))
        g = int(round((cg * scale) * (1.0 - white_mix) + 248.0 * white_mix))
        b = int(round((cb * scale) * (1.0 - white_mix) + 248.0 * white_mix))
        r5 = _clamp_int((r * 31 + 127) // 255, 0, 31)
        g5 = _clamp_int((g * 31 + 127) // 255, 0, 31)
        b5 = _clamp_int((b * 31 + 127) // 255, 0, 31)
        # Keep non-zero so blade pixels are never discarded as transparent 0x0000; stp=0 matches retail
        w = (b5 << 10) | (g5 << 5) | r5
        if w == 0:
            if cr >= cg and cr >= cb:
                w = 1
            elif cg >= cr and cg >= cb:
                w = 1 << 5
            else:
                w = 1 << 10
        return w

    # Retail ls.plr / lsa.plr / dv.plr CLUT[9] index roles:
    #   0: transparent background (0x0000)
    #   4..8: outer halo ramp (dark -> full hue)
    #   1, 3: mid-bright glow
    #   10, 15, 11, 2, 14, 12: bright inner glow -> near white
    #   9, 13: pure white core (0x7FFF)
    return (
        0x0000,               #  0: transparent cutout
        glow(0.88, 0.12),     #  1: mid glow
        glow(1.00, 0.65),     #  2: bright inner
        glow(1.00, 0.25),     #  3: mid-bright glow
        glow(0.08, 0.00),     #  4: faintest outer halo
        glow(0.22, 0.00),     #  5: outer halo
        glow(0.42, 0.00),     #  6: outer-mid halo
        glow(0.68, 0.00),     #  7: saturated outer
        glow(0.95, 0.04),     #  8: saturated inner
        0x7FFF,               #  9: pure white core
        glow(1.00, 0.42),     # 10: inner glow
        glow(1.00, 0.56),     # 11: inner-bright glow
        glow(1.00, 0.82),     # 12: near-white core edge
        0x7FFF,               # 13: pure white core
        glow(1.00, 0.78),     # 14: near-white core edge
        glow(1.00, 0.52),     # 15: inner-bright glow
    )


def tint_rgb8(
    r: int,
    g: int,
    b: int,
    alt_tint_rgb: tuple[int, int, int],
) -> tuple[int, int, int]:
    """Compute Costume-2 tinted RGB preserving detail and luminance contrast."""
    tr, tg, tb = alt_tint_rgb
    # Luminance-preserving tint blend: 58% original + 42% (luma-weighted tint)
    luma = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    nr = _clamp_int(int(round(r * 0.58 + (tr * (0.25 + 0.95 * luma)) * 0.42)), 0, 255)
    ng = _clamp_int(int(round(g * 0.58 + (tg * (0.25 + 0.95 * luma)) * 0.42)), 0, 255)
    nb = _clamp_int(int(round(b * 0.58 + (tb * (0.25 + 0.95 * luma)) * 0.42)), 0, 255)
    return (nr, ng, nb)


def tint_clut16(clut: tuple[int, ...], alt_tint_rgb: tuple[int, int, int]) -> tuple[int, ...]:
    """Tint a 16-entry BGR555+STP CLUT for Costume 2 (preserves 0x0000 transparency)."""
    out: list[int] = []
    for hw in clut:
        if hw == 0x0000:
            out.append(0x0000)
            continue
        stp = (hw >> 15) & 1
        r, g, b, _ = decode_psx16_to_rgba(hw)
        nr, ng, nb = tint_rgb8(r, g, b, alt_tint_rgb)
        out.append(rgb8_to_psx16(nr, ng, nb, stp=stp, transparent=False))
    return tuple(out)


def quantize_mat_to_4bpp(mat: MatTexture) -> tuple[bytes, tuple[int, ...]]:
    """Quantize a top-row-first RGBA MatTexture into 4bpp indices (0..15) + 16-entry CLUT.

    Lossless whenever the MAT has <= 16 unique RGB555 colors (<= 15 if alpha cutout).
    Uses weighted median-cut + 4 iterations of weighted k-means on unique RGB555
    colors (fast pure-Python stdlib, < 1 ms per 64x64 MAT).
    """
    rgba = mat.rgba
    npix = mat.width * mat.height
    counts: dict[tuple[int, int, int], int] = {}
    pix_keys: list[tuple[int, int, int] | None] = [None] * npix
    has_trans = False

    for i in range(npix):
        o = i * 4
        if rgba[o + 3] < 128:
            has_trans = True
            continue
        r5 = (rgba[o] * 31 + 127) // 255
        g5 = (rgba[o + 1] * 31 + 127) // 255
        b5 = (rgba[o + 2] * 31 + 127) // 255
        key = (r5, g5, b5)
        pix_keys[i] = key
        counts[key] = counts.get(key, 0) + 1

    max_opaque = 15 if has_trans else 16
    unique = list(counts.items())

    if len(unique) <= max_opaque:
        # 100% lossless exact RGB555 palette
        unique.sort(key=lambda kv: (-kv[1], kv[0]))
        palette_rgb5 = [k for k, _ in unique]
    else:
        # Weighted median-cut in RGB555 space
        buckets: list[list[tuple[tuple[int, int, int], int]]] = [unique]
        while len(buckets) < max_opaque:
            best_i = -1
            best_score = -1.0
            best_ch = 0
            for bi, bkt in enumerate(buckets):
                if len(bkt) <= 1:
                    continue
                mins = [31, 31, 31]
                maxs = [0, 0, 0]
                tot_w = 0
                for (r, g, b), w in bkt:
                    tot_w += w
                    if r < mins[0]: mins[0] = r
                    if r > maxs[0]: maxs[0] = r
                    if g < mins[1]: mins[1] = g
                    if g > maxs[1]: maxs[1] = g
                    if b < mins[2]: mins[2] = b
                    if b > maxs[2]: maxs[2] = b
                spans = (maxs[0] - mins[0], maxs[1] - mins[1], maxs[2] - mins[2])
                ch = 0
                if spans[1] > spans[ch]:
                    ch = 1
                if spans[2] > spans[ch]:
                    ch = 2
                score = spans[ch] * (tot_w ** 0.5)
                if score > best_score:
                    best_score = score
                    best_i = bi
                    best_ch = ch
            if best_i < 0 or best_score <= 0:
                break
            bkt = buckets.pop(best_i)
            bkt.sort(key=lambda item: item[0][best_ch])
            half_w = sum(w for _, w in bkt) * 0.5
            acc = 0.0
            split = 1
            for idx_item, (_, w) in enumerate(bkt):
                acc += w
                if acc >= half_w:
                    split = max(1, min(len(bkt) - 1, idx_item + 1))
                    break
            buckets.append(bkt[:split])
            buckets.append(bkt[split:])

        # Initial centroids from bucket weighted means
        centroids: list[list[float]] = []
        for bkt in buckets:
            tw = sum(w for _, w in bkt)
            sr = sum(c[0] * w for c, w in bkt) / tw
            sg = sum(c[1] * w for c, w in bkt) / tw
            sb = sum(c[2] * w for c, w in bkt) / tw
            centroids.append([sr, sg, sb])

        # 4 iterations of weighted k-means on unique RGB555 colors
        k_cnt = len(centroids)
        for _ in range(4):
            sums = [[0.0, 0.0, 0.0, 0.0] for _ in range(k_cnt)]
            for (r, g, b), w in unique:
                best_c = 0
                best_d = 1e18
                for ci, (cr, cg, cb) in enumerate(centroids):
                    dr = r - cr
                    dg = g - cg
                    db = b - cb
                    # Slight perceptual green weight
                    d = dr * dr * 0.30 + dg * dg * 0.59 + db * db * 0.11
                    if d < best_d:
                        best_d = d
                        best_c = ci
                s = sums[best_c]
                s[0] += r * w
                s[1] += g * w
                s[2] += b * w
                s[3] += w
            for ci in range(k_cnt):
                if sums[ci][3] > 0:
                    centroids[ci] = [
                        sums[ci][0] / sums[ci][3],
                        sums[ci][1] / sums[ci][3],
                        sums[ci][2] / sums[ci][3],
                    ]

        palette_rgb5 = []
        seen_rgb5: set[tuple[int, int, int]] = set()
        for cr, cg, cb in centroids:
            t = (_clamp_int(int(round(cr)), 0, 31), _clamp_int(int(round(cg)), 0, 31), _clamp_int(int(round(cb)), 0, 31))
            if t not in seen_rgb5:
                seen_rgb5.add(t)
                palette_rgb5.append(t)

    # Build final 16-entry BGR555+STP CLUT
    clut_list: list[int] = []
    idx_offset = 0
    if has_trans:
        clut_list.append(0x0000)
        idx_offset = 1
    for r5, g5, b5 in palette_rgb5:
        w = (b5 << 10) | (g5 << 5) | r5
        clut_list.append(0x8000 if w == 0 else w)
    while len(clut_list) < 16:
        clut_list.append(0x8000)  # pad unused slots with opaque black

    # Build nearest-color LUT over unique RGB555 entries
    lut: dict[tuple[int, int, int], int] = {}
    for key in counts:
        r, g, b = key
        best_i = 0
        best_d = 1e18
        for pi, (pr, pg, pb) in enumerate(palette_rgb5):
            dr = r - pr
            dg = g - pg
            db = b - pb
            d = dr * dr * 0.30 + dg * dg * 0.59 + db * db * 0.11
            if d < best_d:
                best_d = d
                best_i = pi
        lut[key] = best_i + idx_offset

    indices = bytearray(npix)
    for i, key in enumerate(pix_keys):
        if key is None:
            indices[i] = 0
        else:
            indices[i] = lut[key]

    return bytes(indices), tuple(clut_list)


def _pack_shelves(
    rects: list[tuple[str, int, int]],
    page_w: int,
    page_h: int,
    pad: int,
) -> dict[str, tuple[int, int]] | None:
    """Shelf bin-packer returning {key: (inner_x, inner_y)} or None if it does not fit."""
    ordered = sorted(rects, key=lambda item: (-item[2], -item[1], item[0]))
    placed: dict[str, tuple[int, int]] = {}
    cx = 0
    cy = 0
    row_h = 0
    for key, w, h in ordered:
        bw = w + pad * 2
        bh = h + pad * 2
        if bw > page_w or bh > page_h:
            return None
        if cx + bw > page_w:
            cy += row_h
            cx = 0
            row_h = 0
        if cy + bh > page_h:
            return None
        placed[key] = (cx + pad, cy + pad)
        cx += bw
        if bh > row_h:
            row_h = bh
    return placed


def _blit_4bpp_tile(
    page: bytearray,
    tile_indices: bytes,
    w: int,
    h: int,
    u0: int,
    v0: int,
    pad: int,
) -> None:
    """Blit unpacked 0..15 indices onto a 256-wide 4bpp page, extruding 1px borders if pad==1."""
    for dy in range(-pad, h + pad):
        sy = _clamp_int(dy, 0, h - 1)
        py = v0 + dy
        row_off = py * 128
        src_row = sy * w
        for dx in range(-pad, w + pad):
            sx = _clamp_int(dx, 0, w - 1)
            px = u0 + dx
            idx = tile_indices[src_row + sx] & 0x0F
            boff = row_off + (px >> 1)
            if px & 1:
                page[boff] = (page[boff] & 0x0F) | (idx << 4)
            else:
                page[boff] = (page[boff] & 0xF0) | idx


def _shrink_solid_mat(mat: MatTexture) -> MatTexture:
    if not mat.is_solid or (mat.width <= 4 and mat.height <= 4):
        return mat
    px = mat.rgba[:4]
    return MatTexture(name=mat.name, width=4, height=4, rgba=px * 16, is_solid=True)


def _full_page(
    packed: dict[str, tuple[int, int]],
    placed: dict[str, MatTexture],
    originals: dict[str, MatTexture],
    height: int,
    pad: int,
) -> tuple[np.ndarray, int]:
    """The page in full color, with every texture in its own size: `scale` times the console's page both ways."""
    scale = max(1, *(originals[name].width // max(1, mat.width) for name, mat in placed.items()))
    page = np.zeros((height * scale, 256 * scale, 4), np.uint8)
    border = pad * scale
    for name, mat in placed.items():
        full = originals[name]
        px = np.frombuffer(full.rgba, np.uint8).reshape(full.height, full.width, 4)
        h, w = mat.height * scale, mat.width * scale
        rows = np.arange(-border, h + border).clip(0, h - 1) * full.height // h
        cols = np.arange(-border, w + border).clip(0, w - 1) * full.width // w
        x, y = packed[name][0] * scale - border, packed[name][1] * scale - border
        page[y:y + len(rows), x:x + len(cols)] = px[rows][:, cols]
    return page, scale


def _tinted(page: np.ndarray, alt_tint_rgb: tuple[int, int, int]) -> np.ndarray:
    """The page of costume 2: every color tinted as its palettes are."""
    flat = page.reshape(-1, 4)
    colors, where = np.unique(flat, axis=0, return_inverse=True)
    out = np.zeros_like(colors)
    for i, (r, g, b, a) in enumerate(colors.tolist()):
        if a >= 128:
            out[i] = (*tint_rgb8(r, g, b, alt_tint_rgb), a)
    return out[where.reshape(-1)].reshape(page.shape)


def _pack_fighter_atlas(
    materials: dict[str, MatTexture],
    used_mats: list[str],
    alt_tint_rgb: tuple[int, int, int],
) -> tuple[bytes, bytes, bytes, int, list[tuple[int, ...]], list[tuple[int, ...]], dict[str, AtlasPlacement]]:
    """Pack all fighter MATs onto tpage 0 (256x256) with dedicated CLUTs 0..23."""
    active_mats: dict[str, MatTexture] = {}
    for name in used_mats:
        if name not in materials:
            raise KeyError(f"Face references missing material {name!r}")
        active_mats[name] = _shrink_solid_mat(materials[name])
    originals = dict(active_mats)

    for _ in range(8):
        rects = [(name, m.width, m.height) for name, m in active_mats.items()]
        pad = 1
        packed = _pack_shelves(rects, 256, 256, pad=1)
        if packed is None:
            pad = 0
            packed = _pack_shelves(rects, 256, 256, pad=0)
        if packed is not None:
            break
        # The campaign's bosses have larger textures than the player skins.
        largest = max(active_mats, key=lambda name: active_mats[name].width * active_mats[name].height)
        active_mats[largest] = _halve_mat(active_mats[largest])
    if packed is None:
        raise ValueError(f"Fighter MATs ({len(rects)} textures) exceed 256x256 tpage 0 budget")

    page0 = bytearray(0x8000)
    full, scale = _full_page(packed, active_mats, originals, 256, pad)

    cluts: list[tuple[int, ...]] = []
    cluts_alt: list[tuple[int, ...]] = []
    placements: dict[str, AtlasPlacement] = {}

    # Quantize first <= 24 MATs into dedicated CLUTs 0..23
    ordered_names = sorted(active_mats.keys())
    for name in ordered_names:
        mat = active_mats[name]
        u0, v0 = packed[name]

        if len(cluts) < 24:
            indices, clut16 = quantize_mat_to_4bpp(mat)
            clut_idx = len(cluts)
            cluts.append(clut16)
            cluts_alt.append(tint_clut16(clut16, alt_tint_rgb))
        else:
            # Overflow fallback (>24 MATs): map onto closest existing CLUT
            clut_idx, indices = _map_mat_to_best_clut(mat, cluts)

        _blit_4bpp_tile(page0, indices, mat.width, mat.height, u0, v0, pad)
        placements[name] = AtlasPlacement(
            mat_name=name,
            tpage=0,
            clut_index=clut_idx,
            u0=u0,
            v0=v0,
            width=mat.width,
            height=mat.height,
            padded=(pad > 0),
        )

    # Pad body CLUTs to index 24 so weapons cleanly occupy 24..31
    opaque_black_clut = (0x8000,) * 16
    while len(cluts) < 24:
        cluts.append(opaque_black_clut)
        cluts_alt.append(opaque_black_clut)

    return bytes(page0), full.tobytes(), _tinted(full, alt_tint_rgb).tobytes(), scale, cluts, cluts_alt, placements


def _map_mat_to_best_clut(
    mat: MatTexture,
    cluts: list[tuple[int, ...]],
) -> tuple[int, bytes]:
    """Fallback mapper when >24 unique MATs are provided: picks lowest-error existing CLUT."""
    decoded = [[decode_psx16_to_rgba(hw) for hw in c] for c in cluts]
    rgba = mat.rgba
    npix = mat.width * mat.height
    best_ci = 0
    best_err = 1e30
    best_idx = bytearray(npix)
    for ci, pal in enumerate(decoded):
        err = 0.0
        tmp = bytearray(npix)
        for i in range(npix):
            o = i * 4
            r, g, b, a = rgba[o], rgba[o + 1], rgba[o + 2], rgba[o + 3]
            if a < 128:
                tmp[i] = 0
                continue
            bi = 0
            bd = 1e18
            for pi, (pr, pg, pb, pa) in enumerate(pal):
                if pa == 0:
                    continue
                d = (r - pr) ** 2 * 0.30 + (g - pg) ** 2 * 0.59 + (b - pb) ** 2 * 0.11
                if d < bd:
                    bd = d
                    bi = pi
            err += bd
            tmp[i] = bi
        if err < best_err:
            best_err = err
            best_ci = ci
            best_idx = tmp
    return best_ci, bytes(best_idx)


def _find_blade_orig_key(rig: TemplateRig) -> tuple[int, int] | None:
    """Return the (orig_tpage, orig_clut) used by lightsaber blade node 0x1014."""
    def search(node: ParsedBmdNode) -> tuple[int, int] | None:
        if node.id == 0x1014 and node.verts and node.groups:
            return (node.tpage, node.clut)
        for ch in node.children:
            res = search(ch)
            if res is not None:
                return res
        return None

    for subtrees in rig.attachments.values():
        for st in subtrees:
            res = search(st)
            if res is not None:
                return res
    return None


def _pack_weapon_atlas(
    rig: TemplateRig,
    saber_rgb: tuple[int, int, int] | None,
) -> tuple[bytes, list[tuple[int, ...]], dict[tuple[int, int], tuple[int, int, int, int, int]]]:
    """Pack template weapon tiles onto tpage 1 (256x128 usable!) using CLUTs 24..31.

    Returns (page1_4bpp, weapon_cluts_8, remap_table) where remap_table maps
    (orig_tpage, orig_clut) -> (dst_tpage=1, dst_clut, dst_u0, dst_v0, orig_u0_v0_packed)
    Actually returns (dst_tpage, dst_clut, du, dv) directly!
    """
    page1 = bytearray(0x8000)  # Full 32,768 B stored; only rows 0..127 uploaded to VRAM!
    opaque_black_clut = (0x8000,) * 16
    weapon_cluts: list[tuple[int, ...]] = []
    remap: dict[tuple[int, int], tuple[int, int, int, int]] = {}

    if not rig.weapon_tiles:
        return bytes(page1), [opaque_black_clut] * 8, remap

    blade_key = _find_blade_orig_key(rig) if (saber_rgb is not None and rig.template in ("ls", "dv")) else None
    rects = [(f"{tp}:{cl}", tile.width, tile.height) for (tp, cl), tile in sorted(rig.weapon_tiles.items())]

    # Pack strictly inside 256 x 128 (f_8001DD88 hardware height limit for P1/P2 tpage 1!)
    pad = 1
    packed = _pack_shelves(rects, 256, 128, pad=1)
    if packed is None:
        pad = 0
        packed = _pack_shelves(rects, 256, 128, pad=0)
    if packed is None:
        raise ValueError(f"Template {rig.template!r} weapon tiles exceed tpage 1 (256x128) budget")

    for (orig_tp, orig_cl), tile in sorted(rig.weapon_tiles.items()):
        if len(weapon_cluts) >= 8:
            raise ValueError(f"Template {rig.template!r} exceeds 8 weapon CLUT slots (24..31)")
        dst_clut = 24 + len(weapon_cluts)
        if blade_key is not None and (orig_tp, orig_cl) == blade_key and saber_rgb is not None:
            clut16 = build_saber_clut(saber_rgb)
        else:
            clut16 = tile.clut16
        weapon_cluts.append(clut16)

        u0, v0 = packed[f"{orig_tp}:{orig_cl}"]
        if v0 + tile.height > 128:
            raise ValueError(f"Weapon tile overflows tpage 1 v<=127 limit: v0={v0}, h={tile.height}")
        _blit_4bpp_tile(page1, tile.indices_4bpp, tile.width, tile.height, u0, v0, pad)
        # Delta to shift original UVs (tile.u0, tile.v0) -> (u0, v0)
        remap[(orig_tp, orig_cl)] = (1, dst_clut, u0 - tile.u0, v0 - tile.v0)

    while len(weapon_cluts) < 8:
        weapon_cluts.append(opaque_black_clut)

    return bytes(page1), weapon_cluts, remap


def _pack_jk_weapon_atlas(
    materials: dict[str, MatTexture],
) -> tuple[bytes, list[tuple[int, ...]], dict[str, AtlasPlacement], FullPage]:
    """Put a Jedi Knight weapon's textures on tpage 1 (256x128 of it are uploaded), with CLUTs 24..31.

    A gun has up to twelve small textures and there are eight palettes, so the ones closest in colour share.
    """
    mats = {name: _shrink_solid_mat(mat) for name, mat in materials.items()}
    originals = dict(mats)
    for _ in range(4):
        rects = [(name, m.width, m.height) for name, m in mats.items()]
        pad = 1
        packed = _pack_shelves(rects, 256, 128, pad=1)
        if packed is None:
            pad = 0
            packed = _pack_shelves(rects, 256, 128, pad=0)
        if packed is not None:
            break
        largest = max(mats, key=lambda name: mats[name].width * mats[name].height)
        mats[largest] = _halve_mat(mats[largest])
    if packed is None:
        raise ValueError("the weapon's textures do not fit on tpage 1")

    def mean(mat: MatTexture) -> tuple[float, float, float]:
        n = mat.width * mat.height
        return tuple(sum(mat.rgba[c::4]) / n for c in range(3))  # type: ignore[return-value]

    groups: list[list[str]] = [[name] for name in sorted(mats)]
    while len(groups) > 8:
        centres = [tuple(sum(mean(mats[n])[c] for n in g) / len(g) for c in range(3)) for g in groups]
        i, j = min(((i, j) for i in range(len(groups)) for j in range(i + 1, len(groups))),
                   key=lambda ij: sum((centres[ij[0]][c] - centres[ij[1]][c]) ** 2 for c in range(3))
                   * (len(groups[ij[0]]) + len(groups[ij[1]])))
        groups[i] += groups.pop(j)

    page = bytearray(0x8000)
    cluts: list[tuple[int, ...]] = []
    placements: dict[str, AtlasPlacement] = {}
    for group in groups:
        # One picture of all of the group's pixels gets the palette for them.
        pixels = b"".join(mats[name].rgba for name in group)
        indices, clut = quantize_mat_to_4bpp(MatTexture("+".join(group), len(pixels) // 4, 1, pixels))
        at = 0
        for name in group:
            mat = mats[name]
            count = mat.width * mat.height
            u0, v0 = packed[name]
            _blit_4bpp_tile(page, indices[at:at + count], mat.width, mat.height, u0, v0, pad)
            placements[name] = AtlasPlacement(name, 1, 24 + len(cluts), u0, v0, mat.width, mat.height, pad > 0)
            at += count
        cluts.append(clut)
    full, scale = _full_page(packed, mats, originals, 128, pad)
    whole = FullPage(full.tobytes(), scale, list(range(24, 24 + len(cluts))))
    cluts += [(0x8000,) * 16] * (8 - len(cluts))
    return bytes(page), cluts, placements, whole


def _halve_mat(mat: MatTexture) -> MatTexture:
    w, h = max(1, mat.width // 2), max(1, mat.height // 2)
    out = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            spots = [((y * 2 + dy) * mat.width + x * 2 + dx) * 4 for dy in (0, 1) for dx in (0, 1)
                     if y * 2 + dy < mat.height and x * 2 + dx < mat.width]
            for c in range(4):
                out[(y * w + x) * 4 + c] = sum(mat.rgba[o + c] for o in spots) // len(spots)
    return MatTexture(mat.name, w, h, bytes(out), mat.is_solid)


def _remap_attachment_subtree(
    node: ParsedBmdNode,
    remap: dict[tuple[int, int], tuple[int, int, int, int]],
) -> ParsedBmdNode:
    """Deep-copy an attachment subtree and remap its UVs/tpage/clut onto tpage 1."""
    cp = copy.deepcopy(node)

    def walk(nd: ParsedBmdNode) -> None:
        if nd.id in COSMETIC_STUB_IDS:
            return
        if nd.verts and nd.groups:
            key = (nd.tpage, nd.clut)
            if key in remap:
                dst_tp, dst_cl, du, dv = remap[key]
                nd.tpage = dst_tp
                nd.clut = dst_cl
                for grp in nd.groups:
                    if not (grp.flags & 0x0800):
                        continue
                    new_corners: list[tuple[int, int, int]] = []
                    for vi, u, v in grp.corners:
                        nu = _clamp_int(u + du, 0, 255)
                        nv = _clamp_int(v + dv, 0, 127)
                        new_corners.append((vi, nu, nv))
                    grp.corners = new_corners
        for ch in nd.children:
            walk(ch)

    walk(cp)
    return cp


def _normalize3(x: float, y: float, z: float) -> tuple[float, float, float]:
    m = math.sqrt(x * x + y * y + z * z)
    if m > 1e-8:
        return (x / m, y / m, z / m)
    return (0.0, 1.0, 0.0)


# Hips to head: one body, whatever the number of nodes it is cut into.
_TRUNK_BONES: frozenset[int] = frozenset({0x1000, 0x1008, 0x1009, 0x100A})


@dataclass(frozen=True)
class FittedSkeleton:
    """The joints that one fighter's model file gets, and the way from JK's body to them.

    The game takes every joint's place from the model file and only its rotation from the animation. So a
    fighter keeps the template's limbs, whose lengths its animations were made for, and has JK's own hips,
    shoulders, neck and head. All JK models share one skeleton, and it is not the template's: the neck sits
    farther back and the head joint lower. Heads hung on the template's joints float off their necks.

    From hips to shoulders the trunk is stretched and leant so that both of JK's joint pairs land on the
    template's; above the shoulders it is only moved. One map for all four trunk parts keeps them together
    exactly as they were modelled.
    """

    bone_pos: dict[int, tuple[int, int, int]]
    hip_y: float                    # the thigh joints, in JK's body and in the game's
    hip_y_tk: float
    hip_dz: float
    shoulder_y: float               # and the shoulders
    shoulder_y_tk: float
    shoulder_dz: float

    @property
    def rise(self) -> float:
        return (self.shoulder_y_tk - self.hip_y_tk) / (self.shoulder_y - self.hip_y)

    @property
    def lean(self) -> float:
        """How far z moves for each unit of JK height, between the hips and the shoulders."""
        return (self.shoulder_dz - self.hip_dz) / (self.shoulder_y - self.hip_y)

    def trunk_point(self, x: float, y: float, z: float) -> tuple[float, float, float]:
        """A point of JK's body to the game's; both from the pelvis joint, in game units."""
        if y >= self.shoulder_y:
            return (x, y - self.shoulder_y + self.shoulder_y_tk, z + self.shoulder_dz)
        if y <= self.hip_y:
            return (x, y - self.hip_y + self.hip_y_tk, z + self.hip_dz)
        up = y - self.hip_y
        return (x, self.hip_y_tk + up * self.rise, z + self.hip_dz + up * self.lean)

    def trunk_normal(self, y: float, n: tuple[float, float, float]) -> tuple[float, float, float]:
        if not self.hip_y < y < self.shoulder_y:
            return n
        return _normalize3(n[0], (n[1] - self.lean * n[2]) / self.rise, n[2])


def fit_skeleton(model: LoadedJkModel, rig: TemplateRig, base_scale: float) -> FittedSkeleton:
    """Work out one fighter's joints from JK's skeleton and the template's."""
    def jk(bone_id: int) -> tuple[float, float, float]:
        hip, joint = model.parts[0x1000].jk_joint_world_m, model.parts[bone_id].jk_joint_world_m
        return tuple((joint[i] - hip[i]) * base_scale for i in range(3))  # type: ignore[return-value]

    def tk(bone_id: int) -> tuple[int, int, int]:
        pelvis, joint = rig.bone_world[0x1000], rig.bone_world[bone_id]
        return (joint[0] - pelvis[0], joint[1] - pelvis[1], joint[2] - pelvis[2])

    def middle(of, pair: tuple[int, int], axis: int) -> float:
        return (of(pair[0])[axis] + of(pair[1])[axis]) * 0.5

    hips, shoulders = (0x1001, 0x1004), (0x100B, 0x100E)
    fitted = FittedSkeleton(
        bone_pos=dict(rig.bone_pos),
        hip_y=middle(jk, hips, 1), hip_y_tk=middle(tk, hips, 1), hip_dz=middle(tk, hips, 2) - middle(jk, hips, 2),
        shoulder_y=middle(jk, shoulders, 1), shoulder_y_tk=middle(tk, shoulders, 1),
        shoulder_dz=middle(tk, shoulders, 2) - middle(jk, shoulders, 2),
    )
    if fitted.shoulder_y - fitted.hip_y < 0.25 * base_scale or fitted.shoulder_y_tk <= fitted.hip_y_tk:
        raise ValueError(f"{model.slug}: shoulders are not above the hips")

    chest = tk(0x1008)
    neck, head = jk(0x1009), jk(0x100A)
    neck_tk = fitted.trunk_point(*neck)
    pos = fitted.bone_pos
    for bone_id in hips:                                    # JK's width, the template's height and depth
        pos[bone_id] = (round(jk(bone_id)[0]), rig.bone_pos[bone_id][1], rig.bone_pos[bone_id][2])
    for bone_id in shoulders:
        pos[bone_id] = (round(jk(bone_id)[0]) - chest[0], rig.bone_pos[bone_id][1], rig.bone_pos[bone_id][2])
    pos[0x1009] = tuple(round(neck_tk[i]) - chest[i] for i in range(3))  # type: ignore[assignment]
    pos[0x100A] = tuple(round(head[i] - neck[i]) for i in range(3))  # type: ignore[assignment]
    return fitted


def _fit_trunk_verts(
    bone_id: int,
    part: MeshPart,
    model: LoadedJkModel,
    rig: TemplateRig,
    base_scale: float,
    skeleton: FittedSkeleton,
) -> tuple[list[tuple[int, int, int]], list[tuple[float, float, float]]]:
    """Bring pelvis, chest, neck or head to its joint; neck and head keep their shape."""
    hip, joint = model.parts[0x1000].jk_joint_world_m, part.jk_joint_world_m
    at = tuple((joint[i] - hip[i]) * base_scale for i in range(3))
    if bone_id in (0x1009, 0x100A):
        return [tuple(round(c * base_scale) for c in v) for v in part.verts], list(part.normals)
    chest = (0, 0, 0)
    if bone_id == 0x1008:
        chest = tuple(rig.bone_world[0x1008][i] - rig.bone_world[0x1000][i] for i in range(3))
    out_verts: list[tuple[int, int, int]] = []
    out_norms: list[tuple[float, float, float]] = []
    for v, n in zip(part.verts, part.normals):
        x, y, z = (at[i] + v[i] * base_scale for i in range(3))
        moved = skeleton.trunk_point(x, y, z)
        out_verts.append(tuple(round(moved[i]) - chest[i] for i in range(3)))
        out_norms.append(skeleton.trunk_normal(y, n))
    return out_verts, out_norms


def _retarget_part_verts(
    bone_id: int,
    part: MeshPart,
    rig: TemplateRig,
    base_scale: float,
) -> tuple[list[tuple[int, int, int]], list[tuple[float, float, float]]]:
    """Fit one limb part's local vertices & normals onto its TK template bone."""
    verts = part.verts
    norms = part.normals
    if not verts:
        return [], []

    sx = base_scale
    sy = base_scale
    sz = base_scale
    shear_axis = -1
    shear_sign = 1
    shear_len = 1.0
    shear_vec = (0.0, 0.0, 0.0)

    if bone_id in _LIMB_SEGMENTS:
        child_id, ax, sgn = _LIMB_SEGMENTS[bone_id]
        cx, cy, cz = rig.bone_pos[child_id]
        tk_len = abs((cx, cy, cz)[ax])
        # Determine JK segment extent along this bone's primary axis
        jk_len = 0.0
        if part.jk_child_joint_world_m is not None:
            # Use Euclidean distance between JK joint and child joint (invariant to T-pose rotation)
            dx = part.jk_child_joint_world_m[0] - part.jk_joint_world_m[0]
            dy = part.jk_child_joint_world_m[1] - part.jk_joint_world_m[1]
            dz = part.jk_child_joint_world_m[2] - part.jk_joint_world_m[2]
            jk_len = math.sqrt(dx * dx + dy * dy + dz * dz)
        if jk_len < 1e-4:
            ext = max((v[ax] * sgn for v in verts), default=0.0)
            jk_len = max(ext, 0.05)
        ax_scale = _clamp_f(tk_len / jk_len, base_scale * 0.68, base_scale * 1.48)
        if ax == 0:
            sx = ax_scale
            shear_vec = (0.0, float(cy), float(cz))
        else:
            sy = ax_scale
            shear_vec = (float(cx), 0.0, float(cz))
        shear_axis = ax
        shear_sign = sgn
        shear_len = jk_len

    sy_neg: float | None = None
    if bone_id in (0x1003, 0x1006):  # R_FOOT / L_FOOT — flush ankle (oy=0) + exact sole Y=0!
        foot_world_y = rig.bone_world[bone_id][1]
        min_y = min((v[1] for v in verts), default=-0.072)
        if min_y < -0.01:
            # Scale only the ankle-to-sole span (vy < 0) so the top ankle collar (vy >= 0)
            # stays tucked snugly into the shin with zero detachment gap while sole lands at Y=0.
            sy_neg = _clamp_f(foot_world_y / abs(min_y), base_scale * 0.75, base_scale * 2.50)

    out_verts: list[tuple[int, int, int]] = []
    out_norms: list[tuple[float, float, float]] = []
    inv_sx = 1.0 / sx if abs(sx) > 1e-6 else 1.0
    inv_sz = 1.0 / sz if abs(sz) > 1e-6 else 1.0

    for (vx, vy, vz), (nx, ny, nz) in zip(verts, norms):
        eff_sy = sy_neg if (sy_neg is not None and vy < 0.0) else sy
        inv_sy = 1.0 / eff_sy if abs(eff_sy) > 1e-6 else 1.0
        px = vx * sx
        py = vy * eff_sy
        pz = vz * sz
        if shear_axis >= 0:
            t = _clamp_f(((vx, vy, vz)[shear_axis] * shear_sign) / shear_len, 0.0, 1.0)
            px += t * shear_vec[0]
            py += t * shear_vec[1]
            pz += t * shear_vec[2]
        out_verts.append((
            _clamp_int(int(round(px)), -32768, 32767),
            _clamp_int(int(round(py)), -32768, 32767),
            _clamp_int(int(round(pz)), -32768, 32767),
        ))
        out_norms.append(_normalize3(nx * inv_sx, ny * inv_sy, nz * inv_sz))

    return out_verts, out_norms


def _uv_to_px(u: float, v: float, pl: AtlasPlacement) -> tuple[int, int]:
    """Convert normalized top-down [0, 1] UVs to integer PSX atlas texels strictly inside tile."""
    uc = _clamp_f(u, 0.0, 1.0)
    vc = _clamp_f(v, 0.0, 1.0)
    pu = pl.u0 + int(round(uc * (pl.width - 1)))
    pv = pl.v0 + int(round(vc * (pl.height - 1)))
    return (
        _clamp_int(pu, pl.u0, pl.u0 + pl.width - 1),
        _clamp_int(pv, pl.v0, pl.v0 + pl.height - 1),
    )


def _split_part_into_mesh_chunks(
    bone_id: int,
    verts: list[tuple[int, int, int]],
    norms: list[tuple[float, float, float]],
    tris: list[TriFace],
    placements: dict[str, AtlasPlacement],
    *,
    preserve_winding: bool = False,
) -> list[tuple[int, int, list[tuple[int, int, int]], list[int], list[ParsedPolyGroup]]]:
    """Group faces by MAT and split into <=66-vert chunks ready for BMD nodes.

    Returns list of (tpage, clut_index, chunk_verts, chunk_packed_normals, groups).
    """
    if not tris:
        return []

    by_mat: dict[str, list[TriFace]] = {}
    for tri in tris:
        by_mat.setdefault(tri.mat_name, []).append(tri)

    chunks: list[tuple[int, int, list[tuple[int, int, int]], list[int], list[ParsedPolyGroup]]] = []

    for mat_name in sorted(by_mat.keys()):
        pl = placements[mat_name]
        mat_tris = by_mat[mat_name]

        # Partition triangles into batches whose unique vertex count <= BMD_MAX_VERTS_PER_NODE (66)
        batches: list[list[TriFace]] = []
        cur_tris: list[TriFace] = []
        cur_vset: set[int] = set()
        for tri in mat_tris:
            needed = cur_vset | set(tri.verts)
            if len(needed) > BMD_MAX_VERTS_PER_NODE and cur_tris:
                batches.append(cur_tris)
                cur_tris = [tri]
                cur_vset = set(tri.verts)
            else:
                cur_tris.append(tri)
                cur_vset = needed
        if cur_tris:
            batches.append(cur_tris)

        for batch in batches:
            vmap: dict[int, int] = {}
            c_verts: list[tuple[int, int, int]] = []
            c_norms_f: list[tuple[float, float, float]] = []
            c_norms_p: list[int] = []

            def intern(orig_vi: int) -> int:
                idx = vmap.get(orig_vi)
                if idx is None:
                    idx = len(c_verts)
                    vmap[orig_vi] = idx
                    c_verts.append(verts[orig_vi])
                    nf = norms[orig_vi]
                    c_norms_f.append(nf)
                    c_norms_p.append(pack_bmd_normal(nf[0], nf[1], nf[2]))
                return idx

            single_corners: list[tuple[int, int, int]] = []
            double_corners: list[tuple[int, int, int]] = []

            for tri in batch:
                i0 = intern(tri.verts[0])
                i1 = intern(tri.verts[1])
                i2 = intern(tri.verts[2])
                uv0 = _uv_to_px(tri.uvs[0][0], tri.uvs[0][1], pl)
                uv1 = _uv_to_px(tri.uvs[1][0], tri.uvs[1][1], pl)
                uv2 = _uv_to_px(tri.uvs[2][0], tri.uvs[2][1], pl)

                # TK normally expects the cross product to follow the lighting
                # normals. On the PC loader, opposing faces share those normals.
                # Flipping one to match makes both disappear from the same side.
                if not tri.double_sided and not preserve_winding:
                    a, b, c = c_verts[i0], c_verts[i1], c_verts[i2]
                    ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
                    ac = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
                    cr = (
                        ab[1] * ac[2] - ab[2] * ac[1],
                        ab[2] * ac[0] - ab[0] * ac[2],
                        ab[0] * ac[1] - ab[1] * ac[0],
                    )
                    n0, n1, n2 = c_norms_f[i0], c_norms_f[i1], c_norms_f[i2]
                    dot = cr[0] * (n0[0] + n1[0] + n2[0]) + cr[1] * (n0[1] + n1[1] + n2[1]) + cr[2] * (n0[2] + n1[2] + n2[2])
                    if dot < 0.0:
                        i1, i2 = i2, i1
                        uv1, uv2 = uv2, uv1
                corners = double_corners if tri.double_sided else single_corners
                corners.extend([(i0, *uv0), (i1, *uv1), (i2, *uv2)])

            # Pad vertex count to a multiple of 3 (required by GTE RTPT triplet loader)
            while len(c_verts) % 3 != 0:
                c_verts.append(c_verts[0])
                c_norms_p.append(c_norms_p[0])

            groups: list[ParsedPolyGroup] = []
            if single_corners:
                np_s = len(single_corners) // 3
                groups.append(ParsedPolyGroup(flags=0x0B00, num_polys=np_s, num_indices=np_s * 3, corners=single_corners))
            if double_corners:
                np_d = len(double_corners) // 3
                groups.append(ParsedPolyGroup(flags=0x4B00, num_polys=np_d, num_indices=np_d * 3, corners=double_corners))

            chunks.append((pl.tpage, pl.clut_index, c_verts, c_norms_p, groups))

    return chunks


SHADOW_BOX_MAX = 1000              # the game sorts a shadow's quad by its farthest corner: a longer one ends up under the floor


def _build_shadow_box_mesh(
    pts: Sequence[tuple[int, int, int]],
    axes: tuple[tuple[float, float, float], ...] | None = None,
) -> tuple[list[tuple[int, int, int]], list[int], list[ParsedPolyGroup]]:
    """Build a shadow prism from the points' extents: 8 corners and 6 quads (flags=0x1C00).

    With `axes` (a turn, its columns the box's own directions) the box lies along them and not along the bone's.
    One that is too long is made of two or four, side by side.
    """
    if axes is not None and pts:
        own = [tuple(round(sum(axes[k][i] * p[k] for k in range(3))) for i in range(3)) for p in pts]
        verts, norms, groups = _build_shadow_box_mesh(own)  # type: ignore[arg-type]
        return ([tuple(round(sum(axes[i][k] * v[k] for k in range(3))) for i in range(3)) for v in verts],  # type: ignore
                norms, groups)
    if not pts:
        return [], [], []
    ends = []
    for i in range(3):
        low, high = min(p[i] for p in pts), max(p[i] for p in pts)
        ends.append((low, high) if low != high else (low - 8, high + 8))    # no box without thickness
    halved = [i for i in sorted(range(3), key=lambda i: ends[i][0] - ends[i][1]) if ends[i][1] - ends[i][0] > SHADOW_BOX_MAX][:2]
    boxes = [ends]
    for i in halved:
        middle = (ends[i][0] + ends[i][1]) // 2
        boxes = [[half if k == i else box[k] for k in range(3)] for box in boxes
                 for half in ((ends[i][0], middle), (middle, ends[i][1]))]

    # 6 quads in PSX Z-strip order (TL, TR, BL, BR) with outward facing (v1-v0)x(v2-v0) . n < 0
    quads = (
        (6, 7, 4, 5),  # +Z front:  (7-6)=(+X), (4-6)=(-Y) -> (+X)x(-Y) = -Z (opposite +Z)
        (3, 2, 1, 0),  # -Z back:   (2-3)=(-X), (1-3)=(-Y) -> (-X)x(-Y) = +Z (opposite -Z)
        (2, 6, 0, 4),  # -X right:  (6-2)=(+Z), (0-2)=(-Y) -> (+Z)x(-Y) = +X (opposite -X)
        (7, 3, 5, 1),  # +X left:   (3-7)=(-Z), (5-7)=(-Y) -> (-Z)x(-Y) = -X (opposite +X)
        (2, 3, 6, 7),  # +Y top:    (3-2)=(+X), (6-2)=(+Z) -> (+X)x(+Z) = -Y (opposite +Y)
        (4, 5, 0, 1),  # -Y bottom: (5-4)=(+X), (0-4)=(-Z) -> (+X)x(-Z) = +Y (opposite -Y)
    )
    verts, corners = [], []
    for x, y, z in boxes:
        first = len(verts)
        verts += [(x[k & 1], y[k >> 1 & 1], z[k >> 2]) for k in range(8)]
        corners += [(first + k, 0, 0) for quad in quads for k in quad]
    verts += [(0, 0, 0)] * (-len(verts) % 3)                                # the game takes them by threes
    group = ParsedPolyGroup(flags=0x1C00, num_polys=len(corners) // 4, num_indices=len(corners), corners=corners)
    return verts, [pack_bmd_normal(0.0, 1.0, 0.0)] * len(verts), [group]


def serialize_bmd(
    model_name: str,
    cluts: Sequence[tuple[int, ...]] | None,
    tpages: Sequence[bytes] | None,
    root: ParsedBmdNode,
) -> bytes:
    """Serialize a ParsedBmdNode tree + optional CLUTs & 4bpp tpages into binary .bmd."""
    out = bytearray()
    if cluts is None and tpages is None:
        # Shadow *S.bmd: no CLUT or texture sections
        out += struct.pack("<III", 0, 0, 12)
    else:
        assert cluts is not None and tpages is not None
        if len(cluts) % 16 != 0 or not (16 <= len(cluts) <= 32):
            raise ValueError(f"CLUT count must be 16 or 32, got {len(cluts)}")
        nblocks = len(cluts) // 16
        clut_off = 12
        tex_off = clut_off + 4 + nblocks * 512
        model_off = tex_off + 4 + len(tpages) * 0x8000
        out += struct.pack("<III", clut_off, tex_off, model_off)
        out += struct.pack("<HH", nblocks, 0)
        for clut16 in cluts:
            if len(clut16) != 16:
                raise ValueError(f"Each CLUT must have 16 entries, got {len(clut16)}")
            out += struct.pack("<16H", *clut16)
        out += struct.pack("<HH", len(tpages), 0)  # depth_flag = 0 (4bpp mandatory!)
        for page in tpages:
            if len(page) != 0x8000:
                raise ValueError(f"Each 4bpp tpage must be 32768 bytes, got {len(page)}")
            out += page

    name_bytes = model_name.encode("ascii", "replace")[:15].ljust(16, b"\x00")
    out += name_bytes

    def emit_node(nd: ParsedBmdNode) -> None:
        nv = len(nd.verts)
        if nv % 3 != 0 or nv > BMD_MAX_VERTS_PER_NODE:
            raise ValueError(f"Node 0x{nd.id:04X} invalid num_verts={nv} (must be %3==0 and <=66)")
        if len(nd.normals) != nv:
            raise ValueError(f"Node 0x{nd.id:04X} normals length {len(nd.normals)} != {nv}")
        out.extend(struct.pack("<I", nd.id))
        out.extend(struct.pack("<hhhh", nd.pos[0], nd.pos[1], nd.pos[2], 0))
        out.extend(struct.pack("<I", len(nd.children)))
        out.extend(struct.pack("<BBH", nd.tpage, nd.abr, nd.clut))
        out.extend(struct.pack("<I", nv))
        for i in range(0, nv, 3):
            out.extend(pack_vert_triplet(nd.verts[i], nd.verts[i + 1], nd.verts[i + 2]))
        if nv:
            out.extend(struct.pack(f"<{nv}I", *nd.normals))
        out.extend(struct.pack("<I", len(nd.groups)))
        for grp in nd.groups:
            out.extend(struct.pack("<IHH", grp.flags, grp.num_polys, grp.num_indices))
            if grp.flags & 0x0800:
                if len(grp.corners) != grp.num_indices:
                    raise ValueError(
                        f"Node 0x{nd.id:04X} group corners {len(grp.corners)} != num_indices {grp.num_indices}"
                    )
                for vi, u, v in grp.corners:
                    out.extend(struct.pack("<hBB", vi, u, v))
        for ch in nd.children:
            emit_node(ch)

    emit_node(root)
    return bytes(out)


def validate_bmd(data: bytes, is_shadow: bool = False) -> dict[str, int]:
    """Round-trip parse and strictly validate every OpenTerasKasi .bmd engine invariant."""
    max_sz = SHADOW_MAX_SIZE if is_shadow else BMD_MAX_SIZE
    if len(data) > max_sz:
        raise ValueError(f"BMD size {len(data)} exceeds limit {max_sz} bytes")

    _name, cluts, tpages, depth_flag, root, end_off = parse_bmd_bytes(data)
    if end_off > len(data):
        raise ValueError(f"BMD parse overrun: end_off={end_off} > len={len(data)}")

    if not is_shadow:
        if depth_flag != 0:
            raise ValueError(f"Unsafe depth_flag={depth_flag}; 4bpp (0) is mandatory")
        if not (1 <= len(tpages) <= 2):
            raise ValueError(f"Invalid num_tpages={len(tpages)}")
        if len(cluts) not in (16, 32):
            raise ValueError(f"Invalid num_cluts={len(cluts)} (expected 16 or 32)")

    stats = {
        "bytes": len(data),
        "num_nodes": 0,
        "num_verts": 0,
        "num_polys": 0,
        "max_node_verts": 0,
    }
    seen_bones: set[int] = set()

    def walk(nd: ParsedBmdNode) -> None:
        stats["num_nodes"] += 1
        if nd.id in BODY_BONE_IDS:
            seen_bones.add(nd.id)
        nv = len(nd.verts)
        if nv % 3 != 0 or nv > BMD_MAX_VERTS_PER_NODE:
            raise ValueError(f"Node 0x{nd.id:04X} has invalid nv={nv}")
        stats["num_verts"] += nv
        if nv > stats["max_node_verts"]:
            stats["max_node_verts"] = nv

        has_geo = any((g.flags & 0x0800) and g.num_polys > 0 for g in nd.groups)
        if has_geo and not is_shadow:
            if nd.tpage >= len(tpages):
                raise ValueError(f"Node 0x{nd.id:04X} tpage={nd.tpage} >= {len(tpages)}")
            if nd.clut >= len(cluts):
                raise ValueError(f"Node 0x{nd.id:04X} clut={nd.clut} >= {len(cluts)}")
            # Check unit normal lengths strictly on our emitted body nodes (<= 0x1010);
            # retail transplanted weapon nodes (>= 0x1011) occasionally have non-unit or
            # unreferenced padding normals from the original LucasArts exporter.
            if nd.id <= 0x1010:
                ref_vi = {vi for grp in nd.groups if (grp.flags & 0x0800) for vi, _, _ in grp.corners}
                for vi in ref_vi:
                    w = nd.normals[vi]
                    nx, ny, nz = unpack_bmd_normal(w)
                    mag = math.sqrt(nx * nx + ny * ny + nz * nz)
                    if not (0.95 <= mag <= 1.05):
                        raise ValueError(f"Node 0x{nd.id:04X} v{vi} non-unit normal mag={mag:.4f} (w=0x{w:08X})")

        for grp in nd.groups:
            stats["num_polys"] += grp.num_polys
            if not (grp.flags & 0x0800):
                continue
            expected_step = 4 if (grp.flags & 0x0400) else 3
            if grp.num_indices != grp.num_polys * expected_step:
                raise ValueError(
                    f"Node 0x{nd.id:04X} num_indices={grp.num_indices} != {grp.num_polys}*{expected_step}"
                )
            for vi, u, v in grp.corners:
                if not (0 <= vi < nv):
                    raise ValueError(f"Node 0x{nd.id:04X} corner vert_idx={vi} out of range [0, {nv})")
                if not is_shadow and nd.tpage == 1 and v > 127:
                    raise ValueError(f"Node 0x{nd.id:04X} on tpage 1 has v={v} > 127 (VRAM clipped!)")
            if is_shadow and grp.flags != 0x1C00:
                raise ValueError(f"Shadow node 0x{nd.id:04X} expected flags=0x1C00, got 0x{grp.flags:04X}")

        for ch in nd.children:
            walk(ch)

    walk(root)

    missing_bones = BODY_BONE_IDS - seen_bones
    if missing_bones:
        raise ValueError(f"BMD missing required core bones: {[hex(b) for b in sorted(missing_bones)]}")
    if stats["num_nodes"] > BMD_MAX_NODES_SAFE:
        raise ValueError(f"BMD node count {stats['num_nodes']} exceeds safe pool limit {BMD_MAX_NODES_SAFE}")
    if not is_shadow and stats["num_polys"] > BMD_MAX_POLYS_SAFE:
        raise ValueError(f"BMD poly count {stats['num_polys']} exceeds safe pool limit {BMD_MAX_POLYS_SAFE}")
    return stats


def own_rig(model: LoadedJkModel, rig: TemplateRig, units: float) -> TemplateRig:
    """The template's rig with the proportions of this body: Gorc's shoulders, Pic's legs."""
    def world(bone_id: int) -> tuple[int, int, int]:
        x, y, z = model.parts[0x1008 if bone_id == 0x1007 and bone_id not in model.parts else bone_id].jk_joint_world_m
        hip = model.parts[0x1000].jk_joint_world_m
        return (round((x - hip[0]) * units), round(y * units), round((z - hip[2]) * units))

    places = {bone_id: world(bone_id) for bone_id in rig.bone_world if bone_id in BODY_BONE_IDS}
    pos = dict(rig.bone_pos)
    pos[0x1000] = places[0x1000]
    for bone_id, children in BODY_TREE_CHILDREN.items():
        for child in children:
            pos[child] = tuple(places[child][i] - places[bone_id][i] for i in range(3))  # type: ignore[assignment]
    return replace(rig, bone_pos=pos, bone_world={**rig.bone_world, **places})


def _saber_nodes(
    saber: SaberMesh,
    rig: TemplateRig,
    units: float,
) -> tuple[bytes, list[tuple[int, ...]], list[tuple[int, ...]], dict[int, list[ParsedBmdNode]], FullPage]:
    """Jedi Knight's lightsaber in the place of the template's: page 1, its palettes for both costumes, bone -> nodes.

    The template's program draws the blade, hides it and strikes with it by the joints 0x1011 to 0x1014, so those
    stay. Its blade is stretched to the length and width in Jedi Knight's scripts and has the colors of the textures there.
    Joint 0x1011 is where Jedi Knight's blade begins, so that a hilt lies in the hand as it does there.
    """
    key = _find_blade_orig_key(rig)
    if key is None:
        raise ValueError(f"template {rig.template!r} has no blade")
    tile = rig.weapon_tiles[key]
    blade_mat = MatTexture("#blade", tile.width, tile.height, bytes((255, 0, 255, 255)) * (tile.width * tile.height))
    page_bytes, cluts, placements, whole = _pack_jk_weapon_atlas({**saber.materials, "#blade": blade_mat})
    whole.cluts.remove(placements["#blade"].clut_index)     # that one is the game's own picture in a color of ours
    page = bytearray(page_bytes)
    spot = placements["#blade"]
    if (spot.width, spot.height) != (tile.width, tile.height):
        raise ValueError("the hilt's textures leave no room for the blade's")
    _blit_4bpp_tile(page, tile.indices_4bpp, tile.width, tile.height, spot.u0, spot.v0, 0)
    alt = list(cluts)
    cluts[spot.clut_index - 24], alt[spot.clut_index - 24] = saber.palettes
    remap = {key: (1, spot.clut_index, spot.u0 - tile.u0, spot.v0 - tile.v0)}

    found: dict[int, tuple[int, ParsedBmdNode]] = {}

    def search(node: ParsedBmdNode, bone_id: int) -> None:
        if node.id in (0x1011, 0x1014, 0x3000):
            found[node.id] = (bone_id, node)
        for child in node.children:
            search(child, bone_id)

    for bone_id, attachments in rig.attachments.items():
        for attachment in attachments:
            search(attachment, bone_id)
    blade = _remap_attachment_subtree(found[0x1014][1], remap)

    def grip(at: tuple[float, float, float]) -> tuple[int, int, int]:
        return (round(at[0] * units), round(at[1] * units), round(at[2] * units * saber.saber.size))

    in_hand, in_other = grip(saber.grip), grip(saber.second_grip)
    units *= saber.saber.size
    start, end = min(v[2] for v in blade.verts), max(v[2] for v in blade.verts)
    front = max(v[2] for v in saber.hilt.verts) * units - 40.0
    tip = saber.saber.length * JKU_TO_METERS * units
    stretch, wide = (tip - front) / (end - start), 1.0 + 0.6 * (saber.saber.base / 0.003 - 1.0)

    def along(v: tuple[int, int, int]) -> tuple[int, int, int]:
        return (round(v[0] * wide), round(v[1] * wide), round(front + (v[2] - start) * stretch))

    blade.verts = [along(v) for v in blade.verts]
    for child in blade.children:
        child.pos = along(child.pos)

    def hilt(part: MeshPart, node_id: int) -> list[tuple]:
        verts = [(round(x * units), round(y * units), round(z * units)) for x, y, z in part.verts]
        return _split_part_into_mesh_chunks(node_id, verts, part.normals, part.tris, placements)

    held = ParsedBmdNode(0x1011, in_hand, 0, 0, 0, 0, [], [], [], [])
    hang_mesh(held, hilt(saber.hilt, 0x1011), 0x0011)
    held.children.append(blade)
    belt_bone, belt = found[0x3000]
    stowed = ParsedBmdNode(0x3000, belt.pos, 0, 0, 0, 0, [], [], [], [])
    middle = [(round(z * units), round(x * units), round(y * units)) for x, y, z in saber.hilt.verts]
    low = min(v[0] for v in middle)
    normals = [(z, x, y) for x, y, z in saber.hilt.normals]
    hang_mesh(stowed, _split_part_into_mesh_chunks(0x3000, [(x - low, y - 200, z + 10) for x, y, z in middle], normals,
                                                   saber.hilt.tris, placements), 0x2000)
    nodes = {0x1010 if saber.saber.left else 0x100D: [held], belt_bone: [stowed]}
    if saber.second is not None:
        # The other blade is not the program's: its pictures come and go with joints 0x11 and 0x14, and 0x1016 and
        # 0x1017 are there for src/roster_moves.c to strike with.
        other = ParsedBmdNode(0x1015, in_other, 0, 0, 0, 0, [], [], [], [])
        hang_mesh(other, hilt(saber.second, 0x1015), 0x0011)
        for child in other.children:
            child.id = 0x0011
        if other.verts:
            other.children.insert(0, ParsedBmdNode(0x0011, (0, 0, 0), other.pad, other.tpage, other.abr, other.clut, other.verts,
                                                   other.normals, other.groups, []))
            other.verts, other.normals, other.groups, other.tpage, other.clut = [], [], [], 0, 0
        other.children.append(ParsedBmdNode(0x0014, (0, 0, 0), blade.pad, blade.tpage, blade.abr, blade.clut, list(blade.verts),
                                            list(blade.normals), copy.deepcopy(blade.groups), []))
        marks = {child.id: child.pos for child in blade.children}
        other.children += [ParsedBmdNode(0x1016, marks[0x1012], 0, 0, 0, 0, [], [], [], []),
                           ParsedBmdNode(0x1017, marks[0x1013], 0, 0, 0, 0, [], [], [], [])]
        nodes.setdefault(0x1010, []).append(other)
    return bytes(page), cluts, alt, nodes, whole


def _jk_weapon_nodes(
    weapon: WeaponMesh,
    hold: str,
    template: str,
    units: float,
    placements: dict[str, AtlasPlacement],
    *,
    preserve_winding: bool,
) -> tuple[dict[int, list[ParsedBmdNode]], dict[int, tuple[tuple[float, float, float], ...]]]:
    """The gun in the palm and the one that is put away: bone -> nodes, and node id -> how its box lies."""
    held_axes = gun_axes(*HOLDS[template])
    verts, normals = turned(weapon, held_axes, units)
    chunks = _split_part_into_mesh_chunks(0x1011, verts, normals, weapon.part.tris, placements, preserve_winding=preserve_winding)
    held_node = held(weapon, template, units, chunks)
    away = weapon.stowed or weapon
    bone, place, axes = stowed_place(away, hold, units)
    verts, normals = turned(away, axes, units)
    # A side has 32 joints at most, and a part with 0x2000 in its number counts as one. So the gun's further parts
    # go by a joint of their own, 0x101F, which src/roster_moves.c lets come and go with the gun.
    stowed = ParsedBmdNode(0x3000, place, 0, 0, 0, 0, [], [], [], [ParsedBmdNode(0x101F, (0, 0, 0), 0, 0, 0, 0, [], [], [], [])])
    chunks = _split_part_into_mesh_chunks(0x3000, verts, normals, away.part.tris, placements, preserve_winding=preserve_winding)
    hang_mesh(stowed, chunks, 0x001F)
    return {0x100D: [held_node], bone: [stowed]}, {0x1011: held_axes, 0x3000: axes}


def build_fighter_bmds(
    model: LoadedJkModel,
    spec: FighterSpec,
    rig: TemplateRig,
    weapon: WeaponMesh | None = None,
    hold: str = "rifle",
    saber: SaberMesh | None = None,
) -> BuiltFighterBmd:
    """Build validated model.bmd, model2.bmd, and shadow.bmd for one fighter.

    With `weapon` he carries that instead of what the template has in its hand and on its back.
    """
    # Collect all actually referenced material names across all parts
    used_mats_set: set[str] = set()
    body = BODY_BONE_IDS
    cloth = 0x1000 | CLOTH_JOINT
    if cloth in model.parts:
        body = body | {cloth}
    for bone_id, part in model.parts.items():
        if bone_id in body:
            for tri in part.tris:
                used_mats_set.add(tri.mat_name)
    used_mats = sorted(used_mats_set)

    # 1. Pack fighter body MATs onto tpage 0 (CLUTs 0..23)
    page0, rgba0, rgba0_alt, scale0, cluts_body, cluts_body_alt, placements = _pack_fighter_atlas(
        model.materials, used_mats, spec.alt_tint_rgb
    )

    # The skin packs' bodies are scaled to the template's hips; the campaign's characters keep their size.
    jk_pelvis_y = model.pelvis_y_m if model.pelvis_y_m > 0.1 and not spec.own_body else 1.022
    base_scale = (1720.0 / jk_pelvis_y) * spec.scale_mul
    if spec.own_body:
        rig = own_rig(model, rig, base_scale)

    # 2. Pack the weapons onto tpage 1 (v <= 127, CLUTs 24..31)
    saber_nodes: dict[int, list[ParsedBmdNode]] = {}
    cluts_wep_alt: list[tuple[int, ...]] = []
    weapon_page: FullPage | None = None
    if saber is not None:
        page1, cluts_wep, cluts_wep_alt, saber_nodes, weapon_page = _saber_nodes(saber, rig, 1720.0 / 1.022 * spec.scale_mul)
        weapon_placements: dict[str, AtlasPlacement] = {}
        wep_remap = {}
    elif weapon is None:
        page1, cluts_wep, wep_remap = _pack_weapon_atlas(rig, spec.saber_rgb)
        weapon_placements = {}
    else:
        page1, cluts_wep, weapon_placements, weapon_page = _pack_jk_weapon_atlas(
            {**(weapon.stowed.materials if weapon.stowed else {}), **weapon.materials})
        wep_remap = {}

    cluts_full = cluts_body + cluts_wep
    cluts_full_alt = cluts_body_alt + (cluts_wep_alt or cluts_wep)

    # 3. Retarget every JK body part onto the template skeleton
    skeleton = fit_skeleton(model, rig, base_scale)

    fitted_verts: dict[int, list[tuple[int, int, int]]] = {}
    fitted_chunks: dict[int, list[tuple[int, int, list[tuple[int, int, int]], list[int], list[ParsedPolyGroup]]]] = {}
    used_body_cluts_set: set[int] = set()

    from_pc = spec.source_game == "sote"
    moving_parts: dict[int, ParsedBmdNode] = {}
    for bone_id in sorted(body):
        part = model.parts.get(bone_id)
        if part is None or not part.verts or not part.tris:
            continue
        if from_pc and spec.own_body:
            # These joints already carry the part's exact transform. Fitting a
            # second time can distort boots, armour plates and rigid hardware.
            v_i16 = [tuple(round(c * base_scale) for c in v) for v in part.verts]
            n_f = list(part.normals)
        elif bone_id in _TRUNK_BONES:
            v_i16, n_f = _fit_trunk_verts(bone_id, part, model, rig, base_scale, skeleton)
        else:
            v_i16, n_f = _retarget_part_verts(bone_id, part, rig, base_scale)
        fitted_verts[bone_id] = v_i16
        tris = part.tris
        if bone_id == cloth:
            parent = JK_NODE_TO_TK_BONE[CLOTH_PARENTS[part.jk_node_name]]
            origin = model.parts[parent].jk_joint_world_m
            offset = tuple(round((x - y) * base_scale) for x, y in zip(part.jk_joint_world_m, origin))
            (tp, cl, cv, cn, cg), = _split_part_into_mesh_chunks(bone_id, v_i16, n_f, tris, placements,
                                                                  preserve_winding=from_pc)
            moving_parts[parent] = ParsedBmdNode(bone_id, offset, 0, tp, 0, cl, cv, cn, cg, [])
            used_body_cluts_set.add(cl)
            continue
        if spec.id == "loader_droid" and bone_id in (0x100C, 0x100F):
            # Only the inner sleeve on this bone uses 644. It needs its own
            # joint: a static chunk is appended to the housing's draw matrix.
            from .loader import SLEEVES
            tube = [t for t in tris if t.mat_name == "sote0644"]
            tris = [t for t in tris if t.mat_name != "sote0644"]
            (tp, cl, cv, cn, cg), = _split_part_into_mesh_chunks(bone_id, v_i16, n_f, tube, placements,
                                                                  preserve_winding=from_pc)
            moving_parts[bone_id] = ParsedBmdNode(id=0x1000 | SLEEVES[bone_id & 0xFFF],
                                                  pos=(0, 0, 0), pad=0, tpage=tp, abr=0, clut=cl,
                                                  verts=cv, normals=cn, groups=cg, children=[])
            used_body_cluts_set.add(cl)
        chunks = _split_part_into_mesh_chunks(bone_id, v_i16, n_f, tris, placements, preserve_winding=from_pc)
        fitted_chunks[bone_id] = chunks
        for tp, cl, _, _, _ in chunks:
            if tp == 0:
                used_body_cluts_set.add(cl)

    # The template's gadgets keep their nodes, which its program may look for, but a fighter with a weapon of
    # Jedi Knight's shows none of them.
    attachments = rig.attachments
    weapon_axes: dict[int, tuple[tuple[float, float, float], ...]] = {}
    if weapon is not None or saber_nodes:
        nodes = saber_nodes
        if weapon is not None:
            nodes, weapon_axes = _jk_weapon_nodes(weapon, hold, spec.template, base_scale, weapon_placements,
                                                  preserve_winding=from_pc)
        attachments = {}
        for bone_id, atts in rig.attachments.items():
            kept = [_strip_node_mesh(att) if att.id not in COSMETIC_STUB_IDS else att
                    for att in atts if att.id not in (0x1011, 0x3000)]
            attachments[bone_id] = kept
        for bone_id, atts in nodes.items():
            attachments[bone_id] = [*atts, *attachments.get(bone_id, [])]
    elif spec.unarmed:                                      # the joints stay, for the program may look for them
        attachments = {bone_id: [_strip_node_mesh(att) for att in atts] for bone_id, atts in rig.attachments.items()}

    # 4. Assemble main .bmd node tree and shadow *S.bmd node tree
    def build_main_node(bone_id: int) -> ParsedBmdNode:
        pos = skeleton.bone_pos[bone_id]
        chunks = fitted_chunks.get(bone_id, [])
        if chunks:
            tp, cl, cv, cn, cg = chunks[0]
            extra_chunks = chunks[1:]
        else:
            tp, cl, cv, cn, cg = 0, 0, [], [], []
            extra_chunks = []

        children: list[ParsedBmdNode] = []
        # Body skeleton children first (matches retail ordering)
        for child_bone in BODY_TREE_CHILDREN[bone_id]:
            children.append(build_main_node(child_bone))
        if bone_id in moving_parts:
            children.append(moving_parts[bone_id])

        # Transplanted weapon & VFX attachment subtrees for this bone
        for att in attachments.get(bone_id, ()):
            children.append(_remap_attachment_subtree(att, wep_remap))

        # Static 0x00XX child sub-meshes for extra MATs / >66-vert splits
        static_id = bone_id & 0xFF
        for st_tp, st_cl, st_v, st_n, st_g in extra_chunks:
            children.append(
                ParsedBmdNode(
                    id=static_id,
                    pos=(0, 0, 0),
                    pad=0,
                    tpage=st_tp,
                    abr=0,
                    clut=st_cl,
                    verts=st_v,
                    normals=st_n,
                    groups=st_g,
                    children=[],
                )
            )

        return ParsedBmdNode(
            id=bone_id,
            pos=pos,
            pad=0,
            tpage=tp,
            abr=0,
            clut=cl,
            verts=cv,
            normals=cn,
            groups=cg,
            children=children,
        )

    def build_shadow_att(nd: ParsedBmdNode) -> ParsedBmdNode:
        # Omit glowing lightsaber blade & invisible cosmetic cloth stubs from cast shadow
        if (nd.id in (0x1014, 0x0014) and rig.template in ("ls", "dv")) or nd.id in COSMETIC_STUB_IDS:
            sv, sn, sg = [], [], []
        elif nd.id in weapon_axes:
            own = [v for part in (nd, *(ch for ch in nd.children if ch.id < 0x1000)) for v in part.verts]
            sv, sn, sg = _build_shadow_box_mesh(own, weapon_axes[nd.id])
        elif nd.verts and nd.groups:
            sv, sn, sg = _build_shadow_box_mesh(nd.verts)
        else:
            sv, sn, sg = [], [], []
        return ParsedBmdNode(
            id=nd.id,
            pos=nd.pos,
            pad=0,
            tpage=0,
            abr=0,
            clut=0,
            verts=sv,
            normals=sn,
            groups=sg,
            children=[build_shadow_att(ch) for ch in nd.children if not (nd.id in weapon_axes and ch.id < 0x1000)],
        )

    def build_shadow_node(bone_id: int) -> ParsedBmdNode:
        pos = skeleton.bone_pos[bone_id]
        pts = fitted_verts.get(bone_id, [])
        sv, sn, sg = _build_shadow_box_mesh(pts)
        children = [build_shadow_node(cb) for cb in BODY_TREE_CHILDREN[bone_id]]
        if bone_id in moving_parts:
            children.append(build_shadow_att(moving_parts[bone_id]))
        for att in attachments.get(bone_id, ()):
            children.append(build_shadow_att(att))
        return ParsedBmdNode(
            id=bone_id,
            pos=pos,
            pad=0,
            tpage=0,
            abr=0,
            clut=0,
            verts=sv,
            normals=sn,
            groups=sg,
            children=children,
        )

    main_root = build_main_node(0x1000)
    shadow_root = build_shadow_node(0x1000)

    slug_short = spec.id[:14]
    model_bmd = serialize_bmd(slug_short, cluts_full, (page0, page1), main_root)
    model2_bmd = serialize_bmd(slug_short + "2" if len(slug_short) < 15 else slug_short, cluts_full_alt, (page0, page1), main_root)
    shadow_bmd = serialize_bmd(slug_short[:13] + "S", None, None, shadow_root)

    # Strictly validate all three binary outputs before returning
    validate_bmd(model_bmd, is_shadow=False)
    validate_bmd(model2_bmd, is_shadow=False)
    validate_bmd(shadow_bmd, is_shadow=True)

    return BuiltFighterBmd(
        model_bmd=model_bmd,
        model2_bmd=model2_bmd,
        shadow_bmd=shadow_bmd,
        tpage0_4bpp=page0,
        tpage1_4bpp=page1,
        tpage0_rgba=rgba0,
        tpage0_rgba_alt=rgba0_alt,
        cluts=cluts_full,
        cluts_alt=cluts_full_alt,
        used_body_cluts=sorted(used_body_cluts_set),
        placements=placements,
        tpage0_scale=scale0,
        weapon_page=weapon_page,
    )
