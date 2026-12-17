# OpenTerasKasi

OpenTerasKasi is a native PC port in the making of **Star Wars: Masters of Teräs Käsi** (LucasArts, 1997) for the PlayStation. You will build it locally from your own US disc (SLUS-00562). [psyq-recomp](https://github.com/CodaLilitari/psyq-recomp) translates the game's MIPS code into C ahead of time and replaces Sony's PSY-Q libraries with native code.

**A port, not an emulator.** The game's own code is recompiled; calls into the PlayStation's libraries (graphics, geometry, CD, sound, controllers, memory cards, movies) land in native code, with no BIOS image. As in [OpenMKSF](https://github.com/CodaLilitari/OpenMKSF) and [OpenDemolition](https://github.com/CodaLilitari/OpenDemolition), the first builds run the libraries recompiled over psyq-recomp's models of the console's chips: that build is the baseline the native code is checked against, not the product.

**Can I play it yet?** Bring-up has started. `SLUS_005.62` (1,071 functions, 87,779 instructions, zero overlays) recompiles cleanly to C11 and runs headless (`tools/build_headless.py`) or in psyq-recomp's SDL3 window (`tools/build_play.py`) over the baseline models. In the [first headless run](docs/first-run.md), the game passes PSY-Q start-up, `PadInit`, `ResetGraph`, `CdInit`, memory-card probes and SPU setup, streams 735 sectors from Track 01 (including 65 XA audio sectors), decodes 25,792 MDEC macroblocks into VRAM, and renders the 512×128 intro movie through all 300 budgeted frames without stopping. Replacing the 174 PSY-Q library boundary calls natively and adding Red Book CD-DA playback for Tracks 02–17 are next.

[Disc notes](docs/disc-notes.md) · [First run](docs/first-run.md) · [Developer handoff](docs/handoff.md) · [Rules for contributors](AGENTS.md)

## Goals

Same long-term targets as OpenMKSF and OpenDemolition: true library-level native port (retiring the hardware device models family by family via `--disable-device`), HD texture packs, higher rendering resolution, widescreen, modern controller/keyboard rebinding, save states, shorter loads, and eventually online play.

## What is known today

- **The disc.** 17 tracks: one `MODE2/2352` data track (45,921 sectors) with four files (`/FILE.WFF`, `/MOVIE.STR`, `/SLUS_005.62`, `/SYSTEM.CNF`) plus 16 Red Book CD-DA audio tracks (Tracks 02–17). Hashes in [data/disc-us.json](data/disc-us.json), ISO file list in [data/disc-files-us.tsv](data/disc-files-us.tsv).
- **Self-contained executable, zero overlays.** `SLUS_005.62` loads at `0x80010000..0x800AB800` (entry `0x80065A44`) with 0 calls leaving the binary. The 78-entry asset and movie table (`FILE.WFF` and `MOVIE.STR`, covering 52 `.plr` fighters, 9 `.arn` arenas, 11 `.str` movies, `.tim`, `.spr`, and `resident.wsf`) lives inside the executable at `0x8008F190..0x8008F8E0` ([disc notes](docs/disc-notes.md#filewff-and-moviestr-table)).
- **A clean library boundary.** By `psxscan`'s count, **0 game functions** below `0x80065A44` touch an I/O register; all 64 hardware-touching functions sit in `0x80065D58..0x8007124C`. 174 library functions are called from game code ([data/library-boundary-us.tsv](data/library-boundary-us.tsv), [data/libraries-us.tsv](data/libraries-us.tsv)). Inline GTE accounts for 289 instructions in 14 game functions.

## Use your own disc

The tools never write to your image. Keep the image and everything extracted from it outside the checkout (here `../psx-work/motk`).

```sh
git clone --recursive https://github.com/CodaLilitari/OpenTerasKasi.git
cd OpenTerasKasi
python -B tools/motk_disc.py check --audio "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue"
python -B psyq-recomp/tools/psxdisc.py extract "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" ../psx-work/motk/extracted /SLUS_005.62 /SYSTEM.CNF
python -B psyq-recomp/tools/psxscan.py ../psx-work/motk/extracted/SLUS_005.62 --lib-start 0x80065a44 --identify --tsv ../psx-work/motk/extracted/functions-us.tsv
```

`check` compares your image with the hashes in `data/disc-us.json`. Python 3.10 or newer; standard library only.

## Recompile and run headless

```sh
python -B tools/build_headless.py --exe ../psx-work/motk/extracted/SLUS_005.62 --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi (Track 01).bin" --frames 300 --frame build/frame-motk.ppm --run --trace build/trace.txt
```

This recompiles `SLUS_005.62` into `generated/slus_00562/`, builds `build/motk-headless` with psyq-recomp's runtime, and runs it over your disc image. Needs a C11 compiler (`gcc` or `clang`). Nothing it writes is committed.

## Or play it in a window

```sh
python -B tools/build_play.py --exe ../psx-work/motk/extracted/SLUS_005.62 --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi (Track 01).bin" --sdl ../SDL3 --run
```

Uses psyq-recomp's SDL3 front end (SDL3 is not vendored: pass `--sdl` on Windows, or let `pkg-config` find it on Linux/macOS).

## No game data in this repository

No disc images, no audio tracks, no files from the disc or `FILE.WFF`, nothing converted from them, no recompiled code. Hashes, addresses, sizes and short identifying strings are fine. Details in [AGENTS.md](AGENTS.md).

## Credits

- **Andrei Kiralv**: project lead
- **Vespera** (Antigravity, Google DeepMind): repository setup, disc and executable survey, library boundary tables, disc check and build scripts, initial headless bring-up, and documentation

## License

[Apache License 2.0](LICENSE) with the [AI Attribution Addendum](LICENSE-ADDENDUM.md). Redistributions, modified or not, must keep the credits in [NOTICE](NOTICE), including those for the project's AI collaborators.

Star Wars and LucasArts are trademarks of Lucasfilm Ltd. LLC. PlayStation is a trademark of Sony Interactive Entertainment. This project is not affiliated with or endorsed by Lucasfilm, Disney, LucasArts or Sony, and it contains no game data.
