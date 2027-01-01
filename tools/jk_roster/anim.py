"""Animations: the game's libraries read and written, and Jedi Knight's .key files turned into them.

A fighter's file carries one animation library, at +0x3C800 of the .plr. Worked out from SLUS_005.62
(f_80026DCC takes a library in, f_8001C9DC and f_8001CAE4 unpack a frame):

  u32 offset of the frame data, u32 offset of the sequence table, s16 joints, s16 frames, s16 sequences, s16 0
  sequence, 16 bytes: u32 offset in the frame data, s16 first, s16 last frame (counted through the library), 0...

A sequence starts with a whole frame: how far the hips are off their rest as four s16 (sideways, ahead, up,
marks), then every joint's rotation, packed. The frames after it hold differences, the hips' included. An angle has 4096 steps and a
joint turns by Rz * Ry * Rx. Marks: on a joint 1 = it carries a weapon, 2 = it strikes, 8 = "now" (a shot, a
throw); on the root 0x115 while the move is bound to run, 0x315 from the frame on that another may cut it off.

Only the standard library is used. Nothing here holds game data: it reads what the player's own discs have.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import struct
from typing import Iterable, Sequence as Seq

from .sith import JK_NODE_TO_TK_BONE, JKU_TO_METERS, Mat3, Vec3, _arm_tpose_matrix, _clean_3do_lines, body_part, jk_to_tk

LIBRARY_OFFSET = 0x3C800            # in a .plr
STAY = 0x5AA5                       # what the unpacker writes for "no marks here": the earlier ones stay
ROOT_BOUND, ROOT_FREE = 0x115, 0x315
FULL_TURN = 4096

Angles = tuple[int, int, int]


def _signed(value: int, bits: int) -> int:
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


# ---- one packed rotation -------------------------------------------------------------------------
def unpack_angles(data: bytes, at: int, root: bool = False) -> tuple[Angles, int, int]:
    """One packed triple -> (values, marks or STAY, offset after it)."""
    first = data[at]
    at += 1
    kind, low = first & 0x70, first & 0x0F
    if kind == 0x00:
        out = (0, 0, 0)
    elif kind in (0x10, 0x20, 0x30):
        one = [0, 0, 0]
        one[(kind >> 4) - 1] = _signed(low, 4)
        out = (one[0], one[1], one[2])
    elif kind == 0x40:
        out = (_signed(low, 4), _signed(data[at] >> 4, 4), _signed(data[at], 4))
        at += 1
    elif kind == 0x50:
        word = low << 16 | data[at] << 8 | data[at + 1]
        out = (_signed(word >> 13, 7), _signed(word >> 7, 6), _signed(word, 7))
        at += 2
    elif kind == 0x60:
        word = low << 24 | data[at] << 16 | data[at + 1] << 8 | data[at + 2]
        out = (_signed(word >> 19, 9), _signed(word >> 10, 9), _signed(word >> 1, 9))
        at += 3
    else:
        word = low << 32 | int.from_bytes(data[at:at + 4], "big")
        out = (_signed(word >> 24, 12), _signed(word >> 12, 12), _signed(word, 12))
        at += 4
    marks = STAY
    if first & 0x80:
        marks = data[at]
        at += 1
        if root:
            marks |= data[at] << 8
            at += 1
    return out, marks, at


def pack_angles(values: Angles, marks: int = STAY, root: bool = False) -> bytes:
    """The shortest way to write a triple of 12 bit values."""
    x, y, z = (_signed(v, 12) for v in values)

    def fits(value: int, bits: int) -> bool:
        return -(1 << (bits - 1)) <= value < 1 << (bits - 1)

    if not (x or y or z):
        out = bytearray((0x00,))
    elif not (y or z) and fits(x, 4):
        out = bytearray((0x10 | x & 15,))
    elif not (x or z) and fits(y, 4):
        out = bytearray((0x20 | y & 15,))
    elif not (x or y) and fits(z, 4):
        out = bytearray((0x30 | z & 15,))
    elif fits(x, 4) and fits(y, 4) and fits(z, 4):
        out = bytearray((0x40 | x & 15, (y & 15) << 4 | z & 15))
    elif fits(x, 7) and fits(y, 6) and fits(z, 7):
        word = (x & 127) << 13 | (y & 63) << 7 | z & 127
        out = bytearray((0x50 | word >> 16, word >> 8 & 255, word & 255))
    elif fits(x, 9) and fits(y, 9) and fits(z, 9):
        word = (x & 511) << 19 | (y & 511) << 10 | (z & 511) << 1
        out = bytearray((0x60 | word >> 24, word >> 16 & 255, word >> 8 & 255, word & 255))
    else:
        word = (x & 4095) << 24 | (y & 4095) << 12 | z & 4095
        out = bytearray((0x70 | word >> 32,)) + word.to_bytes(5, "big")[1:]
    if marks != STAY:
        out[0] |= 0x80
        out.append(marks & 255)
        if root:
            out.append(marks >> 8 & 255)
    return bytes(out)


# ---- sequences and libraries ---------------------------------------------------------------------
@dataclass
class Frame:
    """One picture of a movement. Joint n of `turns` is the game's bone 0x1000 + n."""

    root: tuple[int, int, int]      # sideways, ahead, up; the skeletons have up second and ahead third
    turns: list[Angles]
    marks: list[int] = field(default_factory=list)      # per joint, STAY for unchanged
    root_marks: int = STAY


Movement = list[Frame]


@dataclass
class _Entry:
    data: bytes
    frames: int


class Library:
    """The sequences of one fighter, as they stand in the file; new ones can be put behind them."""

    def __init__(self, joints: int, entries: list[_Entry]) -> None:
        self.joints = joints
        self._entries = entries

    @classmethod
    def read(cls, data: bytes, at: int = 0) -> "Library":
        frames_at, table_at, joints, frame_count, count, _zero = struct.unpack_from("<IIhhhh", data, at)
        if not (0 < joints <= 24 and 0 < count <= 256 and frames_at < len(data) - at and table_at < len(data) - at):
            raise ValueError("not an animation library")
        rows = [struct.unpack_from("<Ihh", data, at + table_at + 16 * i) for i in range(count)]
        entries: list[_Entry] = []
        for offset, first, last in rows:
            start = at + frames_at + offset
            end = _walk(data, start, joints, last - first + 1)
            entries.append(_Entry(bytes(data[start:end]), last - first + 1))
        if sum(entry.frames for entry in entries) != frame_count:
            raise ValueError("the animation library's frames do not add up")
        return cls(joints, entries)

    def __len__(self) -> int:
        return len(self._entries)

    def frames(self, index: int) -> int:
        return self._entries[index].frames

    def movement(self, index: int) -> Movement:
        entry = self._entries[index]
        return decode_movement(entry.data, self.joints, entry.frames)

    def add(self, movement: Movement) -> int:
        """Put a movement behind the others; returns its number."""
        if len(self._entries) >= 255:
            raise ValueError("an animation library holds at most 255 sequences")     # the move table has a byte
        self._entries.append(_Entry(encode_movement(movement, self.joints), len(movement)))
        return len(self._entries) - 1

    def exchange(self, index: int, movement: Movement) -> None:
        self._entries[index] = _Entry(encode_movement(movement, self.joints), len(movement))

    def widen(self, joints: int) -> None:
        """Make room for more joints; what there is does not turn them."""
        movements = [self.movement(index) for index in range(len(self))]
        self.joints = max(self.joints, joints)
        for index, movement in enumerate(movements):
            self.exchange(index, movement)

    def write(self) -> bytes:
        table = bytearray()
        frames = bytearray()
        count = 0
        for entry in self._entries:
            table += struct.pack("<IhhII", len(frames), count, count + entry.frames - 1, 0, 0)
            frames += entry.data
            count += entry.frames
        if count > 32767:
            raise ValueError(f"{count} frames are more than an animation library can count")
        header = struct.pack("<IIhhhh", 20 + len(table), 20, self.joints, count, len(self._entries), 0)
        out = header + b"\0" * (20 - len(header)) + bytes(table) + bytes(frames)
        return out + b"\0" * (-len(out) & 3)


def _walk(data: bytes, at: int, joints: int, frames: int) -> int:
    """Where a sequence ends."""
    at += 8
    for _ in range(joints):
        at = unpack_angles(data, at)[2]
    for _ in range(frames - 1):
        at = unpack_angles(data, at, root=True)[2]
        for _ in range(joints):
            at = unpack_angles(data, at)[2]
    return at


def decode_movement(data: bytes, joints: int, frames: int) -> Movement:
    x, y, z, root_marks = struct.unpack_from("<hhhH", data, 0)
    at = 8
    turns: list[Angles] = []
    marks: list[int] = []
    for _ in range(joints):
        value, mark, at = unpack_angles(data, at)
        turns.append(value)
        marks.append(mark)
    out = [Frame((x, y, z), turns, marks, root_marks)]
    for _ in range(frames - 1):
        last = out[-1]
        step, root_marks, at = unpack_angles(data, at, root=True)
        root = tuple(_signed(last.root[i] + step[i], 16) for i in range(3))
        turns, marks = [], []
        for joint in range(joints):
            step, mark, at = unpack_angles(data, at)
            turns.append(tuple(_signed(last.turns[joint][i] + step[i], 12) for i in range(3)))  # type: ignore[misc]
            marks.append(mark)
        out.append(Frame(root, turns, marks, root_marks))  # type: ignore[arg-type]
    return out


def encode_movement(movement: Movement, joints: int) -> bytes:
    first = movement[0]
    out = bytearray(struct.pack("<hhhH", *first.root, first.root_marks))

    def turn(frame: Frame, joint: int) -> Angles:
        return frame.turns[joint] if joint < len(frame.turns) else (0, 0, 0)

    def mark(frame: Frame, joint: int) -> int:
        return frame.marks[joint] if joint < len(frame.marks) else STAY

    for joint in range(joints):
        value = mark(first, joint)
        out += pack_angles(turn(first, joint), 0 if value == STAY else value)
    root = first.root
    for last, frame in zip(movement, movement[1:]):
        # A difference says 2047 at most. Someone very tall may need more, and catches up in the next frame.
        step = tuple(max(-2048, min(2047, frame.root[i] - root[i])) for i in range(3))
        root = tuple(root[i] + step[i] for i in range(3))
        out += pack_angles(step, frame.root_marks, root=True)  # type: ignore[arg-type]
        for joint in range(joints):
            now, before = turn(frame, joint), turn(last, joint)
            out += pack_angles(tuple(now[i] - before[i] for i in range(3)), mark(frame, joint))  # type: ignore[arg-type]
    return bytes(out)


# ---- turns ---------------------------------------------------------------------------------------
def _mul(a: Mat3, b: Mat3) -> Mat3:
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))  # type: ignore


def _transpose(a: Mat3) -> Mat3:
    return tuple(tuple(a[j][i] for j in range(3)) for i in range(3))  # type: ignore[return-value]


def _apply(a: Mat3, v: Vec3) -> Vec3:
    return tuple(sum(a[i][k] * v[k] for k in range(3)) for i in range(3))  # type: ignore[return-value]


_IDENTITY: Mat3 = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def turn_matrix(angles: Seq[float]) -> Mat3:
    """The game's Rz * Ry * Rx."""
    (sx, cx), (sy, cy), (sz, cz) = ((math.sin(a * math.tau / FULL_TURN), math.cos(a * math.tau / FULL_TURN)) for a in angles)
    return ((cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx),
            (sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx),
            (-sy, cy * sx, cy * cx))


def matrix_turn(m: Mat3, near: Angles | None = None) -> Angles:
    """The angles of a turn; of the two ways to say it, the one closer to `near`."""
    sy = max(-1.0, min(1.0, -m[2][0]))
    y = math.asin(sy)
    if abs(sy) < 0.99999:
        x, z = math.atan2(m[2][1], m[2][2]), math.atan2(m[1][0], m[0][0])
    else:                                                       # x and z turn about the same line
        x, z = math.atan2(-m[1][2], m[1][1]), 0.0
    ways = [(x, y, z), (x + math.pi, math.pi - y, z + math.pi)]
    steps = [tuple(_signed(round(a * FULL_TURN / math.tau), 12) for a in way) for way in ways]
    if near is None:
        return steps[0]  # type: ignore[return-value]
    return min(steps, key=lambda s: sum(abs(_signed(s[i] - near[i], 12)) for i in range(3)))  # type: ignore


def turn_onto(a: Vec3, b: Vec3) -> Mat3:
    """The shortest turn that brings direction `a` to `b`."""
    def unit(v: Vec3) -> Vec3:
        length = math.sqrt(sum(c * c for c in v)) or 1.0
        return (v[0] / length, v[1] / length, v[2] / length)

    a, b = unit(a), unit(b)
    c = sum(p * q for p, q in zip(a, b))
    if c < -0.9999:
        return _IDENTITY                                # straight back: nothing to choose from
    v = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    k = 1.0 / (1.0 + c)
    return ((c + k * v[0] * v[0], k * v[0] * v[1] - v[2], k * v[0] * v[2] + v[1]),
            (k * v[0] * v[1] + v[2], c + k * v[1] * v[1], k * v[1] * v[2] - v[0]),
            (k * v[0] * v[2] - v[1], k * v[1] * v[2] + v[0], c + k * v[2] * v[2]))


# ---- Jedi Knight's .key files --------------------------------------------------------------------
@dataclass(frozen=True)
class KeyEntry:
    frame: float
    pos: Vec3
    turn: Vec3                      # pitch, yaw, roll in degrees
    pos_step: Vec3                  # what a frame adds until the next entry
    turn_step: Vec3


@dataclass
class Key:
    """One Jedi Knight animation."""

    fps: float
    frames: int
    markers: list[tuple[float, int]]
    nodes: dict[str, list[KeyEntry]]                    # by lower case mesh name; the two dummies as #0 and #1

    def at(self, node: str, frame: float) -> tuple[Vec3, Vec3] | None:
        entries = self.nodes.get(node)
        if not entries:
            return None
        entry = entries[0]
        for candidate in entries:
            if candidate.frame > frame:
                break
            entry = candidate
        t = max(0.0, frame - entry.frame)
        return (tuple(p + d * t for p, d in zip(entry.pos, entry.pos_step)),  # type: ignore[return-value]
                tuple(p + d * t for p, d in zip(entry.turn, entry.turn_step)))


def parse_key(data: bytes) -> Key:
    lines = _clean_3do_lines(data.decode("latin-1", "replace"))
    fps, frames = 15.0, 0
    markers: list[tuple[float, int]] = []
    nodes: dict[str, list[KeyEntry]] = {}
    dummies = 0
    section = ""
    name = ""
    i = 0
    while i < len(lines):
        words = lines[i].split()
        i += 1
        head = words[0].upper()
        if head == "SECTION:":
            section = " ".join(words[1:]).upper()
        elif section == "HEADER":
            if head == "FPS":
                fps = float(words[1])
            elif head == "FRAMES":
                frames = int(words[1])
        elif section == "MARKERS":
            if head != "MARKERS":
                markers.append((float(words[0]), int(words[1])))
        elif section.startswith("KEYFRAME"):
            if head == "MESH":
                name = body_part(words[-1])
                if name.startswith("$$$"):
                    name = f"#{dummies}"
                    dummies += 1
            elif head == "ENTRIES":
                entries = []
                for _ in range(int(words[1])):
                    row, step = lines[i].split(), lines[i + 1].split()
                    i += 2
                    value = [float(v) for v in row[3:9]]
                    delta = [float(v) for v in step[:6]]
                    entries.append(KeyEntry(float(row[1]), tuple(value[:3]), tuple(value[3:]),  # type: ignore[arg-type]
                                            tuple(delta[:3]), tuple(delta[3:])))  # type: ignore[arg-type]
                nodes[name] = entries
    if frames <= 0 or not nodes:
        raise ValueError("not a Jedi Knight animation")
    return Key(fps, frames, markers, nodes)


# The player skeleton that all of Jedi Knight's characters share: node -> parent.
_JK_PARENT = {"#0": "", "#1": "#0", "k_hip": "#0", "k_torso": "#1", "k_neck": "k_torso", "k_head": "k_neck",
              "k_rshouldr": "k_torso", "k_rforearm": "k_rshouldr", "k_rhand": "k_rforearm",
              "k_lshouldr": "k_torso", "k_lforearm": "k_lshouldr", "k_lhand": "k_lforearm",
              "k_rthigh": "k_hip", "k_rcalf": "k_rthigh", "k_rfoot": "k_rcalf",
              "k_lthigh": "k_hip", "k_lcalf": "k_lthigh", "k_lfoot": "k_lcalf"}
_JK_INDEX = {"k_hip": 2, "k_lcalf": 3, "k_lfoot": 4, "k_lforearm": 5, "k_lhand": 6, "k_lshouldr": 7, "k_lthigh": 8,
             "k_rcalf": 9, "k_rfoot": 10, "k_rforearm": 11, "k_rhand": 12, "k_rshouldr": 13, "k_rthigh": 14,
             "k_head": 15, "k_neck": 16, "k_torso": 17}
# Joint -> parent joint in the game's skeleton (0x1007, the waist, never turns here).
TK_PARENT = {0: -1, 1: 0, 2: 1, 3: 2, 4: 0, 5: 4, 6: 5, 7: 0, 8: 7, 9: 8, 10: 9, 11: 8, 12: 11, 13: 12, 14: 8, 15: 14, 16: 15}
UPPER_BODY = frozenset({7, 8, 9, 10, 11, 12, 13, 14, 15, 16})
WEAPON = 0x11                       # hangs on a hand


def _jk_turn(pitch: float, yaw: float, roll: float) -> Mat3:
    """Jedi Knight's angles as a turn in the game's axes: roll about forward, then pitch about right, then yaw about up."""
    (sp, cp), (sy, cy), (sr, cr) = ((math.sin(math.radians(a)), math.cos(math.radians(a))) for a in (pitch, yaw, roll))
    about_up: Mat3 = ((cy, 0.0, sy), (0.0, 1.0, 0.0), (-sy, 0.0, cy))
    about_right: Mat3 = ((1.0, 0.0, 0.0), (0.0, cp, sp), (0.0, -sp, cp))        # right is -X here
    about_front: Mat3 = ((cr, -sr, 0.0), (sr, cr, 0.0), (0.0, 0.0, 1.0))
    return _mul(about_up, _mul(about_right, about_front))


@dataclass
class Pose:
    """Where every body part of the game's skeleton points, in the world, and how far the pelvis is off its rest."""

    world: dict[int, Mat3]
    pelvis: Vec3                    # metres
    gun: Vec3 = (0.0, 0.0, 1.0)     # where a gun in Jedi Knight's hand points
    local: dict[int, Mat3] = field(default_factory=dict)     # optional attachments relative to their parent


REST_HIP: Vec3 = (0.0, 0.0013, -0.0178)              # k_hip in all of the stock player models


def key_pose(key: Key, frame: float, rest_hip: Vec3 = REST_HIP) -> Pose:
    if not isinstance(key, Key):                                # Shadows of the Empire's say it themselves (figures.py)
        return key.pose(frame)
    turns: dict[str, Mat3] = {}
    places: dict[str, Vec3] = {}
    for node, parent in _JK_PARENT.items():
        found = key.at(node, frame)
        pos, angles = found if found else ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
        local = _jk_turn(*angles)
        at = tuple(c * JKU_TO_METERS for c in jk_to_tk(*pos))
        if parent:
            turns[node] = _mul(turns[parent], local)
            moved = _apply(turns[parent], at)  # type: ignore[arg-type]
            places[node] = tuple(places[parent][i] + moved[i] for i in range(3))  # type: ignore[assignment]
        else:
            turns[node], places[node] = local, at  # type: ignore[assignment]
    world: dict[int, Mat3] = {}
    for node, index in _JK_INDEX.items():
        # The importer turns the arms of every mesh into the game's rest pose; take that out again.
        world[JK_NODE_TO_TK_BONE[index] & 0xFFF] = _mul(turns[node], _transpose(_arm_tpose_matrix(index)))
    world[7] = world[0]
    rest = jk_to_tk(*rest_hip)
    pelvis = tuple(places["k_hip"][i] - rest[i] * JKU_TO_METERS for i in range(3))
    return Pose(world, pelvis, _apply(turns["k_rhand"], (0.0, -1.0, 0.0)))  # type: ignore[arg-type]


def movement_pose(frame: Frame, scale: float) -> Pose:
    """The same for a frame of the game's own."""
    world: dict[int, Mat3] = {}
    for joint, parent in TK_PARENT.items():
        local = turn_matrix(frame.turns[joint])
        world[joint] = local if parent < 0 else _mul(world[parent], local)
    side, ahead, up = frame.root
    return Pose(world, (side / scale, up / scale, ahead / scale))


def pose_frame(pose: Pose, scale: float, before: Frame | None = None, joints: int = 20) -> Frame:
    turns: list[Angles] = []
    for joint in range(joints):
        near = before.turns[joint] if before else None
        if joint not in TK_PARENT:
            turns.append(matrix_turn(pose.local[joint], near) if joint in pose.local else near or (0, 0, 0))
            continue
        parent = TK_PARENT[joint]
        local = pose.world[joint] if parent < 0 else _mul(_transpose(pose.world[parent]), pose.world[joint])
        turns.append(matrix_turn(local, near))
    side, up, ahead = (round(c * scale) for c in pose.pelvis)
    return Frame((side, ahead, up), turns, [STAY] * joints)


def turned_in_hand(key: Key, frame: float, node: str, hand: str) -> Mat3 | None:
    """How a lightsaber turns in the hand that holds it: a part of its own in the bosses' models. None if it does not."""
    found = key.at(node, frame)
    if not found:
        return None
    arm = _arm_tpose_matrix(_JK_INDEX[hand])            # from the hand in Jedi Knight's axes to the game's
    return _mul(arm, _mul(_jk_turn(*found[1]), _transpose(arm)))


def key_movement(key: Key, scale: float, fps: float = 30.0, start: float = 0.0, end: float | None = None,
                 joints: int = 20, rest_hip: Vec3 = REST_HIP, barrel: Vec3 | None = None,
                 saber: tuple[str, str] | None = None) -> Movement:
    """A whole .key file at the game's speed. `scale`: the game's units in a metre; `rest_hip`: where the hip of the
    model it was made for is; `barrel`: how a gun lies in the hand (joint 0x0D), to point it where Jedi Knight does;
    `saber`: the lightsaber's node and the hand's, for the bosses, who turn theirs in the hand."""
    last = key.frames - 1 if end is None else end
    count = max(1, round((last - start) * fps / key.fps)) + 1
    out: Movement = []
    for i in range(count):
        frame = start + (last - start) * i / max(1, count - 1)
        pose = key_pose(key, frame, rest_hip)
        if barrel is not None:
            pose.world[0x0D] = _mul(turn_onto(_apply(pose.world[0x0D], barrel), pose.gun), pose.world[0x0D])
        before = out[-1] if out else None
        out.append(pose_frame(pose, scale, before, joints))
        turn = turned_in_hand(key, frame, *saber) if saber else None
        if turn:
            out[-1].turns[WEAPON] = matrix_turn(turn, before.turns[WEAPON] if before else None)
    return out


def mark(movement: Movement, joints: Iterable[int], first: int, last: int, bits: int = 2) -> None:
    """Set marks on joints from frame `first` to `last`: 2 strikes, 4 draws the blade's trail, 8 is "now"."""
    count = len(movement)
    for joint in joints:
        if joint >= len(movement[0].marks):             # Han's animations have none for the end of a blade
            continue
        running = 0
        values = []
        for frame in movement:                          # what each frame has, spelled out
            if joint < len(frame.marks) and frame.marks[joint] != STAY:
                running = frame.marks[joint]
            values.append(running)
        for i in range(max(0, first), min(count - 1, last) + 1):
            values[i] |= bits
        before = 0
        for i, frame in enumerate(movement):
            frame.marks[joint] = values[i] if values[i] != before or i == 0 else STAY
            before = values[i]


def bound_until(movement: Movement, frame: int) -> None:
    """From this frame on another move may follow."""
    movement[0].root_marks = ROOT_BOUND if frame > 0 else ROOT_FREE
    for i, picture in enumerate(movement[1:], 1):
        picture.root_marks = ROOT_FREE if i == frame else STAY


def _spelled(movement: Movement) -> Movement:
    """A copy in which every frame says its joints' marks, so that frames can be taken out and put together."""
    running: list[int] = [0] * max(len(frame.marks) for frame in movement)
    out: Movement = []
    for frame in movement:
        running = [value if value != STAY else before for value, before in zip(frame.marks, running)]
        out.append(Frame(frame.root, list(frame.turns), list(running)))
    return out


def part(movement: Movement, first: int, last: int | None = None) -> Movement:
    """The frames from `first` to `last`, with the joints' marks but without the root's."""
    return _spelled(movement)[first:len(movement) if last is None else last + 1]


def still(movement: Movement, at: int, count: int) -> Movement:
    """`count` pictures of one frame."""
    frame = movement[at]
    return [Frame(frame.root, list(frame.turns), [0] * len(frame.turns)) for _ in range(count)]


def join(*movements: Movement, ease: int = 0) -> Movement:
    """One after another; `ease` frames lead over from each to the next."""
    out = _spelled(movements[0])
    for movement in movements[1:]:
        if ease:
            bridge = resample([out[-1], movement[0]], ease + 2)[1:-1]
            for frame in bridge:
                frame.marks = [0] * len(frame.turns)
            out += bridge
        out += _spelled(movement)
    return out


@dataclass(frozen=True)
class Slide:
    """A linear joint controlled by one component of a spare animation channel.

    The signed gain is in 4096ths. Use the same rounding and absolute rest point
    as the runtime, so reach includes the slider and never accumulates drift.
    """

    joint: int
    axis: int
    channel: int
    component: int
    rest: int
    gain: int
    travel: tuple[int, int, int] | None = None   # maximum sample, gap at zero and full travel

    def pack(self) -> bytes:
        if not (0 < self.joint < 32 and 0 <= self.axis < 3 and 0 <= self.channel < 24 and 0 <= self.component < 3):
            raise ValueError("invalid linear joint")
        key = self.joint | self.axis << 5 | self.channel << 7 | self.component << 12
        record = struct.pack("<HHhh", key, 0x4000, self.rest, self.gain)
        if self.travel is not None:
            maximum, low, high = self.travel
            if not (1 <= maximum <= 2047 and 0 <= low < high <= 65535):
                raise ValueError("invalid stroke distances")
            record += struct.pack("<HHHH", maximum, 0x4001, low, high)
        return record

    def at(self, frame: Frame, gap: int | None = None) -> int:
        """Full reach for move authoring. Pass the distance to sample close contact."""
        value = frame.turns[self.channel][self.component]
        if self.travel is not None and gap is not None and value > 0:
            maximum, low, high = self.travel
            value = min(value, maximum * (max(low, min(gap, high)) - low) // (high - low))
        return self.rest + int(value * self.gain / 4096)


@dataclass
class Body:
    """The joints of a finished model, to put a movement's feet on the ground and to see how far a blow goes."""

    parents: dict[int, int]
    places: dict[int, Vec3]             # on their parents; the hips' own is their height over the ground
    soles: dict[int, list[Vec3]]        # what is lowest of the feet, joints 3 and 6
    stretch: float = 1.0                # the game multiplies a frame's height by this

    slides: list[Slide] = field(default_factory=list)

    @classmethod
    def of(cls, root, stretch: float = 1.0, *, base: bool = False) -> "Body":
        """From a model as tk_disc.parse_bmd_bytes reads it."""
        parents: dict[int, int] = {}
        places: dict[int, Vec3] = {}
        soles: dict[int, list[Vec3]] = {0: []} if base else {3: [], 6: []}

        def walk(node, above: int, at: Vec3) -> None:
            if node.id & 0x1000 and not node.id & 0x2000:
                joint = node.id & 0xFFF
                parents[joint], places[joint] = above, tuple(float(c) for c in node.pos)  # type: ignore[assignment]
                above, at = joint, (0.0, 0.0, 0.0)
            else:
                at = tuple(a + b for a, b in zip(at, node.pos))  # type: ignore[assignment]
            if above in soles:
                soles[above] += [tuple(a + b for a, b in zip(at, v)) for v in node.verts]  # type: ignore[misc]
            for child in node.children:
                walk(child, above, at)

        walk(root, -1, (0.0, 0.0, 0.0))
        for foot, points in soles.items():
            if not points:
                if base:
                    raise ValueError("no geometry on the base of the fighter")
                points.append((0.0, -places[0][1] - sum(places[foot - i][1] for i in range(3)), 0.0))
            bottom = min(p[1] for p in points)
            soles[foot] = [p for p in points if p[1] < bottom + 90.0]
        return cls(parents, places, soles, stretch)

    def lowest(self, frame: Frame) -> float:
        """How high the lower sole is with the hips at their rest height."""
        pose = movement_pose(frame, 1.0)
        if 0 in self.soles:  # A machine resting on a solid base has no feet.
            return self.places[0][1] + min(_apply(pose.world[0], p)[1] for p in self.soles[0])
        out = math.inf
        for thigh in (1, 4):
            y = self.places[0][1]
            for parent, joint in ((0, thigh), (thigh, thigh + 1), (thigh + 1, thigh + 2)):
                y += _apply(pose.world[parent], self.places[joint])[1]
            foot = pose.world[thigh + 2]
            out = min(out, min(y + sum(foot[1][i] * p[i] for i in range(3)) for p in self.soles[thigh + 2]))
        return out

    def ground(self, movement: Movement) -> Movement:
        """Set the hips' height so that the lower foot stands on the ground."""
        for frame in movement:
            frame.root = (frame.root[0], frame.root[1], round(-self.lowest(frame) / self.stretch))
        return movement

    def fit(self, movement: Movement, other: "Body") -> Movement:
        """Bring a movement made for another body to this one: the feet as high as they were, for these legs."""
        def reach(body: "Body") -> float:
            if 0 in body.soles:
                return -min(p[1] for p in body.soles[0])
            return sum(math.dist((0.0, 0.0, 0.0), body.places[j]) for j in (2, 3)) - min(p[1] for p in body.soles[3])

        ratio = reach(self) / reach(other)
        for frame in movement:
            up = other.lowest(frame) + frame.root[2] * other.stretch
            frame.root = (round(frame.root[0] * ratio), round(frame.root[1] * ratio),
                          round((up * ratio - self.lowest(frame)) / self.stretch))
        return movement

    def ahead(self, frame: Frame, joint: int) -> float:
        """How far a joint is in front of the place where the fighter stands."""
        world = movement_pose(frame, 1.0).world

        def turned(part: int) -> Mat3:
            if part not in world:                       # what hangs on the hand turns with it, and on its own
                own = turn_matrix(frame.turns[part]) if part < len(frame.turns) else turn_matrix((0, 0, 0))
                world[part] = _mul(turned(self.parents[part]), own)
            return world[part]

        out = float(frame.root[1])
        while self.parents[joint] >= 0:
            parent = self.parents[joint]
            place = list(self.places[joint])
            for slide in self.slides:
                if slide.joint == joint:
                    place[slide.axis] = slide.at(frame)
            out += _apply(turned(parent), tuple(place))[2]
            joint = parent
        return out


_OTHER_SIDE = {1: 4, 2: 5, 3: 6, 4: 1, 5: 2, 6: 3, 11: 14, 12: 15, 13: 16, 14: 11, 15: 12, 16: 13}


def mirror(movement: Movement) -> Movement:
    """Left for right. What the right hand holds is then in the left."""
    for frame in movement:
        frame.root = (-frame.root[0], frame.root[1], frame.root[2])
        turns = [(x, -y, -z) for x, y, z in frame.turns]
        marks = list(frame.marks)
        for joint, other in _OTHER_SIDE.items():
            x, y, z = frame.turns[other]
            turns[joint] = (x, -y, -z)
            if other < len(marks):
                marks[joint] = frame.marks[other]
        frame.turns = [tuple(_signed(v, 12) for v in turn) for turn in turns]  # type: ignore[misc]
        frame.marks = marks
    return movement


def face(movement: Movement, degrees: float) -> Movement:
    """Turn the whole fighter to his left while he does it, for a blow that would go past the opponent."""
    angle = math.radians(degrees)
    c, s = math.cos(angle), math.sin(angle)
    about_up: Mat3 = ((c, 0.0, s), (0.0, 1.0, 0.0), (-s, 0.0, c))
    before: Angles | None = None
    for frame in movement:
        side, ahead, up = frame.root
        frame.root = (round(c * side + s * ahead), round(c * ahead - s * side), up)
        before = frame.turns[0] = matrix_turn(_mul(about_up, turn_matrix(frame.turns[0])), before or frame.turns[0])
    return movement


def leap(movement: Movement, first: int, last: int, height: float) -> Movement:
    """Off the ground from one frame to another, in an arc."""
    start, end = movement[first].root[2], movement[last].root[2]
    for i in range(first + 1, last):
        t = (i - first) / (last - first)
        side, ahead, _ = movement[i].root
        movement[i].root = (side, ahead, round(start + (end - start) * t + 4 * t * (1 - t) * height))
    return movement


def resample(movement: Movement, count: int) -> Movement:
    """The same movement in another number of frames; marks are left out."""
    if count < 2:
        raise ValueError("a movement needs two frames")
    out: Movement = []
    joints = len(movement[0].turns)
    for i in range(count):
        at = i * (len(movement) - 1) / (count - 1)
        low = min(int(at), len(movement) - 2) if len(movement) > 1 else 0
        t = at - low
        a, b = movement[low], movement[min(low + 1, len(movement) - 1)]
        root = tuple(round(p + (q - p) * t) for p, q in zip(a.root, b.root))
        turns = [tuple(_signed(round(p + _signed(q - p, 12) * t), 12) for p, q in zip(a.turns[j], b.turns[j]))
                 for j in range(joints)]
        out.append(Frame(root, turns, [STAY] * joints))  # type: ignore[arg-type]
    return out


def layer(upper: Movement, lower: Movement, lean: float = 0.0) -> Movement:
    """The arms, chest and head of one movement on the hips and legs of another, as long as the first is.

    What the upper body shows in the world stays as it was; `lean` (0 to 1) lets it follow the other's hips.
    """
    legs = resample(lower, len(upper)) if len(lower) != len(upper) else lower
    out: Movement = []
    joints = max(len(upper[0].turns), 20)
    for up, down in zip(upper, legs):
        over, under = movement_pose(up, 1.0), movement_pose(down, 1.0)
        world = dict(under.world)
        for joint in UPPER_BODY - {7}:
            world[joint] = over.world[joint]
        before = out[-1] if out else None
        frame = pose_frame(Pose(world, (0.0, 0.0, 0.0)), 1.0, before, joints)
        frame.turns[7] = down.turns[7]
        if frame.turns[7] != (0, 0, 0):                 # the waist turns too: hang the chest on it
            waist = _mul(under.world[0], turn_matrix(frame.turns[7]))
            frame.turns[8] = matrix_turn(_mul(_transpose(waist), world[8]), before.turns[8] if before else None)
        if lean:
            frame.turns[8] = tuple(  # type: ignore[assignment]
                _signed(round(a + _signed(b - a, 12) * lean), 12) for a, b in zip(frame.turns[8], down.turns[8]))
        frame.root = down.root
        for joint in range(17, min(joints, len(up.turns))):
            frame.turns[joint] = up.turns[joint]
        out.append(frame)
    return out
