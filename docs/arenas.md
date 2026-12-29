# How the game keeps an arena

An arena is one file of the disc's `FILE.WFF`, `<name>.arn`, and an entry in a table of the program. The [optional roster](roster.md) has six more, built from Jedi Knight's textures and props by [arena.py](../tools/jk_roster/arena.py) and [arenas.py](../tools/jk_roster/arenas.py). This page says what was found out for them. Addresses are those of the US `SLUS_005.62`. Everything here was read from the program or watched in the running game; what is a guess says so.

## The file

`0x39800` bytes, loaded to `0x800DA000`:

| Offset | Size | What |
| --- | --- | --- |
| `+0x00000` | `0x0DC00` | sounds: steps, falls and what is heard around the ring |
| `+0x0E000` | `0x11000` | the backdrop: where its three parts are, 256 colors, one page of 256 × 256 texels in 8 bits, a map |
| `+0x1F000` | `0x16800` | the model, in the fighters' format: 32 palettes of 16 colors, two pages in 4 bits, a tree of parts |
| `+0x35800` | `0x04000` | the model's movements, a library as a fighter's |

**The map** is 64 × 16 tiles of 16 × 16 texels, one `u16` each. The low byte is the tile on the page. Where it is 0 nothing is drawn. The map goes once around the arena, two screens wide. The screen begins 30 lines below its upper edge, and it does not move up or down.

**The model's root** has the number `0x1000`. Parts with the number 0 hang on it and share its place, so many of them cost little. A part has up to 66 corners, for the scratchpad's sake, and one page and one palette. The byte behind the page's number is how it mixes with what is behind it: 0 not at all, otherwise one more than the console's mode.

## The table

At `0x8008E330`, 408 bytes for each of the nine:

| Offset | What |
| --- | --- |
| `+0x000`, `+0x050`, `+0x0A0` | the name, and the paths of the model and its movements when the game was made. The file's name is the second one's, with `.arn` |
| `+0x110` | a gradient behind everything: its first and its last line, then four corners' colors from `+0x114` |
| `+0x124` | four more colors, for a gradient over the whole height |
| `+0x134` | the color where nothing is drawn |
| `+0x13C` | the arena's even light |
| `+0x140` | the backdrop's, 128 for the colors as they are |
| `+0x144` | how strong three lights are in red, green and blue, 3 × 3 `s16`. The third shines on the arena only |
| `+0x164` | the three lights' directions |
| `+0x194` | flags: `0x08` and `0x10` the two gradients, `0x40` a backdrop. Of the others little is known |

**The rings** are at `0x8008ADF0`, 8 bytes each: `s16` half the width, `s16` 0 for a square one and 1 for a round one, `s32` how far a fighter falls beside it. At one side of Bespin's ring and of the Death Star's there is a ledge at a height of its own (`f_80042C58`).

## Lengths and the camera

670 units are a metre on the ground. Upwards it is 838 in the model, because `f_8002576C` halves the heights when it draws, and 419 in the world, where the fighters fall. Most rings are 25 metres wide.

The lens is 512 dots on a screen of 512 × 240. The camera is 2.3 to 4.9 metres high, 9 to 20 metres from the nearer fighter, and always looks 3 degrees down. It turns with the fighters, so an arena is seen from every side, and also from behind the things that stand around it. It sees little above 15 metres, and the ground from about 5.5 metres on.

## Drawing

`f_80017BDC` draws the faces. A few of its rules decide what an arena can look like:

- **A four is two threes,** its corners in the order of a Z. If the first three look away or have no size on the screen, all of it is left out.
- **What is nearer is drawn later,** by the farthest corner of each face, in 2,048 steps of 16 units. All that is more than 49 metres away shares the last one. Of two in the same step the one that comes later in the model is drawn first.
- **The console leaves out a piece** of more than 1,023 dots in width. So the ground near the camera has to be in pieces of about 3 metres.
- **Where two surfaces meet** and one has a corner in the middle of the other's edge, single dots stay open along it.

All that the game makes of an arena, two packets for each face and the backdrop's tiles among it, lies in 124,928 bytes, the third of four pools whose sizes are at `0x80076060`. The throne room leaves 1,688 of them free.

## Every frame

`f_80043F50` is called once a frame of a match, 30 times a second. It has a case for each arena: Dagobah's mist, Hoth's snow, the fires on the posts of the Rancor's cave, their sounds. `f_80039B20` starts an effect at a place: `0x80082FE8` is a flame, `0x80083058` its glow, `0x800833A0` the mist.

While two lightsabers clash, the game hides the arena for a moment and flashes. It does so in all of them.

## Choosing one

- **The number** is at `0x800AC299`, the mode at `0x800AC298`: 1 versus, 4 practice, 7 the demo.
- **In the character select** `f_80057F9C` lets **L2** and **R2** change it in those two modes, if `0x800BEF60`, an option that has to be won, is set. `f_80058B54` writes the name. In the other modes `f_800560C0` picks one at random.
- **`f_80053D7C` asks the disc for the file,** and `f_80053E78` loads the match, with the number in `a2`. For the first match the character select has asked already. For the next one of an arcade game the loading begins first, and asks for the file while it whirls the last picture away. By then it has the number in a register, and it uses that one for the table.
- **`f_80051FD4` with 1 and `0x800DA000`** takes the file's sounds. That is the moment when the file is whole and nothing of it has been used.

## The roster's arenas

[roster_arenas.c](../src/roster_arenas.c) lets the game load one of its nine, and at that moment puts the backdrop, the model and the movements of another in its place, with its colors, lights and ring. All nine entries are put back before the next match. A step sounds as in the game's arena whose place it takes. Bespin, the Death Star and the throne room have one recording for it, the Carbon Chamber and Endor another, Hoth, the Rancor's cave and the Tusken's desert a third, Dagobah its own. What each sounds like is a guess from the places; nobody has listened yet.

**Scenery has an order of its own.** By its farthest corner, a piece of a cliff 11 metres wide can count as nearer than the pillar in front of it, and then it covers the pillar. So what nobody can get behind carries a mark of ours in the file, `0x8000` in the flags of its faces: walls, cliffs, the ground outside the ring. `motk_arenas_faces` moves its corners into the last step just before the game sorts them. There the order in the model decides, and that is `scenery` in [arenas.py](../tools/jk_roster/arenas.py), what is farthest first. The ring, and what stands free around it, the game sorts as ever.

An arena's file, `OARN` version 1, is described at the head of [roster_arenas.c](../src/roster_arenas.c), the way one is built at the heads of [arena.py](../tools/jk_roster/arena.py) and [arenas.py](../tools/jk_roster/arenas.py). To add one, write a function that puts its faces up and an entry in `ARENAS`.
