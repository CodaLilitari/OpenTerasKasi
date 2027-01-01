"""Give the swoop rider in Shadows' DATA17 a standing skeleton.

There is one rigid part for the swoop and rider together. The rider's eight materials
separate the parts of the body. Use the meeting points of the pieces as pivots, in
the coordinates of this player's model. The usual limb fitting can then unfold the
knees and elbows from the riding pose. No faces or UVs come from the bike.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .shadows import Joint, Mesh, ONE


def dismount(source: list[Mesh]) -> tuple[list[str], list[Joint], dict[int, Mesh]]:
    """Return the same joint and mesh tables that a moving figure supplies."""
    pieces: dict[str, list[Mesh]] = {}
    for mesh in source:
        if mesh.texture is None or not 89 <= mesh.texture <= 96:
            continue
        per_part: dict[str, list[tuple[int, int, int]]] = {}
        for face in mesh.triangles:
            if mesh.texture in (92, 93):
                part = "head"
            elif mesh.texture == 96:
                part = "torso"
            else:
                x, _, z = mesh.places[list(face)].mean(axis=0)
                # The hands and boots share material 91. In the saddle the gloves
                # are above the elbows and both boots are below the knees.
                name = {89: "forearm", 90: "shouldr", 91: "hand" if z > 6 else "foot", 94: "calf", 95: "thigh"}[mesh.texture]
                part = ("r" if x > 0 else "l") + name
            per_part.setdefault(part, []).append(face)
        for part, faces in per_part.items():
            take, indices = np.unique(np.asarray(faces).ravel(), return_inverse=True)
            pieces.setdefault(part, []).append(replace(
                # The bike normally hides the open inner leg and boot surfaces.
                # Once dismounted, they must survive a view from the other side.
                mesh, double_sided=mesh.double_sided or part.endswith(("thigh", "calf", "foot")),
                places=mesh.places[take], colors=mesh.colors[take], uvs=mesh.uvs[take],
                triangles=[tuple(map(int, row)) for row in indices.reshape(-1, 3)]))

    def bounds(name: str) -> tuple[np.ndarray, np.ndarray]:
        if name not in pieces:
            raise ValueError(f"Shadows of the Empire: no {name} on the swoop rider")
        points = np.vstack([m.places for m in pieces[name]])
        return points.min(0), points.max(0)

    def joint(first: str, second: str) -> np.ndarray:
        low, high = bounds(first)
        other_low, other_high = bounds(second)
        return 0.5 * (np.maximum(low, other_low) + np.minimum(high, other_high))

    names, joints, meshes = ["-", "-"], [Joint(0, -1, ONE, []), Joint(1, 0, ONE, [])], {}
    pivots: dict[str, np.ndarray] = {}

    def attach(name: str, parent: str, at: np.ndarray) -> None:
        pivots[name] = at
        above = names.index("k_" + parent) if parent else 1
        matrix = ONE.copy()
        matrix[3] = at - pivots[parent] if parent else 0
        parts = []
        for m in pieces.get(name, ()):
            key = len(meshes)
            meshes[key] = replace(m, places=m.places - at)
            parts.append(key)
        joints.append(Joint(len(joints), above, matrix, parts))
        names.append("k_" + name)

    hips = (joint("torso", "rthigh") + joint("torso", "lthigh")) / 2
    neck = joint("torso", "head")
    attach("hip", "", hips)
    attach("torso", "hip", hips + (neck - hips) * 0.23)
    attach("head", "torso", neck)
    for side in ("r", "l"):
        for limb in (("shouldr", "forearm", "hand"), ("thigh", "calf", "foot")):
            above = "torso"
            for piece in limb:
                name = side + piece
                attach(name, "hip" if piece == "thigh" else above, joint(above, name))
                above = name
    return names, joints, meshes
