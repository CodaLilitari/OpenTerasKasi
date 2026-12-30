"""Synthetic clean-room unit tests for jk_roster BMD, shadow, texpack & CLI formatting.

Uses exclusively procedural synthetic meshes/textures — requires ZERO retail
Teras Kasi, JKDF2, or MotS game files.
"""
from __future__ import annotations

import math
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

import extra_packages  # noqa: F401  (or skip)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from import_jk_roster import format_roster_tsv  # noqa: E402
from jk_roster import bmd  # noqa: E402
from jk_roster.bmd import (  # noqa: E402
    BODY_TREE_CHILDREN,
    build_fighter_bmds,
    build_saber_clut,
    fit_skeleton,
    pack_bmd_normal,
    pack_vert_triplet,
    quantize_mat_to_4bpp,
    rgb8_to_psx16,
    tint_clut16,
    unpack_bmd_normal,
    validate_bmd,
)
from jk_roster.texpack import (  # noqa: E402
    TextureAliases,
    compute_vram_tex_hash_4bpp,
    emit_fighter_texpack,
    encode_png_rgba,
    fnv1a_64,
)
from jk_roster.tk_disc import (  # noqa: E402
    BODY_BONE_IDS,
    ParsedBmdNode,
    ParsedPolyGroup,
    TemplateRig,
    TemplateWeaponTile,
    parse_bmd_bytes,
)
from jk_roster.types import (  # noqa: E402
    BMD_MAX_SIZE,
    BMD_MAX_VERTS_PER_NODE,
    SHADOW_MAX_SIZE,
    FighterSpec,
    LoadedJkModel,
    MatTexture,
    MeshPart,
    TriFace,
)


def _make_synthetic_rig(template: str = "ls") -> TemplateRig:
    """Build a synthetic humanoid TemplateRig matching retail bone hierarchy & weapon layout."""
    bone_pos: dict[int, tuple[int, int, int]] = {
        0x1000: (0, 1720, 0),
        0x1001: (-146, 1, 0),
        0x1002: (-3, -730, 33),
        0x1003: (3, -719, -126),
        0x1004: (146, 1, 0),
        0x1005: (3, -730, 33),
        0x1006: (-3, -719, -126),
        0x1007: (0, 293, 25),
        0x1008: (0, -2, -3),
        0x1009: (-4, 741, -11),
        0x100A: (4, 192, 4),
        0x100B: (-318, 636, -21),
        0x100C: (-549, 18, -3),
        0x100D: (-461, 0, 89),
        0x100E: (318, 636, -21),
        0x100F: (549, 18, -3),
        0x1010: (461, 0, 89),
    }
    bone_world: dict[int, tuple[int, int, int]] = {}

    def calc_world(bid: int, pw: tuple[int, int, int]) -> None:
        p = bone_pos[bid]
        w = (pw[0] + p[0], pw[1] + p[1], pw[2] + p[2])
        bone_world[bid] = w
        for ch in BODY_TREE_CHILDREN[bid]:
            calc_world(ch, w)

    calc_world(0x1000, (0, 0, 0))

    # Synthetic lightsaber hilt (0x1011) + crossed-plane blade (0x1014) + collision markers
    hilt_verts = [(-20, -20, -100), (20, -20, -100), (0, 20, 100)]
    hilt_norms = [pack_bmd_normal(0.0, 1.0, 0.0)] * 3
    hilt_grp = ParsedPolyGroup(flags=0x0B00, num_polys=1, num_indices=3, corners=[(0, 0, 64), (1, 31, 64), (2, 16, 95)])

    blade_verts = [
        (-80, 0, 120), (80, 0, 120), (-80, 0, 1600),
        (80, 0, 1600), (0, 0, 120), (0, 0, 1600),
    ]
    blade_norms = [pack_bmd_normal(0.0, 1.0, 0.0)] * 6
    blade_grp = ParsedPolyGroup(
        flags=0x6D00,
        num_polys=1,
        num_indices=4,
        corners=[(0, 64, 128), (1, 127, 128), (2, 64, 167), (3, 127, 167)],
    )

    col1 = ParsedBmdNode(0x1012, (-20, 0, 770), 0, 0, 0, 0, [], [], [], [])
    col2 = ParsedBmdNode(0x1013, (-30, 0, 1610), 0, 0, 0, 0, [], [], [], [])
    blade = ParsedBmdNode(0x1014, (0, 0, 0), 0, 0, 0, 9, blade_verts, blade_norms, [blade_grp], [col1, col2])
    hilt = ParsedBmdNode(0x1011, (-150, 0, 76), 0, 0, 0, 4, hilt_verts, hilt_norms, [hilt_grp], [blade])

    hilt_tile = TemplateWeaponTile(
        orig_tpage=0,
        orig_clut=4,
        u0=0,
        v0=64,
        width=32,
        height=32,
        indices_4bpp=bytes([1] * (32 * 32)),
        clut16=tuple(rgb8_to_psx16(i * 16, i * 16, i * 16) for i in range(16)),
        rgba=bytes([128, 128, 128, 255] * (32 * 32)),
    )
    blade_tile = TemplateWeaponTile(
        orig_tpage=0,
        orig_clut=9,
        u0=64,
        v0=128,
        width=64,
        height=40,
        indices_4bpp=bytes([9] * (64 * 40)),
        clut16=build_saber_clut((64, 160, 255)),
        rgba=bytes([248, 248, 248, 255] * (64 * 40)),
    )

    return TemplateRig(
        template=template,
        wsf_id=5,
        bone_pos=bone_pos,
        bone_world=bone_world,
        bone_bboxes={},
        attachments={0x100D: [hilt]},
        weapon_tiles={(0, 4): hilt_tile, (0, 9): blade_tile},
        wsf_voice_budget=64992,
        wsf_sfx_count=7,
    )


# Where a made-up fighter has its joints: metres, feet at 0, facing +z.
_JOINTS: dict[int, tuple[float, float, float]] = {
    0x1000: (0.0, 1.0, 0.0),
    0x1001: (-0.09, 0.99, 0.0), 0x1002: (-0.11, 0.53, 0.01), 0x1003: (-0.11, 0.07, 0.04),
    0x1004: (0.09, 0.99, 0.0), 0x1005: (0.11, 0.53, 0.01), 0x1006: (0.11, 0.07, 0.04),
    0x1008: (0.0, 1.12, 0.0),
    0x1009: (0.0, 1.55, -0.05), 0x100A: (0.0, 1.61, -0.04),
    0x100B: (-0.2, 1.48, -0.05), 0x100C: (-0.55, 1.48, -0.05), 0x100D: (-0.83, 1.48, -0.05),
    0x100E: (0.2, 1.48, -0.05), 0x100F: (0.55, 1.48, -0.05), 0x1010: (0.83, 1.48, -0.05),
}


def _make_box_part(
    bone_id: int,
    mat_name: str,
    hx: float = 0.06,
    hy: float = 0.15,
    hz: float = 0.06,
    subdiv_rings: int = 1,
    extra_mat: str | None = None,
) -> MeshPart:
    """Create a closed synthetic cylinder/box MeshPart; large subdiv_rings tests >66-vert split."""
    verts: list[tuple[float, float, float]] = []
    norms: list[tuple[float, float, float]] = []
    tris: list[TriFace] = []
    segs = 8
    for r in range(subdiv_rings + 1):
        y = -hy * (r / subdiv_rings)
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            cx, cz = math.cos(ang), math.sin(ang)
            verts.append((cx * hx, y, cz * hz))
            norms.append((cx, 0.0, cz))
    for r in range(subdiv_rings):
        for s in range(segs):
            ns = (s + 1) % segs
            i0 = r * segs + s
            i1 = r * segs + ns
            i2 = (r + 1) * segs + s
            i3 = (r + 1) * segs + ns
            mn = extra_mat if (extra_mat is not None and r % 2 == 1) else mat_name
            tris.append(TriFace((i0, i1, i2), ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)), mn, False))
            tris.append(TriFace((i1, i3, i2), ((1.0, 0.0), (1.0, 1.0), (0.0, 1.0)), mn, False))
    return MeshPart(
        jk_node_idx=bone_id & 0xFF,
        jk_node_name=f"part_{bone_id:04x}",
        tk_bone_id=bone_id,
        verts=verts,
        normals=norms,
        tris=tris,
        jk_joint_world_m=_JOINTS[bone_id],
        jk_child_joint_world_m=(_JOINTS[bone_id][0], _JOINTS[bone_id][1] - hy, _JOINTS[bone_id][2]),
    )


def _make_gradient_mat(name: str, w: int, h: int, n_colors: int = 64) -> MatTexture:
    rgba = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            idx = (y * w + x) % n_colors
            r = (idx * 37) % 256
            g = (idx * 73 + 20) % 256
            b = (idx * 113 + 40) % 256
            o = (y * w + x) * 4
            rgba[o : o + 4] = bytes((r, g, b, 255))
    return MatTexture(name=name, width=w, height=h, rgba=bytes(rgba), is_solid=False)


class TestJkBmd(unittest.TestCase):
    def test_soa_vertex_triplet_packing(self) -> None:
        v0 = (-1234, 5678, -90)
        v1 = (32767, -32768, 42)
        v2 = (0, -1, 1024)
        raw = pack_vert_triplet(v0, v1, v2)
        self.assertEqual(len(raw), 20)
        w0, w1, w2, w3, w4 = struct.unpack("<5I", raw)

        def s16(u: int) -> int:
            u &= 0xFFFF
            return u - 65536 if u >= 32768 else u

        self.assertEqual((s16(w0), s16(w0 >> 16), s16(w3)), v0)
        self.assertEqual((s16(w1), s16(w1 >> 16), s16(w3 >> 16)), v1)
        self.assertEqual((s16(w2), s16(w2 >> 16), s16(w4)), v2)

    def test_packed_normal_roundtrip_accuracy(self) -> None:
        vectors = [
            (1.0, 0.0, 0.0),
            (-1.0, 0.0, 0.0),
            (0.0, 1.0, 0.0),
            (0.0, -1.0, 0.0),
            (0.0, 0.0, 1.0),
            (0.0, 0.0, -1.0),
            (0.57735, 0.57735, 0.57735),
            (-0.4, 0.8, -0.44721),
            (0.3, -0.7, 0.64807),
        ]
        for nx, ny, nz in vectors:
            w = pack_bmd_normal(nx, ny, nz)
            ux, uy, uz = unpack_bmd_normal(w)
            dot = nx * ux + ny * uy + nz * uz
            mag = math.sqrt(ux * ux + uy * uy + uz * uz)
            self.assertGreater(dot, 0.995, f"Normal mismatch for {(nx, ny, nz)} -> {(ux, uy, uz)}")
            self.assertAlmostEqual(mag, 1.0, delta=0.015)

    def test_quantize_lossless_and_high_color(self) -> None:
        # 1) <= 16 colors must be 100% lossless in RGB555 space
        mat_small = _make_gradient_mat("small.mat", 16, 16, n_colors=12)
        indices, clut = quantize_mat_to_4bpp(mat_small)
        self.assertEqual(len(indices), 256)
        self.assertEqual(len(clut), 16)
        self.assertNotIn(0x0000, clut)  # fully opaque must never emit hardware transparent 0x0000
        for i in range(256):
            r, g, b, _ = mat_small.rgba[i * 4 : i * 4 + 4]
            want = rgb8_to_psx16(r, g, b)
            self.assertEqual(clut[indices[i]], want)

        # 2) > 16 colors (64 colors) compresses cleanly into 16 valid BGR555 entries
        mat_rich = _make_gradient_mat("rich.mat", 32, 32, n_colors=64)
        idx_r, clut_r = quantize_mat_to_4bpp(mat_rich)
        self.assertEqual(len(idx_r), 1024)
        self.assertEqual(len(clut_r), 16)
        self.assertTrue(all(0 <= v < 16 for v in idx_r))
        self.assertNotIn(0x0000, clut_r)

    def test_build_bmd_splitting_saber_recolor_shadow_and_texpack(self) -> None:
        rig = _make_synthetic_rig("ls")
        materials = {
            "body.mat": _make_gradient_mat("body.mat", 32, 32, n_colors=24),
            "head_a.mat": _make_gradient_mat("head_a.mat", 64, 64, n_colors=48),
            "head_b.mat": _make_gradient_mat("head_b.mat", 32, 32, n_colors=10),
            "solid.mat": MatTexture("solid.mat", 64, 64, bytes((23, 27, 35, 255)) * 4096, is_solid=True),
        }
        parts: dict[int, MeshPart] = {}
        for bid in BODY_BONE_IDS:
            if bid == 0x1007:
                continue
            if bid == 0x100A:
                # 11 rings * 8 segs = 96 vertices (> 66!) AND 2 MATs -> forces 0x000A sub-mesh splitting!
                parts[bid] = _make_box_part(bid, "head_a.mat", hx=0.09, hy=0.22, hz=0.09, subdiv_rings=11, extra_mat="head_b.mat")
            elif bid == 0x1003:
                parts[bid] = _make_box_part(bid, "solid.mat", hx=0.05, hy=0.14, hz=0.10, subdiv_rings=1)
            else:
                parts[bid] = _make_box_part(bid, "body.mat", hx=0.07, hy=0.25, hz=0.07, subdiv_rings=1)

        model = LoadedJkModel(
            slug="test_jedi",
            source_3do="ky.3do",
            parts=parts,
            materials=materials,
            height_m=1.86,
            pelvis_y_m=1.022,
        )
        spec = FighterSpec(
            id="test_jedi",
            name="TEST JEDI",
            group="JKDF2",
            source_game="jkdf2",
            model_3do="ky.3do",
            template="ls",
            scale_mul=1.0,
            ambient_rgb=(24, 24, 32),
            alt_tint_rgb=(60, 140, 240),
            saber_rgb=(255, 224, 40),  # Yellow blade
            flags=0,
            snd_primary="ky.snd",
            snd_game="jkdf2",
            voice_clips={},
        )

        built = build_fighter_bmds(model, spec, rig)
        self.assertLessEqual(len(built.model_bmd), BMD_MAX_SIZE)
        self.assertLessEqual(len(built.model2_bmd), BMD_MAX_SIZE)
        self.assertLessEqual(len(built.shadow_bmd), SHADOW_MAX_SIZE)

        m_stats = validate_bmd(built.model_bmd, is_shadow=False)
        m2_stats = validate_bmd(built.model2_bmd, is_shadow=False)
        s_stats = validate_bmd(built.shadow_bmd, is_shadow=True)
        self.assertLessEqual(m_stats["max_node_verts"], BMD_MAX_VERTS_PER_NODE)
        self.assertEqual(m_stats["num_nodes"], m2_stats["num_nodes"])
        self.assertGreater(s_stats["num_polys"], 0)

        # Verify 0x000A static child sub-meshes were created under 0x100A HEAD
        _name, cluts, _tpages, depth, root, _end = parse_bmd_bytes(built.model_bmd)
        self.assertEqual(depth, 0)
        head_nodes: list[ParsedBmdNode] = []
        blade_nodes: list[ParsedBmdNode] = []

        def find_nodes(nd: ParsedBmdNode) -> None:
            if nd.id == 0x100A:
                head_nodes.append(nd)
            if nd.id == 0x1014:
                blade_nodes.append(nd)
            for ch in nd.children:
                find_nodes(ch)

        find_nodes(root)
        self.assertEqual(len(head_nodes), 1)
        static_head_children = [ch for ch in head_nodes[0].children if ch.id == 0x000A]
        self.assertGreaterEqual(len(static_head_children), 2)

        # Verify lightsaber blade moved cleanly to tpage 1 with v <= 127 and yellow CLUT
        self.assertEqual(len(blade_nodes), 1)
        blade = blade_nodes[0]
        self.assertEqual(blade.tpage, 1)
        self.assertGreaterEqual(blade.clut, 24)
        for grp in blade.groups:
            for _vi, _u, v in grp.corners:
                self.assertLessEqual(v, 127)
        blade_clut = cluts[blade.clut]
        self.assertEqual(blade_clut[0], 0x0000)
        self.assertEqual(blade_clut[9], 0x7FFF)
        # Yellow blade mid-glow should have higher R+G than B
        mid = blade_clut[7]
        r5, g5, b5 = mid & 31, (mid >> 5) & 31, (mid >> 10) & 31
        self.assertGreater(r5, b5)
        self.assertGreater(g5, b5)

        # Costume 2 tints fighter body CLUTs while keeping weapon/blade CLUTs identical
        _, cluts2, _, _, _, _ = parse_bmd_bytes(built.model2_bmd)
        self.assertNotEqual(cluts[built.used_body_cluts[0]], cluts2[built.used_body_cluts[0]])
        self.assertEqual(cluts[blade.clut], cluts2[blade.clut])

        # Verify FNV-1a texture-pack hashing and PNG output
        with tempfile.TemporaryDirectory() as tmp:
            tex_dir = Path(tmp) / "textures"
            emitted = emit_fighter_texpack(spec.id, built, tex_dir)
            self.assertEqual(len(emitted), len(built.used_body_cluts) * 2)
            for p in emitted:
                raw_png = p.read_bytes()
                self.assertEqual(raw_png[:8], b"\x89PNG\r\n\x1a\n")
                # Parse IHDR width/height
                w, h = struct.unpack(">II", raw_png[16:24])
                self.assertEqual((w, h), (256, 256))

            shared = Path(tmp) / "shared"
            table = TextureAliases()
            compact = emit_fighter_texpack(spec.id, built, shared, aliases=table)
            table.save(shared)
            # Every original key must recover its own exact PNG, including the other costume.
            files = {p.name[:16]: p for p in compact}
            self.assertEqual(len(files), len({p.read_bytes() for p in emitted}))
            self.assertLess(len(files), len(emitted))
            rows = (shared / "texture-aliases.tsv").read_text().splitlines()
            mapping = dict(line.split("\t") for line in rows)
            self.assertEqual(set(files) | set(mapping), {p.name[:16] for p in emitted})
            self.assertFalse(set(files) & set(mapping))
            for p in emitted:
                key = p.name[:16]
                self.assertEqual(files[mapping.get(key, key)].read_bytes(), p.read_bytes())

        # Verify roster.tsv formatting matches OTK-ROSTER v1 contract
        tsv = format_roster_tsv([(spec, True, False)])
        lines = tsv.splitlines()
        self.assertEqual(lines[0], "# OTK-ROSTER v1")
        self.assertEqual(lines[1], "id\tname\tgroup\ttemplate\tambient_rgb\tsaber_rgb\tflags")
        self.assertEqual(lines[2], "test_jedi\tTEST JEDI\tJKDF2\tls\t181820\tFFE028\t0x05")

    def test_a_long_shadow_is_made_of_short_boxes(self) -> None:
        for size, halved in (((400, 900, 300), ()), ((1200, 300, 400), (0,)), ((1300, 380, 1200), (0, 2)), ((1500, 2400, 1600), (1, 2))):
            boxes = 2 ** len(halved)
            points = [(x, y, z) for x in (0, size[0]) for y in (-size[1], 0) for z in (50, 50 + size[2])]
            verts, normals, (group,) = bmd._build_shadow_box_mesh(points)
            self.assertEqual((len(verts) % 3, len(normals)), (0, len(verts)))
            self.assertEqual((group.num_polys, group.num_indices, len(group.corners)), (6 * boxes, 24 * boxes, 24 * boxes))
            used = [verts[i] for i, _, _ in group.corners]
            for axis in range(3):
                self.assertEqual((min(v[axis] for v in used), max(v[axis] for v in used)),
                                 (min(p[axis] for p in points), max(p[axis] for p in points)))
            longest = max(max(v[axis] for v in used[i:i + 4]) - min(v[axis] for v in used[i:i + 4])
                          for i in range(0, len(used), 4) for axis in range(3))
            self.assertEqual(longest, max(size[axis] / 2 if axis in halved else size[axis] for axis in range(3)))

    def test_validate_bmd_rejects_oversize_and_tpage1_v_overflow(self) -> None:
        # Oversized payload rejected
        with self.assertRaises(ValueError):
            validate_bmd(b"\x00" * (BMD_MAX_SIZE + 1), is_shadow=False)

        # Build a valid BMD then corrupt a tpage 1 corner's V coordinate to 200 (> 127)
        rig = _make_synthetic_rig("ls")
        materials = {"m.mat": _make_gradient_mat("m.mat", 16, 16, n_colors=8)}
        parts = {bid: _make_box_part(bid, "m.mat") for bid in BODY_BONE_IDS if bid != 0x1007}
        model = LoadedJkModel("vtest", "ky.3do", parts, materials, 1.85, 1.02)
        spec = FighterSpec("vtest", "VTEST", "JKDF2", "jkdf2", "ky.3do", "ls", 1.0, (20, 20, 20), (80, 80, 180), (0, 255, 0), 0, "ky.snd", "jkdf2", {})
        built = build_fighter_bmds(model, spec, rig)

        # Locate the 0x1014 blade node's first corner v byte and bump it to 200
        name, cluts, tpages, _dp, root, _end = parse_bmd_bytes(built.model_bmd)
        def bump_blade_v(nd: ParsedBmdNode) -> None:
            if nd.id == 0x1014 and nd.groups:
                vi, u, _v = nd.groups[0].corners[0]
                nd.groups[0].corners[0] = (vi, u, 200)
            for ch in nd.children:
                bump_blade_v(ch)
        bump_blade_v(root)
        from jk_roster.bmd import serialize_bmd
        bad_bmd = serialize_bmd(name, cluts, tpages, root)
        with self.assertRaises(ValueError):
            validate_bmd(bad_bmd, is_shadow=False)

    def test_fnv1a_and_png_encoding(self) -> None:
        # Standard FNV-1a 64-bit empty / "foobar" test vectors
        self.assertEqual(fnv1a_64(b""), 0xCBF29CE484222325)
        self.assertEqual(fnv1a_64(b"foobar"), 0x85944171F73967E8)

        page = bytes(range(256)) * 128
        clut_a = tuple(rgb8_to_psx16(i * 17, 10, 20) for i in range(16))
        clut_b = tint_clut16(clut_a, (240, 40, 40))
        h_a = compute_vram_tex_hash_4bpp(page, clut_a, tw=256, th=256)
        h_b = compute_vram_tex_hash_4bpp(page, clut_b, tw=256, th=256)
        self.assertNotEqual(h_a, h_b)

        # PNG round-trip check
        px = bytes([255, 0, 128, 255, 0, 255, 0, 128] * 2)
        png = encode_png_rgba(px, 2, 2)
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        # Extract IDAT payload and decompress
        idat_off = png.index(b"IDAT")
        idat_len = struct.unpack(">I", png[idat_off - 4 : idat_off])[0]
        raw = zlib.decompress(png[idat_off + 4 : idat_off + 4 + idat_len])
        self.assertEqual(raw, b"\x00" + px[:8] + b"\x00" + px[8:])

    def test_cosmetic_cloth_stub_and_flush_ankle_grounding(self) -> None:
        from jk_roster.tk_disc import _collapse_cosmetic_stub

        rig = _make_synthetic_rig("dv")
        # Attach a retail-like 30-vert cape node 0x3002 under 0x1008 CHEST
        raw_cape = ParsedBmdNode(
            id=0x3002,
            pos=(2, 691, -220),
            pad=0,
            tpage=0,
            abr=0,
            clut=14,
            verts=[(i, -i * 10, -50) for i in range(30)],
            normals=[pack_bmd_normal(0.0, 0.0, -1.0)] * 30,
            groups=[ParsedPolyGroup(flags=0x4F00, num_polys=1, num_indices=4, corners=[(0, 0, 0), (1, 1, 0), (2, 0, 1), (3, 1, 1)])],
            children=[],
        )
        rig.attachments[0x1008] = [_collapse_cosmetic_stub(raw_cape)]

        materials = {"body.mat": _make_gradient_mat("body.mat", 32, 32, n_colors=16)}
        parts = {bid: _make_box_part(bid, "body.mat", hx=0.06, hy=0.20, hz=0.06) for bid in BODY_BONE_IDS if bid != 0x1007}
        # Give foot (0x1003, 0x1006) JK-like local Y span [-0.0722, +0.0496]
        for foot_id in (0x1003, 0x1006):
            verts = [(-0.04, -0.0722, -0.05), (0.04, -0.0722, 0.12), (0.0, 0.0496, 0.0)]
            norms = [(0.0, -1.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)]
            tris = [TriFace((0, 1, 2), ((0.0, 0.0), (1.0, 0.0), (0.5, 1.0)), "body.mat", False)]
            parts[foot_id] = MeshPart(foot_id & 0xFF, "k_foot", foot_id, verts, norms, tris, _JOINTS[foot_id], None)

        model = LoadedJkModel("jerec_test", "kyA19.3do", parts, materials, 1.86, 1.022)
        spec = FighterSpec(
            "jerec_test", "JEREC TEST", "JKDF2", "jkdf2", "kyA19.3do", "dv", 1.0,
            (20, 20, 24), (80, 40, 120), (255, 24, 24), 0, "kyJerec.snd", "jkdf2", {},
        )
        built = build_fighter_bmds(model, spec, rig)
        validate_bmd(built.model_bmd, is_shadow=False)
        validate_bmd(built.model2_bmd, is_shadow=False)
        validate_bmd(built.shadow_bmd, is_shadow=True)

        # 1) Verify 0x3002 collapsed cloth stub exists in model.bmd with nv=30 and 0-area tri (0,0,0)
        _, _, _, _, root, _ = parse_bmd_bytes(built.model_bmd)
        found: dict[int, ParsedBmdNode] = {}

        def collect(nd: ParsedBmdNode) -> None:
            found[nd.id] = nd
            for ch in nd.children:
                collect(ch)

        collect(root)
        self.assertIn(0x3002, found)
        stub = found[0x3002]
        self.assertEqual(len(stub.verts), 30)
        self.assertTrue(all(v == (0, 0, 0) for v in stub.verts))
        self.assertEqual(len(stub.groups), 1)
        self.assertEqual(stub.groups[0].corners, [(0, 0, 0), (0, 0, 0), (0, 0, 0)])

        # 2) Verify 0x3002 casts 0 shadow vertices in shadow.bmd
        _, _, _, _, sroot, _ = parse_bmd_bytes(built.shadow_bmd)
        sfound: dict[int, ParsedBmdNode] = {}

        def scollect(nd: ParsedBmdNode) -> None:
            sfound[nd.id] = nd
            for ch in nd.children:
                scollect(ch)

        scollect(sroot)
        self.assertIn(0x3002, sfound)
        self.assertEqual(len(sfound[0x3002].verts), 0)

        # 3) Verify foot top stays flush above ankle (>= 0) AND sole lands at world_Y == 0
        foot_nd = found[0x1003]
        ys = [v[1] for v in foot_nd.verts]
        self.assertGreater(max(ys), 50)
        self.assertAlmostEqual(rig.bone_world[0x1003][1] + min(ys), 0, delta=2)

    def _fighter(self, rig: TemplateRig) -> tuple[LoadedJkModel, FighterSpec, dict[int, ParsedBmdNode]]:
        """A made-up fighter built on a template, and the nodes of its model file."""
        materials = {"body.mat": _make_gradient_mat("body.mat", 32, 32, n_colors=16)}
        parts = {bid: _make_box_part(bid, "body.mat") for bid in BODY_BONE_IDS if bid != 0x1007}
        model = LoadedJkModel("joints", "ky.3do", parts, materials, 1.85, 1.0)
        spec = FighterSpec("joints", "JOINTS", "JKDF2", "jkdf2", "ky.3do", "ls", 1.0, (20, 20, 20), (80, 80, 180), None, 0,
                           "ky.snd", "jkdf2", {})
        nodes: dict[int, ParsedBmdNode] = {}

        def collect(nd: ParsedBmdNode) -> None:
            nodes.setdefault(nd.id, nd)
            for ch in nd.children:
                collect(ch)

        collect(parse_bmd_bytes(build_fighter_bmds(model, spec, rig).model_bmd)[4])
        return model, spec, nodes

    def test_head_and_neck_hang_on_the_fighters_own_joints(self) -> None:
        # Heads floated off their necks when they hung on the template's joints instead.
        rig = _make_synthetic_rig()
        nodes = self._fighter(rig)[2]
        self.assertEqual(nodes[0x100A].pos, (0, round(0.06 * 1720), round(0.01 * 1720)))
        self.assertEqual({v[1] for v in nodes[0x100A].verts}, {0, round(-0.15 * 1720)})      # not stretched
        self.assertEqual({v[1] for v in nodes[0x1009].verts}, {0, round(-0.15 * 1720)})
        # The neck is as far above and behind the shoulders as it was modelled.
        arms = nodes[0x100B].pos
        self.assertAlmostEqual(nodes[0x1009].pos[1] - arms[1], 0.07 * 1720, delta=1)
        self.assertAlmostEqual(nodes[0x1009].pos[2] - arms[2], 0.0, delta=1)

        # Where the template has its neck and head changes nothing.
        other = _make_synthetic_rig()
        other.bone_pos[0x1009], other.bone_pos[0x100A] = (0, 800, -73), (-10, 13, 67)
        for bid, moved in self._fighter(other)[2].items():
            self.assertEqual((moved.pos, moved.verts), (nodes[bid].pos, nodes[bid].verts), hex(bid))

    def test_limbs_keep_the_templates_joints(self) -> None:
        # The animations were made for these lengths; only how far apart hips and shoulders are is the fighter's own.
        rig = _make_synthetic_rig()
        nodes = self._fighter(rig)[2]
        for bid in (0x1000, 0x1002, 0x1003, 0x1005, 0x1006, 0x1007, 0x1008, 0x100C, 0x100D, 0x100F, 0x1010):
            self.assertEqual(nodes[bid].pos, rig.bone_pos[bid], hex(bid))
        for bid, x in ((0x1001, -0.09), (0x1004, 0.09), (0x100B, -0.2), (0x100E, 0.2)):
            self.assertEqual(nodes[bid].pos, (round(x * 1720), *rig.bone_pos[bid][1:]), hex(bid))

    def test_the_trunk_stays_in_one_piece(self) -> None:
        rig = _make_synthetic_rig()
        model, _, nodes = self._fighter(rig)
        fitted = fit_skeleton(model, rig, 1720.0)

        def of_jk(bid: int) -> tuple[float, float, float]:
            return fitted.trunk_point(*((_JOINTS[bid][i] - _JOINTS[0x1000][i]) * 1720.0 for i in range(3)))

        def of_tk(bid: int) -> list[int]:
            return [rig.bone_world[bid][i] - rig.bone_world[0x1000][i] for i in range(3)]

        for bid in (0x1001, 0x1004, 0x100B, 0x100E):                 # hips and shoulders land on the template's
            for got, want in zip(of_jk(bid)[1:], of_tk(bid)[1:]):
                self.assertAlmostEqual(got, want, delta=0.01)
        chest = of_tk(0x1008)                                         # and the neck's joint where the chest was brought
        for got, want in zip(of_jk(0x1009), (nodes[0x1009].pos[i] + chest[i] for i in range(3))):
            self.assertAlmostEqual(got, want, delta=0.51)
        last = fitted.trunk_point(0.0, -600.0, 0.0)                   # no step and no fold anywhere on the way up
        for y in range(-599, 1400):
            here = fitted.trunk_point(0.0, float(y), 0.0)
            self.assertTrue(0.5 < here[1] - last[1] < 2.0, y)
            self.assertLess(abs(here[2] - last[2]), 0.5, y)
            last = here

    def test_a_model_without_a_trunk_is_refused(self) -> None:
        rig = _make_synthetic_rig()
        model = self._fighter(rig)[0]
        for bid in (0x100B, 0x100E):
            model.parts[bid].jk_joint_world_m = _JOINTS[0x1000]
        with self.assertRaisesRegex(ValueError, "joints: shoulders are not above the hips"):
            fit_skeleton(model, rig, 1720.0)


if __name__ == "__main__":
    unittest.main()
