# Working on OpenTerasKasi

These rules apply to human contributors and AI agents alike.

Where the work stands and what to pick up next: [docs/handoff.md](docs/handoff.md).

## Direction: a port, not an emulation

OpenTerasKasi follows the same direction Andrei set for [OpenMKSF](https://github.com/CodaLilitari/OpenMKSF) and [OpenDemolition](https://github.com/CodaLilitari/OpenDemolition): a native port, "not a glorified emulation". OpenTerasKasi replaces the PSY-Q library functions the game calls with native code ([data/library-boundary-us.tsv](data/library-boundary-us.tsv) is the first list). The first builds run the libraries recompiled over psyq-recomp's models of the console's devices as a baseline and reference to check native code against; they are not the product, and work that makes device models more faithful is off the path unless a fault in the baseline stops it serving as a reference. The rules are psyq-recomp's ([its AGENTS.md](https://github.com/CodaLilitari/psyq-recomp/blob/main/AGENTS.md#direction-replace-libraries-device-models-only-as-the-reference)).

The initial survey found no game function below `0x80065A44` that touches an I/O register, so the product should need no register-level handling at all; if a game function is later found to touch hardware directly, the commit names it.

## Generic or game-specific

Anything every PSY-Q game can use goes to [psyq-recomp](https://github.com/CodaLilitari/psyq-recomp), a submodule here: the recompiler, the runtime, the baseline's device models, the library replacements and the generic tools. Its own rules are in `psyq-recomp/AGENTS.md`. This repository keeps what is *Masters of Teräs Käsi*'s own: hashes, archive notes, config, symbol names, patches and feature glue. Change the toolkit in its own repository, then update the submodule here.

## Never commit game files

No retail game data: no disc images, no audio tracks, no files extracted from the disc or from `FILE.WFF` (executables, movies, fighters, arenas, sprites, textures, sound banks), and nothing converted from them (a texture saved as a PNG is still the texture). Screenshots of our build running are documentation, not game data, and are welcome; keep them in `docs/screenshots/` with a note of how each was made. **Recompiler output is derived from the game's code: generate it locally under `generated/` and never commit it.** Code, documentation, hashes, addresses, sizes, member names and short identifying strings are fine. `.gitignore` blocks the common extensions, but check what you stage anyway.

## Clean room

The project is Apache-2.0 with an attribution addendum. Follow psyq-recomp's clean-room rules: no code from Sony's or SN Systems' kits (decompiled library code and dumps of library code included), none from copyleft or non-commercial projects such as PS1Recomp, PSXRecomp (including MastersOfTerasKasiRecomp), sotn-decomp or PlayStation emulators, and RecompOne only file by file after review. Work from psx-spx and the game binary itself, and cite what you used in `docs/`.

## Addresses

- Plain addresses are MIPS virtual addresses in the US `SLUS_005.62` (SHA-256 `c30bc878…c363f5a5`), loaded at `0x80010000`.
- Disc positions are sectors (LBAs) of Track 01 of the US disc ([data/disc-files-us.tsv](data/disc-files-us.tsv)).

## Evidence

Every claim in `docs/` should point at something checkable: an address, a string, a hash, a file, or a source link. Mark guesses as guesses. When something turns out wrong, correct the doc rather than adding a contradicting note.

## Code

- Python tools target Python 3.10+ and prefer the standard library; name any extra dependency at the top of the script.
- Tools that read game files must be read-only.
- Game-specific code (config, patches, feature glue) is C11, built against psyq-recomp: native code in `src/`, linked in through `psx_game_init`; recompiler settings in `config/slus_00562.json`. `tools/build_headless.py` recompiles, builds and runs; its output under `generated/` and `build/` is never committed.

## Releases

GitHub builds the packages for Windows and Linux. Both are tried with the real disc before they are published, and neither contains anything from it. The steps: [docs/releasing.md](docs/releasing.md).

## Credits

Add yourself to the Credits section of `README.md` when you contribute. AI collaborators also go in `NOTICE`, whose credits the license addendum protects (`LICENSE-ADDENDUM.md`).
