# Live 3D combat, Red Book CD-DA, and device-free native libraries

*17 December 2026 — `psyq-recomp` `c2c28c5`.*

> The [table of pinned runs](#pinned-deterministic-runs-toolscheck_runspy) is kept current. The rest describes the work of 17 December. Since then the interrupt controller and the timers are off as well, which makes eight device models, and the glue has changed ([handoff](handoff.md#pick-up-here-29-december-2026)).

## Fighter code overlays

Pushing past the title and character-select screens (`runs/arcade-fight.txt`) hit an indirect call at `0x8002A4CC` into `0x801A9390` — Luke Skywalker's Slot B fighter controller inside `FILE.WFF`. Inspecting `SLUS_005.62` and `FILE.WFF` revealed:

- The embedded `FILE.WFF` / `MOVIE.STR` directory sits at `0x8008F188..0x8008F8D8` (78 × 24-byte `{CdlLOC, size, char name[16]}` records, terminated by `0xFFFF`).
- Every `.plr` fighter archive (`569,344` bytes) carries a relocatable MIPS-I fighter-controller overlay at offset `+0x34800` (5.4–10.7 KB): Slot A (Player 1) loads at `0x8011C800` (code `0x80151000+`), Slot B (Player 2, `*b.plr`) loads at `0x80173000` (code `0x801A7800+`), dispatched through jump tables at `0x8008D4C0` and `0x8008D508`.
- Costume variants share byte-identical code overlays, yielding **18 unique overlays** (`hs_a/b` through `dv_a/b`, 100.0% code coverage), catalogued in [data/overlays-us.tsv](../data/overlays-us.tsv) and sliced at build time from the user's disc image.
- All 9 `.arn` arena packages (`0x39800` bytes at `0x800DA000`) are data-only.

## Red Book CD-DA soundtrack

Multi-track CUE parsing (`runtime/cdda.h`, `runtime/cdrom.c`, `runtime/libcd_direct.c`) was added to `psyq-recomp` (`ca96f9b`), serving `CdlGetTN` (17 tracks), `CdlGetTD` (Tracks 00–17 MSF starts), `CdlPlay`, and `CdlModeRept` track-looping callbacks directly from the user's `.cue` + Tracks 02–17 `.bin` files at 44.1 kHz into the SPU mixer.

## Native PSY-Q library boundary (`--disable-device sio0,cdrom,gpu,mdec,spu,dma`)

62 PSY-Q library entry points in `SLUS_005.62` are replaced natively across five clean-room glue files in `src/`:

- `src/libetc_glue.c` (5): `VSync` (`0x8006CBE4`, including critical-section `SR.IEc == 0` timeout handling matching the LucasArts movie-init bug), `startIntr`, `StopCallback`, `RestartCallback`, `startIntrDMA`.
- `src/libcd_direct_glue.c` (24): `CdInit`, `CdControl`/`F`/`B`, `CdRead`/`CdReadSync`, `CdMix`, `CdIntToPos`/`CdPosToInt`, STR ring (`StSetRing`, `StClearRing`, `StSetStream`, `CdRead2`, `StGetNext`, `StFreeRing`, `StSetMask`, `StUnSetRing`, `StCdInterrupt`), and Red Book CD-DA playback.
- `src/libgpu_direct_glue.c` (14): `ResetGraph`, `SetGraphDebug`, `DrawSyncCallback`, `SetDispMask`, `DrawSync`, `ClearImage`, `LoadImage`, `StoreImage`, `MoveImage`, `ClearOTagR`, `DrawPrim`, `DrawOTag`, `PutDrawEnv`, `PutDispEnv`.
- `src/libpress_glue.c` (6): `DecDCTReset`, `DecDCTin`, `DecDCTout`, `DecDCToutSync`, `DecDCTinCallback`, `DecDCToutCallback`.
- `src/libspu_glue.c` (13): `SpuInit`, `SpuQuit`, `SpuSetReverb`, `SpuSetReverbVoice`, `SpuSetKey`, `SpuSetKeyOnWithAttr`, `SpuGetKeyStatus`, `SpuWrite`, `SpuSetTransferStartAddr`, `SpuSetTransferMode`, `SpuIsTransferCompleted`, `SpuSetCommonAttr`, `SpuSetVoiceAttr`.
- Controllers and memory cards already go through the native BIOS layer (`OutdatedPad`, `InitPad`/`StartPad`, `bu00:`/`bu10:`), with zero SIO0 hardware accesses.

## Pinned deterministic runs (`tools/check_runs.py`)

All eight pinned runs in [data/runs-us.json](../data/runs-us.json) pass with **`--disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers`** and visually verified frames. The references were recorded again on 21 December, on a newer toolkit whose native calls take different time, so Arcade draws another opponent. On 29 December seven of the pictures were recorded once more, now [drawn as a console draws them](picture.md):

| Case | Frames | What is verified |
| --- | ---: | --- |
| `fmv-220` | 220 | 512×128 24-bit MDEC LucasArts FMV + XA-ADPCM sound (`sound.wav` hashed) |
| `movies-6900` | 6,900 | No button pressed: the logo and the whole intro, each ending by itself, then the title (`sound.wav` hashed) |
| `title-550` | 550 | 512×240 *Star Wars: Masters of Teräs Käsi* title screen |
| `charselect-850` | 850 | 512×240 Arcade Mode character select (Han Solo portrait, green 3D hologram, roster strip, Red Book CD-DA) |
| `fight-2200` | 2,200 | 512×240 live 3D Arcade fight (Han Solo vs. Boba Fett, 69 SPU SFX voices, 1,553 Red Book CD-DA sectors, `sound.wav` hashed) |
| `practice-dropkick-2162` | 2,162 | Practice: Han Solo's running drop kick lands. It stopped v0.3.0 |
| `save-prompts-1200` | 1,200 | The save screen with its prompts |
| `save-1300` | 1,300 | The options saved to a new memory card (card image hashed) |

The windowed SDL3 + Vulkan/D3D12 runner (`tools/build_play.py`) compiles and links cleanly (`build/motk-play`, 81 sources) against system SDL3 (`3.4.2`).
