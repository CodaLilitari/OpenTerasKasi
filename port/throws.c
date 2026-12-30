/* Every PLR has a paired throw callback. Both animations come from
 * the thrower's table, even when the target uses a different skeleton. */
#include "overlay.h"
#include "animation.h"
#include "commands.h"
#include "position.h"
#include "sound.h"
#include "port_names.h"

struct pair { uint8_t actor, victim, next_actor, next_victim; };
struct throws {
    uint16_t offsets, reach;
    struct pair first, second;
};
static const struct throws styles[9] = {
    [SOLO]   = {0x7b60, 512, { 79, 80,  0,  0}, {126,127,  0,  0}},
    [ARDEN]  = {0x6ee4, 640, {108,119,  0,  0}, {144,146,145,147}},
    [CHEWIE] = {0x726c, 512, {138,139,  0,  0}, { 88,116,  0,  0}},
    [THOK]   = {0x65fc, 512, {114,115,  0,  0}, { 82,107,  0,  0}},
    [HOAR]   = {0x7718, 512, {132,134,133,  0}, {129,131,130,  0}},
    [LUKE]   = {0x77d4, 512, { 93,123,  0,  0}, { 79, 80,  0,  0}},
    [FETT]   = {0x814c, 512, { 79, 80,  0,  0}, {126,127,  0,  0}},
    [LEIA]   = {0x8360, 512, {131,132,  0,  0}, { 90,125,  0,  0}},
    [VADER]  = {0x7344, 384, {152,151,  0,  0}, {152,151,  0,  0}}
};

static int play_pair(struct fighter *f, struct pair p, int16_t reach) {
    int16_t displacement[3] = {0, 0, reach};
    int side = f->side;
    body_aim(side ^ 1, side);
    body_aim(side, side ^ 1);
    throw_align(side, displacement);
    if (!anim_priority(ADDRESS(f), f->moves + p.actor * 76, 45, 0, 0)) return 0;
    if (!anim_priority(f->rival, f->moves + p.victim * 76, 45, 0, 0)) return 0;
    if (p.next_actor) anim_append(ADDRESS(f), f->moves + p.next_actor * 76);
    if (p.next_victim) anim_append(f->rival, f->moves + p.next_victim * 76);
    return 1;
}

static int32_t try_pair(ref pad, ref fighter, enum template_id id, int slot) {
    struct fighter *f = AT(struct fighter, fighter), *r = AT(struct fighter, f->rival);
    const struct throws *style = &styles[id];
    const struct pad_edges *keys = AT(const struct pad_edges, pad);
    uint32_t distance = *AT(const uint32_t, f->stats + 32) + *AT(const uint32_t, r->stats + 32);
    int32_t selected[2], arena;
    match_sides(&selected[0], &selected[1], &arena);
    int rival = selected[f->side ^ 1] & 15;
    int heavy = rival == CHEWIE || rival == VADER;
    ref base = in_slot(0x80150000u, slot);
    const int32_t *offsets = AT(const int32_t, base + style->offsets + rival * 8);
    int first = (keys->pressed & 0x50) == 0x50;
    int second = (keys->pressed & 0xa0) == 0xa0;
    if (g_distance < distance + style->reach) {
        if (id == CHEWIE) {
            if (heavy || first) {
                if (!(f->flags & 0x8000)) return play_pair(f, style->first, offsets[0]);
                second = 1;
            } else if (second && !(f->flags & 0x8000)) {
                if (play_pair(f, (struct pair){132,133,162,0}, offsets[1])) return 1;
                second = 0;
            }
            first = 0;
        } else if (id == HOAR && (heavy || !(f->flags & 0x8000))) {
            if (play_pair(f, (struct pair){86,116,0,0}, offsets[0])) return 1;
            first = second = 0;
        } else if (id == THOK && (heavy || (first && *AT(const int32_t, base + 0x6644) >= 2336))) {
            first = 0;
            second = 1;
        } else if (id == LEIA && first && (rival == LEIA || rival == ARDEN ||
                   (rival == LUKE && (selected[f->side ^ 1] & 0x20)))) {
            first = 0;
            second = 1;
        }
        if (first && play_pair(f, style->first, offsets[0])) {
            if (id == LEIA) r->flags |= 0x4000000;
            if (id == VADER) f->effect = base + 0x31d8;
            return 1;
        }
        if (second && play_pair(f, style->second, offsets[1])) {
            if (id == VADER) f->effect = base + 0x31d8;
            return 1;
        }
    } else if (id == CHEWIE && (heavy || first) && !(f->flags & 0x8000)) {
        return 0;
    }
    anim_challenge(fighter, f->moves + 68 * 76, 1, 1);
    f->effect = 0;
    return 0;
}

static int32_t choke(ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    int frame = anim_position(fighter);
    struct fighter *r = AT(struct fighter, f->rival);
    if (frame == 18 || frame == 31 || frame == 49) {
        ++r->hits;
        r->incoming = *AT(const ref, f->command);
        sound_play(f->side + 2, 15, 0, 0);
    }
    return f->running != 152;
}

static int32_t lift(ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    if ((unsigned)f->running - 129 < 4) {
        f->flags |= 0x10000000;
        return 0;
    }
    f->flags &= ~0x10000000u;
    return 1;
}

int32_t hs_throw_a(ref pad, ref fighter) { return try_pair(pad, fighter, SOLO, 0); }
int32_t hs_throw_b(ref pad, ref fighter) { return try_pair(pad, fighter, SOLO, 1); }

int32_t al_throw_a(ref pad, ref fighter) { return try_pair(pad, fighter, ARDEN, 0); }
int32_t al_throw_b(ref pad, ref fighter) { return try_pair(pad, fighter, ARDEN, 1); }

int32_t ch_throw_a(ref pad, ref fighter) { return try_pair(pad, fighter, CHEWIE, 0); }
int32_t ch_throw_b(ref pad, ref fighter) { return try_pair(pad, fighter, CHEWIE, 1); }

int32_t th_throw_a(ref pad, ref fighter) { return try_pair(pad, fighter, THOK, 0); }
int32_t th_throw_b(ref pad, ref fighter) { return try_pair(pad, fighter, THOK, 1); }

int32_t ho_throw_a(ref pad, ref fighter) { return try_pair(pad, fighter, HOAR, 0); }
int32_t ho_throw_b(ref pad, ref fighter) { return try_pair(pad, fighter, HOAR, 1); }

int32_t ls_throw_a(ref pad, ref fighter) { return try_pair(pad, fighter, LUKE, 0); }
int32_t ls_throw_b(ref pad, ref fighter) { return try_pair(pad, fighter, LUKE, 1); }

int32_t bf_throw_a(ref pad, ref fighter) { return try_pair(pad, fighter, FETT, 0); }
int32_t bf_throw_b(ref pad, ref fighter) { return try_pair(pad, fighter, FETT, 1); }

int32_t le_throw_a(ref pad, ref fighter) { return try_pair(pad, fighter, LEIA, 0); }
int32_t le_throw_b(ref pad, ref fighter) { return try_pair(pad, fighter, LEIA, 1); }

int32_t dv_throw_a(ref pad, ref fighter) { return try_pair(pad, fighter, VADER, 0); }
int32_t dv_throw_b(ref pad, ref fighter) { return try_pair(pad, fighter, VADER, 1); }

int32_t dv_lift_a(ref pad, ref fighter) { (void)pad; return lift(fighter); }
int32_t dv_lift_b(ref pad, ref fighter) { (void)pad; return lift(fighter); }
int32_t dv_choke_a(ref pad, ref fighter) { (void)pad; return choke(fighter); }
int32_t dv_choke_b(ref pad, ref fighter) { (void)pad; return choke(fighter); }
