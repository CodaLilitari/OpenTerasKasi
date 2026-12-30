/* The overlays keep a circular pool of projectiles in each player's slot.
 * A move selects its damage and reaction before the projectile is fired. */
#include "overlay.h"
#include "animation.h"
#include "arena.h"
#include "body.h"
#include "collision.h"
#include "geometry.h"
#include "joints.h"
#include "reactions.h"
#include "ring.h"
#include "scene.h"
#include "sound.h"
#include "specials.h"
#include "texture.h"
#include "timers.h"
#include "position.h"
#include "port_names.h"

static ref next_shot(ref base, int cursor, int pool, int count) {
    int32_t *index = AT(int32_t, base + cursor);
    ref shot = base + pool + *index * 0x5c;
    if (++*index >= count) *index = 0;
    return shot;
}

static struct move *current(const struct fighter *f) {
    return AT(struct move, *AT(const ref, f->command));
}

static void payload(struct fighter *f, int damage, int clip, int response, int level, int stun) {
    struct move *m = current(f);
    m->damage = damage;
    m->hit_sound = clip;
    m->response = response;
    m->level = level;
    if (stun > 0) m->flags |= 4;
    if (stun == 0) m->flags &= ~4u;
}

static void knockback(struct fighter *f, ref at, int height) {
    int32_t *vector = AT(int32_t, at);
    vector[0] = vector[2] = 1;
    vector[1] = height;
    f->hit_normal = at;
}

static void muzzle(struct fighter *f, int joint, ref colour) {
    ref hand = joint_place(f->side, joint);
    ref torso = joint_place(f->side, 0);
    hit_light(f->side, hand, torso, colour);
}

static int32_t repeat_fire(ref pad, ref fighter) {
    if (!(*AT(const uint32_t, pad) & 0x80)) return 1;
    anim_restart(fighter);
    return 0;
}

static ref beam(ref shot, int type, ref tip, int length, int radius, int mirrored) {
    struct projectile *s = AT(struct projectile, shot);
    int16_t angles[3];
    vector_angles(angles, s->velocity);
    ref item = shot_faces(shot, type, AT(const int32_t, tip), length, radius, angles);
    bind_shot(item, shot, type == 23 ? FUNCTION(heavy_tick) : FUNCTION(blaster_tick));
    if (!mirrored) {
        struct quad *q = AT(struct quad, AT(struct effect, item)->face);
        q->width = -q->width;
    }
    return item;
}

static void beam_glow(struct fighter *f, ref item, ref shot, ref tip, int count) {
    const struct projectile *s = AT(const struct projectile, shot);
    struct port_room room = port_room_begin();
    int32_t *v = port_room_for(&room, 16);
    for (int i = 0; i < 3; ++i) v[i] = AT(const int32_t, tip)[i];
    for (int i = 0; i < count; i++) {
        particles(0x800828b0u, 1, ADDRESS(v), f->mirrored);
        if (count == 3) AT(struct effect, item)->delay = i * 2;
        for (int j = 0; j < 3; ++j) v[j] += s->velocity[j];
    }
    port_room_end(&room);
}

static int32_t solo_fire(ref pad, ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    int32_t *burst = AT(int32_t, base + 0x7bc4);
    if (f->running < 111 || f->running > 113) *burst = 0;
    if (!joint_firing(f->side, 17)) return 0;
    int meter = power(f->side);
    ref hand = joint_place(f->side, 8193);
    ref tip = joint_place(f->side, 19);
    ref shot = next_shot(base, 0x7bb8, 0x7bf4, 12);
    if (f->effect_end == 5 && f->running == 113) {
        *burst = meter >= 252;
        if (*burst) power_add(f->side, -252);
    }
    int type = 5;
    if (f->effect_end == 4 || *burst == 1) {
        if (!*burst) {
            if (meter < 126) {
                effect_make(0, 6, tip);
                sound_play(f->side + 2, 12, 0, 0);
                return 1;
            }
            power_add(f->side, -126);
        }
        knockback(f, base + 0x8044, -1024);
        payload(f, 231, 41, 12, 4, 1);
        sound_play(f->side + 2, 15, 0, 0);
        type = 23;
        if (f->running == 114) particles(0x80082338u, 8, tip, f->mirrored);
        else particles(0x80082990u, 6, tip, f->mirrored);
    } else {
        if (f->effect_end == 3 && meter >= 63) {
            power_add(f->side, -63);
            payload(f, 48, 49, 12, 1, 1);
            type = 19;
        } else payload(f, 12, -1, 3, 1, 0);
        sound_play(f->side + 2, type == 19 ? 13 : 8, 0, 0);
        particles(0x800828e8u, 3, tip, f->mirrored);
    }
    launch_shot(shot, fighter, hand, tip, 32, -512);
    int level = f->running == 122 || f->running == 159 || f->running == 160;
    if (level) AT(struct projectile, shot)->velocity[1] = 0;
    ref item = beam(shot, type, tip, -1024, 64, f->mirrored);
    if (type == 19) beam_glow(f, item, shot, tip, 3);
    muzzle(f, 13, base + 0x1000);
    return repeat_fire(pad, fighter) && !level;
}

static int32_t toss(ref fighter, enum template_id id, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    if (!joint_firing(f->side, 13)) return 0;
    ref base = in_slot(0x80150000u, slot);
    if (power(f->side) < 63) {
        sound_play(f->side + 2, 12, 0, 0);
        return 1;
    }
    power_add(f->side, -63);
    current(f)->flags |= 4;
    ref from = joint_place(f->side, 12);
    ref tip = joint_place(f->side, 13);
    ref shot = id == SOLO ? next_shot(base, 0x7bb8, 0x7bf4, 12) : next_shot(base, 0x7884, 0x72c4, 16);
    int guided = id == SOLO && f->effect_end == 4;
    ref item = make_shot(shot, tip, guided ? FUNCTION(seeker_tick) : FUNCTION(grenade_tick), guided ? 50 : 8);
    struct effect *e = AT(struct effect, item);
    if (guided) {
        e->step[1] = 128;
        payload(f, 244, 38, 19, 3, 0);
    } else if (id == SOLO) payload(f, 234, 49, 12, 4, 1);
    impact_style(item, 12, 192, 96);
    launch_shot(shot, fighter, from, tip, guided ? 240 : 300, -128);
    struct projectile *s = AT(struct projectile, shot);
    e->strength = 120;
    e->life = 0;
    e->angles[0] = s->velocity[0];
    e->angles[1] = 8000;
    e->angles[2] = s->velocity[2];
    return 1;
}

static void point_copy(int32_t *dst, ref point) {
    for (int i = 0; i < 3; i++) dst[i] = AT(const int32_t, point)[i];
}

static int32_t bow_charge(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    if (!joint_firing(f->side, 17)) return 0;
    int meter = power(f->side);
    ref hand = joint_place(f->side, 17), tip = joint_place(f->side, 19);
    if (meter < 126) {
        sound_play(f->side + 2, 12, 0, 0);
        return 1;
    }
    sound_play(f->side + 2, 13, 0, 0);
    power_add(f->side, -126);
    payload(f, 248, 38, 19, 4, 1);
    ref base = in_slot(0x80150000u, slot);
    struct port_room room = port_room_begin();
    int32_t *a = port_room_for(&room, 16), *b = port_room_for(&room, 16);
    point_copy(a, hand);
    point_copy(b, tip);
    ref flash = effect_make(0, 33, tip);
    quad_size(AT(struct effect, flash)->face, 256, 128);
    for (int i = 0; i < 3; i++) {
        ref shot = next_shot(base, 0x7884, 0x72c4, 16);
        ref item = make_shot(shot, ADDRESS(b), FUNCTION(blaster_tick), i == 1 ? 33 : 43);
        struct effect *e = AT(struct effect, item);
        if (i != 1) AT(struct quad, e->face)->flags |= 0x2000;
        int w = i == 0 ? 384 : i == 1 ? 1024 : 512;
        impact_style(item, 11, w, w / 2);
        if (i == 1) e->strength = 64;
        launch_shot(shot, fighter, ADDRESS(a), ADDRESS(b), i == 1 ? 19 : 16, -192);
        if (i == 2) e->scale = 4505;
        else {
            const struct projectile *s = AT(const struct projectile, shot);
            for (int j = 0; j < 3; ++j) {
                a[j] += s->velocity[j];
                b[j] += s->velocity[j];
            }
        }
    }
    port_room_end(&room);
    muzzle(f, 17, base + 0x1000);
    return 0;
}

static int32_t bow_scatter(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    if (!joint_firing(f->side, 17)) return 0;
    int meter = power(f->side);
    ref hand = joint_place(f->side, 17), tip = joint_place(f->side, 19);
    if (meter < 126) {
        effect_make(0, 6, hand);
        sound_play(f->side + 2, 12, 0, 0);
        return 1;
    }
    int charged = meter >= 252;
    ref base = in_slot(0x80150000u, slot);
    knockback(f, base + 0x78c0, charged ? 4096 : -1024);
    power_add(f->side, charged ? -252 : -126);
    if (charged) payload(f, 236, 41, 14, 4, 1);
    else payload(f, 8, -1, -1, 6, 1);
    particles(charged ? 0x800826f0u : 0x80082338u, 8, tip, f->mirrored);
    effect_make(0, 6, hand);
    sound_play(f->side + 2, 14, 0, 0);
    struct port_room room = port_room_begin();
    int32_t *v = port_room_for(&room, 16);
    point_copy(v, tip);
    struct projectile *s = NULL;
    for (int i = 0; i < (charged ? 5 : 3); ++i) {
        ref shot = next_shot(base, 0x7884, 0x72c4, 16);
        s = AT(struct projectile, shot);
        if (charged) {
            s->trail = 0x80081e30u;
            s->sparks = 10;
        }
        ref item = make_shot(shot, hand, FUNCTION(bow_tick), charged ? 49 : 6);
        AT(struct effect, item)->life = -1;
        int frames = i * 8 + draw_int(15) + 32;
        int speed = -128 - draw_int(32);
        launch_shot(shot, fighter, hand, ADDRESS(v), frames, speed);
        v[0] += 128;
        v[2] += draw_int(1024) - 512;
    }
    if (charged) s->vertical = 256;
    port_room_end(&room);
    return 1;
}

static int32_t bow_fire(ref pad, ref fighter, int slot) {
    ref base = in_slot(0x80150000u, slot);
    struct fighter *f = AT(struct fighter, fighter);
    if (f->effect_end == 2) {
        f->effect = in_slot(FUNCTION(ch_power_a), slot);
        return bow_charge(fighter, slot);
    }
    if (!joint_firing(f->side, 17)) return 0;
    int meter = power(f->side);
    ref hand = joint_place(f->side, 17), tip = joint_place(f->side, 19);
    ref shot = next_shot(base, 0x7884, 0x72c4, 16);
    int charged = f->effect_end == 3 && meter >= 63;
    if (charged) {
        power_add(f->side, -63);
        payload(f, 48, 49, 12, 1, 1);
    } else payload(f, 12, -1, 3, 1, 0);
    sound_play(f->side + 2, charged ? 14 : 8, 0, 0);
    particles(0x800828e8u, 3, tip, f->mirrored);
    launch_shot(shot, fighter, hand, tip, 32, -512);
    ref item = beam(shot, charged ? 19 : 5, tip, -1024, 64, f->mirrored);
    if (charged) beam_glow(f, item, shot, tip, 6);
    muzzle(f, 13, base + 0x1008);
    return repeat_fire(pad, fighter);
}

static int32_t arm_fire(ref pad, ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    const int16_t *rest = AT(const int16_t, base + 0x1018);
    joint_turn(f->side, 12, rest);
    joint_turn(f->side, 13, rest);
    if (joint_firing(f->side, 12) && f->effect_end == 3) {
        sound_play(f->side + 2, 14, 0, 0);
        return 0;
    }
    if (!joint_firing(f->side, 13)) return 0;
    int meter = power(f->side);
    ref hand = joint_place(f->side, 12), tip = joint_place(f->side, 13);
    ref shot = next_shot(base, 0x6ff8, 0x70ec, 12);
    int charged = f->effect_end == 3 && meter >= 63;
    if (charged) {
        power_add(f->side, -63);
        payload(f, 48, 49, 13, 4, 1);
    } else payload(f, 12, -1, 3, 1, 0);
    sound_play(f->side + 2, charged ? 12 : 8, 0, 0);
    particles(0x800828e8u, 3, tip, f->mirrored);
    launch_shot(shot, fighter, hand, tip, 32, -512);
    AT(struct projectile, shot)->velocity[1] = 0;
    ref item = beam(shot, charged ? 11 : 19, tip, -2048, charged ? 64 : 32, f->mirrored);
    if (charged) beam_glow(f, item, shot, tip, 3);
    muzzle(f, 13, base + 0x1020);
    return repeat_fire(pad, fighter);
}

static int32_t arm_pulse(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    int meter = power(f->side);
    if (!joint_firing(f->side, 13)) return 0;
    ref base = in_slot(0x80150000u, slot);
    ref hand = joint_place(f->side, 12);
    ref shot = next_shot(base, 0x6ff8, 0x70ec, 12);
    if (meter < 63) {
        particles(0x800828e8u, 3, hand, f->mirrored);
        sound_play(f->side + 2, 13, 0, 96);
        return 1;
    }
    int charged = meter >= 252;
    power_add(f->side, charged ? -252 : -63);
    if (charged) payload(f, 18, 55, 13, 4, 1);
    else payload(f, 8, 38, 18, 1, -1);
    current(f)->impact = charged ? 3 : 30;
    ref callback = charged ? FUNCTION(al_field_a) : FUNCTION(al_pulse_a);
    ref item = make_shot(shot, hand, in_slot(callback, slot), 25);
    struct effect *e = AT(struct effect, item);
    struct projectile *s = AT(struct projectile, shot);
    point_copy(s->position, hand);
    s->target = f->rival;
    s->action = *AT(const ref, f->command);
    e->strength = 0;
    if (charged) {
        quad_size(e->face, 0, 0);
        sound_play(f->side + 2, 12, 0, 0);
        *AT(ref, base + 0x7008) = particles(0x80082098u, 8, hand, f->mirrored);
    } else {
        quad_size(e->face, 2048, 1024);
        sound_play(f->side + 2, 13, 0, 0);
    }
    return 1;
}

static int32_t arm_field(ref item, int charged, int slot) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *s = AT(struct projectile, shot);
    struct fighter *target = AT(struct fighter, s->target);
    ref base = in_slot(0x80150000u, slot);
    ref *parent = AT(ref, base + 0x7008);
    if (charged) {
        effect_uv(item + 0x38, e->face);
    } else {
        int side = AT(const struct fighter, target->rival)->side;
        const int32_t *at = AT(const int32_t, joint_place(side, 0));
        effect_tick(item);
        effect_at(item, at[0], at[1], at[2]);
    }
    if (++e->strength >= (charged ? 40 : 45) || (charged && !*parent)) {
        end_shot(shot);
        if (charged) *parent = 0;
        return 1;
    }
    int radius = 1408;
    if (charged) {
        e->scale = AT(struct effect, *parent)->scale;
        int size = e->scale < 0 ? -e->scale : e->scale;
        radius = (int32_t)((uint32_t)size << 8) >> 12;
    } else {
        int light = g_buffer == 1 ? 0 : 255;
        quad_tint(item, light, light, light);
    }
    if (shot_contact(shot, radius)) {
        ref at = charged ? joint_place(target->side, 8) : 0;
        target->hits = 1;
        target->incoming = s->action;
        if (charged) particles(0x80082258u, 2, at, 0);
    }
    return 0;
}

static int32_t fett_fire(ref pad, ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    if (!joint_firing(f->side, 17) && !joint_firing(f->side, 8197)) return 0;
    ref base = in_slot(0x80150000u, slot);
    int meter = power(f->side);
    ref hand = joint_place(f->side, 8193), tip = joint_place(f->side, 19);
    int lifetime = 32, type = 5, count = 1;
    if (f->effect_end == 4) {
        int spread = f->running != 154 && f->running != 155;
        if (spread) {
            hand = joint_place(f->side, 8198);
            tip = joint_place(f->side, 8197);
        }
        int cost = spread ? 252 : 126;
        if (meter < cost) {
            effect_make(0, 6, tip);
            sound_play(f->side + 2, 17, 0, 0);
            return 1;
        }
        power_add(f->side, -cost);
        knockback(f, base + 0x8e58, spread ? 4096 : -1024);
        if (spread) payload(f, 231, 41, 12, 4, 1);
        else payload(f, 231, -1, 8, 3, 1);
        if (f->running == 155) particles(0x80082338u, 8, tip, f->mirrored);
        else particles(0x80082990u, 6, tip, f->mirrored);
        sound_play(f->side + 2, 11, 0, 0);
        count = spread ? 5 : 1;
        type = 23;
        lifetime = 12;
    } else {
        sound_play(f->side + 2, 8, 0, 0);
        knockback(f, base + 0x8e58, 2048);
        payload(f, 18, -1, 3, 1, -1);
        particles(0x800828e8u, 3, tip, f->mirrored);
    }
    struct port_room room = port_room_begin();
    int32_t *at = port_room_for(&room, 16);
    point_copy(at, tip);
    if (f->running == 113) at[1] = AT(int32_t, hand)[1];
    for (int i = 0; i < count; ++i) {
        if (i) {
            at[1] += 128 - i * 22;
            lifetime += 2;
        }
        ref shot = next_shot(base, 0x81a4, 0x8448, 12);
        launch_shot(shot, fighter, hand, ADDRESS(at), lifetime, -512);
        beam(shot, type, tip, -768, 64, 1);
    }
    port_room_end(&room);
    muzzle(f, 13, base + 0x1000);
    return repeat_fire(pad, fighter);
}

int32_t hs_fire_a(ref pad, ref fighter) { return solo_fire(pad, fighter, 0); }
int32_t hs_fire_b(ref pad, ref fighter) { return solo_fire(pad, fighter, 1); }
int32_t hs_toss_a(ref pad, ref fighter) { (void)pad; return toss(fighter, SOLO, 0); }
int32_t hs_toss_b(ref pad, ref fighter) { (void)pad; return toss(fighter, SOLO, 1); }

int32_t al_fire_a(ref pad, ref fighter) { return arm_fire(pad, fighter, 0); }
int32_t al_fire_b(ref pad, ref fighter) { return arm_fire(pad, fighter, 1); }
int32_t al_blast_a(ref pad, ref fighter) { (void)pad; return arm_pulse(fighter, 0); }
int32_t al_blast_b(ref pad, ref fighter) { (void)pad; return arm_pulse(fighter, 1); }
int32_t al_pulse_a(ref item) { return arm_field(item, 0, 0); }
int32_t al_pulse_b(ref item) { return arm_field(item, 0, 1); }
int32_t al_field_a(ref item) { return arm_field(item, 1, 0); }
int32_t al_field_b(ref item) { return arm_field(item, 1, 1); }

int32_t ch_power_a(ref pad, ref fighter) { (void)pad; return bow_charge(fighter, 0); }
int32_t ch_power_b(ref pad, ref fighter) { (void)pad; return bow_charge(fighter, 1); }
int32_t ch_toss_a(ref pad, ref fighter) { (void)pad; return toss(fighter, CHEWIE, 0); }
int32_t ch_toss_b(ref pad, ref fighter) { (void)pad; return toss(fighter, CHEWIE, 1); }
int32_t ch_scatter_a(ref pad, ref fighter) { (void)pad; return bow_scatter(fighter, 0); }
int32_t ch_scatter_b(ref pad, ref fighter) { (void)pad; return bow_scatter(fighter, 1); }
int32_t ch_fire_a(ref pad, ref fighter) { return bow_fire(pad, fighter, 0); }
int32_t ch_fire_b(ref pad, ref fighter) { return bow_fire(pad, fighter, 1); }

int32_t bf_fire_a(ref pad, ref fighter) { return fett_fire(pad, fighter, 0); }
int32_t bf_fire_b(ref pad, ref fighter) { return fett_fire(pad, fighter, 1); }

/* Thok leaves the last slot empty when his ring wraps. */
static ref thok_next(ref base) {
    ref shot = next_shot(base, 0x7d54, 0x6654, 64);
    return *AT(int32_t, base + 0x7d54) ? shot : 0;
}

static int32_t thok_wave(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref center = body_location(f->side);
    if (power(f->side) < 63) return 1;
    if (!joint_firing(f->side, 6)) return 0;
    power_add(f->side, -63);
    sound_play(f->side + 2, 11, 0, 0);
    payload(f, 245, 38, -1, 1, 0);
    ref base = in_slot(0x80150000u, slot);
    *AT(int32_t, base + 0x7d58) = 64;
    ref hand = joint_place(f->side, 13);
    for (int i = 0; i < 16; ++i) {
        ref shot = thok_next(base);
        if (!shot) return 1;
        ref item = make_shot(shot, hand, in_slot(FUNCTION(th_orbit_a), slot), 9);
        struct effect *e = AT(struct effect, item);
        e->step[1] = 63;
        e->spin[1] = i * 255;
        launch_shot(shot, fighter, center, hand, 90, -128);
        struct projectile *p = AT(struct projectile, shot);
        p->origin[0] = 64;
        e->strength = 120;
        e->life = 0;
        e->angles[0] = p->velocity[0];
        e->angles[1] = 8000;
        e->angles[2] = p->velocity[2];
    }
    return 1;
}

static void thok_scale(ref fighter, ref base, int change, int reset) {
    struct fighter *f = AT(struct fighter, fighter);
    int32_t *scale = AT(int32_t, base + 0x6644);
    for (int i = 0; i < 3; i++) scale[i] = reset ? 2335 : scale[i] + change;
    f->speed = reset ? 2335 : f->speed + change;
    ref model = component(fighter, PART_MODEL);
    for (int i = 0; i < 3; i++) AT(int32_t, model + 0x30)[i] = scale[i];
}

static int32_t thok_shrink(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    int frames = anim_duration(fighter) - 12;
    anim_position(fighter);
    ref head = joint_place(f->side, 9);
    ref mouth = joint_place(f->side, 10);
    ref base = in_slot(0x80150000u, slot);
    if (*AT(int32_t, base + 0x6644) <= 2335 || f->running != 100 || !frames) {
        thok_scale(fighter, base, 0, 1);
        return 1;
    }
    /* The game truncates 736.2 divided by an integral number of frames. */
    thok_scale(fighter, base, -736 / frames, 0);
    ref shot = thok_next(base);
    if (!shot) return 1;
    ref item = make_shot(shot, mouth, FUNCTION(bow_tick), 9);
    impact_style(item, 11, 512, 256);
    launch_shot(shot, fighter, head, mouth, draw_int(4) + 36, -384);
    AT(struct projectile, shot)->velocity[1] = draw_int(4) - 2;
    if (!f->mirrored) {
        struct quad *q = AT(struct quad, AT(struct effect, item)->face);
        q->width = -q->width;
    }
    return 0;
}

static int32_t thok_grow(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    int meter = power(f->side);
    int frames = anim_duration(fighter) - 8;
    int stage = anim_position(fighter);
    ref base = in_slot(0x80150000u, slot);
    if (meter <= 0 || !frames) return 1;
    if (*AT(int32_t, base + 0x6644) < 3072) {
        thok_scale(fighter, base, 736 / frames, 0);
        power_add(f->side, -252 / frames);
        ref hand = joint_place(f->side, 13);
        ref root = joint_place(f->side, 0);
        if (stage == 3) {
            particles(0x80082c30u, 6, root, f->mirrored);
            sound_play(f->side + 2, 12, 0, 0);
        }
        hit_light(f->side, hand, root, base + 0x1038);
        return f->running != 100;
    }
    if (stage >= 5) return 1;
    f->effect = in_slot(FUNCTION(th_shrink_a), slot);
    payload(f, 35, 41, 12, 4, 1);
    current(f)->impact = 1;
    power_add(f->side, -63);
    return 0;
}

int32_t th_wave_a(ref pad, ref fighter) { (void)pad; return thok_wave(fighter, 0); }
int32_t th_wave_b(ref pad, ref fighter) { (void)pad; return thok_wave(fighter, 1); }
int32_t th_shrink_a(ref pad, ref fighter) { (void)pad; return thok_shrink(fighter, 0); }
int32_t th_shrink_b(ref pad, ref fighter) { (void)pad; return thok_shrink(fighter, 1); }
int32_t th_grow_a(ref pad, ref fighter) { (void)pad; return thok_grow(fighter, 0); }
int32_t th_grow_b(ref pad, ref fighter) { (void)pad; return thok_grow(fighter, 1); }

static int32_t sand_tick(ref item) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *s = AT(struct projectile, shot);
    struct fighter *target = s ? AT(struct fighter, s->target) : NULL;
    if (target && target->rival) {
        s->position[0] += s->velocity[0];
        s->position[1] -= 10;
        s->position[2] += s->velocity[2];
        e->scale += 573;
        struct quad *q = AT(struct quad, e->face);
        if (q->colour[0] >= 17)
            for (int i = 0; i < 3; i++) q->colour[i] -= 2;
        effect_tick(item);
        effect_at(item, s->position[0], s->position[1], s->position[2]);
        track_shot(s->target, shot);
        if (s->position[1] >= 17) {
            if (!shot_contact(shot, 64)) return 0;
            target->hits = 1;
            target->incoming = s->action;
        }
    }
    if (shot) end_shot(shot);
    return 1;
}

static int32_t hoar_sand(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    ref hand = joint_place(f->side, 17), tip = joint_place(f->side, 19);
    ref middle = joint_place(f->side, 18);
    if (f->running != 161) return 1;
    if (!joint_striking(f->side, 17)) return 0;
    int meter = power(f->side);
    if (joint_firing(f->side, 17)) {
        if (meter < 126) {
            sound_play(f->side + 2, 14, 0, 96);
            return 1;
        }
        sound_play(f->side + 2, 14, 0, 0);
        power_add(f->side, -126);
        payload(f, 12, 41, 15, 4, 1);
    }
    ref shot = next_shot(base, 0x7770, 0x7d7c, 28);
    ref item = make_shot(shot, middle, in_slot(FUNCTION(ho_grain_a), slot), 45);
    impact_style(item, -1, 512, 256);
    launch_shot(shot, fighter, hand, tip, 8, -128);
    AT(struct projectile, shot)->velocity[1] = draw_int(32) - 16;
    if (!f->mirrored) {
        struct quad *q = AT(struct quad, AT(struct effect, item)->face);
        q->width = -q->width;
    }
    muzzle(f, 17, base + 0x1000);
    return 0;
}

static int32_t hoar_barrage(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    ref torso = joint_place(f->side, 8);
    ref foot = joint_place(f->side, 3);
    ref hand = joint_place(f->side, 13);
    struct effect *glow = AT(struct effect, *AT(ref, base + 0x878c));
    if (glow) {
        struct quad *q = AT(struct quad, glow->face);
        q->width = -q->width;
        for (int i = 0; i < 3; ++i) q->colour[i] = glow->strength;
        glow->strength += 2;
        if (glow->strength > 112) glow->strength = 112;
    }
    hit_light(f->side, hand, torso, base + 0x778c);
    int16_t *angle = AT(int16_t, base + 0x778e);
    *angle = (*angle + 1024) & 4095;
    if (draw_int(100) < 10 && glow && glow->strength >= 49) {
        particles(0x80081880u, 4, torso, f->mirrored);
        ref flash = effect_make(0, 34, foot);
        quad_size(AT(struct effect, flash)->face, 256, 128);
    }
    int32_t *ready = AT(int32_t, base + 0x7788);
    if (f->effect_end == 2 && f->running == 119) {
        int meter = power(f->side);
        int frame = anim_position(fighter);
        if (!*ready) {
            if (meter < 255) {
                sound_play(f->side + 2, 14, 0, 96);
                anim_reset_queue(fighter);
                return 1;
            }
            *ready = 1;
            power_add(f->side, -252);
            payload(f, 12, -1, 15, 2, 1);
        }
        if (!(frame % 6)) {
            ref shot = next_shot(base, 0x7774, 0x77bc, 16);
            if (!*AT(int32_t, base + 0x7774)) return 1;
            ref item = make_shot(shot, hand, FUNCTION(bow_tick), 45);
            impact_style(item, -1, 512, 256);
            launch_shot(shot, fighter, torso, hand, 16, -256);
            struct projectile *p = AT(struct projectile, shot);
            p->velocity[1] = draw_int(32) - 16;
            sound_play(f->side + 2, 13, 0, 0);
            p->trail = 0x800833d8u;
            p->sparks = 9;
        }
    } else payload(f, 16, -1, -1, 3, -1);
    if (f->running == 118 || f->running == 119) return 0;
    *ready = 0;
    return 1;
}

static int32_t returning_saber(ref item, int slot) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *p = AT(struct projectile, shot);
    struct fighter *target = AT(struct fighter, p->target);
    struct fighter *owner = AT(struct fighter, target->rival);
    ref base = in_slot(0x80150000u, slot);
    int side = owner->side;
    struct joint *blade = AT(struct joint, joint_address(side, 20));
    struct joint *hilt = AT(struct joint, joint_address(side, 17));
    int meter = power(side);
    int16_t *angle = AT(int16_t, base + 0x79d0);
    if (p->lifetime-- > 0) {
        for (int i = 0; i < 3; ++i) p->position[i] += p->velocity[i];
    } else {
        int returning = meter < 3 || (target->flags & 0x2800);
        const int32_t *to = AT(const int32_t, returning ? joint_place(side, 13) : joint_place(target->side, 8));
        if (returning && distance3(p->position, to) < 512 && !(owner->flags & 0x2c01)) {
            anim_challenge(target->rival, owner->moves + 122 * 76, 0, 1);
            weapon_table(owner, LUKE, base, 1);
            owner->flags |= 0x8000;
            end_shot(shot);
            return 1;
        }
        if (p->lifetime == -1) sound_play(side + 2, 8, 0, 0);
        p->lifetime = -2;
        for (int i = 0; i < 3; ++i) p->position[i] += (to[i] - p->position[i]) / (returning ? 2 : 8);
        angle[1] = (p->position[0] + p->position[2]) & 4095;
        joint_scale(side, 17, angle);
    }
    power_add(side, -3);
    effect_tick(item);
    effect_at(item, p->position[0], p->position[1], p->position[2]);
    joint_set(side, 17, 0x10000000);
    joint_set(side, 20, 0x10000000);
    for (int i = 0; i < 3; ++i) hilt->override[i] = blade->override[i] = p->position[i];
    track_shot(p->target, shot);
    if (shot_contact(shot, 256)) {
        if (!angle[0]) sound_play(side + 2, 8, 0, 0);
        angle[0] = (angle[0] + 256) & 4095;
        joint_scale(side, 17, angle);
        target->hits = 1;
        target->incoming = p->action;
    }
    return 0;
}

static int32_t luke_cast(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    if (f->running != 121) return 0;
    ref base = in_slot(0x80150000u, slot);
    int meter = power(f->side);
    ref hand = joint_place(f->side, 17), tip = joint_place(f->side, 19);
    if (meter < 126) {
        if (!anim_force(fighter, f->moves + 122 * 76, 0, 1)) return 0;
        effect_make(0, 6, tip);
        return 1;
    }
    int charged = meter >= 252;
    if (!charged && *AT(int32_t, base + 0x79f4)) return 1;
    knockback(f, base + 0x7ab4, charged ? 4096 : -1024);
    power_add(f->side, -63);
    if (charged) payload(f, 242, 41, 14, 4, 1);
    else payload(f, 8, -1, 18, 3, 1);
    current(f)->impact = charged ? 12 : 9;
    particles(charged ? 0x800826f0u : 0x80082338u, 8, tip, f->mirrored);
    ref shot = next_shot(base, 0x79cc, 0x785c, 4);
    effect_make(0, 6, tip);
    ref item = make_shot(shot, hand, in_slot(FUNCTION(ls_return_a), slot), 48);
    struct effect *e = AT(struct effect, item);
    e->life = -1;
    e->scale = 1;
    launch_shot(shot, fighter, hand, tip, 0, -512);
    sound_play(f->side + 2, 8, 0, 0);
    weapon_table(f, LUKE, base, 0);
    f->flags &= ~0x8000u;
    return 1;
}

static void lightning_flash(int32_t x, int32_t z) {
    struct port_room room = port_room_begin();
    int32_t *at = port_room_for(&room, 16);
    at[0] = x;
    at[1] = 2048;
    at[2] = z;
    ref item = effect_make(0, 42, ADDRESS(at));
    struct quad *q = AT(struct quad, AT(struct effect, item)->face);
    q->width = draw_int(100) < 50 ? -1024 : 1024;
    q->height = draw_int(100) < 50 ? -4096 : 4096;
    at[1] = 48;
    struct effect *spot = AT(struct effect, effect_make(0, 44, ADDRESS(at)));
    spot->scale *= 4;
    AT(struct quad, spot->face)->flags |= 0x4000;
    port_room_end(&room);
}

static int32_t lightning(ref fighter, int slot, int dark) {
    struct fighter *f = AT(struct fighter, fighter);
    struct fighter *target = AT(struct fighter, f->rival);
    if (f->effect_end != 11) {
        f->effect = FUNCTION(force_lightning);
        return 0;
    }
    const int32_t *at = AT(const int32_t, joint_place(target->side, 8));
    int meter = power(f->side);
    int age = dark ? anim_position(fighter) : anim_elapsed(fighter);
    if (age < 12 && (!dark || f->running == 153)) {
        if (meter >= 252) return 0;
        if (dark) {
            anim_append(fighter, f->moves + 156 * 76);
            sound_play(f->side + 2, 7, 0, 0);
        } else sound_play(0, 19, 0, 0);
        return 1;
    }
    if (!dark) power_add(f->side, -252);
    else if (meter >= 252) {
        anim_append(fighter, f->moves + 154 * 76);
        anim_append(fighter, f->moves + 155 * 76);
        power_add(f->side, -63);
    }
    int span = dark ? 128 : 64;
    int x = at[0] + draw_int(span) - span / 2;
    if (age % (dark ? 8 : 3) == 0) {
        if (dark) power_add(f->side, -63);
        lightning_flash(x, at[2]);
        payload(f, 236, dark ? 49 : 41, 14, 4, 1);
        target->incoming = *AT(const ref, f->command);
        if (dark) {
            target->hits = 1;
            target->hit_nodes |= 0x100;
            knockback(target, in_slot(0x80157980u, slot), -8192);
        } else target->hits++;
        power_add(f->side, -31);
        if (dark) sound_play(0, 11, 0, 0);
        else sound_play(f->side + 2, 9, 0, 0);
    }
    if (!dark) return f->running != 165;
    return f->running < 153 || f->running > 155 || (f->flags & 0x200);
}

int32_t lightning_tick(ref item) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *s = AT(struct projectile, shot);
    struct fighter *target = AT(struct fighter, s->target);
    int age = anim_elapsed(target->rival);
    int x = s->position[0], z = s->position[2];
    s->position[0] += s->velocity[0];
    s->position[2] += s->velocity[2];
    int y = s->position[1] + s->velocity[1];
    s->position[1] = 2048;
    effect_tick(item);
    effect_at(item, s->position[0], 2048, s->position[2]);
    s->position[1] = y;
    struct quad *q = AT(struct quad, e->face);
    if (draw_int(100) < 50) q->width = -q->width;
    else q->height = -q->height;
    if (s->lifetime-- > 0) {
        track_shot(s->target, shot);
        if (!shot_contact(shot, 256)) {
            if (!(age % 6)) {
                lightning_flash(x, z);
                sound_play(0, 11, 0, 0);
            }
            return 0;
        }
        target->hits++;
        target->incoming = s->action;
        s->velocity[0] = s->velocity[2] = 0;
    }
    end_shot(shot);
    return 1;
}

static int32_t force_shot(ref fighter, int wave) {
    struct fighter *f = AT(struct fighter, fighter);
    ref hand = joint_place(f->side, wave ? 8 : 16);
    ref to = joint_place(AT(struct fighter, f->rival)->side, 8);
    joint_place(f->side, 15);
    int meter = power(f->side);
    int age = wave ? 0 : anim_position(fighter);
    int cost = wave ? 31 : 63;
    if (meter < cost) {
        sound_play(f->side + 2, 7, 0, 0);
        return 1;
    }
    if (!wave && age < 19) return 0;
    power_add(f->side, -cost);
    if (wave) {
        payload(f, 248, 38, 18, 1, 1);
        current(f)->impact = 30;
    } else payload(f, 240, 38, 19, 4, 1);
    struct projectile *s = &g_force_pool[g_force_cursor];
    if (++g_force_cursor >= 3) g_force_cursor = 0;
    ref shot = ADDRESS(s);
    ref item = make_shot(shot, hand, wave ? FUNCTION(blaster_tick) : FUNCTION(lightning_tick), wave ? 52 : 42);
    struct effect *e = AT(struct effect, item);
    e->life = -1;
    if (wave) {
        e->scale *= 4;
        struct quad *q = AT(struct quad, e->face);
        if (f->mirrored) q->width = -q->width;
    } else quad_size(e->face, 1024, 4095);
    launch_shot(shot, fighter, to, hand, wave ? 6 : 48, wave ? 256 : 192);
    sound_play(f->side + 2, 8, 0, 0);
    s->velocity[1] = 0;
    if (!wave) sound_play(0, 11, 0, 0);
    return 1;
}

int32_t force_lightning(ref pad, ref fighter) { (void)pad; return force_shot(fighter, 0); }
int32_t force_wave(ref pad, ref fighter) { (void)pad; return force_shot(fighter, 1); }

int32_t ho_grain_a(ref item) { return sand_tick(item); }
int32_t ho_grain_b(ref item) { return sand_tick(item); }
int32_t ho_sand_a(ref pad, ref fighter) { (void)pad; return hoar_sand(fighter, 0); }
int32_t ho_sand_b(ref pad, ref fighter) { (void)pad; return hoar_sand(fighter, 1); }
int32_t ho_barrage_a(ref pad, ref fighter) { (void)pad; return hoar_barrage(fighter, 0); }
int32_t ho_barrage_b(ref pad, ref fighter) { (void)pad; return hoar_barrage(fighter, 1); }
int32_t ls_return_a(ref item) { return returning_saber(item, 0); }
int32_t ls_return_b(ref item) { return returning_saber(item, 1); }
int32_t ls_cast_a(ref pad, ref fighter) { (void)pad; return luke_cast(fighter, 0); }
int32_t ls_cast_b(ref pad, ref fighter) { (void)pad; return luke_cast(fighter, 1); }
int32_t ls_bolt_a(ref pad, ref fighter) { (void)pad; return lightning(fighter, 0, 0); }
int32_t ls_bolt_b(ref pad, ref fighter) { (void)pad; return lightning(fighter, 1, 0); }
int32_t dv_bolt_a(ref pad, ref fighter) { (void)pad; return lightning(fighter, 0, 1); }
int32_t dv_bolt_b(ref pad, ref fighter) { (void)pad; return lightning(fighter, 1, 1); }

/* Fett's line stays attached (lifetime -1) until he cancels the move or
 * finishes pulling the opponent in. The alternate weapon deals a hit. */
static int32_t cable_tick(ref item, int slot) {
    ref shot = AT(struct effect, item)->source;
    struct projectile *s = AT(struct projectile, shot);
    struct fighter *target = AT(struct fighter, s->target);
    ref owner = target->rival;
    struct fighter *f = AT(struct fighter, owner);
    const int32_t *hand = AT(const int32_t, joint_place(f->side, 16));
    ref chest = joint_place(target->side, 9);
    for (int i = 0; i < 3; ++i) s->position[i] += s->velocity[i];
    if (s->lifetime >= 0) --s->lifetime;
    if ((f->running != 168 && f->running != 170) || !s->lifetime || anim_type(owner) < 25)
        goto release;
    if (shot_contact(shot, 192) && s->lifetime > 0) {
        if ((target->flags & 0xc81) || (current(target)->flags & 0x40000000)) goto release;
        if (*AT(int32_t, in_slot(0x8015841cu, slot))) {
            target->hits = 1;
            target->incoming = s->action;
            return 1;
        }
        s->lifetime = -1;
        body_aim(f->side ^ 1, f->side);
        body_aim(f->side, f->side ^ 1);
        if (anim_priority(s->target, f->moves + 110 * sizeof(struct move), 45, 0, 0)) {
            if (anim_priority(owner, f->moves + 170 * sizeof(struct move), 45, 0, 0)) {
                sound_play(f->side + 2, 13, 0, 0);
                target->flags |= 0x4000000;
            }
            return 1;
        }
    }
    if (s->lifetime == -1) point_copy(s->position, chest);
    effect_line(item, hand, s->position);
    return 0;

release:
    anim_append(owner, f->moves + 169 * sizeof(struct move));
    end_shot(shot);
    sound_play(f->side + 2, 13, 0, 0);
    return 1;
}

static void grenade_speed(struct effect *e, const struct projectile *s, int height) {
    e->strength = 120;
    e->life = 0;
    e->angles[0] = s->velocity[0];
    e->angles[1] = height;
    e->angles[2] = s->velocity[2];
}

static int32_t fett_grenade(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    if (!joint_firing(f->side, 13)) return 0;
    if (power(f->side) < 63) {
        sound_play(f->side + 2, 17, 0, 0);
        return 1;
    }
    power_add(f->side, -63);
    current(f)->flags |= 4;
    ref hand = joint_place(f->side, 12);
    ref tip = joint_place(f->side, 13);
    ref shot = next_shot(in_slot(0x80150000u, slot), 0x81a4, 0x8448, 12);
    ref item = make_shot(shot, tip, FUNCTION(grenade_tick), 8);
    impact_style(item, 12, 192, 96);
    launch_shot(shot, fighter, hand, tip, 300, -128);
    grenade_speed(AT(struct effect, item), AT(const struct projectile, shot), 8000);
    return 1;
}

static int32_t fett_wrist(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    ref base = in_slot(0x80150000u, slot);
    ref arm = joint_place(f->side, 15);
    ref hand = joint_place(f->side, 16);
    int32_t *burst = AT(int32_t, base + 0x81a8);
    int alt = *AT(int32_t, base + 0x841c);
    if (f->effect_end == 3) {
        int charge = power(f->side);
        if (!joint_firing(f->side, 16)) return 0;
        effect_make(0, 6, hand);
        if (charge < 126) goto empty;
        power_add(f->side, -126);
        sound_play(f->side + 2, 12, 0, 0);
        ref shot = next_shot(base, 0x81a4, 0x8448, 12);
        ref chest = joint_place(AT(const struct fighter, f->rival)->side, 9);
        ref item = effect_take(32);
        effect_line(item, AT(const int32_t, chest), AT(const int32_t, hand));
        effect_colour(item, AT(const uint8_t, base + 0x1008));
        struct move *m = current(f);
        payload(f, alt ? 231 : 255, alt ? 38 : -1, alt ? 19 : 0, alt ? 3 : m->level, 1);
        m->impact = alt ? 8 : 30;
        bind_shot(item, shot, in_slot(FUNCTION(bf_wire_a), slot));
        launch_shot(shot, fighter, chest, hand, 24, 192);
        AT(struct projectile, shot)->velocity[1] = 0;
        return 1;
    }
    if (joint_firing(f->side, 16) || *burst > 0) {
        int charge = power(f->side);
        if (joint_firing(f->side, 16)) *burst = 0;
        if (!*burst) {
            if (charge < 63) goto empty;
            power_add(f->side, -63);
            sound_play(f->side + 2, 16, 0, 0);
        }
        ref shot = base + 0x8898 + *burst * sizeof(struct projectile);
        if (++*burst >= 16) {
            *burst = 0;
            return 1;
        }
        current(f)->response = alt ? 20 : 12;
        ref item = make_shot(shot, hand, FUNCTION(blaster_tick), alt ? 40 : 9);
        impact_style(item, 11, 512, 256);
        launch_shot(shot, fighter, arm, hand, 8 + draw_int(4), -256);
        AT(struct projectile, shot)->velocity[1] = draw_int(16) - 8;
        if (!f->mirrored) {
            struct quad *q = AT(struct quad, AT(struct effect, item)->face);
            q->width = -q->width;
        }
        current(f)->flags |= 4;
        muzzle(f, 16, base + 0x100c + alt * 8);
    }
    return f->running != 121;
empty:
    sound_play(f->side + 2, 17, 0, 0);
    return 1;
}

/* Leia's grenade can split twice. A depleted meter prevents a further
 * split. Both children launch relative to the target's current position. */
static void leia_children(ref fighter, ref at, ref action, int generation, int slot) {
    const struct fighter *f = AT(const struct fighter, fighter);
    if (power(f->side) < 7) {
        sound_play(f->side + 2, 14, 0, 0);
        return;
    }
    power_add(f->side, -7);
    struct port_room room = port_room_begin();
    int32_t *dest = port_room_for(&room, 16);
    ref base = in_slot(0x80150000u, slot);
    for (int i = 0; i < 2; ++i) {
        ref target = joint_place(AT(const struct fighter, f->rival)->side, 0);
        point_copy(dest, target);
        dest[0] += draw_int(128) - 64;
        dest[2] += draw_int(128) - 64;
        ref shot = next_shot(base, 0x83b8, 0x8488, 16);
        struct projectile *s = AT(struct projectile, shot);
        ref item = make_shot(shot, at, in_slot(FUNCTION(le_split_a), slot), 13);
        impact_style(item, 12, 192, 96);
        int lifetime = draw_int(8) + 300;
        launch_shot(shot, fighter, at, ADDRESS(dest), lifetime, -96 - draw_int(64));
        s->action = action;
        s->age = generation;
        grenade_speed(AT(struct effect, item), s, 12000 + draw_int(4096));
    }
    port_room_end(&room);
}

static void leia_bounce(ref item, struct effect *e, struct projectile *s, int sentry) {
    effect_uv(item + 0x38, e->face);
    if (e->at[1] < 0) {
        e->at[1] = 0;
        e->life = 0;
        e->angles[0] -= e->angles[0] / 8;
        e->angles[1] -= e->angles[1] / (sentry ? 2 : 3);
        e->angles[2] -= e->angles[2] / 8;
        if (e->angles[1] < 256) e->angles[1] = 0;
        else if (e->angles[1] > 2048) sound_play(sentry ? 0 : 1, sentry ? 9 : 0, 0, 32);
    }
    if (e->angles[1]) {
        particle_fall(item);
        for (int i = 0; i < 3; ++i) s->position[i] = e->at[i];
    }
}

static int32_t split_tick(ref item, int slot) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *s = AT(struct projectile, shot);
    struct fighter *target = AT(struct fighter, s->target);
    ref owner = target->rival;
    leia_bounce(item, e, s, 0);
    track_shot(s->target, shot);
    int expired = --s->lifetime <= 0 || !e->angles[1];
    if (expired || inside_ring(s->position)) {
        if (!expired && (!shot_contact(shot, 96) || s->lifetime >= 292)) return 0;
        if (--s->age > 0) leia_children(owner, shot + 12, s->action, s->age, slot);
        if (!expired) {
            ++target->hits;
            target->incoming = s->action;
        }
    }
    particles(0x80081e30u, 10, shot + 12, AT(const struct fighter, owner)->mirrored);
    end_shot(shot);
    sound_play(0, 8, 0, 0);
    return 1;
}

static void sentry_fire(ref base, ref body, ref target) {
    struct projectile *s = AT(struct projectile, body);
    ref fighter = s->action;
    particles(0x800826f0u, 8, body + 12, -1);
    sound_play(0, 11, 0, 0);
    ref shot = next_shot(base, 0x83b8, 0x8488, 16);
    launch_shot(shot, fighter, target, body + 12, 32, 512);
    beam(shot, 5, body + 12, -768, 64, 1);
    struct projectile *bolt = AT(struct projectile, shot);
    bolt->action = base + 0x8a54;
    bolt->vertical = s->vertical;
}

static int32_t sentry_tick(ref item, int slot) {
    struct effect *e = AT(struct effect, item);
    ref shot = e->source;
    struct projectile *s = AT(struct projectile, shot);
    struct fighter *f = AT(struct fighter, AT(struct fighter, s->target)->rival);
    leia_bounce(item, e, s, 1);
    if (!e->angles[1]) {
        if (s->lifetime > 0) {
            effect_make(0, 34, shot + 12);
            sound_play(0, 10, 0, 0);
            s->lifetime = -1;
        } else {
            ref head = joint_place(f->side ^ 1, 8);
            if (e->at[1] < AT(const int32_t, head)[1]) shift_quad(item, 0, 32, 0);
            s->position[1] = e->at[1];
            if (!(s->lifetime & 15)) sentry_fire(in_slot(0x80150000u, slot), shot, head);
        }
    }
    int expired = --s->lifetime < -96;
    if (!expired && inside_ring(s->position)) return 0;
    particles(expired ? 0x80082530u : 0x80081ce0u, expired ? 8 : 6, shot + 12, f->mirrored);
    end_shot(shot);
    sound_play(0, 8, 0, 0);
    if (expired) f->flags &= ~0x10000000u;
    return 1;
}

static int32_t leia_grenade(ref fighter, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    if (!joint_firing(f->side, 13)) return 0;
    int meter = power(f->side);
    ref base = in_slot(0x80150000u, slot);
    int sentry = f->effect_end == 3 && meter >= 252;
    ref callback;
    int type;
    if (sentry) {
        power_add(f->side, -252);
        knockback(f, base + 0x8b00, 128);
        struct move *m = AT(struct move, base + 0x8a54);
        m->flags = 4;
        m->damage = 241;
        m->impact = 12;
        m->hit_sound = 40;
        m->response = 8;
        m->level = 4;
        f->flags |= 0x10000000;
        callback = in_slot(FUNCTION(le_sentry_a), slot);
        type = 50;
    } else if (f->effect_end == 2 && meter >= 126) {
        power_add(f->side, -126);
        payload(f, 234, 38, 19, 4, 1);
        callback = FUNCTION(blast_tick);
        type = 12;
    } else if (meter >= 63 && f->effect_end != 2) {
        int split = f->effect_end == 3 && meter >= 189;
        power_add(f->side, split ? -189 : -63);
        payload(f, 234, 49, 12, 4, 1);
        callback = split ? in_slot(FUNCTION(le_split_a), slot) : FUNCTION(grenade_tick);
        type = split ? 13 : 8;
    } else {
        sound_play(f->side + 2, 14, 0, 0);
        return 1;
    }
    ref hand = joint_place(f->side, 12);
    ref tip = joint_place(f->side, 13);
    ref shot = next_shot(base, 0x83b8, 0x8488, 16);
    ref item = make_shot(shot, tip, callback, type);
    impact_style(item, 12, 192, 96);
    launch_shot(shot, fighter, hand, tip, sentry ? 150 : 300, -128);
    struct projectile *s = AT(struct projectile, shot);
    s->age = 3;
    if (sentry) s->action = fighter;
    grenade_speed(AT(struct effect, item), s, sentry ? 7000 : 8000);
    s->vertical = *AT(const int32_t, base + 0x8b04);
    return 1;
}

static void damp_swing(ref amplitude, ref output, ref clock) {
    int16_t *amp = AT(int16_t, amplitude);
    int16_t *offset = AT(int16_t, output);
    int16_t *phase = AT(int16_t, clock);
    for (int i = 0; i <= 2; i += 2) {
        phase[i] += 81;
        int angle = ((phase[i] * 26500 >> 12) * 651) >> 12;
        amp[i] -= phase[i] * 14 >> 12;
        if (amp[i] < 0) amp[i] = 0;
        int16_t displacement = (amp[i] * rsin(angle)) >> 12;
        offset[i] = displacement * 651 >> 12;
    }
}

int32_t bf_wire_a(ref item) { return cable_tick(item, 0); }
int32_t bf_wire_b(ref item) { return cable_tick(item, 1); }
int32_t bf_grenade_a(ref pad, ref fighter) { (void)pad; return fett_grenade(fighter, 0); }
int32_t bf_grenade_b(ref pad, ref fighter) { (void)pad; return fett_grenade(fighter, 1); }
int32_t bf_wrist_a(ref pad, ref fighter) { (void)pad; return fett_wrist(fighter, 0); }
int32_t bf_wrist_b(ref pad, ref fighter) { (void)pad; return fett_wrist(fighter, 1); }

void le_dampen_a(ref amplitude, ref output, ref unused, ref clock) { (void)unused; damp_swing(amplitude, output, clock); }
void le_dampen_b(ref amplitude, ref output, ref unused, ref clock) { (void)unused; damp_swing(amplitude, output, clock); }
void le_scatter_a(ref fighter, ref at, ref action, int32_t generation) { leia_children(fighter, at, action, generation, 0); }
void le_scatter_b(ref fighter, ref at, ref action, int32_t generation) { leia_children(fighter, at, action, generation, 1); }
int32_t le_split_a(ref item) { return split_tick(item, 0); }
int32_t le_split_b(ref item) { return split_tick(item, 1); }
int32_t le_sentry_a(ref item) { return sentry_tick(item, 0); }
int32_t le_sentry_b(ref item) { return sentry_tick(item, 1); }
int32_t le_grenade_a(ref pad, ref fighter) { (void)pad; return leia_grenade(fighter, 0); }
int32_t le_grenade_b(ref pad, ref fighter) { (void)pad; return leia_grenade(fighter, 1); }
