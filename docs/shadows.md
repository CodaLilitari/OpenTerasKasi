# Shadows of the Empire fighters

**Development preview.** This branch adds 15 offline fighters from the PC edition of *Shadows of the Empire*. Public v0.7.0 has the Jedi Knight importer. Its launcher does not have the Shadows row.

[![Dash fires at Fett during Practice in the native player](screenshots/shadows-burst.png)](screenshots/shadows-burst.png)

## Play

1. Finish the usual one-time setup with your own US *Masters of Teräs Käsi* PlayStation disc.
2. Choose **Fighters** in the [Windows](screenshots/windows-shadows.png) or [Linux](screenshots/linux-shadows.png) preview. In the third row choose **Folder…** for the PC CD, its `SDATA` folder or a full installation. **Image…** reads a local PC CD image directly (`.cue`, `.bin`, `.iso` or `.img`). Use the CUE for a set with several tracks. Keep the tracks beside it.
3. Leave the Jedi Knight and Mysteries fields blank for Shadows alone. To combine games, include every source you want to keep. Choose **Build**. The normal player reads the finished pack without reopening the PC CD. Keep the source for future rebuilds.
4. Leave **Play with them** checked. Go **Back** to **Play**, choose **Practice** and press **Up** twice from `TERAS KASI` for `SOTE 1/2`. Press **Down** for `SOTE 2/2`. Pick a fighter with ✕ and a dummy the same way.

Shadows alone adds no stages. [All three PC games](roster.md#build-the-roster-in-the-launcher) give you 49 extra fighters and six arenas. The extra pages are available in Native C and Classic. Online play uses the original fighters.

## First moves

Face right. Roll through the directions, pressing the last direction and button together. Reverse left and right when facing the other way. Use R2 to draw a weapon first. ⚡ spends power. See the [importer's full move list](roster-moves.md#dash-rendar) for the rest.

| Fighter | Try this | Result |
| --- | --- | --- |
| Dash Rendar | ↓ ↘ → △ | Two blaster shots |
| Dash Rendar | ↓ ↘ → □ or ↓ ↙ ← □ | Seeker ⚡ or disruptor ⚡ |
| Snowtrooper, stormtrooper, army commando | ↓ ↘ → △ | Four shots, three shots or one heavy shot |
| Coruscant guard | → + △ up close | Rifle butt |
| Boba Fett | ↓ ↘ → □ or ↓ ↙ ← □ | Wrist flame or jetpack rocket ⚡ |
| Train guard | ↓ ↘ → △ or ↓ ↙ ← △ | Overhead blow or low staff sweep |
| IG-88 | ↓ ↘ → □ | Flame from the free arm |
| Assassin droid, palace droid | ↓ ↘ → △ | Alternating pulse cannons or twin blasters |
| Assassin droid, palace droid | ↓ ↙ ← △ | Tracking missile ⚡ or charged blast |
| White and brown wampas | ↓ ↘ → △ or ↓ ↙ ← △ | Raking claws or a throw. White throws ice, brown throws stone |
| Gladiator | ↓ ↘ → △, ↓ ↙ ← △ or ↓ ↘ → □ | Alternating lasers, rocket ⚡ or flame |
| Loader droid | ↓ ↘ → △ or ↓ ↙ ← △ | Hydraulic ram or cargo crate |
| Swoop rider | ↓ ↘ → △ | Shoulder tackle |

With the standard keyboard layout, △ is **S**, ✕ is **Z** and R2 is **3**. On a gamepad, use the top face button, bottom face button and right trigger. Try a ram from your starting position. Then walk forward and try it again. The loader draws its housing back and sends the inner sleeve and end plate out by different amounts.

## What the cameras show

| [Loader extending its right arm](screenshots/shadows-ram.png) | [Rider on foot](screenshots/shadows-rider.png) |
| :---: | :---: |
| ![The nested arm spans the gap to the stormtrooper](screenshots/shadows-ram.png) | ![The dismounted rider, with his chest visible, fighting in Canyon Oasis](screenshots/shadows-rider.png) |

Set **Picture → Life bars and names → Aurebesh + readable** to match these shots. **Native C** and **Classic** select the game logic separately. Both players can draw the [new display](picture.md#the-new-display). The headless reference runner captures the console framebuffer before that display is composed. Use the player and `--frame-window` for a screenshot of the new HUD. Use [the capture command](screenshots/README.md#shadows-preview) to record all four matchups and check both saber handles.

### Playing from the other side

[![The second player extends the loader’s arm to the left in a Versus match](screenshots/shadows-versus.png)](screenshots/shadows-versus.png)

Choose **Two players** in the launcher and **VS MODE** in the game. Press **Up** once on the original fighter page for `SOTE 2/2`. Select the assassin droid on the left and the loader on the right. For the ram, the loader now uses ↓ ↙ ← △. On the Classic keyboard layout, player two can roll **K**, **K + J**, **J + O**. The [first controller](../runs/roster-shadows-p1.txt) and [second controller](../runs/roster-shadows-p2.txt) replays go through both player selections. The timer and both names come from the new HUD.

## Movement

Red's reader finds the PC models, level hierarchies and available motions. The converter maps them onto the fighting game's skeletons. Attacks, timing, damage and missing poses are adaptations for Teräs Käsi. A matching name does not mean a move was present in the PC game.

- **Fett.** Helmet surfaces set his height. The pack rocket no longer counts as the top of his head. His cape pivots at the shoulder, and the snowtrooper’s hanging skirt at the hip. Both follow the PC animation tracks. The firing pose turns the muzzle toward the opponent. A hand cue triggers the rocket from the upper body.
- **Train guard.** The hand's baked-in spear geometry is omitted. Hoar's functional staff takes its place, including the grip, attack timing and contact tests.
- **Wampas.** Both target a standing height of three metres. The brown one has a darker coat. Compare the disc model at rest with its standing motion (`waSt`) before judging its height. The stored pose compresses the torso and makes the creature look shorter.
- **Loader.** The machinery in `DATA22` has no character performance for these attacks. The Suprosa campaign loader in the Jedi Knight mod shows how the bridge, cab and four pieces of each arm line up. The [new motion](../tools/jk_roster/loader.py) lowers the bridge on its post, swings the housings and slides the inner tubes. The stroke stops earlier at close range. Each arm can work independently. Even the ordinary kick buttons fire a plate, with the original hit timing.
- **Rider.** The bike and rider in `DATA17` form one rigid object. The [dismount](../tools/jk_roster/rider.py) keeps the rider’s surfaces and estimates limb pivots where neighbouring pieces meet. Both boots rest on the pegs in the source. The fighting stance levels their soles and points the toes forward. His ground moves are adaptations.
- **Droids.** IG-88 has a separate wrist pivot, and characters with a lower spine can lean from the waist. The two cannons on the other droids can alternate during one burst. Droids and creatures using Chewbacca's controls keep both button tables usable. R2 plays a display with the original switch timing and no bowcaster.

## Sound

The importer reads the original WAV files from the PC game. For 13 fighters, both hurt slots follow the mod’s choices for `hurtimpact` and `hurtenergy`. The two events point to the same sample for each fighter. We compared the files byte for byte before trimming silence and adjusting levels.

| Fighter | Name in the mod | Name on the PC disc |
| --- | --- | --- |
| Dash | `mpstdash.wav` | `TRPRSCRM4.WAV` |
| Swoop rider | `mpsttd2.wav` | `TRPRDIE4.WAV` |
| Snowtrooper, stormtrooper, Coruscant guard, army commando | `mpstthrt.wav` | `TRPRDIE1.WAV` |
| Train guard | `mpstgr.wav` | `GARDROAR.WAV` |
| IG-88 | `mpstcr2.wav` | `CRUNCH2.WAV` |
| Both wampas | `mpstwr.wav` | `WAMPROAR.WAV` |
| Assassin and gladiator droids | `mpstcr1.wav` | `CRUNCH1.WAV` |
| Loader droid | `swo_ex-tiny1.wav` | `EX-TINY1.WAV` |

The loader’s cue comes from the Suprosa campaign actor. The other rows follow the Release 03 multiplayer sound classes. The palace statue has no assigned hurt sample in that set, so its fighter uses two mechanical effects. Fett keeps his Teräs Käsi voice and has imported weapon effects.

Dash and the rider share recordings with soldiers. We found no separate combat voice bank for either. Dash uses `JUMP-1.WAV` for effort. IG-88 uses speech and machinery, the train guard uses staff and voice sounds, and the wampas roar.

Use [the audio check](port.md#listen-to-an-import) to audit the pack or replay with the normal mixer. With `--option roster_audio_trace=1`, a `roster-audio play` entry means an imported sound started. A `roster-audio fallback` entry means the request passed back to the template. It does not prove a sound played.

## Reproduce a check

[Build a pack](roster.md#build-it-from-source) outside the checkout and [build the standalone native runner](port.md). With all 15 Shadows fighters available in the standard order, use the following from the project root. Substitute your own paths.

```sh
python3 -B tools/check_shadows.py --roster "$PACK" --binary "$HEADLESS" \
  --exe "$EXE" --disc "$DISC"
```

The [menu replay](../runs/roster-shadows.txt) uses only controller inputs. Thirty separate Practice probes select opponents directly, supply power for the five metered attacks and check the running animation, contact and projectile types. Five of the probes exercise the loader, checking the crate and reading the joints throughout two ram distances and both ordinary strikes. The twin volleys also check the first position of each shot against the two hand joints. For the rider, the check reads both exported costume models and verifies that each of the 20 chest triangles shares its three edges with neighbours facing the same way. It also checks each boot for a level sole from heel to toe. The agent starts paused at frame 1. The first Start press is on frame 200, just as it is with `--input`. Each probe samples hits every video frame. A new projectile can be visible at age one for two frames, so the check counts each launch once. Pass one or more fighter IDs after the options to run only those probes. No save file is needed.

### Checking the joints

We compared the PC disc against the campaign actors in the Shadows mod’s Playtest 14 and its multiplayer models in Release 03. Both mod sets were visual references for development. Players need only the source games they select. The installer reads no Jedi Knight mod files.

- Compare `DATA22` against the Suprosa actor `r4loader.3do` and its strike keys. The folded PC hierarchy alone omits the deployed height and stroke. The fighting pose and range are adaptations.
- Compare the 22 torso vertices in `02echobase/wp_wampa.3do` with those in the PC standing animation. Once the size is matched at the hip, one torso dimension in the campaign mesh measures about 80% of its length in the upright pose. The stored PC rest matrix has that same compression. Judge the arms in the context of the posture.
- Compare the snowtrooper in `trSt` and Fett in `BSTD` with the same poses on the exported body. Check the cloth separately in `trSh` and `BSHT`. The importer uses spare joint 21 on those two bodies. The waist is joint 7, the chest is joint 8.
- For the rider, compare the edge lengths of the 216 triangles using materials 89 to 96 before splitting faces at texture seams. The multiplayer skin `sote_biker.3do` is a useful standing reference. Turning the shins down still left the right and left soles tilted by about 36°. The rest angles in [figures.py](../tools/jk_roster/figures.py) come from the four corners of each PC boot. The fighter is rebuilt from the PC surfaces and uses an adapted Teräs Käsi stance.

#### How the ram works

The Suprosa loader uses a mast and telescoping arms. Both `r4strkl.key` and `r4strike.key` have 27 samples at 24 fps. Measured along the rail in PC model units, the housing draws back 1.60. The sleeve extends 6.20 and the end plate extends 9.30. The campaign machine angles down 29.2° at full reach. For a standing opponent we aimed down 12° and turned the arm inward. The 35 samples in the exported ram at 30 fps fall on either side of the peak, so the longest recorded plate travel is 8.39. This puts the plate at the stormtrooper’s waist in [the contact frame](screenshots/shadows-ram.png).

In this pack, a [slide](../tools/jk_roster/anim.py) uses an optional eight-byte `0x4000` record in the OMOV event table. It assigns a channel component to a joint axis with an absolute rest position and a signed gain in 4096ths. The optional `0x4001` record immediately after it limits positive extension by the game’s fighter separation (`0x800AB7F4`). This keeps small jabs within reach and prevents a long stroke from passing straight through a nearby fighter. Packs without slide records use the existing model walk.

[The importer](../tools/jk_roster/loader.py) writes each arm’s housing, sleeve and plate displacements on channels 18 and 19. Channel 20 lowers the bridge. Joints 21 and 22 carry the two independent sleeves. The [runtime](../src/roster_moves.c) sets each offset before [the model walk](../port/model.c), including the Classic path through the wrapper at `0x80025994`. A repeated pose starts from the same rest values every frame, so it cannot accumulate travel. Contact, projectiles and the visible model use the same joints.

To compare the two sides, start with the [Versus inputs](#playing-from-the-other-side). Use copies outside the checkout. For player one, add `986 LEFT 6` and `1010 LEFT 6` after the page change, then `1810 R2 6` after stage selection. Both players now select the loader. Run once with the last three inputs on player two. Move them to player one and change both occurrences of `LEFT` in those three lines to `RIGHT` for the second run. Keep the selection inputs intact.

In each run, check motion 173 on the attacking side. The defender can pull its housing back in reaction 37 after the hit, but its sleeve and plate should stay at rest. Both sets of joint positions should return to the same starting values. The two full strokes should match when the sides are swapped.

### Why the rider lost his chest

[The PC mesh reader](../tools/jk_roster/shadows.py) handles two kinds of face in the draw list. Type 7 gives a triangle. Type 6 gives a quad. In the rider's `DATA17` mesh, material 96 has a large quad beside several triangles. Its four indices `a b c d` need to form `a b c` and `a c d`. Reversing those two faces leaves the correct triangle count but makes the front invisible when [the renderer](../port/render.c) culls back faces. This also affected the other fighters. A [small fixture](../tests/test_shadows.py) puts a triangle beside a quad and tests which way they face.

### Surfaces that disappeared in a turn

A side view can hide an open cuff, an armour plate or the back of a pouch. In the 29 Jedi Knight references checked here, 28 models mark all their faces as two-sided. The Suprosa loader uses pairs of opposing faces instead. The PC geometry remains the source of the fighter.

The [PC reader](../tools/jk_roster/shadows.py) uses bit `0x10` on each material as a cue for cloth and other thin surfaces. The same bitmap can have different material settings. This is an import rule inferred from the data. We did not trace the PC renderer. [The converter](../tools/jk_roster/figures.py) also checks for exposed edges across all materials on a moving part. It marks the triangles at those edges before texture clipping. That keeps both sides of Fett’s pouches and the trooper’s shoulder visible. The rider’s boots and inner legs were hidden by his bike.

The loader needs a narrower rule. Drawing the backs of the central mechanism can cover the outer shell, so only the shoulder caps and end plates use two-sided groups. [The exporter](../tools/jk_roster/bmd.py) keeps the authored triangle directions on the Shadows models. Adjacent faces can share a lighting normal even where one faces inward. Using that normal to choose which side to draw lost the back of the loader’s bridge.

The pack check inspects the two costumes of nine fighters for the two-sided flags on specific joints. It also looks for two pairs of opposing triangles across the loader bridge. Run it with `loader_droid` to check just the loader and its five Practice probes. For a visual check, follow the plate during a short strike, then turn the camera behind the shoulder. Check the same pose in both costumes before changing the rig.

### Scope

These tests cover specific inputs and distances. They do not establish balance, every joint through every animation, or every texture on the CD. Keep game files, packs and captures outside the source tree.
