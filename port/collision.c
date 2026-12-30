#include "collision.h"
#include "geometry.h"
#include "joints.h"
#include "library.h"
#include "packets.h"
#include "scene.h"
#include "port_names.h"
#ifndef SPY_REPLAY
#include "roster_api.h"
#endif

int32_t distance3(const int32_t a[3], const int32_t b[3]) {
    uint32_t squared = 0;
    for (int i = 0; i < 3; ++i) {
        uint32_t delta = (uint32_t)b[i] - a[i];
        squared += delta * delta;
    }
    return SquareRoot0((int32_t)squared);
}

/* Both faces of each interval are open. A contact exactly on either
 * limit is a miss, including when the sweep travels backwards. */
int32_t intersects(int32_t radius, const int32_t point[3], const int32_t first[3], const int32_t last[3]) {
    for (int i = 0; i < 3; ++i) {
        int32_t lo = first[i] < last[i] ? first[i] : last[i];
        int32_t hi = first[i] > last[i] ? first[i] : last[i];
        if (point[i] <= (int32_t)((uint32_t)lo - radius) ||
            point[i] >= (int32_t)((uint32_t)hi + radius)) return 0;
    }
    return 1;
}

int32_t ignore_contact(ref defender, ref move) {
    struct fighter *d = AT(struct fighter, defender);
    unsigned level = AT(const struct move, move)->level;
    int skip = 0;
    if (level == 2 || level == 3) {
        skip = ((d->hit_nodes | d->hit_centers) & 0x6c) && !(d->flags & 1);
        if (d->flags & 0x80) skip = level == 3;
    } else if (level == 1) {
        skip = (d->hit_nodes & 0x4c00) || (d->hit_centers & 0x500);
    }
    if (d->flags & 0x400) skip |= level < 4 || level > 6;
    if (skip) d->hits = d->hit_nodes = d->hit_centers = 0;
    return skip;
}

enum { WEAPON = 0x8000, ACTIVE = 0x10000, MARK_HIT = 0x20000, HITTING = 2 };

static int32_t scaled_radius(int32_t size, int32_t scale) {
    return (int32_t)((uint32_t)size * scale) >> 12;
}

static int contact(const struct joint *weapon, const struct joint *target, const int32_t at[3], int32_t radius) {
    int32_t delta[3], first[3], last[3];
    for (int i = 0; i < 3; ++i) {
        delta[i] = (int32_t)((uint32_t)weapon->place[i] - weapon->last[i]);
        first[i] = (int32_t)((uint32_t)at[i] - target->last[i]);
        last[i] = (int32_t)((uint32_t)at[i] - weapon->last[i]);
    }
    if (!intersects(radius, delta, first, last)) return 0;
    if (!(at[0] | at[1] | at[2])) bios_exit(1);
    return 1;
}

/* A weapon clash spawns a spark midway between the blades. In that
 * case there is no position to feed to the regular impact marks. */
static ref place_contact(struct fighter *a, const struct fighter *d, const struct joint *weapon,
                         const struct joint *target, const int32_t at[3], unsigned id, unsigned part) {
    struct contact *point = &g_hit_point[d->side];
    for (int i = 0; i < 3; ++i) point->at[i] = at[i];
    VectorNormal((const struct psyq_vector *)weapon->last, (struct psyq_vector *)&g_hit_normal[d->side]);
    if (!(a->flags & d->flags & WEAPON) || (d->flags & 0x400) || id - 17u >= 5 || part - 17u >= 5)
        return ADDRESS(point);
    a->flags |= 0x4000;
    for (int i = 0; i < 3; ++i)
        point->at[i] = (int32_t)((uint32_t)weapon->place[i] + target->place[i]) / 2;
    struct effect *spark = AT(struct effect, effect_make(0, 30, ADDRESS(point)));
    if (spark) spark->angles[1] = -16;
    return 0;
}

int32_t strike_node(ref attacker, uint32_t joint, ref defender) {
    struct fighter *a = AT(struct fighter, attacker), *d = AT(struct fighter, defender);
    if ((unsigned)a->side >= 2 || (unsigned)d->side >= 2 || joint >= 32) return 0;
    const struct joint *weapon = port_ram(g_nodes[a->side].slot[joint]);
    const struct joint *head = port_ram(g_nodes[d->side].slot[10]);
    const struct hit_range *out = AT(const struct hit_range, a->ranges);
    const struct hit_range *in = AT(const struct hit_range, d->ranges);
    int32_t reach = distance3(weapon->place, g_distance_origin);
    if (reach > g_farthest_joint) g_farthest_joint = reach;
    ref point = 0;
    for (int k = 0; k < 20; ++k) {
        uint32_t part = g_target_order[k];
        if (part >= 32) continue;
        struct joint *target = AT(struct joint, g_nodes[d->side].slot[part]);
        if (!target) continue;
        int hit[2] = {0};
        for (int i = 0; i < 2; ++i) {
            if (in[part].radius[i] <= 0) continue;
            int32_t r1 = scaled_radius(out[joint].radius[0], a->speed);
            int32_t r2 = scaled_radius(in[part].radius[i], d->speed);
            int32_t radius = (int32_t)((uint32_t)r1 + r2) / 2;
            if ((a->flags | d->flags) & 0x800) radius *= 4;
            hit[i] = contact(weapon, target, i ? target->center : target->place, radius);
        }
        if (!hit[0] && !hit[1]) continue;
        point = place_contact(a, d, weapon, target, hit[0] ? target->place : target->center, joint, part);
        uint32_t mask = d->vulnerable;
        if (!(a->flags & 0x80) && (d->flags & 0x80)) {
            if (weapon->place[1] >= (int32_t)((uint32_t)head->place[1] + 96)) continue;
            mask = d->vulnerable_low;
        }
        uint32_t bit = 1u << part;
        if (!(mask & bit)) continue;
        target->marks |= MARK_HIT;
        if (hit[0]) d->hit_nodes |= bit;
        if (hit[1]) d->hit_centers |= bit;
        if (ignore_contact(defender, *AT(const ref, a->command))) continue;
        camera_wait(7, (int32_t)ADDRESS(target->place), 15);
        d->hit_point = point;
        d->hit_normal = ADDRESS(&g_hit_normal[d->side]);
        d->hit_move = *AT(const ref, a->command);
        return 1;
    }
    d->hit_point = point;
    return 0;
}

static int marked(ref node) {
    return node && (AT(const struct joint, node)->marks & HITTING);
}

int32_t weapon_strike(ref attacker, ref defender) {
    struct fighter *a = AT(struct fighter, attacker);
    if ((unsigned)a->side >= 2) return 0;
    const struct joint_row *row = &g_nodes[a->side];
    /* One mark on the weapon makes its entire length active. Only
     * individually marked joints count when testing a punch or kick. */
    int active = 0;
    for (int j = 17; j < 21; ++j) active |= marked(row->slot[j]);
    if (!active) return 0;
    a->flags |= ACTIVE;
    for (int j = 17; j < 21; ++j) {
        if (!row->slot[j]) continue;
        int32_t hit = strike_node(attacker, j, defender);
        if (hit) return hit;
    }
    return 0;
}

static int32_t scan_joints(struct fighter *a, struct fighter *d) {
    a->flags &= ~ACTIVE;
    if (g_clock < d->safe_until) return 0;
    if (a->flags & WEAPON) {
        int32_t hit = weapon_strike(ADDRESS(a), ADDRESS(d));
        if (hit) return hit;
    }
    for (int j = 0; j < 17; ++j) {
        if (!marked(g_nodes[a->side].slot[j])) continue;
        a->flags |= ACTIVE;
        int32_t hit = strike_node(ADDRESS(a), j, ADDRESS(d));
        if (hit) return hit;
    }
    return 0;
}

int32_t fighter_strikes(ref attacker, ref defender) {
    struct fighter *a = AT(struct fighter, attacker), *d = AT(struct fighter, defender);
    if ((unsigned)a->side >= 2 || (unsigned)d->side >= 2) return 0;
#ifndef SPY_REPLAY
    motk_moves_begin_strike(a->side, attacker);
#endif
    int32_t hits = scan_joints(a, d);
#ifndef SPY_REPLAY
    hits = (int32_t)motk_moves_finish_strike(port_cpu, a->side, attacker, defender, hits);
#endif
    return hits;
}

void test_blows(void) {
    for (int i = 0; i < 2; ++i) {
        struct fighter *d = &g_fighters[1 - i];
        int32_t hit = fighter_strikes(ADDRESS(&g_fighters[i]), ADDRESS(d));
        d->hits += hit;
    }
}

void impact_style(ref effect, int32_t style, int32_t width, int32_t height) {
    struct effect *e = AT(struct effect, effect);
    struct quad *q = AT(struct quad, e->face);
    e->life = (int16_t)style;
    if (style == 12) {
        e->life = -1;
        SetSemiTrans(q->packet[0], 0);
        SetSemiTrans(q->packet[1], 0);
    }
    q->width = (int16_t)width;
    q->height = (int16_t)height;
    e->strength = style == 10 ? 32 : 128;
    e->scale = style == 10 ? 16384 : style == 8 ? 1024 : 4096;
    q->page0 = q->page1 = (uint16_t)page_blend(q->page0, style == 4 ? 3 : style == 12 ? 0 : 1);
}

ref spark_at(int32_t side, uint32_t id, int32_t type) {
    return effect_make(0, type, joint_place(side, id));
}

void follow_mark(ref effect) {
    struct effect *e = AT(struct effect, effect);
    const int32_t *position = port_ram(e->source);
    effect_tick(effect);
    for (int i = 0; i < 3; ++i) e->at[i] = position[i];
}

static ref follow_joint(ref position, int32_t type, int is_node) {
    ref result = effect_make(0, type, position);
    if (result) {
        struct effect *e = AT(struct effect, result);
        e->source = position;
        e->tick = FUNCTION(follow_mark);
        if (is_node) AT(struct quad, e->face)->flags |= 0x1000;
    }
    return result;
}
ref mark_joint_at(int32_t side, uint32_t id, int32_t type) {
    return follow_joint(joint_place(side, id), type, 1);
}
ref mark_center_at(int32_t side, uint32_t id, int32_t type) {
    return follow_joint(joint_center(side, id), type, 0);
}

void impact_flash(ref defender, int32_t mark, int32_t spark) {
    const struct fighter *d = AT(const struct fighter, defender);
    mark_joint_at(d->side, 10, mark);
    struct effect *e = AT(struct effect, mark_joint_at(d->side, 8, mark));
    if (e) {
        struct quad *face = AT(struct quad, e->face);
        face->width = 1280;
        face->height = 640;
    }
    static const int parts[] = {5, 15, 14, 5, 4, 15, 14};
    for (int i = 0; i < 7; ++i) {
        ref slot = i < 3 ? mark_joint_at(d->side, parts[i], mark) : mark_center_at(d->side, parts[i], mark);
        if (slot) AT(struct effect, slot)->delay = 2;
    }
    for (int i = 0; i < 2; ++i) {
        ref slot = spark_at(d->side, i ? 10 : 8, spark);
        if (!slot) continue;
        impact_style(slot, 8, 768, 384);
        e = AT(struct effect, slot);
        const uint32_t *normal = port_ram(d->hit_normal);
        e->angles[1] = -16;
        e->angles[0] = (int16_t)((i ? normal[0] : -normal[0]) >> 7);
        e->angles[2] = (int16_t)((i ? -normal[2] : normal[2]) >> 7);
    }
}

int32_t moving_contact(const int32_t a[3], const int32_t b[3], const int32_t c[3],
                       const int32_t d[3], int32_t radius) {
    int32_t p[3], u[3], v[3];
    for (int n = 0; n < 3; ++n) {
        p[n] = a[n] - b[n];
        u[n] = c[n] - d[n];
        v[n] = c[n] - b[n];
    }
    if (!intersects(radius, p, u, v)) return 0;
    if (!(c[0] | c[1] | c[2])) bios_exit(1);
    return 1;
}
