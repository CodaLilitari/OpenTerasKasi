"""The lightsabers as Jedi Knight and Mysteries of the Sith have them.

A blade's textures, length and width are in the scripts, one jkSetSaberInfo for each (cog/darkjedi_*.cog, MotS's
kyle_m.cog), and the campaign's characters have their hilts in their own models, each in its place in the hand.
Kyle's is sabp.3do, which lies about to be picked up. In his hand the games have a coarse one, sabg.3do.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from .sith import (JKU_TO_METERS, SithAssets, Vec3, _arm_tpose_matrix, _build_part_from_raw, _decode_used_materials, _mat3_rot_x,
                   _mat3_vec, decode_mat, jk_to_tk, parse_3do)
from .types import MatTexture, MeshPart

RGB = tuple[int, int, int]


@dataclass(frozen=True)
class Saber:
    colors: tuple[str, str]                             # the blade's textures, saber<color>0.mat, for the two costumes
    hilts: tuple[tuple[str, str, str], ...] = (("jkdf2", "sabp.3do", ""), ("mots", "sabp.3do", ""))   # game, model, node
    length: float = 0.120                               # Jedi Knight's units, 10 metres each
    base: float = 0.003                                 # half the blade's width
    left: bool = False                                  # held in the left hand
    second: str = ""                                    # the node of another one, for the left hand
    palette: str = ""                                   # the colormap that the hilt is painted for
    size: float = 1.0                                   # hilt and blade; Gorc's would reach across half an arena


_KYLE = (("jkdf2", "sabp.3do", ""), ("mots", "sabp.3do", ""))
KYLE_LENGTH = 0.277                                     # metres, as sabg.3do. sabp.3do is three times as large, and aslant
KYLE_GRIP = (-0.020, 0.091, -0.056)                     # its front end from the joint of the hand, as in MotS's kkboss.3do


def _of(model: str, node: str) -> tuple[tuple[str, str, str], ...]:
    return (("jkdf2", model, node), ("mots", model, node), *_KYLE)


SABERS: dict[str, Saber] = {
    "kyle": Saber(("green", "yellow")),                 # Rahn's, and Yun's after him
    "trainer": Saber(("yellow", "green")),
    "dark_kyle": Saber(("orange", "red")),              # Mysteries of the Sith: at the start, and in the temple
    "rahn": Saber(("green", "green")),
    "jerec": Saber(("red", "red"), _of("je.3do", "saber"), 0.101, palette="20val"),
    "sariss": Saber(("blue", "blue"), _of("sa.3do", "s_saber"), 0.118, palette="17sarris"),
    "yun": Saber(("yellow", "yellow"), _of("yu.3do", "y_saber"), 0.100, palette="01narsh"),
    "boc": Saber(("purple", "purple"), _of("bo.3do", "rsaber"), 0.110, second="lsaber", palette="20val"),
    "gorc": Saber(("orange", "orange"), _of("go.3do", "g_saber"), 0.185, 0.009, palette="11pic", size=0.8),
    "pic": Saber(("orange", "orange"), _of("pi.3do", "saber"), 0.090, left=True, palette="11pic"),
    "maw": Saber(("dred", "dred"), _of("ma.3do", "m_saberon"), 0.125, 0.0045, palette="15maw"),
}


@dataclass
class SaberMesh:
    saber: Saber
    hilt: MeshPart                                      # vertices in metres from where the blade begins, the blade ahead at +z
    grip: Vec3                                          # where that is, from the joint of the hand
    second: MeshPart | None = None
    second_grip: Vec3 = (0.0, 0.0, 0.0)
    materials: dict[str, MatTexture] = field(default_factory=dict)
    rgb: tuple[RGB, RGB] = ((255, 255, 255), (255, 255, 255))
    palettes: tuple[tuple[int, ...], tuple[int, ...]] = ((), ())


def _rings(assets: SithAssets, name: str) -> list[tuple[float, float, float]]:
    """A blade's colors from its edge to the middle, across saber<color>1.mat."""
    mat = decode_mat(assets.read_mat(f"saber{name}1.mat"), assets.cmp_rgb, name)
    row = mat.height // 2 * mat.width
    half = mat.width // 2
    out = []
    for i in range(16):
        x = i * half // 16
        out.append(tuple(float(c) for c in mat.rgba[(row + x) * 4:(row + x) * 4 + 3]))
    return out  # type: ignore[return-value]


def blade_color(assets: SithAssets, name: str) -> RGB:
    """The color of a blade's glow at full brightness, for the light that it leaves behind."""
    rings = _rings(assets, name)[2:7]
    mean = [sum(p[c] for p in rings) / len(rings) for c in range(3)]
    top = max(max(mean), 1.0)
    return tuple(min(255, round(v * 255 / top)) for v in mean)  # type: ignore[return-value]


def blade_palette(assets: SithAssets, name: str) -> tuple[int, ...]:
    """The sixteen colors of the game's own blade picture, from Jedi Knight's.

    In that picture 0 is outside, 4 to 8 lead from the faint edge inwards, then come 1, 3, 10, 15, 11, 2, 14, 12,
    and 9 and 13 are the core.
    """
    rings = _rings(assets, name)
    order = {4: (0, 0.35), 5: (0, 0.8), 6: (3, 0.8), 7: (3, 1.0), 8: (5, 1.0), 1: (6, 1.0), 3: (7, 1.0), 10: (8, 1.0), 15: (9, 1.0),
             11: (10, 1.0), 2: (11, 1.0), 14: (12, 1.0), 12: (13, 1.0), 9: (15, 1.0), 13: (15, 1.0)}
    out = [0] * 16
    for index, (ring, light) in order.items():
        r, g, b = (min(31, round(c * light * 31 / 255)) for c in rings[ring])
        out[index] = (b << 10 | g << 5 | r) or 1
    return tuple(out)


def _hilt(assets: SithAssets, game: str, model: str, node_name: str, palette: str, left: bool = False
          ) -> tuple[MeshPart, dict[str, MatTexture], Vec3] | None:
    """A hilt with its textures and its place in the hand, whose arm is stretched out to the side as in the game's models."""
    try:
        raw = parse_3do(assets.read_3do(model, prefer=game))
    except (FileNotFoundError, KeyError):
        return None
    hand = _arm_tpose_matrix(6 if left else 12)
    for node in raw.nodes:
        if not 0 <= node.mesh_idx < len(raw.geoset0_meshes) or (node_name and node.name.lower() != node_name):
            continue
        mesh = raw.geoset0_meshes[node.mesh_idx]
        if not mesh.verts:
            continue
        materials = _decode_used_materials(assets, raw, prefer=game, palette=palette if node_name else "")
        part = _build_part_from_raw(raw, mesh, node.pivot, materials, mirror_x_tk=False,
                                    rot_tk=hand if node_name else _mat3_rot_x(45.0), jk_node_idx=node.idx, jk_node_name=node.name,
                                    tk_bone_id=0x1011, joint_world_m=(0.0, 0.0, 0.0), child_world_m=None)
        used = sorted({v for t in part.tris for v in t.verts})
        number = {v: i for i, v in enumerate(used)}
        part.verts, part.normals = [part.verts[v] for v in used], [part.normals[v] for v in used]
        part.tris = [replace(t, verts=tuple(number[v] for v in t.verts)) for t in part.tris]  # type: ignore[arg-type]
        at = tuple(c * JKU_TO_METERS for c in node.pos)
        if not node_name:                               # Kyle's
            at, front = KYLE_GRIP, max(v[2] for v in part.verts)
            size = KYLE_LENGTH / (front - min(v[2] for v in part.verts))
            part.verts = [(x * size, y * size, (z - front) * size) for x, y, z in part.verts]
        names = {t.mat_name for t in part.tris}
        return part, {k: v for k, v in materials.items() if k in names}, _mat3_vec(hand, jk_to_tk(*at))  # type: ignore[arg-type]
    return None


def load_saber(assets: SithAssets, name: str) -> SaberMesh | None:
    """A lightsaber with the first of its hilts that the archives have."""
    if not name:
        return None
    saber = SABERS[name]
    for game, model, node in saber.hilts:
        found = _hilt(assets, game, model, node, saber.palette, saber.left)
        if found is None:
            continue
        part, materials, grip = found
        mesh = SaberMesh(saber, part, grip, materials=materials,
                         rgb=(blade_color(assets, saber.colors[0]), blade_color(assets, saber.colors[1])),
                         palettes=(blade_palette(assets, saber.colors[0]), blade_palette(assets, saber.colors[1])))
        other = _hilt(assets, game, model, saber.second, saber.palette, True) if saber.second and node else None
        if other:
            mesh.second, mesh.second_grip, mesh.materials = other[0], other[2], {**other[1], **materials}
        return mesh
    return None
