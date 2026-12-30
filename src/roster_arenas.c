/* OpenTerasKasi: arenas from Jedi Knight's places.
 *
 * The importer builds them from the player's own files (tools/jk_roster/arena.py and arenas.py). One of them takes
 * the place of one of the game's nine for a match: the game loads that one's file from the disc, with its sounds,
 * and just before it is used the backdrop, the model and the model's movement in it are exchanged. The arena's entry
 * in the game's table (colors and lights) and the ring's size are exchanged with them, and put back before the next.
 *
 * <roster>/arenas.tsv lists them: the files' name and the arena's, one a line.
 * <roster>/arenas/<file>.bin is "OARN" version 1, all little-endian:
 *
 *   +0x00 u32 magic, u32 version, u32 size of the file, u32 which of the game's arenas it takes the place of
 *   +0x10 s16 the ring's size in units, s16 0 square 1 round, s32 how far below it a fighter falls
 *   +0x18 u16 how many sounds go round and round, u16 how many come now and then, u16 every how many frames, u16 fires
 *   +0x20 the name, 32 bytes
 *   +0x40 the table's entry from +0x110 to +0x198, 136 bytes
 *   +0xD0 the fires, 16 bytes each: u32 kind, s32 x, y, z in units
 *   +0x200 backdrop 0x11000 bytes, model 0x16800, movement 0x4000
 *
 * <roster>/arenas/<file>.snd has the sounds, in the form that roster_sounds.c describes. Every arena of the game's has
 * a routine for its weather, its fires and its sounds. While one of these is on, that routine rests, and what the
 * file asks for happens here, with the game's own flames and mist.
 */
#include "roster_arenas.h"
#include "../port/roster_api.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "guest.h"
#include "roster_sounds.h"

enum {
    ADDR_ARENA       = 0x800AC299u,     /* s8 */
    ADDR_GAME_MODE   = 0x800AC298u,     /* s8: 1 versus, 4 practice; there an arena can be chosen */
    ADDR_CHOICE      = 0x800BEF60u,     /* u8: the options' "level select" */
    ADDR_TABLE       = 0x8008E330u,     /* the game's nine, 408 bytes each, the name first */
    TABLE_STRIDE     = 408u,
    TABLE_LOOKS      = 0x110u,
    LOOKS_BYTES      = 0x88u,
    ADDR_RINGS       = 0x8008ADF0u,
    RING_BYTES       = 8u,
    ADDR_BACKDROP    = 0x800E8000u,     /* in the arena's file, which is loaded to 0x800DA000 */
    ADDR_MODEL       = 0x800F9000u,
    ADDR_MOVES       = 0x8010F800u,
    FN_EFFECT        = 0x80039B20u,     /* a0 what, a1 how many pictures, a2 where: s32 x, y, z, a3 0 or 1 for mirrored */
    EFFECT_FLAME     = 0x80082FE8u,     /* the Rancor's cave has these on its four posts */
    EFFECT_GLOW      = 0x80083058u,
    EFFECT_MIST      = 0x800833A0u,     /* Dagobah's */
    SCRATCH_PLACE    = 0x800D1600u,     /* 12 bytes; roster.c says why this memory is free */
    ADDR_DEPTHS      = 0x1F800108u,     /* how far away the corners of the part are that is being drawn */
    ADDR_FIRST_STEP  = 0x1F80031Cu,     /* what the game adds to a face's step in the drawing order */
    PART_CORNERS     = 66u,

    THE_GAMES        = 9u,
    MAX_ARENAS       = 32u,
    NAME_BYTES       = 32u,
    FILE_MAGIC       = 0x4E52414Fu,     /* "OARN" */
    FILE_VERSION     = 1u,
    SCENERY          = 0x8000u,         /* a flag of our own for a list of faces, see motk_arenas_faces */
    HEADER_BYTES     = 0x200u,
    MAX_FIRES        = 16u,
    BACKDROP_BYTES   = 0x11000u,
    MODEL_BYTES      = 0x16800u,
    MOVES_BYTES      = 0x4000u,
    FILE_BYTES       = HEADER_BYTES + BACKDROP_BYTES + MODEL_BYTES + MOVES_BYTES,
    PATH_BYTES       = 1200u,
};

typedef struct arena {
    char id[NAME_BYTES], name[NAME_BYTES];
    uint32_t place;                     /* the one of the game's whose place it takes */
} arena;

static struct {
    char dir[PATH_BYTES - 128u];
    arena list[MAX_ARENAS];
    uint32_t count;
    uint32_t chosen;                    /* 0 to 8 the game's, then these */
    uint32_t luck, last;                /* for a choice at random; which of ours was the last one */
    uint8_t had_choice, was;
    char had_name[NAME_BYTES];
    int fresh, open;                    /* a new character select; one where an arena can be chosen */
    uint8_t *file;
    int asked, loading;                 /* the next match: its arena is decided, it is being loaded */
    int on;                             /* `file` has the arena of the running match */
    uint32_t clock, dice;
    uint8_t looks[THE_GAMES][LOOKS_BYTES], rings[THE_GAMES][RING_BYTES];        /* as the game has them */
} my;

static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static uint32_t le16(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8; }

static uint32_t roll(uint32_t *luck, uint32_t sides) {  /* our own, so that the game's dice fall as ever */
    *luck ^= *luck << 13;
    *luck ^= *luck >> 17;
    *luck ^= *luck << 5;
    return *luck % sides;
}

static uint32_t entry(uint32_t place) { return ADDR_TABLE + TABLE_STRIDE * place; }
static uint32_t ring(uint32_t place) { return ADDR_RINGS + RING_BYTES * place; }

/* ---- the files ----------------------------------------------------------------------------------------- */

/* A part of the model and what hangs on it: 24 bytes, corners in threes of 20 bytes, their normals, lists of faces.
 * Answers where it ends, 0 if anything points outside. The game itself checks nothing. */
static uint32_t part_ends(const uint8_t *m, uint32_t at, uint32_t size, uint32_t pages, uint32_t palettes, int depth, uint32_t *parts) {
    if (depth > 8 || at > size - 24u || ++*parts > 120u) return 0;
    uint32_t children = le32(m + at + 12u), page = m[at + 16u], palette = (uint32_t)m[at + 18u] | (uint32_t)m[at + 19u] << 8;
    uint32_t mixing = m[at + 17u], corners = le32(m + at + 20u);
    at += 24u;
    if (children > 120u || corners > PART_CORNERS || corners % 3u || page >= pages || mixing > 4u || palette >= palettes) return 0;
    uint32_t body = corners / 3u * 20u + corners * 4u + 4u;
    if (body > size - at) return 0;
    uint32_t groups = le32(m + at + body - 4u);
    at += body;
    if (groups > 32u) return 0;
    for (uint32_t g = 0; g < groups; g++) {
        if (at > size - 8u) return 0;
        uint32_t flags = le32(m + at), listed = (uint32_t)m[at + 6u] | (uint32_t)m[at + 7u] << 8;
        uint32_t faces = (uint32_t)m[at + 4u] | (uint32_t)m[at + 5u] << 8, each = flags & 0x400u ? 4u : 3u;
        at += 8u;
        if ((flags & ~(0x6F00u | SCENERY)) || !(flags & 0x800u) || !(flags & 0x100u) || listed != faces * each || listed * 4u > size - at) return 0;
        for (uint32_t k = 0; k < listed; k++, at += 4u)
            if (((uint32_t)m[at] | (uint32_t)m[at + 1u] << 8) >= corners) return 0;
    }
    for (uint32_t k = 0; k < children; k++)
        if (!(at = part_ends(m, at, size, pages, palettes, depth + 1, parts))) return 0;
    return at;
}

static int model_is_whole(const uint8_t *m, uint32_t size) {
    uint32_t palettes = le32(m), pages = le32(m + 4u), tree = le32(m + 8u), parts = 0;
    if (palettes != 12u || pages != 12u + 4u + 32u * 32u || tree != pages + 4u + 2u * 0x8000u || tree > size - 64u) return 0;
    if (le32(m + palettes) != 2u || le32(m + pages) != 2u) return 0;
    if (le32(m + tree + 16u) != 0x1000u) return 0;
    return part_ends(m, tree + 16u, size, 2u, 32u, 0, &parts) != 0;
}

/* 256 colors, one page of 8 bits, a map of 64 by 16 tiles from it: the only size that motk_panorama knows. */
static int backdrop_is_whole(const uint8_t *b) {
    if (le32(b) != 0xCu || le32(b + 4u) != 0x210u || le32(b + 8u) != 0x10214u) return 0;
    if (le32(b + 0xCu) != 1u || le32(b + 0x210u) != 0x10001u || le32(b + 0x10214u) != 0x10400001u) return 0;
    for (uint32_t i = 0; i < 64u * 16u; i++)
        if (le16(b + 0x10218u + 2u * i) & 0xFF00u) return 0;    /* a tile of the page, nothing else */
    return 1;
}

static int read_arena(const arena *a, uint8_t *into) {
    char path[PATH_BYTES];
    int n = snprintf(path, sizeof path, "%s/arenas/%s.bin", my.dir, a->id);
    if (n < 0 || (size_t)n >= sizeof path) return 0;
    FILE *fp = fopen(path, "rb");
    if (!fp) return 0;
    int good = fread(into, 1, FILE_BYTES, fp) == FILE_BYTES && fgetc(fp) == EOF;
    fclose(fp);
    return good && le32(into) == FILE_MAGIC && le32(into + 4) == FILE_VERSION && le32(into + 8) == FILE_BYTES &&
           le32(into + 12) < THE_GAMES && le16(into + 0x1E) <= MAX_FIRES &&
           (!(le32(into + 0x40 + LOOKS_BYTES - 4u) & 0x40u) || backdrop_is_whole(into + HEADER_BYTES)) &&
           model_is_whole(into + HEADER_BYTES + BACKDROP_BYTES, MODEL_BYTES);
}

/* Letters, digits, `_` and `-`: a name in the list cannot lead out of the folder. */
static int plain(const char *id) {
    size_t n = strspn(id, "abcdefghijklmnopqrstuvwxyz0123456789_-");
    return n && !id[n];
}

void motk_arenas_load(const char *roster_dir) {
    memset(&my, 0, sizeof my);
    my.luck = 88172645u;
    my.last = MAX_ARENAS;
    int n = snprintf(my.dir, sizeof my.dir, "%s", roster_dir);
    if (n < 0 || (size_t)n >= sizeof my.dir || !(my.file = malloc(FILE_BYTES))) return;
    for (uint32_t i = 0; i < THE_GAMES; i++) {
        psx_guest_read(entry(i) + TABLE_LOOKS, my.looks[i], LOOKS_BYTES);
        psx_guest_read(ring(i), my.rings[i], RING_BYTES);
    }
    char path[PATH_BYTES], line[160];
    snprintf(path, sizeof path, "%s/arenas.tsv", my.dir);
    FILE *fp = fopen(path, "r");
    if (!fp) return;
    while (my.count < MAX_ARENAS && fgets(line, sizeof line, fp)) {
        line[strcspn(line, "\r\n")] = '\0';
        char *tab = strchr(line, '\t');
        if (line[0] == '#' || !tab) continue;
        *tab++ = '\0';
        arena *a = &my.list[my.count];
        tab[strcspn(tab, "\t")] = '\0';
        if (!plain(line) || strlen(line) >= sizeof a->id || !*tab || strlen(tab) >= sizeof a->name) continue;
        memcpy(a->id, line, strlen(line) + 1u);
        memcpy(a->name, tab, strlen(tab) + 1u);
        for (char *c = a->name; *c; c++)                /* the game's letters; % would start a color or a value */
            if ((unsigned char)*c < 32u || (unsigned char)*c > 126u || *c == '%') *c = ' ';
        if (!read_arena(a, my.file)) {
            fprintf(stderr, "roster: arenas/%s.bin is not an arena that this version can use\n", a->id);
            continue;
        }
        a->place = le32(my.file + 12);
        my.count++;
    }
    fclose(fp);
}

/* ---- the character select ------------------------------------------------------------------------------- */

static int may_choose(void) {
    int8_t mode = (int8_t)guest_u8(ADDR_GAME_MODE);
    return my.count && (mode == 1 || mode == 4);
}

static void set_arena(uint32_t number) {
    my.chosen = number;
    put_u8(ADDR_ARENA, (uint8_t)(number < THE_GAMES ? number : my.list[number - THE_GAMES].place));
}

static uint32_t one_of_ours(void) {                     /* not the same twice in a row */
    uint32_t k = roll(&my.luck, my.count);
    if (k == my.last) k = (k + 1u) % my.count;
    my.last = k;
    return THE_GAMES + k;
}

/* The game's option opens the choice, changes what its banner says and shows the arena's name. */
void motk_arenas_select_begins(int fresh) {
    if (fresh) my.fresh = 1;
    if (!(my.open = may_choose())) return;
    my.had_choice = guest_u8(ADDR_CHOICE);
    put_u8(ADDR_CHOICE, 1);
}

void motk_arenas_select_ends(void) {
    if (my.open) put_u8(ADDR_CHOICE, my.had_choice);
    my.open = 0;
}

void motk_arenas_before_buttons(void) {
    if (!my.count) return;
    uint32_t any = roll(&my.luck, THE_GAMES + my.count);        /* every time, so that it depends on when a choice is made */
    if (my.fresh) {                                     /* the game has just picked one of its nine at random */
        my.fresh = 0;
        my.chosen = guest_u8(ADDR_ARENA) % THE_GAMES;
        if (any >= THE_GAMES) set_arena(one_of_ours());
    }
    my.was = guest_u8(ADDR_ARENA);
}

/* L2 and R2 went one back or on through the game's nine, and around. Go through all of them instead. */
void motk_arenas_after_buttons(void) {
    if (!my.open) return;
    uint32_t step = (guest_u8(ADDR_ARENA) + THE_GAMES - my.was) % THE_GAMES, all = THE_GAMES + my.count;
    if (step) set_arena((my.chosen + (step > THE_GAMES / 2u ? all + step - THE_GAMES : step)) % all);
}

void motk_arenas_before_text(void) {
    if (!my.open || my.chosen < THE_GAMES) return;
    const arena *a = &my.list[my.chosen - THE_GAMES];
    psx_guest_read(entry(a->place), my.had_name, NAME_BYTES);
    psx_guest_write(entry(a->place), a->name, NAME_BYTES);
}

void motk_arenas_after_text(void) {
    if (!my.open || my.chosen < THE_GAMES) return;
    psx_guest_write(entry(my.list[my.chosen - THE_GAMES].place), my.had_name, NAME_BYTES);
}

/* ---- the match ------------------------------------------------------------------------------------------ */

/* The game has settled on one of its nine. */
static void decide(uint32_t number, int of_the_roster, const char *test) {
    if (number >= THE_GAMES) number = 0;
    if (!may_choose()) {                                /* these modes pick for themselves: half the time it is one of ours */
        my.chosen = my.count && of_the_roster && roll(&my.luck, 1024u) < 512u ? one_of_ours() : number;
    } else if (my.chosen < THE_GAMES || my.list[my.chosen - THE_GAMES].place != number) {
        my.chosen = number;
    }
    if (test && *test) {
        if (test[0] >= '0' && test[0] <= '8' && !test[1]) my.chosen = (uint32_t)(test[0] - '0');
        for (uint32_t i = 0; i < my.count; i++)
            if (strcmp(my.list[i].id, test) == 0) my.chosen = THE_GAMES + i;
    }
    set_arena(my.chosen);
}

/* The character select asks for the arena's file, and the match is loaded later. For the next opponent the loading
 * begins at once: it has got the number already when it asks for the file. */
uint32_t motk_arenas_ask_for_file(uint32_t number, int of_the_roster, const char *test) {
    if (!my.loading) decide(number, of_the_roster, test);
    my.asked = 1;
    return my.was = guest_u8(ADDR_ARENA);            /* the character select is just reading the buttons */
}

uint32_t motk_arenas_match_begins(uint32_t number, int of_the_roster, const char *test) {
    if (!my.asked) decide(number, of_the_roster, test);
    my.loading = 1;
    return guest_u8(ADDR_ARENA);
}

void motk_arenas_match_loaded(void) { my.asked = my.loading = 0; }

void motk_arenas_loaded(int demo) {
    if (!my.count) return;
    for (uint32_t i = 0; i < THE_GAMES; i++) {
        psx_guest_write(entry(i) + TABLE_LOOKS, my.looks[i], LOOKS_BYTES);
        psx_guest_write(ring(i), my.rings[i], RING_BYTES);
    }
    my.on = 0;
    motk_sounds_load(ARENA_SOUNDS, NULL);
    if (demo || my.chosen < THE_GAMES) return;
    const arena *a = &my.list[my.chosen - THE_GAMES];
    if (guest_u8(ADDR_ARENA) != a->place || !read_arena(a, my.file) || le32(my.file + 12) != a->place) return;
    psx_guest_write(entry(a->place) + TABLE_LOOKS, my.file + 0x40, LOOKS_BYTES);
    psx_guest_write(ring(a->place), my.file + 0x10, RING_BYTES);
    psx_guest_write(ADDR_BACKDROP, my.file + HEADER_BYTES, BACKDROP_BYTES);
    psx_guest_write(ADDR_MODEL, my.file + HEADER_BYTES + BACKDROP_BYTES, MODEL_BYTES);
    psx_guest_write(ADDR_MOVES, my.file + HEADER_BYTES + BACKDROP_BYTES + MODEL_BYTES, MOVES_BYTES);
    char path[PATH_BYTES];
    int n = snprintf(path, sizeof path, "%s/arenas/%s.snd", my.dir, a->id);
    motk_sounds_load(ARENA_SOUNDS, n > 0 && (size_t)n < sizeof path ? path : NULL);
    my.on = 1;
    my.clock = 0;
    my.dice = 2463534242u;
}

static void effect(psx_cpu *c, uint32_t what, uint32_t pictures, const uint8_t *where, int32_t about, uint32_t mirrored) {
    static const int32_t way[3] = {4, 1, 4};
    for (uint32_t k = 0; k < 3; k++) {
        int32_t off = about ? (int32_t)roll(&my.dice, 2u * (uint32_t)(about * way[k])) - about * way[k] : 0;
        put_u32(SCRATCH_PLACE + 4u * k, le32(where + 4u * k) + (uint32_t)off);
    }
    (void)call_guest(c, FN_EFFECT, what, pictures, SCRATCH_PLACE, mirrored, NULL, 0u);
}

/* Faces of a part with their flags in a3, for 0x80017bdc and 0x80017dd8. The game sorts faces by the farthest corner of
 * each, in 2,048 steps of 16 units. What is farther away shares the last step, and there the one that comes later in
 * the model is drawn first. So a piece of a cliff can cover the pillar in front of it, if one of its corners is nearer
 * than the pillar's. What the file marks as scenery goes into the last step altogether, in the order that the importer
 * has chosen. Corners that are too near for the game stay where they are. */
int motk_scenery_faces(uint32_t flags) { return my.on && (flags & SCENERY); }

void motk_arenas_faces(psx_cpu *c, psx_func original) {
    if (!motk_scenery_faces(c->r[7])) { original(c); return; }
    uint32_t depths[PART_CORNERS], moved[PART_CORNERS], first;
    psx_guest_read(ADDR_FIRST_STEP, &first, sizeof first);
    psx_guest_read(ADDR_DEPTHS, depths, sizeof depths);
    for (uint32_t i = 0; i < PART_CORNERS; i++)
        moved[i] = depths[i] + ((int32_t)((depths[i] >> 4) + first) >= 8 ? 2048u << 4 : 0u);
    psx_guest_write(ADDR_DEPTHS, moved, sizeof moved);
    original(c);
    psx_guest_write(ADDR_DEPTHS, depths, sizeof depths);
}

/* 0x80043f50: once a frame of a match, thirty times a second. */
void motk_arenas_frame(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    if (!my.on) { original(c); return; }
    uint8_t arena = guest_u8(ADDR_ARENA);
    put_u8(ADDR_ARENA, THE_GAMES);                      /* the routine has something to do for 0 to 8 */
    original(c);
    put_u8(ADDR_ARENA, arena);
    motk_arenas_ambience(c);
}

int motk_arenas_ambience(psx_cpu *c) {
    if (!my.on) return 0;
    const uint8_t *f = my.file;
    uint32_t rounds = le16(f + 0x18), others = le16(f + 0x1A), every = le16(f + 0x1C), fires = le16(f + 0x1E);
    my.clock++;
    motk_sounds_around(rounds);
    if (others && every && roll(&my.dice, every) == 0) {
        uint32_t which = roll(&my.dice, others), pan = roll(&my.dice, 128u), less = roll(&my.dice, 64u);
        motk_sounds_somewhere((int32_t)(rounds + which), (int32_t)pan - 64, (int32_t)less);
    }
    for (uint32_t i = 0; i < fires; i++) {
        const uint8_t *where = f + 0xD4 + 16u * i;
        switch (le32(where - 4)) {
        case 1:                                         /* as the Rancor's cave has them */
            if (my.clock % 6u == i % 6u) effect(c, EFFECT_FLAME, 2u, where, 0, 0u);
            if (my.clock % 34u == i % 34u) effect(c, EFFECT_GLOW, 2u, where, 0, 0u);
            break;
        case 2:                                         /* as Dagobah has it, at one place or another */
            if ((my.clock + 40u * i) % 64u == 0u) effect(c, EFFECT_MIST, 1u, where, 8, UINT32_MAX);
            break;
        default:
            break;
        }
    }
    return 1;
}

void motk_arenas_quiet(void) {
    if (my.on) motk_sounds_around(0);
}
