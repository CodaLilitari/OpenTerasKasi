# The C port

**Native C** is the whole game, rewritten in C. A new installation begins with it. Clear the launcher's **Native C** box for **Classic**, which is translated from your disc. Both players read the same game files, memory cards and optional [roster](roster.md). The launcher can add Classic later from its local copy.

## What is native

| Player | How it is built | What plays |
| --- | --- | --- |
| Native C (`--native`) | A C compiler, project sources, headers and [overlay metadata](../data/overlays-us.tsv). No game input at build time. | Everything: movies, title, menus, selection, fights, results, card saves, credits and the optional roster. |
| Classic | Setup translates the US program and fighter overlays locally and links them to the native runtime. | The same. |
| Developer comparison (`--port` on source build tools) | The C code and translated functions in one binary, for comparing behavior. | Source tools only. The public launcher accepts `--port` as an alias for `--native`. |

[build_headless.py](../tools/build_headless.py) uses [psxport.py](../psyq-recomp/recomp/psxport.py) for the standalone build. It produces dispatch metadata and C glue from declarations. The address table keeps the game's callback pointers usable. There is no translated game body to fall back to. [Game startup](../src/motk_game.c) and [loading](../port/load.c) use the US executable and the 18 overlays for their data at run time. A complete US disc is still required. [front.c](../port/front.c) leads from one screen to the next.

The toolkit's `coverage` command counts **1,082 of 1,082** game functions in C, with 110,947 original instructions. Another 37 have nothing left to do: they were empty, or have become a part of others. The build lists **1,161 C functions** in total, including library and support entry points. These counts describe source coverage. They do not measure how many paths have been tested.

### The movies

`/MOVIE.STR` has eleven: the LucasArts logo, the intro and nine endings. [movie.c](../port/movie.c) plays them. LucasArts scrambled each frame with a key, which [the toolkit](https://github.com/CodaLilitari/psyq-recomp/blob/e24db12e3cce6edcecf0d478f9c2b15991420729/runtime/psyq_press.c) takes away while it unpacks the frame.

- **Start** on either pad skips a movie, as on a console. In Native C, the logo and the intro also stop at the four buttons for the right thumb. An ending does not, so that the last blows of the fight cannot skip it.
- **Without movies:** `--option movies=off`, or **Skip movies** on the launcher's **Picture** page. The game begins at the title and goes from the last fight to the credits. Online matches keep the movies, because both players have to see the same.
- **A fighter from Jedi Knight** has no ending. After Arcade the credits follow at once. That goes for both players.

The logo, the whole intro and all nine endings have been compared with the original on one clock. Every picture and every sample of the sound is the same. The endings were compared by playing them in the logo's place, from a private copy of the program.

The [roster importer](../tools/jk_roster/) runs in Python when you build a pack. The [runtime](../src/) that uses the fighters, weapons, moves, sounds, projectiles, arenas and textures is C. Imported fighters still use data from retail fighter templates. Online play requires two copies of the same engine and uses only the stock roster.

## Build and play

In `python -B tools/gui.py`, keep **Native C** checked and choose your disc. **Roster Pack Folder** is optional. Clear the checkbox to use Classic.

For the command line, initialize the submodule at the revision recorded here. The build uses Python 3.10+, a C11 compiler and SDL3 for the window. Keep the CUE beside its tracks. Track 01 alone has the game files but no CD music. Use a private directory on a local drive outside any Git checkout.

```sh
export OTK_WORK=/path/to/private/build
export OTK_PORT_WORK=/path/to/private/comparisons
export OTK_JOBS=1
export EXE=/path/to/SLUS_005.62
export DISC=/path/to/disc.cue
export PACK=/path/to/roster
python3 -B tools/build_headless.py --native --jobs 1
python3 -B tools/build_play.py --native --exe "$EXE" --disc "$DISC" --roster "$PACK" --run
```

On Windows set the variables using `$env:OTK_WORK = 'G:\Games\TK\build'` and so on in PowerShell. Use `python`, `$env:EXE`, `$env:DISC` and `$env:PACK` in the commands. Set `SDL3_DIR` to the unpacked SDL3 development folder if needed. Omit `--roster "$PACK"` for the standard game. Omit `--native` for Classic. The default build folder beside the checkout is `<checkout-name>-work/<os>`. Inside it or your chosen `OTK_WORK`, `native/build`, `build` and `port/build` hold the independent native, Classic and mixed players.

To verify the binaries set up by a release launcher, use the commands below from a matching source checkout. The second requires a Classic setup. They check frames and counters on the SDL players with dummy audio. For the headless runs, including the waveform hashes, replace `--installed` with `--exe "$EXE" --disc "$DISC"`.

```sh
python3 -B tools/check_runs.py --installed --native
python3 -B tools/check_runs.py --installed
```

## Local control

The [optional MCP adapter](windows-launcher.md#local-mcp-control) supports both players. With only Native C installed, choose `native` for frame 1, or `native-intro`, `native-title`, `native-select`, `native-fight` and `native-practice` for checkpoints. After building the extra fighters, `native-roster` replays the [Practice selection](../runs/roster-select.txt) to frame 2408. A full JKDF2 pack gives Jerec and Bossk. The choices depend on who is installed. The CPU session uses the roster without HD texture replacements, never opens a memory card and never builds Classic. [agent.json](../launcher/agent.json) lists the names.

## Listen to an import

To validate an installed pack without running a fight, use `python3 -B tools/check_roster_audio.py --roster "$PACK"`. It checks PCM samples, variant tables, compressed voice budgets and sound references from moves and projectiles. The original JK archives can stay offline after import.

To record a match with just the port's additional sounds, choose a new directory. The normal voices and CD streams keep advancing during the test. Solo changes only the sound sent to the output.

```sh
python3 -B tools/build_headless.py --native --jobs 1
python3 -B tools/check_roster_audio.py --roster "$PACK" \
    --binary "$OTK_WORK/native/build/motk-headless" --exe "$EXE" --disc "$DISC" \
    --replay jerec --replay bossk --solo --keep /path/to/private/listening
```

Add `.exe` on Windows. For the normal stereo mix leave off `--solo`. Use `--replay all` without `--keep` to check every installed fighter without writing a set of WAVs. `--keep` writes audio, a final frame, a run report and an event log for each fight. Keep those private files outside Git.

- [roster-powers.txt](../runs/roster-powers.txt) starts a Jerec fight. The harness fills the power meter at frames 1900 and 2080 to exercise both moves without a save or a modified fighter.
- [roster-weapon.txt](../runs/roster-weapon.txt) exercises an armed attack and a running strike. The opponent is Kyle or Jerec when available, another installed fighter for a partial pack, or a standard fighter in a one-character pack.
- A `roster-audio play` line means the sound reached the playback API. It records the frame, side, slot, take, rate, sample count, gains and returned handle. The checker requires a positive handle and nonzero gain on at least one channel, validates the take against the bank and tests for a voice and an effect when the fighter has both. A successful call does not guarantee that an effect stands out over the music. Listen to the mix as well.

## Compare the code

The [toolkit guide](../psyq-recomp/docs/port.md) describes the port kit. Run the comparison tools on Linux from the game checkout. Paths in the setup file belong to the OS where the tools run.

```sh
python3 -B tools/motk_port.py setup --us "$EXE" "$DISC"
python3 -B tools/motk_port.py coverage --files
python3 -B tools/motk_port.py capture --jobs 1
python3 -B tools/motk_port.py check --jobs 1 effect_make effect_tick sound_update
python3 -B tools/motk_port.py runs --jobs 1 --sound fmv-220 title-550 charselect-850 fight-2200 practice-dropkick-2162 save-prompts-1200 save-1300 records-1550
python3 -B tools/motk_port.py fights --jobs 1 --roster "$PACK" all
python3 -B tools/motk_port.py picks --roster "$PACK"
python3 -B tools/motk_port.py picks --roster "$PACK" --native
```

Setup checks the US executable against [disc-us.json](../data/disc-us.json) and the fighter overlays against [overlays-us.tsv](../data/overlays-us.tsv). The comparison runner uses its own blank card for the save case.

- **Coverage** counts functions and original instructions replaced, including fighter overlays. It tracks empty functions separately. The native device boundary is a different measure.
- **Check** compares individual calls against the translated reference and tries additional inputs. Distinguish a recorded failure from one that requires altering a fixed table or violating a resource limit. For example, uploads stop at the 16-entry page table at `8001858c` even when an artificial input claims 235 pages.
- **Runs** compares native calls, arguments, callbacks, display hashes and, with `--sound`, the sample count and SHA-256 of the recorded sound. Both sides use the same virtual clock. **Fights** repeats the comparison for a freshly loaded local mod pack. It also compares imported mixer events and verifies the frame count. Neither command updates release pins.
- **A run of the whole intro** (`movies-6900`) takes ten minutes, because the original waits in tight loops.
- **Picks** uses the real menus, undo and reselection, page changes and both controller ports. With the standard full pack, the Practice input reaches Jerec against Bossk. [Player one](../runs/roster-vs-p1.txt) and [player two](../runs/roster-vs-p2.txt) play Jerec against Maw, then return to selection. Use a complete roster in the standard order. The separate `--native` check runs the standalone headless binary built above.
- **Pinned runs** use `tools/check_runs.py` at player timing. C and translated routines take different virtual time. Output at a fixed frame can drift even when equal-clock comparisons pass. Check these independently before changing defaults.

## Sources and boundaries

Game behavior comes from the local US executable (SHA-256 beginning `c30bc878`), the player's disc and recorded inputs. The declarations in `port/` identify US addresses. Library work follows the toolkit’s [clean-room rules](../psyq-recomp/AGENTS.md), using observable calls, memory changes and the public [PSX-SPX reference](https://psx-spx.consoledev.net/). Keep the executable, overlays, generated translations, recordings and analysis artifacts outside version control.

For example, `80051fd4` and `80052258` call the same roster sound helpers from both routes. The mixer keeps a cursor per bank entry and a one-frame pain gate per fighter. Use [the roster tests](../tests/test_roster_fight.py) and [the bank checker tests](../tests/test_check_roster_audio.py) to check those rules without retail files.
