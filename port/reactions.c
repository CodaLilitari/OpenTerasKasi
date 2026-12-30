/* US 2d8a4..2ee30. Reactions share a current strike and write their choice
 * of clip and its timing back into this fighter's private move table. */
#include "reactions.h"
#include "animation.h"
#include "body.h"
#include "collision.h"
#include "computer.h"
#include "joints.h"
#include "scene.h"
#include "sound.h"
#include "specials.h"
#include "timers.h"
#include "port_names.h"

static const struct move *strike(void) {
    return (const struct move *)port_ram(g_strike);
}

static int launched(const struct fighter *f) {
    ref active = *(const ref *)port_ram(f->command);
    return (((const struct move *)port_ram(active))->flags & 0x40000000u) != 0;
}

static ref clip(const struct fighter *f, int row) {
    return f->moves + row * sizeof(struct move);
}

static int high(const struct fighter *f) {
    return (f->hit_nodes & 0x4c00) || (f->hit_centers & 0x500);
}

static int middle(const struct fighter *f) {
    return (f->hit_nodes & 0xffffb393u) || (f->hit_centers & 0xfffffa93u);
}

static void clear_hits(struct fighter *f) {
    f->hits = f->hit_nodes = f->hit_centers = 0;
}

static void recoil(const struct fighter *f, int reverse) {
    body_recoil(f->side, strike()->push, strike()->friction, reverse);
}

static uint32_t recovery(int additional) {
    uint32_t duration = g_damage + additional;
    return (duration > 45 ? 45 : duration) * 512;
}

static void classify(uint32_t attacker) {
    const struct move *m = strike();
    g_damage = m->damage;
    if (g_damage < 0) {
        g_damage = -g_damage;
        g_hit_time = 1951;
        g_guard_time = 1487;
        g_impact_type = 0;
    } else {
        g_hit_time = g_guard_time = g_damage < 22 ? 671 : g_damage < 26 ? 895 : -1;
        g_impact_type = g_damage < 22 ? 2 : g_damage < 26 ? 1 : 0;
    }
    if (m->response != -1) g_impact_type = m->response;
    if (attacker & 0x30000000) {
        g_hit_time = 1951;
        g_impact_type = 0;
    }
}

void hits_touch(int32_t side) { g_hit_history[side].tick = g_clock; }
int32_t hits_count(int32_t side) { return g_hit_history[side].count; }

void hits_record(int32_t side, int32_t count, int32_t damage, uint32_t level) {
    struct hit_history *h = &g_hit_history[side];
    h->tick = g_clock;
    h->count += count;
    h->last = damage * count;
    h->total += h->last;
    /* At most nine characters of history plus the final tag. */
    size_t n = 0;
    while (n < 9 && h->tags[n]) ++n;
    if (n == 9) n = 0;
    if (level < 7) {
        const char *tag = (const char *)port_ram(g_level_tag[level]);
        while (n + 1 < sizeof h->tags && *tag) h->tags[n++] = *tag++;
    }
    h->tags[n] = 0;
}

static void record_hit(struct fighter *f) {
    const struct hit_history *h = &g_hit_history[f->side];
    hits_record(f->side, f->hits, g_damage, strike()->level);
    f->reaction[0] -= h->last * 16u;
    f->reaction[1] += h->last * 16u;
    f->safe_until = g_clock + strike()->impact * 512;
    if ((int32_t)f->reaction[1] > 4096) f->reaction[1] = 4096;
    int own = life(f->side), other = life(f->side ^ 1);
    if (own && other && round_centiseconds()) life_add(f->side, f->reaction[0]);
}

int32_t react_to_hit(ref fighter, ref rival) {
    struct fighter *f = AT(struct fighter, fighter), *r = AT(struct fighter, rival);
    if (f->incoming && (r->flags & 0x800)) {
        clear_hits(f);
        f->incoming = 0;
        return 1;
    }
    g_ranged = f->incoming != 0;
    g_strike = g_ranged ? f->incoming : f->hit_move;
    f->incoming = 0;
    g_hit_time = -1;
    g_impact_type = 2;
    f->reaction[0] = 0;
    if ((int32_t)f->hits <= 0 || !strike()->damage) {
        int stun = f->reaction[1], decay = stun / 192;
        stun -= decay >= 17 ? 12 : decay;
        f->reaction[1] = stun < 0 ? 0 : stun;
        if (stun > 3072) g_hit_history[f->side].tick = g_clock;
        return g_clock < f->safe_until;
    }

    ref root = joint_place(f->side, 0);
    g_damage = 0;
    if (g_clock < f->safe_until) {
        clear_hits(f);
        return 1;
    }
    if (!g_ranged && !(f->flags & 0x800) && ignore_contact(fighter, g_strike)) return 0;
    f->presses[0] = 0;
    if (f->flags & 0x2000000) f->flags &= ~0x3200000u;
    look_reset(f->side, 0x2000000);
    classify(r->flags);
    if (guard_hit(fighter, rival, g_damage)) {
        guard_sparks(fighter);
        return 0;
    }
    record_hit(f);
    if ((f->flags | r->flags) & 0x800) {
        sound_play(0, 13, 0, 0);
    } else if (life(f->side) <= 0 && !(f->flags & 0xc01) && !launched(f)) {
        hit_ko(fighter, rival);
    } else if ((int32_t)f->reaction[1] <= 3072 || !stagger(fighter)) {
        if (f->flags & 0x400) down_hit(fighter);
        else if ((f->flags & 1) || (r->flags & 0x10000000) || launched(f))
            air_hit(fighter, rival);
        else standing_hit(fighter);
    }

    /* Air and dizzy reactions can consume the contact before either
     * power meter or the per-joint counters get their turn. */
    count_nodes(fighter);
    f->reaction[2] += f->hits * (g_damage / 2);
    if (!(r->flags & 0x30000000) && !(strike()->flags & 4))
        r->reaction[2] += f->hits * g_damage;
    play_impact(fighter);
    f->hit_move = f->hit_point = 0;
    move_sound(f->side, 1, (int16_t)strike()->sounds);
    hit_light(f->side, f->hit_point, root, ADDRESS_g_hit_color);
    clear_hits(f);
    return 1;
}

void long_recoil(ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    clear_hits(f);
    f->flags &= ~0x4000u;
    recoil(f, 0);
    f->safe_until = g_clock + 46080;
}

int32_t guard_hit(ref fighter, ref rival, int32_t damage) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct fighter *r = AT(const struct fighter, rival);
    const struct mind *mind = AT(const struct mind, fighter + 0x17c);
    int automatic = (uint32_t)f->running < 2 && (mind->react == 1 || g_auto_block == 1);
    if (!(f->flags & 0x20) && !automatic && (uint32_t)f->running - 6 >= 5) return 0;
    if ((f->flags & 0xc11) || (r->flags & 0x800) || facing_away(fighter)) return 0;
    unsigned level = strike()->level;
    if (level == 4 || (int32_t)f->reaction[1] > 3072) return 0;
    int row;
    if (f->flags & 0x80) {
        if ((r->flags & 1) || level == 2 || level == 3) return 0;
        if (!(f->hit_nodes | f->hit_centers)) return 0;
        row = 10;
    } else {
        if (level == 1) return 0;
        if (middle(f)) row = 9;
        else if (high(f)) row = 8;
        else return 0;
    }

    AT(struct move, clip(f, row))->duration = g_guard_time;
    if (row == f->running) anim_restart(fighter);
    else {
        int mapped = *AT(const uint8_t, f->rows + row);
        if (!anim_interrupt(fighter, clip(f, mapped), 0, 1)) return 0;
    }
    recoil(f, 0);
    f->reaction[1] += f->hits * (damage * 8u);
    f->reaction[0] -= f->hits * damage;
    f->safe_until = g_clock + (strike()->impact >> 1) * 512;
    f->reaction[2] += f->hits * (damage / 2);
    clear_hits(f);
    return 1;
}

int32_t stagger(ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    if ((f->flags & 0xc01) || launched(f)) return 0;
    clear_hits(f);
    if (facing_away(fighter)) {
        if (anim_challenge(fighter, clip(f, 43), 0, 0)) {
            recoil(f, 0);
            f->safe_until = g_clock + 15360;
            f->flags |= 0x400;
        }
    } else if (g_hit_history[f->side].count < 5) {
        int row = f->running == 57 ? 58 : 57;
        if (!anim_force(fighter, clip(f, row), 0, 0)) return 0;
        recoil(f, 1);
        f->running = row;
        f->safe_until = g_clock + 4608;
        if (row == 57) anim_append(fighter, clip(f, 58));
        anim_append(fighter, clip(f, 59));
    } else {
        f->reaction[1] = 0;
        f->safe_until = g_clock + 15360;
    }
    return 1;
}

static int brief_hit(int move) { return (unsigned)move - 26 < 12; }

/* A negative result selects a fixed knockdown, with recovery measured
 * from damage instead of from the end of the animation. */
int32_t reaction_id(ref fighter, ref unused, int32_t lethal) {
    (void)unused;
    struct fighter *f = AT(struct fighter, fighter);
    const int32_t *root = (const int32_t *)port_ram(joint_place(f->side, 0));
    int forced = strike()->hit_sound, now = f->running;
    if (forced > 0 && !(f->flags & 0x401) && (!(f->flags & 0x80) || !brief_hit(forced))) {
        if (facing_away(fighter)) {
            if (!brief_hit(forced) && now != 50) {
                g_hit_time = -1;
                return 50;
            }
        } else if (forced != now && !(lethal && (unsigned)forced - 26 < 13)) {
            if (brief_hit(forced)) return forced;
            g_hit_time = -1;
            return -forced;
        }
    }
    if (facing_away(fighter)) {
        if (now == 11 || AT(const struct move, clip(f, now))->twist == 2048) {
            g_hit_time = -1;
            return lethal ? 43 : 40;
        }
        if (lethal) return 43;
        if (f->flags & 0x80) return now == 32 ? 31 : 32;
        return now == 29 ? 30 : 29;
    }
    if (lethal) return 49;
    if (now == 40) return -41;
    if (now == 41 || now == 45) return -40;
    if ((f->flags & 0x80) || (unsigned)now - 18 < 2 || (unsigned)now - 66 < 2 || root[1] < 350)
        return 33;
    if (high(f)) {
        if (now == 34) return 35;
        if (now == 26) return 34;
        if (f->hit_nodes & 0x800) return 35;
        return (f->hit_nodes & 0x4000) ? 34 : 26;
    }
    if (middle(f)) {
        if (now == 36) return 37;
        if (now == 27) return 36;
        if (f->hit_nodes & 2) return 37;
        return (f->hit_nodes & 0x10) ? 36 : 27;
    }
    return now == 28 ? 37 : 28;
}

void standing_hit(ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    int row = reaction_id(fighter, 0, 0);
    if (row < 0) {
        row = row == -39 ? 49 : -row;
        if (anim_force(fighter, clip(f, row), 1, 0)) f->running = row;
        f->recover_at = recovery(15);
        return;
    }
    AT(struct move, clip(f, row))->duration = g_hit_time;
    if (brief_hit(f->running) && (row == f->running || anim_elapsed(fighter) < 5)) {
        anim_restart(fighter);
    } else if (anim_force(fighter, clip(f, row), 1, 1)) {
        f->running = row;
        recoil(f, (unsigned)row - 29 < 4 || row == 50);
    }
}

void hit_ko(ref fighter, ref rival) {
    struct fighter *f = AT(struct fighter, fighter);
    anim_reset_queue(fighter);
    int row = reaction_id(fighter, rival, 1);
    if (row < 0) row = -row;
    if (row == f->running) anim_restart(fighter);
    else if (anim_force(fighter, clip(f, row), 1, 1)) {
        recoil(f, row == 50);
        f->running = row;
    }
    sound_play(f->side + 2, draw_int(100) < 50 ? 3 : 4, 0, 0);
}

void air_hit(ref fighter, ref rival) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct fighter *r = AT(const struct fighter, rival);
    f->flags &= ~0x4000000u;
    if (f->running == 53) anim_restart(fighter);
    if (anim_force(fighter, clip(f, 53), 1, 1)) f->running = 53;
    body_follow_root(fighter);
    const int32_t *normal = (const int32_t *)port_ram(f->hit_normal);
    int speed = normal[1] * 8u + 8192;
    int angle = speed < -2048 ? 2924 : 1300;
    if (r->flags & 0x10000000) {
        angle = 1025;
        if ((r->character & 15) == 8) {
            speed = r->running == 132 ? -3072 : 8960;
            angle = r->running == 132 ? 2924 : 1089;
        }
    }
    if (speed < -6000) speed = -6000;
    if (speed > 16000) speed = 16000;
    take_off(fighter, speed, angle);
    f->effect = FUNCTION(airborne_step);
    f->reaction[1] = 0;
    clear_hits(f);
    f->safe_until = g_clock + 3072;
    f->recover_at = g_clock + recovery((speed < 0 ? -speed : speed) / 300);
    f->air_action = 0;
    f->flags &= ~1u;
}

static int face_down(int row) { return row == 61 || row == 63; }

void down_hit(ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    f->reaction[1] = 0;
    int base = face_down(f->running) ? 61 : 60;
    int row = f->running == base ? base + 4 : base;
    if (anim_force(fighter, clip(f, row), 1, 1)) {
        int push = strike()->push;
        if (face_down(f->running) != high(f)) push = -push;
        body_advance(f->side, push, strike()->friction);
        f->running = row;
        f->flags |= 0x400;
        anim_append(fighter, clip(f, base + 2));
        f->safe_until = g_clock + strike()->impact * 512;
    }
    f->recover_at = g_clock + 8192;
}

void count_nodes(ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    uint32_t hits = f->hit_nodes | f->hit_centers;
    for (;;) {
        int bit = lowest_bit(hits);
        if (!bit) return;
        ++f->hits_taken[bit - 1];
        hits &= hits - 1;
    }
}
