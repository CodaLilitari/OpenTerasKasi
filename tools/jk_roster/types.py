"""Shared dataclasses and engine constants for the JKDF2 / MotS roster importer.

All geometry/texture structures are strictly clean-room data containers used
between the Sith asset reader (`sith.py`), manifest (`manifest.py`), audio
encoder (`audio.py`), portrait renderer (`portraits.py`), and the Teras Kasi
BMD / texture-pack emitter (`bmd.py`, `tk_disc.py`, `texpack.py`).
"""
from __future__ import annotations

from dataclasses import dataclass, field

# OpenTerasKasi .plr binary slot limits
WSF_MAX_SIZE = 0x19C00          # 105,472 bytes (+0x00000)
BMD_MAX_SIZE = 0x16800          #  92,160 bytes (+0x1A000)
SHADOW_MAX_SIZE = 0x4000        #  16,384 bytes (+0x30800)
BMD_MAX_VERTS_PER_NODE = 66     # Hard scratchpad cap in f_80045428 (must be % 3 == 0)
BMD_MAX_NODES_SAFE = 96         # Safe budget inside 126 KB per-fighter PSX RAM pool
BMD_MAX_POLYS_SAFE = 860        # Hoar, the finest of the game's own nine, has 864, and 378 of those have four corners

# Canonical Teras Kasi core bone IDs (0x1000..0x1014)
TK_BONE_NAMES: dict[int, str] = {
    0x1000: "PELVIS",
    0x1001: "R_THIGH",
    0x1002: "R_SHIN",
    0x1003: "R_FOOT",
    0x1004: "L_THIGH",
    0x1005: "L_SHIN",
    0x1006: "L_FOOT",
    0x1007: "WAIST",
    0x1008: "CHEST",
    0x1009: "NECK",
    0x100A: "HEAD",
    0x100B: "R_UARM",
    0x100C: "R_FARM",
    0x100D: "R_HAND",
    0x100E: "L_UARM",
    0x100F: "L_FARM",
    0x1010: "L_HAND",
    0x1011: "WEAPON_1",
    0x1012: "WEAPON_COL_1",
    0x1013: "WEAPON_COL_2",
    0x1014: "WEAPON_2",
}

# Standard 15-level grayscale + STP=1 hologram palette with CLUT[15]=0x0000 transparent
# background (the game engine applies emerald green tinting via additive vertex color).
HOLO_CLUT_16: tuple[int, ...] = (
    0xFFFF,  # idx  0: lum 248 (peak white highlight), stp=1
    0x8842,  # idx  1: lum  16, stp=1
    0x8C63,  # idx  2: lum  24, stp=1
    0x9084,  # idx  3: lum  32, stp=1
    0x98C6,  # idx  4: lum  48, stp=1
    0xA108,  # idx  5: lum  64, stp=1
    0xA94A,  # idx  6: lum  80, stp=1
    0xB5AD,  # idx  7: lum 104, stp=1
    0xBDEF,  # idx  8: lum 120, stp=1
    0xCA52,  # idx  9: lum 144, stp=1
    0xCE73,  # idx 10: lum 152, stp=1
    0xD6B5,  # idx 11: lum 168, stp=1
    0xE318,  # idx 12: lum 192, stp=1
    0xEF7B,  # idx 13: lum 216, stp=1
    0xF7BD,  # idx 14: lum 232, stp=1
    0x0000,  # idx 15: hardware transparent background (stp=0, RGB=0)
)


@dataclass(frozen=True)
class MatTexture:
    """Decoded material texture (top-row-first 8-bit RGBA)."""

    name: str
    width: int
    height: int
    rgba: bytes
    is_solid: bool = False


@dataclass(frozen=True)
class TriFace:
    """Single textured triangle with UVs already clipped into [0.0, 1.0] top-down."""

    verts: tuple[int, int, int]
    uvs: tuple[tuple[float, float], tuple[float, float], tuple[float, float]]
    mat_name: str
    double_sided: bool = False


@dataclass
class MeshPart:
    """Single body-part mesh mapped to a Teras Kasi skeleton bone.

    `verts` and `normals` are in Teras Kasi axes (-X right, +Y up, +Z forward),
    local to this bone's JK joint pivot, in meters, with T-pose arm rotations
    already applied.
    """

    jk_node_idx: int
    jk_node_name: str
    tk_bone_id: int
    verts: list[tuple[float, float, float]]
    normals: list[tuple[float, float, float]]
    tris: list[TriFace]
    jk_joint_world_m: tuple[float, float, float]
    jk_child_joint_world_m: tuple[float, float, float] | None


@dataclass
class LoadedJkModel:
    """Complete parsed and T-posed JKDF2/MotS fighter model."""

    slug: str
    source_3do: str
    parts: dict[int, MeshPart]
    materials: dict[str, MatTexture]
    height_m: float
    pelvis_y_m: float


@dataclass(frozen=True)
class VoiceTake:
    """A nonverbal cue in a longer recording, in milliseconds."""
    member: str
    start_ms: int
    end_ms: int


@dataclass(frozen=True)
class FighterSpec:
    """Declarative specification for one imported JKDF2/MotS fighter."""

    id: str
    name: str
    group: str
    source_game: str
    model_3do: str
    template: str
    scale_mul: float
    ambient_rgb: tuple[int, int, int]
    alt_tint_rgb: tuple[int, int, int]
    saber_rgb: tuple[int, int, int] | None
    flags: int
    snd_primary: str
    snd_game: str
    voice_clips: dict[int, list[str]]
    weapon: str = ""                # one of weapons.WEAPONS; empty for the template's own or none
    saber: str = ""                 # one of sabers.SABERS
    saber_rgb2: tuple[int, int, int] | None = None      # the second costume's blade
    palette: str = ""               # the colormap of the level he is from, misc/cmp/*.cmp
    own_body: bool = False          # keeps his own proportions: a character of the campaign, not a player skin
    skin: str = ""                  # his player skin, for those who have only Mysteries of the Sith
    voice_takes: dict[int, tuple[VoiceTake, ...]] = field(default_factory=dict)
    unarmed: bool = False           # the template's weapon goes, and none comes in its place
