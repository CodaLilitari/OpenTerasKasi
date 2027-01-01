"""Clean-room Sith engine (JKDF2 / MotS) archive, CMP, MAT, and 3DO reader.

Apache-2.0 clean-room implementation using only the Python standard library.
Read-only against user-supplied local retail JKDF2 (`Res2.gob`, `Res1hi.gob`)
and Mysteries of the Sith (`JKMRES.GOO`, `JKMSNDLO.GOO`) installations.
"""
from __future__ import annotations

import math
import re
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from .types import FighterSpec, LoadedJkModel, MatTexture, MeshPart, TriFace

if TYPE_CHECKING:
    from .figures import Loaded
    from .shadows import Shadows

# 1 Jedi Knight Unit (JKU) == 10 meters in Sith world space.
JKU_TO_METERS = 10.0

# Mapping from stock 18-node `ky.3do` hierarchy indices to Teras Kasi core bones.
# Node 12 (`k_rhand`) is empty (0 verts) on all 30 stock MP 3DOs and is populated
# by mirroring node 6 (`k_lhand`) across X=0.
JK_NODE_TO_TK_BONE: dict[int, int] = {
    2: 0x1000,   # k_hip      -> PELVIS
    14: 0x1001,  # k_rthigh   -> R_THIGH
    9: 0x1002,   # k_rcalf    -> R_SHIN
    10: 0x1003,  # k_rfoot    -> R_FOOT
    8: 0x1004,   # k_lthigh   -> L_THIGH
    3: 0x1005,   # k_lcalf    -> L_SHIN
    4: 0x1006,   # k_lfoot    -> L_FOOT
    17: 0x1008,  # k_torso    -> CHEST (0x1007 WAIST is empty on the JK players)
    16: 0x1009,  # k_neck     -> NECK
    15: 0x100A,  # k_head     -> HEAD
    13: 0x100B,  # k_rshouldr -> R_UARM
    11: 0x100C,  # k_rforearm -> R_FARM
    12: 0x100D,  # k_rhand    -> R_HAND (mirrored from k_lhand)
    7: 0x100E,   # k_lshouldr -> L_UARM
    5: 0x100F,   # k_lforearm -> L_FARM
    6: 0x1010,   # k_lhand    -> L_HAND
}

# Child JK node defining each bone's primary limb axis (for proportional retargeting).
JK_BONE_CHILD_NODE: dict[int, int] = {
    2: 17,   # hip -> torso
    14: 9,   # rthigh -> rcalf
    9: 10,   # rcalf -> rfoot
    8: 3,    # lthigh -> lcalf
    3: 4,    # lcalf -> lfoot
    17: 16,  # torso -> neck
    16: 15,  # neck -> head
    13: 11,  # rshouldr -> rforearm
    11: 12,  # rforearm -> rhand
    7: 5,    # lshouldr -> lforearm
    5: 6,    # lforearm -> lhand
}

# Verified JK bind-pose -> Teras Kasi horizontal T-pose arm rotations (degrees).
# Applied in TK local space (-X right, +Y up, +Z forward) around each joint origin:
#   Right arm aligns along -X (palms down -Y, thumbs forward +Z).
#   Left arm aligns along +X (palms down -Y, thumbs forward +Z).
_ARM_TPOSE_ANGLES_DEG: dict[int, tuple[float, float]] = {
    # jk_node_idx: (rot_z_deg, rot_y_deg) applied as R_y(ry) @ R_z(rz)
    13: (-72.00, 0.00),   # k_rshouldr (R_UARM)
    11: (-86.66, -6.89),  # k_rforearm (R_FARM)
    12: (-86.66, 0.00),   # k_rhand    (R_HAND, after mirroring k_lhand across X=0)
    7: (+70.97, 0.00),    # k_lshouldr (L_UARM)
    5: (+85.99, +6.99),   # k_lforearm (L_FARM)
    6: (+85.99, 0.00),    # k_lhand    (L_HAND)
}

# Small UV tolerance so minor edge overshoot (e.g. -0.01..1.01) clamps cleanly
# without producing degenerate sub-pixel sliver triangles, while genuine UV wraps
# (> 1.5% across an integer tile boundary) split cleanly into [0, 1] tiles.
_UV_CLAMP_EPS = 0.015

Vec3 = tuple[float, float, float]
Mat3 = tuple[Vec3, Vec3, Vec3]


def _mat3_identity() -> Mat3:
    return ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _mat3_rot_x(deg: float) -> Mat3:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return ((1.0, 0.0, 0.0), (0.0, c, -s), (0.0, s, c))


def _mat3_rot_y(deg: float) -> Mat3:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return ((c, 0.0, s), (0.0, 1.0, 0.0), (-s, 0.0, c))


def _mat3_rot_z(deg: float) -> Mat3:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return ((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0))


def _mat3_mul(a: Mat3, b: Mat3) -> Mat3:
    return tuple(
        tuple(
            a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j]
            for j in range(3)
        )
        for i in range(3)
    )  # type: ignore[return-value]


def _mat3_vec(m: Mat3, v: Vec3) -> Vec3:
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def jk_to_tk(x: float, y: float, z: float) -> Vec3:
    """Proper right-handed rotation (det = +1) from JK (+X right, +Y fwd, +Z up)
    to Teras Kasi (-X right, +Y up, +Z fwd)."""
    return (-x, z, y)


def _arm_tpose_matrix(jk_node_idx: int) -> Mat3:
    angles = _ARM_TPOSE_ANGLES_DEG.get(jk_node_idx)
    if angles is None:
        return _mat3_identity()
    rz_deg, ry_deg = angles
    m = _mat3_rot_z(rz_deg)
    if abs(ry_deg) > 1e-6:
        m = _mat3_mul(_mat3_rot_y(ry_deg), m)
    return m


# ---------------------------------------------------------------------------
# GOB / GOO v2.0 archive reader
# ---------------------------------------------------------------------------

class GobArchive:
    """Read-only random-access reader for Sith GOB / GOO v2.0 container archives."""

    _HEADER_STRUCT = struct.Struct("<4sII")
    _ENTRY_STRUCT = struct.Struct("<II128s")

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._handle = self.path.open("rb")
        self._entries: dict[str, tuple[int, int, str]] = {}
        try:
            self._handle.seek(0, 2)
            self._size = self._handle.tell()
            self._handle.seek(0)
            hdr = self._handle.read(self._HEADER_STRUCT.size)
            if len(hdr) != self._HEADER_STRUCT.size:
                raise ValueError(f"Truncated GOB header: {self.path}")
            magic, version, dir_offset = self._HEADER_STRUCT.unpack(hdr)
            if magic != b"GOB " or version != 20:
                raise ValueError(f"Unsupported GOB header ({magic!r}, v{version}): {self.path}")
            if not (12 <= dir_offset <= self._size - 4):
                raise ValueError(f"Invalid GOB directory offset {dir_offset}: {self.path}")
            self._handle.seek(dir_offset)
            (count,) = struct.unpack("<I", self._handle.read(4))
            dir_bytes = self._handle.read(count * self._ENTRY_STRUCT.size)
            if len(dir_bytes) != count * self._ENTRY_STRUCT.size:
                raise ValueError(f"Truncated GOB directory: {self.path}")
            for offset, length, raw_name in self._ENTRY_STRUCT.iter_unpack(dir_bytes):
                if offset + length > self._size:
                    raise ValueError(f"GOB member extends past EOF: {self.path}")
                name = raw_name.split(b"\0", 1)[0].decode("latin1").replace("\\", "/")
                key = name.lower()
                if key not in self._entries:
                    self._entries[key] = (offset, length, name)
        except Exception:
            self.close()
            raise

    @staticmethod
    def _norm(member: str) -> str:
        return member.replace("\\", "/").lstrip("/").lower()

    def has(self, member: str) -> bool:
        return self._norm(member) in self._entries

    def members(self) -> list[str]:
        return [orig for _, _, orig in self._entries.values()]

    def read(self, member: str) -> bytes:
        key = self._norm(member)
        entry = self._entries.get(key)
        if entry is None:
            raise KeyError(f"Missing GOB member {member!r} in {self.path.name}")
        offset, length, _ = entry
        self._handle.seek(offset)
        data = self._handle.read(length)
        if len(data) != length:
            raise IOError(f"Short read for {member!r} in {self.path.name}")
        return data

    def close(self) -> None:
        if self._handle is not None and not self._handle.closed:
            self._handle.close()

    def __enter__(self) -> "GobArchive":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


# ---------------------------------------------------------------------------
# CMP palette & MAT texture decoding
# ---------------------------------------------------------------------------

def parse_cmp(data: bytes) -> bytes:
    """Parse a Sith CMP file and return its 768-byte (256 x RGB) palette."""
    if len(data) < 64 + 768:
        raise ValueError("Truncated CMP data")
    magic, version = struct.unpack_from("<4si", data, 0)
    if magic != b"CMP " or version not in (0x14, 0x1E):
        raise ValueError(f"Unsupported CMP header ({magic!r}, 0x{version:x})")
    return bytes(data[64 : 64 + 768])


def _unpack_16bpp_pixel(px: int, ci: tuple[int, ...]) -> tuple[int, int, int, int]:
    _, _, r_bpp, g_bpp, b_bpp, r_shl, g_shl, b_shl, r_shr, g_shr, b_shr, a_bpp, a_shl, a_shr = ci

    def ch(bits: int, shl: int) -> int:
        if bits <= 0:
            return 255
        mask = (1 << bits) - 1
        val = (px >> shl) & mask
        return (val * 255 + mask // 2) // mask

    r = ch(r_bpp, r_shl)
    g = ch(g_bpp, g_shl)
    b = ch(b_bpp, b_shl)
    a = ch(a_bpp, a_shl) if a_bpp > 0 else 255
    return r, g, b, a


def decode_mat(data: bytes, cmp_rgb: bytes, name: str, *, force_solid: bool = False) -> MatTexture:
    """Decode a Sith MAT (v0x32) into top-row-first 8-bit RGBA `MatTexture`.

    Handles both `MatType.Color` (type 0, emits a 4x4 solid swatch using its
    palette `color_index`) and `MatType.Texture` (type 2, 8-bit indexed via
    `cmp_rgb` or 16-bit RGB/RGBA). When `force_solid=True` (for `GEO == 3`
    solid-shaded faces referencing a texture MAT), extracts the first record's
    palette `color_index` into a 4x4 solid swatch.
    """
    if len(data) < 76:
        raise ValueError(f"Truncated MAT header for {name}")
    magic, version, mat_type, rec_count, tex_count = struct.unpack_from("<4siIii", data, 0)
    if magic != b"MAT " or version != 0x32:
        raise ValueError(f"Unsupported MAT header ({magic!r}, 0x{version:x}) for {name}")
    ci = struct.unpack_from("<14I", data, 20)
    color_mode, bpp = ci[0], ci[1]
    pos = 76

    if mat_type == 0:  # MatType.Color
        if pos + 24 > len(data):
            raise ValueError(f"Truncated color record in {name}")
        _, color_idx, _, _, _, _ = struct.unpack_from("<6i", data, pos)
        cidx = max(0, min(255, color_idx))
        r, g, b = cmp_rgb[cidx * 3 : cidx * 3 + 3]
        rgba = bytes((r, g, b, 255)) * 16
        return MatTexture(name=name, width=4, height=4, rgba=rgba, is_solid=True)

    if mat_type != 2:
        raise ValueError(f"Unsupported MAT type {mat_type} in {name}")

    first_color_idx = 0
    for i in range(rec_count):
        if pos + 40 > len(data):
            raise ValueError(f"Truncated texture record {i} in {name}")
        if i == 0:
            _, first_color_idx = struct.unpack_from("<2i", data, pos)
        pos += 40

    if force_solid:
        cidx = max(0, min(255, first_color_idx))
        r, g, b = cmp_rgb[cidx * 3 : cidx * 3 + 3]
        rgba = bytes((r, g, b, 255)) * 16
        return MatTexture(name=name, width=4, height=4, rgba=rgba, is_solid=True)

    if tex_count <= 0 or pos + 24 > len(data):
        raise ValueError(f"Missing texture cel header in {name}")
    width, height, transparent, _unk1, trans_idx, _levels = struct.unpack_from("<6i", data, pos)
    pos += 24
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid MAT dimensions {width}x{height} in {name}")

    npix = width * height
    if color_mode == 0 or bpp == 8:
        if pos + npix > len(data):
            raise ValueError(f"Truncated 8-bit pixel data in {name}")
        raw = data[pos : pos + npix]
        # Build 256-entry RGBA LUT once per MAT for fast pure-Python decode.
        lut = [
            bytes((cmp_rgb[i * 3], cmp_rgb[i * 3 + 1], cmp_rgb[i * 3 + 2], 0 if (transparent and i == trans_idx) else 255))
            for i in range(256)
        ]
        rgba = b"".join(lut[b] for b in raw)
        return MatTexture(name=name, width=width, height=height, rgba=rgba, is_solid=False)

    if bpp == 16:
        if pos + npix * 2 > len(data):
            raise ValueError(f"Truncated 16-bit pixel data in {name}")
        out = bytearray(npix * 4)
        o = 0
        for (px,) in struct.iter_unpack("<H", data[pos : pos + npix * 2]):
            r, g, b, a = _unpack_16bpp_pixel(px, ci)
            out[o] = r
            out[o + 1] = g
            out[o + 2] = b
            out[o + 3] = a
            o += 4
        return MatTexture(name=name, width=width, height=height, rgba=bytes(out), is_solid=False)

    raise ValueError(f"Unsupported MAT bpp={bpp} mode={color_mode} in {name}")


# ---------------------------------------------------------------------------
# SithAssets multi-archive resolver
# ---------------------------------------------------------------------------

def find_archive(root: Path, filename: str) -> Path | None:
    """One of the games' archives, in the folder of an installed game or where its archives are themselves."""
    target = filename.lower()
    candidates = [root, root / "Resource", root / "resource", root / "Episode", root / "episode"]
    seen: set[Path] = set()
    for folder in candidates:
        if not folder.is_dir():
            continue
        resolved = folder.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        for child in folder.iterdir():
            if child.is_file() and child.name.lower() == target:
                return child
    return None


class SithAssets:
    """Read-only loader over local retail JKDF2 and/or MotS GOB/GOO archives."""

    def __init__(
        self,
        jkdf2_dir: str | Path | None = None,
        mots_dir: str | Path | None = None,
        shadows: "Shadows | None" = None,
    ) -> None:
        self.jkdf2_dir = Path(jkdf2_dir) if jkdf2_dir is not None else None
        self.mots_dir = Path(mots_dir) if mots_dir is not None else None
        self.shadows = shadows                  # Shadows of the Empire, for the characters of figures.py
        self._figures: dict[str, Loaded] = {}
        self.cmp_rgb: bytes = bytes(range(256)) * 3

        self.jk_res2: GobArchive | None = None
        self.jk_res1: GobArchive | None = None
        self.mots_res: GobArchive | None = None
        self.mots_snd: GobArchive | None = None

        if self.jkdf2_dir is not None:
            p2 = find_archive(self.jkdf2_dir, "Res2.gob")
            p1 = find_archive(self.jkdf2_dir, "Res1hi.gob") or find_archive(self.jkdf2_dir, "Res1lo.gob")
            if p2 is not None:
                self.jk_res2 = GobArchive(p2)
            if p1 is not None:
                self.jk_res1 = GobArchive(p1)

        if self.mots_dir is not None:
            pm = find_archive(self.mots_dir, "JKMRES.GOO")
            ps = find_archive(self.mots_dir, "JKMSNDLO.GOO") or find_archive(self.mots_dir, "JKMSND.GOO")
            if pm is not None:
                self.mots_res = GobArchive(pm)
            if ps is not None:
                self.mots_snd = GobArchive(ps)

        if self.jk_res2 is None and self.mots_res is None:
            if shadows is not None and self.jkdf2_dir is None and self.mots_dir is None:
                return
            raise FileNotFoundError(
                "No retail JKDF2 (Res2.gob) or MotS (JKMRES.GOO) archives found in the provided paths"
            )

        # Canonical MP palette: uicolormap.cmp is raw-byte-identical across JKDF2 & MotS
        # and matches dflt.cmp with 0.00% pixel delta across all 55 stock MP models.
        cmp_bytes: bytes | None = None
        for arch in (self.jk_res2, self.mots_res):
            if arch is None:
                continue
            for cmp_member in ("misc/cmp/uicolormap.cmp", "misc/cmp/dflt.cmp"):
                if arch.has(cmp_member):
                    cmp_bytes = arch.read(cmp_member)
                    break
            if cmp_bytes is not None:
                break
        if cmp_bytes is None:
            raise FileNotFoundError("Could not locate misc/cmp/uicolormap.cmp or dflt.cmp")
        self.cmp_rgb = parse_cmp(cmp_bytes)

    def figure(self, name: str) -> "Loaded":
        """A character of Shadows of the Empire."""
        from .figures import Loaded

        if self.shadows is None:
            raise KeyError(f"{name} is in Shadows of the Empire, which is not here")
        if name not in self._figures:
            self._figures[name] = Loaded(self.shadows, name)
        return self._figures[name]

    @property
    def has_jkdf2(self) -> bool:
        return self.jk_res2 is not None

    @property
    def has_mots(self) -> bool:
        return self.mots_res is not None

    def _ordered_res(self, prefer: str) -> list[GobArchive]:
        order = (self.mots_res, self.jk_res2) if prefer.lower() == "mots" else (self.jk_res2, self.mots_res)
        return [a for a in order if a is not None]

    def _ordered_wav_archives(self, prefer: str) -> list[GobArchive]:
        if prefer.lower() == "mots":
            order = (self.mots_snd, self.mots_res, self.jk_res1, self.jk_res2)
        else:
            order = (self.jk_res1, self.jk_res2, self.mots_snd, self.mots_res)
        return [a for a in order if a is not None]

    def read_3do(self, filename: str, prefer: str = "jkdf2") -> bytes:
        member = filename if "/" in filename.replace("\\", "/") else f"3do/{filename}"
        for arch in self._ordered_res(prefer):
            if arch.has(member):
                return arch.read(member)
        raise KeyError(f"Missing 3DO {member!r} (prefer={prefer})")

    def read_mat(self, filename: str, prefer: str = "jkdf2") -> bytes:
        base = filename.replace("\\", "/").split("/")[-1]
        for arch in self._ordered_res(prefer):
            for pref in ("3do/mat/", "mat/"):
                member = pref + base
                if arch.has(member):
                    return arch.read(member)
        raise KeyError(f"Missing MAT {filename!r} (prefer={prefer})")

    def palette(self, name: str) -> bytes:
        """The colors of a level's colormap; the player skins' without a name, or if the archives do not have it."""
        for arch in self._ordered_res("jkdf2") if name else ():
            if arch.has(f"misc/cmp/{name}.cmp"):
                return parse_cmp(arch.read(f"misc/cmp/{name}.cmp"))
        return self.cmp_rgb

    def read_key(self, filename: str, prefer: str = "jkdf2") -> bytes:
        member = f"3do/key/{filename.lower().removesuffix('.key')}.key"
        for arch in self._ordered_res(prefer):
            if arch.has(member):
                return arch.read(member)
        raise KeyError(f"Missing KEY {member!r} (prefer={prefer})")

    def read_snd(self, filename: str, prefer: str = "jkdf2") -> bytes:
        member = filename if "/" in filename.replace("\\", "/") else f"misc/snd/{filename}"
        for arch in self._ordered_res(prefer):
            if arch.has(member):
                return arch.read(member)
        raise KeyError(f"Missing SND {member!r} (prefer={prefer})")

    def read_wav(self, member_or_name: str, prefer: str = "jkdf2") -> bytes | None:
        norm = member_or_name.replace("\\", "/").lstrip("/")
        if prefer == "sote":
            return self.shadows.sound(norm) if self.shadows is not None else None
        candidates = [norm] if "/" in norm else [f"voice/{norm}", f"sound/{norm}"]
        for arch in self._ordered_wav_archives(prefer):
            for cand in candidates:
                if arch.has(cand):
                    return arch.read(cand)
        return None

    def close(self) -> None:
        for arch in (self.jk_res2, self.jk_res1, self.mots_res, self.mots_snd):
            if arch is not None:
                arch.close()

    def __enter__(self) -> "SithAssets":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


# ---------------------------------------------------------------------------
# Clean-room Sith 3DO text parser (v2.1 / v2.2 / v2.3)
# ---------------------------------------------------------------------------

@dataclass
class _Raw3doFace:
    mat_idx: int
    face_type: int
    geo_mode: int
    light_mode: int
    tex_mode: int
    vert_idxs: list[int]
    uv_idxs: list[int]


@dataclass
class _Raw3doMesh:
    idx: int
    name: str
    verts: list[Vec3]
    uvs: list[tuple[float, float]]
    faces: list[_Raw3doFace]


@dataclass
class _Raw3doNode:
    idx: int
    flags: int
    node_type: int
    mesh_idx: int
    parent_idx: int
    pos: Vec3
    rot: Vec3
    pivot: Vec3
    name: str


@dataclass
class _Raw3doModel:
    version: float
    materials: list[str]
    radius: float
    insert_offset: Vec3
    geoset0_meshes: list[_Raw3doMesh]
    nodes: list[_Raw3doNode]


def _clean_3do_lines(text: str) -> list[str]:
    out: list[str] = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if line:
            out.append(line)
    return out


def parse_3do(data: bytes) -> _Raw3doModel:
    """Parse a Sith text 3DO (Geoset 0 geometry + full HIERARCHYDEF)."""
    lines = _clean_3do_lines(data.decode("latin1", errors="replace"))
    n = len(lines)
    i = 0

    version = 2.1
    materials: list[str] = []
    radius = 0.0
    insert_offset: Vec3 = (0.0, 0.0, 0.0)
    meshes: list[_Raw3doMesh] = []
    nodes: list[_Raw3doNode] = []

    section = ""
    in_geoset0 = False

    while i < n:
        line = lines[i]
        upper = line.upper()

        if upper.startswith("SECTION:"):
            section = upper.split(":", 1)[1].strip()
            in_geoset0 = False
            i += 1
            continue

        if section == "HEADER":
            if upper.startswith("3DO"):
                parts = line.split()
                if len(parts) >= 2:
                    version = float(parts[1])
            i += 1
            continue

        if section == "MODELRESOURCE":
            if upper.startswith("MATERIALS"):
                count = int(line.split()[1])
                i += 1
                for _ in range(count):
                    if i >= n or lines[i].upper().startswith("SECTION:"):
                        break
                    # Format: "0: foo.mat" or "0 : foo.mat"
                    after_colon = lines[i].split(":", 1)[1].strip()
                    materials.append(after_colon.split()[0])
                    i += 1
                continue
            i += 1
            continue

        if section == "GEOMETRYDEF":
            if upper.startswith("RADIUS") and not in_geoset0:
                radius = float(line.split()[1])
                i += 1
                continue
            if upper.startswith("INSERT OFFSET"):
                parts = line.split()
                insert_offset = (float(parts[2]), float(parts[3]), float(parts[4]))
                i += 1
                continue
            if upper.startswith("GEOSET "):
                gs_idx = int(line.split()[1])
                in_geoset0 = gs_idx == 0
                i += 1
                continue
            if not in_geoset0:
                i += 1
                continue

            if upper.startswith("MESH "):
                mesh_idx = int(line.split()[1])
                i += 1
                mesh_name = f"mesh_{mesh_idx}"
                verts: list[Vec3] = []
                uvs: list[tuple[float, float]] = []
                faces: list[_Raw3doFace] = []

                while i < n:
                    ml = lines[i]
                    mu = ml.upper()
                    if mu.startswith("MESH ") or mu.startswith("GEOSET ") or mu.startswith("SECTION:"):
                        break
                    if mu.startswith("NAME "):
                        mesh_name = ml.split(None, 1)[1].strip()
                        i += 1
                        continue
                    if mu.startswith("VERTICES "):
                        vcount = int(ml.split()[1])
                        i += 1
                        for _ in range(vcount):
                            parts = lines[i].split(":", 1)[1].split()
                            verts.append((float(parts[0]), float(parts[1]), float(parts[2])))
                            i += 1
                        continue
                    if mu.startswith("TEXTURE VERTICES "):
                        tcount = int(ml.split()[2])
                        i += 1
                        for _ in range(tcount):
                            parts = lines[i].split(":", 1)[1].split()
                            uvs.append((float(parts[0]), float(parts[1])))
                            i += 1
                        continue
                    if mu.startswith("FACES "):
                        fcount = int(ml.split()[1])
                        i += 1
                        for _ in range(fcount):
                            rhs_str = lines[i].split(":", 1)[1].strip()
                            # Retail 3DO files write vertex/UV pairs with whitespace
                            # around commas (e.g. "0,  0   1,  1   2,  2"). Collapse
                            # spaces around commas before tokenizing.
                            rhs_norm = re.sub(r"\s*,\s*", ",", rhs_str)
                            rhs = rhs_norm.split()
                            mat_idx = int(rhs[0])
                            face_type = int(rhs[1], 0)
                            geo_mode = int(rhs[2])
                            light_mode = int(rhs[3])
                            tex_mode = int(rhs[4])
                            # v2.1 has 1 extralight float; v2.2/2.3 has 4 (R,G,B,A) in parens or 4 floats.
                            if version >= 2.2 - 1e-4:
                                idx_nv = 6 if rhs[5].startswith("(") else 9
                            else:
                                idx_nv = 6
                            nv = int(rhs[idx_nv])
                            v_idxs: list[int] = []
                            uv_idxs: list[int] = []
                            tail = rhs[idx_nv + 1 :]
                            if len(tail) >= nv:
                                for tok in tail[:nv]:
                                    if "," in tok:
                                        vs, us = tok.split(",", 1)
                                        v_idxs.append(int(vs))
                                        uv_idxs.append(int(us) if us else -1)
                                    else:
                                        v_idxs.append(int(tok))
                                        uv_idxs.append(-1)
                            else:
                                # Fallback for comma-terminated bare vertex lists ("0, 1, 2,").
                                bare = [t for t in re.split(r"[\s,]+", rhs_str) if t]
                                for tok in bare[idx_nv + 1 : idx_nv + 1 + nv]:
                                    v_idxs.append(int(tok))
                                    uv_idxs.append(-1)
                            faces.append(
                                _Raw3doFace(
                                    mat_idx=mat_idx,
                                    face_type=face_type,
                                    geo_mode=geo_mode,
                                    light_mode=light_mode,
                                    tex_mode=tex_mode,
                                    vert_idxs=v_idxs,
                                    uv_idxs=uv_idxs,
                                )
                            )
                            i += 1
                        continue
                    i += 1

                meshes.append(_Raw3doMesh(idx=mesh_idx, name=mesh_name, verts=verts, uvs=uvs, faces=faces))
                continue

            i += 1
            continue

        if section == "HIERARCHYDEF":
            if upper.startswith("HIERARCHY NODES "):
                ncount = int(line.split()[2])
                i += 1
                for _ in range(ncount):
                    if i >= n or lines[i].upper().startswith("SECTION:"):
                        break
                    lhs, rhs_s = lines[i].split(":", 1)
                    idx = int(lhs.strip())
                    p = rhs_s.split()
                    # flags type mesh parent child sibling numChildren x y z pitch yaw roll pivotx pivoty pivotz hnode_name
                    nodes.append(
                        _Raw3doNode(
                            idx=idx,
                            flags=int(p[0], 0),
                            node_type=int(p[1], 0),
                            mesh_idx=int(p[2]),
                            parent_idx=int(p[3]),
                            pos=(float(p[7]), float(p[8]), float(p[9])),
                            rot=(float(p[10]), float(p[11]), float(p[12])),
                            pivot=(float(p[13]), float(p[14]), float(p[15])),
                            name=p[16],
                        )
                    )
                    i += 1
                continue
            i += 1
            continue

        i += 1

    if not nodes:
        raise ValueError("3DO missing HIERARCHYDEF nodes")
    meshes.sort(key=lambda m: m.idx)
    nodes.sort(key=lambda nd: nd.idx)
    return _Raw3doModel(
        version=version,
        materials=materials,
        radius=radius,
        insert_offset=insert_offset,
        geoset0_meshes=meshes,
        nodes=nodes,
    )


# ---------------------------------------------------------------------------
# UV-tile Sutherland-Hodgman clipping & smooth normal builder
# ---------------------------------------------------------------------------

_PolyVert = tuple[float, float, float, float, float]  # (x, y, z, u, v)


def _clip_poly_uv_axis(
    poly: list[_PolyVert], axis: int, bound: float, keep_ge: bool
) -> list[_PolyVert]:
    if not poly:
        return []
    out: list[_PolyVert] = []
    n = len(poly)
    uv_col = 3 + axis
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        va, vb = a[uv_col], b[uv_col]
        ina = (va >= bound - 1e-7) if keep_ge else (va <= bound + 1e-7)
        inb = (vb >= bound - 1e-7) if keep_ge else (vb <= bound + 1e-7)
        if ina and inb:
            out.append(b)
        elif ina and not inb:
            denom = vb - va
            t = (bound - va) / denom if abs(denom) > 1e-12 else 0.0
            out.append(tuple(a[k] + t * (b[k] - a[k]) for k in range(5)))  # type: ignore[arg-type]
        elif not ina and inb:
            denom = vb - va
            t = (bound - va) / denom if abs(denom) > 1e-12 else 0.0
            out.append(tuple(a[k] + t * (b[k] - a[k]) for k in range(5)))  # type: ignore[arg-type]
            out.append(b)
    return out


def _clip_tri_to_unit_uv(
    tri: list[_PolyVert], eps: float = _UV_CLAMP_EPS
) -> list[tuple[_PolyVert, _PolyVert, _PolyVert]]:
    """Clip a triangle into [0.0, 1.0] UV tiles using Sutherland-Hodgman."""
    us = [p[3] for p in tri]
    vs = [p[4] for p in tri]
    u_min, u_max = min(us), max(us)
    v_min, v_max = min(vs), max(vs)

    # Fast path: triangle fits inside one tile (allowing tiny edge bleed <= eps).
    cu = math.floor((u_min + u_max) * 0.5)
    cv = math.floor((v_min + v_max) * 0.5)
    if (
        u_min - cu >= -eps
        and u_max - cu <= 1.0 + eps
        and v_min - cv >= -eps
        and v_max - cv <= 1.0 + eps
    ):
        shifted: list[_PolyVert] = [
            (
                p[0],
                p[1],
                p[2],
                max(0.0, min(1.0, p[3] - cu)),
                max(0.0, min(1.0, p[4] - cv)),
            )
            for p in tri
        ]
        return [(shifted[0], shifted[1], shifted[2])]

    # General path: split across integer U and V tile boundaries.
    tu0 = math.floor(u_min + 1e-6)
    tu1 = max(tu0, math.floor(u_max - 1e-6))
    tv0 = math.floor(v_min + 1e-6)
    tv1 = max(tv0, math.floor(v_max - 1e-6))

    result: list[tuple[_PolyVert, _PolyVert, _PolyVert]] = []
    for tu in range(tu0, tu1 + 1):
        for tv in range(tv0, tv1 + 1):
            poly = _clip_poly_uv_axis(tri, 0, float(tu), True)
            poly = _clip_poly_uv_axis(poly, 0, float(tu + 1), False)
            poly = _clip_poly_uv_axis(poly, 1, float(tv), True)
            poly = _clip_poly_uv_axis(poly, 1, float(tv + 1), False)
            if len(poly) < 3:
                continue
            remapped: list[_PolyVert] = [
                (
                    p[0],
                    p[1],
                    p[2],
                    max(0.0, min(1.0, p[3] - tu)),
                    max(0.0, min(1.0, p[4] - tv)),
                )
                for p in poly
            ]
            for k in range(1, len(remapped) - 1):
                result.append((remapped[0], remapped[k], remapped[k + 1]))
    return result


def _compute_smooth_normals(verts: list[Vec3], tris: list[TriFace]) -> list[Vec3]:
    """Compute area-weighted unit vertex normals from outward CCW triangles."""
    acc = [[0.0, 0.0, 0.0] for _ in range(len(verts))]
    for t in tris:
        i0, i1, i2 = t.verts
        x0, y0, z0 = verts[i0]
        x1, y1, z1 = verts[i1]
        x2, y2, z2 = verts[i2]
        e1x, e1y, e1z = x1 - x0, y1 - y0, z1 - z0
        e2x, e2y, e2z = x2 - x0, y2 - y0, z2 - z0
        nx = e1y * e2z - e1z * e2y
        ny = e1z * e2x - e1x * e2z
        nz = e1x * e2y - e1y * e2x
        for vi in (i0, i1, i2):
            acc[vi][0] += nx
            acc[vi][1] += ny
            acc[vi][2] += nz

    normals: list[Vec3] = []
    for nx, ny, nz in acc:
        length = math.sqrt(nx * nx + ny * ny + nz * nz)
        if length > 1e-12:
            normals.append((nx / length, ny / length, nz / length))
        else:
            normals.append((0.0, 1.0, 0.0))
    return normals


_PARTS = {
    "k_hip": "hip hips pelvis skirt", "k_torso": "torso chest", "k_neck": "neck", "k_head": "head",
    "k_rshouldr": "rshouldr rshoulder rarm ruparm rbicep", "k_rforearm": "rforearm r4arm rfarm rlowarm", "k_rhand": "rhand",
    "k_lshouldr": "lshouldr lshoulder larm luparm lbicep", "k_lforearm": "lforearm l4arm lfarm llowarm", "k_lhand": "lhand",
    "k_rthigh": "rthigh rleg rupleg", "k_rcalf": "rcalf rshin rlowleg", "k_rfoot": "rfoot",
    "k_lthigh": "lthigh lleg lupleg", "k_lcalf": "lcalf lshin llowleg", "k_lfoot": "lfoot"}
_PART_OF = {word: part for part, words in _PARTS.items() for word in words.split()}


def body_part(name: str) -> str:
    """The player skeleton's name for a part of any of the games' people: Jerec's `l4arm`, Sariss's `s_lforearm`."""
    plain = name.lower()
    head, _, rest = plain.partition("_")
    for word in (plain, rest if len(head) <= 3 else "", plain[2:] if plain.startswith("st") else ""):
        if word in _PART_OF:
            return _PART_OF[word]
    return plain


# The player skeleton: name, parent, and for a body that lacks the part, where it is from its parent.
_PLAYER_NODES: list[tuple[str, int, Vec3]] = [
    ("$$$dummy", -1, (0.0, 0.0, 0.0)), ("$$$dummy", 0, (0.0, 0.0, 0.0)), ("k_hip", 0, (0.0, 0.0, 0.0)),
    ("k_lcalf", 8, (-0.0028, 0.0002, -0.0469)), ("k_lfoot", 3, (0.0, 0.0034, -0.0471)), ("k_lforearm", 7, (0.0, 0.0, -0.034)),
    ("k_lhand", 5, (0.0, 0.0, -0.028)), ("k_lshouldr", 17, (0.0, 0.0, 0.0)), ("k_lthigh", 2, (-0.0085, 0.0009, -0.0007)),
    ("k_rcalf", 14, (0.003, 0.0002, -0.0461)), ("k_rfoot", 9, (-0.0002, 0.0034, -0.0475)), ("k_rforearm", 13, (0.0, 0.0, -0.034)),
    ("k_rhand", 11, (0.0, 0.0, -0.028)), ("k_rshouldr", 17, (0.0, 0.0, 0.0)), ("k_rthigh", 2, (0.0087, 0.0009, -0.0014)),
    ("k_head", 16, (0.0, 0.0, 0.0)), ("k_neck", 17, (0.0, 0.0, 0.0)), ("k_torso", 1, (0.0, 0.0, 0.0))]


def as_player(raw: _Raw3doModel) -> _Raw3doModel:
    """A character of the campaign on the player's eighteen nodes.

    Boc, Gorc, Pic and Maw have skeletons of their own: flaps, ears and straps go to the part they hang on, the
    lightsabers are left out (sabers.py takes them), and what a body lacks gets a node without a mesh: Gorc's
    hips and neck, Maw's legs. The parts keep their places and sizes.
    """
    names = [node.name.lower() for node in raw.nodes]
    if len(raw.nodes) == 18 and "k_hip" in names:
        return raw
    by_idx = {node.idx: node for node in raw.nodes}

    def place(idx: int) -> Vec3:
        out = (0.0, 0.0, 0.0)
        while idx >= 0:
            out = tuple(a + b for a, b in zip(out, by_idx[idx].pos))  # type: ignore[assignment]
            idx = by_idx[idx].parent_idx
        return out

    goes_to: dict[int, str] = {}
    at: dict[str, Vec3] = {}
    for node in raw.nodes:
        part = body_part(node.name)
        if part.startswith("k_"):
            at[part] = place(node.idx)
    for node in raw.nodes:
        up: int = node.idx
        while up >= 0 and not body_part(by_idx[up].name).startswith("k_") and "saber" not in by_idx[up].name.lower():
            up = by_idx[up].parent_idx
        if up >= 0 and "saber" not in by_idx[up].name.lower():
            goes_to[node.idx] = body_part(by_idx[up].name)
    if "k_hip" not in at:
        left, right = at["k_lthigh"], at["k_rthigh"]
        at["k_hip"] = tuple((a + b) / 2 for a, b in zip(left, right))  # type: ignore[assignment]
    at.setdefault("k_neck", at["k_head"])
    pending = [name for name, _, _ in _PLAYER_NODES if name.startswith("k_") and name not in at]
    while pending:
        name = pending.pop(0)
        _, parent, offset = next(row for row in _PLAYER_NODES if row[0] == name)
        above = _PLAYER_NODES[parent][0]
        if above in at:
            at[name] = tuple(a + b for a, b in zip(at[above], offset))  # type: ignore[assignment]
        else:
            pending.append(name)

    meshes: list[_Raw3doMesh] = []
    nodes: list[_Raw3doNode] = []
    for idx, (name, parent, _) in enumerate(_PLAYER_NODES):
        mesh = _Raw3doMesh(len(meshes), name, [], [], [])
        for node in raw.nodes:
            if goes_to.get(node.idx) != name or not 0 <= node.mesh_idx < len(raw.geoset0_meshes):
                continue
            own = raw.geoset0_meshes[node.mesh_idx]
            shift = tuple(p + q - r for p, q, r in zip(place(node.idx), node.pivot, at[name]))
            verts, uvs = len(mesh.verts), len(mesh.uvs)
            mesh.verts += [tuple(a + b for a, b in zip(v, shift)) for v in own.verts]  # type: ignore[misc]
            mesh.uvs += own.uvs
            mesh.faces += [_Raw3doFace(f.mat_idx, f.face_type, f.geo_mode, f.light_mode, f.tex_mode,
                                       [v + verts for v in f.vert_idxs], [u + uvs if u >= 0 else u for u in f.uv_idxs])
                           for f in own.faces]
        here = at.get(name, (0.0, 0.0, 0.0))
        above = at.get(_PLAYER_NODES[parent][0], (0.0, 0.0, 0.0)) if parent >= 0 else (0.0, 0.0, 0.0)
        nodes.append(_Raw3doNode(idx, 0, 0, len(meshes), parent, tuple(a - b for a, b in zip(here, above)),  # type: ignore[arg-type]
                                 (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), name))
        meshes.append(mesh)
    return _Raw3doModel(raw.version, raw.materials, raw.radius, raw.insert_offset, meshes, nodes)


def _build_part_from_raw(
    raw_model: _Raw3doModel,
    raw_mesh: _Raw3doMesh,
    pivot_jk: Vec3,
    materials: dict[str, MatTexture],
    *,
    mirror_x_tk: bool,
    rot_tk: Mat3,
    jk_node_idx: int,
    jk_node_name: str,
    tk_bone_id: int,
    joint_world_m: Vec3,
    child_world_m: Vec3 | None,
) -> MeshPart:
    """Convert one JK mesh node into a TK-axis `MeshPart` with clipped UVs & normals."""
    vert_map: dict[tuple[int, int, int], int] = {}
    verts: list[Vec3] = []
    tris: list[TriFace] = []

    def intern_vert(p: Vec3) -> int:
        key = (round(p[0] * 1_000_000), round(p[1] * 1_000_000), round(p[2] * 1_000_000))
        existing = vert_map.get(key)
        if existing is not None:
            return existing
        idx = len(verts)
        verts.append(p)
        vert_map[key] = idx
        return idx

    px, py, pz = pivot_jk
    for face in raw_mesh.faces:
        if face.geo_mode == 0:
            # NotDrawn (e.g. Rebel Commander `kyrm.3do` hides 3 officer-cap faces).
            continue
        nv = len(face.vert_idxs)
        if nv < 3:
            continue

        if 0 <= face.mat_idx < len(raw_model.materials):
            base_mat = raw_model.materials[face.mat_idx].lower()
        else:
            base_mat = "__solid_default__"

        is_solid_face = face.geo_mode == 3
        if is_solid_face and base_mat in materials and not materials[base_mat].is_solid:
            mat_key = f"{base_mat}#solid"
        else:
            mat_key = base_mat
        mat_tex = materials[mat_key]
        double_sided = bool(face.face_type & 0x01)

        # Build local TK positions (meters) + raw top-down normalized UVs for the face polygon.
        poly_pts: list[_PolyVert] = []
        for vi, uvi in zip(face.vert_idxs, face.uv_idxs):
            vx, vy, vz = raw_mesh.verts[vi]
            tx, ty, tz = jk_to_tk((vx + px) * JKU_TO_METERS, (vy + py) * JKU_TO_METERS, (vz + pz) * JKU_TO_METERS)
            if mirror_x_tk:
                tx = -tx
            rx, ry, rz = _mat3_vec(rot_tk, (tx, ty, tz))
            if is_solid_face or mat_tex.is_solid or uvi < 0 or uvi >= len(raw_mesh.uvs):
                u, v = 0.5, 0.5
            else:
                u_px, v_px = raw_mesh.uvs[uvi]
                u = u_px / mat_tex.width
                v = 1.0 + (v_px / mat_tex.height)
            poly_pts.append((rx, ry, rz, u, v))

        # Fan N-gon (N <= 7) into triangles, reversing winding when X-mirrored.
        for k in range(1, nv - 1):
            tri_raw = [poly_pts[0], poly_pts[k + 1], poly_pts[k]] if mirror_x_tk else [poly_pts[0], poly_pts[k], poly_pts[k + 1]]
            if is_solid_face or mat_tex.is_solid:
                clipped = [(tri_raw[0], tri_raw[1], tri_raw[2])]
            else:
                clipped = _clip_tri_to_unit_uv(tri_raw)
            for p0, p1, p2 in clipped:
                i0 = intern_vert((p0[0], p0[1], p0[2]))
                i1 = intern_vert((p1[0], p1[1], p1[2]))
                i2 = intern_vert((p2[0], p2[1], p2[2]))
                if i0 == i1 or i1 == i2 or i2 == i0:
                    continue
                tris.append(
                    TriFace(
                        verts=(i0, i1, i2),
                        uvs=((p0[3], p0[4]), (p1[3], p1[4]), (p2[3], p2[4])),
                        mat_name=mat_key,
                        double_sided=double_sided,
                    )
                )

    normals = _compute_smooth_normals(verts, tris)
    return MeshPart(
        jk_node_idx=jk_node_idx,
        jk_node_name=jk_node_name,
        tk_bone_id=tk_bone_id,
        verts=verts,
        normals=normals,
        tris=tris,
        jk_joint_world_m=joint_world_m,
        jk_child_joint_world_m=child_world_m,
    )


def _decode_used_materials(
    assets: SithAssets, raw_model: _Raw3doModel, prefer: str, palette: str = ""
) -> dict[str, MatTexture]:
    """Decode all materials actually referenced by visible Geoset 0 faces.

    The campaign's characters are painted with the colors of the level that they appear in: `palette`.
    """
    cmp_rgb = assets.palette(palette)
    needed_tex: set[str] = set()
    needed_solid: set[str] = set()
    for node in raw_model.nodes:
        if node.mesh_idx < 0 or node.mesh_idx >= len(raw_model.geoset0_meshes):
            continue
        mesh = raw_model.geoset0_meshes[node.mesh_idx]
        for face in mesh.faces:
            if face.geo_mode == 0:
                continue
            if 0 <= face.mat_idx < len(raw_model.materials):
                mname = raw_model.materials[face.mat_idx].lower()
                if face.geo_mode == 3:
                    needed_solid.add(mname)
                else:
                    needed_tex.add(mname)

    materials: dict[str, MatTexture] = {}
    for mname in sorted(needed_tex | needed_solid):
        raw_mat = assets.read_mat(mname, prefer=prefer)
        decoded = decode_mat(raw_mat, cmp_rgb, mname, force_solid=False)
        materials[mname] = decoded
        if mname in needed_solid and not decoded.is_solid:
            materials[f"{mname}#solid"] = decode_mat(raw_mat, cmp_rgb, f"{mname}#solid", force_solid=True)

    if any(
        face.geo_mode != 0 and not (0 <= face.mat_idx < len(raw_model.materials))
        for node in raw_model.nodes
        if 0 <= node.mesh_idx < len(raw_model.geoset0_meshes)
        for face in raw_model.geoset0_meshes[node.mesh_idx].faces
    ):
        materials["__solid_default__"] = MatTexture(
            name="__solid_default__", width=4, height=4, rgba=bytes((128, 128, 128, 255)) * 16, is_solid=True
        )
    return materials


def _compute_upright_world_joints_tk(raw_model: _Raw3doModel) -> dict[int, Vec3]:
    """Compute zero-rotation upright joint positions in TK axes (meters, ungrounded)."""
    world_jk: dict[int, Vec3] = {}
    nodes_by_idx = {nd.idx: nd for nd in raw_model.nodes}

    def get_jk(idx: int) -> Vec3:
        if idx in world_jk:
            return world_jk[idx]
        nd = nodes_by_idx[idx]
        if nd.parent_idx < 0:
            world_jk[idx] = nd.pos
        else:
            px, py, pz = get_jk(nd.parent_idx)
            world_jk[idx] = (px + nd.pos[0], py + nd.pos[1], pz + nd.pos[2])
        return world_jk[idx]

    out: dict[int, Vec3] = {}
    for nd in raw_model.nodes:
        jx, jy, jz = get_jk(nd.idx)
        out[nd.idx] = jk_to_tk(jx * JKU_TO_METERS, jy * JKU_TO_METERS, jz * JKU_TO_METERS)
    return out


def _measure_feet_and_crown_y(raw_model: _Raw3doModel, world_tk: dict[int, Vec3]) -> tuple[float, float]:
    y_min = float("inf")
    y_max = float("-inf")
    for nd in raw_model.nodes:
        if nd.mesh_idx < 0 or nd.mesh_idx >= len(raw_model.geoset0_meshes):
            continue
        mesh = raw_model.geoset0_meshes[nd.mesh_idx]
        _, wy, _ = world_tk[nd.idx]
        pz = nd.pivot[2]
        for vx, vy, vz in mesh.verts:
            ty = wy + (vz + pz) * JKU_TO_METERS
            if ty < y_min:
                y_min = ty
            if ty > y_max:
                y_max = ty
    if not math.isfinite(y_min):
        return 0.0, 1.84
    feet = [nd for nd in raw_model.nodes if nd.idx in (4, 10) and not raw_model.geoset0_meshes[nd.mesh_idx].verts]
    if feet:                                            # Maw floats as high as if he stood
        y_min = min(world_tk[nd.idx][1] for nd in feet) - 0.073
    return y_min, y_max


def _compute_tpose_world_joints_tk(upright_tk: dict[int, Vec3], feet_y_m: float) -> dict[int, Vec3]:
    """Return grounded TK joint world positions with T-pose arm rotations applied."""
    grounded = {idx: (p[0], p[1] - feet_y_m, p[2]) for idx, p in upright_tk.items()}

    def vec_sub(a: Vec3, b: Vec3) -> Vec3:
        return (a[0] - b[0], a[1] - b[1], a[2] - b[2])

    def vec_add(a: Vec3, b: Vec3) -> Vec3:
        return (a[0] + b[0], a[1] + b[1], a[2] + b[2])

    # Rotate right arm chain (13 -> 11 -> 12) into horizontal -X T-pose.
    if 13 in grounded and 11 in grounded and 12 in grounded:
        r_upper_off = _mat3_vec(_arm_tpose_matrix(13), vec_sub(grounded[11], grounded[13]))
        r_lower_off = _mat3_vec(_arm_tpose_matrix(11), vec_sub(grounded[12], grounded[11]))
        grounded[11] = vec_add(grounded[13], r_upper_off)
        grounded[12] = vec_add(grounded[11], r_lower_off)

    # Rotate left arm chain (7 -> 5 -> 6) into horizontal +X T-pose.
    if 7 in grounded and 5 in grounded and 6 in grounded:
        l_upper_off = _mat3_vec(_arm_tpose_matrix(7), vec_sub(grounded[5], grounded[7]))
        l_lower_off = _mat3_vec(_arm_tpose_matrix(5), vec_sub(grounded[6], grounded[5]))
        grounded[5] = vec_add(grounded[7], l_upper_off)
        grounded[6] = vec_add(grounded[5], l_lower_off)

    return grounded


def _read_body(assets: SithAssets, spec: FighterSpec) -> tuple[_Raw3doModel, dict[str, MatTexture]]:
    """A fighter on the player's eighteen nodes, and his textures."""
    if spec.source_game == "sote":
        figure = assets.figure(spec.model_3do)
        return figure.model, figure.materials
    raw_model = as_player(parse_3do(assets.read_3do(spec.model_3do, prefer=spec.source_game)))
    return raw_model, _decode_used_materials(assets, raw_model, prefer=spec.source_game, palette=spec.palette)


# Optional hanging cloth on a Shadows fighter. The templates carrying it
# have a free track after their weapons. Map the parent to the JK node index.
CLOTH_PARENTS = {"k_cape": 17, "k_skirt": 2}
CLOTH_JOINT = 21


def _body_bones(spec: FighterSpec, nodes: dict[int, _Raw3doNode]) -> dict[int, int]:
    """A separate lower spine should turn with the waist in both the match and the portraits."""
    if spec.source_game != "sote":
        return JK_NODE_TO_TK_BONE
    bones = dict(JK_NODE_TO_TK_BONE)
    if 1 in nodes and nodes[1].name == "k_waist":
        bones[1] = 0x1007
    if 18 in nodes and nodes[18].name in CLOTH_PARENTS:
        bones[18] = 0x1000 | CLOTH_JOINT
    return bones


def load_jk_model(assets: SithAssets, spec: FighterSpec) -> LoadedJkModel:
    """Load a stock JKDF2 / MotS MP fighter into TK-axis T-posed `LoadedJkModel`."""
    raw_model, materials = _read_body(assets, spec)

    upright_tk = _compute_upright_world_joints_tk(raw_model)
    feet_y_m, crown_y_m = _measure_feet_and_crown_y(raw_model, upright_tk)
    height_m = crown_y_m - feet_y_m
    tpose_joints = _compute_tpose_world_joints_tk(upright_tk, feet_y_m)
    pelvis_y_m = tpose_joints[2][1] if 2 in tpose_joints else 1.022

    nodes_by_idx = {nd.idx: nd for nd in raw_model.nodes}
    parts: dict[int, MeshPart] = {}

    bones = _body_bones(spec, nodes_by_idx)
    for jk_idx, tk_bone in bones.items():
        node = nodes_by_idx[jk_idx]
        child_jk = JK_BONE_CHILD_NODE.get(jk_idx)
        child_pos = tpose_joints.get(child_jk) if child_jk is not None else None

        # Mirror node 6 (`k_lhand`) when node 12 (`k_rhand`) is empty (true for all 30 stock models).
        if jk_idx == 12 and (node.mesh_idx < 0 or len(raw_model.geoset0_meshes[node.mesh_idx].verts) == 0):
            lhand_node = nodes_by_idx[6]
            src_mesh = raw_model.geoset0_meshes[lhand_node.mesh_idx]
            src_pivot = lhand_node.pivot
            mirror = True
        else:
            src_mesh = raw_model.geoset0_meshes[node.mesh_idx]
            src_pivot = node.pivot
            mirror = False

        parts[tk_bone] = _build_part_from_raw(
            raw_model,
            src_mesh,
            src_pivot,
            materials,
            mirror_x_tk=mirror,
            rot_tk=_arm_tpose_matrix(jk_idx),
            jk_node_idx=jk_idx,
            jk_node_name=node.name,
            tk_bone_id=tk_bone,
            joint_world_m=tpose_joints[jk_idx],
            child_world_m=child_pos,
        )

    return LoadedJkModel(
        slug=spec.id,
        source_3do=spec.model_3do,
        parts=parts,
        materials=materials,
        height_m=height_m,
        pelvis_y_m=pelvis_y_m,
    )


def load_jk_model_world_pose(assets: SithAssets, spec: FighterSpec) -> LoadedJkModel:
    """Load a stock JKDF2 / MotS MP fighter in an upright heroic combat-ready world pose.

    Every `MeshPart.verts` and `MeshPart.normals` is already in grounded world space
    (TK axes: -X right, +Y up with feet at Y=0, +Z forward, meters), with arms naturally
    lowered and slightly bent forward in a ready stance (NOT T-pose) for portrait and
    turntable hologram rendering.
    """
    raw_model, materials = _read_body(assets, spec)

    upright_tk = _compute_upright_world_joints_tk(raw_model)
    feet_y_m, crown_y_m = _measure_feet_and_crown_y(raw_model, upright_tk)
    height_m = crown_y_m - feet_y_m
    grounded = {idx: (p[0], p[1] - feet_y_m, p[2]) for idx, p in upright_tk.items()}
    pelvis_y_m = grounded[2][1] if 2 in grounded else 1.022

    # Natural heroic ready stance: subtle outward shoulder relax and forward forearm bend.
    # In TK right-handed coords (+X left, +Y up, +Z forward):
    #   Rx(-deg) swings a downward (-Y) limb forward (+Z)!
    #   Rz(-deg) swings a downward (-Y) limb right (-X); Rz(+deg) swings left (+X).
    pose_rot: dict[int, Mat3] = {
        13: _mat3_mul(_mat3_rot_x(-8.0), _mat3_rot_z(-5.0)),   # R upper arm: slightly out & forward
        11: _mat3_mul(_mat3_rot_x(-24.0), _mat3_rot_z(-3.0)),  # R forearm: ready bend forward
        12: _mat3_mul(_mat3_rot_x(-24.0), _mat3_rot_z(-3.0)),  # R hand: matches R forearm
        7: _mat3_mul(_mat3_rot_x(-8.0), _mat3_rot_z(+5.0)),    # L upper arm: slightly out & forward
        5: _mat3_mul(_mat3_rot_x(-24.0), _mat3_rot_z(+3.0)),   # L forearm: ready bend forward
        6: _mat3_mul(_mat3_rot_x(-24.0), _mat3_rot_z(+3.0)),   # L hand: matches L forearm
    }

    def vec_sub(a: Vec3, b: Vec3) -> Vec3:
        return (a[0] - b[0], a[1] - b[1], a[2] - b[2])

    def vec_add(a: Vec3, b: Vec3) -> Vec3:
        return (a[0] + b[0], a[1] + b[1], a[2] + b[2])

    posed_joints = dict(grounded)
    if 13 in posed_joints and 11 in posed_joints and 12 in posed_joints:
        posed_joints[11] = vec_add(posed_joints[13], _mat3_vec(pose_rot[13], vec_sub(grounded[11], grounded[13])))
        posed_joints[12] = vec_add(posed_joints[11], _mat3_vec(pose_rot[11], vec_sub(grounded[12], grounded[11])))
    if 7 in posed_joints and 5 in posed_joints and 6 in posed_joints:
        posed_joints[5] = vec_add(posed_joints[7], _mat3_vec(pose_rot[7], vec_sub(grounded[5], grounded[7])))
        posed_joints[6] = vec_add(posed_joints[5], _mat3_vec(pose_rot[5], vec_sub(grounded[6], grounded[5])))

    nodes_by_idx = {nd.idx: nd for nd in raw_model.nodes}
    parts: dict[int, MeshPart] = {}

    bones = _body_bones(spec, nodes_by_idx)
    for jk_idx, tk_bone in bones.items():
        node = nodes_by_idx[jk_idx]
        rot = pose_rot.get(jk_idx, _mat3_identity())
        if jk_idx == 12 and (node.mesh_idx < 0 or len(raw_model.geoset0_meshes[node.mesh_idx].verts) == 0):
            lhand_node = nodes_by_idx[6]
            src_mesh = raw_model.geoset0_meshes[lhand_node.mesh_idx]
            src_pivot = lhand_node.pivot
            mirror = True
        else:
            src_mesh = raw_model.geoset0_meshes[node.mesh_idx]
            src_pivot = node.pivot
            mirror = False

        local_part = _build_part_from_raw(
            raw_model,
            src_mesh,
            src_pivot,
            materials,
            mirror_x_tk=mirror,
            rot_tk=rot,
            jk_node_idx=jk_idx,
            jk_node_name=node.name,
            tk_bone_id=tk_bone,
            joint_world_m=posed_joints[jk_idx],
            child_world_m=None,
        )
        jx, jy, jz = posed_joints[jk_idx]
        world_verts = [(vx + jx, vy + jy, vz + jz) for vx, vy, vz in local_part.verts]
        parts[tk_bone] = MeshPart(
            jk_node_idx=local_part.jk_node_idx,
            jk_node_name=local_part.jk_node_name,
            tk_bone_id=local_part.tk_bone_id,
            verts=world_verts,
            normals=local_part.normals,
            tris=local_part.tris,
            jk_joint_world_m=posed_joints[jk_idx],
            jk_child_joint_world_m=None,
        )

    return LoadedJkModel(
        slug=spec.id,
        source_3do=spec.model_3do,
        parts=parts,
        materials=materials,
        height_m=height_m,
        pelvis_y_m=pelvis_y_m,
    )
