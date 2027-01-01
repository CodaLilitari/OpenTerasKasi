#!/usr/bin/env python3
"""Play the Shadows moves in a local US build. No installed files or memory cards are modified.

The menu replay uses normal inputs. Each independent Practice probe selects a pair
with roster_fight and supplies meter for the five powered attacks. Other actions
must work from the starting meter. Run against an unedited, complete Shadows group.

For screenshots only, use --capture with the GPU player, Pillow and a combined
roster from all three games. The normal move checks use the agent instead.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "psyq-recomp" / "tools"))
from psxagent import Agent, schedule  # noqa: E402

# Addresses for SLUS-00562 and the mod's own reserved shot records (src/roster_shots.c).
P1, P2, JOINTS, POWER = 0x800802A0, 0x80080540, 0x8008A200, 0x800AC278
SHOTS, STRIDE = 0x80302000, 0x100
DEVICES = "sio0,cdrom,gpu,mdec,spu,dma,irq,timers"
DISPLAY = {"assassin_droid", "gladiator_droid", "wampa", "brown_wampa", "loader_droid"}
DRAW = {"sote_boba", "ig88", "train_guard", "sote_commando", "dash_rendar",
        "coruscant_guard", "snowtrooper", "stormtrooper"}
KEYS = {"QFT": "down down+right right+triangle", "QBT": "down down+left left+triangle",
        "QFS": "down down+right right+square", "QBS": "down down+left left+square",
        "T": "triangle", "FT": "right+triangle", "X": "cross"}


@dataclass(frozen=True)
class Attack:
    keys: str
    sequence: int                   # animation index, distinguishes the special from a default punch
    shot: int | None = None         # index in arms.bin
    approach: int = 0               # frames of walking forward
    hands: str = ""                 # expected firing order
    meter: bool = False


CLAW = (Attack("QFT", 173, approach=66), Attack("QBT", 174, 0))
CASES = {
    "dash_rendar": (Attack("QFT", 180, 1), Attack("QFS", 181, 2, meter=True), Attack("QBS", 182, 3, meter=True)),
    "snowtrooper": (Attack("QFT", 180, 1),),
    "stormtrooper": (Attack("QFT", 180, 1),),
    "coruscant_guard": (Attack("FT", 182, approach=91),),
    "sote_commando": (Attack("QFT", 180, 1),),
    "sote_boba": (Attack("T", 179, 0), Attack("QFS", 182, 2, 34), Attack("QBS", 183, 3, meter=True)),
    "train_guard": (Attack("QFT", 101, approach=66), Attack("QBT", 136, approach=66)),
    "ig88": (Attack("QFS", 173, 2, 34),),
    "assassin_droid": (Attack("QFT", 173, 0, hands="RLRL"), Attack("QBT", 174, 1, meter=True)),
    "palace_droid": (Attack("QFT", 169, 0, hands="RL"), Attack("QBT", 170, 1)),
    "wampa": CLAW,
    "brown_wampa": CLAW,
    "gladiator_droid": (Attack("QFT", 173, 0, hands="RLRL"), Attack("QBT", 174, 1, meter=True),
                        Attack("QFS", 175, 2, 34)),
    "loader_droid": (Attack("QFT", 173), Attack("QFT", 173, approach=66), Attack("QBT", 174, 0),
                     Attack("T", 82, approach=66), Attack("X", 131, approach=66)),
    "swoop_rider": (Attack("QFT", 162, approach=35),),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def closed_chest(node):
    """Check the exported rider, after texture seams have been joined and vertices repacked.

    Material 96 makes a closed 20-triangle shell. The front quad can vanish in play
    even with all the vertices and faces present if its edges run the wrong way.
    """
    edges = Counter()
    for group in node.groups:
        indices = [index for index, u, v in group.corners]
        if len(indices) != 3 * group.num_polys:
            return False
        for i in range(0, len(indices), 3):
            a, b, c = indices[i:i + 3]
            edges.update(((a, b), (b, c), (c, a)))
    return len(edges) == 60 and all(a != b and n == edges[b, a] == 1 for (a, b), n in edges.items())


def flat_boot(node):
    """Both ends of the boot touch its sole plane in the unposed export.

    A boot can have duplicate points at a texture seam. The sole is open on
    the PC mesh. Check for four distinct corners with a long heel-to-toe span.
    """
    points = set(node.verts)
    if len(points) < 4:
        return False
    bottom = min(y for x, y, z in points)
    sole = [(x, z) for x, y, z in points if y <= bottom + 2]
    length = max(z for x, y, z in points) - min(z for x, y, z in points)
    if len(sole) < 4 or length <= 0:
        return False
    width, depth = zip(*sole)
    return max(width) > min(width) and max(depth) - min(depth) >= length * .9


# Double-sided body triangles per costume, with the joints that expose
# openings in the player camera. Total counts also catch accidentally
# disabling back-face culling on the whole fighter, including the mast.
PANELS = {
    "loader_droid": (88, {11: 6, 14: 6, 13: 36, 16: 40}),       # shoulder caps and plates
    "swoop_rider": (129, {1: 22, 2: 16, 3: 8, 4: 18, 5: 10, 6: 8}),
    "snowtrooper": (200, {21: 8}),                            # skirt
    "sote_boba": (478, {0: 32, 21: 5}),                       # pouches and cape
    "stormtrooper": (198, {7: 30, 11: 18, 14: 18}),
    "sote_commando": (298, {3: 10, 6: 8, 7: 8}),
    "coruscant_guard": (328, {1: 16, 4: 16, 13: 16, 16: 16}),
    "assassin_droid": (299, {1: 30, 4: 30, 12: 20, 15: 20}),
    "palace_droid": (296, {8: 44, 10: 14}),
}


def nodes(root):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(node.children)


def opposing_pairs(root, joint):
    """Count opposite copies by position, even across separate draw batches."""
    front, back = Counter(), Counter()
    for node in nodes(root):
        if node.id & 0x0FFF != joint:
            continue
        for group in node.groups:
            indices = [k for k, u, v in group.corners]
            for i in range(0, len(indices), 3):
                points = [node.verts[k] for k in indices[i:i + 3]]
                if len(set(points)) != 3:
                    continue
                start = points.index(min(points))
                a, b, c = points[start:] + points[:start]
                front[a, b, c] += 1
                back[a, c, b] += 1
    return sum((front & back).values()) // 2


def panel_counts(root):
    """Count double-sided triangles, including overflow batches of each joint."""
    counts = Counter()
    for node in nodes(root):
        for group in node.groups:
            if group.flags & 0x4000:
                counts[node.id & 0x0FFF] += group.num_polys
    return counts


def panel_geometry(folder, fighter):
    from jk_roster.tk_disc import parse_bmd_bytes

    for name in ("model.bmd", "model2.bmd"):
        path = folder / "fighters" / fighter / name
        root = parse_bmd_bytes(path.read_bytes())[4]
        if fighter == "loader_droid":
            require(opposing_pairs(root, 8) == 2,
                    f"{path} is missing the backs of the loader bridge. Rebuild the roster.")
        counts = panel_counts(root)
        total, joints = PANELS[fighter]
        require(sum(counts.values()) == total and all(counts[k] == n for k, n in joints.items()),
                f"{path} has unexpected double-sided faces {dict(counts)}, expected {total} including {joints}. "
                "Rebuild the roster.")
    print(f"{fighter} panel flags verified on both costumes", flush=True)


def rider_geometry(folder):
    from jk_roster.tk_disc import parse_bmd_bytes

    for name in ("model.bmd", "model2.bmd"):
        path = folder / "fighters" / "swoop_rider" / name
        joints = {node.id: node for node in nodes(parse_bmd_bytes(path.read_bytes())[4])}
        require(0x1008 in joints and closed_chest(joints[0x1008]),
                f"{path} has a missing, open or reversed chest. Rebuild the roster.")
        for joint, side in ((0x1003, "right"), (0x1006, "left")):
            require(joint in joints and flat_boot(joints[joint]),
                    f"{path} has no level {side} boot. Rebuild the roster.")
    print("Rider chest closed and both boots level in both costumes", flush=True)


def player(args, pair=""):
    options = {"roster": str(args.roster.resolve()), "roster_select_trace": "1", "roster_audio_trace": "1"}
    if pair:
        options["roster_fight"] = pair
    return Agent(args.binary.resolve(), args.exe.resolve(), disc=args.disc.resolve(), stack=0x801FFF00,
                 disable=DEVICES, options=options)


def at(game, frame):
    if game.frame < frame:
        game.step(frame - game.frame)


def menu(args):
    with player(args) as game:
        game.play(ROOT / "runs/roster-shadows.txt")
        at(game, 2240)
        log = game.log.read_text(encoding="utf-8", errors="replace")
        for pick in ("0 dash_rendar", "1 sote_boba"):
            require("roster-select fight " + pick in log, "menu did not select " + pick)
        require(game.peek(POWER)[0] > 0, "Dash did not earn power from the burst")
        print("Menu selected Dash and Boba, Dash earned power", flush=True)


def hand(game, shot):
    # When age is one the laser has taken one step. Undo that step at the game's word width.
    origin = [(p - v) & 0xFFFFFFFF for p, v in zip(shot[3:6], shot[11:14])]
    for label, joint in (("R", 13), ("L", 16)):
        node = game.peek(JOINTS + joint * 4)[0]
        if node and game.peek(node + 0x34, 3) == origin:
            return label
    return "?"


def pistons(game):
    """Local X of both housings, sleeves and pads, in exported model units."""
    values = []
    nodes = game.peek(JOINTS, 23)
    for joint in (12, 21, 13, 15, 22, 16):
        node = nodes[joint]
        require(node and game.peek(node)[0] == 0x1000 + joint, f"missing loader joint {joint}")
        value = game.peek(node + 0x1C)[0]
        values.append(value - (1 << 32) if value >= 1 << 31 else value)
    return values


def check_stroke(attack, samples):
    housing, sleeve, plate, *other = samples[0]
    require(samples[-1] == samples[0], "pistons did not reset")
    if attack.keys == "X":
        require(any(row[5] - other[2] > row[4] - other[1] > 50 for row in samples), "no left piston strike")
        require(all(row[:3] == samples[0][:3] for row in samples), "right piston fired with left")
        return
    require(all(row[3:] == other for row in samples), "left piston fired with right")
    if attack.keys == "T":
        require(any(plate - row[2] > sleeve - row[1] > 50 for row in samples), "no right piston strike")
        return
    require(any(row[0] - housing > 100 for row in samples), "housing never drew back")
    if attack.approach:
        require(100 < max(plate - row[2] for row in samples) < 1500, "wrong close-range travel")
    else:
        require(any(sleeve - row[1] > 1000 and plate - row[2] > sleeve - row[1] + 400 for row in samples),
                "expected a full two-stage extension")


def enter_practice(game):
    # The first agent pause is at frame 1. The replay uses absolute frame
    # numbers, so scheduling from 0 here would send every menu press late.
    opening = (ROOT / "runs/roster-weapon.txt").read_text(encoding="utf-8")
    for action, count, bits in schedule(opening, game.frame):
        if game.frame >= 1810:
            break
        require(action != "poke", "unexpected write during Practice setup")
        game.step(min(count, 1810 - game.frame), bits=bits)
    at(game, 1810)


def check(args, name, attack):
    other = "snowtrooper" if name == "stormtrooper" else "stormtrooper"
    with player(args, name + "," + other) as game:
        enter_practice(game)
        if name in DRAW or name in DISPLAY:
            game.step(6, "r2")
        at(game, 1878)
        if name in DRAW or name in DISPLAY:
            require(game.peek(P1 + 0x110)[0] & 0x8000, "R2 did not switch state")
        if attack.approach:
            game.step(attack.approach, "right")
        at(game, max(1900, game.frame + 14))
        if attack.meter:
            game.poke(POWER, 0x1000)
        start = game.frame
        stroke = [pistons(game)] if name == "loader_droid" and attack.keys != "QBT" else []
        for key in KEYS[attack.keys].split():
            game.step(4, key)
        sequences, shots, order, hit = set(), set(), "", None
        newborn = set()
        while game.frame < start + 128:
            sequences.add(game.peek(P1 + 0x16C)[0])
            if stroke:
                stroke.append(pistons(game))
            if hit is None and game.peek(P2 + 0xDC)[0]:
                hit = game.frame
            if attack.shot is not None and (attack.hands or not shots):
                # Age one can last two video frames. Count a muzzle once per
                # new projectile, even when its slot gets reused later.
                current = set()
                for index in range(4 if attack.hands else 1):
                    obj = game.peek(SHOTS + STRIDE * index, 28)
                    if obj[24] and obj[27] == 1:
                        current.add(index)
                        shots.add(obj[26])
                        if attack.hands and index not in newborn:
                            order += hand(game, obj)
                newborn = current
            game.step(1)
        log = game.log.read_text(encoding="utf-8", errors="replace")
        require("roster-select fight 0 " + name in log, "wrong fighter")
        require(attack.sequence in sequences, f"wanted sequence {attack.sequence}, saw {sorted(sequences)}")
        if stroke:
            check_stroke(attack, stroke)
        if attack.shot is not None:
            require(shots == {attack.shot}, f"wanted shot {attack.shot}, saw {sorted(shots)}")
        require(order == attack.hands, f"wanted {attack.hands} but got {order}")
        require(hit is not None, "no hit")
        if name in DISPLAY:
            game.step(6, "r2")
            game.step(80)
            require(not game.peek(P1 + 0x110)[0] & 0x8000, "R2 did not switch back")
        print(f"{name} {attack.keys} sequence={attack.sequence} hit={hit} {order}".rstrip(), flush=True)


def check_hud(image, reference):
    """The two saber handles stay put even when the health, background and clock change."""
    from PIL import ImageChops, ImageStat

    require(image.size == reference.size == (1280, 720), "expected a 1280 by 720 player window")
    for side, left in enumerate((44, 1148), 1):
        box = (left, 48, left + 88, 67)
        delta = ImageChops.difference(image.crop(box), reference.crop(box))
        # The transparent edges pick up a little light from the arena. The old HUD
        # differed by over 60 levels here on the control run, the new one by under 5.
        require(max(ImageStat.Stat(delta).mean) < 20, f"check P{side} saber hilt, expected the new display")


def capture(args):
    """Capture the four documented fights with the actual GPU player, including its overlays."""
    from PIL import Image

    target = args.capture.resolve()
    require(not target.is_relative_to(ROOT), "write captures outside the source checkout")
    target.mkdir(parents=True, exist_ok=False)
    pack = args.roster.resolve()
    scenes = [
        # Name, frame, inputs, the two picks and the stage for direct Practice starts.
        ("burst", 2206, ("",), "dash_rendar", "sote_boba", None),
        ("ram", 1946, ("-ram",), "loader_droid", "stormtrooper", "0"),
        ("rider", 1996, ("-rider",), "swoop_rider", "scout_trooper", "oasis"),
        ("versus", 1944, ("-p1", "-p2"), "assassin_droid", "loader_droid", None),
    ]
    with Image.open(ROOT / "docs/screenshots/shadows-versus.png") as source:
        reference = source.convert("RGB")
    for name, frame, pads, p1, p2, stage in scenes:
        with tempfile.TemporaryDirectory(dir=target) as run:
            grab, report = Path(run) / "window.ppm", Path(run) / "player.log"
            command = [args.binary.resolve(), args.exe.resolve(), "--disc", args.disc.resolve(),
                       "--stack", "0x801fff00", "--disable-device", DEVICES, "--option", f"roster={pack}",
                       "--texture-pack", pack / "textures", "--option", "roster_select_trace=1",
                       "--renderer", "gpu", "--res-scale", "4", "--aspect", "16:9-wide", "--option", "smooth=1",
                       "--option", "hud=new", "--no-focus", "--mute", "--unthrottled", "--report", report,
                       "--frames", str(frame), "--frame-window", "1280x720", "--frame", grab]
            for key, suffix in zip(("--input", "--input2"), pads):
                command += [key, ROOT / f"runs/roster-shadows{suffix}.txt"]
            if stage is not None:
                command += ["--option", f"roster_fight={p1},{p2},{stage}"]
            result = subprocess.run(command, cwd=run, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    encoding="utf-8", errors="replace", timeout=180)
            # Exit 6 means that the player reached the requested frame budget.
            require(result.returncode == 6 and grab.is_file() and report.is_file(),
                    f"{name}: need a GPU player with --frame-window support\n{result.stdout[-500:]}")
            text = report.read_text(encoding="utf-8", errors="replace")
            require(all(s in text for s in (f"{frame} frames run", "renderer: SDL3 GPU", "4x internal scale",
                                            "16:9-wide", "option: hud=new")), f"{name}: check renderer and frame")
            for side, pick in enumerate((p1, p2)):
                require(f"roster-select fight {side} {pick}" in result.stdout.splitlines(),
                        f"{name}: expected {pick} on side {side}, check the combined roster")
            output = target / f"shadows-{name}.png"
            with Image.open(grab) as picture:
                check_hud(picture, reference)
                with output.open("xb") as stream:
                    picture.save(stream, "PNG")
            print(output, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("binary", "exe", "disc", "roster"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("fighters", nargs="*", help="fighter IDs, or omit for the menu and all moves")
    parser.add_argument("--capture", type=Path, metavar="DIR",
                        help="use the GPU player for four HUD screenshots in a new folder outside the checkout")
    args = parser.parse_args()
    if args.capture is not None:
        if args.fighters:
            parser.error("--capture has fixed matchups and takes no fighter IDs")
        try:
            capture(args)
        except (ImportError, OSError, ValueError, subprocess.TimeoutExpired) as error:
            parser.error(str(error))
        return 0
    unknown = set(args.fighters) - CASES.keys()
    if unknown:
        parser.error("unknown Shadows fighter IDs " + ", ".join(sorted(unknown)))
    failures = []
    for name in args.fighters or CASES:
        if name in PANELS:
            try:
                panel_geometry(args.roster, name)
            except (ValueError, OSError) as error:
                failures.append(f"{name}: {error}")
    if not args.fighters or "swoop_rider" in args.fighters:
        try:
            rider_geometry(args.roster)
        except (ValueError, OSError) as error:
            failures.append(f"swoop_rider: {error}")
    if not args.fighters:
        try:
            menu(args)
        except ValueError as error:
            failures.append(f"menu: {error}")
    for name in args.fighters or CASES:
        for attack in CASES[name]:
            try:
                check(args, name, attack)
            except ValueError as error:
                failures.append(f"{name} {attack.keys}: {error}")
    for failure in failures:
        print(failure, file=sys.stderr)
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
