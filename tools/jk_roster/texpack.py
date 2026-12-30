"""Host texture-pack FNV-1a hasher and lossless 32-bit RGBA PNG emitter.

Matches `psyq-recomp/runtime/gpu_hw.c` (`hash_and_maybe_dump_tex`,
`cpu_fetch_psx_texel`, `find_tex_subrect`) byte-for-byte so converted fighters
can render with unquantized 32-bit RGBA JKDF2/MotS textures via `--texture-pack`.
Standard library only (uses `zlib` for deterministic PNG writing).
"""
from __future__ import annotations

from pathlib import Path
import struct
import zlib

from .bmd import BuiltFighterBmd

_FNV1A_OFFSET = 0xCBF29CE484222325
_FNV1A_PRIME = 0x100000001B3
_U64_MASK = 0xFFFFFFFFFFFFFFFF


def fnv1a_64(data: bytes | bytearray | memoryview, seed: int = _FNV1A_OFFSET) -> int:
    """Compute 64-bit FNV-1a matching `gpu_hw.c:fnv1a_bytes`."""
    h = seed & _U64_MASK
    for b in data:
        h = ((h ^ b) * _FNV1A_PRIME) & _U64_MASK
    return h


def compute_vram_tex_hash_4bpp(
    page_4bpp: bytes,
    clut16: tuple[int, ...] | list[int],
    tw: int = 256,
    th: int = 256,
    tx0: int = 0,
    ty0: int = 0,
) -> int:
    """Compute exact `gpu_hw.c` texture-pack hash for a 4bpp VRAM page + 16-entry CLUT.

    For OpenTerasKasi fighter `.bmd` `LoadTPage` uploads:
      - `tpage 0`: `tw=256, th=256, tx0=0, ty0=0`
      - `tpage 1`: `tw=256, th=128, tx0=0, ty0=0`
    The resulting 64-bit hash is 100% invariant to P1/P2 VRAM slot placement!
    """
    if len(clut16) != 16:
        raise ValueError(f"Expected 16-entry CLUT, got {len(clut16)}")
    hdr = bytes((tw & 0xFF, (tw >> 8) & 0xFF, th & 0xFF, (th >> 8) & 0xFF, 0))
    h = fnv1a_64(hdr)

    decoded = bytearray(tw * th * 2)
    o = 0
    # Fast path for standard full-width aligned 4bpp pages (tx0 == 0 and tw % 2 == 0)
    if tx0 == 0 and (tw & 1) == 0:
        half_w = tw >> 1
        for y in range(ty0, ty0 + th):
            row_off = y * 128
            for xh in range(half_w):
                byte = page_4bpp[row_off + xh]
                c0 = clut16[byte & 0x0F]
                c1 = clut16[byte >> 4]
                decoded[o] = c0 & 0xFF
                decoded[o + 1] = (c0 >> 8) & 0xFF
                decoded[o + 2] = c1 & 0xFF
                decoded[o + 3] = (c1 >> 8) & 0xFF
                o += 4
    else:
        for y in range(ty0, ty0 + th):
            row_off = y * 128
            for x in range(tx0, tx0 + tw):
                byte = page_4bpp[row_off + (x >> 1)]
                idx = (byte >> 4) if (x & 1) else (byte & 0x0F)
                c = clut16[idx]
                decoded[o] = c & 0xFF
                decoded[o + 1] = (c >> 8) & 0xFF
                o += 2

    return fnv1a_64(decoded, seed=h)


def encode_png_rgba(rgba: bytes, width: int, height: int) -> bytes:
    """Encode top-row-first RGBA8888 pixels as a standard PNG (stdlib only)."""
    if len(rgba) != width * height * 4:
        raise ValueError(f"RGBA length {len(rgba)} != {width}*{height}*4")

    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag)
        crc = zlib.crc32(payload, crc) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)  # Filter type 0 (None)
        row_start = y * stride
        raw += rgba[row_start : row_start + stride]

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


class TextureAliases:
    """Keep one exact PNG for a set of VRAM hashes in a newly built pack."""

    def __init__(self) -> None:
        self.files: dict[bytes, int] = {}
        self.keys: dict[int, int] = {}

    def alias(self, key: int, png: bytes) -> bool:
        original = self.files.setdefault(png, key)
        if original == key:
            return False
        self.keys[key] = original
        return True

    def save(self, folder: Path) -> None:
        if self.keys:
            rows = (f"{key:016x}\t{target:016x}\n" for key, target in sorted(self.keys.items()))
            with (folder / "texture-aliases.tsv").open("x", encoding="ascii", newline="\n") as stream:
                stream.writelines(rows)


def emit_fighter_texpack(
    slug: str,
    built: BuiltFighterBmd,
    out_dir: Path,
    written_hashes: set[int] | None = None,
    aliases: TextureAliases | None = None,
) -> list[Path]:
    """Write lossless 32-bit RGBA PNGs for every body (tpage=0, clut) hash in model & model2, and for a weapon's.

    Files are written as `<16hex>_<slug>_c<clut:02d>_256x256.png` (and `_alt_` for Costume 2) inside `out_dir`,
    compatible directly with `--texture-pack`. The name has the size on the console; a picture is two or four times
    as large when the textures had to be made smaller to fit there. A weapon's or lightsaber's page is `_w<clut>_256x128`.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    seen = written_hashes if written_hashes is not None else set()
    emitted: list[Path] = []
    side = 256 * built.tpage0_scale
    pictures: dict[str, bytes] = {}

    def write(key: str, rgba: bytes, width: int, height: int, name: str, page: bytes, clut: tuple[int, ...], th: int) -> None:
        h = compute_vram_tex_hash_4bpp(page, clut, tw=256, th=th)
        if h in seen:
            return
        seen.add(h)
        if key not in pictures:
            pictures[key] = encode_png_rgba(rgba, width, height)
        if aliases is not None and aliases.alias(h, pictures[key]):
            return
        dst = out_dir / f"{h:016x}_{slug}_{name}_256x{th}.png"
        dst.write_bytes(pictures[key])
        emitted.append(dst)

    for cl_idx in built.used_body_cluts:
        write("1", built.tpage0_rgba, side, side, f"c{cl_idx:02d}", built.tpage0_4bpp, built.cluts[cl_idx], 256)
        write("2", built.tpage0_rgba_alt, side, side, f"alt_c{cl_idx:02d}", built.tpage0_4bpp, built.cluts_alt[cl_idx], 256)
    weapon = built.weapon_page
    for cl_idx in weapon.cluts if weapon else ():
        write("w", weapon.rgba, 256 * weapon.scale, 128 * weapon.scale, f"w{cl_idx:02d}", built.tpage1_4bpp,
              built.cluts[cl_idx], 128)

    return emitted
