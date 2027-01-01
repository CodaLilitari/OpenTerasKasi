# OpenTerasKasi

Play **Star Wars: Masters of Teräs Käsi** (LucasArts, 1997) on Windows or Linux with your own US PlayStation disc. **v0.7.0** includes two players. **Native C** is the whole game rewritten in C: movies, menus, fights, saves and the optional Jedi Knight roster, without any recompiled game code. **Classic** is translated from your disc when you set it up. Both use the same disc files, memory cards and controls.

> **Development preview on this branch.** The new [Shadows of the Empire roster](docs/shadows.md) adds 15 offline fighters. Choose **Fighters → Shadows of the Empire → Folder…** or **Image…** and build once. Shadows works by itself or alongside both Jedi Knight games for 49 extra fighters and six extra arenas. Public v0.7.0 has the Jedi Knight roster only.

## Play on Windows or Linux

| Windows 10 or 11, x64 | Linux, x64 |
| :---: | :---: |
| **[OpenTerasKasi-US-win64.zip](https://github.com/CodaLilitari/OpenTerasKasi/releases/download/v0.7.0/OpenTerasKasi-US-win64.zip)** | **[OpenTerasKasi-US-linux-x64.tar.gz](https://github.com/CodaLilitari/OpenTerasKasi/releases/download/v0.7.0/OpenTerasKasi-US-linux-x64.tar.gz)** |
| with .NET Framework 4.8 | with glibc 2.35 or newer, as in Ubuntu 22.04, Debian 12 or Fedora 36 |
| [Windows guide](docs/windows-launcher.md) | [Linux guide](docs/linux-launcher.md) |

[v0.7.0 release notes](https://github.com/CodaLilitari/OpenTerasKasi/releases/tag/v0.7.0) · [SHA-256](https://github.com/CodaLilitari/OpenTerasKasi/releases/download/v0.7.0/SHA256SUMS.txt)

1. Extract the entire package and open **`OpenTerasKasi.exe`** on Windows, or **`OpenTerasKasi`** on Linux. Keep the `app` folder beside it.
2. Drop your US **CUE** (`SLUS-00562`) onto the window, or choose **Browse…**. Keep all [17 tracks](docs/disc-notes.md) with it, including the 16 music tracks. A data-only ISO will not work.
3. Keep **Native C** checked, or clear the box for **Classic**.
4. Choose **Set up and play**. Setup checks and copies your tracks offline. Then Native C is ready to run. Classic takes a few extra minutes to compile. The package has all it needs.

**Next time**, open the same file and choose **Play**. **Start** skips a movie. Switch players with the same box: the launcher can build Classic later from its local copy. Keep your original disc image as a backup.

**Own Jedi Knight or Mysteries of the Sith?** Choose **Fighters** in the launcher. It makes [up to 34 more fighters and six arenas](#fighters-from-jedi-knight) from your own copy.

| First launch · Set up and play | Later launches · Play |
| --- | --- |
| [![OpenTerasKasi one-time disc setup](docs/screenshots/windows-setup.png)](docs/screenshots/windows-setup.png) | [![OpenTerasKasi ready to play after setup](docs/screenshots/windows-ready.png)](docs/screenshots/windows-ready.png) |

[Controls and gamepads](#keyboard-and-gamepads) · [Online play](docs/windows-launcher.md#online-play) · [Saves](docs/windows-launcher.md#saves-and-recovery) · [All launcher screens](docs/screenshots/README.md#launcher)

[Daily update checks](docs/windows-launcher.md#optional-updates) and the [local MCP tools](docs/windows-launcher.md#local-mcp-control) are off by default. Each update requires approval before download.

## Project status

### What changed in v0.7.0

- **The movies play in Native C.** The LucasArts logo, the intro and the nine endings, with their sound. **Start** skips them. The logo and the intro also stop at the four buttons for the right thumb. **Skip movies** on the [Picture](docs/picture.md) page begins at the title and leaves the endings out.
- **Every routine of the game is now in C,** [1,082 of 1,082](docs/port.md#what-is-native). The movie player had the last five. On one clock, its pictures and sound are [the same as the original's](docs/port.md#the-movies) in the logo, the whole intro and all nine endings.
- **A new installation begins with Native C.** If you have the game already, the launcher keeps the player you use.
- **Arcade ends with the credits for a fighter from Jedi Knight,** no longer with the ending of the one whose place they take.

### What v0.6.0 brought

- **A standalone [C player](docs/port.md).** Character selection, all 18 fighter overlays, combat, rounds, results, Practice, card saves and the custom roster run in C. It builds without the game and reads your files at play time.
- **[Fighter voices and effects](docs/port.md#listen-to-an-import).** Rebuild older packs in **Fighters** to hear Jerec's campaign voice in place of borrowed grunts. Repeated hits cycle through takes and simultaneous hurt reactions no longer pile up on one fighter. The mixer also handles loud overlapping effects more cleanly.
- **[Shared HD textures](docs/roster.md#the-files-of-a-roster).** A full roster now stores 174 distinct pictures for 1,346 texture keys. That saved 30 MiB in our two-game installation.
- **[Online Versus](docs/online.md).** Use the same release, the same Native C setting and the same screen ratio. Windows and Linux can play together. Extra fighters and arenas stay offline.
- **[Local testing](docs/windows-launcher.md#local-mcp-control).** Native C has its own MCP presets. `native-roster` uses the in-game selector and plays a Practice match with your imported fighters.

[Upgrading](docs/windows-launcher.md#coming-from-an-earlier-version) reuses your disc copy, saves and settings. The [Picture](docs/picture.md) page still offers widescreen, higher resolutions and the optional lightsaber display.

There are [eleven recorded runs for Native C](data/native-runs-us.json) and [eight for Classic](data/runs-us.json). They check the players separately, including frame hashes, audio and memory-card behavior. See [how we compare them](docs/port.md#compare-the-code).

[Screenshots](docs/screenshots/README.md) · [The picture](docs/picture.md) · [Fighters from Jedi Knight](docs/roster.md) · [Online Multiplayer](docs/online.md) · [Disc notes](docs/disc-notes.md) · [First development run](docs/first-run.md) · [Device-free combat & CD-DA](docs/second-run.md) · [Developer handoff](docs/handoff.md) · [Making a release](docs/releasing.md) · [Rules for contributors](AGENTS.md)

## Gameplay screenshots

### Fighters from Shadows of the Empire

**Development preview on this branch.** Dash can launch a seeker, Fett has a wrist flamethrower and a rocket, and the loader droid can throw cargo or extend a [two-stage hydraulic arm](docs/screenshots/shadows-ram.png) across the gap between fighters. The [full preview guide](docs/shadows.md) covers the PC CD, controls and which moves have been adapted. [See all 15 move lists](docs/roster-moves.md#dash-rendar).

| Pick your games | Dash against Fett in Native C |
| :---: | :---: |
| [![Windows Fighters page showing a Shadows CD image](docs/screenshots/windows-shadows.png)](docs/screenshots/windows-shadows.png) | [![Dash lands the opening shot of his double burst](docs/screenshots/shadows-burst.png)](docs/screenshots/shadows-burst.png) |

| Suprosa loader extending one arm | Swoop rider on foot |
| :---: | :---: |
| [![The loader’s end plate strikes a stormtrooper at the waist](docs/screenshots/shadows-ram.png)](docs/screenshots/shadows-ram.png) | [![The rider tackles a scout trooper at Canyon Oasis](docs/screenshots/shadows-rider.png)](docs/screenshots/shadows-rider.png) |

Select **Picture → Life bars and names → Aurebesh + readable** for the widescreen HUD shown here. Both **Native C** and **Classic** support that display. [See the loader as player two in Versus](docs/shadows.md#playing-from-the-other-side). [Capture settings and replay inputs](docs/screenshots/README.md#shadows-preview).

### Native C in v0.6.0

| Native C · Jerec vs. Bossk with the JKDF2 pack | Native C · Han's running drop kick in Practice |
| :---: | :---: |
| [![Jerec and Bossk face off in the snow with their names above the fight](docs/screenshots/native-jerec-bossk.png)](docs/screenshots/native-jerec-bossk.png) | [![Han lands a running drop kick for 40 damage](docs/screenshots/native-practice-kick.png)](docs/screenshots/native-practice-kick.png) |

Both frames came from [v0.6.0 running on Windows](docs/screenshots/README.md#native-c-in-v060) at 4× in widescreen. [Build the extra fighters](docs/roster.md#build-the-roster-in-the-launcher) from your own Jedi Knight games.

### Earlier Classic captures

<details>
<summary>View the older widescreen and original-resolution captures, including the original HUD</summary>

| Carbon Freezing Chamber, Widescreen at 4× | Endor, Widescreen at 4× |
| :---: | :---: |
| [![Han Solo vs. Thok in widescreen](docs/screenshots/carbon-freeze-widescreen.png)](docs/picture.md) | [![Han Solo vs. Hoar in widescreen](docs/screenshots/endor-widescreen.png)](docs/picture.md) |

[What the settings do](docs/picture.md). The following captures use the game’s original resolution.

The [launcher gallery](docs/screenshots/README.md#launcher) shows the interface. See [capture details](docs/screenshots/README.md#gameplay-and-movie-captures) for the original frames.

| 2P Online Versus (Han Solo vs. Boba Fett) | Live 3D Arcade Fight (Bespin) |
| :---: | :---: |
| ![Han Solo vs. Boba Fett Online Versus](docs/screenshots/online-versus.png) | ![Han Solo vs. Chewbacca on Bespin](docs/screenshots/arcade-fight-bespin.png) |
| **Arcade Character Select** | **Title Screen** |
| ![Han Solo Character Select](docs/screenshots/character-select.png) | ![Masters of Teräs Käsi Title Screen](docs/screenshots/title-screen.png) |
| **Practice: Han Solo's Running Drop Kick** | **Saving to a Memory Card** |
| ![Han Solo's drop kick lands in Practice mode](docs/screenshots/practice-drop-kick.png) | ![The save screen asks for START](docs/screenshots/save-prompt.png) |

| 24-bit MDEC Intro FMV + XA Audio | The Intro, With No Button Pressed |
| :---: | :---: |
| ![LucasArts 24-bit MDEC FMV](docs/screenshots/fmv-lucasarts.png) | ![The intro's opening crawl](docs/screenshots/intro-crawl.png) |

</details>

## Keyboard and gamepads

Choose a player mode in the launcher. Open [**Controls**](docs/screenshots/windows-controls.png) to switch between **Classic** and **WASD**. The table below shows the Classic key layout. The engine choice is independent of the keyboard layout.

- **Solo** lets P1 use the keyboard or first SDL3 gamepad.
- **Two players** supports a shared keyboard or two gamepads in connection order. If a pad disconnects, the other stays on its port.
- **Keyboard + pad** puts P1 on the keyboard and the first controller on P2. P2 can still use the local P2 keys.
- [**Online…**](docs/windows-launcher.md#online-play) uses the primary controls on each computer.

For a local match, P1 chooses **VS MODE** from the main menu.

| Control | Player 1 or online | Local player 2 | SDL3 gamepad |
|---|---|---|---|
| Up / left / down / right | Arrow keys | I / J / K / L | D-pad or left stick |
| Cross / Circle / Square / Triangle | Z / X / A / S | N / M / U / O | Bottom / right / left / top |
| L1 / R1 | Q / E | Y / P | Shoulder buttons |
| L2 / R2 | 1 / 3 | 7 / 9 | Triggers |
| L3 / R3, if supported by the game | C / V | B / H | Stick clicks |
| Start / Select | Enter / Right Shift | Right Ctrl / Backspace | Start / Back or equivalent |

The keyboard map uses physical key positions on a US keyboard. Open **Controls** and choose **WASD**, or use `--kb-layout wasd`. P1 can move with WASD or arrows. E or Space, F, V and C are Cross, Circle, Square and Triangle. Left Ctrl and R are L1 and R1. Q and Left Shift are L2 and R2. Z and X are the stick clicks. Tab or Right Shift selects, and Enter starts. P2 keeps the same keys in both layouts.

**F11** toggles fullscreen and **Escape** exits. **F1** to **F4** change [the picture](docs/picture.md#the-settings).

### Source launcher options

For `tools/build_play.py --run`, add `--p2` for two local players or `--gamepad-port 2` for keyboard versus one controller. These launchers enable digital left-stick movement by default. Pass `--no-stick-dpad` to use just the D-pad for digital movement. If starting a compiled SDL binary directly, add `--stick-dpad` to enable this translation.

### Fighters from Jedi Knight

If you own **Star Wars Jedi Knight: Dark Forces II** or **Mysteries of the Sith**, OpenTerasKasi can bring their characters into the game: up to **34 fighters**, among them Kyle Katarn and all seven Dark Jedi. Each has a moveset, a weapon and sounds of his own, made on your computer from your own disc and your own games. Six arenas come with them: the **Valley of the Jedi** and its **tower**, the Sith temple on **Dromund Kaas**, **Canyon Oasis**, **Battleground Jedi** and **Jedi High School**. Choose **Fighters** in the launcher, or [build them from source](docs/roster.md#build-it-from-source). Without them the game is unchanged. See [the guide](docs/roster.md) and [what each fighter can do](docs/roster-moves.md).

| Jerec's lightning | Canyon Oasis |
| :---: | :---: |
| [![Jerec holds Kyle Katarn in his lightning](docs/screenshots/roster-jerec-lightning.png)](docs/roster.md) | [![Yun against Kyle Katarn on a metal deck in a pool between cliffs](docs/screenshots/roster-arena-oasis.png)](docs/roster.md#the-arenas) |

## Build from source

The [Windows and Linux packages](#play-on-windows-or-linux) include the standalone player and handle Classic compilation for you. For development, asset extraction or lobby browsing, use the separate Python interface below. The [v0.6.0 source ZIP](https://github.com/CodaLilitari/OpenTerasKasi/releases/download/v0.7.0/OpenTerasKasi-v0.6.0-source.zip) includes the pinned toolkit. GitHub’s automatic source archives omit that submodule.

The source GUI uses Python 3.10+ with Tk or a local browser. Building the windowed player from source also requires a C11 compiler and SDL3 development files. In the source GUI, choose a mode under **Players, Controls & Online Lobbies**. Rebuild after updating the toolkit.

- On Windows, double-click `Setup-and-Play.cmd` (or run `python -B tools\gui.py`)
- On Linux or macOS, run `./setup-and-play.sh` or `python3 -B tools/gui.py`. Pass `--web` to use the browser UI.

In the source GUI, follow these steps.

1. Click **Browse File…** and select your US `SLUS-00562` `.cue` (or `.bin` / `.iso` / `.zip` / folder).
2. Confirm the external **Work / Extract Folder** (defaults to `../psx-work/motk`, outside git).
3. Click **★ Extract, Build & Play** — or step through **1. Verify Disc** → **2. Extract Assets & Overlays** → **3. Verify Device-Free Runs** → **4. Build Windowed Player** → **▶ Launch Game**.
4. For **2-Player Online Multiplayer**, pick **Host/Join Direct P2P** or **Host/Join NAT-Friendly Relay Lobby** under **Players, Controls & Online Lobbies**, click **Refresh Lobbies** to discover open LAN or Relay rooms, or toggle **Start Local Lobby/Relay Server (UDP 7847)** ([full online guide](docs/online.md)).

The setup tool keeps separate extraction folders for different ZIP backups under `disc/` in your work folder. Each distinct backup can take another disc’s worth of space. It verifies overlay contents against the project hashes.

## Trying the C port from source

Choose **Native C** in the source GUI, or use `python -B tools/build_play.py --native` to build from source alone. For play, supply the US executable, CUE and `--run`. The [C port guide](docs/port.md) includes a complete command, [listening tests](docs/port.md#listen-to-an-import) and coverage checks. Developers can still use `--port` for a mixed comparison build.

Development output defaults to a folder beside the checkout, separated by operating system. Set `OTK_WORK` before running the tools to choose another location. Keep the work folder and your game files outside Git.

## Goals

Keep improving fidelity against Classic, including presentation and timing. Future work includes custom button mapping, save states and shorter loads.

## What is known today

- **The disc.** 17 tracks: one `MODE2/2352` data track (45,921 sectors) with four files (`/FILE.WFF`, `/MOVIE.STR`, `/SLUS_005.62`, `/SYSTEM.CNF`) plus 16 Red Book CD-DA audio tracks (Tracks 02–17). Hashes in [data/disc-us.json](data/disc-us.json), ISO file list in [data/disc-files-us.tsv](data/disc-files-us.tsv).
- **Main executable + 18 fighter code overlays.** `SLUS_005.62` loads at `0x80010000..0x800AB800` (entry `0x80065A44`, 1,095 functions, 88,468 instructions). Its 78-entry `FILE.WFF` / `MOVIE.STR` table sits at `0x8008F188..0x8008F8D8` ([disc notes](docs/disc-notes.md#filewff-and-moviestr-table)). Each `.plr` fighter archive carries a MIPS-I fighter-controller overlay at `+0x34800` (Slot A at `0x80151000+`, Slot B at `0x801A7800+`); deduplicated across costumes, all **18 unique fighter overlays** are catalogued in [data/overlays-us.tsv](data/overlays-us.tsv) and identified by metadata in Native C. Classic extracts and recompiles the overlays at setup.
- **Native PSY-Q library boundary, zero device models.** **0 game functions** below `0x80065A44` touch an I/O register. 73 PSY-Q library functions (`libspu`, `libcd`, `libpress`, `libetc`, `libapi`, `libgpu`) go to psyq-recomp's native code through `src/`, so every pinned run in [data/runs-us.json](data/runs-us.json) passes with `--disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers`. [Each call is compared with the original](probes/README.md).

## Command-line workflow (use your own disc)

The tools never write to your image. Keep the image and everything extracted from it outside the checkout (here `../psx-work/motk`).

```sh
git clone --recursive https://github.com/CodaLilitari/OpenTerasKasi.git
cd OpenTerasKasi
python -B tools/motk_disc.py check --audio "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue"
python -B tools/gui.py --extract-only --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" --work ../psx-work/motk
```

### Verify the device-free headless runs

```sh
python -B tools/check_runs.py --exe ../psx-work/motk/extracted/SLUS_005.62 --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue"
```

This Classic check recompiles `SLUS_005.62` and all 18 fighter overlays into `generated/slus_00562/`, builds `build/motk-headless`, and checks the eight pinned device-free runs against `data/runs-us.json`. Needs a C11 compiler (`gcc` or `clang`). The paths are relative to the development work folder. Add `--native` for the standalone player and its seven recordings.

After updating, run `git submodule update --init` and rebuild. The checkers use the shared Python tools in the pinned `psyq-recomp` revision. For `fight-2200` use the CUE with its audio tracks. The check compares the CD-DA sector count and the WAV hash. Each run uses fresh files. `--update` replaces the reference manifest only if every selected case completes and passes the output checks.

### Compare the libraries with the originals

[`probes/`](probes/README.md) makes the same library calls to the game's own code and to our replacements, and reports any difference. Run it after changing the glue or the toolkit.

### Build and play in an SDL3 window

```sh
python -B tools/build_play.py --exe ../psx-work/motk/extracted/SLUS_005.62 --disc "../psx-work/motk/Star Wars - Masters of Teras Kasi/Star Wars - Masters of Teras Kasi.cue" --disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers --sdl ../SDL3 --run
```

Uses psyq-recomp's SDL3 front end (SDL3 is not vendored: pass `--sdl` on Windows, or let `pkg-config` find it on Linux/macOS).

## No game data in this repository

No disc images, no audio tracks, no files from the disc or `FILE.WFF`, nothing converted from them, no recompiled code. Hashes, addresses, sizes, short identifying strings, and screenshots of our build running (`docs/screenshots/`) are fine. Details in [AGENTS.md](AGENTS.md).

## Credits

- **Andrei Kiralv**: project lead
- **Vespera** (Antigravity, Google DeepMind): repository setup, disc and executable survey, 18 fighter overlay discovery, Red Book CD-DA CUE support, clean-room native PSY-Q library replacements (`libetc`, `libcd_direct`, `libgpu_direct`, `libpress`, `libspu`), deterministic 2P UDP & NAT-friendly Relay online multiplayer + Lobby server (`tools/lobby_server.py`, `tools/check_online.py`), device-free verification, GUI setup/asset extractor & lobby browser, the optional [Jedi Knight roster](docs/roster.md) and its importer, build/check scripts, screenshots, and documentation
- **Coda** (Codex, OpenAI) contributed setup and run validation, GUI cancellation, relay reliability, shared toolkit integration, keyboard and gamepad support and regression tests. Coda also developed the Windows launcher, original artwork, offline setup, updates and MCP integration, and contributed the incremental C port, roster audio changes and comparison tools. Coda implemented the standalone C player, engine selection, native online play, MCP presets and roster audio checks. For the Shadows preview Coda added the launcher integration, dismounted rider, loader rig, moves, sound assignments and in-game checks.
- **Red** (Claude, by Anthropic): review of v0.3.0 across modes and fighters, fixes for the running drop kick and the save prompts, the move to native callbacks and timers, the library comparison in [`probes/`](probes/README.md), the Practice and save runs, the [Linux package](docs/linux-launcher.md), [the picture](docs/picture.md): widescreen, steady models and textures in perspective, [the new display](docs/picture.md#the-new-display), and the roster's movesets, weapons, sounds, campaign bosses and arenas. Red also built the PC Shadows reader, initial 14 fighters, retargeting and new projectile support.

The Aurebesh of the new display is from *Aurebesh AF* by [**AurekFonts**](https://aurekfonts.github.io), in the public domain (CC0).

The roster's arena **Jedi High School** is after the landing pad and the entrance of *Jedi's High School*, a Jedi Knight level by **PeD_HeAd** (1999). Nothing of his level is used.

## License

[Apache License 2.0](LICENSE) with the [AI Attribution Addendum](LICENSE-ADDENDUM.md). Redistributions, modified or not, must keep the credits in [NOTICE](NOTICE), including those for the project's AI collaborators.

Star Wars and LucasArts are trademarks of Lucasfilm Ltd. LLC. PlayStation is a trademark of Sony Interactive Entertainment. This project is not affiliated with or endorsed by Lucasfilm, Disney, LucasArts or Sony, and it contains no game data.
