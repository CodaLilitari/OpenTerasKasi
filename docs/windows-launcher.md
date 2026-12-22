# OpenTerasKasi for Windows

**[Download OpenTerasKasi-US-win64.zip](https://github.com/CodaLilitari/OpenTerasKasi/releases/download/v0.3.1/OpenTerasKasi-US-win64.zip)** · [Release v0.3.1](https://github.com/CodaLilitari/OpenTerasKasi/releases/tag/v0.3.1) · [SHA-256](https://github.com/CodaLilitari/OpenTerasKasi/releases/download/v0.3.1/SHA256SUMS.txt) · [Five launcher screens](screenshots/README.md#windows-launcher)

Use Windows 10 or 11 x64 with .NET Framework 4.8. The launcher is unsigned. Use your own unmodified US disc (`SLUS-00562`), supplied as a CUE sheet with all 17 raw tracks. Extract any compressed disc backup first. The ZIP includes the tools for a one-time offline build. Local play needs no internet connection, separate Python installation or PlayStation BIOS.

## Coming from v0.3.0

v0.3.1 fixes what was wrong in v0.3.0 ([details](handoff.md#faults-in-v030-fixed-in-v031)):

- **The running drop kick** (run, then Square) stopped the game with Han Solo and Arden Lyn.
- **The save, load and format screens** did not show their prompts.
- **Movies** ran on into the next ones on the disc: after the logo the picture stood still at “STAR WARS”, and after the intro or an ending the other fighters' endings followed.

Choose **Check now** in the v0.3.0 launcher, or extract the new ZIP beside the old folder. The first start builds the player again from the disc copy already on your PC, which can take a few minutes. Your saves and settings stay. For online play, both players need v0.3.1: the two versions refuse to play each other.

## First run

Choose the Windows ZIP for one-time setup. If you previously used the v0.2.0 source release, download v0.3.1 and select your original disc image once. The source GUI and the Windows launcher use separate work folders. Back up any existing memory cards before changing installations.

1. Download the Windows ZIP and `SHA256SUMS.txt` from the same release. Run the following PowerShell command in your download folder and compare its result with the entry for that ZIP. If they differ, download it again before opening it.

   ```powershell
   Get-FileHash -Algorithm SHA256 -LiteralPath .\OpenTerasKasi-US-win64.zip
   ```

2. Extract the whole ZIP into a writable folder outside any Git checkout. Keep `app` next to `OpenTerasKasi.exe`. Leave space under `%LOCALAPPDATA%` for the disc copy (about 462 MB), the compiled player files and temporary build files. A rebuild creates a second installation before retiring the old one.
3. Open `OpenTerasKasi.exe`. Drop the CUE sheet onto the launcher, paste the path or choose **Browse**. Choose a player mode and click **Set up and play**. The [build progress screen](screenshots/windows-working.png) may stay open for several minutes. **View log** shows the current stage.
4. On later launches, open `OpenTerasKasi.exe` in the extracted folder. When you see **Ready to play**, choose **Play**. You can disconnect the original image. **Change disc** lets you select a replacement. **Use installed** takes you back.

| First launch · Set up and play | Later launches · Play |
| --- | --- |
| [![OpenTerasKasi one-time disc setup](screenshots/windows-setup.png)](screenshots/windows-setup.png) | [![OpenTerasKasi ready to play after setup](screenshots/windows-ready.png)](screenshots/windows-ready.png) |

The [launcher previews](screenshots/README.md#windows-launcher) show the two states. The installed `game` folder used about 470 MB in the v0.3.0 US disc test. Allow extra space for the extracted ZIP, temporary files and a second copy during an update.

### Disc requirements

Select the `.cue` file. Keep its `BINARY` files in the CUE folder or a subfolder, using relative paths. One combined BIN and split BINs both work. The [US disc manifest](../data/disc-us.json) identifies Track 01 as `MODE2/2352` (108,006,192 bytes), followed in order by Tracks 02–17 as `AUDIO`. A lone data track, converted ISO or compressed music files cannot supply this layout.

[Disc setup](../launcher/disc_setup.py) checks the length and SHA-256 of every track payload from `INDEX 01`, plus the extracted executable. It copies stored gaps and fills explicit `PREGAP` intervals with silence. A warning about fewer gap sectors means music timing may differ even if all payload hashes match. Extra indices and `POSTGAP` are unsupported. The [installer](../launcher/setup_game.py) writes a private split CUE and 17 BINs, then builds the native player with [18 fighter overlays](../data/overlays-us.tsv).

Setup reads your original files without modifying or uploading them. It runs a short startup check before promoting a new installation. On later runs, it checks the installed files against `game\ready.json`. A changed package or failed file check can trigger a rebuild from the local disc copy.

## Controls and local play

[![Classic keyboard and gamepad controls in OpenTerasKasi](screenshots/windows-controls.png)](screenshots/windows-controls.png)

The [launcher](../launcher/Launcher.cs) remembers the offline mode and keyboard layout when you start play. **Controls** switches P1 between **Classic** (default) and **WASD**. The keys refer to physical positions on a US keyboard.

| Mode | What to connect |
| --- | --- |
| **Solo** | P1 uses the keyboard or the first SDL3 gamepad. |
| **Two players** | Share one keyboard or connect two gamepads. The first controls P1, the second P2. |
| **Keyboard + pad** | P1 uses the keyboard. The first gamepad controls P2. Local P2 keys still work. |

For a local fight, **P1 chooses VS MODE** from the main menu.

| Action | P1 Classic | P1 WASD | Local P2 | Gamepad |
| --- | --- | --- | --- | --- |
| Up / left / down / right | Arrows | W / A / S / D or arrows | I / J / K / L | D-pad or left stick |
| Cross / Circle / Square / Triangle | Z / X / A / S | E or Space / F / V / C | N / M / U / O | Bottom / right / left / top |
| L1 / R1 | Q / E | Left Ctrl / R | Y / P | Shoulders |
| L2 / R2 | 1 / 3 | Q / Left Shift | 7 / 9 | Triggers |
| L3 / R3 | C / V | Z / X | B / H | Stick clicks |
| Start | Enter | Enter | Right Ctrl | Start or Menu |
| Select | Right Shift | Tab or Right Shift | Backspace | Back or equivalent |

**F11** toggles fullscreen. **Escape** exits. On the GPU renderer, **F1** cycles resolution, **F2** toggles filtering, **F3** changes aspect offline and **F4** toggles dithering. See the [player source](https://github.com/CodaLilitari/psyq-recomp/blob/80a9ac82f0046f245ee9fa28a04e8cd3a9d58a17/runtime/play.c) for the mappings.

### Online play

Use matching builds and a trusted network or relay. On each PC choose [**Online…**](screenshots/windows-online.png), enter the connection details, choose **Use connection**, then **Play**. Each person uses P1 keys or the first gamepad on their own PC. Online play leaves local memory cards disconnected.

- For a direct game, one player selects **Direct host** and a UDP port (default `7845`). The other selects **Direct join** and enters the host address and port, for example `192.168.1.8:7845`.
- Through an existing relay, choose **Relay host** and **Relay join**. Use the same server address and port (usually `7847`) and the same room number from 1 to 999999.
- The host chooses an input delay of 1–30 frames (default 2). The host selects **VS MODE** on the main menu.

The Windows release lets you enter a host or relay address. The [online guide](online.md) also describes the source launcher’s lobby browser and how to run a relay.

## Saves and recovery

Open `%LOCALAPPDATA%\OpenTerasKasi\us` in Windows. Close the game and any MCP session before copying files or changing installations.

| Item | Purpose |
| --- | --- |
| `save.mcd` and `save2.mcd` | Offline memory cards, 128 KiB each. Use the game’s save function and back up both files. Changing the disc keeps them. |
| `launcher.ini` | Offline mode, keyboard layout and update preference. |
| `setup.log` | Most recent setup or play log. Save a copy before another attempt. |
| `game` | Private player files, `ready.json`, `disc.cue` and `track01.bin` through `track17.bin`. Keep the entire folder private. |

- **Missing files or wrong edition** — Extract the full ZIP into a fresh folder. Keep each game’s launcher with its own `app` directory.
- **Size, track or SHA-256 error** — Recheck the [disc requirements](#disc-requirements). If the local copy is damaged, use **Change disc** to rebuild from the original.
- **Interrupted installation** — Run `--smoke-test` once. If `game` is absent and `previous\ready.json` exists, setup restores the previous installation. If both folders exist or a receipt is missing, inspect and back up the folders before retrying. Folders named `preserved-*` can contain modified or additional files from the old installation.
- **Player fails to start** — Check **View log** or `setup.log` for the last failure. Check free space, write access and the two card sizes. Close other copies of the launcher before retrying.

## Optional updates

The **Auto update checks** option starts off. The launcher saves your choice immediately. When enabled, it checks [GitHub releases](https://github.com/CodaLilitari/OpenTerasKasi/releases) at startup. After a successful check it skips automatic checks for 24 hours. **Check now** works with the option off and bypasses that interval. A failed check leaves local play available. Automatic checks skip unattended runs, previews and explicit setup.

A newer stable `vMAJOR.MINOR.PATCH` release prompts you before downloading. Choose **Play current** or **Back** to keep the current version. **Install and play** rechecks the offered version, downloads the ZIP, verifies the published size and SHA-256, checks the archive structure and package digest, and opens the new launcher. During first setup the buttons read **Use current** and **Install and open**.

The [updater](https://github.com/CodaLilitari/psyq-recomp/blob/80a9ac82f0046f245ee9fa28a04e8cd3a9d58a17/tools/psxupdate.py) creates a sibling folder such as `OpenTerasKasi-v0.3.2`. It refuses to overwrite an existing folder. Use the new EXE for future launches. Versions share the same local files and cards, so switching back can trigger another build. The updater contacts GitHub for release information and approved downloads. It sends no game files or local settings.

## Command line and verification

Run these examples individually from the extracted folder in PowerShell. Piping to `Out-Host` waits for the Windows GUI executable and displays its output. Check `$LASTEXITCODE` immediately afterwards.

```powershell
.\OpenTerasKasi.exe --setup-only --disc "D:\Discs\Teras Kasi.cue" | Out-Host
.\OpenTerasKasi.exe --smoke-test | Out-Host
.\OpenTerasKasi.exe --verify-reference | Out-Host
.\OpenTerasKasi.exe --play --mode mixed --kb-layout classic | Out-Host
```

- `--setup` reopens disc selection. `--setup-only --disc PATH` prepares the player without playing.
- `--smoke-test` runs the player for three frames and checks its stop reason, frame count and cycle count. A fresh installation already runs this check.
- `--verify-reference` runs the [fmv-220 movie case](../data/runs-us.json) for 220 frames using the CPU renderer and dummy SDL drivers. It checks the final frame hash and counters. The audio waveform, controller hardware and network play are outside this check.
- `--play` starts directly. Select `--mode solo`, `two` or `mixed` and `--kb-layout classic` or `wasd`. Direct launches default to `solo` and `classic`. For one local player online, use `--host PORT`, `--join HOST:PORT` or `--relay HOST:PORT --room NUMBER`. The relay host adds `--relay-host`. Only hosts set `--input-delay FRAMES`.
- `--check-updates` alone performs a manual check and prints `CURRENT` or an offer such as `UPDATE v0.3.2`. It never installs an update.

A successful command returns 0. Exit 10 means setup needs your disc. Exit 64 indicates invalid launcher arguments. Exit 70 can indicate an incomplete ZIP, a second running launcher or a process startup failure.

## Local MCP control

MCP is optional. The launcher leaves your client settings untouched. After setup, a Model Context Protocol client can start a separate offline player and advance it one video frame at a time. From the extracted folder, print the configuration for this installation. The server starts only when invoked by you or a configured client.

```powershell
.\app\python\python.exe -I -B -X utf8 .\app\psxmcp.py --print-config
```

Merge the `openteraskasi` entry into your client’s `mcpServers` section, or copy its `command` and `args` into a local stdio server definition. The server supports MCP versions `2025-11-25`, `2025-06-18`, `2025-03-26` and `2024-11-05`. The command prints absolute paths and exits. Regenerate the configuration when moving or updating the launcher. Use the matching release’s **Play** or `--smoke-test` first if the installed files need rebuilding.

| Tool | Example arguments | Result |
| --- | --- | --- |
| `start` | `{"preset":"fight"}` | Starts one player and pauses at a checkpoint. `{}` chooses `first`. |
| `state` | `{}` | Reports whether a session is running and, when active, its target, preset, frame, cycle count and last P1/P2 button masks. |
| `step` | `{"frames":6,"p1":["right","cross"],"p2":["left"]}` | Holds both pads for six frames, then pauses again. Omitted pads or buttons are released. |
| `screenshot` | `{}` | Sends the current game frame as a PNG to the client without advancing. `frame_sha256` hashes the source PPM bytes. |
| `stop` | `{}` | Ends the server’s own player and removes its temporary files. Stop before starting a new session. |

Use a single hold or a sequence such as `{"sequence":[{"frames":4,"p1":["start"]},{"frames":12}]}`. Each hold takes at least one frame. A call can contain up to 128 holds totaling at most 7,200 frames. The [adapter](https://github.com/CodaLilitari/psyq-recomp/blob/80a9ac82f0046f245ee9fa28a04e8cd3a9d58a17/tools/psxmcp.py) allows 120 seconds for player responses per call. Each pad takes up to 16 names from `up`, `left`, `down`, `right`, `cross`, `circle`, `square`, `triangle`, `l1`, `r1`, `l2`, `r2`, `l3`, `r3`, `start` and `select`.

[Presets](../launcher/agent.json) replay the project’s [recorded inputs](../data/runs-us.json) where applicable. Frame numbers count vertical blanks.

| Preset | Target or scene | Paused frame |
| --- | --- | --- |
| `first` | `slus_00562` opening | 1 |
| `intro` | Intro movie | 220 |
| `title` | Title | 550 |
| `select` | Character selection | 850 |
| `fight` | Fight | 2,200 |

MCP has no game window, audio output, physical controller input, online play or access to the player’s memory cards. It cannot drive an existing game window or select arbitrary disc paths. The server uses local stdio. Its client receives any requested screenshots and may forward them to a model, so choose a client you trust.

## Building and distributing a release

To rebuild [the Windows package](../tools/package_windows.py), use Windows x64, Python 3.13 and the .NET Framework 4.8 C# compiler. Clone the release tag with the pinned [psyq-recomp](https://github.com/CodaLilitari/psyq-recomp/tree/80a9ac82f0046f245ee9fa28a04e8cd3a9d58a17) submodule. For a development checkout, see the [source instructions](../README.md#build-from-source). Place these three original archives in a sibling `deps` folder outside Git.

- [CPython 3.13.15 Windows embeddable package, x64](https://www.python.org/ftp/python/3.13.15/python-3.13.15-embed-amd64.zip)
- [SDL 3.4.2 development package for Visual C++](https://github.com/libsdl-org/SDL/releases/download/release-3.4.2/SDL3-devel-3.4.2-VC.zip)
- [LLVM-MinGW 20261215, UCRT x86-64](https://github.com/mstorsjo/llvm-mingw/releases/download/20261215/llvm-mingw-20261215-ucrt-x86_64.zip)

```powershell
git clone --branch v0.3.1 --recursive https://github.com/CodaLilitari/OpenTerasKasi.git
Set-Location .\OpenTerasKasi
python -B tools/package_windows.py --python-zip ..\deps\python-3.13.15-embed-amd64.zip --sdl ..\deps\SDL3-devel-3.4.2-VC.zip --compiler ..\deps\llvm-mingw-20261215-ucrt-x86_64.zip --out ..\OpenTerasKasi-release
```

The [shared packager](https://github.com/CodaLilitari/psyq-recomp/blob/80a9ac82f0046f245ee9fa28a04e8cd3a9d58a17/tools/psxpackage.py) requires a new output folder outside Git. It checks the SHA-256 of all three archives, builds the native runtime objects, launcher and icons, checks the finished ZIP’s CRCs and writes `SHA256SUMS.txt`. Optional `--scratch` takes an existing temporary directory outside Git. [release.txt](../launcher/release.txt) sets the stable updater version.

Distribute the clean `OpenTerasKasi-US-win64.zip` and its checksum file. Packaging takes no disc input. Keep the installed `game` folder, disc files, generated code, linked players and saves private. Preserve the licenses and attribution in `app\notices`, `app\python` and `app\cc`. The [compiler file list](https://github.com/CodaLilitari/psyq-recomp/blob/80a9ac82f0046f245ee9fa28a04e8cd3a9d58a17/tools/windows/llvm-mingw-files.txt) specifies what ships alongside the [LLVM-MinGW wrapper notice](https://github.com/mstorsjo/llvm-mingw/blob/20261215/wrappers/clang-target-wrapper.c). The installer and packaging workflow draw on [OpenMKSF](https://github.com/CodaLilitari/OpenMKSF/blob/main/docs/windows-launcher.md).
