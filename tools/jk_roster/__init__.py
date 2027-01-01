"""Clean-room JKDF2 / MotS / Shadows of the Empire to OpenTerasKasi optional fighter roster importer package."""
from __future__ import annotations

# What a roster can have. Raise it when one that was built before lacks something that has been added or repaired since:
# the launchers then say so, and offer to build it again (tools/roster_setup.py).
VERSION = 3

from .types import (
    BMD_MAX_SIZE,
    BMD_MAX_VERTS_PER_NODE,
    HOLO_CLUT_16,
    SHADOW_MAX_SIZE,
    TK_BONE_NAMES,
    WSF_MAX_SIZE,
    FighterSpec,
    LoadedJkModel,
    MatTexture,
    MeshPart,
    TriFace,
)

__all__ = [
    "BMD_MAX_SIZE",
    "BMD_MAX_VERTS_PER_NODE",
    "HOLO_CLUT_16",
    "SHADOW_MAX_SIZE",
    "TK_BONE_NAMES",
    "WSF_MAX_SIZE",
    "FighterSpec",
    "LoadedJkModel",
    "MatTexture",
    "MeshPart",
    "TriFace",
    "VERSION",
]
