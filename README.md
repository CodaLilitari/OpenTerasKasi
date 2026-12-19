# OpenTerasKasi

OpenTerasKasi is a native PC port in the making of **Star Wars: Masters of Teräs Käsi** (LucasArts, 1997) for the PlayStation. You build it locally from your own US disc (`SLUS-00562`). [psyq-recomp](https://github.com/CodaLilitari/psyq-recomp) translates the game's MIPS code into C ahead of time and replaces Sony's PSY-Q libraries with native code.

## Play on Windows x64

**[Download OpenTerasKasi v0.3.0](https://github.com/CodaLilitari/OpenTerasKasi/releases/download/v0.3.0/OpenTerasKasi-US-win64.zip)** · [SHA-256](https://github.com/CodaLilitari/OpenTerasKasi/releases/download/v0.3.0/SHA256SUMS.txt) · [Launcher guide](docs/windows-launcher.md)

Extract the ZIP, run `OpenTerasKasi.exe` and select the CUE from your original US disc. Keep its data track and all 16 audio tracks together. Choose **Set up and play**. The [disc guide](docs/disc-notes.md) describes the soundtrack. The launcher verifies the disc, builds locally with the included tools and remembers the installation. Setup and local play work offline.

Use **Controls** for keyboard layouts and SDL3 gamepads. Enable **Auto update checks** for daily GitHub checks with approval before installation. The optional [MCP tools](docs/windows-launcher.md) start a separate offline player. Both features start off.

[![OpenTerasKasi one-time setup window](docs/screenshots/windows-setup.png)](docs/windows-launcher.md)

## Project status

**A port, not an emulator.** The game's own code is recompiled; calls into the PlayStation's libraries (graphics, geometry, CD, sound, controllers, memory cards, movies) land in native code, with no BIOS image. As in [OpenMKSF](https://github.com/CodaLilitari/OpenMKSF), [OpenDemolition](https://github.com/CodaLilitari/OpenDemolition), and [OpenEhrgeiz](https://github.com/CodaLilitari/OpenEhrgeiz), the first builds run the libraries recompiled over psyq-recomp's models of the console's chips: that build is the baseline the native code is checked against, not the product.

**Can I play it yet?** Yes — live 3D Arcade & 2-player Online Versus gameplay runs natively with **all six hardware device models switched off (`--disable-device sio0,cdrom,gpu,mdec,spu,dma`)**, complete with 24-bit MDEC intro FMVs + XA-ADPCM audio, all 18 recompiled fighter code overlays, SPU combat SFX, 16-track Red Book CD-DA John Williams soundtrack playback from your `.cue` sheet ([second run](docs/second-run.md)), and **deterministic 2-player Online Multiplayer** over Direct P2P UDP or NAT-friendly UDP Relay with LAN/Server Lobby Discovery ([online guide](docs/online.md)). `tools/gui.py` provides a point-and-click Setup, Asset Extractor, Online Lobby Browser & Launcher GUI, `tools/check_runs.py` verifies four deterministic device-free runs, `tools/check_online.py` verifies live 2-process Direct UDP & Relay matches, and `tools/build_play.py` builds the windowed SDL3 + GPU runner (`build/motk-play`).

[Screenshots](docs/screenshots/README.md) · [Online Multiplayer](docs/online.md) · [Disc notes](docs/disc-notes.md) · [First run](docs/first-run.md) · [Device-free combat & CD-DA](docs/second-run.md) · [Developer handoff](docs/handoff.md) · [Rules for contributors](AGENTS.md)

## Screenshots (device-free native build)

All five frames below were captured directly from our native build with `--disable-device sio0,cdrom,gpu,mdec,spu,dma` ([capture notes](docs/screenshots/README.md)):

| 2P Online Versus (Han Solo vs. Boba Fett) | Live 3D Arcade Fight (Bespin) |
| :---: | :---: |
| ![Han Solo vs. Boba Fett Online Versus](docs/screenshots/online-versus.png) | ![Han Solo vs. Chewbacca on Bespin](docs/screenshots/arcade-fight-bespin.png) |
| **Arcade Character Select** | **Title Screen** |
| ![Han Solo Character Select](docs/screenshots/character-select.png) | ![Masters of Teräs Käsi Title Screen](docs/screenshots/title-screen.png) |

| 24-bit MDEC Intro FMV + XA Audio |
| :---: |
| ![LucasArts 24-bit MDEC FMV](docs/screenshots/fmv-lucasarts.png) |

## Build from source (GUI Setup, Asset Extractor & Launcher)

The source distribution provides a separate interface. One way to grab your disc image (`.cue` recommended for Red Book CD-DA music, or `.bin`, `.iso`, disc folder, or `.zip` backup), verify its hashes, extract `SLUS_005.62` and all 18 fighter overlays outside the git checkout, and launch the game is the built-in zero-dependency GUI (`Python 3.10+` standard library only; uses native `tkinter` desktop UI and falls back automatically to a local browser UI via `--web` if Tk isn't installed):

- **Windows:** double-click `Setup-and-Play.cmd` (or run `python -B tools\gui.py`)
- **Linux / macOS:** run `./setup-and-play.sh` (or `python3 -B tools/gui.py`; pass `--web` to force the browser UI)

In the GUI:
1. Click **Browse File…** and select your US `SLUS-00562` `.cue` (or `.bin` / `.iso` / `.zip` / folder).
2. Confirm the external **Work / Extract Folder** (defaults to `../psx-work/motk`, outside git).
3. Click **★ Extract, Build & Play** — or step through **1. Verify Disc** → **2. Extract Assets & Overlays** → **3. Verify Device-Free Runs** → **4. Build Windowed Player** → **▶ Launch Game**.
4. For **2-Player Online Multiplayer**, pick **Host/Join Direct P2P** or **Host/Join NAT-Friendly Relay Lobby** under **Players, Controls & Online Lobbies**, click **Refresh Lobbies** to discover open LAN or Relay rooms, or toggle **Start Local Lobby/Relay Server (UDP 7847)** ([full online guide](docs/online.md)).

The setup tool keeps separate extraction folders for different ZIP backups under `disc/` in your work folder. Each distinct backup can take another disc’s worth of space. It verifies overlay contents against the project hashes.

## Keyboard and gamepads

Choose a mode under **Players, Controls & Online Lobbies** before launching. Rebuild the player after updating the toolkit. Open **Keyboard & gamepad controls** in the desktop or browser launcher for a quick reference.

- **Offline** lets one player use the keyboard or the first SDL3 gamepad. Online, each person uses those same controls on their own computer.
- **Local 2P - shared keyboard or two gamepads** enables both sets of keys and assigns the first two gamepads to P1 and P2 in connection order. If a pad disconnects, the other stays on its port.
- **Local 2P - P1 keyboard and P2 gamepad** assigns the first gamepad to P2. P2's keys still work.

For a local match, P1 chooses **VS MODE** from the main menu.

| Control | Player 1 or online | Local player 2 | SDL3 gamepad |
|---|---|---|---|
| Up / left / down / right | Arrow keys | I / J / K / L | D-pad or left stick |
| Cross / Circle / Square / Triangle | Z / X / A / S | N / M / U / O | Bottom / right / left / top |
| L1 / R1 | Q / E | Y / P | Shoulder buttons |
| L2 / R2 | 1 / 3 | 7 / 9 | Triggers |
| L3 / R3, if supported by the game | C / V | B / H | Stick clicks |
| Start / Select | Enter / Right Shift | Right Ctrl / Backspace | Start / Back or equivalent |

The keyboard map uses physical key positions on a US keyboard. With `--kb-layout wasd`, P1 can move with WASD or arrows. E or Space, F, V and C are Cross, Circle, Square and Triangle. Left Ctrl and R are L1 and R1. Q and Left Shift are L2 and R2. Z and X are the stick clicks. Tab or Right Shift selects, and Enter starts. P2 keeps the same keys in both layouts.

For `tools/build_play.py --run`, add `--p2` for two local players or `--gamepad-port 2` for keyboard versus one controller. These launchers enable digital left-stick movement by default. Pass `--no-stick-dpad` to use just the D-pad for digital movement. If starting a compiled SDL binary directly, add `--stick-dpad` to enable this translation. F11 toggles fullscreen and Escape exits.

## Goals

Same long-term targets as OpenMKSF, OpenDemolition, and OpenEhrgeiz: true library-level native port (all six hardware device models already retired via `--disable-device`), deterministic 2P online multiplayer (Direct P2P + NAT-friendly UDP Relay — already live!), HD texture packs, higher rendering resolution, widescreen, custom button rebinding, save states, and shorter loads.

## What is known today

- **The disc.** 17 tracks: one `MODE2/2352` data track (45,921 sectors) with four files (`/FILE.WFF`, `/MOVIE.STR`, `/SLUS_005.62`, `/SYSTEM.CNF`) plus 16 Red Book CD-DA audio tracks (Tracks 02–17). Hashes in [data/disc-us.json](data/disc-us.json), ISO file list in [data/disc-files-us.tsv](data/disc-files-us.tsv).
- **Main executable + 18 fighter code overlays.** `SLUS_005.62` loads at `0x80010000..0x800AB800` (entry `0x80065A44`, 1,095 functions, 88,468 instructions). Its 78-entry `FILE.WFF` / `MOVIE.STR` table sits at `0x8008F188..0x8008F8D8` ([disc notes](docs/disc-notes.md#filewff-and-moviestr-table)). Each `.plr` fighter archive carries a MIPS-I fighter-controller overlay at `+0x34800` (Slot A at `0x80151000+`, Slot B at `0x801A7800+`); deduplicated across costumes, all **18 unique fighter overlays** are catalogued in [data/overlays-us.tsv](data/overlays-us.tsv) and sliced at build time from the user's disc image.
- **Native PSY-Q library boundary, zero device models.** **0 game functions** below `0x80065A44` touch an I/O register. 62 PSY-Q library entries (`libspu`, `libcd`, `libpress`, `libetc`, `libgpu`) are replaced natively in `src/`, allowing `--disable-device sio0,cdrom,gpu,mdec,spu,dma` across all four pinned runs in [data/runs-us.json](data/runs-us.json).

## Command-line workflow (use your own disc)

The tools never write to your image. Keep the image and everything extracted from it outside the checkout (here `../psx-work/motk`).

```sh
git clone --recursive https://github.com/CodaLilitari/OpenTerasKasi.git
cd OpenTerasKasi
python -B tools/motk_disc.py check --audio "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue"
python -B tools/gui.py --extract-only --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" --work ../psx-work/motk
```

### Verify all four device-free headless runs

```sh
python -B tools/check_runs.py --exe ../psx-work/motk/extracted/SLUS_005.62 --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue"
```

This recompiles `SLUS_005.62` and all 18 fighter overlays into `generated/slus_00562/`, builds `build/motk-headless`, and checks all four pinned device-free runs against `data/runs-us.json`. Needs a C11 compiler (`gcc` or `clang`). Nothing it writes is committed.

After updating, run `git submodule update --init` and rebuild. The checkers use the shared Python tools in the pinned `psyq-recomp` revision. For `fight-2200` use the CUE with its audio tracks. The check compares the CD-DA sector count and the WAV hash. Each run uses fresh files. `--update` replaces the reference manifest only if every selected case completes and passes the output checks.

### Build and play in an SDL3 window

```sh
python -B tools/build_play.py --exe ../psx-work/motk/extracted/SLUS_005.62 --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" --disable-device sio0,cdrom,gpu,mdec,spu,dma --sdl ../SDL3 --run
```

Uses psyq-recomp's SDL3 front end (SDL3 is not vendored: pass `--sdl` on Windows, or let `pkg-config` find it on Linux/macOS).

## No game data in this repository

No disc images, no audio tracks, no files from the disc or `FILE.WFF`, nothing converted from them, no recompiled code. Hashes, addresses, sizes, short identifying strings, and screenshots of our build running (`docs/screenshots/`) are fine. Details in [AGENTS.md](AGENTS.md).

## Credits

- **Andrei Kiralv**: project lead
- **Vespera** (Antigravity, Google DeepMind): repository setup, disc and executable survey, 18 fighter overlay discovery, Red Book CD-DA CUE support, clean-room native PSY-Q library replacements (`libetc`, `libcd_direct`, `libgpu_direct`, `libpress`, `libspu`), deterministic 2P UDP & NAT-friendly Relay online multiplayer + Lobby server (`tools/lobby_server.py`, `tools/check_online.py`), device-free verification, GUI setup/asset extractor & lobby browser, build/check scripts, screenshots, and documentation
- **Coda** (Codex, OpenAI) contributed setup and run validation, GUI cancellation, relay reliability, shared toolkit integration, keyboard and gamepad support and regression tests. Coda also developed the Windows launcher, original artwork, offline setup, updates and MCP integration.

## License

[Apache License 2.0](LICENSE) with the [AI Attribution Addendum](LICENSE-ADDENDUM.md). Redistributions, modified or not, must keep the credits in [NOTICE](NOTICE), including those for the project's AI collaborators.

Star Wars and LucasArts are trademarks of Lucasfilm Ltd. LLC. PlayStation is a trademark of Sony Interactive Entertainment. This project is not affiliated with or endorsed by Lucasfilm, Disney, LucasArts or Sony, and it contains no game data.
