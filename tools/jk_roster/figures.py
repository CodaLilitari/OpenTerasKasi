"""The characters of Shadows of the Empire, brought to the form in which the rest of the importer takes Jedi Knight's.

shadows.py reads the files. Here each character gets the eighteen parts of Jedi Knight's player: the names say which
of his moving parts goes where. With all angles at zero most look along -y, and some have their arms and legs spread
to the sides. So the limbs are laid down as Jedi Knight's hang. That is his rest, and an
animation is how far each part is turned from it.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from functools import cached_property
import math

import numpy as np

from .anim import Pose, _apply, _mul, _transpose
from .shadows import Animation, Joint, Mesh, Shadows, world
from .sith import (CLOTH_JOINT, CLOTH_PARENTS, JK_NODE_TO_TK_BONE, JKU_TO_METERS, Mat3, Vec3, _PLAYER_NODES, _arm_tpose_matrix, _build_part_from_raw,
                   _mat3_identity, _Raw3doFace, _Raw3doMesh, _Raw3doModel, _Raw3doNode, jk_to_tk)
from .types import MatTexture

# From Jedi Knight's axes (y ahead, z up) to Teras Kasi's, for rows.
TO_TK = np.array([jk_to_tk(1, 0, 0), jk_to_tk(0, 1, 0), jk_to_tk(0, 0, 1)], float)
_INDEX = {name: i for i, (name, _, _) in enumerate(_PLAYER_NODES) if name.startswith("k_")}
_EDGE = 0.9                         # how many texels a triangle may reach over a texture's edge without being cut
FIRST = 2                           # the parts before this one put a character in his place in the level
_BELOW = {"k_rshouldr": "k_rforearm", "k_rforearm": "k_rhand", "k_lshouldr": "k_lforearm", "k_lforearm": "k_lhand",
          "k_rthigh": "k_rcalf", "k_rcalf": "k_rfoot", "k_lthigh": "k_lcalf", "k_lcalf": "k_lfoot"}
_WHERE_NONE = {"k_neck": "k_torso", "k_rhand": "k_rforearm", "k_lhand": "k_lforearm", "k_rfoot": "k_rcalf", "k_lfoot": "k_lcalf",
               "k_hip": "#0", "k_rthigh": "k_hip", "k_lthigh": "k_hip", "k_rcalf": "k_rthigh", "k_lcalf": "k_lthigh"}


@dataclass(frozen=True)
class Figure:
    """Where a character is and what he is made of."""

    levels: tuple[int, ...]         # the first of these that has him
    textures: frozenset[int]        # what tells him from the others
    parts: str                      # what each moving part is, depth first; `+x` goes with part x, `-` is nothing
    stand: str = ""                 # the animation in which he stands
    height: float = 1.83            # metres
    crown: tuple[int, ...] = ()     # when gear stands above the head, measure to these head materials
    gun: tuple[int, ...] = ()       # the textures of what he holds in his right hand
    without: tuple[int, ...] = ()   # textures of what to leave out
    # Override material flags on machinery. The exposed caps of the
    # Suprosa loader need their backs, but its central mast also uses the
    # plate texture. Drawing inner machinery can cover the outer panels.
    two_sided: tuple[tuple[int, int], ...] | None = None  # (part in the PC hierarchy, texture)
    front: int = -1                 # which way along y he looks
    tint: tuple[float, float, float] = (1.0, 1.0, 1.0)
    lean: tuple[tuple[str, float, float, float], ...] = ()      # parts that rest turned about x, y and z, in degrees


def _parts(text: str) -> str:
    """The short names in the tables below, spelled out."""
    return " ".join({"-": "-"}.get(word) or ("+" if word[0] == "+" else "") + "k_" + word.lstrip("+") for word in text.split())


_LIMBS_R, _LIMBS_L = "rshouldr rforearm rhand", "lshouldr lforearm lhand"
_LEG_R, _LEG_L = "rthigh rcalf rfoot", "lthigh lcalf lfoot"
_SOLDIER = _parts(f"- - - hip waist torso {_LIMBS_R} {_LIMBS_L} head {_LEG_R} {_LEG_L}")
_WAMPA = _parts(f"- - - hip torso {_LIMBS_R} {_LIMBS_L} head rthigh rcalf lthigh lcalf")
_STANDS = dict(stand="trSt")

FIGURES: dict[str, Figure] = {
    "dash": Figure((8, 4, 10), frozenset((101, 102, 116, 214, 1167)), gun=(102,), stand="shoo", parts=_parts(
        f"- - - hip {_LEG_L} {_LEG_R} waist torso {_LIMBS_R} {_LIMBS_L} neck head -")),
    "snowtrooper": Figure((4, 5), frozenset((999, 1000, 1010)), _SOLDIER + " k_skirt", gun=(1059,), **_STANDS),
    "stormtrooper": Figure((14, 15), frozenset((1052, 1053, 1064)), _SOLDIER, gun=(1059,), **_STANDS),
    "guard": Figure((25, 26, 27), frozenset((865, 866, 867)), _SOLDIER, gun=(1059,), **_STANDS),
    "commando": Figure((14, 22), frozenset((153, 154, 158)), _SOLDIER, gun=(1059,), **_STANDS),
    "boba": Figure((15, 14), frozenset((45, 46, 47)), crown=(59, 60), stand="BSTD", gun=(1059,), parts=_parts(
        f"- - - hip waist torso {_LIMBS_R} {_LIMBS_L} neck head cape {_LEG_R} {_LEG_L}")),
    "train_guard": Figure((8,), frozenset((1125, 1126, 1127)), stand="tgSt", height=1.86, without=(1128, 1141), parts=_parts(
        f"- - - hip waist torso head {_LIMBS_R} {_LIMBS_L} {_LEG_R} {_LEG_L}")),
    "ig88": Figure((10,), frozenset((603, 604, 607)), stand="ISTD", height=1.98, front=1, gun=(79, 809, 902, 903, 1059), parts=_parts(
        f"- - - hip waist torso neck head rshouldr rforearm rhand +rhand lshouldr lforearm {_LEG_R} {_LEG_L}")),
    "wampa": Figure((4, 5), frozenset((1055, 1177, 1178, 1179)), _WAMPA, stand="waSt", height=3.0),
    "brown_wampa": Figure((14,), frozenset((1055, 1177, 1178, 1179)), _WAMPA, stand="waSt", height=3.0, tint=(0.73, 0.48, 0.35)),
    "gladiator": Figure((27,), frozenset((628, 852, 1173)), stand="GDUP", height=2.6, front=1, parts=_parts(
        f"- - - hip {_LEG_L} {_LEG_R} torso rshouldr rforearm lshouldr lforearm neck head")),
    # The boots share the bike's axes. Aligning their long axis with the
    # calf still leaves both heels high. Level each DATA17 sole from its
    # four outer corners, then turn the line between heel and toe forward.
    "rider": Figure((17,), frozenset(range(89, 97)), "- -", height=1.84, front=1,
                    lean=(("k_rfoot", 36.28, -1.96, 12.68), ("k_lfoot", 35.84, 3.02, -11.81))),
    "loader": Figure((22,), frozenset((142, 637, 647)), height=2.65, stand="load_idle",
                     two_sided=((6, 32), (11, 32), (10, 647), (15, 647)), parts=_parts(
        "- - hip +hip +hip torso rshouldr rforearm +rhand +rhand rhand lshouldr lforearm +lhand +lhand lhand head +head")),
    "assassin": Figure((26, 8, 27), frozenset((0, 1, 2)), stand="a2St", height=2.05, front=1,
                       parts=_parts(
        f"- - hip {_LEG_R} waist torso rshouldr rforearm lshouldr lforearm neck head {_LEG_L}")),
    "palace_droid": Figure((27, 26), frozenset((143,)), stand="a1St", height=1.95, parts=_parts(
        f"- - - hip torso rshouldr rforearm lshouldr lforearm neck head {_LEG_R} {_LEG_L}")),
}


def _expose_rims(part: _Raw3doMesh) -> None:
    """Keep open cuffs and pouches visible when a fighting pose exposes their insides.

    Count edges across the whole moving part, before splitting it into texture
    batches. Different materials can use separate indices for the same corner.
    Both halves of a quad need the flag even if only one has an open edge.
    """
    edges: Counter[tuple[Vec3, Vec3]] = Counter()
    for face in part.faces:
        points = [part.verts[i] for i in face.vert_idxs]
        if len(set(points)) < 3:
            continue
        for a, b in zip(points, points[1:] + points[:1]):
            edges[min(a, b), max(a, b)] += 1
    rim = {v for pair, count in edges.items() if count == 1 for v in pair}
    for face in part.faces:
        if any(part.verts[i] in rim for i in face.vert_idxs):
            face.face_type |= 1


def _onto(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """The shortest turn, for rows, that brings direction `a` to `b`."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    c = float(a @ b)
    if c < -0.9999:
        side = np.cross(a, (0.0, 1.0, 0.0))
        return 2 * np.outer(side, side) / float(side @ side) - np.eye(3)
    v = np.cross(a, b)
    k = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return (np.eye(3) + k + k @ k / (1 + c)).T


def _straight(v: np.ndarray) -> np.ndarray:
    """The axis that a direction is closest to."""
    out = np.zeros(3)
    i = int(np.argmax(np.abs(v)))
    out[i] = np.sign(v[i])
    return out


def _hangs(part: str) -> np.ndarray:
    """Where a limb of Jedi Knight's player points when he rests, in his axes."""
    if not part.endswith(("shouldr", "forearm", "hand")):
        return np.array([0.0, 0.0, -1.0])
    out = _apply(_transpose(_arm_tpose_matrix(_INDEX[part])), (-1.0 if part[2] == "r" else 1.0, 0.0, 0.0))
    return np.array(out) @ TO_TK.T


class Loaded:
    """A character read from the player's copy."""

    def __init__(self, shadows: Shadows, name: str) -> None:
        self.shadows, self.name, self.figure = shadows, name, FIGURES[name]
        self._first: dict[int, tuple[tuple[int, int], tuple[int, int]]] = {}
        names = self.figure.parts.split()
        for number in self.figure.levels:
            level = shadows.level(number)
            root = level.find(self.figure.textures, len(names))
            if root is not None:
                break
        else:
            raise KeyError(f"Shadows of the Empire has no {name}")
        self.joints: list[Joint] = level.joints(root)
        self.animations: dict[str, Animation] = level.animations(root)
        self.meshes: dict[int, Mesh] = {k: level.mesh(k) for joint in self.joints for k in joint.meshes
                                        if level.texture_of(k) is not None}
        if name == "rider":
            from .rider import dismount
            names, self.joints, self.meshes = dismount(list(self.meshes.values()))
        elif name == "loader":
            from .loader import rig
            self.animations.update(rig(names, self.joints))
        self.names = names
        self.driver = {part: i for i, part in enumerate(names) if part.startswith("k_")}
        self.cloth = next((part for part in CLOTH_PARENTS if part in self.driver), None)
        self.to_jk = np.diag([float(self.figure.front), float(self.figure.front), 1.0])     # from his own axes to Jedi Knight's
        self._lay_down()

    # -- his rest --------------------------------------------------------------------------------------
    def _own(self, i: int) -> tuple[float, np.ndarray]:
        """A part's size and its place on the one above, without the turns."""
        joint = self.joints[i]
        size = float(np.linalg.norm(joint.matrix[0])) or 1.0
        return (1.0, np.zeros(3)) if i < FIRST else (size, joint.matrix[3])

    def _vertices(self, i: int) -> np.ndarray:
        found = [self.meshes[at].places for at in self.joints[i].meshes if self._is(at, i) == "body"]
        return np.vstack(found) if found else np.zeros((0, 3))

    def _is(self, mesh: int, i: int) -> str:
        """Whether a mesh is of his body, the gun in his right hand, or nothing that is wanted."""
        texture = self.meshes[mesh].texture if mesh in self.meshes else None
        if texture is None or texture in self.figure.without:
            return ""
        return "gun" if texture in self.figure.gun and self.names[i].endswith("k_rhand") else "body"

    def _lay_down(self) -> None:
        count = len(self.joints)
        size, at = [1.0] * count, [np.zeros(3)] * count
        for i, joint in enumerate(self.joints):             # all angles at zero
            own, place = self._own(i)
            above = joint.parent
            size[i] = own * (size[above] if above >= 0 else 1.0)
            at[i] = place * (size[above] if above >= 0 else 1.0) + (at[above] if above >= 0 else 0.0)
        self.size = size

        def points(part: str) -> np.ndarray:
            """Which way a limb points, in his own axes: to the next joint, or to the middle of what there is."""
            i, below = self.driver[part], self.driver.get(_BELOW.get(part, ""))
            if below is not None:
                return at[below] - at[i]
            own = self._vertices(i)
            return own.mean(0) if len(own) else np.array([0.0, 0.0, -1.0])

        lean = {part: (x, y, z) for part, x, y, z in self.figure.lean}
        turn: dict[str, np.ndarray] = {}                    # from a part's own axes to Jedi Knight's, at rest
        for part in self.driver:
            if part.endswith(("shouldr", "forearm", "thigh", "calf")):
                turn[part] = self.to_jk @ _onto(points(part) @ self.to_jk, _hangs(part))
            elif part.endswith(("hand", "foot")):
                above = part[:3] + ("forearm" if part.endswith("hand") else "calf")
                turn[part] = self.to_jk @ _onto(_straight(points(above)) @ self.to_jk, _hangs(part))
            else:
                turn[part] = self.to_jk.copy()
            for axis, angle in zip("xyz", lean.get(part, ())):
                c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
                about = {"x": [[1, 0, 0], [0, c, s], [0, -s, c]], "y": [[c, 0, -s], [0, 1, 0], [s, 0, c]],
                         "z": [[c, s, 0], [-s, c, 0], [0, 0, 1]]}[axis]
                turn[part] = turn[part] @ np.array(about, float)
        self.rest = turn

        def owner(i: int) -> str:
            """The part that a joint goes with, or the one above it that has a name."""
            while i >= 0 and self.names[i] == "-":
                i = self.joints[i].parent
            return self.names[i].lstrip("+") if i >= 0 else "k_hip"

        self.owner = [owner(i) for i in range(count)]
        places: list[np.ndarray] = []
        for i, joint in enumerate(self.joints):
            if joint.parent < 0 or i <= FIRST:
                places.append(np.zeros(3))
                continue
            above = self.owner[joint.parent]
            places.append(places[joint.parent] + (at[i] - at[joint.parent]) @ turn.get(above, self.to_jk))
        self.places = places

        feet, top = math.inf, -math.inf
        for i in range(count):
            own = self._vertices(i)
            if len(own):
                heights = (own * size[i] @ turn.get(self.owner[i], self.to_jk) + places[i])[:, 2]
                feet, top = min(feet, float(heights.min())), max(top, float(heights.max()))
        if self.figure.crown:
            # DATA15: the jetpack rocket (69) and rangefinder (1059) sit above the helmet.
            head = self.driver["k_head"]
            vertex = np.vstack([self.meshes[mesh].places for mesh in self.joints[head].meshes
                                if mesh in self.meshes and self.meshes[mesh].texture in self.figure.crown])
            top = float((vertex * size[head] @ turn["k_head"] + places[head])[:, 2].max())
        self.scale = self.figure.height / (top - feet) / JKU_TO_METERS       # his units in Jedi Knight's

    # -- the model -------------------------------------------------------------------------------------
    @cached_property
    def materials(self) -> dict[str, MatTexture]:
        used = {mesh.texture for mesh in self.meshes.values()}
        return {_name(number): self._painted(number) for number in sorted(n for n in used if n is not None)}

    def _laid(self, number: int, texture: MatTexture) -> tuple[tuple[int, int], tuple[int, int]]:
        """The column and row to begin a texture with, and how often to repeat it, for few triangles to lie across its edge.

        The textures repeat, and a body's go round it: a triangle that crosses the edge has to be cut, for a page of the
        console's memory does not repeat. The picture is as good from any column on.
        """
        if number not in self._first:
            corners = [mesh.uvs[np.array(mesh.triangles)] for mesh in self.meshes.values()
                       if mesh.texture == number and mesh.triangles]
            uv = np.concatenate(corners) * (texture.width, texture.height)
            begin, repeat = [0, 0], [1, 1]
            for axis, size in enumerate((texture.width, texture.height)):
                low, high = uv[:, :, axis].min(1), uv[:, :, axis].max(1)
                offsets = np.arange(size)[:, None]
                inside = (low - offsets + _EDGE) % size - _EDGE     # where each begins if moved by whole textures
                pieces = [np.ceil((inside + high - low - _EDGE) / (size * times)).clip(1).sum(1) for times in range(1, 5)]
                fewest = [float(p.min()) for p in pieces]
                times = next(i for i, count in enumerate(fewest) if count - fewest[-1] <= max(8.0, 0.06 * len(low)))
                begin[axis], repeat[axis] = int(np.argmin(pieces[times])), times + 1
            self._first[number] = (begin[0], begin[1]), (repeat[0], repeat[1])
        return self._first[number]

    def _painted(self, number: int) -> MatTexture:
        """A texture as this character wears it, laid out as `_laid` says."""
        texture = self.shadows.texture(number)
        (column, row), (across, down) = self._laid(number, texture)
        rgba = np.frombuffer(texture.rgba, np.uint8).reshape(texture.height, texture.width, 4)
        rgba = np.tile(np.roll(rgba, (-row, -column), (0, 1)), (down, across, 1)) * np.array((*self.figure.tint, 1.0))
        return replace(texture, width=texture.width * across, height=texture.height * down, rgba=rgba.round().astype(np.uint8).tobytes())

    def _mesh(self, name: str, joints: list[int], turn: np.ndarray, origin: np.ndarray, numbers: dict[str, int], what: str) -> _Raw3doMesh:
        out = _Raw3doMesh(0, name, [], [], [])
        for i in joints:
            for at in self.joints[i].meshes:
                if self._is(at, i) != what:
                    continue
                mesh = self.meshes[at]
                texture, first = self.materials[_name(mesh.texture)], len(out.verts)
                # Attachment points are expressed in the axis of the bone they
                # follow. A folded arm may put two siblings on different bones.
                driver = self.driver.get(self.owner[i], i)
                local = mesh.places * self.size[i] + (self.places_at_zero[i] - self.places_at_zero[driver])
                there = (local @ turn + self.places[driver] - origin) * self.scale
                out.verts += [tuple(map(float, v)) for v in there]  # type: ignore[misc]
                begin, repeat = self._first[mesh.texture]
                whole = np.array([texture.width, texture.height], float)
                once = whole / repeat
                pixels = mesh.uvs * once - begin
                panels = self.figure.two_sided
                both = mesh.double_sided if panels is None else (i, mesh.texture) in panels
                face_type = int(what == "body" and both)
                for corners in mesh.triangles:
                    uv = pixels[list(corners)]
                    uv = uv - np.floor((uv.min(0) + _EDGE) / once) * once
                    if (uv.max(0) <= whole + _EDGE).all():              # a hair over the edge is still on this side of it
                        uv = np.clip(uv, 0.0, whole)
                    at_uv = len(out.uvs)
                    out.uvs += [(float(u), float(v) - texture.height) for u, v in uv]
                    out.faces.append(_Raw3doFace(numbers[_name(mesh.texture)], face_type, 4, 0, 0, [first + k for k in corners],
                                                 [at_uv, at_uv + 1, at_uv + 2]))
        if what == "body" and self.figure.two_sided is None:
            _expose_rims(out)
        return out

    def _place(self, part: str) -> np.ndarray:
        """Where a part is at rest; for one that he lacks, where the part above it ends."""
        if part in self.driver:
            return self.places[self.driver[part]]
        if part not in _WHERE_NONE or part == "k_hip":
            return self.places[FIRST]
        above = _WHERE_NONE[part]
        there = self._place(above)
        if part.endswith("thigh"):
            return there + np.array([0.09 if part[2] == "r" else -0.09, 0.0, 0.0]) / JKU_TO_METERS / self.scale
        if above in self.driver:
            i = self.driver[above]
            own = self._vertices(i) * self.size[i] @ self.rest[above]
            if len(own) and part != "k_neck":
                down = _hangs(above)
                return there + down * float((own @ down).max()) * (0.8 if part.endswith("hand") else 0.92)
        if part == "k_neck":
            return self._place("k_head")
        return there + np.array([0.0, 0.0, -0.45]) / JKU_TO_METERS / self.scale     # no legs: as if he had some

    @cached_property
    def model(self) -> _Raw3doModel:
        """He as one of Jedi Knight's models, on the player's eighteen parts."""
        numbers = {name: i for i, name in enumerate(self.materials)}
        middle = self._place("k_hip")
        meshes, nodes, places = [], [], {name: self._place(name) - middle for name in _INDEX}
        skeleton = list(_PLAYER_NODES)
        if self.cloth:
            skeleton.append((self.cloth, CLOTH_PARENTS[self.cloth], (0., 0., 0.)))
            places[self.cloth] = self._place(self.cloth) - middle
        if "k_waist" in self.driver:
            # The otherwise empty parent of the chest can carry the lower
            # spine. Teräs Käsi already has a matching joint, 0x1007.
            skeleton[1] = ("k_waist", 2, (0., 0., 0.))
            places["k_waist"] = self._place("k_waist") - middle
        for i, (name, parent, _) in enumerate(skeleton):
            here = places.get(name, np.zeros(3))
            above = places.get(skeleton[parent][0], np.zeros(3)) if parent >= 0 else np.zeros(3)
            mesh = _Raw3doMesh(i, name, [], [], [])
            if name in places:
                mine = [k for k, owner in enumerate(self.owner) if owner == name]
                mesh = self._mesh(name, mine, self.rest.get(name, self.to_jk), here + middle, numbers, "body")
            meshes.append(mesh)
            nodes.append(_Raw3doNode(i, 0, 0, i, parent, tuple(float(c) for c in (here - above) * self.scale),  # type: ignore[arg-type]
                                     (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), name))
        return _Raw3doModel("sote", list(self.materials), 0.0, (0.0, 0.0, 0.0), meshes, nodes)

    # -- what he holds ---------------------------------------------------------------------------------
    def gun(self):
        """His gun as the right hand holds it: its muzzle along +Z and its top along +Y, from the palm, in metres. None without one."""
        if not self.figure.gun or "k_rhand" not in self.driver:
            return None
        hand = self.driver["k_rhand"]
        along = _straight(self.places_at_zero[self.driver["k_rhand"]] - self.places_at_zero[self.driver["k_rforearm"]])
        top = np.array([0.0, float(self.figure.front), 0.0])     # the thumb's side
        turn = np.stack([np.cross(top, along), top, along], axis=1)
        numbers = {name: i for i, name in enumerate(self.materials)}
        own = self._vertices(hand)
        palm = own.mean(0) * self.size[hand] @ turn if len(own) else np.zeros(3)
        raw = self._mesh("gun", [i for i, owner in enumerate(self.owner) if owner == "k_rhand"], turn,
                         self.places[hand] + palm, numbers, "gun")
        if not raw.faces:
            return None
        model = replace(self.model, geoset0_meshes=[raw])
        # _build_part_from_raw goes from Jedi Knight's axes to the game's: undo that first, for this is in a gun's already.
        raw.verts = [(-x, z, y) for x, y, z in raw.verts]
        return _build_part_from_raw(model, raw, (0.0, 0.0, 0.0), self.materials, mirror_x_tk=False, rot_tk=_mat3_identity(),
                                    jk_node_idx=0, jk_node_name="gun", tk_bone_id=0x1011, joint_world_m=(0.0, 0.0, 0.0), child_world_m=None)

    @cached_property
    def places_at_zero(self) -> list[np.ndarray]:
        out: list[np.ndarray] = []
        for i, joint in enumerate(self.joints):
            _, place = self._own(i)
            out.append(place * self.size[joint.parent] + out[joint.parent] if joint.parent >= 0 else place)
        return out

    # -- his animations ----------------------------------------------------------------------------------
    def key(self, name: str) -> "FigureKey":
        if name not in self.animations:
            raise KeyError(f"{self.name} has no animation {name}")
        return FigureKey(self, self.animations[name])

    @cached_property
    def standing(self) -> np.ndarray:
        """Where his hips are when he stands."""
        if self.figure.stand not in self.animations:
            return np.zeros(3)
        return self._stand(self.animations[self.figure.stand].pose(0.0))[1]

    def _stand(self, pose: dict[int, np.ndarray]) -> tuple[list[np.ndarray], np.ndarray]:
        """Every part's turn in his own axes in a pose, and the place of the hips."""
        own = dict(pose)
        for i, joint in enumerate(self.joints[:FIRST]):
            own[joint.part] = np.vstack([np.eye(3), np.zeros(3)])
        for joint in self.joints[FIRST:FIRST + 1]:       # some are turned around as a whole
            animated = next((a.tracks[joint.part] for a in self.animations.values() if joint.part in a.tracks), None)
            if animated is not None and joint.part in own:
                base = animated.matrix[:3] / (np.linalg.norm(animated.matrix[0]) or 1.0)
                own[joint.part] = np.vstack([own[joint.part][:3] @ base.T, own[joint.part][3] @ base.T])
        there = world(self.joints, own)
        turns = [m[:3] / (np.linalg.norm(m[0]) or 1.0) for m in there]
        return turns, there[self.driver.get("k_hip", FIRST)][3]


class FigureKey:
    """An animation as anim.key_movement takes Jedi Knight's."""

    markers: list[tuple[float, int]] = []

    def __init__(self, loaded: Loaded, animation: Animation) -> None:
        self.loaded, self.animation = loaded, animation
        self.fps, self.frames = animation.fps, animation.frames

    def at(self, node: str, frame: float) -> None:
        return None                                         # no lightsaber that turns in the hand

    def pose(self, frame: float) -> Pose:
        loaded = self.loaded
        turns, hips = loaded._stand(self.animation.pose(frame))
        turned: dict[str, Mat3] = {}
        for part, i in loaded.driver.items():
            rows = TO_TK.T @ loaded.rest[part].T @ turns[i] @ loaded.to_jk @ TO_TK
            turned[part] = tuple(tuple(float(c) for c in row) for row in rows.T)  # type: ignore[assignment]
        for part in _INDEX:                                 # what he lacks goes with the part above
            above = part
            while above not in turned:
                above = _WHERE_NONE.get(above, "k_torso")
                if above == "#0":
                    above = "k_torso"
            turned[part] = turned[above]
        out = {JK_NODE_TO_TK_BONE[index] & 0xFFF: _mul(turned[part], _transpose(_arm_tpose_matrix(index))) for part, index in _INDEX.items()}
        out[7] = turned.get("k_waist", out[0])
        moved = (hips - loaded.standing) @ loaded.to_jk @ TO_TK * loaded.scale * JKU_TO_METERS
        pose = Pose(out, tuple(float(c) for c in moved), _apply(turned["k_rhand"], (0.0, -1.0, 0.0)))  # type: ignore[arg-type]
        if loaded.cloth:
            parent = _PLAYER_NODES[CLOTH_PARENTS[loaded.cloth]][0]
            pose.local[CLOTH_JOINT] = _mul(_transpose(turned[parent]), turned[loaded.cloth])
        return pose


def _name(number: int) -> str:
    return f"sote{number:04d}"


__all__ = ["FIGURES", "Figure", "FigureKey", "Loaded", "Vec3"]
