# Disc notes: US, SLUS-00562

For [one-time Windows setup](windows-launcher.md#first-run), extract any compressed disc archive first. Select the CUE and keep all 17 tracks with it. The launcher accepts split BINs or a combined BIN with the correct indexes. Tracks 02–17 supply the music.

The following data was read from Andrei's copy of the US disc on 17 December 2026 with `psyq-recomp/tools/psxdisc.py` and `psyq-recomp/tools/psxscan.py`. Figures from `psxscan` are heuristic counts; they will move as analysis improves.

## The image

- 17 tracks in a multi-track CUE/BIN layout:
  - **Track 01 (data):** `MODE2/2352`, 45,921 sectors (108,006,192 bytes). CRC32 `8159551a`, MD5 `8df14d97706048c2b795942783e4cbb2`, SHA-1 `b9534175f589690586962f928a9198bfdb7cbb37`, SHA-256 `8442b57bcf9d586b8f97d789e688576bd571b5b793572d15f333edbfc09cc514` ([data/disc-us.json](../data/disc-us.json)).
  - **Tracks 02–17 (CD-DA audio):** 16 Red Book audio tracks (`AUDIO`, 2,352 bytes/sector) carrying the soundtrack. Individual track sector counts, CRC32 and SHA-256 hashes are recorded in [data/disc-us.json](../data/disc-us.json) and verified by `tools/motk_disc.py check --audio`.
- Primary volume descriptor: system `PLAYSTATION`, volume ID `SLUS_00562`, publisher `LUCASARTS`, 196,299 blocks, created `1997101311394000` (13 October 1997).
- Sector 4 carries the licence text `Licensed by Sony Computer Entertainment Amer ica`.
- `SYSTEM.CNF`: `BOOT = cdrom:\SLUS_005.62;1`, `TCB = 4`, `EVENT = 10`, `STACK = 801fff00`.

## Files

Four files, all in the root directory ([data/disc-files-us.tsv](../data/disc-files-us.tsv) has sectors, XA attributes and hashes):

| File | First sector | Bytes | What it is |
| --- | ---: | ---: | --- |
| `/FILE.WFF` | 23 | 32,729,088 | LucasArts packed asset archive (Form 1; starts directly with SPU-ADPCM data) |
| `/MOVIE.STR` | 16,004 | 60,321,792 | concatenated STR movies (`xa_attributes 0x3d55`, 3,450 Form 2 XA audio sectors) |
| `/SLUS_005.62` | 45,458 | 638,976 | the executable (dated 20 October 1997) |
| `/SYSTEM.CNF` | 45,770 | 70 | boot configuration |

## The executable

- `SLUS_005.62`, SHA-256 `c30bc87811411a89ac3e7f48126706c460b426280214571279331a51c363f5a5`. One segment loaded at `0x80010000..0x800AB800` (636,928 bytes; header size matches the file). Entry point `0x80065A44`, `gp0 = 0`, header stack `0x801FFFF0` (`SYSTEM.CNF` sets `0x801FFF00`).
- **Code and data.** Following control flow reaches 353,836 bytes of code across 1,095 function starts (including 24 overlay-called roots in `config/slus_00562.json`), 44 switch tables, 59 BIOS stubs, and 0 load delay hazards. Code ends around `0x800760BC`; tables and strings fill the remainder up to `0x800AB800`.
- **18 fighter code overlays.** All 52 `.plr` fighter packages inside `/FILE.WFF` are `0x8B000` bytes (`569,344` bytes) and carry an embedded MIPS-I fighter-controller overlay starting at `+0x34800` (5.4–10.7 KB each). Player 1 (`Slot A`, non-`b` `.plr`) loads at `0x8011C800` (code at `0x80151000+`); Player 2 (`Slot B`, `*b.plr`) loads at `0x80173000` (code at `0x801A7800+`). Costume variants share byte-identical code overlays, giving **18 unique overlays** (9 fighters × 2 slots), catalogued with exact `FILE.WFF` offsets, SHA-256 digests, load addresses, and entry PCs in [data/overlays-us.tsv](../data/overlays-us.tsv). Entry-point tables sit in `SLUS_005.62` at `0x8008D4C0` (Slot A) and `0x8008D508` (Slot B), dispatched via `jalr ra, s4` at `0x8002A4CC`. The 9 `.arn` arena packages load at `0x800DA000` (`0x39800` bytes) and contain no MIPS code.
- **Where the libraries start.** `0x80065A44` (the entry point) is the library boundary:
  - 717 game functions below `0x80065A44`, **0 game functions touching I/O registers**.
  - 354 library functions at or above `0x80065A44`, 174 of them called from game code ([data/library-boundary-us.tsv](../data/library-boundary-us.tsv)).
  - All 64 I/O-touching functions span `0x80065D58..0x8007124C` (424 access sites across 107 I/O-address data words): scratchpad 120 in 12 functions, DMA 82 in 26, SPU 62 in 13, CD-ROM 62 in 13, GPU 48 in 15, IRQ 18 in 7, memory control 15 in 6, MDEC 10 in 4, timers 7 in 5.
  - All 59 BIOS stubs span `0x8006C6E4..0x80075E30` (`A: 25`, `B: 33`, `C: 1`).
- **Library versions.** Three RCS strings sit in the binary:
  - `$Id: bios.c,v 1.80 1996/09/11 07:02:15 ayako Exp $` (libcd)
  - `$Id: intr.c,v 1.73 1995/11/10 05:29:40 suzu Exp $` (libetc)
  - `$Id: sys.c,v 1.126 1996/09/13 06:29:54 noda Exp $` (libgpu)
- **Libraries by behaviour** ([data/libraries-us.tsv](../data/libraries-us.tsv)): `libspu` (`0x80065D58..0x80066DAC`), `libsnd` (`0x800665D4..0x8006665C`), `libcd` (`0x80067E9C..0x8006B480`), `libpress` (`0x8006B63C..0x8006C0F4` — MDEC is linked directly into the main executable), `libapi` / `libetc` / BIOS pad (`0x8006C98C..0x8006D234`), `libgpu` (`0x8006E4F0..0x8007124C`), and `libgte` (`0x80072C6C..0x80073C0C`).
- **The GTE.** 465 GTE instructions in 38 functions, 289 of them inline in 14 game functions (`MVMVA: 21`, `RTPT: 11`, `RTPS: 7`, `NCLIP: 2`, `NCCT: 1`, `SQR: 1`, `GPF: 1`).
- **Save and development strings.** Memory card save paths sit at `0x8001BB08` (`bu10:BASLUS-00562MASTERS`) and `0x8001BB24` (`bu00:BASLUS-00562MASTERS`). Development PC paths at `0x80019CC8..0x80019F84` show the internal working title `c:\theduel\work\...`.

## FILE.WFF and MOVIE.STR table

`FILE.WFF` begins directly with SPU-ADPCM blocks (16-byte blocks with shift/filter headers such as `0x28 0x04`, `0x19 0x00`), not a file header. Its directory sits inside `SLUS_005.62` at `0x8008F188..0x8008F8D8`: 78 fixed 24-byte records (`{uint8 min, sec, frame, pad; uint32 size; char name[16];}`), terminated by `0xFFFF` at index 78:

- 52 `.plr` (fighter models/animations/textures + embedded MIPS code overlay at `+0x34800`, 569,344 bytes each)
- 11 `.str` (movies packed inside `/MOVIE.STR`: `lucasart.str`, `intro.str`, and nine character endings `hanend.str` through `darthend.str`)
- 9 `.arn` (arenas: `bespin.arn`, `hoth.arn`, `dagobah.arn`, `carbon.arn`, `endor.arn`, `rancor.arn`, etc.; 235,520 bytes each, data-only)
- 3 `.tim` (`effects.tim`, `effects2.tim`, `effects3.tim`)
- 2 `.spr` (`front.spr`, `front1.spr`)
- 1 `.wsf` (`resident.wsf`, 252,144 bytes at `00:00:00` — resident sound bank)

Note that music playback uses the 16 Red Book CD-DA audio tracks (Tracks 02–17), whereas FMV audio inside `/MOVIE.STR` uses XA-ADPCM Form 2 sectors.
