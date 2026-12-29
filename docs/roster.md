# Optional JKDF2 & MotS Fighter Roster

OpenTerasKasi can load an optional external fighter roster pack built locally from your own retail copies of **Star Wars Jedi Knight: Dark Forces II** (1997) and/or **Star Wars Jedi Knight: Mysteries of the Sith** (1998). It adds up to **30 deduplicated stock multiplayer fighters** (19 from JKDF2 and 11 exclusive to MotS) alongside the retail *Masters of Teräs Käsi* roster on paged Character Select screens.

**No game data is distributed in this repository.** You build the external pack once on your own machine using [`tools/import_jk_roster.py`](../tools/import_jk_roster.py) from your own US *Masters of Teräs Käsi* disc (`SLUS-00562`) and local JKDF2/MotS game files. When `--roster` / `--option roster=<dir>` is not passed, every roster wrapper passes straight through with zero RAM, VRAM, or cycle changes — all eight pinned retail runs in [`data/runs-us.json`](../data/runs-us.json) stay 100% bit-identical.

| Character Select (`JKDF2 1/3`, Page 2/6) | Kyle Katarn vs. Darth Vader (Widescreen, 4×) | Jerec vs. Sariss (Widescreen, 4×) |
| :---: | :---: | :---: |
| [![JKDF2 Character Select page with Kyle Katarn portrait and spinning hologram](screenshots/roster-charselect-jkdf2.png)](screenshots/roster-charselect-jkdf2.png) | [![Kyle Katarn swinging a yellow lightsaber against Darth Vader](screenshots/roster-kyle-vs-vader.png)](screenshots/roster-kyle-vs-vader.png) | [![Jerec swinging a crimson lightsaber against Sariss with a blue lightsaber](screenshots/roster-jerec-vs-sariss.png)](screenshots/roster-jerec-vs-sariss.png) |

## Building a roster pack (bring your own games)

Keep your disc image, JKDF2/MotS installs, and generated roster pack outside the git checkout (for example under `../psx-work/`). Python 3.10+ with `Pillow` is required to run the importer.

### Full 30-fighter pack (JKDF2 + MotS)

```sh
python3 -B tools/import_jk_roster.py \
  --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" \
  --jkdf2 "/path/to/Star Wars Jedi Knight - Dark Forces II" \
  --mots "/path/to/Star Wars Jedi Knight - Mysteries of the Sith" \
  --out "../psx-work/roster-jk-mots"
```

### Single-game packs

- **JKDF2 only (19 fighters):** pass `--jkdf2` without `--mots`.

```sh
python3 -B tools/import_jk_roster.py \
  --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" \
  --jkdf2 "/path/to/Star Wars Jedi Knight - Dark Forces II" \
  --out "../psx-work/roster-jkdf2"
```

- **MotS only (30 fighters):** pass `--mots` without `--jkdf2`. Because MotS's `JKMRES.GOO` ships the 19 stock JKDF2 multiplayer models alongside the 11 MotS-exclusive models, a MotS-only install still builds all 30 fighters using verified `JKMSNDLO.GOO` vocal fallbacks.

```sh
python3 -B tools/import_jk_roster.py \
  --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" \
  --mots "/path/to/Star Wars Jedi Knight - Mysteries of the Sith" \
  --out "../psx-work/roster-mots"
```

### Useful importer flags

| Flag | Purpose |
| --- | --- |
| `--fighter slug1,slug2` | Build a subset by slug (for example `--fighter kyle_katarn,jerec,bossk`). |
| `--no-voices` | Skip `voice.bin` generation; custom fighters inherit their retail template's voice bank. |
| `--no-texture-pack` | Skip generating lossless 32-bit RGBA PNGs in `<out>/textures/`. |
| `--dry-run` | Parse, convert, and validate selected fighters without writing output files. |

## Playing with the enhanced roster

### Via `tools/build_play.py`

Pass `--roster <dir>`. When `<dir>/textures` exists and `--texture-pack` is not set explicitly, `tools/build_play.py` automatically attaches the lossless 32-bit HD texture pack alongside `--option roster=<dir>`.

```sh
python3 -B tools/build_play.py \
  --exe ../psx-work/motk/extracted/SLUS_005.62 \
  --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" \
  --disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers \
  --widescreen --res-scale 4 \
  --roster ../psx-work/roster-jk-mots \
  --run
```

### Via `build/motk-play` directly

```sh
./build/motk-play ../psx-work/motk/extracted/SLUS_005.62 \
  --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" \
  --disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers \
  --widescreen --res-scale 4 --stick-dpad \
  --option roster=../psx-work/roster-jk-mots \
  --texture-pack ../psx-work/roster-jk-mots/textures
```

Press **F6** in-game to toggle the HD texture pack on or off.

### Via the source GUI (`tools/gui.py`)

Set **Roster Pack Folder (optional)** to your generated `<out>` directory and click **Launch Game**; the GUI forwards `--roster <dir>` to `tools/build_play.py` for offline/local modes and automatically omits it for online sessions. Leave the field blank for vanilla retail *Masters of Teräs Käsi*.

## Character Select & combat behavior

- **Page switching:** Press **Up** or **Down** on Character Select to cycle pages (`TERAS KASI` → `JKDF2 1/3` → `JKDF2 2/3` → `JKDF2 3/3` → `MOTS 1/2` → `MOTS 2/2` → `TERAS KASI`). Returning to Page 0 restores the exact retail strip icons and slot layout.
- **Random pick:** Center slot 4 (`?`) remains **RANDOM** on every page; on custom pages it picks from the custom roster while avoiding duplicate picks in Team mode.
- **Costume 2 & mirror matches:** Hold **L1** when confirming a fighter (or pick the same custom fighter on both sides) to select Costume 2 (`model2.bmd`, `strip2.tim`, `portrait2.tim`). Lightsaber blades and swing trails stay true to each Jedi's signature color in both costumes.
- **In-game presentation:** Custom fighters get rendered strip icons, 80×128 portraits, 10-frame spinning green 3D holograms, VS-screen and fight-HUD names, victory banners, recolored lightsaber blades and swing trails (`0x8003a3fc`), dynamic shadows (`shadow.bmd`), and optional `OWSF` v1 SPU vocal patches.
- **Retail default & online safety:** The roster is registered through `psx_game_option("roster")`. With no roster option, all 18 wrappers in `src/roster.c` pass straight through untouched. Because `psyq-recomp` refuses `--option roster=...` at startup when launching online modes (`--host`, `--join`, `--relay`), online matches always stay vanilla retail and cannot desync; both `tools/build_play.py` and `tools/gui.py` automatically omit `--roster` when online flags are active.

## Complete 30-fighter roster

Each custom fighter pairs a stock JKDF2 or MotS multiplayer `.3do` mesh and voice set with a matching retail *Masters of Teräs Käsi* moveset template: **`ls`** (Luke Skywalker), **`dv`** (Darth Vader), **`hs`** (Han Solo), **`ch`** (Chewbacca), **`al`** (Arden Lyn), **`le`** (Princess Leia), or **`ho`** (Hoar).

| # | Display Name | Slug | Source | Source `.3do` | Template | Weapon / Saber Color |
| ---: | --- | --- | --- | --- | :---: | --- |
| 1 | `KYLE KATARN` | `kyle_katarn` | JKDF2 | `ky.3do` | `ls` | Lightsaber (`#FFE028` yellow) |
| 2 | `JEREC` | `jerec` | JKDF2 | `kyA19.3do` | `dv` | Lightsaber (`#FF1818` crimson) |
| 3 | `SARISS` | `sariss` | JKDF2 | `kyA9.3do` | `ls` | Lightsaber (`#4898FF` blue) |
| 4 | `YUN` | `yun` | JKDF2 | `kyA18.3do` | `ls` | Lightsaber (`#FFD020` gold) |
| 5 | `JAN ORS` | `jan_ors` | JKDF2 | `kyA10.3do` | `hs` | Blaster |
| 6 | `BOSSK` | `bossk` | JKDF2 | `kyI14.3do` | `ch` | Bowcaster (`1.07×` tall scale) |
| 7 | `GREEDO` | `greedo` | JKDF2 | `kyA17.3do` | `hs` | Blaster |
| 8 | `C-3PO` | `c3po` | JKDF2 | `kyA16.3do` | `al` | Bare-handed / martial arts |
| 9 | `DARK KYLE` | `dark_kyle` | JKDF2 | `kyE6.3do` | `dv` | Lightsaber (`#FF5010` orange) |
| 10 | `DARK RAHN` | `dark_rahn` | JKDF2 | `kyJ1.3do` | `dv` | Lightsaber (`#B040FF` purple) |
| 11 | `TRAINER KYLE` | `trainer_kyle` | JKDF2 | `kyD0.3do` | `ls` | Lightsaber (`#28FF40` green) |
| 12 | `IMP COMMANDO` | `imp_commando` | JKDF2 | `kyA11.3do` | `hs` | Blaster |
| 13 | `IMP OFFICER` | `imp_officer` | JKDF2 | `kyA12.3do` | `hs` | Blaster |
| 14 | `ADMIRAL` | `admiral` | JKDF2 | `kyG7.3do` | `hs` | Blaster |
| 15 | `KRUGON` | `krugon` | JKDF2 | `kyB3.3do` | `al` | Bare-handed / martial arts |
| 16 | `ONE-EYE` | `one_eye` | JKDF2 | `kyC5.3do` | `hs` | Blaster |
| 17 | `VEAMON` | `veamon` | JKDF2 | `kyF2.3do` | `le` | Staff |
| 18 | `SANTIAGO` | `santiago` | JKDF2 | `kyK7.3do` | `al` | Bare-handed / martial arts |
| 19 | `RUGAR` | `rugar` | JKDF2 | `kyL8.3do` | `hs` | Blaster |
| 20 | `SCOUT TROOPER` | `scout_trooper` | MotS | `kyst.3do` | `hs` | Blaster |
| 21 | `TIE PILOT` | `tie_pilot` | MotS | `kytp.3do` | `hs` | Blaster |
| 22 | `AT-AT PILOT` | `atat_pilot` | MotS | `kyap.3do` | `hs` | Blaster |
| 23 | `WEEQUAY` | `weequay` | MotS | `kywq.3do` | `ho` | Gaffi / Force pike staff |
| 24 | `REBEL SOLDIER` | `rebel_soldier` | MotS | `kyrc.3do` | `hs` | Blaster |
| 25 | `REBEL OFFICER` | `rebel_officer` | MotS | `kyro.3do` | `hs` | Blaster |
| 26 | `REBEL COMDR` | `rebel_commander` | MotS | `kyrm.3do` | `hs` | Blaster |
| 27 | `KAEROBANI` | `kaerobani` | MotS | `KYkb.3do` | `le` | Staff |
| 28 | `ABRON MAR` | `abron_mar` | MotS | `kyab.3do` | `hs` | Blaster |
| 29 | `PIRATE RAIDER` | `pirate_raider_1` | MotS | `kyPR.3do` | `hs` | Blaster |
| 30 | `PIRATE RAIDER2` | `pirate_raider_2` | MotS | `kyp2.3do` | `hs` | Blaster |

### Intentionally excluded retail duplicates

To keep the roster free of duplicates, stock JKDF2/MotS multiplayer models for characters and species already playable in *Masters of Teräs Käsi* are intentionally excluded: **Luke Skywalker**, **Darth Vader**, **Mara Jade / Dark Mara**, **Boba Fett / Jodo Kast**, **Stormtrooper**, and **Tusken Raider / Hoar**, along with CTF red/gold team recolors (`ky*red`, `ky*gold`).

## `OTK-ROSTER v1` on-disk pack format

A pack directory contains `roster.tsv`, a `fighters/<slug>/` directory per fighter, an optional `textures/` HD PNG directory, and a build summary `manifest.json`:

```text
<pack-dir>/
├── roster.tsv              # Line 1: "# OTK-ROSTER v1"; 7 tab-separated columns
├── manifest.json           # Build statistics (byte sizes, poly counts, CLUT counts)
├── textures/               # Optional 32-bit RGBA PNGs keyed by 64-bit FNV-1a VRAM hash
└── fighters/
    └── <slug>/
        ├── model.bmd       # Required: 4bpp fighter BMD (<= 92,160 B, loaded at .plr +0x1A000)
        ├── shadow.bmd      # Required: shadow BMD (<= 16,384 B, loaded at .plr +0x30800)
        ├── strip.tim       # Required: 32x32 8bpp TIM (exact 1,568 B) for select strip & VS icon
        ├── portrait.tim    # Required: 80x128 8bpp TIM (exact 10,784 B) for Character Select
        ├── holo.tim        # Required: 10 concatenated 40x100 4bpp TIMs (exact 20,640 B)
        ├── model2.bmd      # Optional: Costume-2 BMD (fallback tints body CLUTs 0..23 in RAM)
        ├── strip2.tim      # Optional: Costume-2 32x32 8bpp TIM (fallback tints strip.tim CLUT)
        ├── portrait2.tim   # Optional: Costume-2 80x128 8bpp TIM
        └── voice.bin       # Optional: OWSF v1 SPU ADPCM vocal overlay (<= 105,472 B compacted)
```

### `roster.tsv` schema

Line 1 must be `# OTK-ROSTER v1`, line 2 must be the header `id\tname\tgroup\ttemplate\tambient_rgb\tsaber_rgb\tflags`, followed by up to 64 fighters:

- `id`: lowercase slug (`[a-z0-9_]+`, 1–31 chars), matching `fighters/<id>/`.
- `name`: uppercase HUD/select display name (1–16 chars).
- `group`: page group label (1–12 chars; contiguous rows with the same group paginate at 8 fighters per page).
- `template`: retail Teräs Käsi template stem (`hs`, `al`, `ch`, `th`, `ho`, `ls`, `bf`, `le`, `dv`) or hex fighter code.
- `ambient_rgb` / `saber_rgb`: 6-digit `RRGGBB` hex or `-`.
- `flags`: bitmask (`0x01` has `model2.bmd`, `0x02` has `voice.bin`, `0x04` Jedi lightsaber).

### `OWSF` v1 (`voice.bin`)

`OWSF` v1 is a 20-byte header (`"OWSF"`, version `1`, mode `0` full / `1` partial overlay, `entry_count <= 32`, 16-byte-aligned `adpcm_bytes`), followed by `entry_count × 20 B` descriptors (`slot_id`, `offset`, `size`, `volume 0..128`, `sample_rate_hz` — typically `11025`) and raw PlayStation SPU-ADPCM blocks. At match load (`0x80051fd4`, right after `CdReadSync`), [`src/roster.c`](../src/roster.c) compacts the custom clips with the template's untouched weapon/foley clips into the 105,472-byte `.plr` SPU bank and rewrites the active bank's descriptor pointer into unused scratch RAM (`0x800D1200` / `0x800D1400`).

## For developers

- **Runtime:** [`src/roster.h`](../src/roster.h), [`src/roster.c`](../src/roster.c), 18 `motk_roster_*` wrappers in [`config/slus_00562.json`](../config/slus_00562.json), plus 2 call-outs from [`src/picture.c`](../src/picture.c) (`motk_print`, `motk_trail`).
- **Converter:** [`tools/import_jk_roster.py`](../tools/import_jk_roster.py) and [`tools/jk_roster/`](../tools/jk_roster/) (GOB/GOO/CMP/MAT/3DO readers, Teräs Käsi disc template extractor, BMD/shadow compiler, software portrait/hologram renderer, SPU-ADPCM `OWSF` v1 encoder, and HD texture pack emitter).
- **Tests:** [`tests/test_roster_runtime.py`](../tests/test_roster_runtime.py), [`tests/test_jk_sith.py`](../tests/test_jk_sith.py), and [`tests/test_jk_bmd.py`](../tests/test_jk_bmd.py) (all strictly clean-room using synthetic fixtures).
