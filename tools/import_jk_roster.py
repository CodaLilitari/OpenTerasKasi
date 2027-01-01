#!/usr/bin/env python3
"""Turn characters of Jedi Knight, Mysteries of the Sith or Shadows of the Empire into an
external OpenTerasKasi optional fighter roster pack (`OTK-ROSTER v1`).

Clean-room converter: reads the user's own local retail Teras Kasi Track 01 disc
image (for template skeletons, weapon subtrees, WSF voice budgets and the nine
fighters' moves and animations) plus the user's own PC game files, and writes an external pack directory suitable for:

    build/motk-play --disc <tk.cue> --option roster=<out-dir> --texture-pack <out-dir>/textures

Example:
    python3 -B tools/import_jk_roster.py \\
        --disc "/path/to/Star Wars - Masters of Teras Kasi.cue" \\
        --jkdf2 "/path/to/JKDF2" \\
        --mots "/path/to/MotS" \\
        --out "/path/to/roster-jk-mots"
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, replace
import json
from pathlib import Path
import sys

# Ensure repository `tools/` is importable when invoked as `python3 tools/import_jk_roster.py`.
_TOOLS_DIR = Path(__file__).resolve().parent
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from jk_roster import VERSION  # noqa: E402
from jk_roster.types import FighterSpec  # noqa: E402


def _fmt_rgb_hex(rgb: tuple[int, int, int] | None) -> str:
    if rgb is None:
        return "-"
    return f"{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def format_roster_tsv(rows: list[tuple[FighterSpec, bool, bool]]) -> str:
    """Format `OTK-ROSTER v1` `roster.tsv` matching `src/roster.c` byte-for-byte.

    Each tuple is `(spec, has_model2, has_voice)`.
    """
    lines = [
        "# OTK-ROSTER v1",
        "id\tname\tgroup\ttemplate\tambient_rgb\tsaber_rgb\tflags",
    ]
    for spec, has_model2, has_voice in rows:
        flags = spec.flags
        if has_model2:
            flags |= 0x01
        else:
            flags &= ~0x01
        if has_voice:
            flags |= 0x02
        else:
            flags &= ~0x02
        if spec.saber_rgb is not None:
            flags |= 0x04
        lines.append(
            "\t".join(
                (
                    spec.id,
                    spec.name,
                    spec.group,
                    spec.template,
                    _fmt_rgb_hex(spec.ambient_rgb),
                    _fmt_rgb_hex(spec.saber_rgb) + ("/" + _fmt_rgb_hex(spec.saber_rgb2) if spec.saber_rgb2 else ""),
                    f"0x{flags:02X}" if flags else "0",
                )
            )
        )
    return "\n".join(lines) + "\n"


def _parse_slug_filter(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    slugs = [part.strip().lower() for part in raw.split(",") if part.strip()]
    return slugs or None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build an external OTK-ROSTER v1 fighter pack from Jedi Knight, Mysteries of the Sith or Shadows of the Empire."
    )
    parser.add_argument(
        "--disc",
        type=Path,
        required=True,
        help="Path to retail US Star Wars: Masters of Teras Kasi .cue (or Track 01 .bin)",
    )
    parser.add_argument(
        "--jkdf2",
        type=Path,
        default=None,
        help="Path to Jedi Knight: Dark Forces II install / Resource directory (Res2.gob, Res1hi.gob)",
    )
    parser.add_argument(
        "--mots",
        type=Path,
        default=None,
        help="Path to Mysteries of the Sith install / Resource directory (JKMRES.GOO, JKMSNDLO.GOO)",
    )
    parser.add_argument(
        "--sote",
        type=Path,
        default=None,
        help="Path to Shadows of the Empire for the PC: a folder with SDATA in it, the CD's drive, or an image of the CD",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output external roster pack directory (required unless --dry-run)",
    )
    parser.add_argument(
        "--fighter",
        type=str,
        default=None,
        help="Optional comma-separated list of fighter slugs to import (e.g. kyle_katarn,sariss,bossk)",
    )
    parser.add_argument(
        "--no-voices",
        action="store_true",
        help="Leave out imported voices and effects and keep the template fighter's sounds",
    )
    parser.add_argument(
        "--no-arenas",
        action="store_true",
        help="Leave out the arenas that are built from Jedi Knight's places",
    )
    parser.add_argument(
        "--no-texture-pack",
        action="store_true",
        help="Skip writing lossless 32-bit RGBA PNGs into <out>/textures/",
    )
    parser.add_argument(
        "--move-list",
        type=Path,
        default=None,
        help="Also write the fighters' moves as a Markdown page (docs/roster-moves.md is made with it)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Inspect and validate selected fighters without writing output files",
    )
    return parser


def run_import(args: argparse.Namespace, report=print, progress=lambda name, number, total: None) -> int:
    """`report` gets a line about everything that is finished, `progress` the name of what is about to be made."""
    if args.jkdf2 is None and args.mots is None and args.sote is None:
        print("error: supply at least one of --jkdf2, --mots or --sote", file=sys.stderr)
        return 2
    if not args.dry_run and args.out is None:
        print("error: --out is required unless --dry-run is specified", file=sys.stderr)
        return 2

    from contextlib import closing, ExitStack

    from jk_roster.manifest import select_roster
    from jk_roster.shadows import Shadows
    from jk_roster.sith import SithAssets

    slugs = _parse_slug_filter(args.fighter)
    specs = select_roster(
        has_jkdf2=(args.jkdf2 is not None),
        has_mots=(args.mots is not None),
        slugs=slugs,
        has_sote=(args.sote is not None),
    )
    if not specs:
        print("error: no fighters matched the requested source/filter options", file=sys.stderr)
        return 1

    with ExitStack() as stack:
        shadows = stack.enter_context(closing(Shadows(args.sote))) if args.sote is not None else None
        assets = stack.enter_context(SithAssets(args.jkdf2, args.mots, shadows))
        return _build(args, specs, assets, report, progress)


def _build(args, specs, assets, report, progress) -> int:
    # Deferred imports so --help and roster.tsv helpers work independently
    from jk_roster import arenas
    from jk_roster.arena import write_textures
    from jk_roster.audio import build_owsf_voice_bin
    from jk_roster.bmd import build_fighter_bmds, validate_bmd
    from jk_roster.movelist import as_page, as_text
    from jk_roster.texpack import TextureAliases, emit_fighter_texpack
    from jk_roster.tk_disc import TkDiscExtractor
    from jk_roster.portraits import render_fighter_tims
    from jk_roster.moves import Fighter
    from jk_roster.sith import load_jk_model, load_jk_model_world_pose
    from jk_roster.sabers import load_saber
    from jk_roster.styles import build_style
    from jk_roster.weapons import arm

    needed_templates = sorted({s.template for s in specs})
    places = [] if args.no_arenas else arenas.available(args.jkdf2 is not None, args.mots is not None)
    total = len(specs) + len(places)

    report(
        f"OTK-ROSTER v1 importer: {len(specs)} fighter(s), "
        f"{len(needed_templates)} TK template(s) ({', '.join(needed_templates)})"
    )

    manifest_entries: list[dict] = []
    tsv_rows: list[tuple[FighterSpec, bool, bool]] = []
    written_hashes: set[int] = set()
    move_list: list[tuple] = []
    total_pngs = 0
    aliases = None

    out_dir: Path | None = args.out
    if not args.dry_run and out_dir is not None:
        (out_dir / "fighters").mkdir(parents=True, exist_ok=True)
        if not args.no_texture_pack:
            textures = out_dir / "textures"
            textures.mkdir(parents=True, exist_ok=True)
            # The launcher supplies an empty directory. A source user may have
            # custom files or a hand-written map. Leave that map alone.
            if not any(textures.iterdir()):
                aliases = TextureAliases()

    with TkDiscExtractor(args.disc) as extractor:
        rigs = extractor.extract_templates(needed_templates)
        known: dict[str, Fighter] = {}

        def fighters(stem: str) -> Fighter:
            if stem not in known:
                known[stem] = Fighter(stem, extractor.read_wff_file(f"{stem}.plr"))
            return known[stem]

        for idx, spec in enumerate(specs, start=1):
            progress(spec.name, idx, total)
            rig = rigs[spec.template]
            jk_model = load_jk_model(assets, spec)
            weapon, gun = arm(assets, spec.weapon)
            saber = load_saber(assets, spec.saber)
            if saber is not None:
                spec = replace(spec, saber_rgb=saber.rgb[0], saber_rgb2=saber.rgb[1])
            built = build_fighter_bmds(jk_model, spec, rig, gun, weapon.hold if weapon else "rifle", saber)
            m_stats = validate_bmd(built.model_bmd, is_shadow=False)
            s_stats = validate_bmd(built.shadow_bmd, is_shadow=True)

            # Render portraits & 10-frame hologram from upright ready pose
            world_model = load_jk_model_world_pose(assets, spec)
            tims = render_fighter_tims(world_model, spec)
            for req_tim, req_sz in (
                ("strip.tim", 1568),
                ("portrait.tim", 10784),
                ("holo.tim", 20640),
            ):
                if req_tim not in tims or len(tims[req_tim]) != req_sz:
                    got = len(tims.get(req_tim, b""))
                    raise ValueError(f"{spec.id}: {req_tim} size {got} != {req_sz}")

            voice_bytes = b""
            if not args.no_voices:
                voice_bytes = build_owsf_voice_bin(assets, spec, rig.wsf_voice_budget)
            has_voice = len(voice_bytes) > 0
            # Only the sample payload is copied to the fighter's bank.
            # The OWSF header and slot records stay on the host.
            voice_payload = int.from_bytes(voice_bytes[16:20], "little") if has_voice else 0

            style = build_style(spec, assets, fighters, weapon, built.model_bmd, rig, not args.no_voices)
            if style is not None:
                move_list.append((spec, style, weapon.id if weapon else ""))

            png_count = 0
            if not args.dry_run and out_dir is not None:
                fdir = out_dir / "fighters" / spec.id
                fdir.mkdir(parents=True, exist_ok=True)
                (fdir / "model.bmd").write_bytes(built.model_bmd)
                (fdir / "model2.bmd").write_bytes(built.model2_bmd)
                (fdir / "shadow.bmd").write_bytes(built.shadow_bmd)
                for fname, payload in tims.items():
                    (fdir / fname).write_bytes(payload)
                if has_voice:
                    (fdir / "voice.bin").write_bytes(voice_bytes)
                if style is not None:
                    (fdir / "moves.bin").write_bytes(style.moves)
                    (fdir / "arms.bin").write_bytes(style.arms)
                    (fdir / "sounds.bin").write_bytes(style.sounds)

                if not args.no_texture_pack:
                    emitted = emit_fighter_texpack(
                        spec.id,
                        built,
                        out_dir / "textures",
                        written_hashes=written_hashes,
                        aliases=aliases,
                    )
                    png_count = len(emitted)
                    total_pngs += png_count

            tsv_rows.append((spec, True, has_voice))
            manifest_entries.append(
                {
                    "spec": asdict(spec),
                    "bmd_bytes": m_stats["bytes"],
                    "shadow_bytes": s_stats["bytes"],
                    "nodes": m_stats["num_nodes"],
                    "polys": m_stats["num_polys"],
                    "max_node_verts": m_stats["max_node_verts"],
                    "body_cluts": len(built.used_body_cluts),
                    "voice_bytes": len(voice_bytes),
                    "voice_payload_bytes": voice_payload,
                    "voice_budget": rig.wsf_voice_budget,
                    "texpack_pngs": png_count,
                }
            )
            report(
                f"  [{idx:2d}/{len(specs)}] {spec.id:<16} ({spec.group:<5} -> {spec.template}) "
                f"bmd={m_stats['bytes']:5d}B ({m_stats['num_nodes']:2d}n/{m_stats['num_polys']:3d}p, maxv={m_stats['max_node_verts']:2d}) "
                f"shd={s_stats['bytes']:4d}B cluts={len(built.used_body_cluts):2d} "
                f"voice={voice_payload:5d}/{rig.wsf_voice_budget}B pngs={png_count}"
            )

        arena_entries: list[dict] = []
        for idx, name in enumerate(places, start=len(specs) + 1):
            title = arenas.ARENAS[name].title
            progress(title, idx, total)
            arena = arenas.build(assets, name)
            png_count = 0
            if not args.dry_run and out_dir is not None:
                arenas.write_arena(assets, name, arena, extractor.arena_looks(arenas.RANCOR), out_dir / "arenas")
                if not args.no_texture_pack:
                    png_count = write_textures(arena, out_dir / "textures", written_hashes, aliases=aliases)
                    total_pngs += png_count
            arena_entries.append({"id": name, "title": title, **arena.counts, "texpack_pngs": png_count})
            report(f"  arena {title}: {arena.counts['faces']} faces, {arena.counts['bytes']} bytes, pngs={png_count}")

    if args.move_list is not None:
        args.move_list.write_text(as_page(move_list), encoding="utf-8")
    if not args.dry_run and out_dir is not None:
        (out_dir / "roster.tsv").write_text(format_roster_tsv(tsv_rows), encoding="utf-8", newline="\n")
        (out_dir / "arenas.tsv").write_text(
            "# id, title\n" + "".join(f"{entry['id']}\t{entry['title']}\n" for entry in arena_entries), encoding="utf-8", newline="\n")
        (out_dir / "moves.txt").write_text(as_text(move_list), encoding="utf-8", newline="\n")
        if aliases is not None:
            aliases.save(out_dir / "textures")
        manifest_doc = {
            "format": "OTK-ROSTER v1",
            "version": VERSION,
            "games": {key: str(folder.resolve()) for key, folder in (("jkdf2", args.jkdf2), ("mots", args.mots), ("sote", args.sote)) if folder},
            "fighter_count": len(tsv_rows),
            "texture_pack_pngs": total_pngs,
            "texture_pack_aliases": len(aliases.keys) if aliases is not None else 0,
            "fighters": manifest_entries,
            "arenas": arena_entries,
        }
        (out_dir / "manifest.json").write_text(
            json.dumps(manifest_doc, indent=2) + "\n",
            encoding="utf-8", newline="\n",
        )
        report(
            f"Wrote {len(tsv_rows)} fighter(s) and {len(arena_entries)} arena(s) to {out_dir} "
            f"(roster.tsv, manifest.json, {total_pngs} texture-pack PNGs)"
        )
    else:
        report(f"Dry run OK: {len(tsv_rows)} fighter(s) and {len(arena_entries)} arena(s) validated with 0 errors.")

    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return run_import(args)


if __name__ == "__main__":
    sys.exit(main())
