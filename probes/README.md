# Library calls, compared with the originals

The scripts here list calls to PSY-Q library functions. The toolkit's [`compare_calls.py`](https://github.com/CodaLilitari/psyq-recomp#check-a-replacement-against-the-original) makes them twice, once to the library code in your copy of the game and once to the native functions that replace it, and prints every difference in what they answer, write, draw or play. Give it the names first, then the calls:

```sh
python -B psyq-recomp/tools/compare_calls.py --exe ../psx-work/motk/extracted/SLUS_005.62 --config config/slus_00562.json --src src --partial --script probes/us.txt --script probes/more.txt
```

It builds both sides from your disc's files, so keep `build/compare-calls` private.

| Script | What it calls |
| --- | --- |
| `us.txt` | Nothing. It names the library functions in `SLUS_005.62`. |
| `more.txt` | `ResetRCnt` and `GetRCnt`, and what `SpuGetKeyStatus` answers while a voice starts, sounds and dies away |
| `stop.txt` | `StopCallback`, and the other callback functions while it holds |
| `disc.txt` | `CdRead`, where it starts and how it ends. Needs `--disc` with your Track 01 BIN. |
| `stream.txt` | The movie functions, on the first frames of the LucasArts logo. Needs `--disc` too. |

For the rest, use [OpenMKSF's scripts](https://github.com/CodaLilitari/OpenMKSF/tree/main/probes): `libetc.txt`, `libgpu.txt`, `libpress.txt`, `libspu.txt` and `libcd.txt`. `--partial` leaves out what this game has no name for. `libcd.txt` looks for a file on the disc: write `\FILE.WFF;1` in a copy of it.

The toolkit's [`compare_streams.py`](https://github.com/CodaLilitari/psyq-recomp#check-a-replacement-against-the-original) makes up movies and plays them to both sides. It needs no disc:

```sh
python -B psyq-recomp/tools/compare_streams.py --exe ../psx-work/motk/extracted/SLUS_005.62 --config config/slus_00562.json --src src --script probes/us.txt
```

## Known differences

On 21 December 2026 `libpress.txt`, `libcd.txt`, `more.txt`, `stop.txt` and `disc.txt` matched, and on 22 December `stream.txt` and 5,000 made-up movies. The other three show:

- **`libetc.txt`**: after `ResetCallback`, root counter 1's mode is 107h in the original and 100h in ours. This version of the library has the counter wait for the first vertical blank. Our timers do not model that wait, so the counts agree.
- **`libgpu.txt`**: `ResetGraph` answers 3 instead of 1 in this version, and the game ignores the answer. The original sets the same horizontal range for every width (608 to 3168). Ours sets the one that belongs to the width, and the player window does not use it. `ResetGraph(5)` also sends a drawing environment in ours; the game only calls `ResetGraph(0)`, once.
- **`libspu.txt`**: `SpuSetTransferStartAddr` answers the address divided by 8 in this version, and the game ignores the answer. Pitch from notes and one sustain mode also differ. In all the fights we logged, the game uses neither.
