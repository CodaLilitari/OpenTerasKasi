/* Projectile effects run independently of the attacker's current move.
 * A live shot remembers the move that launched it until the hit resolves. */
#include "overlay.h"
#include "arena.h"
#include "body.h"
#include "geometry.h"
#include "joints.h"
#include "position.h"
#include "reactions.h"
#include "ring.h"
#include "scene.h"
#include "sound.h"
#include "specials.h"
#include "port_names.h"

static void advance(struct projectile *p) {
    for (int i = 0; i < 3; ++i) p->position[i] += p->velocity[i];
}

static void fly(ref item, const struct projectile *p) {
    effect_tick(item);
    effect_at(item, p->position[0], p->position[1], p->position[2]);
}

static void strike_with(struct fighter *target, const struct projectile *p) {
    target->hits++;
    target->incoming = p->action;
}

static int32_t finish_bolt(ref item, struct projectile *p, int radius) {
    struct fighter *target = AT(struct fighter, p->target);
    const struct fighter *owner = AT(const struct fighter, target->rival);
    ref shot = ADDRESS(p);
    fly(item, p);
    track_shot(p->target, shot);
    if (!shot_contact(shot, radius)) return 0;
    int down = (target->flags & 0x400) != 0;
    ref trail = p->trail ? p->trail : down ? 0x80081bc8u : 0x80081ce0u;
    int count = p->trail ? p->sparks : down ? 5 : 6;
    particles(trail, count, shot + 12, owner->mirrored);
    strike_with(target, p);
    end_shot(shot);
    sound_play(0, 8, 0, 0);
    return 1;
}

int32_t bow_tick(ref item) {
    struct projectile *p = AT(struct projectile, AT(struct effect, item)->source);
    const struct fighter *target = AT(const struct fighter, p->target);
    const struct fighter *owner = AT(const struct fighter, target->rival);
    const int32_t *torso = AT(const int32_t, joint_place(target->side, 8));
    if (p->lifetime-- > 0) advance(p);
    else {
        ref root = joint_place(target->side, 0);
        hit_light(target->side, ADDRESS(p) + 12, root, 0x800ab0f8u);
        if (p->lifetime == -1) sound_play(owner->side + 2, 8, 0, 0);
        for (int i = 0; i < 3; ++i) p->position[i] += (torso[i] - p->position[i]) / 8;
    }
    return finish_bolt(item, p, 64);
}

int32_t heavy_tick(ref item) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *p = AT(struct projectile, shot);
    const struct fighter *target = AT(const struct fighter, p->target);
    const struct fighter *owner = AT(const struct fighter, target->rival);
    if (AT(struct quad, e->face)->flags & 4) {
        if (p->lifetime-- > 0) {
            if (!(p->lifetime & 1)) particles(0x800828b0u, 1, shot + 12, owner->mirrored);
            shift_shot(item, p->velocity);
            shift_shot(p->cross, p->velocity);
        } else {
            const int32_t *at = AT(const int32_t, joint_place(target->side, 0));
            int32_t offset[3], u[3];
            int16_t angles[3];
            for (int i = 0; i < 3; ++i) offset[i] = p->position[i] - at[i];
            unit_vector(offset, u);
            vector_angles(angles, u);
            for (int i = 0; i < 3; ++i) p->velocity[i] = (-u[i] * 256) >> 12;
            shot_faces(shot, -1, p->position, 768, 64, angles);
        }
    }
    advance(p);
    return finish_bolt(item, p, 96);
}

int32_t blaster_tick(ref item) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *p = AT(struct projectile, shot);
    struct fighter *target = AT(struct fighter, p->target);
    advance(p);
    if (AT(struct quad, e->face)->flags & 4) {
        shift_shot(item, p->velocity);
        shift_shot(p->cross, p->velocity);
    }
    fly(item, p);
    if (p->lifetime-- <= 0 || p->position[1] <= 0) {
        if (p->position[1] <= 0) particles(0x80081bc8u, 5, shot + 12, -1);
    } else {
        track_shot(p->target, shot);
        if (!shot_contact(shot, 128) || (target->flags & 0x400)) return 0;
        strike_with(target, p);
    }
    end_shot(shot);
    return 1;
}

static void bounce_grenade(ref item, struct effect *e, struct projectile *p, int reduction) {
    effect_uv(item + 0x38, e->face);
    if (e->at[1] < 0) {
        e->at[1] = e->life = 0;
        for (int i = 0; i < 3; ++i) e->angles[i] -= e->angles[i] / (i == 1 ? 4 : 8);
        if (e->angles[1] < 256) e->angles[1] = 0;
        else if (e->angles[1] > 2048) sound_play(0, 9, 0, reduction);
    }
    if (e->angles[1]) {
        particle_fall(item);
        for (int i = 0; i < 3; ++i) p->position[i] = e->at[i];
    }
    track_shot(p->target, ADDRESS(p));
}

int32_t grenade_tick(ref item) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *p = AT(struct projectile, shot);
    struct fighter *target = AT(struct fighter, p->target);
    const struct fighter *owner = AT(const struct fighter, target->rival);
    bounce_grenade(item, e, p, 32);
    if (--p->lifetime == 10) {
        effect_make(0, 34, shot + 12);
        sound_play(0, 10, 0, 0);
    }
    int out = 0;
    if (p->lifetime > 0) {
        out = !inside_ring(p->position);
        if (!out) {
            if (!shot_contact(shot, target->flags & 0x400 ? 32 : 128)) return 0;
            strike_with(target, p);
        }
    }
    particles(out ? 0x80081ce0u : 0x80082530u, out ? 6 : 8, shot + 12, owner->mirrored);
    end_shot(shot);
    sound_play(0, 8, 0, 0);
    return 1;
}

static int32_t detonate(ref shot, const struct fighter *owner, int sound) {
    particles(0x80081e30u, 10, shot + 12, owner->mirrored);
    end_shot(shot);
    sound_play(owner->side + 2, sound, 0, 0);
    return 1;
}

int32_t blast_tick(ref item) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *p = AT(struct projectile, shot);
    struct fighter *target = AT(struct fighter, p->target);
    const struct fighter *owner = AT(const struct fighter, target->rival);
    int id = owner->character & 15;
    bounce_grenade(item, e, p, 0);
    if (--p->lifetime > 0 && e->angles[1] && inside_ring(p->position)) {
        if (!shot_contact(shot, target->flags & 0x400 ? 32 : 96)) return 0;
        strike_with(target, p);
    }
    return detonate(shot, owner, id == SOLO ? 16 : id == LEIA ? 13 : 0);
}

static struct psyq_vector orbit(struct effect *e, ref vector, int radius) {
    const int16_t *v = AT(const int16_t, vector);
    int16_t local[3] = {radius, v[1], v[2]};
    struct psyq_matrix rotation;
    struct psyq_vector delta;
    PushMatrix();
    RotMatrix(e->spin, &rotation);
    ApplyMatrix(&rotation, local, &delta);
    PopMatrix();
    return delta;
}

static void trail_location(ref item, struct effect *e, struct projectile *p) {
    effect_uv(item + 0x38, e->face);
    for (int i = 0; i < 3; ++i) p->position[i] = e->at[i];
    track_shot(p->target, ADDRESS(p));
}

int32_t seeker_tick(ref item) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *p = AT(struct projectile, shot);
    struct fighter *target = AT(struct fighter, p->target);
    const struct fighter *owner = AT(const struct fighter, target->rival);
    const int32_t *at = AT(const int32_t, body_location(owner->side));
    struct psyq_vector v = orbit(e, 0x800ab100u, 1536);
    effect_at(item, at[0] + v.x, at[1] + v.y + 1024, at[2] + v.z);
    e->spin[1] = (e->spin[1] + e->step[1]) & 4095;
    if (e->spin[1] < 256) sound_play(owner->side + 2, 14, 0, 0);
    trail_location(item, e, p);
    if (--p->lifetime < 10 && particle_count() < 48 && !(p->lifetime & 1))
        particles(0x800828b0u, 1, shot + 12, owner->mirrored);
    if (p->lifetime > 0) {
        if (!shot_contact(shot, 128)) return 0;
        strike_with(target, p);
    }
    return detonate(shot, owner, 16);
}

static int32_t thok_orbit(ref item, int slot) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *p = AT(struct projectile, shot);
    struct fighter *target = AT(struct fighter, p->target);
    const struct fighter *owner = AT(const struct fighter, target->rival);
    const int32_t *at = AT(const int32_t, body_location(owner->side));
    ref base = in_slot(0x80150000u, slot);
    int32_t *radius = AT(int32_t, base + 0x7d58);
    if (*radius >= p->origin[0]) {
        struct quad *q = AT(struct quad, e->face);
        *radius += 6;
        if (*radius >= 4093) {
            if (q->colour[0] >= 25)
                for (int i = 0; i < 3; ++i) q->colour[i] -= 2;
            *radius = 4092;
        }
        p->origin[0] = (int16_t)*radius;
        struct psyq_vector v = orbit(e, base + 0x1010, *radius);
        effect_at(item, at[0] + v.x, q->height / 2, at[2] + v.z);
        e->spin[1] += e->step[1];
        q->width = -q->width;
        ++q->height;
        trail_location(item, e, p);
        if (--p->lifetime <= 0 || *radius == 8192 || !inside_ring(p->position)) {
            if (particle_count() < 48) particles(0x800824f8u, 1, shot + 12, -1);
        } else {
            if (!shot_contact(shot, 96)) return 0;
            target->hits = 1;
            target->incoming = p->action;
        }
    }
    end_shot(shot);
    return 1;
}

int32_t th_orbit_a(ref item) { return thok_orbit(item, 0); }
int32_t th_orbit_b(ref item) { return thok_orbit(item, 1); }
