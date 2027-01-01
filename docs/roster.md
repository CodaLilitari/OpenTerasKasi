# Extra fighters from your PC games

In this preview **Shadows of the Empire for PC** adds [15 fighters](shadows.md), including Dash Rendar, IG-88 and the two wampas. You can build them on their own. The public **v0.7.0** launcher supports the two Jedi Knight games. It does not have the third row yet.

*Jedi Knight: Dark Forces II* (1997) and *Mysteries of the Sith* (1998) supply up to **34 fighters** and [six arenas](#the-arenas). All seven Dark Jedi are there as in Jedi Knight's campaign, Boc with both his lightsabers. With all three PC games you can add **49 fighters**.

You need your own US *Masters of Teräs Käsi* disc and at least one of the PC games. The importer reads them locally. Keep the generated files on your computer. The same roster works offline in [Native C](port.md) and Classic. Online matches use the original roster.

| Character select, `JKDF2 1/3` | Boc against Gorc | Jerec's lightning |
| :---: | :---: | :---: |
| [![Character select with the page of the Dark Jedi](screenshots/roster-charselect-jkdf2.png)](screenshots/roster-charselect-jkdf2.png) | [![Boc with two purple lightsabers against Gorc with a thick orange one](screenshots/roster-boc-vs-gorc.png)](screenshots/roster-boc-vs-gorc.png) | [![Jerec holds Kyle Katarn in his lightning](screenshots/roster-jerec-lightning.png)](screenshots/roster-jerec-lightning.png) |
| **Kyle Katarn against Darth Vader** | **Bossk's concussion rifle** | **Kyle sends a bolt back** |
| [![Kyle Katarn swings a green lightsaber at Darth Vader](screenshots/roster-kyle-vs-vader.png)](screenshots/roster-kyle-vs-vader.png) | [![Bossk fires his concussion rifle](screenshots/roster-bossk-concussion.png)](screenshots/roster-bossk-concussion.png) | [![A bolt on its way back to the scout trooper who fired it](screenshots/roster-bolt-sent-back.png)](screenshots/roster-bolt-sent-back.png) |

| Valley of the Jedi | Dromund Kaas temple |
| :---: | :---: |
| [![Jerec against Kyle Katarn in a red hall, before a giant stone head](screenshots/roster-arena-valley.png)](screenshots/roster-arena-valley.png) | [![Mara Jade against Dark Kyle on the star disc of a Sith temple](screenshots/roster-arena-temple.png)](screenshots/roster-arena-temple.png) |
| **Canyon Oasis** | **Battleground Jedi** |
| [![Yun against Kyle Katarn on a metal deck in a pool between cliffs](screenshots/roster-arena-oasis.png)](screenshots/roster-arena-oasis.png) | [![Sariss against Kyle Katarn before the burning wreck of a ship](screenshots/roster-arena-battleground.png)](screenshots/roster-arena-battleground.png) |
| **Valley of the Jedi Tower** | **Jedi High School** |
| [![Maw against Kyle Katarn on a round landing pad before a grey tower in a canyon](screenshots/roster-arena-tower.png)](screenshots/roster-arena-tower.png) | [![Trainer Kyle against Dark Kyle on a round landing pad before a lawn and a tall school](screenshots/roster-arena-school.png)](screenshots/roster-arena-school.png) |

## Build the roster in the launcher

1. Set the game up first, on [Windows](windows-launcher.md#first-run) or [Linux](linux-launcher.md#first-run).
2. Choose **Fighters**. Check the detected folders. Leave only the games you want to include in this build. Use **Folder…** to locate an installation. For Shadows, choose the folder with `SDATA`, `SDATA` itself, or **Image…** for the PC CD (`.img`, `.bin`, `.cue`, `.iso`). Keep a CUE together with its tracks.
3. Choose **Build** or **Build again**. Allow a few minutes. Setup checks for 24 MB free for Shadows alone, 130 MB for either or both Jedi Knight games, or 150 MB for a mixed pack.
4. Leave **Play with them** checked and go **Back** to **Play**. On character select press **Up** twice from the original page for `SOTE 1/2`. **Down** advances one page.

| Windows preview | Linux preview |
| --- | --- |
| [![Windows Fighters page with a third row for a Shadows folder or CD image](screenshots/windows-shadows.png)](screenshots/windows-shadows.png) | [![Linux Fighters page with all three PC games](screenshots/linux-shadows.png)](screenshots/linux-shadows.png) |

| Included PC games | Extra fighters | Extra arenas |
| --- | --- | --- |
| Shadows | 15 | None |
| Jedi Knight | 23 | Five |
| Mysteries of the Sith | 30 | Dromund Kaas temple |
| Jedi Knight and Mysteries | 34 | All six |
| Jedi Knight and Shadows | 38 | Five |
| Mysteries and Shadows | 45 | Dromund Kaas temple |
| All three | 49 | All six |

Boc, Gorc, Pic and Maw need Jedi Knight's campaign. With Mysteries alone, Jerec, Sariss and Yun wear their multiplayer skins.

**Build again** to change the games included or to update an older pack. Include all the games you want to keep. A successful rebuild replaces `roster` beside [the installed game](windows-launcher.md#saves-and-recovery). If you put pictures of your own there, setup keeps the previous folder as `preserved-…`. Uncheck **Play with them** to play without the pack.

You can also use the packaged launcher from a terminal. Use `OpenTerasKasi.exe` on Windows. Supply one or more of the three paths to select exactly those sources. With no paths it tries the installed games it finds.

```sh
./OpenTerasKasi --build-roster --sote "/path/to/SWSOTE.img"
./OpenTerasKasi --play --native --roster
```

## Build it from source

Use the US disc (`SLUS-00562`, CUE and BIN), at least one PC game, and Python 3.10 or newer with NumPy and Pillow. Here is a full import.

```sh
python3 -m pip install numpy Pillow
python3 -B tools/import_jk_roster.py \
  --disc "/path/to/Star Wars - Masters of Teras Kasi.cue" \
  --jkdf2 "/path/to/Star Wars Jedi Knight" \
  --mots "/path/to/Jedi Knight Mysteries of the Sith" \
  --sote "/path/to/SWSOTE.img" \
  --out "../psx-work/roster"
```

Omit any PC game you do not have. Keep the disc images, installations and output outside the checkout.

**Roster version 3** adds Shadows. Rebuild earlier packs to include the new group or pick up revised moves and sound assignments. Check the version in `manifest.json`.

| Option | What it does |
| --- | --- |
| `--fighter kyle_katarn,jerec,bossk` | Builds only these. The names are in the [table](#the-fighters) |
| `--no-voices` | Keep template sounds and skip imported fighter voices and effects |
| `--no-arenas` | Leaves the arenas out |
| `--no-texture-pack` | Leaves out `textures/`, the textures in full size and color |
| `--dry-run` | Tries everything and writes nothing |
| `--move-list FILE` | Also writes the list of moves as a Markdown page |

## Play with it

From the launcher, just choose **Play**. From source, `--roster` takes the folder that you built, and its textures with it:

```sh
python3 -B tools/build_play.py --native \
  --exe ../psx-work/motk/extracted/SLUS_005.62 \
  --disc "/path/to/Star Wars - Masters of Teras Kasi.cue" \
  --disable-device sio0,cdrom,gpu,mdec,spu,dma,irq,timers \
  --widescreen --res-scale 4 \
  --roster ../psx-work/roster-jk-mots \
  --run
```

- **From the source GUI** (`tools/gui.py`): put the folder into **Roster Pack Folder (optional)** and press **Launch Game**.
- **After building**, use `native/build/motk-play` for Native C or `build/motk-play` for Classic under the [work folder](port.md#build-and-play). Both accept `--option roster=<folder>` and `--texture-pack <folder>/textures`.
- **F6** switches the textures off and on.
- **The life bars** are [the new display](picture.md#the-new-display), each in the color of the fighter's own blade. `--display original` gives back the game's.
- **Online matches are always played without it.** Both launchers leave it out there, and the player refuses to start with it.

### In the character select

- **Up** and **Down** cycle through the original page and the groups you imported. The full pack has three `JKDF2` pages, two `MOTS` pages and two `SOTE` pages.
- **`?`** in the middle picks someone at random, on these pages one of the roster.
- **L1** held while you choose gives the second costume. If both players take the same fighter, the second gets it. Kyle's lightsaber is then yellow, Dark Kyle's red and Trainer Kyle's green. The others keep their colors.
- **L2** and **R2** change the arena in Versus and Practice. The new ones follow the game's nine. Without a roster this has to be unlocked first; with one it is open.

## The fighters

Each starts with an original fighter's moveset. The importer adds moves and can change the weapon, proportions and stance. **[What each of them can do](roster-moves.md)** is on a page of its own. The importer puts the same list into your roster as `moves.txt`.

| # | Name | For `--fighter` | From | Built on | Weapon |
| ---: | --- | --- | --- | --- | --- |
| 1 | KYLE KATARN | `kyle_katarn` | Jedi Knight | Luke Skywalker | Lightsaber, green (yellow in the second costume) |
| 2 | JEREC | `jerec` | Jedi Knight | Darth Vader | Lightsaber, red |
| 3 | SARISS | `sariss` | Jedi Knight | Luke Skywalker | Lightsaber, blue |
| 4 | YUN | `yun` | Jedi Knight | Luke Skywalker | Lightsaber, yellow |
| 5 | BOC | `boc` | Jedi Knight | Luke Skywalker | Two lightsabers, purple |
| 6 | GORC | `gorc` | Jedi Knight | Darth Vader | Lightsaber, orange |
| 7 | PIC | `pic` | Jedi Knight | Luke Skywalker | Lightsaber in the left hand, orange |
| 8 | MAW | `maw` | Jedi Knight | Darth Vader | Lightsaber, dark red |
| 9 | JAN ORS | `jan_ors` | Jedi Knight | Han Solo | Bryar pistol |
| 10 | BOSSK | `bossk` | Jedi Knight | Chewbacca | Concussion rifle |
| 11 | GREEDO | `greedo` | Jedi Knight | Han Solo | BlasTech DL-44 |
| 12 | C-3PO | `c3po` | Jedi Knight | Arden Lyn | Bare hands |
| 13 | DARK KYLE | `dark_kyle` | Jedi Knight | Luke Skywalker | Lightsaber, orange (red in the second costume) |
| 14 | DARK RAHN | `dark_rahn` | Jedi Knight | Darth Vader | Lightsaber, green |
| 15 | TRAINER KYLE | `trainer_kyle` | Jedi Knight | Luke Skywalker | Lightsaber, yellow (green in the second costume) |
| 16 | IMP COMMANDO | `imp_commando` | Jedi Knight | Boba Fett | Imperial repeater |
| 17 | IMP OFFICER | `imp_officer` | Jedi Knight | Han Solo | Officer's pistol |
| 18 | ADMIRAL | `admiral` | Jedi Knight | Han Solo | Officer's pistol |
| 19 | KRUGON | `krugon` | Jedi Knight | Chewbacca | Bowcaster |
| 20 | ONE-EYE | `one_eye` | Jedi Knight | Chewbacca | Carbonite gun |
| 21 | VEAMON | `veamon` | Jedi Knight | Han Solo | Bryar pistol |
| 22 | SANTIAGO | `santiago` | Jedi Knight | Chewbacca | Imperial repeater |
| 23 | RUGAR | `rugar` | Jedi Knight | Boba Fett | Seeker rail detonator |
| 24 | SCOUT TROOPER | `scout_trooper` | MotS | Boba Fett | E-11 with a scope |
| 25 | TIE PILOT | `tie_pilot` | MotS | Han Solo | Officer's pistol |
| 26 | AT-AT PILOT | `atat_pilot` | MotS | Han Solo | Officer's pistol |
| 27 | WEEQUAY | `weequay` | MotS | Boba Fett | E-11 blaster rifle |
| 28 | REBEL SOLDIER | `rebel_soldier` | MotS | Boba Fett | E-11 blaster rifle |
| 29 | REBEL OFFICER | `rebel_officer` | MotS | Han Solo | Bryar pistol |
| 30 | REBEL COMDR | `rebel_commander` | MotS | Boba Fett | Rail detonator |
| 31 | KAEROBANI | `kaerobani` | MotS | Han Solo | BlasTech DL-44 |
| 32 | ABRON MAR | `abron_mar` | MotS | Boba Fett | E-11 blaster rifle |
| 33 | PIRATE RAIDER | `pirate_raider_1` | MotS | Chewbacca | Rail detonator |
| 34 | PIRATE RAIDER2 | `pirate_raider_2` | MotS | Han Solo | BlasTech DL-44 |
| 35 | DASH RENDAR | `dash_rendar` | Shadows | Han Solo | Dash's blaster |
| 36 | SNOWTROOPER | `snowtrooper` | Shadows | Boba Fett | Blaster rifle |
| 37 | STORMTROOPER | `stormtrooper` | Shadows | Han Solo | Blaster rifle |
| 38 | CORUSCANT GRD | `coruscant_guard` | Shadows | Chewbacca | Blaster rifle |
| 39 | ARMY COMMANDO | `sote_commando` | Shadows | Boba Fett | Blaster rifle |
| 40 | BOBA FETT | `sote_boba` | Shadows | Boba Fett | Blaster rifle |
| 41 | TRAIN GUARD | `train_guard` | Shadows | Hoar | Fighting staff |
| 42 | IG-88 | `ig88` | Shadows | Chewbacca | Pulse cannon |
| 43 | ASSASSIN DROID | `assassin_droid` | Shadows | Chewbacca | Twin pulse cannons |
| 44 | PALACE DROID | `palace_droid` | Shadows | Arden Lyn | Twin blasters |
| 45 | WAMPA | `wampa` | Shadows | Chewbacca | Claws |
| 46 | BROWN WAMPA | `brown_wampa` | Shadows | Chewbacca | Claws |
| 47 | GLADIATOR | `gladiator_droid` | Shadows | Chewbacca | Twin laser cannons |
| 48 | LOADER DROID | `loader_droid` | Shadows | Chewbacca | Hydraulic arms |
| 49 | SWOOP RIDER | `swoop_rider` | Shadows | Arden Lyn | Bare hands |

The Jedi Knight group omits the original game's characters and multiplayer team colors. The Shadows group deliberately includes its own Boba Fett and stormtrooper. The two versions stay selectable on their respective pages.

### Moves

- **Animations** combine Teräs Käsi moves with actions adapted from the PC games. See [how the Shadows rigs work](shadows.md#movement). Jerec's slash and shred, Yun's flip and Boc's leap are those of the duels in Jedi Knight. The computer plays them too.
- **Strings.** Press the next button while the blow before it still runs.
- **Long chains** like those of the game's own fighters are there for everyone.
- **The Force** takes power from the bar, as the game's own powers do. Lightning, grip and deadly sight hold the opponent as long as they last.

### Weapons

- **Jedi Knight** supplies its weapon models and shot pictures. Shadows uses models from the PC game, the template staff, and a mix of imported and procedural effects. Who carries what follows the campaigns' characters and the personalities of MotS's multiplayer. Bossk has the concussion rifle, the scout trooper an E-11 with a scope. Most have a second way to fire.
- **Damage** is on this game's scale. A pistol's shot costs about a sixteenth of a full life; Han Solo's costs a tenth. A repeater's cost less each, a charge from the rail detonator more.
- **Lightsabers** have the colors, lengths and hilts of Jedi Knight, and lie in the hand as they do there. A blade that is only held up turns every third blaster bolt aside. **△+□** is a short wave of the Force, and everything that the roster's weapons fire flies back at the one who fired it. The guns of the game's own fighters are not touched by either.

### Sounds

The game mixes voices, swings, hits, shots and powers from your installed games with the normal match audio. The effects slider sets their level. Each sound rotates through its own takes, so a swing can no longer make the next grunt skip a recording. When a shot and the hit reaction both request a pain sound in the same frame, the fighter cries out once. The opponent can still react independently.

**Jedi Knight.** Rebuild older packs to get Jerec’s campaign breaths and growls in place of Kyle’s borrowed grunts. The importer uses short sections from `i00je04z.wav` and `i00je03z.wav` when available, with a short fade at each cut. An installation missing the campaign takes can still use the earlier alternatives. Rebuilding with `--no-voices` keeps the template fighter’s voice, even if a previous import left a `voice.bin` in the folder.

**Shadows.** Thirteen fighters use the same hit reactions as the Shadows mod. Rebuild your pack to hear them. The importer gets those recordings from your PC game. Dash and the rider share soldier clips. The loader plays the Suprosa impact effect, and Fett keeps his Teräs Käsi voice. [Recording sources and exceptions](shadows.md#sound).

The main bank holds 16-bit PCM at the recording’s sample rate. It trims silence and adjusts peaks. A smaller compressed overlay fits the template’s audio budget and covers a missing main bank. Some fighters share recordings where their source game has no unique performance.

To check your own pack, run `python -B tools/check_roster_audio.py --roster PATH`. To listen to the imports without the music and standard sound effects, see [the replay and listening test](port.md#listen-to-an-import). The diagnostic option `--option roster_audio_solo=1` affects only what you hear. Leave it out for normal play.

## The arenas

Jedi Knight's levels do not fit: a ring here is 25 metres wide, and most of their rooms are smaller, or far larger. So each arena is built anew around such a ring, from the textures, the props and the sounds that its place has in your game.

| Arena | From | What is there |
| --- | --- | --- |
| **VALLEY OF THE JEDI** | Jedi Knight | A platform of inscribed slabs in the red hall, with a drop on every side. Four giant stone heads, a different one each way, and eight statues |
| **DROMUND KAAS TEMPLE** | MotS | A star disc in a round hall, warriors on the gates, fires on the columns, a band of glowing signs under the dome |
| **CANYON OASIS** | Jedi Knight | A metal deck in the pool. The lit catwalk on its orange columns, cliffs, a grey sky |
| **BATTLEGROUND JEDI** | Jedi Knight | Bare rock beside the wreck of the ship, torn open and burning, and a stream along the other side |
| **VALLEY OF THE JEDI TOWER** | Jedi Knight | Maw's landing pad, high up in a canyon. The tower at the end of a catwalk, and on the other side a cargo ship that is longer than one can see |
| **JEDI HIGH SCHOOL** | Jedi Knight | A landing pad above the lights of a town. A catwalk leads to the lawn and the green arch of the school |

- **In Versus and Practice** you [choose](#in-the-character-select). In Arcade, Survival and Team Battle about every second match with one of the roster is in one of them.
- **In all six a push over the edge counts,** as in the game's own. From the two landing pads it is a long way down.
- **Jedi High School** is after the landing pad and the entrance of *Jedi's High School*, the multiplayer level that **PeD_HeAd** released on 2 May 1999 and players know as JHS. You do not need his level, and nothing of it is used: the pad, the walls and the grass are Jedi Knight's own.
- **[How the game keeps an arena](arenas.md)** has what they are built on, and how to add one.

## The files of a roster

```text
<folder>/
├── roster.tsv              first line "# OTK-ROSTER v1", then a table of the fighters
├── arenas.tsv              the arenas: file and name, separated by a tab
├── moves.txt               the list of moves, for reading
├── manifest.json           sizes and counts, for checking
├── textures/               PNGs named by the texture hash in video memory
│   └── texture-aliases.tsv  optional list of other hashes that use the same picture
├── arenas/<id>.bin         "OARN" 1: colors, lights, ring, fires, backdrop, model
├── arenas/<id>.snd         "OSND" 1: what is heard around the ring
└── fighters/<id>/
    ├── model.bmd           the body, up to 92,160 bytes, loaded at +0x1A000 of the fighter's file
    ├── shadow.bmd          his shadow, up to 16,384 bytes, at +0x30800
    ├── strip.tim           32 × 32, 256 colors: the small picture in the character select
    ├── portrait.tim        80 × 128, 256 colors: the large one
    ├── holo.tim            10 pictures of 40 × 100, 16 colors: the turning hologram
    ├── moves.bin           "OMOV" 2: moves, commands, strings, what the computer plays, animations
    ├── arms.bin            "OARM" 1: shots, blasts and powers, and their pictures
    ├── sounds.bin          "OSND" 1: 16-bit recordings
    ├── voice.bin           "OWSF" 1: the voice in the console's own format, for when sounds.bin is missing
    └── model2.bmd, strip2.tim, portrait2.tim    the second costume
```

**Shared textures.** A picture can appear at several places in the game’s video memory. The importer saves one PNG and writes the other keys in `textures/texture-aliases.tsv`. Each line has a 16-digit hexadecimal key, a tab and the key of the PNG to use. It takes one step to look up a picture. A PNG named for the first key takes precedence, so you can replace just one use of a shared texture. Older packs with individual PNGs still work.

Our full pack went from 1,346 PNGs to 174 PNGs and 1,172 aliases. We checked the SHA-256 of the image picked for each key. Every image matched the earlier pack. This saved 30.2 MiB across the fighters and arenas.

Only the first five of a fighter's files are needed. Without `moves.bin`, `arms.bin` and `sounds.bin` he has the moves, weapon and sounds of the one he is built on. A file that is damaged is refused with a line that names it.

`roster.tsv` has seven columns, separated by tabs, and room for 64 fighters:

| Column | |
| --- | --- |
| `id` | the folder's name: `a-z`, `0-9` and `_`, up to 31 |
| `name` | what the game shows, capitals, up to 16 |
| `group` | the name of his pages, up to 12. Fighters of a group stand together |
| `template` | the one he is built on, by the name of his file: `hs`, `al`, `ch`, `th`, `ho`, `ls`, `bf`, `le` or `dv` |
| `ambient_rgb` | the color of the light on him, `RRGGBB` or `-` |
| `saber_rgb` | his lightsaber's, `RRGGBB`, or `RRGGBB/RRGGBB` with another one for the second costume, or `-` |
| `flags` | 1 has a second costume, 2 has `voice.bin`, 4 carries a lightsaber |

`voice.bin` is a header of 20 bytes, up to 32 entries of 20 bytes and the console's ADPCM blocks. The other formats are described where they are written: [moves.py](../tools/jk_roster/moves.py), [anim.py](../tools/jk_roster/anim.py), [arms.py](../tools/jk_roster/arms.py) and [sounds.py](../tools/jk_roster/sounds.py). `OARN` is described where it is read, in [roster_arenas.c](../src/roster_arenas.c).

## For developers

[How the game keeps a fighter's moves](fighters.md) and [an arena](arenas.md) has what was found out about it.

- **The player's side** is in `src/`: [roster.c](../src/roster.c) (character select, loading, models, names), [roster_moves.c](../src/roster_moves.c) (movesets, strings, Boc's second lightsaber), [roster_shots.c](../src/roster_shots.c) (weapons and powers), [roster_arenas.c](../src/roster_arenas.c) and [roster_sounds.c](../src/roster_sounds.c). Twenty-seven [wrappers](../config/slus_00562.json), `motk_roster_*`, `motk_moves_*` and `motk_arenas_*`, call it. With a roster the game gets 4 MB of memory in place of 2, for the animations.
- **The launchers' page** goes through [setup_game.py](../launcher/setup_game.py) and [roster_setup.py](../tools/roster_setup.py), which finds the games. If a change makes better rosters, raise `VERSION` in [jk_roster](../tools/jk_roster/__init__.py). The page then says so to everyone whose roster is older.
- **The importer's** is in [tools/jk_roster/](../tools/jk_roster/): [fighters.py](../tools/jk_roster/fighters.py) has a function for each fighter, which says what he can do, in the words of [styles.py](../tools/jk_roster/styles.py). [weapons.py](../tools/jk_roster/weapons.py) has the guns, [sabers.py](../tools/jk_roster/sabers.py) the lightsabers, [manifest.py](../tools/jk_roster/manifest.py) the list. The arenas are in [arenas.py](../tools/jk_roster/arenas.py), built with [arena.py](../tools/jk_roster/arena.py). The readers for Jedi Knight's files are in [sith.py](../tools/jk_roster/sith.py).
- **To try a fighter:** `--option roster_fight=bossk,kyle_katarn` sends these two into the next match, whoever was chosen. The game's own fighters go by the names of their files, `dv` for Darth Vader. `-` leaves a side as it is. Behind a second comma comes the arena, `0` to `8` for the game's or `valley`, `temple`, `oasis`, `battleground`, `tower` or `school`.
- **Tests:** `tests/test_roster_*.py`, `tests/test_jk_*.py`. They need neither the disc nor Jedi Knight. [A made-up fighter](../tests/made_up_fighter.py) stands in for the game's.

### How it was checked

The v0.6.0 Windows and Linux packages built the full version 2 roster from the same installed games. The contents matched byte for byte apart from the two installation paths in the manifest. The [standalone C player](port.md) then ran a scripted Practice bout for each fighter. Each produced both a voice and an effect, with 135 vocal starts and 401 effect starts across the 34 recordings. The bank audit found 272 voice slots and 200 referenced effects.

In four additional recordings we isolated the imports, then recorded the same inputs with game audio enabled. Jerec, Bossk, Sariss and Boc each had audible signal on the isolated track. None of the four stereo mixes reached full scale in the checked excerpts. This measures headroom. Use the [listening test](port.md#listen-to-an-import) to judge voice balance on your speakers.

The [new capture](screenshots/native-jerec-bossk.png) shows Jerec and Bossk in the standalone Windows player. The [recorded inputs](../runs/roster-select.txt) pick them from the character selector, including a canceled selection and a page change. The same recording through the local MCP adapter produced identical game states and frames on Windows and Linux.

With the real disc and both games, on Linux, on 29 December 2026:

- **Fights:** everyone once as player 1 and once as player 2, 68 fights of 40 seconds, random buttons against the computer. None stopped.
- **Blows:** every button of all 34, alone and with a direction, armed and bare-handed, against someone within reach. Each lands. A few pass over Pic, who is small. The eleven with lightsabers once more after their hilts had been put right: a step away all of their 242 blows land, and at two and a half metres 8 miss, all of them kicks and low spins.
- **Strings, chains and powers** with every gap between two presses that a hand would make. Damage as the practice mode counts it. The sounds, found in what the player mixes at the moment they belong to.
- **The arenas:** 72 fights of 40 seconds, twelve in each, random buttons against the computer. None stopped. Fighters put over the edge, and on from there. Versus, Practice, Arcade, Survival and Team Battle; an own arena and then the game's whose place it had taken, with the game's table as it was. From 120 random places in each, a picture with bright paint behind everything, to find holes. From 100, at every dot, whether what is drawn last is also what is nearest.
- **The arenas' sounds:** in a recording they begin with the fight and end with it. They are as loud as those of the game's louder arenas.
- **The game without a roster:** the eight [recorded runs](../data/runs-us.json) come out as recorded.
- **Damaged files:** 6,000 of a fighter's and 2,800 of an arena's, with the compiler's checks for bad memory use on. Each was refused or played.
- **The build:** from the Linux launcher, from the Windows launcher under Wine, and on a real Windows PC. All three gave the same files. The PC took three minutes ([more](handoff.md#release-v050-for-windows-and-linux)).
- **Windows,** under Wine: six fights, one in each arena, gave the same picture and the same sound as on Linux, bit for bit. That was the runner without a window. The player with its window drew one of them through Mesa's software Vulkan. Only at the edges of [the new display](picture.md#the-new-display) was it a shade different.
- **On a graphics card,** in a Windows PC: Maw against Kyle Katarn before the tower, in widescreen with the roster's textures, through Direct3D 12 at 4× and through Vulkan at 8×. It ran at 218 and 287 frames a second, where the game needs 60. The picture is the one from Linux. When the match begins, one frame takes a tenth of a second.

The December 29 pass did not include listening or gamepad checks. The [v0.6.0 handoff](handoff.md#release-v060-for-windows-and-linux) separates the subsequent audio checks and virtual-controller tests from hardware still to be tried.
