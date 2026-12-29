"""Jedi Knight's and Mysteries of the Sith's weapons in the hands of the roster's fighters.

What a weapon is: a model from the player's own archives, where the palm holds it, and what comes out of it. Who
carries which follows the games: the computer's characters (their `weapon=` templates), and the personalities of
MotS multiplayer (misc/per/*.per with misc/models.dat). The values of the shots start from the projectiles'
templates, brought to the scale of a fighting game.

A gun's model points its muzzle along +Z with +Y up, in metres (sith.jk_to_tk axes: -X right, +Y up, +Z ahead).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
import math

from .anim import _apply
from .arms import AGAIN, Shot, light
from .sith import (Mat3, SithAssets, Vec3, _build_part_from_raw, _compute_upright_world_joints_tk,
                   _decode_used_materials, _mat3_identity, parse_3do)
from .tk_disc import ParsedBmdNode
from .types import MatTexture, MeshPart, TriFace


@dataclass(frozen=True)
class Weapon:
    """A weapon: its model, how it is held, and what comes out of it by name ("fire" and "second" are the triggers)."""

    id: str
    name: str
    models: tuple[tuple[str, str], ...]                 # (game, .3do), the first there is
    grip: Vec3                      # where the right palm holds it, in the model
    hold: str = "rifle"             # rifle or pistol
    scale: float = 1.0
    muzzle: float | None = None     # along Z, the model's end if not given
    materials: tuple[str, ...] = ()                     # take only these faces out of the model
    points_down: bool = False       # the model hangs in a character's hand
    shots: dict[str, Shot] = field(default_factory=dict)
    draw: str = "df_rif_ready"
    away: str = "putweaponaway01"


@dataclass
class WeaponMesh:
    part: MeshPart                  # vertices from the grip, in metres
    materials: dict[str, MatTexture]
    front: float                    # the muzzle's and the stock's end from the grip
    back: float
    height: float                   # the barrel over the grip


# How each template's program and animations hold a gun: the barrel's direction and the gun's top side in the
# axes of the weapon joint (0x1011). Measured on the template's own gun.
HOLDS: dict[str, tuple[Vec3, Vec3]] = {
    "ch": ((-0.81, 0.0, 0.587), (0.587, 0.0, 0.81)),
    "bf": ((-0.87, 0.0, 0.49), (0.49, 0.0, 0.87)),
    "hs": ((-0.98, -0.12, -0.135), (-0.14, 0.04, 0.99)),
}
# The palm of Jedi Knight's hands from the wrist joint, for a scale of 1683 units a metre.
_PALM: Vec3 = (-110.0, -25.0, 0.0)
_UNITS = 1720.0 / 1.022


def _normal(v: Vec3) -> Vec3:
    length = math.sqrt(sum(c * c for c in v))
    return (v[0] / length, v[1] / length, v[2] / length)


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def gun_axes(ahead: Vec3, up: Vec3) -> Mat3:
    """The turn that brings a model (+Z ahead, +Y up) to these directions."""
    z = _normal(ahead)
    along = sum(z[i] * up[i] for i in range(3))
    y = _normal(tuple(up[i] - along * z[i] for i in range(3)))  # type: ignore[arg-type]
    x = _cross(y, z)
    return tuple((x[i], y[i], z[i]) for i in range(3))  # type: ignore[return-value]


def load_model(assets: SithAssets, name: str) -> WeaponMesh:
    """Any model as one mesh, its origin where it is."""
    mesh = load_weapon(assets, Weapon(name, name, (("jkdf2", name), ("mots", name)), (0.0, 0.0, 0.0)))
    if mesh is None:
        raise KeyError(f"no model {name}")
    return mesh


def load_weapon(assets: SithAssets, weapon: Weapon) -> WeaponMesh | None:
    """The weapon's model from the archives there are, or None if they do not have it."""
    data = game = None
    for game, name in weapon.models:
        try:
            data = assets.read_3do(name, prefer=game)
            break
        except (FileNotFoundError, KeyError):
            continue
    if data is None:
        return None
    raw = parse_3do(data)
    materials = _decode_used_materials(assets, raw, prefer=game)
    places = _compute_upright_world_joints_tk(raw)
    verts: list[Vec3] = []
    normals: list[Vec3] = []
    tris: list[TriFace] = []
    for node in raw.nodes:
        if not 0 <= node.mesh_idx < len(raw.geoset0_meshes) or not raw.geoset0_meshes[node.mesh_idx].verts:
            continue
        part = _build_part_from_raw(raw, raw.geoset0_meshes[node.mesh_idx], node.pivot, materials, mirror_x_tk=False,
                                    rot_tk=_mat3_identity(), jk_node_idx=node.idx, jk_node_name=node.name,
                                    tk_bone_id=0x1011, joint_world_m=(0.0, 0.0, 0.0), child_world_m=None)
        base, at = len(verts), places[node.idx]
        verts += [tuple(v[i] + at[i] for i in range(3)) for v in part.verts]  # type: ignore[misc]
        normals += part.normals
        tris += [replace(t, verts=tuple(v + base for v in t.verts)) for t in part.tris]  # type: ignore[arg-type]
    if weapon.materials:
        tris = [t for t in tris if t.mat_name.lower().startswith(weapon.materials)]
    used = sorted({v for t in tris for v in t.verts})
    if not used:
        return None
    number = {v: i for i, v in enumerate(used)}
    verts, normals = [verts[v] for v in used], [normals[v] for v in used]
    tris = [replace(t, verts=tuple(number[v] for v in t.verts)) for t in tris]  # type: ignore[arg-type]
    if weapon.points_down:                                  # hanging: -Y is ahead, +Z the top side
        verts = [(x, z, -y) for x, y, z in verts]
        normals = [(x, z, -y) for x, y, z in normals]
        low = [min(v[i] for v in verts) for i in range(3)]
        high = [max(v[i] for v in verts) for i in range(3)]
        middle = tuple((low[i] + high[i]) / 2 for i in range(3))
        verts = [tuple(v[i] - middle[i] for i in range(3)) for v in verts]  # type: ignore[misc]
    s = weapon.scale
    verts = [tuple((v[i] - weapon.grip[i]) * s for i in range(3)) for v in verts]  # type: ignore[misc]
    front = max(v[2] for v in verts) if weapon.muzzle is None else (weapon.muzzle - weapon.grip[2]) * s
    tip = [v for v in verts if v[2] > front - 0.03]
    height = (min(v[1] for v in tip) + max(v[1] for v in tip)) / 2 if tip else 0.0
    part = MeshPart(0, weapon.id, 0x1011, verts, normals, tris, (0.0, 0.0, 0.0), None)
    names = {t.mat_name for t in tris}
    return WeaponMesh(part, {k: v for k, v in materials.items() if k in names}, front, min(v[2] for v in verts), height)


def turned(mesh: WeaponMesh, axes: Mat3, units: float) -> tuple[list[tuple[int, int, int]], list[Vec3]]:
    verts = [tuple(round(c * units) for c in _apply(axes, v)) for v in mesh.part.verts]
    return verts, [_apply(axes, n) for n in mesh.part.normals]  # type: ignore[return-value]


def _marker(node_id: int, place: Vec3) -> ParsedBmdNode:
    return ParsedBmdNode(node_id, tuple(round(c) for c in place), 0, 0, 0, 0, [], [], [], [])  # type: ignore[arg-type]


def held(mesh: WeaponMesh, template: str, units: float, chunks: list[tuple]) -> ParsedBmdNode:
    """The weapon joint with the gun in the palm, and the joints that the game shoots and strikes with.

    0x1012 and 0x1013 are the two ends for blows, 0x1013 the muzzle as well; a shot flies from 0x3001 through it.
    `chunks` is the mesh cut for the model file (bmd._split_part_into_mesh_chunks).
    """
    axes = gun_axes(*HOLDS[template])

    def at(z: float, y: float = mesh.height) -> Vec3:
        return tuple(c * units for c in _apply(axes, (0.0, y, z)))  # type: ignore[return-value]

    palm = tuple(c * units / _UNITS for c in _PALM)
    node = ParsedBmdNode(0x1011, tuple(round(c) for c in palm), 0, 0, 0, 0, [], [], [], [])  # type: ignore[arg-type]
    hang_mesh(node, chunks, 0x0011)
    node.children += [_marker(0x1014, (0.0, 0.0, 0.0)), _marker(0x1012, at(mesh.back * 0.9, 0.0)),
                      _marker(0x1013, at(mesh.front)), _marker(0x3001, at(mesh.front - 0.45))]
    return node


def hang_mesh(node: ParsedBmdNode, chunks: list[tuple], static_id: int) -> None:
    """Put a mesh on a node; what is over 66 corners goes on nodes under it.

    `static_id` is the node's own number without 0x1000: the game looks up under it whether the node is hidden.
    """
    for i, (tpage, clut, verts, normals, groups) in enumerate(chunks):
        if i == 0:
            node.tpage, node.clut, node.verts, node.normals, node.groups = tpage, clut, verts, normals, groups
        else:
            node.children.append(ParsedBmdNode(static_id, (0, 0, 0), 0, tpage, 0, clut, verts, normals, groups, []))


# Where a gun hangs when it is not in use: bone, middle of the gun from the bone's joint, barrel, top side.
STOWED: dict[str, tuple[int, Vec3, Vec3, Vec3]] = {
    "rifle": (0x1008, (30.0, 330.0, -285.0), (0.62, 0.78, 0.0), (0.0, 0.0, -1.0)),
    "pistol": (0x1001, (-205.0, -190.0, 10.0), (0.0, -1.0, 0.0), (0.0, 0.0, 1.0)),
}


def stowed_place(mesh: WeaponMesh, hold: str, units: float) -> tuple[int, tuple[int, int, int], Mat3]:
    """Bone, place and turn of the gun on the back or at the thigh."""
    bone, middle, ahead, up = STOWED[hold]
    axes = gun_axes(ahead, up)
    centre = _apply(axes, (0.0, 0.0, (mesh.front + mesh.back) / 2 * units))
    return bone, tuple(round(middle[i] * units / _UNITS - centre[i]) for i in range(3)), axes  # type: ignore[return-value]


# ---- the arsenal ---------------------------------------------------------------------------------
WHITE, BLUE, ORANGE, GREEN, RED = light(200, 220, 255), light(70, 110, 255), light(255, 150, 50), light(120, 255, 90), light(255, 70, 40)

_BOLT = Shot(speed=0x240, damage=12, image="bolt:bry0", length=0x380, width=0x60, burst="bryx", burst_size=0x280, glow=ORANGE,
             glow_size=0xA0, fire="pistol-1", hit="laserhit01", empty="pistout1")

WEAPONS: dict[str, Weapon] = {w.id: w for w in (
    Weapon(
        "concussion", "Concussion rifle", (("jkdf2", "conp.3do"), ("mots", "conp.3do")), (0.0, 0.10, -0.42), scale=0.82,
        shots={
            "fire": Shot(speed=0x380, damage=14, level=2, push=12, heavy=1, radius=0xA0, blast=0x380, blast_damage=26, image="bolt:con0",
                         length=0x600, width=0x90, burst="conx", burst_size=0x900, glow=WHITE, glow_size=0x180, fire="concuss5",
                         hit="concussionhit01"),
            "second": Shot("blast", 0x380, 2, 0, power=0x3F, poor="fire", level=2, push=12, heavy=1, blast=0x700, blast_damage=36,
                           burst="conx", burst_size=0xC00, glow=WHITE, glow_size=0x300, fire="concuss5", hit="concussionhit01"),
        }),
    Weapon("bryar", "Bryar pistol", (("jkdf2", "bryp.3do"), ("mots", "bryp.3do")), (0.0, -0.06, -0.22), "pistol",
           shots={"fire": _BOLT, "second": replace(_BOLT, count=2, every=5, fan=20)}, draw="df_bry_ready"),
)}
