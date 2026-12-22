# Handoff, December 2026

## Pick up here (22 December 2026)

Red reviewed v0.3.0 by playing it, fixed what stopped or went wrong, and moved the game to the current toolkit. **v0.3.0 is still the latest release and has none of this.**

### Faults in v0.3.0, fixed here

1. **No movie ended by itself.** The game waits for the library to say that the end frame has come, and our `StSetStream` never said it, so every movie ran on into the next ones on the disc. After the LucasArts logo the picture stood still at "STAR WARS" for a minute and a half. After the intro, or after an Arcade ending, the other fighters' endings followed. Only Start got past them. Now the intro leads to the title, the title goes round between its records, demo fights and the intro, and an ending leads to the credits. Pinned as `movies-6900`.
2. **The running drop kick stopped the game** with Han Solo and Arden Lyn (`call to 80033e74`). Only the fighters' overlays use that function, and the recompiler did not look there. It now [analyses overlays and main program together](https://github.com/CodaLilitari/psyq-recomp/blob/main/docs/architecture.md#4-what-exists). Pinned as `practice-dropkick-2162`.
3. **The save, load and format screens showed no prompts.** The game adds that text to a drawing list after it has submitted the list, which works on the console because the GPU is still reading. The toolkit now reads a list only when the game could notice. Pinned as `save-prompts-1200` and `save-1300`.
4. **A skipped movie left its last sound sample behind** as a constant offset: the old `fight-2200` recording sits at level 3785 between movie and music, the new one is silent there.
5. **One datagram could stop the relay server.** A packet from source port 0 raised an error in [lobby_server.py](../tools/lobby_server.py). It is now ignored ([test](../tests/test_check_online.py)).

### On the current toolkit

- **All eight device models are off.** The interrupt controller and the timers followed the other six. [libetc_glue.c](../src/libetc_glue.c) names libetc's eleven functions and the new [libapi_glue.c](../src/libapi_glue.c) the five root counter functions. 73 library functions are native now.
- **The pin had to move for another reason.** The toolkit of v0.3.0 contained [library code translated from a game](https://github.com/CodaLilitari/psyq-recomp/blob/main/docs/handoff.md#library-code-taken-out). It is out of the toolkit's `main`, but still in the source bundled with the v0.3.0 download.
- **Every library call was compared with the original.** [probes/](../probes/README.md) has the scripts and the differences that remain.
- **The references were recorded again**, after looking at each frame. Native calls take different time, so the title and character select are caught a moment earlier or later, and Arcade's opponent, which the game draws from the timer, is now Boba Fett.
- **A release packages every file in `src/`.** The list used to be typed by hand and would have missed `libapi_glue.c` ([test](../tests/test_package_windows.py)).

### Checked

- **Recorded runs:** `python -B tools/check_runs.py`, all eight, on Linux with gcc.
- **Windows, under Wine.** [package_windows.py](../tools/package_windows.py) built the release ZIP with the compiler and Python it bundles, without the launcher window, which needs Microsoft's C# compiler. The ZIP's one-time setup built the game from the disc, and that Windows player gave all eight runs exactly, cycle counts and saved card included. `--verify-reference` and every MCP preset passed.
- **Online:** [direct and through the relay](online.md#end-to-end-verification-21-december-2026), 59 of 59 state comparisons each, no desyncs.
- **Library calls:** compared with the originals, the movie functions also with 5,000 made-up movies ([probes/](../probes/README.md)).
- **Played by script, no stops:** every entry of the main menu; a save, a load and a cold start with the saved options; eight random VS fights; every sequence in the command lists of the eight starting fighters, bare-handed and armed, and of Darth Vader, Mara Jade, Jodo Kast, the Stormtrooper and Slave Leia (the game keeps those five locked, so they were chosen by writing the choice into memory, in a private build).
- **Played to the end:** Arcade with Han Solo, through the ending and the credits back to the title; Survival, won and lost; Team Battle with one and with two players; all nine ending movies; and twelve minutes with no button pressed. The opponents were kept at one hit left, again in a private build. Winning Arcade said "Stormtrooper released" and winning Survival "Jodo Kast released", so fighters unlock by playing.
- **Rendering:** at 1x the player window's renderer draws all eight recorded scenes like the software renderer, within 0.7 of 255 levels on average. At 4x they are the same scenes with finer edges. This was a Vulkan driver without a graphics card.
- **Not checked:** the launcher window, Direct3D 12, sound output and controllers on a real Windows PC; two PCs over the internet; unlocking Darth Vader, Mara Jade and Slave Leia by playing.

### Next, in order

1. **A release.** The downloads still have the faults above. [Packaging](windows-launcher.md#building-and-distributing-a-release) needs Windows x64, and the result needs a run there.
2. **Real hardware.** Physical controllers, and a match between two PCs over the internet.
3. **The goals.** Widescreen, higher resolution and texture packs come from the toolkit's renderer and need tuning for this game. An inspector for `FILE.WFF` (`0x8008F188`) would help with textures.
4. **PAL and Japanese discs**, if anyone wants them.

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
- **All six hardware device models switched off (`--disable-device sio0,cdrom,gpu,mdec,spu,dma`):** 62 PSY-Q library entry points replaced natively across `src/libetc_glue.c`, `src/libcd_direct_glue.c`, `src/libgpu_direct_glue.c`, `src/libpress_glue.c`, and `src/libspu_glue.c`. IRQ (`I_STAT`/`I_MASK`) and the root-counter timer registers remained until 21 December.
- **Four pinned deterministic runs passing (`tools/check_runs.py`):** `fmv-220` (512×128 24-bit LucasArts FMV + XA sound), `title-550` (title screen), `charselect-850` (Arcade Mode Han Solo + green 3D hologram), and `fight-2200` (live 3D Bespin fight Han Solo vs. Chewbacca, 556,262 polygons, 65 SPU voices, 1,552 CD-DA sectors + WAV hash).
- **Deterministic 2-player Online Multiplayer (`docs/online.md`):** Direct P2P UDP (`--host` / `--join`), NAT-friendly UDP Relay & Lobby Directory (`tools/lobby_server.py`, UDP `7847`), LAN discovery (`UDP 7846`), and integrated GUI Lobby Browser (`tools/gui.py`), verified live by `tools/check_online.py` across 1,780 frames of Han Solo vs. Boba Fett (59/59 bit-identical 30-frame fingerprints, 0 desyncs, byte-identical final frames over both Direct UDP and Relay with `PSX_NET_LAG=25:5`).
- **SDL3 + Vulkan/D3D12 player building cleanly:** `tools/build_play.py` builds `build/motk-play` against SDL3 with `gpu_hw.c`, `png_io.c`, and `net.c`.
