"""Clean-room software 3D renderer and PSX TIM encoder for fighter UI assets.

Apache-2.0 clean-room implementation targeting Python 3.10+ (requires NumPy and Pillow).
Renders an upright world-posed JKDF2 / MotS fighter into the exact byte-for-byte
PlayStation TIM formats consumed by OpenTerasKasi's `src/roster.c`:
  - `strip.tim` / `strip2.tim`:      1,568 B  (32x32 8bpp, all 256 CLUT entries stp=1)
  - `portrait.tim` / `portrait2.tim`: 10,784 B (80x128 8bpp, CLUT[0]=0x8000, 1..255 stp=0)
  - `holo.tim`:                      20,640 B (10 x 2,064 B 40x100 4bpp turntable, HOLO_CLUT_16)
"""
from __future__ import annotations

import math
import struct

import numpy as np
from PIL import Image

from .types import HOLO_CLUT_16, FighterSpec, LoadedJkModel, MatTexture

STRIP_TIM_SIZE = 1568
PORTRAIT_TIM_SIZE = 10784
HOLO_FRAME_TIM_SIZE = 2064
HOLO_TIM_SIZE = HOLO_FRAME_TIM_SIZE * 10

# Foreground luminance levels for the 15 visible entries of HOLO_CLUT_16:
# indices [1..14, 0] correspond to 5-bit grayscale channels [2,3,4,6,8,10,13,15,18,19,21,24,27,29,31].
_HOLO_FG_INDICES = np.array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 0], dtype=np.uint8)
_HOLO_FG_LUMS = np.array(
    [16, 24, 32, 48, 64, 80, 104, 120, 144, 152, 168, 192, 216, 232, 248], dtype=np.float32
)


def rgb_to_bgr555(r: int, g: int, b: int, *, stp: bool = False) -> int:
    val = ((r >> 3) & 0x1F) | (((g >> 3) & 0x1F) << 5) | (((b >> 3) & 0x1F) << 10)
    if stp:
        val |= 0x8000
    return val


def _normalize3(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-12 else np.array([0.0, 1.0, 0.0], dtype=np.float32)


def _decode_mat_arrays(
    materials: dict[str, MatTexture],
    tint_rgb: tuple[int, int, int] | None = None,
) -> dict[str, np.ndarray]:
    """Convert `MatTexture` RGBA bytes into float32 (H, W, 3) arrays in [0, 1]."""
    tint = np.array(tint_rgb, dtype=np.float32) / 255.0 if tint_rgb is not None else None

    out: dict[str, np.ndarray] = {}
    for name, mat in materials.items():
        arr = np.frombuffer(mat.rgba, dtype=np.uint8).reshape(mat.height, mat.width, 4)[:, :, :3].astype(np.float32) / 255.0
        if tint is not None:
            # Match `bmd.py:tint_rgb8` luminance-preserving Costume-2 blend so
            # `portrait2.tim` / `strip2.tim` match in-game Costume 2 colors.
            luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
            arr = np.clip(arr * 0.58 + tint[None, None, :] * ((0.25 + 0.95 * luma)[:, :, None] * 0.42), 0.0, 1.0)
        out[name] = arr
    return out


def _make_backdrop(
    width: int,
    height: int,
    *,
    top_rgb: tuple[float, float, float],
    bot_rgb: tuple[float, float, float],
    glow_rgb: tuple[float, float, float],
    glow_center: tuple[float, float] = (0.5, 0.36),
) -> np.ndarray:
    """Create a subtle Star Wars dark studio backdrop (H, W, 3) float32 in [0, 1]."""
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, width, dtype=np.float32)[None, :]
    top = np.array(top_rgb, dtype=np.float32)[None, None, :]
    bot = np.array(bot_rgb, dtype=np.float32)[None, None, :]
    bg = top * (1.0 - y[:, :, None]) + bot * y[:, :, None]

    dx = (x - glow_center[0]) * 1.4
    dy = (y - glow_center[1]) * 1.2
    rad = np.exp(-(dx * dx + dy * dy) * 3.8)[:, :, None]
    bg = bg + rad * np.array(glow_rgb, dtype=np.float32)[None, None, :]
    return np.clip(bg, 0.0, 1.0)


def _render_scene_rgba(
    world_model: LoadedJkModel,
    width: int,
    height: int,
    *,
    yaw_deg: float,
    cam_dist: float,
    cam_y: float,
    target_y: float,
    fov_y_deg: float,
    tint_rgb: tuple[int, int, int] | None = None,
    rim_rgb: tuple[float, float, float] = (0.45, 0.65, 1.0),
    mode: str = "color",
    supersample: int = 2,
) -> tuple[np.ndarray, np.ndarray]:
    """Software z-buffered perspective rasterizer returning `(rgb_u8, alpha_u8)` at `(height, width)`."""
    rw = width * supersample
    rh = height * supersample

    mat_arrays = _decode_mat_arrays(world_model.materials, tint_rgb=tint_rgb if mode == "color" else None)

    # Rotate model around world Y axis by `yaw_deg` (camera sits on +Z looking toward origin).
    rad = math.radians(yaw_deg)
    cy, sy = math.cos(rad), math.sin(rad)

    eye = np.array([0.0, cam_y, cam_dist], dtype=np.float32)
    target = np.array([0.0, target_y, 0.0], dtype=np.float32)
    fwd = _normalize3(target - eye)
    # Camera right: in TK right-handed space (+X left of character, +Y up, +Z front),
    # viewer looking from +Z toward -Z has screen-right along -X!
    up_hint = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    right = _normalize3(np.cross(fwd, up_hint))
    up = np.cross(right, fwd)

    f = 1.0 / math.tan(math.radians(fov_y_deg) * 0.5)
    aspect = rw / float(rh)

    # Studio 3-point lighting directions (in world space, relative to camera).
    l_key = _normalize3(np.array([-0.42, 0.55, 0.72], dtype=np.float32))
    l_fill = _normalize3(np.array([0.72, 0.18, 0.45], dtype=np.float32))
    l_rim = _normalize3(np.array([0.45, 0.52, -0.72], dtype=np.float32))
    rim_col = np.array(rim_rgb, dtype=np.float32)

    color_buf = np.zeros((rh, rw, 3), dtype=np.float32)
    alpha_buf = np.zeros((rh, rw), dtype=np.float32)
    z_buf = np.full((rh, rw), np.inf, dtype=np.float32)

    for part in world_model.parts.values():
        if not part.verts or not part.tris:
            continue
        v_arr = np.asarray(part.verts, dtype=np.float32)
        n_arr = np.asarray(part.normals, dtype=np.float32)

        # Rotate model around Y by yaw_deg.
        vx = v_arr[:, 0] * cy + v_arr[:, 2] * sy
        vy = v_arr[:, 1]
        vz = -v_arr[:, 0] * sy + v_arr[:, 2] * cy
        v_rot = np.stack((vx, vy, vz), axis=1)

        nx = n_arr[:, 0] * cy + n_arr[:, 2] * sy
        ny = n_arr[:, 1]
        nz = -n_arr[:, 0] * sy + n_arr[:, 2] * cy
        n_rot = np.stack((nx, ny, nz), axis=1)

        # Transform into camera view space.
        rel = v_rot - eye[None, :]
        cx = rel @ right
        cy_v = rel @ up
        cz = rel @ fwd  # positive in front of camera

        # Perspective project to pixel space (origin top-left).
        inv_z = 1.0 / np.maximum(cz, 0.05)
        sx = ((cx * (f / aspect) * inv_z) * 0.5 + 0.5) * rw
        sy_p = (0.5 - (cy_v * f * inv_z) * 0.5) * rh

        for tri in part.tris:
            i0, i1, i2 = tri.verts
            z0, z1, z2 = float(cz[i0]), float(cz[i1]), float(cz[i2])
            if z0 <= 0.05 or z1 <= 0.05 or z2 <= 0.05:
                continue

            x0, y0 = float(sx[i0]), float(sy_p[i0])
            x1, y1 = float(sx[i1]), float(sy_p[i1])
            x2, y2 = float(sx[i2]), float(sy_p[i2])

            area = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
            if abs(area) < 1e-4:
                continue
            # Screen Y points downward, so front-facing CCW triangles have negative 2D area.
            backfacing = area > 0.0
            if backfacing and not tri.double_sided:
                continue

            min_x = max(0, int(math.floor(min(x0, x1, x2))))
            max_x = min(rw - 1, int(math.ceil(max(x0, x1, x2))))
            min_y = max(0, int(math.floor(min(y0, y1, y2))))
            max_y = min(rh - 1, int(math.ceil(max(y0, y1, y2))))
            if min_x > max_x or min_y > max_y:
                continue

            px = np.arange(min_x, max_x + 1, dtype=np.float32) + 0.5
            py = np.arange(min_y, max_y + 1, dtype=np.float32) + 0.5
            gx, gy = np.meshgrid(px, py)

            inv_area = 1.0 / area
            w0 = ((x1 - gx) * (y2 - gy) - (y1 - gy) * (x2 - gx)) * inv_area
            w1 = ((x2 - gx) * (y0 - gy) - (y2 - gy) * (x0 - gx)) * inv_area
            w2 = 1.0 - w0 - w1

            inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
            if not np.any(inside):
                continue

            # Perspective-correct interpolation weights.
            q0 = w0 * float(inv_z[i0])
            q1 = w1 * float(inv_z[i1])
            q2 = w2 * float(inv_z[i2])
            qsum = q0 + q1 + q2
            depth = 1.0 / np.maximum(qsum, 1e-8)

            sub_z = z_buf[min_y : max_y + 1, min_x : max_x + 1]
            mask = inside & (depth < sub_z)
            if not np.any(mask):
                continue

            sub_z[mask] = depth[mask]
            b0 = q0[mask] * depth[mask]
            b1 = q1[mask] * depth[mask]
            b2 = q2[mask] * depth[mask]

            # Interpolate unit normal.
            n0, n1, n2 = n_rot[i0], n_rot[i1], n_rot[i2]
            nn = b0[:, None] * n0 + b1[:, None] * n1 + b2[:, None] * n2
            if backfacing:
                nn = -nn
            nn_len = np.linalg.norm(nn, axis=1, keepdims=True)
            nn = nn / np.maximum(nn_len, 1e-6)

            # Interpolate UV and sample texture.
            (u0, v0), (u1, v1), (u2, v2) = tri.uvs
            u = b0 * u0 + b1 * u1 + b2 * u2
            v = b0 * v0 + b1 * v1 + b2 * v2

            tex = mat_arrays.get(tri.mat_name)
            if tex is not None:
                th, tw, _ = tex.shape
                tx = np.clip((u * (tw - 1)).astype(np.int32), 0, tw - 1)
                ty = np.clip((v * (th - 1)).astype(np.int32), 0, th - 1)
                albedo = tex[ty, tx]
            else:
                albedo = np.full((len(b0), 3), 0.7, dtype=np.float32)

            if mode == "holo":
                # High-contrast silhouette rim + diffuse luminance for Star Wars hologram.
                ndotv = np.clip(nn[:, 2], 0.0, 1.0)
                fresnel = np.power(1.0 - ndotv, 1.65)
                key_diff = np.clip(nn @ l_key, 0.0, 1.0)
                tex_lum = 0.299 * albedo[:, 0] + 0.587 * albedo[:, 1] + 0.114 * albedo[:, 2]
                lum = np.clip(0.18 + 0.58 * tex_lum * (0.45 + 0.75 * key_diff) + 0.55 * fresnel, 0.08, 1.0)
                shaded = np.stack((lum, lum, lum), axis=1)
            else:
                d_key = np.clip(nn @ l_key, 0.0, 1.0)[:, None]
                d_fill = np.clip(nn @ l_fill, 0.0, 1.0)[:, None]
                ndotv = np.clip(nn[:, 2], 0.0, 1.0)
                fresnel = np.power(1.0 - ndotv, 2.2)[:, None]
                d_rim = np.clip(nn @ l_rim, 0.0, 1.0)[:, None]
                light = 0.34 + 0.78 * d_key + 0.26 * d_fill
                rim = (0.38 * fresnel + 0.25 * d_rim) * rim_col[None, :]
                shaded = np.clip(albedo * light + rim, 0.0, 1.0)

            sub_col = color_buf[min_y : max_y + 1, min_x : max_x + 1]
            sub_alp = alpha_buf[min_y : max_y + 1, min_x : max_x + 1]
            sub_col[mask] = shaded
            sub_alp[mask] = 1.0

    # Downsample by exact supersample x supersample box filter.
    if supersample > 1:
        color_ds = color_buf.reshape(height, supersample, width, supersample, 3).mean(axis=(1, 3))
        alpha_ds = alpha_buf.reshape(height, supersample, width, supersample).mean(axis=(1, 3))
        # Un-premultiply foreground color on anti-aliased silhouettes.
        nz = alpha_ds > 1e-4
        color_ds[nz] = np.clip(color_ds[nz] / alpha_ds[nz, None], 0.0, 1.0)
    else:
        color_ds = color_buf
        alpha_ds = alpha_buf

    rgb_u8 = np.clip(np.rint(color_ds * 255.0), 0, 255).astype(np.uint8)
    alp_u8 = np.clip(np.rint(alpha_ds * 255.0), 0, 255).astype(np.uint8)
    return rgb_u8, alp_u8


def encode_strip_tim(rgb_32x32: np.ndarray) -> bytes:
    """Encode a 32x32 RGB uint8 array into an exact 1,568-byte 8bpp strip TIM (all stp=1)."""
    if rgb_32x32.shape != (32, 32, 3):
        raise ValueError(f"Expected (32, 32, 3) RGB array, got {rgb_32x32.shape}")

    img = Image.fromarray(rgb_32x32, mode="RGB")
    qimg = img.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal_raw = qimg.getpalette() or ([0] * 768)
    if len(pal_raw) < 768:
        pal_raw = list(pal_raw) + [0] * (768 - len(pal_raw))

    clut = bytearray(512)
    for i in range(256):
        val = rgb_to_bgr555(pal_raw[i * 3], pal_raw[i * 3 + 1], pal_raw[i * 3 + 2], stp=True)
        struct.pack_into("<H", clut, i * 2, val)

    pix = qimg.tobytes()
    hdr = struct.pack("<II", 0x00000010, 0x00000009)
    clut_hdr = struct.pack("<IHHHH", 12 + 512, 0, 0, 256, 1)
    pix_hdr = struct.pack("<IHHHH", 12 + 1024, 640, 384, 16, 32)
    out = bytes(hdr + clut_hdr + clut + pix_hdr + pix)
    assert len(out) == STRIP_TIM_SIZE, f"Strip TIM size mismatch: {len(out)}"
    return out


def encode_portrait_tim(rgb_80x128: np.ndarray) -> bytes:
    """Encode an 80x128 RGB uint8 array into an exact 10,784-byte 8bpp portrait TIM.

    Matches retail `front1.spr`: CLUT[0] = 0x8000 (opaque black), CLUT[1..255] have
    stp=0 and are guaranteed non-zero (never 0x0000 transparent).
    """
    if rgb_80x128.shape != (128, 80, 3):
        raise ValueError(f"Expected (128, 80, 3) RGB array, got {rgb_80x128.shape}")

    img = Image.fromarray(rgb_80x128, mode="RGB")
    qimg = img.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
    pal_raw = qimg.getpalette() or ([0] * 768)
    if len(pal_raw) < 765:
        pal_raw = list(pal_raw) + [0] * (765 - len(pal_raw))

    clut = bytearray(512)
    struct.pack_into("<H", clut, 0, 0x8000)  # CLUT[0] = opaque black (stp=1)

    # Shift quantized indices 0..254 -> 1..255; remap any entry whose BGR555 is 0x0000 to idx 0.
    remap = np.arange(256, dtype=np.uint8)
    for i in range(255):
        val = rgb_to_bgr555(pal_raw[i * 3], pal_raw[i * 3 + 1], pal_raw[i * 3 + 2], stp=False)
        if val == 0x0000:
            remap[i] = 0
            struct.pack_into("<H", clut, (i + 1) * 2, 0x0421)  # dark non-zero fallback
        else:
            remap[i] = i + 1
            struct.pack_into("<H", clut, (i + 1) * 2, val)

    raw_idx = np.frombuffer(qimg.tobytes(), dtype=np.uint8)
    pix = remap[raw_idx].tobytes()

    hdr = struct.pack("<II", 0x00000010, 0x00000009)
    clut_hdr = struct.pack("<IHHHH", 12 + 512, 0, 0, 256, 1)
    pix_hdr = struct.pack("<IHHHH", 12 + 10240, 0, 0, 40, 128)
    out = bytes(hdr + clut_hdr + clut + pix_hdr + pix)
    assert len(out) == PORTRAIT_TIM_SIZE, f"Portrait TIM size mismatch: {len(out)}"
    return out


def encode_holo_frame_tim(lum_40x100: np.ndarray, alpha_40x100: np.ndarray) -> bytes:
    """Encode one 40x100 hologram frame into an exact 2,064-byte 4bpp TIM (`HOLO_CLUT_16`)."""
    if lum_40x100.shape != (100, 40) or alpha_40x100.shape != (100, 40):
        raise ValueError("Expected (100, 40) luminance and alpha arrays")

    lum_f = lum_40x100.astype(np.float32)
    # Subtle horizontal scanline modulation matching Star Wars holoprojector feel.
    scan = np.where((np.arange(100) & 1) == 0, 1.04, 0.90).astype(np.float32)[:, None]
    lum_f = np.clip(lum_f * scan, 0.0, 255.0)

    # Map each foreground pixel to the nearest luminance in HOLO_CLUT_16's 15 fg levels.
    diffs = np.abs(lum_f[:, :, None] - _HOLO_FG_LUMS[None, None, :])
    nearest = _HOLO_FG_INDICES[np.argmin(diffs, axis=2)]
    indices = np.where(alpha_40x100 >= 96, nearest, np.uint8(15))

    # Pack 4bpp (low nibble = left pixel x even, high nibble = right pixel x odd).
    left = indices[:, 0::2] & 0x0F
    right = (indices[:, 1::2] & 0x0F) << 4
    pix = (left | right).astype(np.uint8).tobytes()

    clut = struct.pack("<16H", *HOLO_CLUT_16)
    hdr = struct.pack("<II", 0x00000010, 0x00000008)
    clut_hdr = struct.pack("<IHHHH", 12 + 32, 0, 0, 16, 1)
    pix_hdr = struct.pack("<IHHHH", 12 + 2000, 960, 0, 10, 100)
    out = bytes(hdr + clut_hdr + clut + pix_hdr + pix)
    assert len(out) == HOLO_FRAME_TIM_SIZE, f"Hologram frame TIM size mismatch: {len(out)}"
    return out


def _composite_over_backdrop(rgb_u8: np.ndarray, alpha_u8: np.ndarray, backdrop: np.ndarray) -> np.ndarray:
    fg = rgb_u8.astype(np.float32) / 255.0
    a = (alpha_u8.astype(np.float32) / 255.0)[:, :, None]
    comp = fg * a + backdrop * (1.0 - a)
    return np.clip(np.rint(comp * 255.0), 0, 255).astype(np.uint8)


def render_fighter_tims(world_model: LoadedJkModel, spec: FighterSpec) -> dict[str, bytes]:
    """Render all 5 OpenTerasKasi UI TIM files for one fighter from its upright world pose."""
    h = max(1.2, world_model.height_m)
    near, face = 1.0, h * 0.855                         # how far the camera is, and where it looks for the head
    if spec.own_body:                                   # Gorc does not fit where the others do, and Pic is lost there
        points = [v for part in world_model.parts.values() for v in part.verts]
        head = [v for v in world_model.parts[0x100A].verts]
        wide = max(v[0] for v in points) - min(v[0] for v in points)
        h = max(v[1] for v in points)
        near = min(1.7, max(0.62, h / 1.86, wide / 1.05))
        face = (min(v[1] for v in head) + max(v[1] for v in head)) / 2

    # Choose subtle accent rim/glow color from saber color or faction ambient.
    if spec.saber_rgb is not None:
        sr, sg, sb = spec.saber_rgb
        rim_col = (0.35 + 0.65 * sr / 255.0, 0.35 + 0.65 * sg / 255.0, 0.35 + 0.65 * sb / 255.0)
        glow_col = (0.18 * sr / 255.0, 0.18 * sg / 255.0, 0.18 * sb / 255.0)
    else:
        rim_col = (0.48, 0.68, 0.96)
        glow_col = (0.10, 0.16, 0.26)

    strip_bg_1 = _make_backdrop(32, 32, top_rgb=(0.08, 0.11, 0.19), bot_rgb=(0.03, 0.04, 0.08), glow_rgb=glow_col)
    strip_bg_2 = _make_backdrop(32, 32, top_rgb=(0.14, 0.08, 0.16), bot_rgb=(0.04, 0.03, 0.06), glow_rgb=glow_col)
    port_bg_1 = _make_backdrop(80, 128, top_rgb=(0.07, 0.10, 0.18), bot_rgb=(0.02, 0.03, 0.06), glow_rgb=glow_col)
    port_bg_2 = _make_backdrop(80, 128, top_rgb=(0.14, 0.07, 0.15), bot_rgb=(0.03, 0.02, 0.05), glow_rgb=glow_col)

    # 1. Strip icons (32x32 tight bust/headshot, 16 deg 3/4 turn).
    strip_target_y = face
    s1_rgb, s1_a = _render_scene_rgba(
        world_model, 32, 32,
        yaw_deg=16.0, cam_dist=0.88 * near, cam_y=strip_target_y + 0.03, target_y=strip_target_y,
        fov_y_deg=34.0, tint_rgb=None, rim_rgb=rim_col, mode="color", supersample=2,
    )
    s2_rgb, s2_a = _render_scene_rgba(
        world_model, 32, 32,
        yaw_deg=16.0, cam_dist=0.88 * near, cam_y=strip_target_y + 0.03, target_y=strip_target_y,
        fov_y_deg=34.0, tint_rgb=spec.alt_tint_rgb, rim_rgb=rim_col, mode="color", supersample=2,
    )
    strip1_tim = encode_strip_tim(_composite_over_backdrop(s1_rgb, s1_a, strip_bg_1))
    strip2_tim = encode_strip_tim(_composite_over_backdrop(s2_rgb, s2_a, strip_bg_2))

    # 2. Large hero portraits (80x128 upper body, 22 deg 3/4 turn).
    port_target_y = h * 0.72
    p1_rgb, p1_a = _render_scene_rgba(
        world_model, 80, 128,
        yaw_deg=22.0, cam_dist=1.82 * near, cam_y=port_target_y + 0.08, target_y=port_target_y,
        fov_y_deg=34.0, tint_rgb=None, rim_rgb=rim_col, mode="color", supersample=2,
    )
    p2_rgb, p2_a = _render_scene_rgba(
        world_model, 80, 128,
        yaw_deg=22.0, cam_dist=1.82 * near, cam_y=port_target_y + 0.08, target_y=port_target_y,
        fov_y_deg=34.0, tint_rgb=spec.alt_tint_rgb, rim_rgb=rim_col, mode="color", supersample=2,
    )
    portrait1_tim = encode_portrait_tim(_composite_over_backdrop(p1_rgb, p1_a, port_bg_1))
    portrait2_tim = encode_portrait_tim(_composite_over_backdrop(p2_rgb, p2_a, port_bg_2))

    # 3. 10-frame full-body 360-degree turntable hologram (40x100 4bpp x 10 = 20,640 B).
    holo_target_y = h * 0.50
    holo_frames = bytearray()
    for frame_idx in range(10):
        yaw = frame_idx * 36.0
        h_rgb, h_a = _render_scene_rgba(
            world_model, 40, 100,
            yaw_deg=yaw, cam_dist=3.35 * near, cam_y=holo_target_y + 0.12, target_y=holo_target_y,
            fov_y_deg=36.0, tint_rgb=None, rim_rgb=(1.0, 1.0, 1.0), mode="holo", supersample=2,
        )
        holo_frames.extend(encode_holo_frame_tim(h_rgb[:, :, 0], h_a))

    holo_tim = bytes(holo_frames)
    assert len(holo_tim) == HOLO_TIM_SIZE, f"Hologram TIM size mismatch: {len(holo_tim)}"

    return {
        "strip.tim": strip1_tim,
        "strip2.tim": strip2_tim,
        "portrait.tim": portrait1_tim,
        "portrait2.tim": portrait2_tim,
        "holo.tim": holo_tim,
    }
