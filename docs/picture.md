# The picture

*Masters of Teräs Käsi* drew for a television of 1997: 4:3, 512 × 240 pixels, every corner of a model rounded to a whole pixel, and textures without perspective. The player can draw the same game wider, sharper and steadier, and with [a new display](#the-new-display). **None of it changes the game.** Its rules, its timing, its random numbers and your saves are the same with every setting.

| On a console | Widescreen, 4×, Steady 3D |
| :---: | :---: |
| ![A fight in the Endor arena as a console shows it](screenshots/endor-console.png) | ![The same moment in widescreen: more of the forest and the whole walker](screenshots/endor-widescreen.png) |

## The settings

Open [**Picture**](screenshots/windows-picture.png) in the launcher. [Native C and Classic](port.md) share these settings. Your choice is kept for the next time.

| Setting | What it does | At first |
| --- | --- | --- |
| **Original 4:3** or **Widescreen 16:9** | Widescreen shows more of the arena at both sides. Fighters, life bars, text and menus keep their shape. | 4:3 |
| **Sharpness** | Times the console's resolution: **Console**, 2×, 4× or 8×. **Console** also has the console's colors and dither pattern. | 4× |
| **Life bars and names** | [A new display](#the-new-display), with the names in Aurebesh, in our letters or in both, or the game's original one. | **Aurebesh + readable** |
| **Steady 3D** | Fighters, arenas and shadows no longer tremble or bend. | on |
| **Smooth textures** | Blends the pixels of textures instead of showing them as squares. | off |
| **Full screen** | Starts without a window. | off |
| **Skip movies** | Begins at the title and leaves out the endings. Online matches keep them. | off |

During play, **F1** changes the sharpness, **F2** the textures, **F3** the shape, **F4** the console's colors and **F11** full screen. F3 also offers two views without use for this game: the 4:3 picture stretched to 16:9, and one with square pixels.

**Online**, both players need the same shape, and F3 is locked. If the shapes differ, the one who joins is told so before the match begins. Everything else is up to each player.

**Movies** stay as they are on the disc: 512 × 128 pixels in a cinema shape. They get as wide as the window, with bars above and below. **Start** skips one ([more](port.md#the-movies)).

Without a graphics driver (Vulkan or Direct3D 12) the player still starts. It then draws in software, at the console's resolution and in 4:3, whatever is chosen. That picture is [the console's, pixel for pixel](https://github.com/CodaLilitari/psyq-recomp/blob/e24db12e3cce6edcecf0d478f9c2b15991420729/docs/architecture.md#the-picture-measured), as far as it could be measured.

On the command line of the launcher and of [`tools/build_play.py`](../tools/build_play.py), the same settings are `--widescreen`, `--res-scale 1|2|4|8`, `--plain-3d`, `--smooth-textures`, `--display new|aurebesh|basic|original` and `--fullscreen` ([picture.py](../tools/picture.py)). The launcher has `--skip-movies` as well, and the source build `--option movies=off`.

## The new display

![Darth Vader hits Luke Skywalker. A blue and a red lightsaber at the top show how much life each has left](screenshots/display-luke-vs-vader.png)

The game's life bars, names and menus are small pictures, most of them yellow. The player can draw new ones over the finished picture, as sharp as your window.

- **A lightsaber is the life bar.** The blade gets shorter with every hit, and the part just lost glows for a moment. Below a fifth it flickers. The thin line under it is the game's own measure of how dazed someone is.
- **It has the color of the fighter's own blade.** Whoever fights without one goes by side: blue for the Rebels, red for the Empire, orange for hunters, pirates and everyone else.
- **Names in Aurebesh,** the letters of the *Star Wars* galaxy, with the same in our letters below.
- **Four cells for the power.** When the last one is full, all four glow in the blade's color.
- **The clock** turns red for the last ten seconds.
- **All other texts** have the new letters too: the menus, “ROUND 1”, the running line in the character select, the records and the credits.

The launcher's **Picture** page chooses, or `--display` on the command line. These are, from top to bottom, `original`, `new`, `aurebesh` and `basic`:

[![The game's own display and the three new ones](screenshots/display-choices.png)](screenshots/display-choices.png)

| **Life bars and names** | `--display` | Life bars, clock, power and all texts | Names in a fight |
| --- | --- | --- | --- |
| **Original** | `original` | the game's own | the game's own |
| **Aurebesh + readable** | `new` | new | Aurebesh, and our letters below |
| **Aurebesh** | `aurebesh` | new | Aurebesh alone |
| **Readable** | `basic` | new | our letters alone |

Without a choice it is `new`. Whoever has set the sharpness to **Console** gets `original` until he chooses. A player that is built already takes the same words: `build/motk-play` with `--option hud=new`, `aurebesh` or `basic`. Online, each player chooses for himself. Drawn in software, without a graphics driver, the game keeps its own display.

**How it works.** The game goes on drawing its display, into its own memory and video memory. Before a picture is shown, [picture.c](../src/picture.c) hands its flat parts to [hud.c](../src/hud.c). That knows the 24 pieces of the display by the address of their drawing commands, and every letter by where its picture lies in the game's two fonts. It holds them back and notes what they say: how long a bar is, which letter stands where, and in which color. The new display is drawn from these notes, [over the finished picture](https://github.com/CodaLilitari/psyq-recomp/blob/e24db12e3cce6edcecf0d478f9c2b15991420729/docs/presentation.md#a-drawing-over-the-picture). So it is there whenever the game's own is, fades where that fades, and stays behind the pause menu.

The letters are outlines ([hud_font.h](../src/hud_font.h)), made by [make_hud_font.py](../tools/make_hud_font.py). The Aurebesh is from [*Aurebesh AF*](https://aurekfonts.github.io) by **AurekFonts**, by its font file in the public domain (CC0). Ours are drawn for this game, to go with it.

## Steady 3D

![The grating of the carbon freezing chamber: wavy without Steady 3D, straight with it](screenshots/floor-steady-3d.png)

The PlayStation's geometry engine works out where a corner lies, then cuts the fraction of a pixel off. A slow movement becomes a tremble, because each corner jumps on its own. And the GPU knows nothing of distance, so a texture on a floor that leads away from you gets waves.

[picture.c](../src/picture.c) watches the game's routines that draw models, shadows and effects, and notes for each corner the place and the distance the engine had before it cut. When the drawing list goes to the graphics card, each triangle is found again by the address of its drawing command and by its cut corners. It then gets the exact ones. Nothing is written back.

The game's own answer stays in every doubtful case: a corner too close to the viewer for the engine to divide, or a drawing command that has been used for something else since.

## Widescreen

The view gets a third wider, and the height stays. [psyq-recomp](https://github.com/CodaLilitari/psyq-recomp) does that in the projection, so the arenas really go on at the sides. The rest is this game's own:

- **Flat pictures** (life bars, names, text, portraits, menus) are drawn without the projection, so they would come out a third too wide. They are narrowed around the middle. A picture that goes from edge to edge, such as a fade or a flash, stays that wide.
- **The panorama** behind an arena is a ring of 64 by 16 tiles, 1,024 pixels around. The game draws only the columns that 4:3 shows. All of them are in memory, so the next ones follow at both sides.
- **Banners** go round: the line at the top of character select, and the one below the records. The game draws only the letters that 4:3 shows. The next ones follow from its own text and font.
- **Hidden fighters stay hidden.** Character select lines up fourteen faces, and a console's screen ends after the ninth. The game never moves the others into view, not even when one of them can be chosen. Widescreen leaves them out.
- **Hits, trails and smoke** are flat pictures with a place in the arena. They are told apart from the flat ones by the routine that draws them, and stay where they belong.
- **Between two screens** the game copies its picture and whirls it away on a grid, or shows it darkened behind the pause menu. The copy has half the columns and 4:3. The renderer keeps a sharp picture of its own at that moment, and the grid goes on at the sides.
- **The stars** of the menus fly out of a box that ends just outside 4:3. They keep the console's view, stretched to the width.

One thing still starts at the old edges: the two names before a match fly in from there, for a quarter of a second on black.

## How it was checked

The [v0.6.0 Native C captures](screenshots/README.md#native-c-in-v060) show the original and imported rosters through Vulkan on a Windows PC. The drop kick registers 40 damage. Jerec and Bossk use the imported texture pack and the HUD shows both fighters’ names. When a color band shrinks to zero height, the [HUD](../src/hud.c) now skips it before calculating its gradient.

**Shared roster textures.** We replayed [Jerec against Bossk](../runs/roster-select.txt) at normal speed with 4× internal resolution through Vulkan on a GeForce RTX 5070 Ti. A build with one image per key had a 478.2 ms slowest frame. With [shared PNGs](roster.md#the-files-of-a-roster) the slowest frame took 20.9 ms. Both runs reported 104,701 triangles with HD textures, and their final images matched byte for byte. Direct3D 12 gave the same final image in a separate check. These figures describe one pair of runs on one machine. Drive speed, caching and other work on the PC can affect loading.

On 29 December 2026, with the US disc, on Linux with Mesa's software Vulkan driver:

- **The game stays the same.** 4,000 frames of the title, the menus and an Arcade fight, compared every ten frames with the software renderer. In 4:3, at 4× and with Steady 3D on or off, all of the game's memory, all of video memory and the clock are identical at 400 of 400 points. In widescreen the clock is identical too, and the game's memory differs only in its drawing commands, in the lists that string them together, and at times in one word where it measures how long the drawing took.
- **Every triangle is taken for what it is.** The same frames in 4:3 and in widescreen, triangle by triangle: through the menus into an Arcade fight, in a Practice fight, on the save screen and in all nine arenas with nine opponents. Over a million triangles in the arenas alone. No flat picture was taken for a part of the arena, and none of the arena for a flat picture. Mistakes planted on purpose were found.
- **Nothing that a console hides.** Every flat picture beside the edges of 4:3 or across them was listed: in the menus, in all modes and in 9,000 frames of random play. Apart from the panorama, these are the banners, the hidden faces, the names before a match, and the power gauges, which stick out by three pixels.
- **Exact corners.** Of 353,075 triangles of fighters, arena and shadows, in three arenas, all but 81 get their exact corners. Those 81 reach beyond the range of the engine's coordinates.
- **Online,** two players with different settings but the same shape agree at 59 of 59 points, in 4:3 and in widescreen. Different shapes are refused.
- **By eye:** every entry of the main menu, all nine arenas, the movies, the change between two screens, the pause menu, a lost match and its continue screen; character select with all fighters unlocked in a test build; and F3 pressed in a fight, in the middle of a change of screens and in the pause menu.
- **On a graphics card,** in a Windows PC, through Direct3D 12: movies, menus, character select and two arenas, in 4:3 and in widescreen, from 1× to 8×. At 8× the game still ran at full speed ([more](handoff.md#on-a-real-windows-pc)).
- **Vulkan on a graphics card,** later that day, in the same PC: the recorded Arcade fight at 1×, 4× and 8×, at more than 600 frames a second. At 1× the picture is the same as through Direct3D 12, to the bit, and 0.07 % of its pixels differ from the software renderer's. In a window of 1278 × 720 a line of stray colors stood below the picture. v0.5.0 keeps to whole pixels there. On the same PC the line is gone.
- **The picture's edges.** Until v0.5.0 a thin line of stray colors remained at the bottom and at the sides, whenever the window had more pixels than the picture, as at 4× on a 4K screen. The picture is enlarged with a smooth filter, which mixed in what lies beside it in video memory. Since v0.5.1 it stays inside. The recorded Arcade fight, before and after, in windows from 1280 × 720 to 3840 × 2160: only the outermost pixels are different.

**Not checked:** a graphics card under Linux. There Mesa's software Vulkan has drawn everything.

[The new display](#the-new-display) came later on the same day, on the same machine:

- **The game stays the same.** With and without it, processor, memory and video memory are identical at every point compared, one in ten frames: in the recorded Arcade fight with each of the three choices, in the same run in widescreen with the [roster](roster.md), and in two Versus fights of the roster. That is 1,460 points of 14,600 frames.
- **Online,** a player with it and one without agree at 59 of 59 points.
- **It leaves with the game's own.** None of it is on the 68 black pictures between two screens that were compared, one in three.
- **By eye:** fights in the game's nine arenas and the roster's six, from the lightsabers being switched on to the knockout, the marks for won rounds and the results; full power, little life and an endless round; the pause menu, Practice, Survival and Team Battle; all menus, the four pages of records, the credits and the memory card; the demo fights; and character select and the screen before a match with fighters of the roster. In widescreen, in 4:3 and stretched.
- **[Its tests](../tests/test_hud.py)** need no disc. They have a made-up fight and font, and also throw random drawing commands at it, with the compiler's checks for bad memory use on.
- **On a graphics card,** in a Windows PC: the recorded Arcade fight and character select through Direct3D 12, the fight also through Vulkan, in widescreen at 4× and 8×.

## For developers

The addresses of the thirteen routines are under `wrappers` in [slus_00562.json](../config/slus_00562.json), and each function in [picture.c](../src/picture.c) says what its routine does. The general part, from the address of a drawing command to the kept picture, belongs to the toolkit: [Editing the displayed frame](https://github.com/CodaLilitari/psyq-recomp/blob/e24db12e3cce6edcecf0d478f9c2b15991420729/docs/presentation.md).

Texture packs work too. The player takes `--dump-textures DIR` and `--texture-pack DIR` ([how](https://github.com/CodaLilitari/psyq-recomp/blob/e24db12e3cce6edcecf0d478f9c2b15991420729/docs/architecture.md#4-what-exists)), and F6 switches a pack on and off. When you enable the [Jedi Knight roster](roster.md), the launcher loads its pack automatically. To try a separate pack for the stock game, use the command line.
