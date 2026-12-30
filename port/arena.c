#include "arena.h"
#include "animation.h"
#include "body.h"
#include "collision.h"
#include "joints.h"
#include "library.h"
#include "scene.h"
#include "sound.h"
#include "timers.h"
#include "port_names.h"
#include <string.h>
#ifndef SPY_REPLAY
#include "roster_api.h"
#endif

enum {
    PUFF = 0x80083170u, CLOUD = 0x800831e0u, SNOW = 0x800831a8u,
    STEAM = 0x800828b0u, DROP = 0x80082fb0u, MIST = 0x800833a0u,
    SPARK = 0x80082f40u, FIRE = 0x80082fe8u, GLOW = 0x80083058u, DUST = 0x800830c8u
};

ref fighter_slot(int32_t side) {
    return (unsigned)side < 3 ? ADDRESS(&g_fighters[side]) : 0;
}

/* The order of random draws matters for the following round too. */
static void nearby(int32_t sound, int32_t less) {
    int32_t pan = draw_int(128) - 64;
    sound_play(1, sound, pan, draw_int(64) + less);
}

static void ambience(int32_t odds) {
    if (draw_int(odds) < 2) nearby(3, 0);
    else if (draw_int(odds) < 2) nearby(4, 0);
}

static struct quad *face(ref item) {
    const struct effect *e = AT(const struct effect, item);
    return AT(struct quad, e->face);
}

ref scatter(int32_t chance, int32_t limit, ref pattern, int32_t count, int32_t range, int32_t y) {
    int32_t active = particle_count();
    if (draw_int(100) >= chance || active >= limit) return 0;
    const int32_t *a = AT(const int32_t, body_location(0));
    const int32_t *b = AT(const int32_t, body_location(1));
    int32_t spread = distance3(a, b) / 1024;
    if (spread > range) range = spread;
    /* Actual callers use 4 as the minimum. */
    struct port_room room = port_room_begin();
    int32_t *at = port_room_for(&room, 16);
    at[1] = (int32_t)((uint32_t)y + 256);
    for (int i = 0; i < 3; i += 2) {
        int32_t center = (int32_t)((uint32_t)a[i] + b[i]) / 2;
        int32_t offset = draw_int(range * 1024) - range / 2 * 1024;
        at[i] = (int32_t)((uint32_t)center + offset);
    }
    ref item = particles(pattern, count, ADDRESS(at), 0);
    if (draw_int(100) < 50 && item) face(item)->width = (int16_t)-face(item)->width;
    port_room_end(&room);
    return item;
}

void bespin_tick(void) {
    ref feet[2];
    for (int i = 0; i < 2; ++i) feet[i] = joint_place(i, 3);
    for (int i = 0; i < 2; ++i) {
        if (draw_int(200) >= 2) continue;
        struct effect *p = AT(struct effect, particles(PUFF, 1, feet[i], 0));
        if (p) {
            p->angles[0] = 130;
            p->angles[1] = 5;
        }
    }
    if (draw_int(300) < 2) sound_play(1, 3, 0, 0);
    if (scatter(10, 8, CLOUD, 3, 4, draw_int(2048) + 64) && draw_int(100) < 10) nearby(2, 0);
}

void hoth_tick(void) {
    ref head[2];
    for (int i = 0; i < 2; ++i) head[i] = joint_place(i, 10);
    ref vent = joint_place(4, 16);
    int32_t active = particle_count();
    for (int i = 0; i < 2; ++i) {
        if (draw_int(200) < 2 && g_hoth_wait[i] >= 61) {
            particles(PUFF, 1, head[i], 0);
            g_hoth_wait[i] = 0;
            break;
        }
    }
    for (int i = 0; i < 3; ++i) g_hoth_wait[i] = (g_hoth_wait[i] + 1u) & (i < 2 ? 63 : 255);
    struct effect *p = AT(struct effect, scatter(40, 24, SNOW, 1, 4, 2304));
    if (p) {
        p->angles[0] = (int16_t)(draw_int(64) - 32);
        p->angles[2] = (int16_t)(draw_int(64) - 32);
    }
    if (draw_int(500) < 2) nearby(2, 32);
    if (g_arena_frame == 15 && draw_int(100) < 50) nearby(3, 0);
    if (g_arena_frame == 140 && draw_int(100) < 50) sound_play(1, 3, draw_int(128) - 64, 0);
    if (!(g_arena_frame & 1) && g_hoth_wait[2] >= 91 && active < 32) particles(STEAM, 1, vent, -1);
}

static void flash(void) {
    struct port_room room = port_room_begin();
    int32_t *at = port_room_for(&room, 16);
    memcpy(at, port_ram(joint_place(4, 8)), 12);
    at[0] += draw_int(128) - 64;
    at[1] = 2048;
    ref bolt = effect_make(0, 42, ADDRESS(at));
    int x = draw_int(100) < 50, y = draw_int(100) < 50;
    if (bolt) {
        face(bolt)->width = x ? -1024 : 1024;
        face(bolt)->height = y ? -4096 : 4096;
    }
    at[1] = 48;
    ref spark = effect_make(0, 44, ADDRESS(at));
    if (spark) {
        AT(struct effect, spark)->scale *= 4;
        face(spark)->flags |= 0x4000;
    }
    sound_play(1, 8, 0, 0);
    port_room_end(&room);
}

void dagobah_tick(void) {
    if (g_fog_tick++ > 240) g_fog_tick = 0;
    const struct fighter *p = AT(const struct fighter, fighter_slot(0));
    if (p && !strcmp(p->presses, "SVV") && !(g_arena_frame & 3) && (p->character & 15) == 5) flash();
    ref drop = scatter(8, 12, DROP, 1, 4, draw_int(192) + 48);
    if (drop) {
        face(drop)->flags |= 0x4000;
        face(drop)->height = (int16_t)(face(drop)->height * 2);
    }
    if (!(g_fog_tick & 15)) {
        struct port_room room = port_room_begin();
        int32_t *at = port_room_for(&room, 16);
        int index[2] = {draw_int(15), 16 - g_fog_tick / 16};
        for (int j = 0; j < 2; ++j) {
            if ((unsigned)index[j] > 16) continue;
            for (int i = 0; i < 3; ++i) {
                int radius = i == 1 ? 8 : 32;
                at[i] = g_mist_sites[index[j]][i] + draw_int(2 * radius) - radius;
            }
            ref mist = particles(MIST, 1, ADDRESS(at), -1);
            if (mist) face(mist)->height /= 2;
        }
        port_room_end(&room);
    }
    if (draw_int(100) < 2) sound_play(1, draw_int(7) + 3, 0, 0);
}

void chamber_tick(void) {
    actor_state(2, 1);
    actor_state(3, 1);
    for (int i = 0; i < 3; ++i) g_chamber_light[i] = (int16_t)(g_chamber_light[i] + g_light_step);
    if (g_chamber_light[0] < 128 || g_chamber_light[0] > 1024) g_light_step = -g_light_step;
    g_chamber_drift[0] = (int16_t)(g_chamber_drift[0] + g_drift_step * 512);
    if (g_chamber_drift[0] < -10240 || g_chamber_drift[0] > 10240) g_drift_step = -g_drift_step;
    g_chamber_drift[2] = (int16_t)(g_chamber_drift[2] + g_drift_step * 128);
    if (scatter(5, 8, SPARK, 1, 4, 0) && draw_int(100) < 10) sound_play(1, draw_int(2) + 2, 0, 0);
}

void endor_tick(void) {
    int16_t delta[3] = {g_endor_delta[0], g_endor_step < 2, g_endor_delta[2]};
    joint_rotate(4, 1, delta);
    if (draw_int(500) < 2) nearby(2, 0);
    if (g_endor_phase) {
        if (g_arena_frame == 24 || g_arena_frame == 74) sound_play(1, 3, 0, 0);
        if (g_arena_frame == 47 || g_arena_frame == 102) sound_play(1, 4, 0, 0);
    }
    if (++g_endor_step >= 3) g_endor_step = 0;
    g_endor_phase ^= 1;
}

static void torches(ref pattern) {
    struct port_room room = port_room_begin();
    int32_t *at = port_room_for(&room, 16);
    for (int i = 0; i < 4; ++i) {
        at[0] = i & 1 ? -10240 : 10240;
        at[1] = 2048;
        at[2] = i & 2 ? -10240 : 10240;
        ref item = particles(pattern, 2, ADDRESS(at), 0);
        if (pattern == (ref)FIRE) g_cave_posts[i] = item;
    }
    port_room_end(&room);
}

void cave_tick(void) {
    uint8_t *light = AT(uint8_t, joint_colour(4, 0));
    light[0] = light[1] = light[2] = 128;
    if (draw_int(100) < 10) light[0] = 144;
    int32_t wait = g_cave_call++;
    if (draw_int(30) + 210 < wait) {
        sound_play(1, 2, 0, 0);
        g_cave_call = 0;
    }
    for (int i = 3; i <= 4; ++i) if (draw_int(200) < 2) sound_play(1, i, 0, 0);
    if (g_cave_fire++ >= 5) {
        g_cave_fire = 0;
        torches(FIRE);
    }
    if (g_cave_glow++ >= 33) {
        g_cave_glow = 0;
        torches(GLOW);
    }
}

void tusken_tick(void) {
    if (scatter(2, 8, DUST, 3, 4, 48) && draw_int(100) < 25) nearby(2, 0);
    ambience(400);
}

void arena_frame(ref body) {
    struct body *b = AT(struct body, body);
    actor_location(b->actor, ADDRESS(b->angles), b->position, b->root);
    for (int i = 0; i < 3; ++i) b->velocity[i] = b->step[i];
    struct animator *a = port_ram(b->animation);
    if (a->flags & 0x20) {
        if (!(a->flags & 0x20000000)) {
            b->position[0] = b->root[0];
            b->position[2] = b->root[2];
        }
        a->flags &= ~0x20u;
    }
    if (b->position[1] < -7) ++b->position[1];
    actor_set(b->actor, b->angles, b->position);
    actor_frame(b->actor, a->displayed);
    g_arena_frame = a->time >> 12;
    int32_t first, second, arena;
    match_sides(&first, &second, &arena);
#ifndef SPY_REPLAY
    if (motk_arenas_ambience(port_cpu)) return;
#endif
    switch (arena) {
    case 0: bespin_tick(); break;
    case 1: hoth_tick(); break;
    case 2: dagobah_tick(); break;
    case 3: chamber_tick(); break;
    case 4: a->speed = 3072; endor_tick(); break;
    case 5: cave_tick(); break;
    case 6: tusken_tick(); break;
    case 7:
        if (draw_int(500) < 2) nearby(2, 0);
        ambience(200);
        break;
    case 8:
        if (g_throne_tick == 45 || g_throne_tick == 70) sound_play(1, 2, draw_int(128) - 64, 0);
        if (++g_throne_tick >= 91) g_throne_tick = 0;
        break;
    }
}
