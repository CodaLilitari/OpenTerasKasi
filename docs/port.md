# The C port

The published v0.5.1 player uses native host services and translated game code. The source tree also has an experimental player that uses the C functions in [port/](../port/) and calls translated functions where needed. Both use your own US disc.

The [roster importer](roster.md) runs once when you build the optional pack. The mod runtime that loads its fighters, moves, projectiles, sounds and arenas is C. Custom fighters still use retail templates and parts of a match still depend on translated game logic.

## Build and play

In the source GUI (`python -B tools/gui.py`), select **C port preview (offline, with translated fallbacks)**. Choose your disc and optionally set **Roster Pack Folder**. Clear the checkbox to launch the reference. The v0.5.1 installers predate this switch.

For the command line, initialize the submodule at the revision recorded here. The build uses Python 3.10+, a C11 compiler and SDL3 for the window. Keep the CUE beside its tracks. Track 01 alone has the game files but no CD music. Use a private directory on a local drive outside any Git checkout.

```sh
export OTK_WORK=/path/to/private/build
export OTK_PORT_WORK=/path/to/private/comparisons
export OTK_JOBS=1
export EXE=/path/to/SLUS_005.62
export DISC=/path/to/disc.cue
export PACK=/path/to/roster
python3 -B tools/build_play.py --port --exe "$EXE" --disc "$DISC" --roster "$PACK" --run
```

On Windows set the variables using `$env:OTK_WORK = 'G:\Games\TK\build'` and so on in PowerShell. Use `python`, `$env:EXE`, `$env:DISC` and `$env:PACK` in the commands. Set `SDL3_DIR` to the unpacked SDL3 development folder if needed. Omit `--roster "$PACK"` for the standard game. Omit `--port` for the reference. The two outputs live under `OTK_WORK/port/build` and `OTK_WORK/build` so you can keep both.

## Listen to an import

To validate an installed pack without running a fight, use `python3 -B tools/check_roster_audio.py --roster "$PACK"`. It checks PCM samples, variant tables, compressed voice budgets and sound references from moves and projectiles. The original JK archives can stay offline after import.

To record a match with just the port's additional sounds, choose a new directory. The normal voices and CD streams keep advancing during the test. Solo changes only the sound sent to the output.

```sh
python3 -B tools/build_headless.py --port --exe "$EXE" --disc "$DISC"
python3 -B tools/check_roster_audio.py --roster "$PACK" \
    --binary "$OTK_WORK/port/build/motk-headless" --exe "$EXE" --disc "$DISC" \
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
python3 -B tools/motk_port.py runs --jobs 1 --sound
python3 -B tools/motk_port.py fights --jobs 1 --roster "$PACK" jerec bossk sariss boc
```

Setup checks the US executable against [disc-us.json](../data/disc-us.json) and the fighter overlays against [overlays-us.tsv](../data/overlays-us.tsv). The comparison runner uses its own blank card for the save case.

- **Coverage** counts functions and original instructions replaced, including fighter overlays. It tracks empty functions separately. The native device boundary is a different measure.
- **Check** compares individual calls against the translated reference and tries additional inputs. Distinguish a recorded failure from one that requires altering a fixed table or violating a resource limit. For example, uploads stop at the 16-entry page table at `8001858c` even when an artificial input claims 235 pages.
- **Runs** compares native calls, arguments, callbacks, display hashes and, with `--sound`, the sample count and SHA-256 of the recorded sound. Both sides use the same virtual clock. **Fights** repeats the comparison for a freshly loaded local mod pack. It also compares imported mixer events and verifies the frame count. Neither command updates release pins.
- **Pinned runs** use `tools/check_runs.py` at player timing. C and translated routines take different virtual time. Output at a fixed frame can drift even when equal-clock comparisons pass. Check these independently before changing defaults.

## Sources and boundaries

Game behavior comes from the local US executable (SHA-256 beginning `c30bc878`), the player's disc and recorded inputs. The declarations in `port/` identify US addresses. Library work follows the toolkit’s [clean-room rules](../psyq-recomp/AGENTS.md), using observable calls, memory changes and the public [PSX-SPX reference](https://psx-spx.consoledev.net/). Keep the executable, overlays, generated translations, recordings and analysis artifacts outside version control.

For example, `80051fd4` and `80052258` call the same roster sound helpers from both routes. The mixer keeps a cursor per bank entry and a one-frame pain gate per fighter. Use [the roster tests](../tests/test_roster_fight.py) and [the bank checker tests](../tests/test_check_roster_audio.py) to check those rules without retail files.
