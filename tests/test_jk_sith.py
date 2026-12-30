"""Synthetic unit tests for the clean-room JKDF2/MotS asset reader, manifest, audio, and TIM renderer.

Requires ZERO copyrighted game files: constructs synthetic GOB, CMP, MAT, 3DO,
and WAV payloads in memory / temporary directories to verify all invariants.
"""
from __future__ import annotations

import io
import math
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path

import extra_packages  # noqa: F401  (or skip)
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.jk_roster.audio import (
    DEFAULT_VOLUME,
    OWSF_MAGIC,
    OWSF_MODE_OVERLAY,
    OWSF_VERSION,
    TARGET_SAMPLE_RATE,
    build_owsf_voice_bin,
    decode_psx_adpcm,
    encode_psx_adpcm,
    pack_owsf_v1,
    read_wav_mono_f32,
    resample_pcm,
)
from tools.jk_roster.manifest import ROSTER_SPECS, select_roster
from tools.jk_roster.portraits import (
    HOLO_FRAME_TIM_SIZE,
    HOLO_TIM_SIZE,
    PORTRAIT_TIM_SIZE,
    STRIP_TIM_SIZE,
    render_fighter_tims,
)
from tools.jk_roster.sith import (
    GobArchive,
    SithAssets,
    decode_mat,
    jk_to_tk,
    load_jk_model,
    load_jk_model_world_pose,
    parse_3do,
    parse_cmp,
)
from tools.jk_roster.types import HOLO_CLUT_16, FighterSpec


def _make_gob(members: dict[str, bytes]) -> bytes:
    """Build a valid GOB v2.0 archive in memory."""
    body = bytearray(b"GOB " + struct.pack("<II", 20, 0))
    toc = []
    for name, data in members.items():
        off = len(body)
        body.extend(data)
        toc.append((off, len(data), name.encode("latin1")))
    dir_off = len(body)
    struct.pack_into("<I", body, 8, dir_off)
    body.extend(struct.pack("<I", len(toc)))
    for off, length, raw_name in toc:
        body.extend(struct.pack("<II128s", off, length, raw_name[:127]))
    return bytes(body)


def _make_cmp() -> bytes:
    """Build a valid v0x1E Sith CMP with distinct deterministic RGB colors."""
    hdr = struct.pack("<4sii52s", b"CMP ", 0x1E, 0, b"\x00" * 52)
    pal = bytearray(256 * 3)
    for i in range(256):
        pal[i * 3] = (i * 5) & 0xFF
        pal[i * 3 + 1] = (i * 11 + 37) & 0xFF
        pal[i * 3 + 2] = (i * 17 + 91) & 0xFF
    pal[92 * 3 : 92 * 3 + 3] = bytes((23, 27, 35))
    return hdr + bytes(pal) + (b"\x00" * (64 * 256))


def _make_mat_color(color_idx: int) -> bytes:
    hdr = struct.pack("<4siIii", b"MAT ", 0x32, 0, 1, 0)
    ci = struct.pack("<14I", 0, 8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    rec = struct.pack("<6i", 0, color_idx, 0, 0, 0, 0)
    return hdr + ci + rec


def _make_mat_texture(width: int, height: int, indices: bytes, *, color_idx: int = 10) -> bytes:
    assert len(indices) == width * height
    hdr = struct.pack("<4siIii", b"MAT ", 0x32, 2, 1, 1)
    ci = struct.pack("<14I", 0, 8, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    rec = struct.pack("<10i", 8, color_idx, 0, 0, 0, 0, 0, 0, 0, 0)
    mip = struct.pack("<6i", width, height, 0, 0, 0, 1)
    return hdr + ci + rec + mip + indices


def _make_wav(freq_hz: float, duration_s: float, sample_rate: int = 22050) -> bytes:
    n = int(round(duration_s * sample_rate))
    t = np.arange(n, dtype=np.float64) / sample_rate
    # Modulated sine envelope to exercise non-trivial ADPCM prediction.
    env = np.sin(np.pi * np.clip(t / max(duration_s, 1e-6), 0.0, 1.0))
    sig = (0.75 * env * np.sin(2.0 * math.pi * freq_hz * t) * 32767.0).astype("<i2")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(sig.tobytes())
    return buf.getvalue()


def _make_synthetic_ky_3do() -> bytes:
    """Build a synthetic 18-node ky.3do exercising all parser & conversion edge cases:
    - Non-zero baked HIERARCHYDEF rotations (like ky.3do)
    - Empty k_rhand (node 12) + meshed k_lhand (node 6) to verify right-hand mirroring
    - GEO==0 NotDrawn face (like kyrm.3do)
    - GEO==3 Solid face referencing MatType.Color (like aabdbot.mat)
    - Double-sided face (type=0x1)
    - 5-gon face + tiled UV spanning U in [0..2.0] and negative V in [-32..0]
    """
    # Small quad box helper (6 verts, 2 tris + 1 quad) for limb placeholders
    def box_mesh(midx: int, name: str, sx: float, sy: float, sz: float, extra_faces: str = "") -> str:
        return f"""
MESH {midx}
NAME {name}
RADIUS 0.02
GEOMETRYMODE 4
LIGHTINGMODE 3
TEXTUREMODE 1
VERTICES 4
0: {-sx:.5f} {-sy:.5f} {0.0:.5f} 0.0
1: {+sx:.5f} {-sy:.5f} {0.0:.5f} 0.0
2: {+sx:.5f} {+sy:.5f} {sz:.5f} 0.0
3: {-sx:.5f} {+sy:.5f} {sz:.5f} 0.0
TEXTURE VERTICES 4
0: 0.0 0.0
1: 16.0 0.0
2: 16.0 -16.0
3: 0.0 -16.0
FACES {1 + (len(extra_faces.splitlines()) if extra_faces else 0)}
0: 0 0x0 4 3 1 0.0 4 0,0 1,1 2,2 3,3
{extra_faces}
"""

    # Head mesh (mesh 7) tests:
    # face 0: 5-gon with tiled U in [0..32] on 16x16 mat (U in [0..2.0]) -> must split into 2 tiles!
    # face 1: GEO=0 NotDrawn -> must be skipped!
    # face 2: GEO=3 Solid aabdbot.mat -> must map to solid color!
    # face 3: Double-sided (0x1) textured tri
    head_mesh = """
MESH 7
NAME k_head
RADIUS 0.02
GEOMETRYMODE 4
LIGHTINGMODE 3
TEXTUREMODE 1
VERTICES 5
0: -0.008 0.008 0.000 0.0
1:  0.008 0.008 0.000 0.0
2:  0.010 0.008 0.012 0.0
3:  0.000 0.008 0.020 0.0
4: -0.010 0.008 0.012 0.0
TEXTURE VERTICES 7
0:  0.0   0.0
1: 32.0   0.0
2: 32.0 -12.0
3: 16.0 -16.0
4:  0.0 -12.0
5: 16.0  -6.0
6:  8.0  -4.0
FACES 4
0: 0 0x0 4 3 1 0.0 5   0,  0   1,  1   2,  2   3,  3   4,  4
1: 0 0x0 0 3 1 0.0 3   0,  5   1,  6   2,  2
2: 1 0x0 3 3 1 0.0 3   0,  0   1,  1   3,  3
3: 0 0x1 4 3 1 0.0 3   0,  6   2,  5   4,  4
"""

    # Left hand mesh (mesh 10): asymmetric box so X-mirroring into k_rhand is verifiable!
    lhand_mesh = """
MESH 10
NAME k_lhand
RADIUS 0.01
GEOMETRYMODE 4
LIGHTINGMODE 3
TEXTUREMODE 1
VERTICES 4
0: -0.004 -0.003  0.000 0.0
1:  0.002 -0.003  0.000 0.0
2:  0.002  0.004 -0.011 0.0
3: -0.004  0.004 -0.011 0.0
TEXTURE VERTICES 4
0: 0.0 0.0
1: 16.0 0.0
2: 16.0 -16.0
3: 0.0 -16.0
FACES 2
0: 0 0x0 4 3 1 0.0 3 0,0 1,1 2,2
1: 0 0x0 4 3 1 0.0 3 0,0 2,2 3,3
"""

    # Empty right hand mesh (mesh 15) — identical to all 30 stock MP 3DOs!
    rhand_mesh = """
MESH 15
NAME k_rhand
RADIUS 0.0
GEOMETRYMODE 4
LIGHTINGMODE 3
TEXTUREMODE 1
VERTICES 0
TEXTURE VERTICES 0
FACES 0
"""

    meshes = [
        box_mesh(0, "k_torso", 0.015, 0.010, 0.040),
        box_mesh(1, "k_neck", 0.005, 0.005, 0.008),
        box_mesh(2, "k_rshouldr", 0.006, 0.006, -0.032),
        box_mesh(3, "k_rforearm", 0.005, 0.005, -0.028),
        box_mesh(4, "k_rcalf", 0.006, 0.006, -0.046),
        box_mesh(5, "k_rfoot", 0.006, 0.010, -0.008),
        box_mesh(6, "k_lshouldr", 0.006, 0.006, -0.032),
        head_mesh,
        box_mesh(8, "k_lcalf", 0.006, 0.006, -0.046),
        box_mesh(9, "k_lforearm", 0.005, 0.005, -0.028),
        lhand_mesh,
        box_mesh(11, "k_lfoot", 0.006, 0.010, -0.008),
        box_mesh(12, "k_hip", 0.014, 0.010, 0.015),
        box_mesh(13, "k_rthigh", 0.007, 0.007, -0.045),
        box_mesh(14, "k_lthigh", 0.007, 0.007, -0.045),
        rhand_mesh,
    ]

    text = f"""# Synthetic ky.3do for clean-room unit test
SECTION: HEADER
3DO 2.1

SECTION: MODELRESOURCE
MATERIALS 2
0: testtex.mat
1: aabdbot.mat

SECTION: GEOMETRYDEF
RADIUS 0.173
INSERT OFFSET 0.0 0.0 0.120
GEOSETS 1
GEOSET 0
MESHES 16
{"".join(meshes)}

SECTION: HIERARCHYDEF
HIERARCHY NODES 18
0:  0x0 0x10 -1 -1  2 -1 2  0.00000  0.00000  0.00000   0.00   0.00   0.00  0.0 0.0 0.0 $$$dummy
1:  0x0 0x01 -1  0 17 -1 1  0.00005  0.00133 -0.13794   0.00   0.00   0.00  0.0 0.0 0.0 $$$dummy
2:  0x0 0x10 12  0  8  1 2  0.00000  0.00133 -0.01783   0.00   0.00   0.00  0.0 0.0 0.0 k_hip
3:  0x0 0x20  8  8  4 -1 1 -0.00282  0.00021 -0.04688 -30.00   0.00   0.00  0.0 0.0 0.0 k_lcalf
4:  0x0 0x20 11  3 -1 -1 0 -0.00001  0.00340 -0.04711  10.00   0.00   0.00  0.0 0.0 0.0 k_lfoot
5:  0x0 0x02  9  7  6 -1 1 -0.01125  0.00007 -0.03263  44.09  35.31 -30.42  0.0 0.0 0.0 k_lforearm
6:  0x0 0x02 10  5 -1 -1 0 -0.00197  0.00345 -0.02810   0.00   0.00   0.00  0.0 0.0 0.0 k_lhand
7:  0x0 0x02  6 17  5 -1 1 -0.01941 -0.00554  0.03628  13.45 -26.14   3.32  0.0 0.0 0.0 k_lshouldr
8:  0x0 0x20 14  2  3 14 1 -0.00852  0.00088 -0.00067  20.00   0.00   0.00  0.0 0.0 0.0 k_lthigh
9:  0x0 0x40  4 14 10 -1 1  0.00301  0.00021 -0.04612 -30.00   0.00   0.00  0.0 0.0 0.0 k_rcalf
10: 0x0 0x40  5  9 -1 -1 0 -0.00025  0.00340 -0.04748  10.00   0.00   0.00  0.0 0.0 0.0 k_rfoot
11: 0x0 0x04  3 13 12 -1 1  0.01097  0.00007 -0.03375  51.26  -0.70  15.58  0.0 0.0 0.0 k_rforearm
12: 0x0 0x04 15 11 -1 -1 0  0.00163  0.00339 -0.02800   0.00   0.00   0.00  0.0 0.0 0.0 k_rhand
13: 0x0 0x04  2 17 11 -1 1  0.01997 -0.00563  0.03656  12.20   5.42  -1.32  0.0 0.0 0.0 k_rshouldr
14: 0x0 0x40 13  2  9 -1 1  0.00874  0.00088 -0.00142  20.00   0.00   0.00  0.0 0.0 0.0 k_rthigh
15: 0x0 0x08  7 16 -1 -1 0  0.00000  0.00060  0.00576   0.00   0.00   0.00  0.0 0.0 0.0 k_head
16: 0x0 0x08  1 17 15 -1 1  0.00000 -0.00502  0.04416   0.00   0.00   0.00  0.0 0.0 0.0 k_neck
17: 0x0 0x01  0  1 16 -1 3 -0.00009  0.00065  0.13186 -10.00   0.00   0.00  0.0 0.0 0.0 k_torso
"""
    return text.encode("ascii")


class TestManifest(unittest.TestCase):
    def test_34_fighters_and_zero_tk_overlaps(self) -> None:
        self.assertEqual(len(ROSTER_SPECS), 34)
        jk = [s for s in ROSTER_SPECS if s.source_game == "jkdf2"]
        mots = [s for s in ROSTER_SPECS if s.source_game == "mots"]
        self.assertEqual(len(jk), 23)
        self.assertEqual(len(mots), 11)

        # Unique IDs, unique 3DOs, display names <= 14 chars, valid templates (no `th`).
        ids = {s.id for s in ROSTER_SPECS}
        self.assertEqual(len(ids), 34)
        valid_templates = {"hs", "al", "ch", "ho", "ls", "bf", "le", "dv"}
        forbidden_3dos = {
            "kyluke.3do", "kydarth.3do", "kymj.3do", "kydm.3do",
            "kyh4.3do", "kym13.3do", "kya15.3do",
            "kyt0.3do", "kyu0.3do", "kyv0.3do", "kyw0.3do", "kyx0.3do", "kyy0.3do",
        }
        forbidden_names = {
            "LUKE SKYWALKER", "DARTH VADER", "MARA JADE", "BOBA FETT",
            "JODO KAST", "STORMTROOPER", "TUSKEN", "HOAR", "HAN SOLO",
            "PRINCESS LEIA", "CHEWBACCA", "THOK", "ARDEN LYN",
        }
        for spec in ROSTER_SPECS:
            self.assertLessEqual(len(spec.name), 14, f"Name too long: {spec.name}")
            self.assertEqual(spec.name, spec.name.upper())
            self.assertIn(spec.template, valid_templates)
            self.assertNotIn(spec.model_3do.lower(), forbidden_3dos)
            self.assertNotIn(spec.name, forbidden_names)
            self.assertEqual(set(spec.voice_clips.keys()), set(range(8)))
            if spec.template in ("ls", "dv"):
                self.assertIsNotNone(spec.saber_rgb)

        bossk = next(s for s in ROSTER_SPECS if s.id == "bossk")
        self.assertEqual(bossk.template, "ch")
        self.assertAlmostEqual(bossk.scale_mul, 1.07)

    def test_select_roster_modes(self) -> None:
        self.assertEqual(len(select_roster(True, False)), 23)
        self.assertEqual(len(select_roster(False, True)), 30)
        self.assertEqual(len(select_roster(True, True)), 34)
        self.assertEqual(len(select_roster(False, False)), 0)
        sub = select_roster(True, True, ["kyle_katarn", "scout_trooper"])
        self.assertEqual([s.id for s in sub], ["kyle_katarn", "scout_trooper"])
        with self.assertRaises(ValueError):
            select_roster(True, False, ["scout_trooper"])
        with self.assertRaises(ValueError):
            select_roster(True, True, ["not_a_real_fighter"])


class TestSithReaderAndConversion(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        res_dir = self.root / "Resource"
        res_dir.mkdir()

        tex_px = bytes((i % 200) for i in range(16 * 16))
        res2_gob = _make_gob({
            r"misc\cmp\uicolormap.cmp": _make_cmp(),
            r"3do\ky.3do": _make_synthetic_ky_3do(),
            r"3do\mat\testtex.mat": _make_mat_texture(16, 16, tex_px),
            r"3do\mat\aabdbot.mat": _make_mat_color(92),
        })
        res1_gob = _make_gob({
            r"sound\atk.wav": _make_wav(440.0, 0.40, 22050),
            r"voice\hurt.wav": _make_wav(260.0, 0.55, 22050),
            r"voice\ko.wav": _make_wav(180.0, 0.90, 22050),
        })
        (res_dir / "Res2.gob").write_bytes(res2_gob)
        (res_dir / "Res1hi.gob").write_bytes(res1_gob)

        self.spec = FighterSpec(
            id="test_kyle",
            name="TEST KYLE",
            group="JKDF2",
            source_game="jkdf2",
            model_3do="ky.3do",
            template="ls",
            scale_mul=1.0,
            ambient_rgb=(24, 24, 28),
            alt_tint_rgb=(190, 220, 255),
            saber_rgb=(255, 224, 40),
            flags=0x07,
            snd_primary="ky.snd",
            snd_game="jkdf2",
            voice_clips={
                0: ["sound/atk.wav"],
                1: ["sound/atk.wav"],
                2: ["voice/ko.wav"],
                3: ["voice/hurt.wav"],
                4: ["voice/hurt.wav"],
                5: ["voice/ko.wav"],
                6: ["voice/ko.wav"],
                7: ["sound/atk.wav"],
            },
        )

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_gob_cmp_mat_decode(self) -> None:
        with GobArchive(self.root / "Resource" / "Res2.gob") as gob:
            self.assertTrue(gob.has("3do/ky.3do"))
            self.assertTrue(gob.has(r"3DO\MAT\TESTTEX.MAT"))
            cmp_rgb = parse_cmp(gob.read("misc/cmp/uicolormap.cmp"))
            self.assertEqual(len(cmp_rgb), 768)

            solid = decode_mat(gob.read("3do/mat/aabdbot.mat"), cmp_rgb, "aabdbot.mat")
            self.assertTrue(solid.is_solid)
            self.assertEqual((solid.width, solid.height), (4, 4))
            self.assertEqual(solid.rgba[:4], bytes((23, 27, 35, 255)))

            tex = decode_mat(gob.read("3do/mat/testtex.mat"), cmp_rgb, "testtex.mat")
            self.assertFalse(tex.is_solid)
            self.assertEqual((tex.width, tex.height), (16, 16))
            self.assertEqual(len(tex.rgba), 16 * 16 * 4)

    def test_3do_load_zero_rot_uv_clip_rhand_mirror_and_tpose(self) -> None:
        with SithAssets(jkdf2_dir=self.root) as assets:
            model = load_jk_model(assets, self.spec)

        # 16 meshed TK bones (0x1000..0x1010 excluding empty 0x1007 WAIST).
        self.assertEqual(len(model.parts), 16)
        self.assertNotIn(0x1007, model.parts)

        # Right hand (0x100D) mirrored cleanly from left hand (0x1010)!
        rhand = model.parts[0x100D]
        lhand = model.parts[0x1010]
        self.assertGreater(len(rhand.verts), 0)
        self.assertEqual(len(rhand.verts), len(lhand.verts))
        self.assertEqual(len(rhand.tris), len(lhand.tris))

        # Head (0x100A): GEO=0 skipped, GEO=3 solid kept, tiled U in [0..2.0] clipped into [0,1]!
        head = model.parts[0x100A]
        self.assertTrue(any(t.mat_name == "aabdbot.mat" for t in head.tris))
        self.assertTrue(any(t.double_sided for t in head.tris))
        # Tiled 5-gon (U in [0..2.0]) splits across U=1.0 -> strictly more than 3 tris for that face.
        tex_head_tris = [t for t in head.tris if t.mat_name == "testtex.mat" and not t.double_sided]
        self.assertGreater(len(tex_head_tris), 3)
        for part in model.parts.values():
            for tri in part.tris:
                for u, v in tri.uvs:
                    self.assertGreaterEqual(u, 0.0)
                    self.assertLessEqual(u, 1.0)
                    self.assertGreaterEqual(v, 0.0)
                    self.assertLessEqual(v, 1.0)
            for nx, ny, nz in part.normals:
                length = math.sqrt(nx * nx + ny * ny + nz * nz)
                self.assertAlmostEqual(length, 1.0, places=4)

        # Verify T-pose arm joints align horizontally along -X (right) and +X (left)!
        ru = model.parts[0x100B]
        self.assertIsNotNone(ru.jk_child_joint_world_m)
        dx_r = ru.jk_child_joint_world_m[0] - ru.jk_joint_world_m[0]
        dy_r = ru.jk_child_joint_world_m[1] - ru.jk_joint_world_m[1]
        self.assertLess(dx_r, -0.30)
        self.assertAlmostEqual(dy_r, 0.0, places=3)

        lu = model.parts[0x100E]
        self.assertIsNotNone(lu.jk_child_joint_world_m)
        dx_l = lu.jk_child_joint_world_m[0] - lu.jk_joint_world_m[0]
        dy_l = lu.jk_child_joint_world_m[1] - lu.jk_joint_world_m[1]
        self.assertGreater(dx_l, 0.30)
        self.assertAlmostEqual(dy_l, 0.0, places=3)

        # Verify baked ky.3do rotations were zeroed (feet grounded at Y ≈ 0, height ~1.7-1.9 m).
        self.assertGreater(model.height_m, 1.3)
        self.assertGreater(model.pelvis_y_m, 0.8)

    def test_axis_transform_determinant_positive(self) -> None:
        e1 = jk_to_tk(1.0, 0.0, 0.0)
        e2 = jk_to_tk(0.0, 1.0, 0.0)
        e3 = jk_to_tk(0.0, 0.0, 1.0)
        det = float(np.linalg.det(np.array([e1, e2, e3])))
        self.assertAlmostEqual(det, 1.0, places=6)

    def test_audio_adpcm_and_owsf_v1(self) -> None:
        # Round-trip ADPCM quality & exact retail framing test
        wav = _make_wav(520.0, 0.25, 11025)
        pcm_f32, sr = read_wav_mono_f32(wav)
        self.assertEqual(sr, 11025)
        pcm_i16 = np.clip(np.rint(pcm_f32 * 32767.0), -32768, 32767).astype(np.int16)
        adpcm = encode_psx_adpcm(pcm_i16)
        self.assertEqual(len(adpcm) % 16, 0)
        self.assertEqual(adpcm[0:16], b"\x00" * 16)
        self.assertEqual(adpcm[17], 0x04)
        self.assertEqual(adpcm[-15], 0x07)
        self.assertEqual(adpcm[-16:], b"\x00\x07" + b"\x77" * 14)
        self.assertEqual(adpcm[-31], 0x01)

        decoded = np.array(decode_psx_adpcm(adpcm)[28 : 28 + len(pcm_i16)], dtype=np.float64)
        orig = pcm_i16.astype(np.float64)
        mse = float(np.mean((orig - decoded) ** 2))
        sig_pow = float(np.mean(orig ** 2))
        snr_db = 10.0 * math.log10(sig_pow / max(mse, 1e-9))
        self.assertGreater(snr_db, 24.0)

        # Full OWSF v1 build within tight budget
        with SithAssets(jkdf2_dir=self.root) as assets:
            owsf = build_owsf_voice_bin(assets, self.spec, budget_bytes=20000)

        magic, ver, mode, count, adpcm_bytes = struct.unpack_from("<4sIIII", owsf, 0)
        self.assertEqual(magic, OWSF_MAGIC)
        self.assertEqual(ver, OWSF_VERSION)
        self.assertEqual(mode, OWSF_MODE_OVERLAY)
        self.assertEqual(count, 8)
        self.assertLessEqual(adpcm_bytes, 20000)
        self.assertEqual(adpcm_bytes % 16, 0)
        self.assertEqual(len(owsf), 20 + count * 20 + adpcm_bytes)
        for idx in range(count):
            slot_id, off, size, vol, rate = struct.unpack_from("<IIIII", owsf, 20 + idx * 20)
            self.assertEqual(slot_id, idx)
            self.assertEqual(off % 16, 0)
            self.assertEqual(size % 16, 0)
            self.assertEqual(vol, DEFAULT_VOLUME)
            self.assertEqual(rate, TARGET_SAMPLE_RATE)

    def test_portraits_and_hologram_tim_contracts(self) -> None:
        with SithAssets(jkdf2_dir=self.root) as assets:
            world_model = load_jk_model_world_pose(assets, self.spec)

        tims = render_fighter_tims(world_model, self.spec)
        self.assertEqual(
            set(tims.keys()),
            {"strip.tim", "strip2.tim", "portrait.tim", "portrait2.tim", "holo.tim"},
        )

        # Strip TIMs: 1,568 B, 8bpp, ALL 256 CLUT entries stp=1.
        for key in ("strip.tim", "strip2.tim"):
            blob = tims[key]
            self.assertEqual(len(blob), STRIP_TIM_SIZE)
            magic, flags = struct.unpack_from("<II", blob, 0)
            self.assertEqual((magic, flags), (0x10, 0x09))
            clut = struct.unpack_from("<256H", blob, 20)
            self.assertTrue(all((c & 0x8000) != 0 for c in clut))

        # Portrait TIMs: 10,784 B, 8bpp, CLUT[0]=0x8000, CLUT[1..255] stp=0 & non-zero.
        for key in ("portrait.tim", "portrait2.tim"):
            blob = tims[key]
            self.assertEqual(len(blob), PORTRAIT_TIM_SIZE)
            magic, flags = struct.unpack_from("<II", blob, 0)
            self.assertEqual((magic, flags), (0x10, 0x09))
            clut = struct.unpack_from("<256H", blob, 20)
            self.assertEqual(clut[0], 0x8000)
            self.assertTrue(all((c & 0x8000) == 0 and c != 0 for c in clut[1:]))

        # Hologram TIM: 10 x 2,064 B = 20,640 B, 4bpp, exact HOLO_CLUT_16, non-empty foreground.
        holo = tims["holo.tim"]
        self.assertEqual(len(holo), HOLO_TIM_SIZE)
        for frame in range(10):
            chunk = holo[frame * HOLO_FRAME_TIM_SIZE : (frame + 1) * HOLO_FRAME_TIM_SIZE]
            magic, flags = struct.unpack_from("<II", chunk, 0)
            self.assertEqual((magic, flags), (0x10, 0x08))
            clut = struct.unpack_from("<16H", chunk, 20)
            self.assertEqual(clut, HOLO_CLUT_16)
            pix = chunk[64:]
            self.assertEqual(len(pix), 2000)
            # Confirm character actually rendered (not all 0xFF background index 15!).
            self.assertTrue(any(b != 0xFF for b in pix))


if __name__ == "__main__":
    unittest.main()
