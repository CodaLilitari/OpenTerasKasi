"""Read-only extractor for retail Star Wars: Masters of Teras Kasi templates.

Extracts skeleton joint offsets, transplantable weapon subtrees/textures, and
.wsf voice byte budgets directly from the user's retail US Track 01 disc image
(.cue or .bin) using psyq-recomp's clean-room psxdisc reader. Contains zero
copyrighted game data.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path
import struct
import sys
from typing import Iterable

from .types import WSF_MAX_SIZE

# Add psyq-recomp/tools to sys.path using the exact same search order as tools/motk_disc.py.
_REPO_ROOT = Path(__file__).resolve().parents[2]
for _cand in (_REPO_ROOT / "psyq-recomp" / "tools", _REPO_ROOT.parent / "psyq-recomp" / "tools"):
    if (_cand / "psxdisc.py").exists():
        if str(_cand) not in sys.path:
            sys.path.insert(0, str(_cand))
        break
import psxdisc  # noqa: E402

# Retail SLUS_005.62 virtual address constants
_EXE_BASE_VA = 0x80010000
_EXE_HEADER_SIZE = 0x800
_WFF_DIR_VA = 0x8008F188
_WFF_DIR_COUNT = 78
_WSF_TABLE_DIR_VA = 0x8008D254
_ARENA_TABLE_VA = 0x8008E330

# .plr section offsets
_PLR_BMD_OFF = 0x1A000
_PLR_BMD_END = 0x30800

# Base fighter templates in SLUS_005.62 wsf_id order (0..8)
TEMPLATE_WSF_IDS: dict[str, int] = {
    "hs": 0,
    "al": 1,
    "ch": 2,
    "th": 3,
    "ho": 4,
    "ls": 5,
    "bf": 6,
    "le": 7,
    "dv": 8,
}

SUPPORTED_TEMPLATES: tuple[str, ...] = ("hs", "al", "ch", "th", "ho", "ls", "bf", "le", "dv")
BODY_BONE_IDS: frozenset[int] = frozenset(range(0x1000, 0x1011))
# Cosmetic character-specific nodes (e.g. dv/le/bf cloth cape/skirt, th pauldrons).
# Overlays (ovl_dv_a, ovl_le_a, ovl_bf_a) look up 0x3002 via f_800409B8(0x2002)
# without a NULL check and read/write verts_ptr[0..nv-1] & groups_ptr, so we keep
# them as invisible collapsed zero-area stubs rather than omitting them!
COSMETIC_STUB_IDS: frozenset[int] = frozenset({0x3002, 0x3019, 0x301A})
# Packed unit normal (0, +1, 0): ny_11 = +1023 -> 0x3FF (f_80017A0C)
_UNIT_UP_NORMAL = 0x000003FF


@dataclass
class ParsedPolyGroup:
    """Single polygon group inside a .bmd node."""

    flags: int
    num_polys: int
    num_indices: int
    corners: list[tuple[int, int, int]]  # (vert_idx, u, v)


@dataclass
class ParsedBmdNode:
    """Parsed recursive node from a Teras Kasi .bmd model tree."""

    id: int
    pos: tuple[int, int, int]
    pad: int
    tpage: int
    abr: int
    clut: int
    verts: list[tuple[int, int, int]]
    normals: list[int]
    groups: list[ParsedPolyGroup]
    children: list[ParsedBmdNode]


@dataclass(frozen=True)
class TemplateWeaponTile:
    """Extracted 4bpp texture sub-rect and palette for a transplanted weapon."""

    orig_tpage: int
    orig_clut: int
    u0: int
    v0: int
    width: int
    height: int
    indices_4bpp: bytes       # width * height unpacked 4-bit indices (0..15), row-major
    clut16: tuple[int, ...]   # 16 PSX BGR555+STP halfwords
    rgba: bytes               # width * height * 4 RGBA8888 decoded through clut16


@dataclass
class TemplateRig:
    """Extracted skeleton, weapon subtrees, and audio budget for one TK template."""

    template: str
    wsf_id: int
    bone_pos: dict[int, tuple[int, int, int]]
    bone_world: dict[int, tuple[int, int, int]]
    bone_bboxes: dict[int, tuple[int, int, int, int, int, int]]     # x from and to, y, z
    attachments: dict[int, list[ParsedBmdNode]]
    weapon_tiles: dict[tuple[int, int], TemplateWeaponTile]
    wsf_voice_budget: int
    wsf_sfx_count: int


def decode_psx16_to_rgba(hw: int) -> tuple[int, int, int, int]:
    """Convert one PSX BGR555+STP halfword into (r, g, b, a) uint8."""
    if hw == 0:
        return (0, 0, 0, 0)
    r5 = hw & 31
    g5 = (hw >> 5) & 31
    b5 = (hw >> 10) & 31
    r8 = (r5 << 3) | (r5 >> 2)
    g8 = (g5 << 3) | (g5 >> 2)
    b8 = (b5 << 3) | (b5 >> 2)
    return (r8, g8, b8, 255)


def _s16(val: int) -> int:
    val &= 0xFFFF
    return val - 65536 if val >= 32768 else val


def parse_bmd_bytes(
    buf: bytes,
) -> tuple[str, list[tuple[int, ...]], list[bytes], int, ParsedBmdNode, int]:
    """Parse a complete .bmd or *S.bmd binary buffer.

    Returns (model_name, cluts, tpages, depth_flag, root_node, end_offset).
    """
    if len(buf) < 12:
        raise ValueError(f"BMD buffer too small ({len(buf)} bytes)")
    clut_off, tex_off, model_off = struct.unpack_from("<III", buf, 0)

    cluts: list[tuple[int, ...]] = []
    if clut_off:
        nblocks, _ = struct.unpack_from("<HH", buf, clut_off)
        for c in range(nblocks * 16):
            cluts.append(struct.unpack_from("<16H", buf, clut_off + 4 + c * 32))

    tpages: list[bytes] = []
    depth_flag = 0
    if tex_off:
        num_tpages, depth_flag = struct.unpack_from("<HH", buf, tex_off)
        page_bytes = 0x10000 if (depth_flag & 1) else 0x8000
        for p in range(num_tpages):
            start = tex_off + 4 + p * page_bytes
            tpages.append(buf[start : start + page_bytes])

    pos = model_off
    if pos + 16 > len(buf):
        raise ValueError(f"BMD model_off 0x{model_off:X} out of range")
    model_name = buf[pos : pos + 16].split(b"\x00", 1)[0].decode("ascii", "replace").strip()
    pos += 16

    def parse_node() -> ParsedBmdNode:
        nonlocal pos
        nid = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        px, py, pz, pad = struct.unpack_from("<hhhh", buf, pos)
        pos += 8
        nch = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        tpage, abr, clut = struct.unpack_from("<BBH", buf, pos)
        pos += 4
        nv = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        if nv % 3 != 0:
            raise ValueError(f"Node 0x{nid:04X} has num_verts={nv} (not a multiple of 3)")

        verts: list[tuple[int, int, int]] = []
        for _ in range(nv // 3):
            w0, w1, w2, w3, w4 = struct.unpack_from("<5I", buf, pos)
            pos += 20
            verts.append((_s16(w0), _s16(w0 >> 16), _s16(w3)))
            verts.append((_s16(w1), _s16(w1 >> 16), _s16(w3 >> 16)))
            verts.append((_s16(w2), _s16(w2 >> 16), _s16(w4)))

        normals = list(struct.unpack_from(f"<{nv}I", buf, pos))
        pos += nv * 4

        ng = struct.unpack_from("<I", buf, pos)[0]
        pos += 4
        groups: list[ParsedPolyGroup] = []
        for _ in range(ng):
            flags, np, ni = struct.unpack_from("<IHH", buf, pos)
            pos += 8
            corners: list[tuple[int, int, int]] = []
            if flags & 0x0800:
                for _ in range(ni):
                    vi, u, v = struct.unpack_from("<hBB", buf, pos)
                    pos += 4
                    corners.append((vi, u, v))
            groups.append(ParsedPolyGroup(flags=flags, num_polys=np, num_indices=ni, corners=corners))

        children = [parse_node() for _ in range(nch)]
        return ParsedBmdNode(
            id=nid,
            pos=(px, py, pz),
            pad=pad,
            tpage=tpage,
            abr=abr,
            clut=clut,
            verts=verts,
            normals=normals,
            groups=groups,
            children=children,
        )

    root = parse_node()
    return model_name, cluts, tpages, depth_flag, root, pos


def _referenced_verts(node: ParsedBmdNode) -> list[tuple[int, int, int]]:
    used: set[int] = set()
    for grp in node.groups:
        for vi, _, _ in grp.corners:
            if 0 <= vi < len(node.verts):
                used.add(vi)
    return [node.verts[i] for i in sorted(used)]


def _merge_bbox(
    a: tuple[int, int, int, int, int, int] | None,
    pts: list[tuple[int, int, int]],
) -> tuple[int, int, int, int, int, int] | None:
    if not pts:
        return a
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    zs = [p[2] for p in pts]
    if a is None:
        return (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
    return (
        min(a[0], min(xs)),
        max(a[1], max(xs)),
        min(a[2], min(ys)),
        max(a[3], max(ys)),
        min(a[4], min(zs)),
        max(a[5], max(zs)),
    )


def _strip_node_mesh(node: ParsedBmdNode) -> ParsedBmdNode:
    """Return a deep copy of an attachment subtree with all mesh geometry cleared."""
    return ParsedBmdNode(
        id=node.id,
        pos=node.pos,
        pad=0,
        tpage=0,
        abr=0,
        clut=0,
        verts=[],
        normals=[],
        groups=[],
        children=[_strip_node_mesh(ch) for ch in node.children],
    )


def _collapse_cosmetic_stub(node: ParsedBmdNode) -> ParsedBmdNode:
    """Collapse a cosmetic cloth node (e.g. 0x3002 cape/skirt) into an invisible safe stub.

    Preserves the exact retail vertex count `nv` (all at (0,0,0)) and a single
    degenerate triangle referencing (v0, v0, v0) so overlay cloth physics
    (`ovl_dv_a`, `ovl_le_a`, `ovl_bf_a`) can safely read/write `verts_ptr` and
    `groups_ptr` every frame while rendering strictly 0 pixels (NCLIP == 0).
    """
    nv = len(node.verts)
    if nv > 0:
        verts = [(0, 0, 0)] * nv
        normals = [_UNIT_UP_NORMAL] * nv
        groups = [
            ParsedPolyGroup(
                flags=0x0B00,
                num_polys=1,
                num_indices=3,
                corners=[(0, 0, 0), (0, 0, 0), (0, 0, 0)],
            )
        ]
    else:
        verts = []
        normals = []
        groups = []
    return ParsedBmdNode(
        id=node.id,
        pos=node.pos,
        pad=0,
        tpage=0,
        abr=0,
        clut=0,
        verts=verts,
        normals=normals,
        groups=groups,
        children=[_collapse_cosmetic_stub(ch) for ch in node.children],
    )


def _collect_uv_rects(
    node: ParsedBmdNode,
    rects: dict[tuple[int, int], list[int]],
) -> None:
    if node.id in COSMETIC_STUB_IDS:
        return
    if node.verts and node.groups:
        key = (node.tpage, node.clut)
        for grp in node.groups:
            if not (grp.flags & 0x0800):
                continue
            for _, u, v in grp.corners:
                if key not in rects:
                    rects[key] = [u, u, v, v]
                else:
                    r = rects[key]
                    if u < r[0]:
                        r[0] = u
                    if u > r[1]:
                        r[1] = u
                    if v < r[2]:
                        r[2] = v
                    if v > r[3]:
                        r[3] = v
    for ch in node.children:
        _collect_uv_rects(ch, rects)


def _extract_weapon_tile(
    tpages: list[bytes],
    cluts: list[tuple[int, ...]],
    orig_tpage: int,
    orig_clut: int,
    u0: int,
    u1: int,
    v0: int,
    v1: int,
) -> TemplateWeaponTile:
    page = tpages[orig_tpage]
    clut16 = cluts[orig_clut]
    w = u1 - u0 + 1
    h = v1 - v0 + 1
    indices = bytearray(w * h)
    rgba = bytearray(w * h * 4)
    dst = 0
    for y in range(v0, v1 + 1):
        row = y * 128
        for x in range(u0, u1 + 1):
            b = page[row + (x >> 1)]
            idx = (b >> 4) if (x & 1) else (b & 0x0F)
            indices[dst] = idx
            r, g, bl, a = decode_psx16_to_rgba(clut16[idx])
            off4 = dst * 4
            rgba[off4] = r
            rgba[off4 + 1] = g
            rgba[off4 + 2] = bl
            rgba[off4 + 3] = a
            dst += 1
    return TemplateWeaponTile(
        orig_tpage=orig_tpage,
        orig_clut=orig_clut,
        u0=u0,
        v0=v0,
        width=w,
        height=h,
        indices_4bpp=bytes(indices),
        clut16=clut16,
        rgba=bytes(rgba),
    )


class TkDiscExtractor:
    """Extracts fighter template skeletons, weapons, and audio budgets from a TK disc."""

    def __init__(self, disc_path: str | Path) -> None:
        self.disc_path = Path(disc_path)
        self._disc: psxdisc.Disc | None = None
        self._exe: bytes = b""
        self._wff_lba: int = 0
        self._wff_dir: dict[str, tuple[int, int]] = {}
        self._cache: dict[str, TemplateRig] = {}

    def __enter__(self) -> TkDiscExtractor:
        self._disc = psxdisc.Disc(str(self.disc_path))
        self._disc.__enter__()
        exe_entry = self._disc.find("SLUS_005.62")
        if exe_entry is None:
            raise FileNotFoundError("SLUS_005.62 not found on disc image")
        self._exe = self._disc.read_file(exe_entry)
        wff_entry = self._disc.find("FILE.WFF")
        if wff_entry is None:
            raise FileNotFoundError("FILE.WFF not found on disc image")
        self._wff_lba = wff_entry.lba
        self._parse_wff_directory()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._disc is not None:
            self._disc.__exit__(exc_type, exc, tb)
            self._disc = None

    def _exe_slice(self, va: int, size: int) -> bytes:
        off = va - _EXE_BASE_VA + _EXE_HEADER_SIZE
        if off < 0 or off + size > len(self._exe):
            raise ValueError(f"SLUS_005.62 VA 0x{va:08X} (+{size}) out of range")
        return self._exe[off : off + size]

    def arena_looks(self, number: int) -> bytes:
        """Colors and lights of one of the game's nine arenas, as its table in the program has them."""
        return self._exe_slice(_ARENA_TABLE_VA + 408 * number + 0x110, 0x88)

    def _parse_wff_directory(self) -> None:
        self._wff_dir.clear()
        for i in range(_WFF_DIR_COUNT):
            rec = self._exe_slice(_WFF_DIR_VA + i * 24, 24)
            m, s, fr, _pad, size = struct.unpack_from("<BBBBI", rec, 0)
            name = rec[8:24].split(b"\x00", 1)[0].decode("ascii", "replace").lower()
            byte_off = ((m * 60 + s) * 75 + fr) * 2048
            self._wff_dir[name] = (byte_off, size)

    def read_wff_slice(self, name: str, start: int, length: int) -> bytes:
        """Read a byte sub-range from a /FILE.WFF member without reading the entire file."""
        if self._disc is None:
            raise RuntimeError("TkDiscExtractor must be used inside a `with` context")
        key = name.lower()
        if key not in self._wff_dir:
            raise KeyError(f"{name!r} not found in FILE.WFF directory")
        byte_off, size = self._wff_dir[key]
        if start < 0 or start > size:
            raise ValueError(f"Slice start {start} out of range for {name!r} (size {size})")
        clamped_len = min(length, size - start)
        if clamped_len <= 0:
            return b""
        abs_start = byte_off + start
        first_sec = abs_start // 2048
        sec_lead = abs_start % 2048
        nsecs = (sec_lead + clamped_len + 2047) // 2048
        lba = self._wff_lba + first_sec
        out = bytearray()
        for k in range(nsecs):
            sec = self._disc.raw_sector(lba + k)
            out += sec[24:2072]
        return bytes(out[sec_lead : sec_lead + clamped_len])

    def read_wff_file(self, name: str) -> bytes:
        """Read one member from /FILE.WFF by filename (e.g. 'hs.plr')."""
        key = name.lower()
        if key not in self._wff_dir:
            raise KeyError(f"{name!r} not found in FILE.WFF directory")
        _, size = self._wff_dir[key]
        return self.read_wff_slice(name, 0, size)

    def _wsf_voice_budget(self, wsf_id: int) -> tuple[int, int]:
        ptr, cnt = struct.unpack_from("<II", self._exe_slice(_WSF_TABLE_DIR_VA + wsf_id * 8, 8))
        if ptr == 0 or cnt == 0:
            raise ValueError(f"Missing WSF sample table for wsf_id={wsf_id}")
        sfx_bytes = 0
        for j in range(8, cnt):
            _off, ln, _vol, _hz = struct.unpack_from("<IIII", self._exe_slice(ptr + j * 16, 16))
            sfx_bytes += ln
        return (WSF_MAX_SIZE - sfx_bytes, max(0, cnt - 8))

    def extract_template(self, template: str) -> TemplateRig:
        """Extract skeleton offsets, transplantable weapons, and WSF budget for a template."""
        tmpl = template.lower()
        if tmpl in self._cache:
            return self._cache[tmpl]
        if tmpl not in TEMPLATE_WSF_IDS:
            raise ValueError(f"Unknown Teras Kasi template {template!r}")

        bmd_buf = self.read_wff_slice(f"{tmpl}.plr", _PLR_BMD_OFF, _PLR_BMD_END - _PLR_BMD_OFF)
        _name, cluts, tpages, depth_flag, root, _end = parse_bmd_bytes(bmd_buf)
        if depth_flag != 0:
            raise ValueError(f"Unexpected depth_flag={depth_flag} in {tmpl}.plr")

        bone_pos: dict[int, tuple[int, int, int]] = {}
        bone_world: dict[int, tuple[int, int, int]] = {}
        bone_bboxes: dict[int, tuple[int, int, int, int, int, int]] = {}
        attachments: dict[int, list[ParsedBmdNode]] = {}

        def walk_body(node: ParsedBmdNode, parent_world: tuple[int, int, int]) -> None:
            w = (
                parent_world[0] + node.pos[0],
                parent_world[1] + node.pos[1],
                parent_world[2] + node.pos[2],
            )
            bone_pos[node.id] = node.pos
            bone_world[node.id] = w
            bbox = _merge_bbox(None, _referenced_verts(node))

            for ch in node.children:
                if ch.id in BODY_BONE_IDS:
                    walk_body(ch, w)
                elif ch.id < 0x1000:
                    # Static retail body sub-mesh rigidly attached to this bone
                    bbox = _merge_bbox(bbox, _referenced_verts(ch))
                elif ch.id in COSMETIC_STUB_IDS:
                    # Keep collapsed invisible stub so ovl_dv_a/ovl_le_a/ovl_bf_a cloth
                    # physics lookups (f_800409B8(0x2002)) never dereference NULL.
                    attachments.setdefault(node.id, []).append(_collapse_cosmetic_stub(ch))
                else:
                    # Combat weapon / collision marker / VFX emitter attachment
                    copied = _strip_node_mesh(ch) if tmpl == "al" else copy.deepcopy(ch)
                    # Ensure lightsaber blade 0x1014 always renders unlit double-sided (0x6D00)
                    if tmpl in ("ls", "dv"):
                        _force_blade_unlit(copied)
                    attachments.setdefault(node.id, []).append(copied)

            if bbox is not None:
                bone_bboxes[node.id] = bbox

        walk_body(root, (0, 0, 0))

        # Extract union UV tile for every (tpage, clut) referenced by kept weapon attachments
        uv_rects: dict[tuple[int, int], list[int]] = {}
        for subtrees in attachments.values():
            for st in subtrees:
                _collect_uv_rects(st, uv_rects)

        weapon_tiles: dict[tuple[int, int], TemplateWeaponTile] = {}
        for (orig_tp, orig_cl), (u0, u1, v0, v1) in sorted(uv_rects.items()):
            weapon_tiles[(orig_tp, orig_cl)] = _extract_weapon_tile(
                tpages, cluts, orig_tp, orig_cl, u0, u1, v0, v1
            )

        wsf_id = TEMPLATE_WSF_IDS[tmpl]
        voice_budget, sfx_count = self._wsf_voice_budget(wsf_id)
        rig = TemplateRig(
            template=tmpl,
            wsf_id=wsf_id,
            bone_pos=bone_pos,
            bone_world=bone_world,
            bone_bboxes=bone_bboxes,
            attachments=attachments,
            weapon_tiles=weapon_tiles,
            wsf_voice_budget=voice_budget,
            wsf_sfx_count=sfx_count,
        )
        self._cache[tmpl] = rig
        return rig

    def extract_templates(self, templates: Iterable[str]) -> dict[str, TemplateRig]:
        return {t: self.extract_template(t) for t in templates}


def _force_blade_unlit(node: ParsedBmdNode) -> None:
    if node.id == 0x1014:
        for grp in node.groups:
            if grp.flags & 0x0800:
                grp.flags |= 0x6000  # 0x4000 double-sided | 0x2000 unlit
    for ch in node.children:
        _force_blade_unlit(ch)
