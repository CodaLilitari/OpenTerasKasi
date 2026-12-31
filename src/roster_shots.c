/* OpenTerasKasi: Jedi Knight's weapons and Force powers for the roster's fighters, in native code.
 *
 * tools/jk_roster/arms.py writes arms.bin ("OARM" version 1): what a trigger pull sends out, and the pictures of
 * it. The pictures lie in the second megabyte of a larger video memory, which the game never touches, a square of
 * 512 x 512 in full color for each side.
 *
 * What is used of the game (SLUS_005.62):
 *   f_800374B4(kind)          a sprite: +4 its quad, +8 place, +0xAC routine called every frame, +0xB4 whose it
 *                             is, +0xB8 bit 0 to end it, +0xC0 scale. The quad: two packets at +4 and +0x2C,
 *                             corners from +0x54, corner coordinates of the picture from +0x7C, color from +0x84,
 *                             size +0x8E and +0x90, +0x94 flags (1 over, 4 corners in the world, 8 faces the
 *                             camera, 0x40 hidden, 0x1000 drawn a little nearer)
 *   f_80041338(shot, radius)  is there a body around the shot's place? It marks where, and the way the shot came
 *   +0x100 of a player        the move that a shot hits him with. Its damage, reaction and level count, so a shot
 *                             of ours has an entry of a move of its own
 *   0x800AAE04                the match's clock, 512 a frame
 */
#include "roster_shots.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#include "devices.h"
#include "guest.h"
#include "roster.h"
#include "roster_moves.h"
#include "roster_sounds.h"

enum {
    ADDR_CLOCK        = 0x800AAE04u,
    ADDR_POWER        = 0x800AC278u,    /* 24 bytes a side, a sixteenth of what the bar shows */
    ADDR_JOINTS       = 0x8008A200u,    /* a node for each joint, 128 bytes a side; 0x600 on for the 0x2000 ones */
    ADDR_BODY         = 0x8008AF10u,    /* 0xE4 bytes a side, +0x50 the middle of the body */

    FN_NEW_SPRITE     = 0x800374B4u,
    FN_BODY_PLACE     = 0x80047BCCu,
    FN_TOUCHES        = 0x80041338u,

    PLAYER_OPPONENT   = 0x14u,
    PLAYER_SIDE       = 0x78u,
    PLAYER_SHOT_HITS  = 0xDCu,
    PLAYER_HIT_BY     = 0x100u,
    PLAYER_SHOT_NEAR  = 0x104u,         /* how far the nearest shot is and how straight it comes: */
    PLAYER_SHOT_WAY   = 0x108u,         /* what the computer dodges by */
    PLAYER_MOVE       = 0x10Cu,
    PLAYER_FLAGS      = 0x110u,
    PLAYER_MOVE_TABLE = 0x134u,
    FLAG_DOWN         = 0x400u,

    MOVE_BYTES        = 76u,

    NATIVE_ROUTINES   = 0x803F0100u,    /* names for native functions, no memory of the game's */
    NATIVE_SHOT       = 0x803F0200u,
    NATIVE_PUFF       = 0x803F0204u,
    NATIVE_HELD       = 0x803F0208u,
    NATIVE_RIBBON     = 0x803F020Cu,
    ROUTINE_COUNT     = 8u,

    FILE_MAGIC        = 0x4D52414Fu,    /* "OARM" */
    FILE_VERSION      = 1u,
    HEADER_BYTES      = 44u,
    MAX_SHOTS         = 24u,
    MAX_IMAGES        = 64u,
    MAX_FRAMES        = 512u,
    SHEET             = 512u,           /* words and rows of a side's pictures */
    FILE_MAX          = 1u << 20,
};

/* The fields of a shot in the file, each a s32 (SHOT_FIELDS in tools/jk_roster/arms.py). */
enum {
    WAY, SPEED, LIFE, DAMAGE, REACTION, LEVEL, PUSH, HEAVY, RADIUS, BLAST, BLAST_DAMAGE, BLAST_REACTION, COUNT, EVERY,
    FAN, POWER, POOR, JOINT, FROM, LIFT, GRAVITY, BOUNCE, TURN, IMAGE, LENGTH, WIDTH, TRAIL, TRAIL_SIZE, TRAIL_LIFE,
    BURST, BURST_SIZE, GLOW, GLOW_SIZE, SOUND_FIRE, SOUND_HIT, SOUND_EMPTY, SOUND_FLY, STICK, FLAGS, FIELDS
};
enum { WAY_STRAIGHT, WAY_LOB, WAY_SEEK, WAY_BLAST, WAY_ARC, WAY_MINE };
enum { SHOT_AGAIN = 1, SHOT_NO_FLASH = 2, SHOT_BOTH_HANDS = 4, SHOT_PULLS = 8, SHOT_BURNS = 16, SHOT_IN_TURN = 32 };

/* What is kept in the game's memory, so that a saved state has it: MOVES_SHOTS, 0x8000 bytes a side. */
enum {
    SIDE_BYTES        = MOVES_SHOTS_SIDE,
    TRIGGER           = 0x0000u,        /* the trigger's state */
    TRIGGER_CLOCK     = 0x00u,          /* when the routine ran last */
    TRIGGER_LEFT      = 0x04u,          /* shots still to come, -1 before the first */
    TRIGGER_WAIT      = 0x08u,
    TRIGGER_KIND      = 0x0Cu,
    TRIGGER_SHOT      = 0x10u,          /* the arc that is held */
    RANDOM            = 0x20u,
    ENTRIES           = 0x0100u,        /* two moves for each kind of shot: its own hit and its blast's */
    SHOTS             = 0x2000u,
    SHOT_BYTES        = 0x100u,
    SHOTS_EACH        = 32u,
    ARC_QUADS         = 20u,            /* SHOT_SPRITES has room for 32 */
};

/* A shot: the game's own layout first, for f_80041338. */
enum {
    SHOT_PLACE   = 0x0Cu,
    SHOT_SPEED   = 0x2Cu,
    SHOT_UNUSED  = 0x3Cu,
    SHOT_TARGET  = 0x44u,
    SHOT_ENTRY   = 0x48u,
    SHOT_USED    = 0x60u,
    SHOT_SIDE    = 0x64u,
    SHOT_KIND    = 0x68u,
    SHOT_AGE     = 0x6Cu,
    SHOT_LIFE    = 0x70u,
    SHOT_STATE   = 0x74u,               /* 0 flies, 1 lies, 2 sticks to the victim, 3 has glanced off a blade */
    SHOT_FED     = 0x78u,               /* an arc's: when the trigger was held last; else 1 when a blade had its chance */
    SHOT_OWNER   = 0x7Cu,
    SHOT_SPRITES = 0x80u,               /* the first one's routine moves the shot */
};
enum { FLIES, LIES, STICKS, GLANCED };

typedef struct vec { double x, y, z; } vec;
typedef struct image { uint16_t page, first, frames, ticks, blend, spare; } image;
typedef struct frame { uint16_t u, v, w, h; } frame;

typedef struct side_arms {
    uint32_t shots, images;
    int32_t shot[MAX_SHOTS][FIELDS];
    image image[MAX_IMAGES];
    frame frame[MAX_FRAMES];
} side_arms;
static side_arms arms[2];

static vec add(vec a, vec b) { return (vec){a.x + b.x, a.y + b.y, a.z + b.z}; }
static vec sub(vec a, vec b) { return (vec){a.x - b.x, a.y - b.y, a.z - b.z}; }
static vec times(vec a, double s) { return (vec){a.x * s, a.y * s, a.z * s}; }
static double length(vec a) { return sqrt(a.x * a.x + a.y * a.y + a.z * a.z); }
static vec cross(vec a, vec b) { return (vec){a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static vec unit(vec a, vec otherwise) {
    double l = length(a);
    return l < 1e-6 ? otherwise : times(a, 1.0 / l);
}
static int32_t whole(double v) { return (int32_t)floor(v + 0.5); }

static vec guest_vec(uint32_t a) { return (vec){guest_s32(a), guest_s32(a + 4u), guest_s32(a + 8u)}; }
static void put_vec(uint32_t a, vec v) {
    put_u32(a, (uint32_t)whole(v.x));
    put_u32(a + 4u, (uint32_t)whole(v.y));
    put_u32(a + 8u, (uint32_t)whole(v.z));
}

static uint32_t memory(unsigned side) { return MOVES_SHOTS + side * SIDE_BYTES; }
static uint32_t entry_of(unsigned side, unsigned kind, int blast) {
    return memory(side) + ENTRIES + (kind * 2u + (blast ? 1u : 0u)) * MOVE_BYTES;
}
static uint32_t frames_now(void) { return guest_u32(ADDR_CLOCK) / 512u; }

/* From -1 to 1, the same in every run. */
static double chance(unsigned side) {
    uint32_t at = memory(side) + RANDOM, v = guest_u32(at) * 1103515245u + 12345u;
    put_u32(at, v);
    return (double)(v >> 16 & 0x7FFFu) / 16383.5 - 1.0;
}

/* ---- the file ------------------------------------------------------------------------------------ */
static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}
static uint16_t le16(const uint8_t *p) { return (uint16_t)(p[0] | p[1] << 8); }

static int read_arms(side_arms *a, int side, const uint8_t *f, size_t size) {
    if (size < HEADER_BYTES || le32(f) != FILE_MAGIC || le32(f + 4) != FILE_VERSION || le32(f + 8) != size) return 0;
    uint32_t shots = le32(f + 12), images = le32(f + 16), frames = le32(f + 20), rows = le32(f + 24);
    uint32_t at_shots = le32(f + 28), at_images = le32(f + 32), at_frames = le32(f + 36), at_pixels = le32(f + 40);
    if (shots > MAX_SHOTS || images > MAX_IMAGES || frames > MAX_FRAMES || rows > SHEET) return 0;
    if (at_shots > size || shots * FIELDS * 4u > size - at_shots || at_images > size || images * 12u > size - at_images ||
        at_frames > size || frames * 8u > size - at_frames || at_pixels > size || rows * SHEET * 2u > size - at_pixels) return 0;
    for (uint32_t i = 0; i < shots; i++)
        for (uint32_t k = 0; k < FIELDS; k++) a->shot[i][k] = (int32_t)le32(f + at_shots + (i * FIELDS + k) * 4u);
    for (uint32_t i = 0; i < images; i++) {
        const uint8_t *p = f + at_images + i * 12u;
        a->image[i] = (image){le16(p), le16(p + 2), le16(p + 4), le16(p + 6), le16(p + 8), 0};
        if (a->image[i].page > 3u || !a->image[i].frames || !a->image[i].ticks || a->image[i].blend > 4u ||
            (uint32_t)a->image[i].first + a->image[i].frames > frames) return 0;
    }
    for (uint32_t i = 0; i < frames; i++) {
        const uint8_t *p = f + at_frames + i * 8u;
        a->frame[i] = (frame){le16(p), le16(p + 2), le16(p + 4), le16(p + 6)};
        if (!a->frame[i].w || !a->frame[i].h || a->frame[i].u + a->frame[i].w > 256u || a->frame[i].v + a->frame[i].h > 256u) return 0;
    }
    for (uint32_t i = 0; i < shots; i++) {
        const int32_t *k = a->shot[i];
        static const uint8_t pictures[] = {IMAGE, TRAIL, BURST};
        for (unsigned n = 0; n < sizeof pictures; n++) if (k[pictures[n]] < -1 || k[pictures[n]] >= (int32_t)images) return 0;
        if (k[WAY] < WAY_STRAIGHT || k[WAY] > WAY_MINE || k[POOR] < 0 || k[POOR] > (int32_t)shots || k[COUNT] < 1 ||
            k[COUNT] > 16 || k[LIFE] < 1) return 0;
    }
    a->shots = shots;
    a->images = images;
    psx_gpu_finish_list();
    for (uint32_t y = 0; y < rows; y++) {
        const uint8_t *row = f + at_pixels + y * SHEET * 2u;
        psx_gpu_gp0(0xA0000000u);
        psx_gpu_gp0((SHEET + y) << 16 | (uint32_t)side * SHEET);
        psx_gpu_gp0(1u << 16 | SHEET);
        for (uint32_t x = 0; x < SHEET; x += 2u) psx_gpu_gp0(le32(row + 2u * x));
    }
    return 1;
}

void motk_shots_load(int side, const char *path) {
    side_arms *a = &arms[side];
    memset(a, 0, sizeof *a);
    for (uint32_t i = 0; i < SIDE_BYTES; i += 4u) put_u32(memory((unsigned)side) + i, 0);
    put_u32(memory((unsigned)side) + RANDOM, 0x4A4B4446u + (uint32_t)side);
    if (!path) return;
    FILE *fp = fopen(path, "rb");
    if (!fp) return;
    uint8_t *data = malloc(FILE_MAX);
    size_t size = data ? fread(data, 1, FILE_MAX, fp) : 0;
    fclose(fp);
    if (!size || !read_arms(a, side, data, size)) {
        fprintf(stderr, "roster: %s has no weapons that this version can use\n", path);
        memset(a, 0, sizeof *a);
    }
    free(data);
}

/* ---- sprites ------------------------------------------------------------------------------------- */
static void show(uint32_t sprite, unsigned side, unsigned picture, unsigned n) {
    const image *m = &arms[side].image[picture];
    const frame *f = &arms[side].frame[m->first + (n < m->frames ? n : m->frames - 1u)];
    uint32_t q = guest_u32(sprite + 4u) + 0x7Cu;
    uint8_t l = (uint8_t)f->u, t = (uint8_t)f->v, r = (uint8_t)(f->u + f->w - 1u), b = (uint8_t)(f->v + f->h - 1u);
    const uint8_t corner[8] = {l, t, r, t, l, b, r, b};
    for (unsigned i = 0; i < 8u; i++) put_u8(q + i, corner[i]);
}

static void tint(uint32_t sprite, uint32_t rgb, double strength) {
    uint32_t q = guest_u32(sprite + 4u) + 0x84u;
    for (unsigned i = 0; i < 3u; i++) {
        double v = (double)(rgb >> (8u * i) & 0xFFu) * strength;
        put_u16(q + 2u * i, (uint16_t)(v < 0 ? 0 : v > 255 ? 255 : v));
    }
}

static int joint_place(unsigned side, uint32_t joint, vec *out);

static uint32_t new_sprite(psx_cpu *c, unsigned side, unsigned picture, uint32_t flags, uint32_t routine, uint32_t owner) {
    if (picture >= arms[side].images) return 0;
    const image *m = &arms[side].image[picture];
    uint32_t s = call_guest(c, FN_NEW_SPRITE, flags, 0, 0, 0, NULL, 0);
    if (!s) return 0;
    uint32_t q = guest_u32(s + 4u);
    uint32_t page = side * 8u + (m->page & 1u) * 4u + (m->page >> 1) * 16u + ((uint32_t)(m->blend ? m->blend - 1u : 0u) << 5) +
                    (2u << 7) + (1u << 11);
    for (uint32_t p = q + 4u; p <= q + 0x2Cu; p += 0x28u) {
        put_u8(p + 7u, m->blend ? 0x2Eu : 0x2Cu);
        put_u16(p + 0x0Eu, 0);
        put_u16(p + 0x16u, (uint16_t)page);
    }
    put_u32(s + 0xACu, routine);
    put_u32(s + 0xB4u, owner);
    put_u32(s + 0xC0u, 0x1000u);
    show(s, side, picture, 0);
    tint(s, 0x808080u, 1.0);
    return s;
}

static void end_sprite(uint32_t s) {
    if (!s) return;
    put_u32(s + 0xB8u, guest_u32(s + 0xB8u) | 1u);
    uint32_t q = guest_u32(s + 4u);
    put_u32(q + 0x94u, guest_u32(q + 0x94u) | 1u);
}

static void corners(uint32_t sprite, const vec v[4]) {
    uint32_t q = guest_u32(sprite + 4u) + 0x54u;
    for (unsigned i = 0; i < 4u; i++, q += 8u) {
        put_u16(q, (uint16_t)whole(v[i].x));
        put_u16(q + 2u, (uint16_t)whole(v[i].y));
        put_u16(q + 4u, (uint16_t)whole(v[i].z));
    }
}

/* A strip of the picture from one point to another, `half` wide to each side of it. */
static void strip(uint32_t sprite, vec from, vec to, vec side, double half) {
    vec w = times(side, half);
    corners(sprite, (const vec[4]){add(from, w), add(to, w), sub(from, w), sub(to, w)});
}

/* A height in the world is half as long as the same width: round things need half of it. */
static void size_sprite(uint32_t sprite, unsigned side, unsigned picture, int32_t size) {
    const image *m = &arms[side].image[picture];
    const frame *f = &arms[side].frame[m->first];
    uint32_t q = guest_u32(sprite + 4u), larger = f->w > f->h ? f->w : f->h;
    put_u16(q + 0x8Eu, (uint16_t)((uint32_t)size * f->w / larger));
    put_u16(q + 0x90u, (uint16_t)((uint32_t)size * f->h / larger / 2u));
}

/* A picture that plays by itself where it is: explosions, smoke, flashes. */
enum { PUFF_AGE = 0xB0u, PUFF_LIFE = 0xB2u, PUFF_GROWS = 0xC4u, PUFF_COLOR = 0xC8u, PUFF_PICTURE = 0xCCu };

static uint32_t puff(psx_cpu *c, unsigned side, int32_t picture, vec at, vec speed, int32_t size, int32_t grows, int32_t life, uint32_t rgb) {
    if (picture < 0 || size <= 0) return 0;
    uint32_t s = new_sprite(c, side, (unsigned)picture, 0x1008u, NATIVE_PUFF, 0);
    if (!s) return 0;
    const image *m = &arms[side].image[picture];
    size_sprite(s, side, (unsigned)picture, size);
    put_vec(s + 8u, at);
    put_u16(s + 0x18u, (uint16_t)whole(speed.x));
    put_u16(s + 0x1Au, (uint16_t)whole(speed.y));
    put_u16(s + 0x1Cu, (uint16_t)whole(speed.z));
    put_u16(s + PUFF_AGE, 0);
    put_u16(s + PUFF_LIFE, (uint16_t)(life > 0 ? life : m->frames * m->ticks));
    put_u32(s + PUFF_GROWS, (uint32_t)grows);
    put_u32(s + PUFF_COLOR, rgb);
    put_u32(s + PUFF_PICTURE, side << 16 | (uint32_t)picture);
    tint(s, rgb, 1.0);
    return s;
}

static void tick_puff(psx_cpu *c, uint32_t address, uint32_t pc) {
    (void)address; (void)pc;
    uint32_t s = c->r[4], picture = guest_u32(s + PUFF_PICTURE);
    unsigned side = picture >> 16 & 1u;
    int32_t age = guest_s16(s + PUFF_AGE) + 1, life = guest_s16(s + PUFF_LIFE);
    picture &= 0xFFFFu;
    if (age > life || picture >= arms[side].images) { end_sprite(s); return; }
    const image *m = &arms[side].image[picture];
    put_u16(s + PUFF_AGE, (uint16_t)age);
    for (unsigned i = 0; i < 3u; i++) put_u32(s + 8u + 4u * i, guest_u32(s + 8u + 4u * i) + (uint32_t)(int32_t)guest_s16(s + 0x18u + 2u * i));
    int32_t scale = guest_s32(s + 0xC0u) + guest_s32(s + PUFF_GROWS);
    put_u32(s + 0xC0u, (uint32_t)(scale < 16 ? 16 : scale));
    show(s, side, picture, m->frames > 1u ? (unsigned)age / m->ticks : 0u);
    if (m->frames == 1u) tint(s, guest_u32(s + PUFF_COLOR), 1.0 - (double)age / (double)(life + 1));
}

/* The light behind a blade that the game does not know of, Boc's second: a strip from where it was to where it is, for
 * each frame that it swings. The middle of the glow's picture is as good as white. */
enum { RIBBON = 0x7F40u, RIBBON_LIFE = 6 };

static void tick_ribbon(psx_cpu *c, uint32_t address, uint32_t pc) {
    (void)address; (void)pc;
    uint32_t s = c->r[4];
    int32_t age = guest_s16(s + PUFF_AGE) + 1;
    put_u16(s + PUFF_AGE, (uint16_t)age);
    if (age > RIBBON_LIFE) end_sprite(s);
    else tint(s, guest_u32(s + PUFF_COLOR), 0.8 * (1.0 - (double)age / (RIBBON_LIFE + 1)));
}

void motk_shots_ribbon(psx_cpu *c, unsigned side, uint32_t root, uint32_t tip, uint32_t rgb) {
    uint32_t was = memory(side) + RIBBON, now = frames_now();
    vec a, b;
    if (!arms[side].images || !joint_place(side, root, &a) || !joint_place(side, tip, &b)) return;
    uint32_t s = guest_u32(was) + 1u == now ? new_sprite(c, side, 0, 4u, NATIVE_RIBBON, 0) : 0u;
    if (s) {
        corners(s, (const vec[4]){guest_vec(was + 4u), guest_vec(was + 16u), a, b});
        const frame *f = &arms[side].frame[arms[side].image[0].first];
        uint32_t q = guest_u32(s + 4u) + 0x7Cu;
        uint8_t u = (uint8_t)(f->u + f->w / 2u), v = (uint8_t)(f->v + f->h / 2u);
        for (unsigned i = 0; i < 4u; i++) { put_u8(q + 2u * i, (uint8_t)(u + (i & 1u))); put_u8(q + 2u * i + 1u, (uint8_t)(v + (i >> 1))); }
        put_u16(s + PUFF_AGE, 0);
        put_u32(s + PUFF_COLOR, rgb);
        tint(s, rgb, 0.8);
    }
    put_u32(was, now);
    put_vec(was + 4u, a);
    put_vec(was + 16u, b);
}

static void held_by_shot(psx_cpu *c, uint32_t address, uint32_t pc) { (void)c; (void)address; (void)pc; }

/* ---- hits ---------------------------------------------------------------------------------------- */
static uint32_t joint_node(unsigned side, uint32_t joint) {
    return guest_u32((joint & 0x2000u ? ADDR_JOINTS + 0x600u : ADDR_JOINTS) + side * 128u + (joint & 0x1Fu) * 4u);
}
static int joint_place(unsigned side, uint32_t joint, vec *out) {
    uint32_t node = joint_node(side, joint);
    if (node) *out = guest_vec(node + 0x34u);
    return node != 0;
}
/* Where a fighter stands, on the ground. */
static vec body_place(psx_cpu *c, unsigned side) {
    return guest_vec(call_guest(c, FN_BODY_PLACE, side, 0, 0, 0, NULL, 0));
}
/* The middle of his chest, between the top of the back and the neck. */
static vec chest_place(psx_cpu *c, unsigned side) {
    vec back, neck;
    if (joint_place(side, 0x08u, &back) && joint_place(side, 0x09u, &neck)) return times(add(back, neck), 0.5);
    return add(body_place(c, side), (vec){0, 750, 0});
}

/* Does the shot touch the opponent, at `place` and that far around it? He then takes `entry`. */
static int strikes(psx_cpu *c, uint32_t shot, vec place, vec speed, int32_t radius, uint32_t entry) {
    uint32_t victim = guest_u32(shot + SHOT_TARGET);
    put_vec(shot + SHOT_PLACE, place);
    put_vec(shot + SHOT_SPEED, speed);
    put_u32(shot + SHOT_ENTRY, entry);
    if (guest_u32(victim + PLAYER_FLAGS) & FLAG_DOWN) return 0;
    if (!call_guest(c, FN_TOUCHES, shot, (uint32_t)radius, 0, 0, NULL, 0)) return 0;
    put_u32(victim + PLAYER_SHOT_HITS, guest_u32(victim + PLAYER_SHOT_HITS) + 1u);
    put_u32(victim + PLAYER_HIT_BY, entry);
    return 1;
}

static void end_shot(uint32_t shot) {
    for (unsigned i = 0; i < ARC_QUADS; i++) end_sprite(guest_u32(shot + SHOT_SPRITES + 4u * i));
    for (uint32_t i = 0; i < SHOT_BYTES; i += 4u) put_u32(shot + i, 0);
}

/* It lands: the picture, the sound and, if it has one, the explosion that reaches further than it. */
static void land(psx_cpu *c, uint32_t shot, vec at, int direct) {
    unsigned side = guest_u32(shot + SHOT_SIDE), kind = guest_u32(shot + SHOT_KIND);
    const int32_t *k = arms[side].shot[kind];
    vec still = {0, 0, 0};
    if (k[GLOW]) puff(c, side, 0, at, still, k[BURST_SIZE] * 3 / 2, 0x80, 7, (uint32_t)k[GLOW]);
    puff(c, side, k[BURST], at, still, k[BURST_SIZE], 0, 0, 0x808080u);
    motk_sounds_play(side, k[SOUND_HIT]);
    if (k[BLAST] > 0 && !direct) {
        uint32_t victim = guest_u32(shot + SHOT_TARGET);
        vec to = sub(body_place(c, guest_u16(victim + PLAYER_SIDE) & 1u), at), keep = guest_vec(shot + SHOT_SPEED);
        to.y = 0;
        to = unit(to, unit(keep, (vec){0, 0, 1}));
        if (k[FLAGS] & SHOT_PULLS) to = times(unit(keep, to), -1.0);        /* as if it had come from behind him */
        strikes(c, shot, at, times(to, 512.0), k[BLAST], entry_of(side, kind, 1));
    }
}

/* ---- in flight ----------------------------------------------------------------------------------- */
/* The game draws a sprite and then lets it move, one after the other. The second one and the glow come after the first,
 * whose routine this is. So they get the place where the first has just been drawn, or they would fly ahead of it. */
static void draw_shot(uint32_t shot, unsigned side, const int32_t *k, vec at, vec speed, uint32_t age) {
    uint32_t first = guest_u32(shot + SHOT_SPRITES), second = guest_u32(shot + SHOT_SPRITES + 4u), glow = guest_u32(shot + SHOT_SPRITES + 8u);
    const image *m = &arms[side].image[k[IMAGE]];
    unsigned n = age / m->ticks % m->frames;
    vec drawn = guest_vec(first + 8u);
    if (second) {
        vec d = unit(speed, (vec){0, 0, 1}), a = unit(cross(d, (vec){0, 1, 0}), (vec){1, 0, 0}), b = cross(d, a);
        vec half = times(d, k[LENGTH] / 2.0);
        b.y *= 0.5;
        strip(first, sub(at, half), add(at, half), a, k[WIDTH]);
        strip(second, sub(drawn, half), add(drawn, half), b, k[WIDTH]);
        show(second, side, (unsigned)k[IMAGE], n);
        put_vec(second + 8u, drawn);
    }
    show(first, side, (unsigned)k[IMAGE], n);
    put_vec(first + 8u, at);
    if (glow) put_vec(glow + 8u, drawn);
}

/* What the computer dodges by, as f_80034B10 keeps it for the game's own shots. */
static void warn(psx_cpu *c, uint32_t victim, vec at, vec speed) {
    vec from = sub(at, body_place(c, guest_u16(victim + PLAYER_SIDE) & 1u)), way = unit(from, (vec){0, 0, 1});
    uint32_t far = (uint32_t)whole(length(from));
    double along = fabs(speed.x * way.x + speed.y * way.y + speed.z * way.z);
    put_u32(victim + PLAYER_SHOT_WAY, (uint32_t)whole(along) & 0xFFFu);
    if (far < guest_u32(victim + PLAYER_SHOT_NEAR)) put_u32(victim + PLAYER_SHOT_NEAR, far);
}

/* A lightsaber in the way. The move for it sends back everything that flies; a blade that is only held up turns every
 * third blaster bolt aside. 1 if the shot has a new way. */
static int parried(psx_cpu *c, uint32_t shot, const int32_t *k, vec at, vec *speed) {
    uint32_t victim = guest_u32(shot + SHOT_TARGET);
    unsigned other = guest_u16(victim + PLAYER_SIDE) & 1u;
    int32_t sound = -1;
    int parry = motk_moves_parry(victim, &sound);
    if (!parry || guest_u32(shot + SHOT_FED)) return 0;
    vec to = sub(chest_place(c, other), at);
    to.y *= 2.0;
    if (length(to) > (parry == SENDS_BACK ? 800.0 : 600.0) + length(*speed)) return 0;
    put_u32(shot + SHOT_FED, 1);
    if (parry == MAY_GLANCE && (k[LENGTH] <= 0 || k[BLAST] > 0 || chance(other) > -0.34)) return 0;
    double fast = length(*speed);
    if (parry == SENDS_BACK) {
        uint32_t from = guest_u32(shot + SHOT_OWNER);
        *speed = times(unit(sub(chest_place(c, guest_u16(from + PLAYER_SIDE) & 1u), at), times(*speed, -1.0)), fast);
        put_u32(shot + SHOT_TARGET, from);
        put_u32(shot + SHOT_OWNER, victim);
        put_u32(shot + SHOT_AGE, 0);
        put_u32(shot + SHOT_LIFE, (uint32_t)(guest_s32(shot + SHOT_LIFE) + 8));
    } else {
        vec back = unit(times(*speed, -1.0), to), aside = {chance(other), 0.5 + 0.5 * fabs(chance(other)), chance(other)};
        *speed = times(unit(add(back, times(aside, 1.6)), back), fast);
        put_u32(shot + SHOT_STATE, GLANCED);
        put_u32(shot + SHOT_LIFE, guest_u32(shot + SHOT_AGE) + 14u);
    }
    puff(c, other, 0, at, (vec){0, 0, 0}, 0x300, 0x100, 6, motk_roster_blade(other));
    motk_sounds_play(other, sound);
    return 1;
}

static void tick_shot(psx_cpu *c, uint32_t address, uint32_t pc) {
    (void)address; (void)pc;
    uint32_t sprite = c->r[4], shot = guest_u32(sprite + 0xB4u);
    unsigned side = guest_u32(shot + SHOT_SIDE) & 1u, kind = guest_u32(shot + SHOT_KIND);
    if (!guest_u32(shot + SHOT_USED) || kind >= arms[side].shots) { end_sprite(sprite); return; }
    const int32_t *k = arms[side].shot[kind];
    uint32_t victim = guest_u32(shot + SHOT_TARGET), age = guest_u32(shot + SHOT_AGE) + 1u, state = guest_u32(shot + SHOT_STATE);
    int32_t life = guest_s32(shot + SHOT_LIFE);
    vec at = guest_vec(shot + SHOT_PLACE), speed = guest_vec(shot + SHOT_SPEED);
    put_u32(shot + SHOT_AGE, age);

    if (k[WAY] == WAY_ARC) {                            /* the trigger draws it, as long as it is held */
        if (frames_now() > guest_u32(shot + SHOT_FED) + 1u) end_shot(shot);
        return;
    }
    if (state == STICKS) {
        at = chest_place(c, guest_u16(victim + PLAYER_SIDE) & 1u);
        if ((int32_t)age >= life) { land(c, shot, at, 0); end_shot(shot); return; }
        if (age % 6u == 0) motk_sounds_play(side, k[SOUND_FLY]);
    } else if (state == LIES) {
        vec to = sub(body_place(c, guest_u16(victim + PLAYER_SIDE) & 1u), at);
        to.y = 0;
        if ((age > 12u && length(to) < k[RADIUS]) || (int32_t)age >= life) { land(c, shot, at, 0); end_shot(shot); return; }
        if (age % 15u == 0) motk_sounds_play(side, k[SOUND_FLY]);
    } else {
        if (k[WAY] == WAY_SEEK && k[TURN] > 0) {
            vec want = unit(sub(chest_place(c, guest_u16(victim + PLAYER_SIDE) & 1u), at), speed), now = unit(speed, want);
            vec off = sub(want, now);
            double most = k[TURN] * 6.283185307179586 / 4096.0, l = length(off);
            if (l > most) off = times(off, most / l);
            speed = times(unit(add(now, off), now), length(speed));
        }
        speed.y -= k[GRAVITY];
        if (state == GLANCED) {
            if ((int32_t)age >= life || at.y < 0) { end_shot(shot); return; }
            at = add(at, speed);
        } else if (parried(c, shot, k, at, &speed)) {
            victim = guest_u32(shot + SHOT_TARGET);
            state = guest_u32(shot + SHOT_STATE);
            age = guest_u32(shot + SHOT_AGE);
            life = guest_s32(shot + SHOT_LIFE);
        }
        int steps = state == GLANCED ? 0 : (int)(length(speed) / 192.0) + 1;
        for (int i = 0; i < steps; i++) {
            at = add(at, times(speed, 1.0 / steps));
            int ground = at.y <= 0;
            if (ground) at.y = 0;
            if (strikes(c, shot, at, speed, k[RADIUS], entry_of(side, kind, k[BLAST] > 0 && !k[STICK]))) {
                if (k[STICK]) {
                    put_u32(shot + SHOT_STATE, STICKS);
                    put_u32(shot + SHOT_AGE, 0);
                    put_u32(shot + SHOT_LIFE, (uint32_t)k[STICK]);
                    motk_sounds_play(side, k[SOUND_FLY]);
                    break;
                }
                land(c, shot, at, 1);
                end_shot(shot);
                return;
            }
            if (ground) {
                if (k[WAY] == WAY_MINE) {
                    put_u32(shot + SHOT_STATE, LIES);
                    put_u32(shot + SHOT_AGE, 0);
                    speed = (vec){0, 0, 0};
                    break;
                }
                if (!k[BOUNCE]) { land(c, shot, at, 0); end_shot(shot); return; }
                speed = (vec){speed.x * k[BOUNCE] / 256.0, -speed.y * k[BOUNCE] / 256.0, speed.z * k[BOUNCE] / 256.0};
                if (fabs(speed.y) < 40.0) speed.y = 0;
                at.y = 1;
                break;
            }
        }
        if ((int32_t)age >= life && guest_u32(shot + SHOT_STATE) == FLIES) {
            if (k[BLAST] > 0) land(c, shot, at, 0);     /* a bolt just goes out */
            end_shot(shot);
            return;
        }
        if (k[TRAIL] >= 0)
            puff(c, side, k[TRAIL], at, (vec){0, 8, 0}, k[TRAIL_SIZE], 0x60, k[TRAIL_LIFE], k[FLAGS] & SHOT_BURNS ? (uint32_t)k[GLOW] : 0x505050u);
        if (state != GLANCED) warn(c, victim, at, speed);
    }
    put_vec(shot + SHOT_PLACE, at);
    put_vec(shot + SHOT_SPEED, speed);
    draw_shot(shot, side, k, at, speed, age);
}

/* ---- the trigger --------------------------------------------------------------------------------- */
static uint32_t new_shot(unsigned side, unsigned kind, uint32_t player) {
    for (unsigned i = 0; i < SHOTS_EACH; i++) {
        uint32_t s = memory(side) + SHOTS + i * SHOT_BYTES;
        if (guest_u32(s + SHOT_USED)) continue;
        for (uint32_t n = 0; n < SHOT_BYTES; n += 4u) put_u32(s + n, 0);
        put_u32(s + SHOT_USED, 1);
        put_u32(s + SHOT_SIDE, side);
        put_u32(s + SHOT_KIND, kind);
        put_u32(s + SHOT_LIFE, (uint32_t)arms[side].shot[kind][LIFE]);
        put_u32(s + SHOT_OWNER, player);
        put_u32(s + SHOT_TARGET, guest_u32(player + PLAYER_OPPONENT));
        return s;
    }
    return 0;
}

/* A shot's hit is a move of its own: the one that fired it, with the shot's values. After most hits nothing touches
 * the victim for six frames, so what comes in a row has to say that the next one counts. */
static void make_entries(unsigned side, unsigned kind, uint32_t player) {
    const int32_t *k = arms[side].shot[kind];
    int32_t safe = k[EVERY] > 0 ? k[EVERY] - 1 : k[COUNT] > 1 ? 1 : 6;
    uint32_t running = guest_u32(guest_u32(player + PLAYER_MOVE));
    for (int blast = 0; blast < 2; blast++) {
        uint32_t e = entry_of(side, kind, blast);
        for (uint32_t i = 0; i < MOVE_BYTES; i += 4u) put_u32(e + i, guest_u32(running + i));
        uint32_t flags = guest_u32(e) & ~4u;
        put_u32(e, k[HEAVY] ? flags | 4u : flags);
        put_u8(e + 5u, (uint8_t)(int8_t)(blast ? k[BLAST_DAMAGE] : k[DAMAGE]));
        put_u16(e + 8u, (uint16_t)(k[WAY] == WAY_ARC && !blast ? 0 : k[PUSH]));     /* lightning holds him */
        put_u16(e + 0x0Eu, (uint16_t)(safe > 6 ? 6 : safe));
        put_u16(e + 0x16u, (uint16_t)(blast ? k[BLAST_REACTION] : k[REACTION]));
        put_u8(e + 0x1Au, (uint8_t)k[LEVEL]);
        put_u32(e + 0x10u, 0);
    }
}

/* Where it leaves from and which way. A gun that points nearly along the line between the two points at the opponent;
 * one whose muzzle is past him already fires from the hand. */
static int muzzle(psx_cpu *c, unsigned side, const int32_t *k, uint32_t player, vec *at, vec *way) {
    vec from, line, to, victim = body_place(c, guest_u16(guest_u32(player + PLAYER_OPPONENT) + PLAYER_SIDE) & 1u);
    if (!joint_place(side, (uint32_t)k[JOINT], at) && !joint_place(side, 0x0Du, at)) return 0;
    line = sub(victim, body_place(c, side));
    line.y = 0;
    line = unit(line, (vec){0, 0, 1});
    for (int near = 0; near < 2; near++) {
        to = sub(victim, *at);
        to.y = 0;
        to = unit(to, line);
        if (to.x * line.x + to.z * line.z > 0.5) break;
        if (near || !joint_place(side, 0x0Du, at)) to = line;
    }
    *way = to;
    if (k[FROM] && joint_place(side, (uint32_t)k[FROM], &from)) {
        vec tip;
        if (!joint_place(side, (uint32_t)k[JOINT], &tip)) return 1;
        vec barrel = unit(sub(tip, from), to), flat = unit((vec){barrel.x, 0, barrel.z}, to);
        double pitch = barrel.y, ahead = flat.x * line.x + flat.z * line.z;
        if (fabs(pitch) < 0.25) pitch = 0;              /* 14 degrees */
        if (ahead > 0.85) flat = to;                    /* 32 degrees */
        double level = sqrt(1.0 - pitch * pitch);
        *way = (vec){flat.x * level, pitch, flat.z * level};
    }
    return 1;
}

static vec turned(vec way, double angle) {
    double s = sin(angle), o = cos(angle);
    return (vec){way.x * o + way.z * s, way.y, way.z * o - way.x * s};
}

static void launch(psx_cpu *c, unsigned side, unsigned kind, uint32_t player, int32_t number) {
    const int32_t *k = arms[side].shot[kind];
    int32_t other[FIELDS];
    if (k[FLAGS] & SHOT_IN_TURN && number & 1) {        /* one arm after the other */
        memcpy(other, k, sizeof other);
        other[JOINT] = k[JOINT] == 0x0D ? 0x10 : 0x0D;
        other[FROM] = k[FROM] == 0x0C ? 0x0F : k[FROM] == 0x0F ? 0x0C : k[FROM];
        k = other;
    }
    vec at, way, still = {0, 0, 0};
    if (!muzzle(c, side, k, player, &at, &way)) return;
    make_entries(side, kind, player);
    double fan = k[FAN] * 6.283185307179586 / 4096.0;
    if (k[EVERY]) way = turned(way, fan * chance(side));
    else way = turned(way, fan * (number - (k[COUNT] - 1) / 2.0));
    if (number == 0 || k[EVERY]) {
        motk_sounds_play(side, k[SOUND_FIRE]);
        if (k[GLOW] && !(k[FLAGS] & SHOT_NO_FLASH)) puff(c, side, 0, at, still, k[GLOW_SIZE] * 3, -0x180, 4, (uint32_t)k[GLOW]);
    }
    uint32_t shot = new_shot(side, kind, player);
    if (!shot) return;
    if (k[WAY] == WAY_BLAST) {
        at = add(at, times(way, k[SPEED]));
        put_vec(shot + SHOT_SPEED, times(way, 512.0));
        land(c, shot, at, 0);
        end_shot(shot);
        return;
    }
    vec speed = times(way, k[SPEED]);
    speed.y += k[LIFT];
    put_vec(shot + SHOT_PLACE, at);
    put_vec(shot + SHOT_SPEED, speed);
    int bolt = k[LENGTH] > 0;
    uint32_t first = k[IMAGE] < 0 ? 0 : new_sprite(c, side, (unsigned)k[IMAGE], bolt ? 4u : 0x1008u, NATIVE_SHOT, shot);
    if (!first) { end_shot(shot); return; }
    put_u32(shot + SHOT_SPRITES, first);
    put_vec(first + 8u, at);
    if (bolt) {
        uint32_t second = new_sprite(c, side, (unsigned)k[IMAGE], 4u, NATIVE_HELD, shot);
        if (!second) { end_shot(shot); return; }
        put_u32(shot + SHOT_SPRITES + 4u, second);
    } else {
        size_sprite(first, side, (unsigned)k[IMAGE], k[WIDTH] * 2);
    }
    if (k[GLOW] && k[GLOW_SIZE]) {
        uint32_t glow = new_sprite(c, side, 0, 0x0008u, NATIVE_HELD, shot);
        if (glow) {
            size_sprite(glow, side, 0, k[GLOW_SIZE] * 2);
            tint(glow, (uint32_t)k[GLOW], 0.6);
            put_u32(shot + SHOT_SPRITES + 8u, glow);
        }
    }
    draw_shot(shot, side, k, at, speed, 0);
}

/* Lightning: from the hands to the opponent's chest, another way every frame. The strips face the camera, which looks
 * across the line between the two. */
static void arc(psx_cpu *c, unsigned side, unsigned kind, uint32_t player, uint32_t shot, int32_t age) {
    const int32_t *k = arms[side].shot[kind];
    uint32_t victim = guest_u32(player + PLAYER_OPPONENT);
    vec to = chest_place(c, guest_u16(victim + PLAYER_SIDE) & 1u);
    unsigned hands = k[FLAGS] & SHOT_BOTH_HANDS ? 2u : 1u, pieces = ARC_QUADS / hands;
    double reach = k[RADIUS] * (guest_u32(shot + SHOT_STATE) == STICKS ? 1.4 : 1.0);    /* whom it has, it keeps */
    put_u32(shot + SHOT_FED, frames_now());
    for (unsigned h = 0; h < hands; h++) {
        vec from, at;
        if (!joint_place(side, h ? (uint32_t)k[FROM] : (uint32_t)k[JOINT], &from)) return;
        vec way = sub(to, from);
        double far = length(way);
        way = unit(way, (vec){0, 0, 1});
        if (far > reach) far = reach;                   /* it does not get to him */
        vec depth = unit(cross(way, (vec){0, 1, 0}), (vec){1, 0, 0}), up = {0, 0.5, 0};
        double bend = chance(side) * far * 0.05;        /* the whole of it swings, and each piece strays */
        at = from;
        for (unsigned i = 0; i < pieces; i++) {
            uint32_t s = guest_u32(shot + SHOT_SPRITES + 4u * (h * pieces + i));
            double end = (double)(i + 1u) / pieces, stray = i + 1u < pieces ? far * 0.045 : far * 0.015;
            vec next = add(from, times(way, far * end));
            next = add(next, times(up, bend * sin(end * 3.141592653589793) * 2.0 + chance(side) * stray * 2.0));
            next = add(next, times(depth, chance(side) * stray));
            if (s) {                                    /* none for a power that shows on the victim only */
                vec d = sub(next, at), flat = {d.x, d.y * 2.0, d.z}, w = unit(cross(flat, depth), up);
                w.y *= 0.5;
                strip(s, at, next, w, k[WIDTH] * (0.8 + 0.2 * chance(side)));
                show(s, side, (unsigned)k[IMAGE], ((unsigned)age + i) % arms[side].image[k[IMAGE]].frames);
                tint(s, 0x808080u, 1.0 + 0.5 * chance(side));
            }
            at = next;
        }
        if (k[GLOW] && k[GLOW_SIZE]) {
            puff(c, side, 0, from, (vec){0, 0, 0}, k[GLOW_SIZE], 0, 2, (uint32_t)k[GLOW]);
            if (far < reach) puff(c, side, 0, to, (vec){0, 0, 0}, k[GLOW_SIZE] * 2, 0, 2, (uint32_t)k[GLOW]);
        }
    }
    if (age % (k[EVERY] > 0 ? k[EVERY] : 8) == 1) {
        vec from;
        joint_place(side, (uint32_t)k[JOINT], &from);
        vec way = sub(to, from);
        if (length(way) <= reach) {
            int last = age + k[EVERY] >= k[LIFE];
            if (strikes(c, shot, to, times(unit(way, (vec){0, 0, 1}), 256.0), 0x100, entry_of(side, kind, last))) {
                put_u32(shot + SHOT_STATE, STICKS);
                puff(c, side, k[BURST] >= 0 ? k[BURST] : 0, to, (vec){0, 0, 0}, k[BURST_SIZE], 0, 6, (uint32_t)k[GLOW]);
            }
        }
    }
}

/* The routine of a move that shoots: a0 the animation's state, a1 the player, every frame while the move runs and
 * the answer is 0. The animation says when, with a mark on a joint. */
static void shoot(psx_cpu *c, uint32_t player) {
    unsigned side = guest_u16(player + PLAYER_SIDE) & 1u;
    uint32_t t = memory(side) + TRIGGER, now = frames_now();
    uint32_t kind = motk_moves_shot(side, guest_u32(guest_u32(player + PLAYER_MOVE)));
    c->r[2] = 1;
    if (kind >= arms[side].shots) return;
    if (now > guest_u32(t + TRIGGER_CLOCK) + 1u) {      /* a new move */
        put_u32(t + TRIGGER_LEFT, (uint32_t)-1);
        put_u32(t + TRIGGER_KIND, kind);
        put_u32(t + TRIGGER_SHOT, 0);
    }
    put_u32(t + TRIGGER_CLOCK, now);
    kind = guest_u32(t + TRIGGER_KIND);
    const int32_t *k = arms[side].shot[kind];
    int32_t left = guest_s32(t + TRIGGER_LEFT);
    c->r[2] = 0;
    if (left < 0) {
        if (!motk_moves_mark(side)) return;
        uint32_t power = ADDR_POWER + side * 24u;
        if (k[POWER] && guest_s32(power) < k[POWER] * 16) {
            if (!k[POOR]) { motk_sounds_play(side, k[SOUND_EMPTY]); c->r[2] = 1; return; }
            kind = (uint32_t)k[POOR] - 1u;
            put_u32(t + TRIGGER_KIND, kind);
            k = arms[side].shot[kind];
        }
        if (k[POWER]) put_u32(power, guest_u32(power) - (uint32_t)k[POWER] * 16u);
        left = k[WAY] == WAY_ARC ? k[LIFE] : k[COUNT];
        put_u32(t + TRIGGER_WAIT, 0);
        if (k[WAY] == WAY_ARC) {
            make_entries(side, kind, player);
            uint32_t shot = new_shot(side, kind, player);
            for (unsigned i = 0; shot && k[IMAGE] >= 0 && i < ARC_QUADS; i++)
                put_u32(shot + SHOT_SPRITES + 4u * i, new_sprite(c, side, (unsigned)k[IMAGE], 4u, i ? NATIVE_HELD : NATIVE_SHOT, shot));
            put_u32(t + TRIGGER_SHOT, shot);
            motk_sounds_play(side, k[SOUND_FIRE]);
        }
    }
    if (k[WAY] == WAY_ARC) {
        uint32_t shot = guest_u32(t + TRIGGER_SHOT);
        if (shot && left > 0) arc(c, side, kind, player, shot, k[LIFE] - left);
        left--;
    } else {
        int32_t wait = guest_s32(t + TRIGGER_WAIT);
        while (left > 0 && wait <= 0) {
            launch(c, side, kind, player, k[COUNT] - left);
            left--;
            wait += k[EVERY];
        }
        put_u32(t + TRIGGER_WAIT, (uint32_t)(wait - 1));
    }
    put_u32(t + TRIGGER_LEFT, (uint32_t)(left > 0 ? left : 0));
    if (left > 0) return;
    if (k[FLAGS] & SHOT_AGAIN) put_u32(t + TRIGGER_LEFT, (uint32_t)-1);
    else c->r[2] = 1;
}

static void routine(psx_cpu *c, uint32_t address, uint32_t pc) {
    (void)address; (void)pc;
    shoot(c, c->r[5]);
}

uint32_t motk_shots_routine(unsigned number) {
    return number && number <= ROUTINE_COUNT ? NATIVE_ROUTINES + 4u * (number - 1u) : 0u;
}

void motk_shots_init(void) {
    psx_gpu_set_vram_2mb(1);
    for (unsigned i = 0; i < ROUTINE_COUNT; i++) psx_register_native(NATIVE_ROUTINES + 4u * i, routine);
    psx_register_native(NATIVE_SHOT, tick_shot);
    psx_register_native(NATIVE_PUFF, tick_puff);
    psx_register_native(NATIVE_HELD, held_by_shot);
    psx_register_native(NATIVE_RIBBON, tick_ribbon);
}
