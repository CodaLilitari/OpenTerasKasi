#include "specials.h"
#include "animation.h"
#include "arena.h"
#include "body.h"
#include "collision.h"
#include "geometry.h"
#include "joints.h"
#include "ring.h"
#include "scene.h"
#include "sound.h"
#include "timers.h"
#include "port_names.h"

void move_aliases(ref indices, ref fighter) {
    const uint8_t *ids = AT(const uint8_t, indices);
    struct move *m = AT(struct move, AT(const struct fighter, fighter)->moves);
    for (int i = 0; i < 11; ++i) {
        m[ids[i]].alias = (int16_t)i;
        m[ids[i]].flags |= 1;
    }
}

void powered_moves(ref fighter, ref table, int32_t count, ref handler) {
    struct move *moves = AT(struct move, AT(const struct fighter, fighter)->moves);
    struct attack_pair *pair = AT(struct attack_pair, table);
    for (int i = 0; i < count; ++i) {
        struct move *m = &moves[pair[i].move];
        m->effect = handler;
        pair[i].base.damage = m->damage;
        pair[i].base.response = m->response;
        pair[i].base.impact = m->impact;
        pair[i].base.sound = m->hit_sound;
    }
}

/* A single move record is shared by the ordinary attack and its charged
 * version. Copy back the ordinary values on the next uncharged use. */
ref powered_attack(ref fighter, ref table, int32_t count, int32_t cost) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct attack_pair *pair = AT(const struct attack_pair, table);
    struct move *m = AT(struct move, *AT(const ref, f->command));
    int boost = power(f->side) >= cost && f->effect_end == 5;
    if (boost) f->effect_end = 0;
    for (int i = 0; i < count; ++i) {
        if (pair[i].move != f->running) continue;
        const struct attack_values *v = boost ? &pair[i].powered : &pair[i].base;
        if (boost) {
            power_add(f->side, -cost);
            m->flags ^= 4;
        }
        m->damage = (uint8_t)v->damage;
        m->response = v->response;
        m->impact = v->impact;
        m->hit_sound = v->sound;
        return boost ? ADDRESS(v) : 0;
    }
    return 0;
}

void launch_fighter(ref fighter, uint32_t frames, int32_t maximum) {
    struct fighter *f = AT(struct fighter, fighter);
    f->flight_time = 0;
    f->horizontal = frames ? (int32_t)((g_distance / frames) * 60u) : -60;
    if (f->horizontal > maximum) f->horizontal = maximum;
    f->falling = 0;
    f->flags |= 1;
    body_step(f->side, 0, 0, 0);
}

int32_t land_reversed(ref owner, ref fighter) {
    (void)owner;
    AT(struct fighter, fighter)->flags |= 0x4000000;
    return 1;
}

int32_t airborne_step(ref owner, ref fighter) {
    (void)owner;
    struct fighter *f = AT(struct fighter, fighter);
    const struct move *m = AT(const struct move, *AT(const ref, f->command));
    int side = f->side;
    if (!(m->flags & 0x40000000) && !(f->flags & 0x2000)) {
        body_step(side, 0, 0, 0);
        return 1;
    }
    f->flight_time += 81;
    if (!(f->flags & 8)) {
        int32_t gravity = (int32_t)(50000u * f->flight_time) >> 12;
        int32_t dy = (f->falling - gravity) / 60;
        int32_t dz = f->horizontal / 60;
        int32_t y = AT(const int32_t, body_location(side))[1];
        if (dy < 0 && y + dy <= f->ground) {
            dy = f->ground - y;
            f->horizontal = f->falling = 0;
            f->flags |= 8;
        }
        body_step(side, 0, dy, dz);
        return -1;
    }
    body_step(side, 0, 0, 0);
    f->flags &= ~8u;
    int landing = f->flags & 0x4000000 ? 61 : 60;
    anim_force(fighter, f->moves + landing * sizeof(struct move), 0, 1);
    anim_append(fighter, f->moves + (landing + 2) * sizeof(struct move));
    f->flags |= 0x400;
    if (f->ground >= -3072) sound_play(1, 1, 0, 0);
    else {
        sound_play(side + 2, draw_int(1) + 3, 0, -1);
        actor_state(side, 1);
    }
    return 1;
}

void launch_shot(ref projectile, ref fighter, ref end, ref start, int32_t lifetime, int32_t speed) {
    struct projectile *s = AT(struct projectile, projectile);
    const struct fighter *f = AT(const struct fighter, fighter);
    const int32_t *from = AT(const int32_t, start), *to = AT(const int32_t, end);
    for (int i = 0; i < 3; ++i) s->position[i] = s->origin[i] = from[i];
    struct psyq_vector line = {to[0] - from[0], to[1] - from[1], to[2] - from[2], 0}, u;
    VectorNormal(&line, &u);
    s->velocity[0] = (int32_t)((uint32_t)speed * u.x) >> 12;
    s->velocity[1] = (int32_t)((uint32_t)speed * u.y) >> 12;
    s->velocity[2] = (int32_t)((uint32_t)speed * u.z) >> 12;
    s->lifetime = lifetime;
    s->target = f->rival;
    s->action = *AT(const ref, f->command);
}

void track_shot(ref fighter, ref projectile) {
    struct fighter *f = AT(struct fighter, fighter);
    struct projectile *s = AT(struct projectile, projectile);
    const int32_t *where = AT(const int32_t, body_location(f->side));
    s->distance = distance3(where, s->position);
    int32_t offset[3], unit[3];
    for (int i = 0; i < 3; ++i) offset[i] = s->position[i] - where[i];
    unit_vector(offset, unit);
    uint32_t sum = 0;
    for (int i = 0; i < 3; ++i) sum += (uint32_t)s->velocity[i] * unit[i];
    int32_t dot = (int32_t)sum >> 12;
    if (s->distance < f->closest) {
        f->facing = dot < 0 ? -(dot & 4095) : dot & 4095;
        f->closest = s->distance;
    }
}

static void glow(int side) {
    particles(0x80082d80u, 5, joint_place(side, 8), 1);
}

void clear_glow(ref fighter) {
    int side = AT(const struct fighter, fighter)->side;
    if (g_glow[side]) effect_discard(g_glow[side]);
    g_glow[side] = 0;
}

int32_t start_restore(ref owner, ref fighter) {
    (void)owner;
    struct fighter *f = AT(struct fighter, fighter);
    int remaining = power(f->side);
    if (f->effect_end == 2) {
        sound_play(0, 6, 0, 0);
        if (remaining >= 63) {
            glow(f->side);
            f->effect_next = FUNCTION(restore_health);
        }
    }
    return 1;
}

int32_t restore_health(ref owner, ref fighter) {
    (void)owner;
    const struct fighter *f = AT(const struct fighter, fighter);
    int frame = anim_position(fighter);
    if (f->running != 71) return 1;
    if (frame < 9) return 0;
    int side = f->side, other = side ^ 1;
    int mine = life(side), theirs = life(other), energy = power(side);
    if (energy <= 0) return 1;
    if (!(frame & 7)) glow(side);
    power_add(side, -(energy / 4));
    int amount = (4096 - mine) / 32;
    if ((f->character & 0x2f) == 0x25) {
        /* One variant equalises the two life meters from either direction. */
        if (mine != theirs) {
            if (mine > theirs) amount = -amount;
            life_add(side, amount);
            life_add(other, -amount);
        }
        mine = life(side);
        int delta = mine - life(other);
        if (delta > -15 && delta < 15) {
            life_set(side, mine);
            life_set(other, mine);
        }
    } else if (mine < theirs) {
        life_add(side, amount);
        if (life(side) > theirs) life_set(side, theirs);
    }
    return 0;
}
