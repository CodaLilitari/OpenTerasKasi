# Handoff, December 2026

## Windows release v0.3.0

See [the launcher guide](windows-launcher.md) for packaging, updates, troubleshooting and the offline MCP interface. The release bundles the toolkit at [v0.1.0-preview.2](https://github.com/CodaLilitari/psyq-recomp/releases/tag/v0.1.0-preview.2). Keep the [agent presets](../launcher/agent.json), [run manifest](../data/runs-us.json) and [packaged input scripts](../tools/package_windows.py) in sync.

The December 19 verification reproduced all four [headless cases](../data/runs-us.json) from a verified US disc, including the reference audio hashes. Repeat the disc tests after any change to the runtime or game glue. The [setup tests](../tests/test_launcher_setup.py) and [disc tests](../tests/test_launcher_disc.py) use synthetic fixtures.

The Windows release passed setup, a cached restart, rejection of a bad replacement CUE and the movie check. Both direct and relay loopback matches using the installed players reproduced all 59 state comparisons per match over 1,780 frames with 25 ms simulated one-way latency and 5 ms jitter. The final PPM hash for both was `4a519c4f677ff0ccf35327412019098547dc07cee56abd06584e427a9c3d75fa`. The MCP adapter reproduced the PPM hashes of all named reference checkpoints in the preset list. See the [online test](../tools/check_online.py) and [agent guide](windows-launcher.md#local-mcp-control).

## Verification changes (19 December 2026)

The [controls guide](../README.md#keyboard-and-gamepads) covers local play on one keyboard, two gamepads, or a keyboard and one controller. The SDL launcher enables left-stick movement on digital pads. The toolkit tests inject keyboard events and use virtual gamepads. Physical controllers and retail matches still need a hardware check.

Update the toolkit submodule and rebuild both runners. [Scripted runs](../tools/check_runs.py) now reject stale files, incomplete frame or audio output and unexpected stops, including during `--update`. The [audio test](../tests/test_check_runs.py) checks that changing the CD-DA count alone fails the fight comparison.

[Online verification](online.md#checking-a-match) now checks the full match and relay shutdown. [Setup tests](../tests/test_motk_setup.py) cover separate ZIP backups, overlay hashes, failure reporting and cancellation. Run `python -B -m unittest discover tests -v` with the toolkit present. The historical notes below describe earlier revisions.

## Earlier results (17 December 2026)

OpenTerasKasi has reached **full device-free live 3D gameplay, Red Book CD-DA soundtrack, GUI Setup/Asset Extractor, and deterministic 2-player Online Multiplayer** (`psyq-recomp` `6e0c9f5`):

- **18 fighter overlays recompiled:** all 9 fighters × 2 slots (`hs_a/b`..`dv_a/b`) catalogued in [data/overlays-us.tsv](../data/overlays-us.tsv), sliced and SHA-256-verified from `/FILE.WFF` at build time, with 24 overlay-called main roots in `config/slus_00562.json`.
- **Red Book CD-DA audio working:** `psyq-recomp`'s multi-track CUE parser and 75 Hz CD-DA sector feeder mix Tracks 02–17 at 44.1 kHz into the SPU alongside SFX and XA movie audio.
- **All six hardware device models switched off (`--disable-device sio0,cdrom,gpu,mdec,spu,dma`):** 62 PSY-Q library entry points replaced natively across `src/libetc_glue.c`, `src/libcd_direct_glue.c`, `src/libgpu_direct_glue.c`, `src/libpress_glue.c`, and `src/libspu_glue.c`. Only IRQ (`I_STAT`/`I_MASK`) and root-counter timer registers remain.
- **Four pinned deterministic runs passing (`tools/check_runs.py`):** `fmv-220` (512×128 24-bit LucasArts FMV + XA sound), `title-550` (title screen), `charselect-850` (Arcade Mode Han Solo + green 3D hologram), and `fight-2200` (live 3D Bespin fight Han Solo vs. Chewbacca, 556,262 polygons, 65 SPU voices, 1,552 CD-DA sectors + WAV hash).
- **Deterministic 2-player Online Multiplayer (`docs/online.md`):** Direct P2P UDP (`--host` / `--join`), NAT-friendly UDP Relay & Lobby Directory (`tools/lobby_server.py`, UDP `7847`), LAN discovery (`UDP 7846`), and integrated GUI Lobby Browser (`tools/gui.py`), verified live by `tools/check_online.py` across 1,780 frames of Han Solo vs. Boba Fett (59/59 bit-identical 30-frame fingerprints, 0 desyncs, byte-identical final frames over both Direct UDP and Relay with `PSX_NET_LAG=25:5`).
- **SDL3 + Vulkan/D3D12 player building cleanly:** `tools/build_play.py` builds `build/motk-play` against SDL3 with `gpu_hw.c`, `png_io.c`, and `net.c`.

## Open threads, in order

1. **Full roster & mode sweep:** add scripted runs exercising every fighter overlay (including unlockables like Darth Vader and Stormtrooper), versus mode, training, survival, and memory-card save/load (`bu00:BASLUS-00562MASTERS`).
2. **Inline `libgte` & native enhancements:** optionally replace `libgte` calls natively, add widescreen aspect / high-res rendering presets, and build a read-only `FILE.WFF` asset inspector (`0x8008F188`) for HD texture replacement.
3. **PAL / JP builds:** add `SLES` / `SLPS` disc manifests if additional regions are needed.
