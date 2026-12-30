/* OpenTerasKasi: the picture on today's screens.
 *
 * The console rounds every corner of a model to a whole pixel, textures it without perspective, and knows only
 * 4:3. At a high resolution that shows as trembling edges and bent floor lines, and a wide view stretches
 * whatever the game drew flat. The wrappers here watch the game's own drawing routines (docs/picture.md), and
 * the renderer's filter then changes the triangles on their way to the screen:
 *
 * - smooth=1: models, shadows and stars go where the geometry engine put them before it rounded, models with
 *   perspective. When the game shows a copy of its own screen, that copy is sharp.
 * - In the 16:9 view flat pictures keep their shape. The arena's panorama and the menus' banners go on at both sides.
 *
 * Nothing is written to the game's memory, and no time passes for it. Its state, its timing and the video memory
 * it reads back stay the same. The CPU renderer and the headless runner do not use any of this.
 */
#include <stdlib.h>
#include <string.h>

#include "devices.h"
#include "hud.h"
#include "presentation.h"
#include "roster.h"
#include "../port/roster_api.h"
#include "roster_arenas.h"
#include "runtime.h"

#define DRAWN_BUFFER 0x800AAE2Cu        /* 0 or 1: the picture buffer and the packets the game works on */
#define TURN_KIND    0x800AB4D0u        /* which of its ten transitions the game has picked */
#define TURN_PACKETS 0x801324E4u        /* the grid of a transition, one set for each buffer */
#define TEXT_COLORS  0x8008BA5Cu        /* red, green, blue and nothing */
#define FIGHTERS     0x800ABE30u        /* the faces in character select, as pictures */

enum {
    CORNERS = 72,                       /* a model's are kept in the scratchpad, 66 at most, in threes */
    PIECES = 64,                        /* of a weapon's trail */
    FACES = 1 << 13,                    /* a fight has fewer than 1,500 polygons, in two sets of packets */
    WORDS = PSX_RAM_SIZE / 4,
    SCREEN = 512, LINES = 240,
    TILE = 16,
    ACROSS = 64, DOWN = 16,             /* the panorama, in tiles: once round is 1,024 pixels */
    STARS = 3795, STAR = 12,            /* one packet of 12 bytes for each star on the screen */
    TURN_ACROSS = 16, TURN_DOWN = 15,   /* a transition cuts its copy of the screen into this many pieces */
    TURN_PIECE = 52, TURN_CORNERS = (TURN_ACROSS + 1) * (TURN_DOWN + 1) + 1,
    COPY_PAGE = 0x108, COPY_X = 512,    /* that copy: 15-bit colors, half as wide as the screen, at (512,0) */
    SAMPLES = 16,
    PATCHES = 2 * ACROSS * DOWN + 8 * TURN_DOWN,
    LETTERS = 256, LETTER = 40,         /* of a printed line, and the size of a letter's packet */
    PRINT_FRAME = 608, PRINT_ROUND = 32, /* print's stack frame, and its flag for a banner */
    PRINT_EDGE = 20,                    /* a letter further left than this gets no packet */
    SHOWN_FACES = 9, ALL_FACES = 14, FACE_ACROSS = 56, FACE_X = 4, FACE_Y = 198,
};

typedef struct corner {
    float x, y, depth;                  /* on the screen, before the fraction is cut off; depth 0: not usable */
    int32_t cut_x, cut_y;               /* after that, as the game got them */
} corner;

typedef struct face {
    uint32_t packet;                    /* the guest address of its drawing command */
    uint32_t count;
    corner at[4];
} face;

typedef struct range { uint32_t from, to; } range;

typedef struct sky {
    uint32_t packets;
    unsigned count;
    corner at[STARS];
} sky;

typedef struct piece { float x, y; uint8_t u, v, w, h, color[3]; } piece;      /* of a flat picture */

typedef struct banner {
    range packets;                      /* of the letters that have one */
    piece first;                        /* the first of those, without a height if there is none */
    unsigned missing;
    piece letter[LETTERS];              /* the others, outside 4:3 */
} banner;

typedef struct picture {
    int smooth, wide, hud;
    float narrow;                       /* 3/4 in the wide view: what 4:3 shows is that much of the width */
    corner *into;                       /* where to put what the geometry engine answers */
    unsigned heard, room;
    corner model[CORNERS];
    unsigned corners;
    corner loose[4 * PIECES];           /* of polygons without a model: four for each, in order */
    face faces[FACES];                  /* the oldest are replaced */
    uint32_t next_face;
    uint16_t face_at[WORDS];            /* by packet address; faces[] has the last word */
    uint8_t in_scene[WORDS / 8];        /* packets that were projected some other way: they are where they belong */
    sky stars[2];
    range tiles[2];                     /* the panorama's sprites, one set for each buffer */
    banner banners[2];
    int turning;
    corner turn[2][TURN_CORNERS];
    int turned[2];                      /* is there a grid for this buffer? */
    float kept;                         /* `narrow` when the picture was kept, 0: never */
    uint16_t copy[SAMPLES];             /* some pixels of the game's own copy, to see whether it is still there */
    psx_render_patch patch[PATCHES];    /* what gets added at the sides */
    unsigned patches;
} picture;

static picture *pic;

static uint32_t word_of(uint32_t address) { return (address & (PSX_RAM_SIZE - 1u)) >> 2; }

static uint8_t guest_byte(uint32_t address) { return psx_ram[address & (PSX_RAM_SIZE - 1u)]; }

static uint32_t guest_word(uint32_t address) {
    uint32_t value = 0;
    memcpy(&value, psx_ram + (address & (PSX_RAM_SIZE - 4u)), 4);
    return value;
}

/* ---- watching the drawing routines ------------------------------------------------------------------- */

static void hear(const psx_projection *p) {
    if (pic->heard == pic->room) return;
    corner *k = &pic->into[pic->heard++];
    k->x = p->screen_x;
    k->y = p->screen_y;
    k->cut_x = p->x;
    k->cut_y = p->y;
    /* Nearer than half the lens distance the engine's division overflows, and its answer is not a place. */
    k->depth = p->camera[2] > 0.5f * p->lens_y ? p->camera[2] : 0.0f;
}

static void listen(corner *into, unsigned room) {
    pic->into = into;
    pic->room = room;
    pic->heard = 0;
    psx_projection_hook = hear;
}

static unsigned heard(void) {
    psx_projection_hook = NULL;
    return pic->heard;
}

static face *remember(uint32_t packet, uint32_t count) {
    uint32_t slot = pic->next_face++ % FACES;
    face *f = &pic->faces[slot];
    f->packet = packet;
    f->count = count;
    pic->face_at[word_of(packet)] = (uint16_t)slot;
    return f;
}

/* The corners of `n` polygons are listed as bytes, a word for each polygon; their packets are `size` bytes apart. */
static void remember_all(uint32_t list, uint32_t packet, uint32_t n, uint32_t size, uint32_t corners) {
    for (uint32_t i = 0; i < n; i++) {
        uint32_t four = guest_word(list + 4 * i);
        face *f = remember(packet + i * size + 4, corners);
        for (uint32_t k = 0; k < corners; k++) {
            uint32_t index = four >> (8 * k) & 0xFF;
            if (index < pic->corners) f->at[k] = pic->model[index];
            else f->count = 0;                                     /* never seen: leave it as it is */
        }
    }
}

/* `n` polygons that have just been projected, corner by corner. */
static void remember_loose(uint32_t packet, unsigned n, uint32_t size) {
    for (unsigned i = 0; i < n; i++) memcpy(remember(packet + i * size + 4, 4)->at, &pic->loose[4 * i], 4 * sizeof(corner));
}

void motk_picture_model_begin(void) {
    if (pic) listen(pic->model, CORNERS);
}
void motk_picture_model_end(void) {
    if (pic) pic->corners = heard();
}
void motk_picture_faces(uint32_t list, uint32_t packets, uint32_t count, uint32_t flags, unsigned vertices) {
    static const uint8_t bytes[2][4] = { {20, 32, 28, 40}, {24, 40, 36, 52} };
    if (pic) remember_all(list, packets, count, bytes[vertices == 4][(flags >> 8) & 3], vertices);
}
void motk_picture_shadow(uint32_t group, uint32_t packets) {
    if (pic) remember_all(guest_word(group + 12), packets, guest_word(group + 4) >> 18, 24, 4);
}

static void model_corners(psx_cpu *c, psx_func original) {
    motk_picture_model_begin();
    original(c);
    motk_picture_model_end();
}

/* 0x80017A0C: project and light the corners of a model part. */
void motk_part_corners(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    model_corners(c, original);
}

/* 0x80017BDC (a0 list, a1 packets, a2 count, a3 kind): the four-cornered polygons of that part. */
void motk_part_quads(psx_cpu *c, psx_func original, uint32_t pc) {
    uint32_t list = c->r[4], packets = c->r[5], n = c->r[6], flags = c->r[7];
    (void)pc;
    motk_arenas_faces(c, original);
    motk_picture_faces(list, packets, n, flags, 4);
}

/* 0x80017DD8: the same for its triangles. */
void motk_part_triangles(psx_cpu *c, psx_func original, uint32_t pc) {
    uint32_t list = c->r[4], packets = c->r[5], n = c->r[6], flags = c->r[7];
    (void)pc;
    motk_arenas_faces(c, original);
    motk_picture_faces(list, packets, n, flags, 3);
}

/* 0x80045AB8: throw a part's corners on the floor along the light, and project them. */
void motk_shadow_corners(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    model_corners(c, original);
}

/* 0x80045E5C (a0 group, a1 packets): the shadow's polygons, plain and four-cornered. */
void motk_shadow_quads(psx_cpu *c, psx_func original, uint32_t pc) {
    uint32_t group = c->r[4], packets = c->r[5];
    (void)pc;
    original(c);
    motk_picture_shadow(group, packets);
}

static void belongs(uint32_t from, uint32_t to, int in_scene) {
    for (uint32_t w = word_of(from), end = word_of(to); w < end; w++) {
        uint8_t bit = (uint8_t)(1u << (w & 7));
        if (in_scene) pic->in_scene[w >> 3] |= bit;
        else pic->in_scene[w >> 3] &= (uint8_t)~bit;
    }
}

/* 0x8001EA84 (a0): a picture with a place in the scene, or a flat one. Its two packets, 40 bytes each, are part of it. */
void motk_billboard_begin(void) {
    if (pic) listen(pic->loose, 5);
}
void motk_billboard_end(uint32_t it) {
    if (!pic) return;
    if (heard() == 4) remember_loose(it + 4 + 40 * (guest_word(DRAWN_BUFFER) & 1), 1, 40);
    belongs(it + 4, it + 84, !(guest_word(it + 148) & 2));
}
void motk_scene_picture(psx_cpu *c, psx_func original, uint32_t pc) {
    uint32_t it = c->r[4];
    (void)pc;
    motk_billboard_begin();
    original(c);
    motk_billboard_end(it);
}

/* 0x80020738 (a0): a trail behind a weapon or a fist, 52 bytes for each piece in each set. */
void motk_trail(psx_cpu *c, psx_func original, uint32_t pc) {
    uint32_t it = c->r[4], size = motk_ribbon_begin(it);
    (void)pc;
    original(c);
    motk_ribbon_end(it, size);
}

uint32_t motk_ribbon_begin(uint32_t it) {
    if (pic) listen(pic->loose, 4 * PIECES);
    return 104 * (guest_word(it + 144) >> 16);
}

void motk_ribbon_end(uint32_t it, uint32_t size) {
    motk_roster_after_trail(it);
    if (!pic) return;
    remember_loose(guest_word(it + 136 + 4 * (guest_word(DRAWN_BUFFER) & 1)), heard() / 4, 52);
    for (unsigned set = 0; set < 2; set++) {
        uint32_t packets = guest_word(it + 136 + 4 * set);
        belongs(packets, packets + size, 1);
    }
}

/* 0x80017F98 (a0 stars, a1 packets, a2 count): fly through a box of stars. The box ends just outside the 4:3 view,
 * and a star that leaves the screen starts again at the far end. So the wide view stretches the console's sky. */
void motk_sky_begin(uint32_t packets) {
    if (!pic) return;
    sky *s = &pic->stars[guest_word(DRAWN_BUFFER) & 1];
    s->packets = packets;
    listen(s->at, STARS);
    psx_projection_unwidened = 1;
}

void motk_sky_end(void) {
    if (!pic) return;
    psx_projection_unwidened = 0;
    unsigned buffer = guest_word(DRAWN_BUFFER) & 1;
    sky *s = &pic->stars[buffer];
    s->count = 0;
    for (unsigned i = 0, n = heard(); i < n; i++) {                /* only these got a packet, in this order */
        corner k = s->at[i];
        if (k.cut_x >= 0 && k.cut_x < SCREEN && k.cut_y >= 0 && k.cut_y < 256) s->at[s->count++] = k;
    }
    if (pic->turning) {                                            /* the grid is the next thing it projects */
        listen(pic->turn[buffer], TURN_CORNERS);
        pic->turned[buffer] = 1;
    }
}

void motk_stars(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_sky_begin(c->r[5]);
    original(c);
    motk_sky_end();
}

/* 0x8001FDD0 (a0): the visible part of the arena's panorama. +0 has its size in tiles, +16 its two sets of sprites. */
void motk_panorama(psx_cpu *c, psx_func original, uint32_t pc) {
    uint32_t it = c->r[4];
    (void)pc;
    original(c);
    motk_picture_panorama(it);
}

void motk_picture_panorama(uint32_t it) {
    if (!pic || guest_word(it) != ((uint32_t)DOWN << 16 | ACROSS)) return;
    for (unsigned set = 0; set < 2; set++) {
        uint32_t sprites = guest_word(guest_word(it + 16 + 4 * set));
        pic->tiles[set] = (range){sprites, sprites + ACROSS * DOWN * 16};
    }
}

/* 0x8004FD14 (a0 width, a1 light, a2 color, a3 flags, then x, y, font, format and its values): print. A banner goes
 * round: its text follows itself again and again. A letter outside 4:3 gets no packet, so note where those belong. */
void motk_print(psx_cpu *c, psx_func original, uint32_t pc) {
    uint32_t light = c->r[5] & 0xFF, color = c->r[6], flags = c->r[7], sp = c->r[29], gp = c->r[28];
    uint32_t given[4], before = guest_word(gp + 2552);
    (void)pc;
    psx_guest_read(sp + 16, given, sizeof given);                  /* in a fight the stack is in the scratchpad */
    int32_t x = (int32_t)given[0], y = (int32_t)given[1];
    uint32_t font = given[2], format = given[3];
    motk_roster_before_print(c);
    original(c);
    if (!pic) return;
    uint32_t text = sp - PRINT_FRAME + 16;                         /* what it has printed is still there */
    motk_picture_print(light, color, flags, x, y, font, format, before, text);
}

void motk_picture_print(uint32_t light, uint32_t color, uint32_t flags, int32_t x, int32_t y,
                        uint32_t font, uint32_t format, uint32_t before, uint32_t text) {
    if (!pic) return;
    const uint32_t gp = 0x800AAE04u;
    int32_t round = 0;
    uint32_t buffer = guest_word(DRAWN_BUFFER) & 1;
    uint32_t packets = guest_word(gp + 2348) + LETTER * (before + buffer * guest_word(gp + 2632));
    if (pic->hud) motk_hud_printed(buffer, packets, packets + LETTER * (guest_word(gp + 2552) - before), font, format, flags, x, text);
    if (!(flags & PRINT_ROUND)) return;
    banner *b = &pic->banners[buffer];
    b->packets = (range){packets, packets + LETTER * (guest_word(gp + 2552) - before)};
    b->first.h = 0;
    b->missing = 0;
    for (uint32_t i = 0, sign; i < LETTERS && (sign = guest_byte(text + i)) != 0; i++) {
        uint32_t index = (sign - 32) & 0xFF, cell = font + 6 * index;
        if (index <= 200) round += guest_byte(cell + 2) + (int8_t)guest_byte(cell + 4);
    }
    if (round <= 0) return;
    for (uint32_t i = 0, sign; i < LETTERS && (sign = guest_byte(text + i)) != 0; i++) {
        uint32_t index = (sign - 32) & 0xFF, cell = font + 6 * index;
        if (index > 200) { color = 223 - index; continue; }        /* not a letter: the next ones have this color */
        int32_t aside = (int8_t)guest_byte(cell + 4);
        piece it = {0, (float)(y + (int8_t)guest_byte(cell + 5)), guest_byte(cell), guest_byte(cell + 1),
                    guest_byte(cell + 2), guest_byte(cell + 3), {0}};
        for (unsigned k = 0; k < 3; k++) it.color[k] = (uint8_t)(guest_byte(TEXT_COLORS + 4 * color + k) * light >> 7);
        if (x >= round - PRINT_EDGE) x -= round;
        for (int32_t at = x - round; it.h && at <= x + round; at += round) {
            it.x = (float)(at + aside);
            if (at <= -PRINT_EDGE || at >= SCREEN) {
                if (pic->hud) motk_hud_beyond(buffer, it.x, it.y, cell, it.color);
                else if (b->missing < LETTERS) b->letter[b->missing++] = it;
            } else if (!b->first.h) b->first = it;
        }
        x += it.w + aside;
    }
}

/* 0x8005F4B8: whirl the last picture away on a grid while the next screen loads. Returns when that is done. */
void motk_grid_change(int begins) {
    if (pic) pic->turning = begins;
    if (!begins) psx_projection_hook = NULL;
}

void motk_transition(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_grid_change(1);
    original(c);
    motk_grid_change(0);
}

/* 0x80050F80: set up another screen. Its packets may be anywhere. */
void motk_new_screen(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_screen_change(1);
    original(c);
    motk_screen_change(0);
}

void motk_screen_change(int begins) {
    if (begins) {
        motk_arenas_quiet();
        return;
    }
    motk_hud_new_screen();
    if (!pic) return;
    memset(pic->in_scene, 0, sizeof pic->in_scene);
    memset(pic->tiles, 0, sizeof pic->tiles);
    pic->banners[0].first.h = pic->banners[1].first.h = 0;
    pic->stars[0].count = pic->stars[1].count = 0;
    pic->turned[0] = pic->turned[1] = 0;
}

static uint16_t copied(unsigned i) { return psx_gpu_peek_vram(COPY_X + (i * 37 & 255), i * 53 % LINES); }

/* 0x8005F374: copy the screen, every other column of it, for a transition or as the background of the pause menu.
 * It waits for the drawing first. So only now the renderer can keep the picture as it really was. */
void motk_copy_screen(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    original(c);
    motk_picture_copy();
}

void motk_picture_copy(void) {
    int num, den;
    if (!pic) return;
    psx_gte_get_widescreen(&num, &den);
    pic->kept = (float)num / (float)den;
    psx_render_keep(0, 0, SCREEN, LINES);
    for (unsigned i = 0; i < SAMPLES; i++) pic->copy[i] = copied(i);
}

/* ---- on the way to the screen ------------------------------------------------------------------------- */

static psx_render_patch *new_patch(void) {
    if (pic->patches == PATCHES) return NULL;
    psx_render_patch *p = &pic->patch[pic->patches++];
    memset(p, 0, sizeof *p);
    return p;
}

/* Which corners of the remembered polygon this triangle has: a quad is drawn as 0 1 2 and 1 2 3. */
static int corners_of(const face *f, const psx_render_vertex v[3], const psx_render_edit *e) {
    for (unsigned first = 0; first + 3 <= f->count; first++) {
        unsigned same = 0;
        for (unsigned i = 0; i < 3; i++) {
            const corner *k = &f->at[first + i];
            same += v[i].x == (float)(k->cut_x + e->origin[0]) && v[i].y == (float)(k->cut_y + e->origin[1]);
        }
        if (same == 3) return (int)first;
    }
    return -1;                                                     /* the packet has been used for something else */
}

static const face *face_of(uint32_t packet) {
    if (!packet) return NULL;
    const face *f = &pic->faces[pic->face_at[word_of(packet)]];
    return f->packet == packet ? f : NULL;
}

/* Give a corner its fraction back. Cutting it off has cost half a pixel on average. */
static void put(psx_render_vertex *v, const corner *k) {
    v->x += k->x - 0.5f - (float)k->cut_x;
    v->y += k->y - 0.5f - (float)k->cut_y;
}

static void place(psx_render_vertex v[3], const corner *a, const corner *b, const corner *c) {
    const corner *k[3] = {a, b, c};
    int whole = a->depth > 0 && b->depth > 0 && c->depth > 0;
    for (unsigned i = 0; i < 3; i++) {
        if (k[i]->depth > 0) put(&v[i], k[i]);
        if (whole) v[i].w = k[i]->depth;
    }
}

static const corner *star_of(uint32_t packet, const psx_render_vertex *v, const psx_render_edit *e) {
    for (unsigned set = 0; set < 2; set++) {
        const sky *s = &pic->stars[set];
        uint32_t at = packet - 4 - s->packets;
        if (at >= STAR * s->count || at % STAR) continue;
        const corner *k = &s->at[at / STAR];
        if (v->x == (float)(k->cut_x + e->origin[0]) && v->y == (float)(k->cut_y + e->origin[1])) return k;
    }
    return NULL;
}

/* The tile this command draws, or -1. */
static int tile_of(uint32_t packet) {
    for (unsigned set = 0; set < 2; set++)
        if (packet >= pic->tiles[set].from && packet < pic->tiles[set].to) return (int)((packet - pic->tiles[set].from) / 16);
    return -1;
}

/* What the wide view shows of a flat picture: from which column to which, in the game's own ones. */
static float sides(const psx_render_edit *e, float *from, float *to) {
    float left = e->area[0], right = (float)(e->area[2] + 1), middle = 0.5f * (left + right);
    *from = middle - (middle - left) / pic->narrow;
    *to = middle + (right - middle) / pic->narrow;
    return middle;
}

/* Add half of a piece that the game has not drawn: its corners 0 1 2, or 1 2 3. The renderer draws it before the
 * triangle `like`, which lends it the page, the palette and the color. */
static psx_render_patch *add(const psx_render_vertex *like, psx_render_edit *e, const piece *it, unsigned half, float middle) {
    psx_render_patch *p = new_patch();
    for (unsigned i = 0; p && i < 3; i++) {
        unsigned right = (half + i) & 1, lower = (half + i) >> 1;
        psx_render_vertex *to = &p->corner[i];
        *to = *like;
        to->x = middle + (it->x + (float)(right * it->w) - middle) * pic->narrow;
        to->y = it->y + (float)(lower * it->h);
        to->u = (float)(it->u + right * it->w);
        to->v = (float)(it->v + lower * it->h);
    }
    e->before = p;
    return p;
}

/* The game draws as many columns of the panorama as 4:3 shows. All of it is in memory, so the next ones on each
 * side can follow, each before a tile with the same palette. */
static void go_on(const psx_render_vertex *v, psx_render_edit *e, uint32_t n) {
    float row_y[DOWN], lo = 0, hi = 0;
    unsigned rows = 0, column = 0, across = 0;
    uint32_t sprites = 0, host = 0;
    for (uint32_t i = 0; i < n; i++) {
        int tile = tile_of(e[i].packet);
        if (tile < 0 || v[3 * i + 1].x < v[3 * i].x) continue;     /* something else, or the second half of a tile */
        unsigned row = (unsigned)tile / ACROSS;
        float x = v[3 * i].x;
        if (!rows) {
            sprites = e[i].packet - 4 - 16 * (uint32_t)tile;
            host = i;
        }
        if (!rows || x < lo) { lo = x; column = (unsigned)tile % ACROSS; }
        if (!rows || x > hi) hi = x;
        if (!(rows >> row & 1)) row_y[row] = v[3 * i].y;
        rows |= 1u << row;
    }
    if (!rows) return;
    across = (unsigned)((hi - lo) / TILE) + 1;
    float from, to, middle = sides(&e[host], &from, &to);
    for (unsigned row = 0; row < DOWN; row++) {
        if (!(rows >> row & 1)) continue;
        for (int k = -(int)(ACROSS - across); k < ACROSS; k++) {
            float x = lo + (float)(TILE * k);
            if ((k >= 0 && k < (int)across) || x + TILE <= from || x >= to) continue;
            uint32_t look = guest_word(sprites + 16 * (row * ACROSS + ((column + (unsigned)k) & (ACROSS - 1))) + 12);
            if ((look & 0xFFFF) == 0xFFFF) continue;               /* the game's mark for a hole */
            piece it = {x, row_y[row], look & 0xFF, look >> 8 & 0xFF, TILE, TILE, {0}};
            for (unsigned half = 0; half < 2; half++) {
                while (host < n && (tile_of(e[host].packet) < 0 || v[3 * host].clut != look >> 16 || e[host].before)) host++;
                if (host == n || !add(&v[3 * host], &e[host], &it, half, middle)) return;
            }
        }
    }
}

/* The same for the letters of a banner, before those that the game has drawn. */
static void go_round(const psx_render_vertex *v, psx_render_edit *e, uint32_t n, const banner *b) {
    uint32_t host = 0;
    float from, to;
    while (host < n && e[host].packet != b->packets.from + 4) host++;
    if (!b->first.h || host == n) return;
    float x = e[host].origin[0], y = e[host].origin[1], middle = sides(&e[host], &from, &to);
    if (v[3 * host].x != b->first.x + x || v[3 * host].y != b->first.y + y) return;      /* another text by now */
    host = 0;
    for (unsigned k = 0; k < b->missing; k++) {
        piece it = b->letter[k];
        it.x += x;
        it.y += y;
        for (unsigned half = 0; it.x + it.w > from && it.x < to && half < 2; half++) {
            while (host < n && (e[host].packet < b->packets.from || e[host].packet >= b->packets.to || e[host].before)) host++;
            psx_render_patch *p = host < n ? add(&v[3 * host], &e[host], &it, half, middle) : NULL;
            if (!p) return;
            for (unsigned i = 0; i < 3; i++) {
                p->corner[i].r = it.color[0];
                p->corner[i].g = it.color[1];
                p->corner[i].b = it.color[2];
            }
        }
    }
}

/* Does this triangle show the game's copy of its screen, and is that still in video memory? */
static int shows_copy(const psx_render_vertex *v) { return (v->flags & 1) && (v->tpage & 0x19F) == COPY_PAGE; }

static int copy_is_there(void) {
    if (pic->kept <= 0) return 0;
    for (unsigned i = 0; i < SAMPLES; i++) if (pic->copy[i] != copied(i)) return 0;
    return 1;
}

/* What the kept picture covers, in the copy's own columns and lines. A wide one goes beyond them on both sides. */
static psx_render_kept kept_picture(void) {
    return (psx_render_kept){128.0f - 128.0f / pic->kept, 0, 256.0f / pic->kept, LINES};
}

/* The last column and line are one short in the game's coordinates, which have 8 bits. */
static float full_u(float u) { return u == 255.0f ? 256.0f : u; }
static float full_v(float v) { return v == LINES - 1.0f ? (float)LINES : v; }

/* An outer corner of a transition's grid (`edge`), and the next one inwards: go on by `more` pieces. A straight line
 * stays one in homogeneous coordinates. `moved` is what the game did to both after projecting them. */
static int beyond(psx_render_vertex *to, const corner *edge, const corner *inner, const float moved[2][2], float more) {
    float a = edge->depth, b = inner->depth, w = a + (a - b) * more;
    if (a <= 0 || b <= 0 || w < 0.25f * a) return 0;
    float ex = (edge->x + moved[0][0]) * a, ey = (edge->y + moved[0][1]) * a;
    to->x = (ex + (ex - (inner->x + moved[1][0]) * b) * more) / w;
    to->y = (ey + (ey - (inner->y + moved[1][1]) * b) * more) / w;
    to->w = w;
    return 1;
}

/* One piece of a transition's grid. The wide picture had more to each side: the outer pieces go on there. */
static void turn(psx_render_vertex *v, psx_render_edit *e, uint32_t n, unsigned set, unsigned piece, int kept) {
    unsigned column = piece % TURN_ACROSS, row = piece / TURN_ACROSS;
    const corner *at[4];
    float moved[4][2];
    for (unsigned i = 0; i < 4; i++) {
        uint32_t xy = guest_word(e->packet + 4 + 12 * i);
        at[i] = &pic->turn[set][(row + (i >> 1)) * (TURN_ACROSS + 1) + column + (i & 1)];
        moved[i][0] = (float)((int16_t)xy - at[i]->cut_x);
        moved[i][1] = (float)((int16_t)(xy >> 16) - at[i]->cut_y);
    }
    uint32_t kind = guest_word(TURN_KIND);
    int shaken = kind == 0 || kind == 7;                           /* these shake every corner, others scale the whole */
    int side = column == 0 ? -1 : column == TURN_ACROSS - 1 ? 1 : 0;
    float more = (128.0f / pic->narrow - 128.0f) / TILE;           /* pieces to add at each side */
    for (uint32_t t = 0; t < n; t++, v += 3, e++) {
        unsigned half = v[0].u != (float)(TILE * column);          /* 0 1 2, or 1 2 3 */
        psx_render_patch *p = kept && side && pic->wide && pic->kept < 1 ? new_patch() : NULL;
        for (unsigned i = 0; p && i < 3; i++) {
            unsigned lower = (half + i) >> 1, right = (half + i) & 1;
            unsigned edge = 2 * lower + (side > 0), inner = 2 * lower + (side < 0);
            psx_render_vertex *to = &p->corner[i];
            *to = v[i];
            to->v = (float)(TILE * (row + lower));
            to->u = 128.0f + 128.0f * (float)side;
            to->x = at[edge]->x + moved[edge][0];
            to->y = at[edge]->y + moved[edge][1];
            to->w = at[edge]->depth;
            if (right == (side > 0)) {                             /* the outer end */
                const float both[2][2] = {{moved[edge][0], moved[edge][1]}, {moved[inner][0], moved[inner][1]}}, none[2][2] = {{0}};
                to->u = 128.0f + 128.0f / pic->narrow * (float)side;
                if (!beyond(to, at[edge], at[inner], shaken ? none : both, more)) {
                    pic->patches--;
                    p = NULL;
                    break;
                }
                if (shaken) { to->x += moved[edge][0]; to->y += moved[edge][1]; }
            }
            to->x += (float)e->origin[0] - 0.5f;
            to->y += (float)e->origin[1] - 0.5f;
        }
        e->before = p;
        if (kept) {
            e->kept = kept_picture();
            for (unsigned i = 0; i < 3; i++) { v[i].u = full_u(v[i].u); v[i].v = full_v(v[i].v); }
        }
        if (pic->smooth) place(v, at[half], at[half + 1], at[half + 2]);
    }
}

/* The copy as a flat picture. It always filled the screen. */
static void background(psx_render_vertex *v, psx_render_edit *e, uint32_t n, float middle) {
    for (uint32_t t = 0; t < n; t++) {
        e[t].kept = kept_picture();
        for (uint32_t i = 3 * t; i < 3 * t + 3; i++) {
            v[i].u = full_u(v[i].u);
            v[i].v = full_v(v[i].v);
            if (!pic->wide) continue;
            if (pic->kept < 1) v[i].u = 128.0f + (v[i].u - 128.0f) / pic->narrow;
            else v[i].x = middle + (v[i].x - middle) * pic->narrow;   /* kept before the view got wide */
        }
    }
}

/* Is this a face that nobody should see? Character select lines up fourteen, and a console's screen ends after the
 * ninth. The game never moves the hidden fighters into view, not even when one of them can be chosen. */
static int hidden_face(uint32_t packet, const psx_render_vertex *v, const psx_render_edit *e) {
    for (int i = SHOWN_FACES; i < ALL_FACES; i++) {
        uint32_t at = packet - guest_word(FIGHTERS + 4 * (uint32_t)i);
        if (at == 8 || at == 48)                                   /* the command in one of its two packets */
            return v->x == (float)(e->origin[0] + FACE_X + FACE_ACROSS * i) && v->y == (float)(e->origin[1] + FACE_Y);
    }
    return 0;
}

static void arrange(psx_render_vertex *v, psx_render_edit *e, uint32_t n) {
    int num, den, kept = -1;
    psx_gte_get_widescreen(&num, &den);
    pic->narrow = (float)num / (float)den;
    pic->wide = num != den;
    pic->patches = 0;
    psx_render_fills_wide = pic->wide;
    if (!n || (!pic->wide && !pic->smooth && !pic->hud)) return;
    if (pic->hud) motk_hud_begin(e, n);
    if (pic->wide) {
        go_on(v, e, n);
        for (unsigned set = 0; set < 2; set++) go_round(v, e, n, &pic->banners[set]);
    }
    for (uint32_t i = 0, next; i < n; i = next) {
        /* All triangles of one command. */
        uint32_t packet = e[i].packet;
        for (next = i + 1; next < n && e[next].packet == packet && packet; next++) {}
        float left = e[i].area[0], right = (float)(e[i].area[2] + 1), middle = 0.5f * (left + right);

        if (shows_copy(v + 3 * i)) {
            uint32_t piece = (packet - 4 - TURN_PACKETS) / TURN_PIECE, set = piece / (TURN_ACROSS * TURN_DOWN);
            if (kept < 0) kept = copy_is_there();
            if (set < 2 && pic->turned[set]) {
                turn(v + 3 * i, e + i, next - i, set, piece % (TURN_ACROSS * TURN_DOWN), kept);
                continue;
            }
            if (kept) {
                background(v + 3 * i, e + i, next - i, middle);
                continue;
            }
        }

        const face *f = face_of(packet);
        int first = f ? corners_of(f, v + 3 * i, e + i) : -1;
        if (first >= 0) {
            for (uint32_t t = i; pic->smooth && t < next; t++)
                if ((first = corners_of(f, v + 3 * t, e + t)) >= 0)
                    place(v + 3 * t, &f->at[first], &f->at[first + 1], &f->at[first + 2]);
            continue;
        }
        const corner *star = star_of(packet, v + 3 * i, e + i);
        if (star) {
            for (uint32_t k = 3 * i; pic->smooth && k < 3 * next; k++) put(&v[k], star);
            continue;
        }
        if (pic->hud && motk_hud_takes(v + 3 * i, e + i, next - i)) {
            for (uint32_t k = 3 * i; k < 3 * next; k++) { v[k].x = left; v[k].y = e[i].area[1]; }         /* nothing to draw */
            continue;
        }
        uint32_t w = word_of(packet);
        if (!pic->wide || (pic->in_scene[w >> 3] >> (w & 7) & 1)) continue;

        /* What is left is flat. */
        if (hidden_face(packet, v + 3 * i, e + i)) {
            for (uint32_t k = 3 * i; k < 3 * next; k++) { v[k].x = left; v[k].y = e[i].area[1]; }         /* nothing to draw */
            continue;
        }
        float lo = right, hi = left;
        for (uint32_t k = 3 * i; k < 3 * next; k++) {
            if (v[k].x < lo) lo = v[k].x;
            if (v[k].x > hi) hi = v[k].x;
        }
        if (lo <= left && hi >= right) continue;                   /* from edge to edge: a fade, a flash or a bar */
        for (uint32_t k = 3 * i; k < 3 * next; k++) v[k].x = middle + (v[k].x - middle) * pic->narrow;
    }
}

void motk_picture_init(void) {
    const char *smooth = psx_picture_option("smooth");
    (void)psx_picture_option("hud");                               /* known, or the player would refuse it */
    if (!psx_gpu_hw) return;                                       /* nobody would see either */
    pic = calloc(1, sizeof *pic);
    if (!pic) return;
    pic->smooth = smooth && strcmp(smooth, "0") != 0;
    pic->hud = motk_hud_init();
    psx_render_filter = arrange;
}
