# OpenTerasKasi handoff • January 2027

## Shadows development preview

Use `native/shadows-roster` together with the pinned `psyq-recomp` checkout. This continues Red's local `shadows-fighters` work (`5f7414d`) and the documentation from `main` (`95efde5`). The toolkit branch is `launcher/multiple-sources`. Both repositories are public. Keep installation files, comparison models and local media private. The [v0.7.0 release](#release-v070-for-windows-and-linux) is independent of this branch.

[How to play](shadows.md) · [All moves](roster-moves.md#dash-rendar) · [Sources and setup](roster.md#build-the-roster-in-the-launcher)

- The launcher accepts a third source. Choose a PC Shadows folder or CD image. Shadows alone builds 15 extra fighters, or combine it with both Jedi Knight games for 49 fighters and six stages. Both players use the same offline roster. Build a fresh pack with this branch before testing.
- [Reader](../tools/jk_roster/shadows.py) and [bodies](../tools/jk_roster/figures.py). Shared curves in the PC executable use little-endian floats. Quads and triangles share a front face. The dismounted rider's chest in `DATA17` is the short regression case. The rig comes from [the rider](../tools/jk_roster/rider.py) and [the loader](../tools/jk_roster/loader.py) for the two models without suitable fighting motions.
- [Visibility](shadows.md#surfaces-that-disappeared-in-a-turn). Check open edges across materials on the same moving part. Keep Shadows face order independent of the averaged normals, especially on the loader bridge. Check the two rear corners of the bridge, the shoulder plates from inside and the rider's far leg. The loader's mast shares a texture with its end plates but needs different face flags.
- [Moves](../tools/jk_roster/sote.py). Test the whole group with [check_shadows.py](../tools/check_shadows.py). It checks both costumes of nine fighters for missing panels, validates the rider's chest and boots, plays [an ordinary Practice selection](../runs/roster-shadows.txt), then measures 30 Practice cases, including short and long piston travel, actual hits and which hand releases each shot of a twin volley. Use [check_roster_audio.py](../tools/check_roster_audio.py) for the sound tables and mixer. An imported start and a request returned to a template have separate trace events.
- [Setup tests](../tests/test_launcher_setup.py) and [synthetic Shadows fixtures](../tests/test_shadows.py) require no game data. The earlier packaging failure was a string scan interpreting prose as an import. [The packaging test](../tests/test_packages.py) now inspects Python import statements.
- [Linux launcher](../psyq-recomp/tools/linux/launcher.c). The shared toolkit supports one to three optional sources and an image button on a designated row. Game-specific options stay in [launcher.h](../launcher/linux/launcher.h). For cross-platform comparisons, use the versions of NumPy and Pillow pinned by the packaging tool. System versions can give a different rounded vertex or arena texture.

The PC models drive the import. To check proportions, use the campaign and multiplayer references listed in [Checking the joints](shadows.md#checking-the-joints). Keep those private sources outside the checkout. The headless framebuffer lacks the new HUD. [Capture with the GPU player](screenshots/README.md#shadows-preview) via `tools/check_shadows.py --capture DIR`, or specify `--option hud=new` and `--frame-window` manually.

### January 1 checkpoint

Windows Native C, Windows Classic and Linux Native C passed the 30 Shadows attack checks. On the player clock, first contact in Windows Classic differed by one frame. Under the same virtual clock all 36 Shadows replays matched across 75,184 frames, with the same 431 selected events and 55,429,504 audio sample frames. The four GPU captures reproduced in each Windows player, including the new HUD. The broader 49-fighter comparison was stopped at the checkpoint. Rerun it and both full test suites before a release.

### Open questions

1. Check the source of any specific missed attack or disappearing part in game before making rig changes. A hit test alone missed the rider's chest. The input, pose, hit and image all matter.
2. Dedicated PC combat recordings for Dash and the rider have not been identified. They use short soldier sounds. Fett uses his Teräs Käsi voice and PC weapon effects. Do not assign the long hero or death cues to short effort slots.
3. Red recorded 95 differences in 1,256 comparisons with an earlier texture decoder. Her comparison files are unavailable here. Enumerating texture indices 0 through 1,258 on the PC CD tested here gave 1,257 decoded images and two absent entries (430 and 431). Exactly 95 have type 1, eight-bit grayscale. None of the 211 distinct texture IDs checked for these bodies and shot art uses that type. The equal count is a lead only. Compare the actual differing IDs before changing the reader.
4. Balance, physical-controller feel and the remaining animations still need playtesting. Keep the original game sources, any extracted files, builds, recordings and private reports outside Git.

## Release v0.7.0, for Windows and Linux

**Start here.** Read [the C port](port.md) for the build, tests and known differences. **Native C is the whole game now.** It plays [the movies](port.md#the-movies), and none of the game's routines is left to translate. Andrei agreed that a new installation begins with it. An older one keeps the player that was chosen, and Classic if nobody has chosen. Classic stays, as the original to compare with.

**Source.** [This build](https://github.com/CodaLilitari/OpenTerasKasi/commit/70bb2e3ca6dd2633a98f63c9acc41b05ed0e1f99) pins [psyq-recomp e24db12](https://github.com/CodaLilitari/psyq-recomp/tree/e24db12e3cce6edcecf0d478f9c2b15991420729). The standalone build lists 1,161 C functions and no translated code, and covers 1,082 of 1,082 game routines. v0.6.0 counted 1,084 with five missing. Two of those five were parts of the movies' decoder, not routines of their own.

### The movies

- **They are the disc's own.** On one clock, the logo, the whole intro and all nine endings match the original in every picture and every sample of sound. So do the other recorded runs.
- **In the installed player** each movie begins and ends within two frames of Classic's. Two things needed care for that. The game waits for the next picture by counting, and C counts faster than a console, so [`TRIES`](https://github.com/CodaLilitari/psyq-recomp/blob/e24db12e3cce6edcecf0d478f9c2b15991420729/runtime/port.h) gives C a count of its own. And between a movie and the menu the console's display is off, which the software renderer now shows as black. It drew one frame of garbage there.
- **Skipping** is described [with the movies](port.md#the-movies). An ending answers to **Start** alone. With every button it was gone before anyone saw it, because players still press buttons when the last fight ends.
- **Recorded inputs fit both players now.** The tool that took three presses of **Start** out of them for Native C is gone. [native-runs-us.json](../data/native-runs-us.json) has eleven cases, and four of them are about movies: the logo, the whole intro, skipping, and playing without.
- **For a new ending or another movie** see [movies.c](../src/movies.c). Fighters from Jedi Knight have none, so Arcade goes from their last fight to the credits, in both players.

### The packages

- [This run](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/52997814903) built both and tried them on Windows, Ubuntu, Debian, Fedora, Arch Linux and openSUSE. All ten jobs passed. [v0.7.0.sha256](releases/v0.7.0.sha256) has the hashes. The [launcher](screenshots/README.md#launcher) has a new box on its **Picture** page, **Skip movies**.
- **With those two files and the real disc,** on Ubuntu 24.04 and under Wine 9: Native C set up alone, in a few seconds, and its eleven runs; Classic added later without the disc, and its eight runs; every MCP preset, with the same pictures on both. The Linux package built all 34 fighters and six arenas from both Jedi Knight games. Updates of v0.5.1 on both, and of v0.6.0 on Linux, kept cards, settings and roster to the byte.
- **Online** on one PC, Windows under Wine against Linux, each as host, directly and through the relay: 59 of 59 checks agree in all eight matches, four with each player. Native C and Classic refuse each other before the match. Classic also plays v0.6.0's Classic. The Native C of the two releases refuse each other, because v0.6.0's has no movies.
- **On Andrei's PC,** with an RTX 5070 Ti: the logo in Native C and Classic, and a fight in widescreen, at 4× through Direct3D 12. At 1× through Vulkan the logo's picture is the software renderer's to the last pixel.
- **The published release** has the files that were tried. **Check now** finds it from v0.6.0 on Linux and from v0.5.1 for Windows, installs it and goes on into the game, with the cards, the settings and the roster kept.
- **v0.6.0 cannot be set up under Wine.** Its setup copies the player with `shutil.copy2`, which hangs there. Windows itself has no trouble with it.
- **Not checked:** the movies' sound by ear, a match over the internet, a graphics card under Linux and a controller in someone's hands.

## Release v0.6.0, for Windows and Linux

**It brought the standalone C player,** then called **Native C (no movies)**, with Classic as the default. Both accept the same disc, cards, picture options and offline roster. Setup can install the C player alone, then add Classic later from local files. Rebuild older [fighter packs](roster.md#sounds) for the new takes.

**Source.** [This build](https://github.com/CodaLilitari/OpenTerasKasi/commit/c7774feb1921629e293f99e82f0c40b707cc162f) pins [psyq-recomp a81fe64](https://github.com/CodaLilitari/psyq-recomp/tree/a81fe64f469a43939060f96915325640792716b5). The standalone build reports 1,158 C entry points, zero translated bodies and 1,079 of 1,084 nonempty game routines covered. It needs retail data to play. The C path starts at the title, omits movies and returns from fights without playing character endings. Keep Classic for the original sequence.

### Setup and installed players

- The [package run](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/52774024577) passed all ten jobs. The [checksums](releases/v0.6.0.sha256) identify the downloaded archives. The disc checks ran separately on Windows x64 and Ubuntu 26.04 under WSL2 with the original US CUE and 17 tracks.
- A fresh default setup on each system installed both players and verified 22 files. In separate profiles we chose Native C alone and checked that there was no Classic binary. All seven [Native C runs](port.md#build-and-play) passed. The packaged MCP server returned the same Windows and Linux states and images for the title, selection, Arcade, Practice and roster checkpoints.
- Added Classic without supplying a CUE. Checked all eight Classic runs on each system and the MCP fight on both. The installed SDL checks use dummy drivers and compare frames and counters. Sound has separate checks below.
- Updated a separate v0.5.1 installation on each system with no external disc. Verified both players and the 220-frame Classic reference. Compared SHA-256 for 19 game files, two cards and launcher settings before and after both upgrade paths. The Native C install also kept its roster receipt.

### Display, controls and multiplayer

- The Windows build rendered [two Practice scenes](screenshots/README.md#native-c-in-v060) through Vulkan with 4× internal resolution on an RTX 5070 Ti. Jerec vs. Bossk indexed 174 PNGs and reported 104,701 HD triangle hits. A second capture with Direct3D 12 gave the same final PNG. The drop kick landed for 40 damage. WASAPI opened at 44.1 kHz with player volume set to zero. That proves the device opened. The listening tests used recorded output.
- The Windows toolkit's [31 frontend tests](https://github.com/CodaLilitari/psyq-recomp/blob/a81fe64f469a43939060f96915325640792716b5/tests/test_frontends.py) passed, including virtual pads, hotplug, mixed keyboard and pad, and rumble. SDL found no connected physical pad.
- The installed Windows and Linux players [agreed on 59 of 59 checkpoints](online.md#release-v060) on each of four direct and relay runs. Both directions of a mixed-player connection failed before the match, as intended.
- The game suite ran 194 tests on Ubuntu and 193 with one platform skip on Windows. The [toolkit run](https://github.com/CodaLilitari/psyq-recomp/actions/runs/52773334075) passed on both. Physical controller feel, speaker output, a Linux hardware GPU and online play across two remote PCs still need field checks.

### Sound and the roster

- Both downloaded packages built roster version 2 from the two installed Jedi Knight games. For the 34 fighters and six arenas, 174 unique PNGs and 1,172 aliases covered all 1,346 texture keys. We compared the PNG hash for every key with the previous one-file-per-key build. All matched. The texture folder shrank from 47,820,115 to 16,185,096 bytes, including the alias table. Of 599 files in each roster, 598 matched byte for byte across systems. Only the input directories in `manifest.json` differed.
- In the developer comparison build, the game and C routines ran on the same virtual clock. All seven stock recordings matched, including the PCM hashes. The [imported fighter comparison](port.md#compare-the-code) also matched the recorded PCM in each of 34 fights and the sequence of all 639 mixer starts. Sound and game state also matched in the two selector runs for [Jerec against Bossk](../runs/roster-select.txt) and [Jerec against Maw](../runs/roster-vs-p1.txt) with [player two](../runs/roster-vs-p2.txt).
- Replayed both selections in the standalone C player. Practice changes pages, cancels a pick, then chooses Jerec and Bossk. Versus goes through two ring-outs and back to selection. The standalone replay of Practice had 17 Jerec sound starts and four for Bossk. The equal-clock pair had 16 and four. The two Versus checks had 23 and 61 each. These counts include effects. Keep the standalone recordings separate from equal-clock comparisons.
- The standalone player ran [a 2,780-frame Practice script](../runs/roster-weapon.txt) on all nine stock stages, rotating the nine base fighters through both player slots. We also ran six custom matches, one per imported arena. Each one showed the chosen arena model in memory and started its ambient sound. We compared the final frame and last 12 seconds of stereo PCM in all 15 runs before and after sharing textures. These were software checks. The GPU comparison is [separate](picture.md#how-it-was-checked).
- [Checking the audio](port.md#listen-to-an-import) exercises real moves. The Jerec replay gives him meter to trigger Force Destruction and lightning. Play the solo recording to hear just the imports and the normal recording to judge the mix. Never upload these files or a roster.

## Notes from v0.5.1 (29 December 2026)

**v0.5.1 was the December 29 release.** It is v0.5.0 with [clean edges around the picture](#release-v051-for-windows-and-linux), on the toolkit's [`7039f32`](https://github.com/CodaLilitari/psyq-recomp/tree/7039f32ffbae13472a28ac69a4b13139510b07b1). v0.5.0 brought [fighters and arenas from Jedi Knight](roster.md), which the launcher makes from the player's own games, and [a new display](picture.md#the-new-display) for the fights. The releases before it brought [the picture](#new-since-v031) and ran [on a real Windows PC](#on-a-real-windows-pc) for the first time.

### New in v0.5.0

Vespera made the first [roster](roster.md), with 30 fighters from Jedi Knight and Mysteries of the Sith, and its importer. Red refined it as Andrei wished, added [six arenas](roster.md#the-arenas) and the display, and put both into the launchers.

- **The Fighters page** of both launchers finds the player's games, builds the roster and plays with it. [setup_game.py](../launcher/setup_game.py) does it with three options, `--roster-state`, `--build-roster` and `--roster`, and [roster_setup.py](../tools/roster_setup.py) knows where the games are. An older roster is replaced only when the new one is whole. The packages have the importer, and NumPy and Pillow for it.
- **The same roster everywhere.** The importer's files are the same on Windows and Linux, the pictures by their pixels. The order of an arena's faces hung on the last digits of a sine before.
- **Heads sit on their necks,** and trunks and limbs hang on the game's own joints. The bosses keep their own proportions.
- **Boc, Gorc, Pic and Maw** joined, so all seven Dark Jedi are there and the roster has 34. They are in Jedi Knight's campaign only, not in its multiplayer. Jerec, Sariss and Yun have the bodies of the campaign too. Their player skins are other models: Sariss has a ponytail there.
- **Movesets, weapons, powers and sounds of their own** for all 34, from the player's files: [what each can do](roster-moves.md). The hilts, the blades' colors and lengths come from the games' scripts and models. Each hilt lies in the hand as it does there: [sabers.py](../tools/jk_roster/sabers.py) takes its place from the character's own model. Dark Kyle's is orange. Jerec has Force Destruction, on ↓ ↙ ← △.
- **Six arenas** after Jedi Knight's places: the Valley of the Jedi, its tower with Maw's landing pad, the temple on Dromund Kaas, Canyon Oasis, Battleground Jedi and Jedi High School. They are built anew around this game's ring, from the levels' textures, props and sounds. **L2** and **R2** choose them. PeD_HeAd asks that nobody change his level without his permission. So the last one is built after it, and has nothing of it.
- **[A new display](picture.md#the-new-display),** for the game with and without the roster: lightsabers for life bars, names in Aurebesh, and new letters for every text. [hud.c](../src/hud.c) notes what the game's own display says, and draws. [hud_draw.c](../src/hud_draw.c) has the shapes, [hud_font.h](../src/hud_font.h) the letters. Both launchers have it on their **Picture** page, and [picture.py](../tools/picture.py) as `--display`. `new` is the default. Andrei has seen it with both kinds of names and has not chosen between them yet.
- **New in the player:** [roster_moves.c](../src/roster_moves.c), [roster_shots.c](../src/roster_shots.c), [roster_arenas.c](../src/roster_arenas.c) and [roster_sounds.c](../src/roster_sounds.c). New in the importer: most of [tools/jk_roster/](../tools/jk_roster/) from [anim.py](../tools/jk_roster/anim.py) to [weapons.py](../tools/jk_roster/weapons.py). What they rest on: [how the game keeps a fighter's moves](fighters.md) and [an arena](arenas.md).
- **v0.5.0's pin** is [`8536043`](https://github.com/CodaLilitari/psyq-recomp/tree/85360435d7b43fc95bfbdbbad56cda3121bc4484). A game can draw over the finished picture with it and play recordings beside the console's sound, and its launchers have the new row and the new page. If the port's own C crashes, the log now says where.
- **Online,** both players need v0.5.0 or v0.5.1. The toolkit now counts a triangle's texture from [another of its corners](https://github.com/CodaLilitari/psyq-recomp/commit/8e4321e). That changes three pixels in the pictures of the eight recorded runs, and so the state that two players compare. Earlier versions are refused before the match.
- **[How the roster was checked](roster.md#how-it-was-checked),** and [the release](#release-v050-for-windows-and-linux).

**To pick it up:**

1. **Play it** with sound and a gamepad on a PC. Damage and what the computer picks are set by measuring, not by feel.
2. **A match with the roster begins with a hitch** of about a tenth of a second, while its textures load.
3. **The guns of the game's own fighters** go through a lightsaber that turns the roster's bolts aside.
4. **More arenas,** if anyone wants them. [arenas.py](../tools/jk_roster/arenas.py) has a function for each, and [arenas.md](arenas.md) the rules that the console and the camera set. Nothing splashes yet when someone falls into Canyon Oasis's pool.

### New since v0.3.1

- **[The picture](picture.md).** Widescreen that shows more of each arena and keeps menus, life bars and text in shape; 2, 4 or 8 times the console's resolution; models that do not tremble; textures in perspective. [picture.c](../src/picture.c) does it, with thirteen wrappers in the [config](../config/slus_00562.json) and nothing written to the game's memory.
- **A Picture page in both launchers,** and the same options for [setup_game.py](../launcher/setup_game.py) and [build_play.py](../tools/build_play.py) through [tools/picture.py](../tools/picture.py). At first it is 4:3, 4× and **Steady 3D**.
- **The holograms are whole.** In the character select, the left half of each was missing in v0.3.1. They are made of triangles one pixel high, and the toolkit decided in the middle of a pixel whether it is covered. A console does it at the corner. The toolkit's drawing rules now come from [a console's video memory](https://github.com/CodaLilitari/psyq-recomp/blob/25f22e03cb1f76b9b4390351000e684125797c10/docs/architecture.md#the-picture-measured).
- **Movies keep their cinema shape.** v0.3.1 stretched them to nearly twice their height with a graphics driver.
- **The window** is called "OpenTerasKasi" and opens as large as suits the screen, no longer at 960 × 720.
- **Online,** both players need the same screen shape. The rest of the picture is up to each. v0.3.1 and this version refuse to play each other, tried in both directions.

### On the v0.4.1 toolkit

- **v0.4.1's pin is [`25f22e0`](https://github.com/CodaLilitari/psyq-recomp/tree/25f22e03cb1f76b9b4390351000e684125797c10).** It needs `audio_pack.c` among the runtime sources, here for [build_headless.py](../tools/build_headless.py).
- **Seven of the eight references were recorded again,** after looking at each. Only their pictures changed. Cycles, sound and all other counters are v0.3.1's, to the last digit.
- **Look at a new toolkit's pictures before recording them.** `python -B tools/check_runs.py` leaves each frame in `build/check-runs/`.

### Checked

- [What was checked about the picture](picture.md#how-it-was-checked), and that the game stays the same with it.
- **Recorded runs:** all eight, on Linux with gcc. **Online:** [direct and through the relay](online.md#end-to-end-verification-29-december-2026), 59 of 59.
- **Without a graphics driver** the player starts in a window, says so and draws in software.
- **When you compare drawing lists, take an odd step.** In the recorded Arcade fight the game draws on odd frames only. Every 20th frame shows its menus and not one moment of the fight.
- **Both packages,** as GitHub built them: [Release v0.5.1](#release-v051-for-windows-and-linux), [v0.5.0](#release-v050-for-windows-and-linux), [v0.4.1](#release-v041-for-windows-and-linux) and [v0.4.0](#release-v040-for-windows-and-linux).
- **On a Windows PC with a graphics card:** [below](#on-a-real-windows-pc).
- **Not checked:** sound output and controllers on either system; two PCs over the internet.

### On a real Windows PC

On 29 December Red tried the published v0.4.0 on a Windows PC with a graphics card, on a 4K display at 300 %. Setup from the disc took under 25 seconds. The game ran through Direct3D 12: the opening movie, the menus, character select, and fights on Hoth and Dagobah, in 4:3 and in widescreen, in a window and in full screen. **F1**, **F2**, **F3**, **F11** and **Escape** did what they should, but for the second point below. At 8× the game still ran at full speed. The launcher kept its picture settings for the next start.

Three things were wrong, in this and in earlier releases:

1. **The Windows launcher opened off the middle.** Asking for the display's scale created its window at 300 × 300, and Windows centered that. At its real size it lay 274 pixels too far right and 147 too low, at larger scales more. On that PC, **Play** and **Picture** were below the edge of the screen, and so they are at 1920 × 1080 and 150 %. Dragging the window up by its banner helps. The [package check](https://github.com/CodaLilitari/psyq-recomp/blob/25f22e03cb1f76b9b4390351000e684125797c10/tests/check_package.py) now opens the launcher on GitHub's Windows machine and measures where it is.
2. **F1 stopped at 6×.** The launcher offers 8×, and now F1 does too.
3. **Setup asked for too little space:** 456 MB, the size of the disc copy. The build needs 26 MB more. In between, it ended with “Translating slus_00562 failed” instead of a word about space.

### Also new in v0.5.0: a graphics check

What is left to try on real hardware needed a person at the PC each time. A program can do part of it now.

- **A graphics check in the [MCP adapter](windows-launcher.md#local-mcp-control).** Its new tool `graphics` plays a recorded run in a window on the PC's graphics card, through Direct3D 12 or Vulkan, at 1× to 8×. It answers with the last picture, the card's name, the frames a second and the sound device that opened. At 1× it also counts the pixels that differ from the software renderer's picture.
- **[A small server for a test PC](https://github.com/CodaLilitari/psyq-recomp/blob/8e8f46b67cab6bf4ff06c92375cf4d245c68ebd9/docs/agent.md#try-builds-on-a-test-pc)** in the toolkit. Registered there once, it sets up any package beside the installed game and runs that check with it.
- **Here** it needs a toolkit from [`8e8f46b`](https://github.com/CodaLilitari/psyq-recomp/tree/8e8f46b67cab6bf4ff06c92375cf4d245c68ebd9) on, and `picture_options` in [setup_game.py](../launcher/setup_game.py), which asks for the launcher's picture. Its [other changes since v0.4.1](https://github.com/CodaLilitari/psyq-recomp/compare/25f22e03cb1f76b9b4390351000e684125797c10...8e8f46b67cab6bf4ff06c92375cf4d245c68ebd9) are for another port's launcher, which shares a source file with the Linux launcher here, and for the packages' own checks.

Tried with the real disc and the packages from [this run](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/52518244657), on Linux and under Wine: `graphics` with every preset, all of it through the server; the other tools and the eight recorded runs, which came out as recorded. The Linux launcher's seven pages are the same to the byte as v0.4.1's. In the fight at 1×, 0.07 % of the pixels differ from the software renderer's, with Mesa's software Vulkan.

**Then on a real PC,** through that server: the packages of the branch `feat/jk-mots-roster` from [this run](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/52655532050), on an NVIDIA card, through Direct3D 12 and Vulkan, at 1×, 4× and 8×. All of it was right but one line of pixels ([more](picture.md#how-it-was-checked)), which v0.5.0 repairs.

### Next, in order

1. **Real hardware,** what is left of it: sound and physical controllers, a graphics card under Linux, and a match between two PCs over the internet.
2. **Texture packs.** The player can dump and replace textures. The launcher has no field for a pack yet. An inspector for `FILE.WFF` (`0x8008F188`) would help to make one.
3. **Buttons of one's own choice,** save states and shorter loads, from the [goals](../README.md#goals).
4. **PAL and Japanese discs**, if anyone wants them.

## Release v0.5.1, for Windows and Linux

**What is new.** The picture's edges, and nothing else. Until v0.5.0 a thin line of stray colors ran along the bottom and the sides of the picture whenever the window had more pixels than the picture. At 4× on a 4K screen it was one pixel wide. The picture is enlarged with a smooth filter, which mixed in what lies beside it in video memory. The [shader](https://github.com/CodaLilitari/psyq-recomp/commit/7039f32ffbae13472a28ac69a4b13139510b07b1) now stays inside the picture. It has another cause than the line that v0.5.0 repaired.

**How it was built.** Like v0.5.0, in [one run](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/52680613192) of the [Packages workflow](../.github/workflows/packages.yml). [v0.5.1.sha256](releases/v0.5.1.sha256) has the hashes. Besides the version, the packages differ from v0.5.0's only in that shader and in the renderer compiled with it. SDL3 for Linux is compiled anew for each package, and has the name of a temporary folder in it.

**How it was checked,** with those two files and the real disc:

- **Linux** (Ubuntu 24.04) **and Windows** (under Wine 9): one-time setup; an update of a v0.5.0 installation, without the disc and with its save, settings and roster kept; `--smoke-test` and `--verify-reference`; the [recorded runs](../tools/check_runs.py) after the setup and again after the update; every MCP preset. v0.5.0's updater unpacks both files.
- **The edges, on a real Windows PC,** the one [above](#on-a-real-windows-pc): the recorded Arcade fight at 2× in widescreen, in a window of 1278 × 720, through Direct3D 12 and Vulkan. v0.5.0 has the line there, this version has none. The two drivers give the same picture, to the bit, and away from the edges it is v0.5.0's. The fight's picture in the console's own size is v0.5.0's to the last pixel.
- **The edges in other windows,** drawn by Mesa's software Vulkan: from 1280 × 720 to 3840 × 2160, at 1× and 4×. The toolkit has [a test](https://github.com/CodaLilitari/psyq-recomp/blob/7039f32ffbae13472a28ac69a4b13139510b07b1/tests/test_gpu_hw.py) for them now.
- **Online:** [a Windows against a Linux player](online.md#windows-against-linux), v0.5.1 with itself, with v0.5.0 and with v0.4.1.
- **The published release,** on both: its files are the ones that were tried. **Check now** in v0.5.0 finds it, installs it and goes on into the game, with the save, the settings and the roster kept.
- **Not checked:** the same as for v0.5.0.

## Release v0.5.0, for Windows and Linux

**How it was built.** Like v0.4.1, in [one run](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/52673757781) of the [Packages workflow](../.github/workflows/packages.yml). [v0.5.0.sha256](releases/v0.5.0.sha256) has the hashes. New in that run: it presses **Fighters** in the Windows launcher and waits for the page's answer, and on every system it also starts the player without a graphics driver.

**How it was checked,** with those two files and the real disc:

- **Linux** (Ubuntu 24.04) **and Windows** (under Wine 9): one-time setup; an update of a v0.4.1 installation, without the disc and with its save and settings kept; `--smoke-test` and `--verify-reference`; the [recorded runs](../tools/check_runs.py) after the setup and again after the update; every MCP preset. v0.4.1's updater unpacks both files.
- **The Fighters page,** by mouse on both: a roster from both games, and then a fight with one of them. The two rosters are the same but for the games' folders, which `manifest.json` names. Wine 9 lacks a function of Windows that NumPy asks for, so the copy tried there had a small library with it.
- **What can go wrong on that page** was tried on both with earlier builds: a folder without the game, no installed game, only one of the two games, and closing the window during a build.
- **On a real Windows PC,** the one [above](#on-a-real-windows-pc): this package was set up there in 34 seconds, unpacking included. It drew the recorded Arcade fight through Direct3D 12 and through Vulkan. At 1× the two pictures are the same to the bit, and 0.07 % of their pixels differ from the software renderer's. With Vulkan the stray line below the picture is gone.
- **The roster on that PC:** a test copy of the package before this one, whose importer is the same, found both games by itself and built the roster in three minutes. Its files are the same as on Linux. Sariss against Kyle Katarn in Battleground Jedi ran at 187 frames a second, at 4× in widescreen through Direct3D 12.
- **Online:** [a Windows against a Linux player](online.md#windows-against-linux), v0.5.0 with itself and with v0.4.1.
- **The published release,** on both: its files are the ones that were tried. **Check now** in v0.4.1 finds it, installs it and goes on into the game, with the save and the settings kept.
- **Not checked:** the same as [before](#checked). The Fighters page's window has not been used by hand on a real Windows PC either.

**Found right after it was published:** the line of stray colors that [v0.5.1](#release-v051-for-windows-and-linux) clears.

## Release v0.4.1, for Windows and Linux

**How it was built.** Like v0.4.0, in [one run](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/52500476408) of the [Packages workflow](../.github/workflows/packages.yml). [v0.4.1.sha256](releases/v0.4.1.sha256) has the hashes. The run also opened the Windows launcher: its window was in the middle of the screen, and a button took a click.

**How it was checked,** with those two files and the real disc:

- **Linux** (Ubuntu 24.04) **and Windows** (under Wine 9): one-time setup; an update of a v0.4.0 installation, without the disc and with its save and settings kept; `--smoke-test` and `--verify-reference`; the [recorded runs](../tools/check_runs.py) after the setup and again after the update; every MCP preset. By mouse, from the launcher into the game.
- **The launcher's window,** v0.4.0's and this one's: on GitHub's Windows machine at 1024 × 768 and 100 %, and at 1920 × 1080 and 150 %; under Wine at nine sizes, from 1024 × 768 at 100 % to 4096 × 2160 at 300 %. The old one was off the middle every time, the new one never. On the Windows machine, every page but the one for updates was also opened by mouse.
- **F1** from 1× to 8× and round again, on both, and in a fight on Linux, drawn by Mesa's software Vulkan.
- **Online:** [a Windows against a Linux player](online.md#windows-against-linux), v0.4.1 with itself and with v0.4.0.
- **Space:** with 485 MB free, setup says that it needs 490, and stops before it copies anything. With 491 it goes through.
- **The published release,** on both: its files are the ones that were tried. **Check now** in v0.4.0 finds it, installs it and goes on into the game, with the save and the settings kept.

## Release v0.4.0, for Windows and Linux

**How it was built.** GitHub built both packages in [one run](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/52481323587) of the [Packages workflow](../.github/workflows/packages.yml). [v0.4.0.sha256](releases/v0.4.0.sha256) has their hashes. The run also tried both without a disc, with a small PlayStation program of our own: on Windows, Ubuntu 22.04 and 26.04, Debian 12, Fedora, Arch Linux and openSUSE Tumbleweed. That program was drawn with the new shaders, through Direct3D 12 on Windows and through Vulkan on Ubuntu 26.04, by drivers that need no graphics card.

**How it was checked,** with those two files and the real disc:

- **Linux** (Ubuntu 24.04) **and Windows** (under Wine 9): one-time setup; an update of a v0.3.1 installation, without the disc and with its save and settings kept; `--smoke-test` and `--verify-reference`; the [recorded runs](../tools/check_runs.py) on the installed player, after the setup and again after the update; every MCP preset.
- **By mouse and keyboard, on both:** the launcher's **Picture** page, whose choice is kept and reaches the game. The game in widescreen, drawn by Mesa's software Vulkan: on Linux up to character select, on Windows into a fight.
- **Online:** [a Windows against a Linux player](online.md#windows-against-linux), each as host once, direct and through a relay.
- **The published release,** on both: **Check now** in v0.3.1 finds it, installs it and goes on into the game, with the save and the settings kept.
- **An update on a full drive** (on Linux) stops. The installed game, its save and settings stay as they are, and the old version still plays.

## v0.3.1 (22 December 2026)

Red reviewed v0.3.0 by playing it, fixed what stopped or went wrong, moved the game to the current toolkit and made a Linux package. **v0.3.1 is the release with all of it,** and the first that [GitHub builds](releasing.md).

### Faults in v0.3.0, fixed in v0.3.1

1. **No movie ended by itself.** The game waits for the library to say that the end frame has come, and our `StSetStream` never said it, so every movie ran on into the next ones on the disc. After the LucasArts logo the picture stood still at "STAR WARS" for a minute and a half. After the intro, or after an Arcade ending, the other fighters' endings followed. Only Start got past them. Now the intro leads to the title, the title goes round between its records, demo fights and the intro, and an ending leads to the credits. Pinned as `movies-6900`.
2. **The running drop kick stopped the game** with Han Solo and Arden Lyn (`call to 80033e74`). Only the fighters' overlays use that function, and the recompiler did not look there. It now [analyses overlays and main program together](https://github.com/CodaLilitari/psyq-recomp/blob/main/docs/architecture.md#4-what-exists). Pinned as `practice-dropkick-2162`.
3. **The save, load and format screens showed no prompts.** The game adds that text to a drawing list after it has submitted the list, which works on the console because the GPU is still reading. The toolkit now reads a list only when the game could notice. Pinned as `save-prompts-1200` and `save-1300`.
4. **A skipped movie left its last sound sample behind** as a constant offset: the old `fight-2200` recording sits at level 3785 between movie and music, the new one is silent there.
5. **One datagram could stop the relay server.** A packet from source port 0 raised an error in [lobby_server.py](../tools/lobby_server.py). It is now ignored ([test](../tests/test_check_online.py)).

### On the toolkit of 22 December

- **The pin is [`90fa384`](https://github.com/CodaLilitari/psyq-recomp/tree/90fa3841c9a35a9e31217f1f7034e8a5f2b3d90b).** Its recompiler also translates functions that nothing in the program refers to, in case a data file names one ([why](https://github.com/CodaLilitari/psyq-recomp/blob/90fa3841c9a35a9e31217f1f7034e8a5f2b3d90b/docs/handoff.md#functions-the-recompiler-missed)). That adds 177 functions, 1,534 in all. Searching the disc's data files for their addresses found only chance matches in packed data, so this guards against a stop and fixes none we know of. The recorded runs came out the same, cycle for cycle. It also stops finding deleted memory card files, which the BIOS leaves out.
- **All eight device models are off.** The interrupt controller and the timers followed the other six. [libetc_glue.c](../src/libetc_glue.c) names libetc's eleven functions and the new [libapi_glue.c](../src/libapi_glue.c) the five root counter functions. 73 library functions are native now.
- **The pin had to leave v0.3.0's toolkit for another reason.** The toolkit of v0.3.0 contained [library code translated from a game](https://github.com/CodaLilitari/psyq-recomp/blob/main/docs/handoff.md#library-code-taken-out). It is out of the toolkit's `main`, but still in the source bundled with the v0.3.0 download.
- **Every library call was compared with the original.** [probes/](../probes/README.md) has the scripts and the differences that remain.
- **The references were recorded again**, after looking at each frame. Native calls take different time, so the title and character select are caught a moment earlier or later, and Arcade's opponent, which the game draws from the timer, is now Boba Fett.
- **A release packages every file in `src/`.** The list used to be typed by hand and would have missed `libapi_glue.c` ([test](../tests/test_packages.py)).

### Checked on 22 December

- **Recorded runs:** `python -B tools/check_runs.py`, all eight, on Linux with gcc.
- **Both packages,** as GitHub built them: [Release v0.3.1](#release-v031-for-windows-and-linux).
- **Online:** direct and through the relay, 59 of 59 state comparisons each, no desyncs. A Windows and a Linux player [agree just as well](online.md#windows-against-linux).
- **Library calls:** compared with the originals, the movie functions also with 5,000 made-up movies ([probes/](../probes/README.md)).
- **Played by script, no stops:** every entry of the main menu; a save, a load and a cold start with the saved options; eight random VS fights; every sequence in the command lists of the eight starting fighters, bare-handed and armed, and of Darth Vader, Mara Jade, Jodo Kast, the Stormtrooper and Slave Leia (the game keeps those five locked, so they were chosen by writing the choice into memory, in a private build).
- **Played to the end:** Arcade with Han Solo, through the ending and the credits back to the title; Survival, won and lost; Team Battle with one and with two players; all nine ending movies; and twelve minutes with no button pressed. The opponents were kept at one hit left, again in a private build. Winning Arcade said "Stormtrooper released" and winning Survival "Jodo Kast released", so fighters unlock by playing.
- **Rendering:** at 1x the player window's renderer draws all eight recorded scenes like the software renderer, within 0.7 of 255 levels on average. At 4x they are the same scenes with finer edges. This was a Vulkan driver without a graphics card.
- **Not checked:** the game on a real Windows PC; graphics cards, sound output and controllers on either system; two PCs over the internet; unlocking Darth Vader, Mara Jade and Slave Leia by playing.

## Release v0.3.1, for Windows and Linux

The guides for [Windows](windows-launcher.md) and [Linux](linux-launcher.md) cover setup, updates, troubleshooting and the offline MCP interface, and [Making a release](releasing.md) the steps. Keep the [agent presets](../launcher/agent.json), [run manifest](../data/runs-us.json) and [packaged input scripts](../tools/package_windows.py) in sync. Repeat the disc tests after any change to the runtime or game glue. The [setup tests](../tests/test_launcher_setup.py) and [disc tests](../tests/test_launcher_disc.py) use synthetic fixtures.

**How it was built.** GitHub built both packages in [one run](https://github.com/CodaLilitari/OpenTerasKasi/actions/runs/51025370167) of the [Packages workflow](../.github/workflows/packages.yml): the ZIP on Windows, with its launcher, and the tar.gz on Ubuntu 22.04. [v0.3.1.sha256](releases/v0.3.1.sha256) has their hashes. The run also tried both without a disc, with a small PlayStation program of our own: on Windows, Ubuntu 22.04 and 26.04, Debian 12, Fedora, Arch Linux and openSUSE Tumbleweed. That program was drawn through Direct3D 12 on Windows and through Vulkan on Ubuntu 26.04, by drivers that need no graphics card.

**How it was checked,** with those two files and the real disc:

- **Linux:** one-time setup on Ubuntu 22.04 and 24.04, which gave the same player on both; `--verify-reference`; the [recorded runs](../tools/check_runs.py) on the installed player, cycle counts and saved card included; every MCP preset; an update to the published release, started with **Check now** in the launcher's window and up to the running game. An earlier build of the same launcher was also operated in X11 and Wayland sessions, and started the game up to character select, drawn by Mesa's software Vulkan.
- **Windows, under Wine:** one-time setup; an update of a v0.3.0 installation, without the disc and with its saves kept; `--verify-reference`; the same recorded runs; every MCP preset. The updater in v0.3.0 finds and installs the published ZIP.
- **Online:** [a Windows against a Linux player](online.md#windows-against-linux), each as host once, direct and through a relay.

The window of the Windows launcher is that of v0.3.0, without the faint line that was beside its logo.

## Windows release v0.3.0 (19 December 2026)

The release bundled the toolkit at [v0.1.0-preview.2](https://github.com/CodaLilitari/psyq-recomp/releases/tag/v0.1.0-preview.2).

The December 19 verification reproduced all four [headless cases](../data/runs-us.json) from a verified US disc, including the reference audio hashes.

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
