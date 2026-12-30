/* Weapon changes and the per-frame work in the fighter overlays.
 * The mirrored slot has its own command data, projectiles and timers. */
#include "overlay.h"
#include "materials.h"
#include "cloth.h"
#include "ring.h"
#include "arena.h"
#include "object.h"
#include "packets.h"
#include "texture.h"
#include "roster_api.h"
#include "animation.h"
#include "body.h"
#include "collision.h"
#include "joints.h"
#include "reactions.h"
#include "scene.h"
#include "sound.h"
#include "specials.h"
#include "timers.h"
#include "port_names.h"

struct weapon {
    uint16_t rows, buttons, blade;
    uint8_t draw, put_away, draw_clip, store_clip;
};
static const struct weapon gear[9] = {
    [SOLO]   = {0x75c4,0x76fc,     0,11,10,104,131},
    [CHEWIE] = {0x6d80,0x6e2c,     0,11,10, 80,118},
    [THOK]   = {0,0,0x7d60,0,0,0,0},
    [HOAR]   = {0x71b4,0x72b4,0x7780,11,12,137,138},
    [LUKE]   = {0x7208,0x7340,0x7830,11, 0,124,125},
    [FETT]   = {0x7ccc,0x7cec,     0,15,14, 81,130},
    [LEIA]   = {0x7dcc,0x7eb0,0x8450,11,12,135,136},
    [VADER]  = {0x6e38,0x6ee4,0x73a0,11, 0,118,119}
};

void weapon_table(struct fighter *f, enum template_id id, ref base, int armed) {
    ref table = base + gear[id].buttons;
    f->buttons_table = table + (armed ? 0x48 : 0);
    f->attacks = f->buttons_table + 0x18;
    f->movement = f->buttons_table + 0x30;
    f->starts = table + (armed ? 0xc0 : 0x90);
    f->stops = f->starts + 0x18;
    f->rows = base + gear[id].rows + (armed ? 16 : 0);
}

static void hold_weapon(struct fighter *f, int armed) {
    if (armed) {
        joint_clear(f->side, 17, 1);
        joint_clear(f->side, 20, 1);
        joint_set(f->side, 8192, 1);
    } else {
        joint_set(f->side, 17, 1);
        joint_set(f->side, 20, 1);
        joint_clear(f->side, 8192, 1);
    }
}

static void holster(struct joint *hand, struct joint *belt, int armed) {
    if (armed) {
        belt->marks |= 1;
        hand->marks &= ~1u;
    } else {
        belt->marks &= ~1u;
        hand->marks |= 1;
    }
}

static int32_t switch_weapon(ref fighter, enum template_id id, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    int direct = id == SOLO || id == FETT;
    struct joint *hand = NULL, *belt = NULL;
    if (id != HOAR && id != LEIA) {
        hand = AT(struct joint, joint_address(f->side, 17));
        belt = AT(struct joint, joint_address(f->side, 8192));
    }
    if (!joint_firing(f->side, 17)) return 0;
    int armed = !(f->flags & 0x8000);
    f->flags ^= 0x8000;
    if (direct) holster(hand, belt, armed);
    else hold_weapon(f, armed);
    weapon_table(f, id, base, armed);
    int voice = armed ? gear[id].draw : gear[id].put_away;
    if (voice) sound_play(f->side + 2, voice, 0, 0);
    if (!armed && gear[id].blade) effect_hide(*AT(const ref, base + gear[id].blade));
    return 1;
}

static int32_t change_clip(struct fighter *f, enum template_id id) {
    if (!(f->flags & 0x40000)) return 0;
    int saber = id == LUKE || id == VADER;
    int belt_first = id == HOAR || id == LEIA || saber;
    if (!belt_first) joint_address(f->side, 17);
    struct joint *belt = AT(struct joint, joint_address(f->side, 8192));
    ref tip = belt_first ? joint_address(f->side, 20) : 0;
    int storing = (belt->marks & 1) != 0;
    int row = storing ? gear[id].store_clip : gear[id].draw_clip;
    if (anim_priority(ADDRESS(f), f->moves + row * 76, 25, 1, 1)) {
        f->running = row;
        if (saber && storing) {
            struct joint *blade = AT(struct joint, tip);
            for (int i = 0; i < 3; i++) blade->proportions[i] = 1;
            sound_play(f->side + 2, 12, 0, 0);
        }
    }
    if (!(f->flags & 0x40000)) return 0;
    f->flags &= ~0x40000u;
    return f->flags;
}

static void choose_tactics(ref fighter, enum template_id id, int slot) {
    equip_ai(fighter, id, slot);
    if (!outfit_ready(id, slot)) outfit_apply(fighter, id, slot);
}

static void reset_blaster(struct fighter *f, enum template_id id, ref base) {
    ref ready = base + (id == SOLO ? 0x7bbc : id == CHEWIE ? 0x7888 : 0x81ac);
    if (!(f->flags & 0x800000) && *AT(int32_t, ready)) return;
    if (id == CHEWIE) hold_weapon(f, 0);
    else {
        struct joint *hand = AT(struct joint, joint_address(f->side, 17));
        struct joint *belt = AT(struct joint, joint_address(f->side, 8192));
        holster(hand, belt, 0);
    }
    f->flags &= ~0x8000u;
    *AT(int32_t, ready) = 1;
    weapon_table(f, id, base, 0);
    if (f->flags & 0x800000) {
        if (id == SOLO) projectiles_clear(base + 0x7bf4, 12);
        if (id == CHEWIE) projectiles_clear(base + 0x72c4, 16);
        if (id == FETT) {
            projectiles_clear(base + 0x8448, 12);
            projectiles_clear(base + 0x8898, 16);
        }
        f->flags &= ~0x800000u;
    }
}

static int32_t solo_tick(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    reset_blaster(f, SOLO, in_slot(0x80150000u, slot));
    choose_tactics(fighter, SOLO, slot);
    change_clip(f, SOLO);
    return 0;
}

static int32_t chewie_tick(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    struct joint *upper = AT(struct joint, joint_address(f->side, 8));
    struct joint *lower = AT(struct joint, joint_address(f->side, 7));
    joint_size(f->side, 7);
    joint_base(f->side, 7);
    if (f->flags & 0x800000)
        for (int i = 0; i < 3; ++i) upper->proportions[i] = lower->proportions[i] = 4096;
    reset_blaster(f, CHEWIE, base);
    choose_tactics(fighter, CHEWIE, slot);
    change_clip(f, CHEWIE);
    int32_t *breath = AT(int32_t, base + 0x7894);
    if ((unsigned)upper->proportions[0] - 4000 > 300) *breath = -*breath;
    for (int i = 0; i < 3; ++i) {
        upper->proportions[i] += *breath;
        lower->proportions[i] -= *breath;
    }
    upper->marks |= 0x400000;
    lower->marks |= 0x400000;
    return 0;
}

static void arden_release(ref fighter) {
    int side = AT(const struct fighter, fighter)->side;
    const uint8_t points[] = {13,12,17,18,19};
    struct joint *arm[5];
    for (int i = 0; i < 5; ++i) arm[i] = AT(struct joint, joint_address(side, points[i]));
    for (int i = 0; i < 5; ++i) {
        if (arm[i]->proportions[0] <= 4096) arm[i]->marks &= ~0x400000u;
        else {
            for (int j = 0; j < 3; ++j) arm[i]->proportions[j] -= 272;
            arm[i]->marks |= 0x400000;
        }
    }
}

static void arden_idle(ref fighter, int slot) {
    int side = AT(const struct fighter, fighter)->side;
    ref base = in_slot(0x80150000u, slot);
    int32_t *swing = AT(int32_t, base + 0x700c);
    int32_t *age = AT(int32_t, base + 0x7010);
    int32_t *speed = AT(int32_t, base + 0x7014);
    int32_t *duration = AT(int32_t, base + 0x7018);
    int16_t *a = AT(int16_t, base + 0x701c), *b = AT(int16_t, base + 0x7024);
    const int16_t *rest = AT(const int16_t, base + 0x1018);
    int16_t turn[3] = {rest[0] - *swing * 6, rest[1], rest[2]};
    for (int i = 17; i <= 19; ++i) joint_turn(side, i, turn);
    if (*age >= 31) {
        *age = 0;
        *swing = -*swing;
    }
    if (*speed) {
        int t = 32 / *speed;
        a[0] += *speed * 128;
        b[0] -= *speed * 128;
        if ((*duration)++ > (t < 0 ? -t : t)) *speed = 0;
        joint_turn(side, 12, a);
        joint_turn(side, 13, b);
    }
    if (!*speed && draw_int(100) < 2) {
        *speed = draw_int(100) >= 51 ? 1 : -1;
        *speed *= draw_int(2) + 1;
        *duration = 0;
        spark_at(side, 12, 4);
        spark_at(side, 13, 4);
        sound_play(side + 2, 11, 0, 96);
    }
}

static int32_t arden_tick(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    if (f->flags & 0x800000) {
        f->flags |= 0x8000;
        f->decide = 0;
        projectiles_clear(base + 0x70ec, 12);
        f->flags &= ~0x800000u;
    }
    equip_ai(fighter, ARDEN, slot);
    if (f->effect != base + 0x14e4) arden_release(fighter);
    if (!outfit_ready(ARDEN, slot)) {
        body_location(f->side);
        outfit_apply(fighter, ARDEN, slot);
    }
    if (f->flags & 0x4000) {
        sound_play(f->side + 2, 9, 0, 0);
        f->flags &= ~0x4000u;
    }
    if (!(f->flags & 0xa00)) arden_idle(fighter, slot);
    if (f->running == *AT(int32_t, base + 0x6f3c) || (int32_t)f->reaction[1] > 2048) {
        int joint = AT(const int32_t, base + 0x1000)[draw_int(5)];
        ref item = joint_particles(0x80083288u, 1, f->side, joint);
        if (draw_int(100) < 50 && item) {
            struct effect *e = AT(struct effect, item);
            e->scale = -e->scale;
        }
    }
    return 0;
}

static void jet(ref fighter, int32_t flying) {
    const struct fighter *f = AT(const struct fighter, fighter);
    ref point = joint_place(f->side, 8198);
    if (!flying && AT(const int32_t, point)[1] <= 1024) return;
    int frame = anim_position(fighter);
    if (!(frame & 7)) sound_play(f->side + 2, 10, 0, 64);
    if (flying || !(frame % 3)) particles(0x80082b88u, 3, point, f->mirrored);
}

static int32_t jetpack(ref pad, ref fighter) {
    jet(fighter, 1);
    const struct fighter *f = AT(const struct fighter, fighter);
    uint32_t down = AT(const struct pad_edges, pad)->down;
    body_rotate(f->side, 0, down & 8 ? 48 : down & 4 ? -48 : 0, 0);
    body_step(f->side, 0, 0, down & 0x2000 ? 256 : 196);
    if ((unsigned)f->running - 151 < 3) return 0;
    body_step(f->side, 0, 0, 0);
    return 1;
}

static int32_t plume(ref fighter, int slot) {
    const struct fighter *f = AT(const struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    *AT(int32_t, base + 0x7788) = 0;
    ref *plume = AT(ref, base + 0x878c);
    if (!*plume) {
        *plume = mark_joint_at(f->side, 0, 46);
        struct effect *e = AT(struct effect, *plume);
        if (e) {
            e->strength = 0;
            e->scale *= 4;
            ref where = joint_place(f->side, 8);
            if (where) particles(0x80081880u, 4, where, f->mirrored);
        }
    }
    return 1;
}

int32_t hs_swap_a(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, SOLO, 0); }
int32_t hs_swap_b(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, SOLO, 1); }
int32_t hs_update_a(ref fighter) { return solo_tick(fighter, 0); }
int32_t hs_update_b(ref fighter) { return solo_tick(fighter, 1); }

int32_t ch_swap_a(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, CHEWIE, 0); }
int32_t ch_swap_b(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, CHEWIE, 1); }
int32_t ch_update_a(ref fighter) { return chewie_tick(fighter, 0); }
int32_t ch_update_b(ref fighter) { return chewie_tick(fighter, 1); }

int32_t ho_swap_a(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, HOAR, 0); }
int32_t ho_swap_b(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, HOAR, 1); }
int32_t ho_plume_a(ref owner, ref fighter) { (void)owner; return plume(fighter, 0); }
int32_t ho_plume_b(ref owner, ref fighter) { (void)owner; return plume(fighter, 1); }

int32_t ls_swap_a(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, LUKE, 0); }
int32_t ls_swap_b(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, LUKE, 1); }

int32_t bf_swap_a(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, FETT, 0); }
int32_t bf_swap_b(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, FETT, 1); }
void bf_jet_a(ref fighter, int32_t flying) { jet(fighter, flying); }
void bf_jet_b(ref fighter, int32_t flying) { jet(fighter, flying); }
int32_t bf_steer_a(ref pad, ref fighter) { return jetpack(pad, fighter); }
int32_t bf_steer_b(ref pad, ref fighter) { return jetpack(pad, fighter); }

int32_t le_swap_a(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, LEIA, 0); }
int32_t le_swap_b(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, LEIA, 1); }

int32_t dv_swap_a(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, VADER, 0); }
int32_t dv_swap_b(ref pad, ref fighter) { (void)pad; return switch_weapon(fighter, VADER, 1); }

int32_t al_update_a(ref fighter) { return arden_tick(fighter, 0); }
int32_t al_update_b(ref fighter) { return arden_tick(fighter, 1); }
void al_release_a(ref fighter) { arden_release(fighter); }
void al_release_b(ref fighter) { arden_release(fighter); }
void al_idle_a(ref fighter) { arden_idle(fighter, 0); }
void al_idle_b(ref fighter) { arden_idle(fighter, 1); }

/* The trail connects the current edge to its previous two endpoints. */
static int32_t endpoints(struct quad *face, const ref ends[2]) {
    const int32_t *top = AT(const int32_t, ends[0]), *tip = AT(const int32_t, ends[1]);
    for (int i = 0; i < 3; i++) {
        face->corner[1][i] = top[i];
        face->corner[3][i] = tip[i];
    }
    return tip[2];
}

int32_t weapon_trail(ref trail) {
#ifndef SPY_REPLAY
    motk_saber_colour(trail);
#endif
    struct effect *e = AT(struct effect, trail);
    struct quad *face = AT(struct quad, e->face);
    const ref *ends = AT(const ref, e->source);
    effect_uv(trail + 0x38, e->face);
    for (int i = 0; i < 3; i++) {
        face->corner[0][i] = face->corner[1][i];
        face->corner[2][i] = face->corner[3][i];
    }
    return endpoints(face, ends);
}

void light_set(int32_t side, const int16_t rgb[3]) {
    for (int i = 0; i < 3; i++) g_light_colors[side][i] = rgb ? rgb[i] : 0;
}

struct blade {
    uint16_t installed, ends, animation;
};
static const struct blade edge[9] = {
    [THOK]  = {0x7d5c, 0x7d94, 0},
    [HOAR]  = {0x7778, 0x8790, 0},
    [LUKE]  = {0x782c, 0x7aac, 0x7a20},
    [LEIA]  = {0x83bc, 0x8a48, 0x83c4},
    [VADER] = {0x739c, 0x7898, 0x780c}
};
struct colour_cycle {
    ref next, source;
    struct {
        int16_t first, last, repeat, pad;
        int32_t position, speed;
        uint32_t flags;
    } range[4];
    uint32_t active;
    struct small_clut palette;
};

static void setup_cycle(ref animation, struct surface *s, ref model) {
    struct colour_cycle *a = AT(struct colour_cycle, animation);
    clut_translucent(s->palette);
    clut_read(s->palette, &a->palette);
    a->source = animation + 0x5c;
    for (int i = 0; i < 2; i++) {
        a->range[i].first = i ? 10 : 1;
        a->range[i].last = i ? 15 : 2;
        a->range[i].repeat = 0;
        a->range[i].position = a->range[i].first * 4096;
        a->range[i].speed = 3072;
        a->range[i].flags |= 2;
    }
    a->active |= 3;
    s->page = page_blend(s->page, 1);
    s->blended = 1;
    apply_surface(ADDRESS(s), model, 0);
    apply_surface(ADDRESS(s), model, 1);
}

static struct face_group *first_group(const struct joint *joint) {
    return AT(struct face_group, AT(const struct surface, joint->surface)->groups);
}

static void blade_setup(ref fighter, enum template_id id, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    struct joint *blade = NULL;
    ref model = 0;
    if (id == THOK) {
        f->flags |= 0x8000;
    } else {
        struct joint *hand = AT(struct joint, joint_address(f->side, 17));
        joint_address(f->side, 8192);
        if (edge[id].animation) {
            blade = AT(struct joint, joint_address(f->side, 20));
            model = joint_model(f->side, 20);
            first_group(hand)->flags |= 0x6000;
            first_group(blade)->flags |= 0x6000;
            if (id != LUKE) first_group(blade)->flags &= ~0x200u;
            if (id != LEIA) {
                for (int i = 0; i < 3; i++) blade->proportions[i] = 1;
                blade->marks |= 0x400000;
            }
        }
        hold_weapon(f, 0);
        f->flags &= ~0x8000u;
    }
    *AT(int32_t, base + edge[id].installed) = 1;
    if (blade) setup_cycle(base + edge[id].animation, AT(struct surface, blade->surface), model);

    ref *ends = AT(ref, base + edge[id].ends);
    ends[0] = joint_place(f->side, 17);
    ends[1] = joint_place(f->side, 19);
    int page = id == LUKE || id == VADER;
    int index = id == VADER ? 12 : 10;
    if (id == LUKE) {
        if (*AT(int32_t, base + 0x79f0)) index++;
        if (*AT(int32_t, base + 0x79f4)) index += 3;
    }
    ref sheet = effect_sheet(page);
    ref item = effect_take(4);
    *AT(ref, base + gear[id].blade) = item;
    struct effect *e = AT(struct effect, item);
    struct quad *face = AT(struct quad, e->face);
    quad_page(e->face, g_effect_pages[page]);
    SetSemiTrans(face->packet[0], 1);
    SetSemiTrans(face->packet[1], 1);
    SetShadeTex(face->packet[0], 0);
    SetShadeTex(face->packet[1], 0);
    effect_blend(item, 1);
    e->texture = sheet + index * 48;
    quad_palette(e->face, *AT(int32_t, e->texture + 0x24));
    e->tick = FUNCTION(weapon_trail);
    e->life = e->first = 1;
    e->last = 15;
    e->phase = 4096;
    e->rate = 4915;
    e->kind = index + page * 25;
    e->frame = e->kind * 4096;
    e->end = e->kind + 1;
    e->loops = e->speed = 0;
    e->mapping = ADDRESS_g_effect_map;
    int narrow = id == HOAR || id == LEIA;
    e->w = narrow ? 12 : 16;
    e->h = narrow ? 44 : 64;
    e->source = ADDRESS(ends);
    e->layers |= 1;
    effect_hide(item);
    endpoints(face, ends);
}

void ls_edge_a(ref fighter) { blade_setup(fighter, LUKE, 0); }
void ls_edge_b(ref fighter) { blade_setup(fighter, LUKE, 1); }

void dv_edge_a(ref fighter) { blade_setup(fighter, VADER, 0); }
void dv_edge_b(ref fighter) { blade_setup(fighter, VADER, 1); }

void le_edge_a(ref fighter) { blade_setup(fighter, LEIA, 0); }
void le_edge_b(ref fighter) { blade_setup(fighter, LEIA, 1); }

void th_edge_a(ref fighter) { blade_setup(fighter, THOK, 0); }
void th_edge_b(ref fighter) { blade_setup(fighter, THOK, 1); }

void ho_edge_a(ref fighter) { blade_setup(fighter, HOAR, 0); }
void ho_edge_b(ref fighter) { blade_setup(fighter, HOAR, 1); }

static void hood_swing(ref fighter, int slot) {
    const struct fighter *f = AT(const struct fighter, fighter);
    const int32_t *delta = AT(const int32_t, joint_previous(f->side, 0));
    int16_t neck = *AT(const int16_t, joint_base(f->side, 10));
    int16_t *turn = AT(int16_t, in_slot(0x801579e4u, slot));
    int16_t target = -50 + 5 * (delta[0] + delta[2]) - 50 * delta[1];
    if (f->flags & 0x80) target += 300;
    if (target < 100) target = 100;
    if (target > 1100) target = 1100;
    target -= neck;
    if (neck >= -1000 && neck <= 1000) joint_clear(f->side, 8194, 1);
    else joint_set(f->side, 8194, 1);
    turn[0] += (target - turn[0]) / 10;
    turn[2] += -turn[2] / 10;
    joint_scale(f->side, 8194, turn);
}

static void swing_saber(struct fighter *f, enum template_id id, ref base, ref trail) {
    int side = f->side;
    struct joint *blade = AT(struct joint, joint_address(side, 20));
    effect_queue(base + edge[id].animation);
    if (blade->proportions[0] >= 4096) {
        blade->marks &= ~0x400000u;
        effect_show(trail);
    } else {
        for (int i = 0; i < 3; ++i) blade->proportions[i] += 204;
        blade->marks |= 0x400000;
    }
    int motion = radius3(blade->last);
    if (motion < 16) effect_hide(trail);
    int32_t *previous = AT(int32_t, base + (id == LUKE ? 0x79ec : 0x76d8));
    int delta = motion - *previous;
    if (delta > 512 || delta < -512) sound_play(side + 2, 13, 0, 64);
    *previous = motion;
    if (draw_int(100) < 3) sound_play(side + 2, 13, 0, 0);
    if (f->flags & 0x4000) {
        int other = AT(const struct fighter, f->rival)->character & 15;
        sound_play(side + 2, 14, 0, 0);
        f->flags &= ~0x4000u;
        if (other == LUKE || other == VADER) flash_screen(base + 0x1000);
    }
    if (blade->proportions[0] >= 1025) {
        ref light = joint_place(side, 19);
        ref here = joint_place(side, 0);
        ref there = joint_place(side ^ 1, 0);
        ref tint = base + 0x73a4;
        if (id == LUKE) {
            tint = base + (*AT(int32_t, base + 0x79f0) ? 0x783c :
                           *AT(int32_t, base + 0x79f4) ? 0x7844 : 0x7834);
        }
        hit_light(side, light, here, tint);
        hit_light(side ^ 1, light, there, tint);
    }
}

static void reset_blade(struct fighter *f, enum template_id id, ref base) {
    int saber = id == LUKE || id == VADER;
    if (saber) f->flags &= ~0x8000u;
    hold_weapon(f, 0);
    weapon_table(f, id, base, 0);
    ref trail = *AT(ref, base + gear[id].blade);
    if (trail) effect_hide(trail);
    if (saber) {
        light_set(0, NULL);
        light_set(1, NULL);
    }
    if (id == LUKE) projectiles_clear(base + 0x785c, 4);
    if (id == LEIA) projectiles_clear(base + 0x8488, 16);
    if (id == HOAR) {
        projectiles_clear(base + 0x77bc, 16);
        projectiles_clear(base + 0x7d7c, 28);
    }
    f->flags &= ~0x800000u;
    if (id == VADER) *AT(int32_t, base + 0x76dc) = draw_int(30);
}

static int32_t blade_tick(ref fighter, enum template_id id, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    int32_t *size = AT(int32_t, base + 0x6644);
    if (f->flags & 0x800000) {
        if (id != THOK) reset_blade(f, id, base);
        else {
            f->flags &= ~0x800000u;
            projectiles_clear(base + 0x6654, 64);
            f->flags |= 0x8000;
            if (!match_result()) {
                ref model = component(fighter, PART_MODEL);
                for (int i = 0; i < 3; i++) AT(int32_t, model + 0x30)[i] = size[i] = 2335;
                f->speed = size[0];
            }
        }
    }
    if (!*AT(int32_t, base + edge[id].installed)) blade_setup(fighter, id, slot);
    if (id == LUKE && *AT(int32_t, base + 0x79f4)) hood_swing(fighter, slot);
    choose_tactics(fighter, id, slot);
    if (id == VADER) {
        int32_t *breath = AT(int32_t, base + 0x76dc);
        if (f->flags & 0x10000) ++*breath;
        if ((*breath)++ >= 91) {
            sound_play(f->side + 2, 7, 0, 64);
            *breath = 0;
        }
    }
    if (id == LEIA) {
        if (*AT(int32_t, base + 0x8a50)) {
            for (int i = 8194; i <= 8196; ++i) joint_set(f->side, i, 1);
        } else if (f->flags & 0x400) joint_set(f->side, 8194, 1);
        else joint_clear(f->side, 8194, 1);
        if (!*AT(int32_t, base + 0x8458)) leia_init(fighter, slot);
        leia_swing(fighter, slot);
    }
    if (f->flags & 0x8000) {
        ref trail = *AT(ref, base + gear[id].blade);
        if (id == LUKE || id == VADER) swing_saber(f, id, base, trail);
        else {
            if (f->flags & 0x10000) effect_show(trail);
            else effect_hide(trail);
            if (f->flags & 0x4000) {
                sound_play(f->side + 2, 10, 0, 0);
                f->flags &= ~0x4000u;
            }
            if (id == LEIA) effect_queue(base + edge[id].animation);
        }
    }
    if (id == THOK) {
        if (*size >= 3072) {
            ref hand = joint_place(f->side, 13);
            ref at = joint_place(f->side, 8);
            if (draw_int(100) < 10) hit_light(f->side, hand, at, base + 0x1038);
            int32_t *time = AT(int32_t, base + 0x7d68);
            if (*time == 32) particles(0x80082c30u, 6, at, f->mirrored);
            *time = (*time + 1) & 63;
        }
        return 0;
    }
    int32_t result = change_clip(f, id);
    if (id == HOAR) {
        ref *effect = AT(ref, base + 0x878c);
        if (*effect && (uint32_t)(f->running - 117) >= 3) {
            ref at = joint_place(f->side, 8);
            effect_discard(*effect);
            particles(0x80081880u, 4, at, f->mirrored);
            *effect = 0;
        }
        return 0;
    }
    if (id == VADER) {
        if (!*AT(int32_t, base + 0x73bc)) vader_init(fighter, slot);
        cape_update(fighter, id, slot);
        return 0;
    }
    return result;
}

static int32_t fett_tick(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    reset_blaster(f, FETT, base);
    if (f->running != 121) *AT(int32_t, base + 0x81a8) = 0;
    int32_t *ready = AT(int32_t, base + 0x81b4);
    if (!*ready) {
        struct joint *j = AT(struct joint, joint_address(f->side, 8194));
        first_group(j)->flags |= 0x4000;
        *ready = 1;
    }
    cape_update(fighter, FETT, slot);
    choose_tactics(fighter, FETT, slot);
    change_clip(f, FETT);
    jet(fighter, 0);
    if (!(f->flags & 0x8000)) {
        int angle = *AT(int16_t, joint_base(f->side, 7));
        int16_t turn[3] = {-angle,0,angle};
        joint_scale(f->side, 8192, turn);
    }
    return 0;
}

int32_t ho_tick_a(ref fighter) { return blade_tick(fighter, HOAR, 0); }
int32_t ho_tick_b(ref fighter) { return blade_tick(fighter, HOAR, 1); }

int32_t th_tick_a(ref fighter) { return blade_tick(fighter, THOK, 0); }
int32_t th_tick_b(ref fighter) { return blade_tick(fighter, THOK, 1); }

int32_t dv_tick_a(ref fighter) { return blade_tick(fighter, VADER, 0); }
int32_t dv_tick_b(ref fighter) { return blade_tick(fighter, VADER, 1); }

int32_t ls_tick_a(ref fighter) { return blade_tick(fighter, LUKE, 0); }
int32_t ls_tick_b(ref fighter) { return blade_tick(fighter, LUKE, 1); }

int32_t le_tick_a(ref fighter) { return blade_tick(fighter, LEIA, 0); }
int32_t le_tick_b(ref fighter) { return blade_tick(fighter, LEIA, 1); }

int32_t bf_tick_a(ref fighter) { return fett_tick(fighter, 0); }
int32_t bf_tick_b(ref fighter) { return fett_tick(fighter, 1); }

void ls_hood_a(ref fighter) { hood_swing(fighter, 0); }
void ls_hood_b(ref fighter) { hood_swing(fighter, 1); }
