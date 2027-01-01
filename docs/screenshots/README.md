# OpenTerasKasi Screenshots

## Launcher

The launcher has the same screens on Windows and Linux. [Download](../../README.md#play-on-windows-or-linux) · [Windows guide](../windows-launcher.md) · [Linux guide](../linux-launcher.md) · [Release notes](https://github.com/CodaLilitari/OpenTerasKasi/releases/tag/v0.7.0)

Extract the package and open `OpenTerasKasi.exe` on Windows, or `OpenTerasKasi` on Linux. Select your original US CUE. Keep **Native C** checked, or clear it for Classic, which setup then compiles. Choose **Set up and play** once. The next time you open the launcher, choose **Play**. Select any image to view it at full size.

### Windows launcher

| First launch · Set up and play | Later launches · Play |
| --- | --- |
| [![OpenTerasKasi one-time disc setup](windows-setup.png)](windows-setup.png) | [![OpenTerasKasi ready to play after setup](windows-ready.png)](windows-ready.png) |

#### During setup

The launcher verifies your disc and, for Classic, builds the player locally, as here. **View log** shows the current stage. The progress count is illustrative.

[![OpenTerasKasi building the player with the bundled compiler](windows-working.png)](windows-working.png)

#### Controls and online play

| [Controls](../windows-launcher.md#controls-and-local-play) · Choose Classic or WASD | [Online play](../windows-launcher.md#online-play) · Choose a direct or relay connection |
| --- | --- |
| [![Classic keys and gamepad layout](windows-controls.png)](windows-controls.png) | [![Direct and relay connection options](windows-online.png)](windows-online.png) |

#### The picture, and fighters from Jedi Knight

| [Picture](../picture.md#the-settings) · What each setting does, and **Skip movies** | [Fighters](../roster.md#build-the-roster-in-the-launcher) · How to build them |
| --- | --- |
| [![Screen shape, sharpness, life bars, Steady 3D and Skip movies](windows-picture.png)](windows-picture.png) | [![A folder for each of the two games, a switch to play with them and a button that builds](windows-roster.png)](windows-roster.png) |

### Linux launcher

| First launch · Set up and play | Later launches · Play |
| --- | --- |
| [![OpenTerasKasi one-time disc setup on Linux](linux-setup.png)](linux-setup.png) | [![OpenTerasKasi ready to play on Linux](linux-ready.png)](linux-ready.png) |

### How these previews were made

The Windows and Linux launchers came from the [v0.7.0 packages](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/52997814903). Each rendered its own previews offscreen, using example progress, connection and installation states. They show no personal settings. Native C is selected, as in a new installation. Only the page during setup shows Classic, which has something to compile. It is from [the build before](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/52997081488), whose previews had Native C off. The regular previews measure 848 × 594. The Windows Fighters page uses 1.025× scaling (869 × 609).

To reproduce them from the extracted packages, run this in PowerShell on Windows

```powershell
foreach ($state in 'setup', 'working', 'ready', 'controls', 'online', 'picture', 'roster') {
    $scale = if ($state -eq 'roster') { '1.025' } else { '1' }
    .\OpenTerasKasi.exe --preview "windows-$state.png" --preview-state $state --preview-scale $scale | Out-Host
}
```

On Linux, run

```sh
./OpenTerasKasi --native --preview linux-setup.png --preview-state setup
./OpenTerasKasi --native --preview linux-ready.png --preview-state ready
```

## Shadows preview

These six images belong to the [Shadows development branch](../shadows.md). The v0.7.0 packages above predate the third source row.

| [Windows Fighters page](windows-shadows.png) | [Linux Fighters page](linux-shadows.png) |
| --- | --- |
| ![Select two game folders and a Shadows folder or PC image on Windows](windows-shadows.png) | ![The same three sources on Linux](linux-shadows.png) |

Both launchers rendered their own Fighters page offscreen with `--native --preview-state roster --preview FILE.png` at the default scale. The example fields do not show a user's installation.

| Native C player | Recorded input | Match override | Frame |
| --- | --- | --- | --- |
| [Dash fires twice](shadows-burst.png) | [Normal character menus](../../runs/roster-shadows.txt) | None | 2206 |
| [Loader at contact](shadows-ram.png) | [Ram](../../runs/roster-shadows-ram.txt) | `loader_droid,stormtrooper,0` | 1946 |
| [Rider lands a tackle](shadows-rider.png) | [Tackle](../../runs/roster-shadows-rider.txt) | `swoop_rider,scout_trooper,oasis` | 1996 |
| [Loader as player two](shadows-versus.png) | Versus [P1](../../runs/roster-shadows-p1.txt) and [P2](../../runs/roster-shadows-p2.txt) | None | 1944 |

To repeat all four captures, use the [Shadows check](../../tools/check_shadows.py) with Pillow installed and the combined 49-fighter pack. Set `PLAYER` to the GPU player executable, `EXE` and `DISC` to the US game executable and CUE, and `PACK` to the built roster. Set `OUT` to an existing scratch folder outside the checkout. Start at the project root.

```sh
python3 -B tools/check_shadows.py --binary "$PLAYER" --exe "$EXE" --disc "$DISC" \
  --roster "$PACK" --capture "$OUT/shadows"
```

The command creates a new folder and writes PNGs there. Choose another name for a second run. It checks the players selected, the renderer, the frame number and both lightsaber handles against the Versus picture above. A capture from the headless framebuffer will fail this check. Still inspect character poses, hits and the lettering by eye. Classic and Native C can reach a different instant of an attack at the same frame number.

### Capturing one frame by hand

We used the Windows Native C player with Direct3D 12, all three import sources and a cold start for each capture. For the ram, write a PPM with the following command. For a different row change the input, match override and frame number. Omit the entire `--option roster_fight=…` pair for Dash and for Versus. For Versus pass `--input runs/roster-shadows-p1.txt --input2 runs/roster-shadows-p2.txt`. Both controllers choose their fighters from the last page with the ordinary menus.

```sh
"$PLAYER" "$EXE" --disc "$DISC" --stack 0x801fff00 \
  --disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers \
  --option "roster=$PACK" --texture-pack "$PACK/textures" \
  --renderer gpu --res-scale 4 --aspect 16:9-wide --option smooth=1 \
  --option hud=new --no-focus --mute --unthrottled \
  --input runs/roster-shadows-ram.txt --option roster_fight=loader_droid,stormtrooper,0 \
  --frames 1946 --frame-window 1280x720 --frame "$OUT/ram.ppm"
```

`--frame-window` captures the finished player window, including the overlaid life bars. The headless renderer gives the original console framebuffer. We converted the PPMs to PNG without cropping or retouching.

## Native C in v0.6.0

| [Jerec and Bossk](native-jerec-bossk.png) | [Han's running drop kick](native-practice-kick.png) |
| :---: | :---: |
| ![Jerec and Bossk in Practice](native-jerec-bossk.png) | ![Practice showing one hit for 40 damage](native-practice-kick.png) |

Captured on 30 December 2026 from the standalone Windows `motk-native.exe` installed by the [v0.6.0 package](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/52774024577). The player used a complete US disc installation. Both frames use SDL3 GPU with Vulkan on a GeForce RTX 5070 Ti, 4× internal resolution, Steady 3D, 16:9 widescreen, nearest filtering and the new bilingual display.

v0.6.0 had no movies in Native C. For both recordings, its [input adapter](https://github.com/CodaLilitari/OpenTerasKasi/blob/v0.6.0/tools/native_input.py) left out the three presses of Start that skip them. All later frame numbers stay the same. Run from the installed game directory with the usual disc, stack and device settings. Add `--renderer gpu --gpu-driver vulkan --res-scale 4 --aspect 16:9-wide --option smooth=1 --option hud=new --frame-window 1280x720 --input FILE --frames N --frame OUT.ppm`. The player's RGB output was saved as PNG without cropping or retouching.

- **Frame 2408**, [roster-select.txt](../../runs/roster-select.txt), used the full [version 2 roster](../roster.md#sounds) and `--option roster=../roster --texture-pack ../roster/textures`. The recording switches pages and cancels the first pick before choosing Jerec. The opponent comes from the next page.
- **Frame 2162**, [practice-dropkick.txt](../../runs/practice-dropkick.txt), used the stock game. Han runs forward, lands the drop kick and the Practice display reports 40 damage.

## Gameplay and movie captures

The older images below retain their original build information. See the [v0.6.0 checks](../handoff.md#release-v060-for-windows-and-linux) for the current players.

Each of the earlier captures in the following table came from the device-free Classic `OpenTerasKasi` build running over Andrei's US `SLUS-00562` disc, via `tools/check_runs.py` against [data/runs-us.json](../../data/runs-us.json) and `tools/check_online.py` for the 2-player online Versus match, then scaled to PlayStation 4:3 CRT display aspect (`640×480`, and `640×256` for the letterboxed 24-bit `512×128` FMV). Those marked **22** or **29 December** have all eight device models off. The others are from 17 December (`psyq-recomp` `6e0c9f5`, six models off). Since 29 December the software renderer draws [every pixel as a console does](https://github.com/CodaLilitari/psyq-recomp/blob/4cbb9b848a59299eb776fc6a8a1f11a95748a86f/docs/architecture.md#the-picture-measured).

| Screenshot | Pinned case | Native VRAM | Display | How it was captured |
| --- | --- | --- | --- | --- |
| [fmv-lucasarts.png](fmv-lucasarts.png) | `fmv-220` | 512×128 (24-bit MDEC) | 640×256 | `python -B tools/check_runs.py --case fmv-220` (frame 220, direct `libpress` + `libcd_direct` + XA audio) |
| [intro-crawl.png](intro-crawl.png) | none | 512×128 (24-bit MDEC) | 640×256 | `python -B tools/build_headless.py … --run --frames 2400` with no input, 22 December. v0.3.0 stands still at "STAR WARS" here. |
| [title-screen.png](title-screen.png) | `title-550` | 512×240 | 640×480 | `python -B tools/check_runs.py --case title-550` (frame 550, after intro FMVs via `runs/arcade-fight.txt`), 29 December |
| [character-select.png](character-select.png) | `charselect-850` | 512×240 | 640×480 | `python -B tools/check_runs.py --case charselect-850` (frame 850, Han Solo portrait, 3D hologram, roster strip, Red Book CD-DA music), 29 December |
| [arcade-fight-bespin.png](arcade-fight-bespin.png) | `fight-2200` of 17 December | 512×240 | 640×480 | `python -B tools/check_runs.py --case fight-2200` (frame 2200, Han Solo vs. Chewbacca on Bespin, fighter overlays + SPU SFX + Red Book CD-DA). The game drew this opponent then. The case now meets Boba Fett. |
| [arcade-fight-boba-fett.png](arcade-fight-boba-fett.png) | `fight-2200` | 512×240 | 640×480 | `python -B tools/check_runs.py --case fight-2200` (frame 2200, Han Solo vs. Boba Fett), 29 December |
| [practice-drop-kick.png](practice-drop-kick.png) | `practice-dropkick-2162` | 512×240 | 640×480 | `python -B tools/check_runs.py --case practice-dropkick-2162` (frame 2162, Han Solo's running drop kick lands), 29 December |
| [save-prompt.png](save-prompt.png) | `save-prompts-1200` | 512×240 | 640×480 | `python -B tools/check_runs.py --case save-prompts-1200` (frame 1200, the save screen asks for START), 29 December |
| [online-versus.png](online-versus.png) | `online` (1780f) | 512×240 | 640×480 | `python -B tools/check_online.py` (frame 1780, 2-process online UDP/Relay Versus: Han Solo P1 vs. Boba Fett P2, 59/59 bit-identical fingerprints, 0 desyncs), 29 December |

### The picture's settings

These four show [what the settings do](../picture.md). The player drew them on 29 December, with [runs/arcade-fight.txt](../../runs/arcade-fight.txt) as input and Mesa's software Vulkan driver, as a window of 1280 × 720 or 960 × 720 shows them. They were scaled down here. The game draws arena and opponent from its timer; a private build chose them.

| Screenshot | Settings | Frame |
| --- | --- | --- |
| [endor-widescreen.png](endor-widescreen.png) | widescreen, 4×, Steady 3D | 1900 |
| [endor-console.png](endor-console.png) | 4:3, console sharpness, Steady 3D off | 1900 |
| [carbon-freeze-widescreen.png](carbon-freeze-widescreen.png) | widescreen, 4×, Steady 3D | 1500 |
| [floor-steady-3d.png](floor-steady-3d.png) | 4:3, 4×, Steady 3D off and on, part of the picture | 2162 |

### The new display

These show [the display that the player draws itself](../picture.md#the-new-display): `build/motk-play` with the disc, at 1280 × 720, widescreen, 4×, Steady 3D. [`roster_fight`](../roster.md#for-developers) chose the fighters and the arena, and the scripts wrote life and power into memory a second before.

| Screenshot | `--display` | Frame |
| --- | --- | --- |
| [display-luke-vs-vader.png](display-luke-vs-vader.png) | `new`: Darth Vader hits Luke Skywalker in the Carbon Chamber | 1624 |
| [display-choices.png](display-choices.png) | `original`, `new`, `aurebesh` and `basic`, the upper part of the same moment | 1624 |
| [display-versus.png](display-versus.png) | `new`: the two names before the match | 1216 |

### Optional JKDF2 & MotS roster

These show the [optional fighters from Jedi Knight and Mysteries of the Sith](../roster.md): `build/motk-play` with the disc and a roster made from both games, at 1280 × 720, widescreen, 4×, Steady 3D, with [the new display](../picture.md#the-new-display) and the roster's textures. Each came from a script of button presses and the option [`roster_fight`](../roster.md#for-developers), and the frame is the one after which the player stopped. The power bars were filled by the script. The arenas' pictures were taken the same way and then made smaller, to 960 × 540. In some of them the script has turned the line on which the fighters stand, to show another side.

| Screenshot | What it shows | Frame |
| --- | --- | --- |
| [roster-charselect-jkdf2.png](roster-charselect-jkdf2.png) | Character select, page `JKDF2 1/3`: Kyle Katarn and the seven Dark Jedi, with Boc chosen | 1050 |
| [roster-boc-vs-gorc.png](roster-boc-vs-gorc.png) | Boc's double chop, Gorc's first cut, in the Carbon Chamber | 1680 |
| [roster-jerec-lightning.png](roster-jerec-lightning.png) | Jerec holds Kyle Katarn in his lightning, in the Throne room | 1702 |
| [roster-kyle-vs-vader.png](roster-kyle-vs-vader.png) | Kyle Katarn's second cut hits Darth Vader, on Bespin | 1756 |
| [roster-bossk-concussion.png](roster-bossk-concussion.png) | Bossk's concussion rifle, fired at Chewbacca in the Rancor's cave | 1648 |
| [roster-bolt-sent-back.png](roster-bolt-sent-back.png) | Kyle Katarn sends a scout trooper's bolt back, on Endor | 1651 |
| [roster-arena-valley.png](roster-arena-valley.png) | Valley of the Jedi: Jerec hits Kyle Katarn | 1636 |
| [roster-arena-temple.png](roster-arena-temple.png) | Dromund Kaas temple: Mara Jade against Dark Kyle | 1628 |
| [roster-arena-oasis.png](roster-arena-oasis.png) | Canyon Oasis, turned by 45°: Yun against Kyle Katarn | 1684 |
| [roster-arena-battleground.png](roster-arena-battleground.png) | Battleground Jedi, turned by 24°: Sariss against Kyle Katarn | 1636 |
| [roster-arena-tower.png](roster-arena-tower.png) | Valley of the Jedi Tower: Maw's spin against Kyle Katarn | 1636 |
| [roster-arena-school.png](roster-arena-school.png) | Jedi High School: Trainer Kyle against Dark Kyle | 1636 |
