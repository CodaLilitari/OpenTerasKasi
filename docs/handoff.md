# Handoff, December 2026

## Pick up here (17 December 2026)

OpenTerasKasi was set up by Vespera (Antigravity, Google DeepMind) using the exact clean-room `psyq-recomp` layout and Apache-2.0 + AI Attribution Addendum established for OpenMKSF:

- **Disc & binary surveyed** ([disc-notes.md](disc-notes.md), [data/disc-us.json](../data/disc-us.json), [data/disc-files-us.tsv](../data/disc-files-us.tsv)): US disc `SLUS-00562` (Track 01 data + Tracks 02–17 CD-DA audio). Single self-contained executable `SLUS_005.62` (1,071 functions, 0 overlays, 0 game-code I/O accesses, 174 library boundary calls in [data/library-boundary-us.tsv](../data/library-boundary-us.tsv)).
- **First headless run passing** ([first-run.md](first-run.md)): with `psyq-recomp` at `ead0a19` (adding `B(15h) OutdatedPadInitAndStart` and `B(16h) OutdatedPadGetButtons`), `SLUS_005.62` compiles cleanly and runs 300 frames headless, streaming `/MOVIE.STR` with XA audio and decoding 25,792 MDEC macroblocks into VRAM (`512×128` frame, 93.0% non-zero).
- **Tools & tests ready:** `tools/motk_disc.py`, `tools/build_headless.py`, `tools/build_play.py`, and `tests/test_motk_setup.py` (all passing).

## Open threads, in order

1. **Menu & fight bring-up on baseline:** run longer headless traces (and scripted `Start`/`Cross` presses in `runs/`) past the intro movies into the title screen, character select, and a 3D match. Confirm whether any indirect call targets need to be added to `config/slus_00562.json` (`roots`) and capture frame/sound checks.
2. **CD-DA audio (Tracks 02–17):** `SLUS_005.62` already issues `GetTN` and `GetTD` during boot; add multi-track CUE Red Book CD-DA support in `psyq-recomp` so stage music plays natively.
3. **Native library replacements (retiring device models):** map the 174 boundary addresses in `data/library-boundary-us.tsv` onto `psyq-recomp`'s clean-room replacements (`libetc`, `libpad`/BIOS pad, `libcd_direct`, `libgpu_direct`, `libpress`, `libspu`, `libmcrd`/card) and verify with `--disable-device sio0,cdrom,gpu,mdec,spu,dma` just as in OpenMKSF.
4. **Archive tooling (`FILE.WFF`):** optionally write a read-only `tools/motk_wff.py` inspector using the 78-entry table at `0x8008F190` in `SLUS_005.62` to aid HD texture / model modding later.
