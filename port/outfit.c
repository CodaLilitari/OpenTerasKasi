/* First update of a PLR. Each private overlay owns its material list,
 * impact pivots, animation trims and a flag for each instance. */
#include "overlay.h"
#include "reactions.h"
#include "position.h"
#include "joints.h"
#include "port_names.h"

struct outfit {
    uint16_t ready, materials, pivots;
};
static const struct outfit outfits[9] = {
    [SOLO]   = {0x7bc0, 0x7abc, 0x78c8},
    [ARDEN]  = {0x7000, 0x6e3c, 0x6c48},
    [CHEWIE] = {0x788c, 0x71ec, 0x6ff8},
    [THOK]   = {0x7d64, 0x655c, 0x6368},
    [HOAR]   = {0x777c, 0x7674, 0x7480},
    [LUKE]   = {0x7858, 0x7700, 0x750c},
    [FETT]   = {0x81b0, 0x80ac, 0x7eb8},
    [LEIA]   = {0x83c0, 0x8270, 0x807c},
    [VADER]  = {0x73b8, 0x72a4, 0x70b0}
};

struct trim { uint8_t clip, frames; };
static void shorten(ref f, const struct trim *cuts, int count) {
    for (int i = 0; i < count; ++i) trim_end(f, cuts[i].clip, 0, cuts[i].frames);
}

static void trim_animations(ref fighter, enum template_id id) {
    if (id == HOAR) trim_end(fighter, 111, 0, 12);
    if (id == THOK) {
        static const struct trim cuts[] = {
            {39,5}, {40,4}, {41,4}, {42,5}, {44,4}, {45,5}, {46,4}, {49,4},
            {50,4}, {51,3}, {52,3}, {53,6}, {54,6}, {55,4}, {56,3}, {59,2},
            {60,3}, {64,4}, {89,7}, {90,7}, {91,8}, {92,9}, {93,8}, {94,2}
        };
        shorten(fighter, cuts, sizeof cuts / sizeof *cuts);
    }
    if (id != CHEWIE && id != FETT) return;
    for (int i = 8; i < 10; ++i) trim_end(fighter, i, 0, 5);
    for (int i = 26; i < 38; ++i) trim_end(fighter, i, 0, i == 26 && id == CHEWIE ? 6 : 5);
    for (int i = 68; i < 71; ++i) trim_end(fighter, i, 0, 5);
    /* A second trim on 95 or 101 is intentional. Keep the original order. */
    if (id == CHEWIE) {
        static const struct trim cuts[] = {
            {39,5}, {40,5}, {41,5}, {42,5}, {43,5}, {44,5}, {45,7}, {46,8},
            {49,5}, {50,5}, {51,5}, {52,5}, {55,5}, {56,5}, {59,5}, {80,3},
            {81,5}, {130,5}, {131,5}, {95,5}, {93,5}, {101,5}, {125,5}, {79,3},
            {102,5}, {126,5}, {94,5}, {95,5}, {91,5}, {84,5}, {83,5}, {90,5},
            {92,5}, {105,5}, {21,1}, {23,1}, {96,1}, {162,5}
        };
        shorten(fighter, cuts, sizeof cuts / sizeof *cuts);
    } else {
        static const struct trim cuts[] = {
            {81,3}, {136,5}, {131,5}, {100,5}, {96,5}, {112,5}, {132,5},
            {101,5}, {89,5}, {106,5}, {101,5}, {84,5}, {83,5}, {128,5},
            {98,5}, {129,5}, {99,5}, {97,5}, {86,5}, {170,8}
        };
        shorten(fighter, cuts, sizeof cuts / sizeof *cuts);
    }
}

int outfit_ready(enum template_id id, int slot) {
    return *AT(int32_t, in_slot(0x80150000u + outfits[id].ready, slot)) != 0;
}

void outfit_apply(ref fighter, enum template_id id, int slot) {
    const struct outfit *o = &outfits[id];
    ref base = in_slot(0x80150000u, slot);
    if (id == LUKE) {
        trim_end(fighter, 113, 0, 12);
        trim_end(fighter, 121, 0, 30);
    }
    *AT(int32_t, base + o->ready) = 1;
    trim_animations(fighter, id);
    int side = AT(const struct fighter, fighter)->side;
    ref list = base + o->materials;
    if (id == LEIA && *AT(int32_t, base + 0x8a50)) list = base + 0x82a0;
    const int16_t *material = AT(const int16_t, list);
    for (; material[0] != -1; material += 2)
        joint_material(side, material[0], material[1]);
    const int32_t *p = AT(const int32_t, base + o->pivots);
    for (unsigned i = 0; i < 21; ++i, p += 6)
        if (p[0] > 0) joint_pivot(side, i, p + 1);
    fighter_modifiers(fighter);
}

void ch_outfit_a(ref fighter) { outfit_apply(fighter, CHEWIE, 0); }
void ch_outfit_b(ref fighter) { outfit_apply(fighter, CHEWIE, 1); }

void th_outfit_a(ref fighter) { outfit_apply(fighter, THOK, 0); }
void th_outfit_b(ref fighter) { outfit_apply(fighter, THOK, 1); }

void ho_outfit_a(ref fighter) { outfit_apply(fighter, HOAR, 0); }
void ho_outfit_b(ref fighter) { outfit_apply(fighter, HOAR, 1); }

void ls_outfit_a(ref fighter) { outfit_apply(fighter, LUKE, 0); }
void ls_outfit_b(ref fighter) { outfit_apply(fighter, LUKE, 1); }

void bf_outfit_a(ref fighter) { outfit_apply(fighter, FETT, 0); }
void bf_outfit_b(ref fighter) { outfit_apply(fighter, FETT, 1); }

void le_outfit_a(ref fighter) { outfit_apply(fighter, LEIA, 0); }
void le_outfit_b(ref fighter) { outfit_apply(fighter, LEIA, 1); }
