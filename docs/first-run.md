# The first run, 17 December 2026

This is a development log. To play the current Windows release, use the [illustrated one-time setup guide](windows-launcher.md#first-run).

`SLUS_005.62` recompiled to C11 by `psyq-recomp` (`ead0a19`) and run headless over the baseline device models with Andrei's US Track 01 disc image.

To repeat it with your own disc:

```sh
python -B tools/build_headless.py \
  --exe ../psx-work/motk/extracted/SLUS_005.62 \
  --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi (Track 01).bin" \
  --frames 300 --frame build/frame-motk.ppm --run --trace build/trace.txt
```

## The recompile

- **1,071 functions** and **87,779 instructions** (351,080 bytes of code reached; 32 starts from code pointers in data); **44 switch tables**; **59 BIOS stubs**; **0 indirect jumps without a table**; **0 load delay hazards**; **0 calls leaving the binary**.
- One non-instruction stop at `0x800760BC` in `0x80076048` (the trailing boundary between code and static data).
- Emitted 11 C files under `generated/slus_00562/` and compiled cleanly from 38 sources with `gcc` (`-std=c11`, zero warnings on runtime and `src/`).

## First blocker resolved in `psyq-recomp`

The initial probe stopped at cycle 162,301 inside 1996-era PSY-Q `PadInit` (`0x8006CB24` → `0x8006C98C` → `0x8006CAA4`) on BIOS `B(15h) OutdatedPadInitAndStart(0x20000001, 0x800ac0e8, 0, 0)`. Inspecting `PadInit` (`0x8006CB24`) and `PadRead` (`0x8006CB74`) confirmed active-low storage at `0x800AC0E8` (inverted with `nor v0, zero, v0` in `PadRead`). Implementing `B(15h)` and `B(16h) OutdatedPadGetButtons` with VBlank updates in `psyq-recomp/runtime/bios.c` (`ead0a19`) unblocked boot immediately.

Also observed in the trace: `SLUS_005.62`'s PSY-Q start-up (`0x80065A44`) links against the 8 MB devkit memory layout (`InitHeap(0x800c4bbc, 0x00733440)`, initial `$sp = 0x807FFFF8`), which mirrors cleanly onto 2 MB RAM in `psyq-recomp`.

## What ran (300 frames)

Running 300 frames completed cleanly (`stop: budget used up at 800104fc: 300 frames run`, 169,822,273 virtual cycles, 1,063 interrupts taken, zero errors or unhandled waits):

- **Console output:** `ResetGraph:jtb=800a5630,env=800a5678`, `CD_init: addr=80092280` (with one initial `VSync: timeout` during early init, then a second `CD_init`).
- **BIOS calls:** `InitHeap`, `SaveState`, `SetCustomExitFromException`, `GetB0Table`, `GetC0Table`, `FlushCache`, `CdRemove`, `_bu_init`, `InitPad`, `StartPad`, `OutdatedPadInitAndStart`, `InitCard`, `StartCard`, `_card_info` (×2), `OpenEvent` (×9), `EnableEvent` (×9), `TestEvent` (×50,540), `DeliverEvent` (×13), `ChangeClearPad` (×8), `ChangeClearRCnt` (×2), `GPU_cw`, `memcpy`, `memset`, `strlen`, `srand`, `printf`.
- **CD-ROM & streaming:** **735 sectors read**, **65 XA audio sectors played** (`Getstat` 2, `Setloc` 6, `ReadN` 5, `Pause` 5, `Init` 2, `Demute` 2, `Setmode` 2, `GetTN` 1, `GetTD` 2, `SeekL` 1, `ReadS` 1).
- **MDEC & GPU:** **25,792 macroblocks decoded** (`570,602` words in, `4,952,064` words out), **4,993,986 words transferred to VRAM**, 4 fills, 1 VRAM copy.
- **SPU:** **221,120 samples mixed** (XA movie soundtrack into SPU).
- **Rendered frame (`build/frame-motk.ppm`):** `512×128` P6 PPM with **93.0% non-zero pixels** (`182,775 / 196,608` bytes) — the LucasArts / *Masters of Teräs Käsi* intro movie actively decoding and presenting to VRAM.

## Next steps

1. Run past the intro movies (with scripted `Start`/`Cross` input in `runs/`) to reach the title screen, character select, and a live 3D fight on the baseline, checking for any missing indirect-call roots or `FILE.WFF`/CD-DA commands (`GetTN`/`GetTD`/`Play`).
2. Add Red Book CD-DA playback support in `psyq-recomp` (parsing multi-track CUE audio tracks for Tracks 02–17).
3. Identify and replace the 174 PSY-Q library boundary functions (`data/library-boundary-us.tsv`) family by family (`libetc`, `libpad`/BIOS pad, `libcd`, `libgpu`, `libpress`, `libspu`, `libcard`) and switch off the hardware device models via `--disable-device`.
