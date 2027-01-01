"""The Suprosa cargo loader. DATA22 stores folded joints, without a character animation."""

from __future__ import annotations

import numpy as np

from .shadows import Animation, Joint, Track

# The level's axes are +Z up and -Y out along the forks. At the working height the
# bridge sits three units up its mast. The little cab rises separately behind it.
# Compare the Suprosa campaign mod's r4loader.3do (in its own units) and r4strike.key.
# This is a fighting stance and a controller for TK, not the PC boss AI.
FORK = -1.5
TIP = 3.62
THROW = (0., 6.2, 9.3)              # maximum positive travel of housing, inner sleeve and tip
SLEEVES = {12: 21, 15: 22}         # one independently sliding inner tube per forearm
MAST = 20                           # vertical motion of the bridge on its post
CHANNELS = (18, 19)                 # no bowcaster on the loader


def rig(names: list[str], joints: list[Joint]) -> dict[str, Animation]:
    """Deploy the machine. Keep the pistons coaxial and put contact at the end plates."""
    def place(i: int, y: float, z: float) -> None:
        joints[i].matrix = joints[i].matrix.copy()
        joints[i].matrix[3, 1:] = y, z

    place(5, 0., 3.)
    place(16, 0., 7.34)
    place(17, 0., 2.42)
    for base in (7, 12):
        # Four siblings on the PC. The housing is the forearm. One sleeve
        # slides partway along it. The narrowest one and the pad move together.
        place(base, FORK, joints[base].matrix[3, 2])
        hand = names[base + 3]
        for number in range(base + 1, base + 4):
            piece = joints[number]
            place(number, FORK, piece.matrix[3, 2])
            piece.matrix[3] -= joints[base].matrix[3]
            piece.parent = base
            names[number] = "+" + (names[base] if number == base + 1 else hand)
        joints.append(Joint(-base, base, np.vstack((np.eye(3), (0., -TIP, 0.))), []))
        names.append(hand)

    def motion(name: str, frames: int, handles: list[tuple[int, float, float, float]]) -> Animation:
        keys, right, left, yaw = np.asarray(handles).T
        t = np.arange(frames)
        still = np.zeros(1)
        movement = Animation(name, frames, 24.0)
        movement.tracks[joints[2].part] = Track(joints[2].matrix, None, None)
        for lever, pitch, pan in ((6, right, yaw), (11, left, yaw * (0 if name == "load_ram" else -1))):
            joint = joints[lever]
            movement.tracks[joint.part] = Track(joint.matrix, [np.interp(t, keys, pan), np.interp(t, keys, pitch), still], None)
        return movement

    poses = (
        motion("load_idle", 49, [(0, 0, 0, 0), (12, -3, 1, 0), (36, 1, -3, 0), (48, 0, 0, 0)]),
        # Aim at a standing fighter rather than the floor in the boss room.
        motion("load_ram", 28, [(0, 0, 0, 0), (9, 14, 0, 32), (11.5, 14, 0, 32),
                                (13, 12, 0, 18), (17, 12, 0, 18), (27, 0, 0, 0)]),
        motion("load_toss", 33, [(0, 0, 0, 0), (9, 13, 13, 2), (16, -9, -9, 12),
                                 (19, -22, -22, 14), (32, 0, 0, 0)]),
    )
    return {p.name: p for p in poses}


def _units(style) -> float:
    from .sith import JKU_TO_METERS
    from .styles import UNITS
    return style.figure.scale * JKU_TO_METERS * UNITS * style.spec.scale_mul / 2


def configure(style) -> None:
    """Map the three independent translations of each arm into the parent bone's axes.

    One sample unit moves two model units. That covers a fully extended pad with
    room inside the signed twelve-bit range. Tracks 18/19 only turn empty weapon
    placeholders on this unarmed template. 21/22 are the new inner sleeves.
    """
    from .anim import Slide
    from .figures import TO_TK
    from .sith import _arm_tpose_matrix

    style.m.library.widen(max(SLEEVES.values()) + 1)
    model = style.figure
    for side, channel, elbow, upper, lower in (("r", CHANNELS[0], 12, 13, 11), ("l", CHANNELS[1], 15, 7, 5)):
        for joint, component, name, node in ((elbow, 0, "shouldr", upper), (SLEEVES[elbow], 1, "forearm", lower),
                                              (elbow + 1, 2, "forearm", lower)):
            forward = np.array([0., -1., 0.]) @ model.rest["k_" + side + name] @ TO_TK @ np.asarray(_arm_tpose_matrix(node)).T
            for axis, value in enumerate(forward):
                gain = round(float(value) * 8192)
                if gain:
                    rest = round(style.body.places[joint][axis])
                    # The retracted pad is already close to a body length out.
                    # Shorten both inner stages at close quarters. Keep the
                    # housing independent, so it can still pull back to wind up.
                    travel = (round(THROW[component] * _units(style)), 830, 2760) if component else None
                    style.body.slides.append(Slide(joint, axis, channel, component, rest, gain, travel))
    style.body.slides.append(Slide(7, 1, MAST, 0, round(style.body.places[7][1]), 4096))
    style.m.slides = style.body.slides


def _contacts(frames):
    """Route every active limb to a real striking plate. Preserve all other event bits."""
    from .anim import STAY

    flags = [0] * len(frames[0].turns)
    for frame in frames:
        for i, mark in enumerate(frame.marks):
            if mark != STAY:
                flags[i] = mark
        right = any(flags[i] & 2 for i in (1, 2, 3, 11, 12, 13, 17, 18, 19, 20))
        left = any(flags[i] & 2 for i in (4, 5, 6, 14, 15, 16))
        for i, mark in enumerate(frame.marks):
            if i in (12, 13, 15, 16):
                active = right if i < 15 else left
                frame.marks[i] = (flags[i] & ~2) | (2 if active else 0)
            elif mark != STAY:
                frame.marks[i] = mark & ~2
        yield right, left


def drive(style) -> None:
    """Carry over timing and travel, not humanoid joint angles. A kick is a lower piston thrust."""
    from .anim import matrix_turn, turn_matrix
    from .moves import get_field, move_name

    m = style.m
    rest = style.guard[0]
    # Include stance steps layered on the old hips. Leave our own idle and the
    # new threat display alone. The two named specials are installed afterwards.
    donors = {get_field(row, "sequence"): move_name(row).lower() for row in m.base.moves}
    for slot in m.rows[1:8]:
        row = m.moves[slot].entry
        donors[get_field(row, "sequence")] = move_name(row).lower()
    for sequence, name in donors.items():
        frames = m.library.movement(sequence)
        active = list(_contacts(frames))
        crouch = "crouch" in name
        block = "block" in name
        low = crouch or "low_kick" in name or "kick_to_low" in name or "sweep" in name or "slide" in name
        react = "hit" in name or "stagger" in name
        for i, frame in enumerate(frames):
            # Use the height above the donor's floor, even when airborne. A
            # knockdown folds the lift instead of rolling the pedestal on its side.
            height = style.body.lowest(frame) / style.body.stretch + frame.root[2]
            upright = turn_matrix(frame.turns[0])[1][1]
            folded = min(1., max(0., (0.88 - upright) * 1.4)) if not any(active[i]) else 0.
            recoil = np.sin(np.pi * i / max(1, len(frames) - 1)) if react else 0.
            frame.root = (frame.root[0], frame.root[1], rest.root[2] + round(max(0., height - 42)))
            frame.turns[:] = rest.turns
            drop = max(0.68 if crouch else 0., folded, 0.27 * recoil)
            frame.turns[MAST] = (-round(794 * drop), 0, 0)
            for arm, (joint, sign) in enumerate(((11, 1), (14, -1))):
                # Ease in and out around the donor's exact contact frames.
                close = range(max(0, i - 5), min(len(frames), i + 6))
                distance = min((abs(i - at) for at in close if active[at][arm]), default=6)
                extension = max(0., 1. - distance / 6)
                target = 32 if low else (6 if "high" in name else 17)
                pitch = target * extension - (18 if block else 9 * recoil) - 12 * drop
                yaw = sign * (18 * extension + (11 if block else 0))
                aim = turn_matrix((0, yaw * 4096 / 360, 0))
                tilt = turn_matrix((pitch * 4096 / 360, 0, 0))
                rotated = np.asarray(aim) @ tilt @ turn_matrix(rest.turns[joint])
                frame.turns[joint] = matrix_turn(rotated, rest.turns[joint])
                frame.turns[CHANNELS[arm]] = (-round(100 * recoil), round(180 * extension), round(270 * extension))
        m.library.exchange(sequence, frames)


def stroke(style, frames, name: str, first: float, last: float) -> None:
    """Withdraw, fire the two stages in succession and retract. The inner tube
    stops short so there is still a solid shaft between the housing and pad.
    """
    t = np.linspace(first, last, len(frames))
    if name == "load_ram":
        cock = np.interp(t, (0, 8, 10), (0, -1.6, 0))
        middle = np.interp(t, (10, 12, 14, 16), (0, THROW[1], THROW[1], 0))
        tip = np.interp(t, (10, 13, 16), (0, THROW[2], 0))
        channels = CHANNELS[:1]
    elif name == "load_toss":
        cock = np.interp(t, (0, 9, 16), (0, -1.45, 0))
        middle = np.interp(t, (14, 17, 23), (0, 1., 0))
        tip = 1.5 * middle
        channels = CHANNELS
    else:
        return
    units = _units(style)
    samples = (np.stack([cock, middle, tip], axis=1) * units).round().astype(int)
    if np.abs(samples).max() > 2047:
        raise ValueError("loader stroke exceeds animation range")
    for channel in channels:
        for frame, sample in zip(frames, samples):
            frame.turns[channel] = tuple(map(int, sample))
