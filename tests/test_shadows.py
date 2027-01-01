"""Shadows of the Empire. Everything here, including the little ISO and the moving parts, is made up."""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import roster_setup  # noqa: E402
from jk_roster import sote_files  # noqa: E402


def iso(path: Path, program: bytes) -> None:
    """Just enough ISO 9660 to reach a file two directories down."""
    def record(name: bytes, sector: int, size: int = 2048, folder: bool = True) -> bytes:
        item = bytearray(33 + len(name) + (1 - len(name) % 2))
        item[0], item[25], item[32] = len(item), 2 if folder else 0, len(name)
        struct.pack_into("<I", item, 2, sector)
        struct.pack_into(">I", item, 6, sector)
        struct.pack_into("<I", item, 10, size)
        struct.pack_into(">I", item, 14, size)
        item[33:33 + len(name)] = name
        return bytes(item)

    def block(data: bytes) -> bytes:
        return data.ljust(2048, b"\0")

    root = record(b"\0", 17)
    volume = b"\x01CD001\x01".ljust(156, b"\0") + root
    path.write_bytes(bytes(16 * 2048) + block(volume) + block(record(b"SDATA", 18)) +
                     block(record(b"SHADOWS.EXE;1", 19, len(program), False)) + block(program))


class PcSource(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def test_image_and_folder_are_read_only_and_independent(self):
        image = self.home / "my game.ISO"
        iso(image, b"from disc")
        before = image.read_bytes()
        self.assertEqual(roster_setup.game_folder(image, "sote"), image)
        with closing(sote_files.Files(image)) as opened:
            self.assertEqual(opened.read("Shadows.exe"), b"from disc")
        self.assertEqual(before, image.read_bytes())
        image.rename(self.home / "ejected.img")
        parent = self.home / "Shadows"
        folder = parent / "sDaTa"
        folder.mkdir(parents=True)
        exe = folder / "shadows.exe"
        exe.write_bytes(b"installed")
        for root in (folder, parent):
            with closing(sote_files.Files(root)) as opened:
                self.assertEqual(opened.read("SHADOWS.EXE"), b"installed")
        self.assertEqual(roster_setup.game_folder(exe, "sote"), folder)
        bad = folder / "wrong.img"
        bad.write_bytes(b"no game")
        with self.assertRaisesRegex(ValueError, "SDATA"):
            roster_setup.game_folder(bad, "sote")  # do not silently import the parent instead

    def test_folder_search_is_bounded(self):
        too_deep = self.home / "SDATA" / "SDATA"
        too_deep.mkdir(parents=True)
        (too_deep / "SHADOWS.EXE").write_bytes(b"")
        self.assertFalse(sote_files.is_copy(self.home))

    def test_eject_after_failed_read(self):
        disc = mock.Mock()
        disc.entries.side_effect = sote_files.psxdisc.DiscError("unreadable directory")
        path = self.home / "bad.bin"
        path.write_bytes(b"")
        with mock.patch.object(sote_files.psxdisc, "Disc", return_value=disc):
            self.assertFalse(sote_files.is_copy(path))
        disc.close.assert_called_once()

    def test_remember_the_selected_image(self):
        path = self.home / "PC game.img"
        iso(path, b"")
        with mock.patch.object(roster_setup, "places", return_value=[]):
            self.assertEqual(roster_setup.find_games([path]), {"sote": path})


class ExportChecks(unittest.TestCase):
    def test_hud_requires_both_saber_hilts_and_the_full_window(self):
        import extra_packages  # noqa: F401  (or skip)
        from PIL import Image
        from check_shadows import check_hud

        guide = Image.new("RGB", (1280, 720), "white")
        picture = guide.copy()
        picture.paste("black", (160, 80, 1080, 720))  # arena, fighters and text can differ
        check_hud(picture, guide)
        for left in (44, 1148):
            lost = picture.copy()
            lost.paste("black", (left, 48, left + 88, 67))
            with self.assertRaisesRegex(ValueError, "hilt"):
                check_hud(lost, guide)
        with self.assertRaisesRegex(ValueError, "1280"):
            check_hud(Image.new("RGB", (512, 240)), guide)

    def test_four_captures_use_the_player_and_both_versus_inputs(self):
        import extra_packages  # noqa: F401  (or skip)
        from PIL import Image
        import check_shadows as ch

        with tempfile.TemporaryDirectory() as temp:
            # A player stand-in writes the reported window to the requested path.
            root = Path(temp).resolve()
            args = SimpleNamespace(capture=root / "new", binary=root / "player", exe=root / "game",
                                   roster=root / "pack", disc=root / "game.cue")
            repo = root / "project"
            screen = repo / "docs/screenshots/shadows-versus.png"
            screen.parent.mkdir(parents=True)
            Image.new("RGB", (1280, 720), "purple").save(screen)
            seen = []

            def draw(command, **kw):
                def value(key):
                    return command[command.index(key) + 1]
                self.assertEqual(value("--frame-window"), "1280x720")
                self.assertEqual(value("--renderer"), "gpu")
                self.assertIn("hud=new", command)
                self.assertIn("--no-focus", command)
                frame = int(value("--frames"))
                seen.append(frame)
                if frame == 1944:
                    self.assertEqual(Path(value("--input2")).name, "roster-shadows-p2.txt")
                    self.assertEqual(Path(value("--input")).name, "roster-shadows-p1.txt")
                else:
                    self.assertNotIn("--input2", command)
                self.assertEqual(any(str(arg).startswith("roster_fight=") for arg in command), frame in (1946, 1996))
                with Image.open(screen) as image:
                    image.save(value("--frame"), "PPM")
                Path(value("--report")).write_text(
                    f"{frame} frames run\nrenderer: SDL3 GPU (mock, 4x internal scale, 16:9-wide)\noption: hud=new\n")
                pair = {2206: ("dash_rendar", "sote_boba"), 1946: ("loader_droid", "stormtrooper"),
                        1996: ("swoop_rider", "scout_trooper"), 1944: ("assassin_droid", "loader_droid")}[frame]
                log = "".join(f"roster-select fight {side} {who}\n" for side, who in enumerate(pair))
                return SimpleNamespace(stdout=log, returncode=6)

            with mock.patch.object(ch, "ROOT", repo), mock.patch.object(ch.subprocess, "run", side_effect=draw):
                ch.capture(args)
                self.assertEqual(set(seen), {2206, 1946, 1996, 1944})
                self.assertEqual({path.stem for path in args.capture.iterdir()},
                                 {"shadows-burst", "shadows-ram", "shadows-rider", "shadows-versus"})
                with self.assertRaises(FileExistsError):
                    ch.capture(args)
                args.capture = ch.ROOT / "output"
                with self.assertRaisesRegex(ValueError, "checkout"):
                    ch.capture(args)

    def test_practice_menu_matches_absolute_replay_frames(self):
        from check_shadows import enter_practice
        from psxagent import schedule

        class Pad:
            frame = 1

            def __init__(self):
                self.held = []

            def step(self, count, bits=0):
                if bits:
                    self.held.append((self.frame, count, bits))
                self.frame += count

        pad = Pad()
        enter_practice(pad)
        self.assertEqual(pad.frame, 1810)
        expected = []
        frame = 1
        replay = (ROOT / "runs/roster-shadows-ram.txt").read_text(encoding="utf-8")
        for _, count, bits in schedule(replay, frame):
            if frame >= 1810:
                break
            if bits:
                expected.append((frame, count, bits))
            frame += count
        self.assertEqual(expected[0][:2], (200, 10))
        self.assertEqual(pad.held, expected)

    def test_fight_checks_cover_every_shadows_move_set(self):
        import extra_packages  # noqa: F401  (or skip)
        from check_shadows import CASES, DISPLAY, DRAW, KEYS
        from jk_roster.manifest import select_roster
        fighters = {s.id for s in select_roster(False, False, has_sote=True)}
        self.assertEqual(CASES.keys(), fighters)
        self.assertTrue(DISPLAY.isdisjoint(DRAW))
        self.assertTrue((DISPLAY | DRAW) <= fighters)
        attacks = [a for group in CASES.values() for a in group]
        self.assertEqual(len(attacks), 30)
        self.assertEqual(sum(a.meter for a in attacks), 5)
        self.assertEqual({a.approach for a in CASES["loader_droid"] if a.keys == "QFT"}, {0, 66})
        for attack in attacks:
            self.assertIn(attack.keys, KEYS)
            if attack.hands:
                self.assertIsNotNone(attack.shot)
                self.assertEqual(attack.hands, "RL" * (len(attack.hands) // 2))

    def test_double_sided_panels_belong_to_their_joint_across_bmd_batches(self):
        from check_shadows import panel_counts

        def node(number, flags, count, *children):
            group = SimpleNamespace(num_polys=count, flags=flags)
            return SimpleNamespace(id=number, groups=[group], children=children)

        # The end plate lives in a separate draw batch under the same joint.
        extra = node(13, 0x4B00, 26)
        hand = node(0x100D, 0x4B00, 10, extra)
        cap = node(0x100B, 0x4B00, 6, hand)
        rib = node(0x1007, 0x0B00, 40, cap)
        self.assertEqual(panel_counts(rib), {11: 6, 13: 36})
        extra.groups[0].flags = 0x0B00
        self.assertEqual(panel_counts(rib), {11: 6, 13: 10})
        rib.groups[0].flags |= 0x4000
        self.assertEqual(panel_counts(rib), {7: 40, 11: 6, 13: 10})

    def test_bridge_pairs_require_opposite_winding_across_batches(self):
        from check_shadows import opposing_pairs

        def patch(joint, points, *children):
            group = SimpleNamespace(corners=[(i, 0, 0) for i in range(3)])
            return SimpleNamespace(id=joint, verts=points, groups=[group], children=children)

        a, b, c = (0, 0, 0), (1, 0, 0), (0, 1, 0)
        back = patch(8, [b, a, c])
        bridge = patch(0x1008, [a, b, c], back, patch(10, [a, c, b]))
        self.assertEqual(opposing_pairs(bridge, 8), 1)
        back.verts = [c, a, b]
        self.assertEqual(opposing_pairs(bridge, 8), 0)

    def test_exported_shell_must_close_with_opposite_edge_directions(self):
        from check_shadows import closed_chest
        # Two caps joined at a ten-sided rim. Reverse just one triangle.
        triangles = [(i, (i + 1) % 10, 10) for i in range(10)] + [((i + 1) % 10, i, 11) for i in range(10)]
        group = SimpleNamespace(num_polys=20, corners=[(k, 0, 0) for tri in triangles for k in tri])
        shell = SimpleNamespace(groups=[group])
        self.assertTrue(closed_chest(shell))
        group.corners[:3] = reversed(group.corners[:3])
        self.assertFalse(closed_chest(shell))
        group.corners = group.corners[3:]
        self.assertFalse(closed_chest(shell))

    def test_rider_boot_has_a_level_sole_from_heel_to_toe(self):
        from check_shadows import flat_boot
        sole = [(-5, -10, -4), (5, -10, -4), (-5, -9, 12), (5, -10, 12)]
        boot = SimpleNamespace(verts=sole + [sole[0], (0, 4, 0)])
        self.assertTrue(flat_boot(boot))
        boot.verts[0] = boot.verts[4] = (-5, 0, -4)
        self.assertFalse(flat_boot(boot))
        boot.verts = sole + [(0, 5, 28)]
        self.assertFalse(flat_boot(boot))
        boot.verts = []
        self.assertFalse(flat_boot(boot))


class Motions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import extra_packages  # noqa: F401  (or skip)

    def test_quad_and_triangle_keep_the_same_front_face(self):
        from jk_roster.shadows import Image, Level

        # A square beside a triangle. Both must be visible from +Z. A reversed
        # type 6 left an opening in DATA17 where the rider's chest should be.
        image = object.__new__(Image)
        image.base = 0
        points = [(0, 0), (1, 0), (1, 1), (0, 1), (2, 0)]
        commands = [(4, 128, 5, 0, 0), (6, 0, 1, 2, 3), (7, 1, 4, 2, 2), (3, 0, 0, 0, 0)]
        image.data = bytes(48) + b"".join(struct.pack("<5I", *cmd) for cmd in commands) + b"".join(
            struct.pack("<10f", x, y, 0, 0, x, y, 1, 1, 1, 1) for x, y in points)
        image.place = lambda at: 48 if at == 40 else None
        level = object.__new__(Level)
        level.image = image
        mesh = level.mesh(0)
        self.assertEqual(len(mesh.triangles), 3)
        for a, b, c in mesh.triangles:
            p, q, r = mesh.places[[a, b, c], :2]
            self.assertGreater((q[0] - p[0]) * (r[1] - p[1]) - (r[0] - p[0]) * (q[1] - p[1]), 0)

    def test_shoulder_seam_keeps_both_facing_directions_and_texture_corners(self):
        from jk_roster.bmd import AtlasPlacement, _split_part_into_mesh_chunks
        from jk_roster.types import TriFace

        # One side of the loader bridge has coincident faces. The shared
        # lighting normals point up even for the face that points down.
        tile = AtlasPlacement("bridge", 0, 0, 4, 8, 8, 8, False)
        vertices = [(0, 0, 0), (7, 0, 0), (0, 7, 0)]
        uvs = ((0., 0.), (1., 0.), (0., 1.))
        triangles = [TriFace((0, 1, 2), uvs, "bridge"), TriFace((0, 2, 1), (uvs[0], uvs[2], uvs[1]), "bridge")]
        args = (0x1008, vertices, [(0., 0., 1.)] * 3, triangles, {"bridge": tile})
        a, b, c = (0, 4, 8), (1, 11, 8), (2, 4, 15)
        ordinary = _split_part_into_mesh_chunks(*args)[0][-1][0]
        self.assertEqual(ordinary.corners, [a, b, c, a, b, c])
        bridge = _split_part_into_mesh_chunks(*args, preserve_winding=True)[0][-1][0]
        self.assertEqual(bridge.flags, 0x0B00)
        self.assertEqual(bridge.corners, [a, b, c, a, c, b])

    def test_back_visibility_comes_from_the_material_even_when_two_meshes_share_a_texture(self):
        from jk_roster.shadows import Image, Level

        # Two materials can point at the same texture. Their flags differ.
        image = object.__new__(Image)
        image.base = 0
        raw = bytearray(300)
        for index, flag in enumerate((0x0C, 0x1C)):
            struct.pack_into("<I", raw, 96 + index * 12, flag)
        struct.pack_into("<I", raw, 128 + 8, 1010)
        struct.pack_into("<5I5I5I", raw, 152, 4, 212, 1, 0, 0, 7, 0, 0, 0, 0, 3, 0, 0, 0, 0)
        image.data = bytes(raw)
        image.place = {36: 96, 40: 152, 80: 108, 84: 152, 104: 128, 116: 128}.get
        level = object.__new__(Level)
        level.image = image
        plain, cloth = level.mesh(0), level.mesh(44)
        self.assertEqual((plain.texture, cloth.texture), (1010, 1010))
        self.assertFalse(plain.double_sided)
        self.assertTrue(cloth.double_sided)

    def test_rim_joins_material_seams_and_leaves_a_closed_shell_alone(self):
        from jk_roster.figures import _expose_rims
        from jk_roster.sith import _Raw3doFace, _Raw3doMesh

        # The bottom face of the tetrahedron reuses the same three positions
        # under another material. The pouch is a separate open pair of triangles.
        verts = [(0., 0., 0.), (1., 0., 0.), (0., 1., 0.), (0., 0., 1.)]
        verts += verts[:3] + [(2., 0., 0.), (2., 1., 0.), (3., 1., 0.), (3., 0., 0.)]
        faces = [(4, 6, 5), (0, 1, 3), (1, 2, 3), (2, 0, 3), (7, 8, 9), (7, 9, 10)]
        raw = _Raw3doMesh(0, "hip", verts, [], [
            _Raw3doFace(int(i == 0), 1 if i == 1 else 0, 4, 0, 0, list(v), []) for i, v in enumerate(faces)])
        _expose_rims(raw)
        self.assertEqual([f.face_type for f in raw.faces], [0, 1, 0, 0, 1, 1])
        self.assertEqual([tuple(f.vert_idxs) for f in raw.faces], faces)

    def test_loader_caps_are_visible_from_both_sides_without_changing_the_mast(self):
        import numpy as np
        from jk_roster.figures import FIGURES, Loaded, _name

        # DATA22 reuses the plate texture on the mast. An inward-facing
        # shoulder cap next to an outward-facing one must survive culling.
        body = object.__new__(Loaded)
        body.figure = FIGURES["loader"]
        body.owner = body.figure.parts.split()
        body.joints = [SimpleNamespace(meshes=[]) for _ in body.owner]
        body.driver = {}
        body.scale = 1.0
        body.size = [1.0] * len(body.owner)
        body.places = body.places_at_zero = np.zeros((len(body.owner), 3))
        body.materials = {}
        body.meshes = {}
        body._first = {}
        for index, (joint, texture) in enumerate(((6, 32), (11, 32), (10, 647), (15, 647), (3, 647), (6, 643))):
            body.joints[joint].meshes.append(index)
            body.materials[_name(texture)] = SimpleNamespace(width=1, height=1)
            body._first[texture] = ((0, 0), (1, 1))
            body.meshes[index] = SimpleNamespace(texture=texture, double_sided=texture == 647,
                                                 triangles=[(0, 1, 2)], places=np.eye(3),
                                                 uvs=np.zeros((3, 2)))
        numbers = {key: i for i, key in enumerate(body.materials)}
        for joint, sides in ((6, [1, 0]), (11, [1]), (10, [1]), (15, [1]), (3, [0])):
            mesh = body._mesh("arm", [joint], np.eye(3), np.zeros(3), numbers, "body")
            self.assertEqual([face.face_type for face in mesh.faces], sides, joint)

    def test_shared_curve_in_pc_byte_order_even_when_the_other_order_is_finite(self):
        from jk_roster.shadows import Shadows
        source = object.__new__(Shadows)
        source._table = lambda pattern: 16
        source._program = SimpleNamespace(data=struct.pack("<ff", 1.25, -2.5), place=lambda location: 0)
        self.assertEqual(source.curve(0, 2).tolist(), [1.25, -2.5])
        source._program.data = struct.pack("<f", float("inf"))
        with self.assertRaisesRegex(ValueError, "curve"):
            source.curve(0, 1)

    def test_r2_keeps_the_trigger_even_if_a_display_takes_longer(self):
        from jk_roster import anim, sote
        from jk_roster.moves import BUTTON_TABLES
        from jk_roster.styles import Style

        # The old three frames contain the draw or put-away event on the middle frame.
        old = [anim.Frame((0, 0, 0), [(0, 0, 0)], [bits], root)
               for root, bits in [(1, 0), (2, 8), (4, 0)]]
        gesture = [anim.Frame((x, 0, 0), [(x, 0, 0)], [0]) for x in range(17)]
        style = object.__new__(Style)
        style.read = lambda *args: SimpleNamespace(frames=gesture)
        style.stand, style.sounds = mock.Mock(), mock.Mock()
        style.m = mock.Mock(moves={slot: SimpleNamespace(entry=bytes(120)) for slot in (80, 118)},
                            rows=list(range(32)), buttons=list(range(288)))
        style.m.library.movement.return_value = old
        sote._built_in(style, "idle", "gesture", "servo")
        self.assertEqual(style.m.rows[16:], style.m.rows[:16])
        for name, to in BUTTON_TABLES.items():
            if name.startswith("armed"):
                src = BUTTON_TABLES[name[6:] or "stand"]
                self.assertEqual(style.m.buttons[to:to + 24], style.m.buttons[src:src + 24])
        self.assertEqual([c.args[0] for c in style.m.change.call_args_list], [80, 118])
        for call in style.m.library.add.call_args_list:
            motion = call.args[0]
            self.assertEqual([(f.root[0], f.root_marks, f.marks) for f in motion],
                             [(0, 1, [0]), (8, 2, [8]), (16, 4, [0])])

    def test_short_fallbacks_do_not_assign_cues_to_voice_slots(self):
        from jk_roster.sote import SPECS
        voices = {spec.id: spec.voice_clips for spec in SPECS}
        self.assertEqual(voices["sote_boba"], {})
        for name in ("dash_rendar", "swoop_rider", "ig88"):
            self.assertEqual(set(voices[name]), set(range(8)))
            files = {path.lower() for clips in voices[name].values() for path in clips}
            self.assertTrue(files.isdisjoint({"hero.wav", "death2.wav"}))

    def test_impact_cues_follow_shadow_models_for_both_pain_slots(self):
        from jk_roster.sote import SPECS
        # Names on the PC CD, independent of the aliases in the two JK mods.
        pain = {
            "dash_rendar": "trprscrm4", "swoop_rider": "trprdie4", "loader_droid": "ex-tiny1",
            "snowtrooper": "trprdie1", "stormtrooper": "trprdie1", "coruscant_guard": "trprdie1",
            "sote_commando": "trprdie1", "ig88": "crunch2", "train_guard": "gardroar",
            "assassin_droid": "crunch1", "gladiator_droid": "crunch1", "wampa": "wamproar",
            "brown_wampa": "wamproar",
        }
        clips = {spec.id: spec.voice_clips for spec in SPECS}
        for name, sample in pain.items():
            with self.subTest(name=name):
                for slot in (3, 4):
                    self.assertEqual(clips[name][slot], [sample + ".wav"])
        self.assertNotEqual(clips["loader_droid"][3], clips["palace_droid"][3])
        self.assertEqual(clips["dash_rendar"][7], ["jump-1.wav"])

    def test_hinge_angles_take_the_short_way(self):
        import numpy as np
        from jk_roster.shadows import Animation, ONE, Track
        zero = np.zeros(1)
        track = Track(ONE, [np.array([350., 10.]), zero, zero], [np.array([0., 8.]), zero, zero])
        halfway = Animation("hinge", 2, 15., {101: track}).pose(.5)[101]
        np.testing.assert_allclose(halfway[:3], np.eye(3), atol=1e-8)
        self.assertEqual(list(halfway[3]), [4., 0., 0.])

    def test_bike_is_left_out_and_both_gloves_are_kept(self):
        import numpy as np
        from jk_roster.rider import dismount
        from jk_roster.shadows import Mesh, world

        def piece(surface, x, z):
            v = np.array([(x, 0, z), (x, 1, z), (x, 1, z + .1)])
            return Mesh(surface, v, v[:, :2], np.ones((3, 4)), [(0, 1, 2)])

        parts = [piece(96, 0, 6), piece(92, 0, 8), piece(1083, 0, 1)]
        for side in (-1, 1):
            parts.extend(piece(s, side, z) for s, z in [(95, 4), (94, 3), (91, 1), (90, 7), (89, 6), (91, 7)])
        names, joints, meshes = dismount(parts)
        self.assertTrue({"k_lhand", "k_rhand", "k_lfoot", "k_rfoot"} <= set(names))
        self.assertEqual(len(meshes), len(parts) - 1)
        self.assertNotIn(1083, {m.texture for m in meshes.values()})
        for part in ("k_rthigh", "k_lcalf", "k_rfoot", "k_lfoot"):
            self.assertTrue(all(meshes[k].double_sided for k in joints[names.index(part)].meshes))
        self.assertFalse(any(meshes[k].double_sided for k in joints[names.index("k_torso")].meshes))
        # Compare the distance between the anchors. Dismounting translates the whole mesh to the hips.
        heights = []
        for name in ("k_lhand", "k_rfoot"):
            n = names.index(name)
            heights.append(meshes[joints[n].meshes[0]].places[0, 2] + world(joints)[n][3, 2])
        self.assertAlmostEqual(heights[0] - heights[1], 6.)

    def test_waist_is_separate_only_where_present(self):
        from jk_roster.sith import _body_bones, JK_NODE_TO_TK_BONE
        nodes = {1: SimpleNamespace(name="k_waist")}
        sote = SimpleNamespace(source_game="sote")
        self.assertEqual(_body_bones(sote, nodes)[1], 0x1007)
        self.assertEqual(_body_bones(sote, nodes)[17], 0x1008)
        self.assertEqual(_body_bones(sote, {}), JK_NODE_TO_TK_BONE)
        self.assertNotIn(1, _body_bones(SimpleNamespace(source_game="mots"), nodes))

    def test_loose_cloth_keeps_its_own_rotation_on_the_exported_frame(self):
        from jk_roster import anim
        from jk_roster.sith import _body_bones, CLOTH_JOINT
        for clothing in ("k_cape", "k_skirt"):
            bones = _body_bones(SimpleNamespace(source_game="sote"), {18: SimpleNamespace(name=clothing)})
            self.assertEqual(bones[18], 0x1000 | CLOTH_JOINT)
        neutral = anim.turn_matrix((0, 0, 0))
        pose = anim.Pose({joint: neutral for joint in anim.TK_PARENT}, (0., 0., 0.))
        pose.local[CLOTH_JOINT] = anim.turn_matrix((105, -24, 12))
        out = anim.pose_frame(pose, 1., joints=CLOTH_JOINT + 1)
        self.assertEqual(out.turns[CLOTH_JOINT], (105, -24, 12))
        self.assertEqual(out.turns[8], (0, 0, 0))
        self.assertEqual(out.turns[0], (0, 0, 0))

    def test_slide_uses_absolute_rest_and_signed_c_rounding(self):
        from jk_roster.anim import Frame, Slide, decode_movement, encode_movement
        slide = Slide(21, 0, 18, 1, -29, -6144)
        self.assertEqual(struct.unpack("<HHhh", slide.pack()), (21 | 18 << 7 | 1 << 12, 0x4000, -29, -6144))
        frames = [Frame((0, 0, 0), [(0, 0, 0)] * 18 + [(0, n, 0)] + [(0, 0, 0)] * 4) for n in (0, 3, 3, -3, 0)]
        actual = decode_movement(encode_movement(frames, 23), 23, len(frames))
        self.assertEqual([slide.at(f) for f in actual], [-29, -33, -33, -25, -29])
        limited = Slide(21, 0, 18, 1, -29, -6144, (3, 100, 200))
        self.assertEqual(limited.pack()[:8], slide.pack())
        self.assertEqual(struct.unpack_from("<HHH", limited.pack(), 10), (0x4001, 100, 200))
        self.assertEqual([limited.at(actual[1], d) for d in (0, 100, 150, 200, 300)], [-29, -29, -30, -33, -33])
        self.assertEqual(limited.at(actual[3], 50), -25)
        with self.assertRaises(ValueError):
            Slide(12, 1, 18, 0, 0, 4096, (3, 100, 100)).pack()
        for fields in ((0, 0, 18, 1), (12, 3, 18, 0), (21, 0, 24, 1), (12, 1, 18, 3)):
            with self.assertRaises(ValueError):
                Slide(*fields, 0, 100).pack()

    def test_loader_routes_kick_to_plate_and_stops_on_release(self):
        from jk_roster.anim import Frame, STAY
        from jk_roster.loader import _contacts
        frames = [Frame((0, 0, 0), [(0, 0, 0)] * 23, [STAY] * 23) for _ in range(5)]
        frames[1].marks[3] = 10     # kick and trigger
        frames[2].marks[16] = 3    # both sides, left also has the weapon bit
        frames[3].marks[3] = 0
        frames[4].marks[16] = 1
        self.assertEqual(list(_contacts(frames)), [(0, 0), (1, 0), (1, 1), (0, 1), (0, 0)])
        self.assertEqual(frames[1].marks[3], 8)
        self.assertEqual([f.marks[13] for f in frames], [0, 2, 2, 0, 0])
        self.assertEqual([f.marks[16] for f in frames], [0, 0, 3, 3, 1])

    def test_the_loader_lifts_without_folding_the_pistons(self):
        import numpy as np
        from jk_roster.loader import TIP, rig
        from jk_roster.shadows import Joint, ONE, world
        joints = [Joint(i, i - 1, ONE.copy(), []) for i in range(18)]
        for i in (6, 11):
            joints[i].parent = 5
            for piece in range(i + 1, i + 5):
                joints[piece].parent = i
                joints[piece].matrix[3] = [-1 if i == 6 else 1, 0., -3.]
        names = ["-"] * 18
        names[7], names[10], names[12], names[15] = "k_rforearm", "k_rhand", "k_lforearm", "k_lhand"
        animations = rig(names, joints)
        for name, animation in animations.items():
            for frame in (0, 8, animation.frames - 1):
                placed = world(joints, animation.pose(frame))
                for arm, hand in ((7, "k_rhand"), (12, "k_lhand")):
                    with self.subTest(move=name, frame=frame, arm=arm):
                        self.assertAlmostEqual(np.linalg.norm(placed[names.index(hand)][3] - placed[arm][3]), TIP)
                        np.testing.assert_allclose(placed[arm + 3][:3], placed[arm][:3], atol=1e-8)

    def test_shadows_adds_its_own_fifteen_in_every_combination(self):
        from jk_roster.manifest import select_roster
        from jk_roster.sote import STYLES
        for jk, mots, total in [(False, False, 15), (True, False, 38), (False, True, 45), (True, True, 49)]:
            roster = select_roster(jk, mots, has_sote=True)
            self.assertEqual(len(roster), total)
            self.assertEqual(len({s.id for s in roster}), total)
            self.assertEqual({s.id for s in roster if s.source_game == "sote"}, set(STYLES))
        with self.assertRaisesRegex(ValueError, "--sote"):
            select_roster(True, True, ["swoop_rider"])


if __name__ == "__main__":
    unittest.main()
