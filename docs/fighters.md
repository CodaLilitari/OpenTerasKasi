# How the game keeps a fighter's moves

What a fighter can do is in one file of the disc's `FILE.WFF`, `<two letters>.plr`: his program, tables of moves, commands and buttons, and one animation library. The importer of the [optional roster](roster.md) reads these tables from the player's own disc, changes them and writes new ones ([moves.py](../tools/jk_roster/moves.py), [anim.py](../tools/jk_roster/anim.py)). This page says what was found out for it. Addresses are those of the US `SLUS_005.62`. Everything here was read from the program or watched in the running game; what is a guess says so.

## Where things are

| Address | What |
| --- | --- |
| `0x8011C800`, `0x80173000` | the two fighters' files, as loaded for player 1 and 2 |
| `+0x1A000`, `+0x30800`, `+0x3C800` | in such a file: model, shadow, animation library |
| `0x800802A0` + `0x2A0` a side | a player's record |
| `0x8008A200` + 128 a side | a pointer to the node of each joint; `+0x34` of a node is its place in the world, `+0x8C` its marks |
| `0x800AC274` + 24 a side | life, `4096` when full. A point of damage takes 16, so a fighter has 256 |
| `0x800AC278` + 24 a side | power, `4096` when full |
| `0x800AAE04` | the match's clock, 512 a frame. The game counts 30 frames a second |

Where each fighter's tables begin is in `TABLES` of [moves.py](../tools/jk_roster/moves.py). `f_8002A36C` sets a player's record up and calls the fighter's own routine, which registers them there: `+0x130` how many moves, `+0x134` moves, `+0x138` commands, `+0x13C` the moves of the stance, `+0x140` buttons, `+0x1D0` and `+0x1D4` what the computer plays.

## A move

76 bytes. The [head of moves.py](../tools/jk_roster/moves.py) lists the fields. The first 79 moves mean the same in every fighter: standing, steps, blocks, being hit, falling, getting up, the salute.

- **Damage** `+0x05`, **the victim's reaction** `+0x16` (one of those 79, or -1 for what his stance and the damage make of it) and **the level** `+0x1A` go to the victim with the hit (`f_8002D8A4`).
- **`+0x0E`: for how many frames nothing touches him afterwards,** mostly 6. A blow that strikes for longer lands twice.
- **`+0x28`: how many frames before its end another move may follow.** A blow that the player presses then starts at once and cuts the rest off.
- **A routine** `+0x10` runs every frame of the move until it answers 1. Weapons, throws and powers are such routines.

`f_80029014` starts a button's move and `f_80028EEC` a command's, or puts it behind the running one. The queue is `f_800275A8`'s. It has 32 places, and it refuses the animation that already waits last, so no move can follow itself.

## Commands and buttons

- **A single button** is looked up in tables, one for each stance: a row for the direction that is held, a byte for each button.
- **A command** is a string of keys, `VX>D`, with a time between the last two and flags. The player's keys are a string too, at `+0x38` of his record. `f_80036A1C` adds to it every frame and empties it when the last key is more than 12 frames old. `f_80036D58` compares the whole of it with every command's.
- **The keys:** `A` ✕, `B` ○, `C` □, `D` △, `>` towards the opponent, `<` away, `V` down, `X` and `Z` down and towards or away, `+` together with, `.` a move has begun, `T` out of time, too early or too late.
- **The flags** say whether the move waits behind the running one (`0x20000`) or starts at once, and whether the weapon has to be in hand (`0x100000`) or, without that flag, put away. With `0x1000000` a certain move has to be in its first seven frames; its number is at `+0x38`.
- **The list has to be sorted** by length and then as `strcmp` does, or the game stops.

## What the computer plays

Lists of moves with a chance of up to 127, the distance at which each is worth it, and whether the weapon has to be out. It draws the weapon when it picks a list that needs it and puts it away for one that does not. How it moves about depends on two distances of the player's record, `+0x198` and `+0x19A`. It gets out of the way of shots by how near the nearest one is and how straight it comes, `+0x104` and `+0x108`.

## Animations

The [head of anim.py](../tools/jk_roster/anim.py) has the format of a library and how its angles are packed. Beyond that:

- **The hips' place** in a frame is sideways, ahead, up, off their rest. For Luke and Chewbacca the game makes the height a fifth larger.
- **A joint turns** by z, then y, then x, 4096 a full turn.
- **Marks on a joint** start and end things: 1 hidden, 2 it strikes, 4 it leaves a trail, 8 "now" for the move's routine.
- **Heights in the world** are half as long as the same length on the ground.
- **At most 32 joints a side** are registered (`f_800406E0`), hidden weapons included.

## Who is hit

`f_80041F50` asks every frame whether the attacker's marked joints touch the opponent: first the weapon's, `0x11` to `0x14`, if it is in hand, then the body's, `0` to `0x10`. One mark on the weapon is enough for all four of its joints. For shots `f_80041338` goes through twenty of the victim's joints in a fixed order. **The first that the shot touches decides:** if it is one that his stance does not leave open (`+0xF4` of his record, a bit for each joint), the shot goes on. So a gun or a blade held in front of the chest catches some of them.
