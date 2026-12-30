/* Sparks, short-lived light on the defender, screen flashes and particle
 * lists. The lists and the colours stay in the player's executable. */
#include "reactions.h"
#include "animation.h"
#include "collision.h"
#include "geometry.h"
#include "joints.h"
#include "scene.h"
#include "sound.h"
#include "timers.h"
#include "port_names.h"

void flash_screen(ref colour) {
    const uint8_t *rgb = (const uint8_t *)port_ram(colour);
    for (int i = 0; i < 3; ++i) g_flash_colour[i] = rgb[i];
    g_flash_ticks = 4;
}

void hit_light(int32_t side, ref origin, ref target, ref colour) {
    /* After a hit the origin has already been cleared. Physical address
     * zero is readable on the console, so it is distinct from C NULL. */
    const int32_t *a = (const int32_t *)port_ram(origin);
    const int32_t *b = (const int32_t *)port_ram(target);
    const int16_t *rgb = (const int16_t *)port_ram(colour);
    psyq_vector v = {a[0] - b[0], a[1] - b[1], a[2] - b[2], 0}, normal;
    int32_t magnitude = VectorNormal(&v, &normal);
    g_hit_direction[side][0] = normal.x * 8;
    g_hit_direction[side][1] = normal.y * 8;
    g_hit_direction[side][2] = normal.z * 8;
    uint32_t level = 0x800000u / (SquareRoot0(magnitude) + 1u);
    if (level > 4095) level = 4095;
    if (level < 256) level = 1;
    for (int i = 0; i < 3; ++i)
        g_light_colors[side][i] = (rgb[i] * level) >> 12;
}

int32_t spark_tick(ref item) {
    struct effect *e = AT(struct effect, item);
    struct quad *face = AT(struct quad, e->face);
    particle_fall(item);
    effect_uv(item + 0x38, e->face);
    if (e->strength > 8) e->strength -= 8;
    for (int i = 0; i < 3; ++i) face->colour[i] = e->strength;
    if (e->at[1] >= 0) return e->at[1];
    e->life = 0;
    e->strength = 80;
    e->angles[1] -= e->angles[1] / 3;
    if (e->angles[1] >= 256) return 0;
    e->flags |= 1;
    face = AT(struct quad, e->face);
    if (face->flags & 1) return 1;
    return face->flags |= 1;
}

void guard_sparks(ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    const int32_t *normal = (const int32_t *)port_ram(f->hit_normal);
    int x = normal[0] >> 6, y = ((normal[1] * 4000) >> 12) + 6000, z = normal[2] >> 6;
    for (int i = 0; i < 3; ++i) {
        ref item = spark_at(f->side, i ? 16 : 13, i == 2 ? 33 : 3);
        if (!item) continue;
        if (i == 2) impact_style(item, 3, 512, 256);
        struct effect *e = AT(struct effect, item);
        e->angles[0] = x;
        e->angles[1] = 0;
        e->angles[2] = z;
    }
    for (int i = 0; i < 3; ++i) {
        ref item = effect_make(0, 30, f->hit_point);
        if (!item) continue;
        struct effect *e = AT(struct effect, item);
        e->strength = 120;
        e->angles[0] = (i == 1 ? -x : x) + draw_int(16);
        e->angles[1] = y + draw_int(2000);
        e->angles[2] = (i == 2 ? -z : z) + draw_int(16);
        e->tick = FUNCTION(spark_tick);
    }
}

void arc_endpoint(int32_t out[3], const int16_t offset[3], ref origin) {
    int16_t angles[3];
    for (int i = 0; i < 3; ++i) angles[i] = draw_int(4095);
    psyq_matrix rotation = {0};
    psyq_vector delta;
    PushMatrix();
    RotMatrix(angles, &rotation);
    ApplyMatrix(&rotation, offset, &delta);
    PopMatrix();
    const int32_t *v = (const int32_t *)port_ram(origin);
    out[0] = delta.x + v[0];
    out[1] = delta.y + v[1];
    out[2] = delta.z + v[2];
}

void impact_arc(ref origin, int32_t length) {
    int16_t offset[3] = {length, g_arc_vector[1], g_arc_vector[2]};
    ref item = particles(0x80082060u, 1, origin, 0);
    if (!item) return;
    struct quad *q = AT(struct quad, AT(struct effect, item)->face);
    q->flags = 4;
    int32_t tip[3];
    arc_endpoint(tip, offset, origin);
    const int32_t *at = (const int32_t *)port_ram(origin);
    for (int i = 0; i < 3; ++i) {
        q->corner[0][i] = q->corner[2][i] = at[i];
        q->corner[1][i] = q->corner[3][i] = tip[i];
    }
    q->corner[2][1] -= 64;
    q->corner[3][1] -= 256;
}

static void arcs(ref point, int count, int length) {
    for (int i = 0; i < count; ++i) impact_arc(point, length);
}

static void freeze(ref who, int duration) {
    struct fighter *f = AT(struct fighter, who);
    f->flags |= 2;
    anim_set_flag(who);
    f->safe_until = g_clock + duration;
}

void play_impact(ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    ref rival = f->rival, chest = joint_place(f->side, 8);
    ref hit = f->hit_point;
    int mirror = f->mirrored;
    const ref white = 0x800aaf8cu;
    switch (g_impact_type) {
    case 0: particles(0x80081a08u, 3, hit, mirror); return;
    case 1: particles(0x80081b20u, 3, hit, mirror); return;
    case 2: particles(0x80081ab0u, 2, hit, mirror); return;
    case 3: particles(0x800817a0u, 4, hit, mirror); return;
    case 6:
        arcs(hit, 5, 2048);
        particles(0x80082ae0u, 2, hit, mirror);
        break;
    case 7: particles(0x80081a08u, 3, hit, mirror); break;
    case 8: particles(0x80081ce0u, 6, hit, mirror); break;
    case 9:
        arcs(hit, 4, 2048);
        particles(0x80081bc8u, 5, hit, mirror);
        break;
    case 10:
        g_impact_delay = AT(const struct move, g_strike)->impact;
        arcs(chest, 12, 3072);
        particles(0x80082ae0u, 2, chest, mirror);
        return;
    case 11:
        freeze(fighter, 3072);
        freeze(rival, 3072);
        arcs(chest, 5, 2048);
        spark_at(f->side, 8, 33);
        break;
    case 12:
        impact_flash(fighter, 20, 7);
        flash_screen(0x800aaf90u);
        sound_play(0, 14, 0, 0);
        return;
    case 13:
        impact_flash(fighter, 21, 7);
        sound_play(0, 15, 0, 0);
        return;
    case 14:
        impact_flash(fighter, 22, 48);
        flash_screen(white);
        sound_play(0, 15, 0, 0);
        return;
    case 15:
        particles(0x800822c8u, 2, hit, mirror);
        impact_flash(fighter, 45, 45);
        break;
    case 16:
        arcs(hit, 4, 2048);
        particles(0x80081ce0u, 6, hit, mirror);
        impact_flash(fighter, 20, 7);
        flash_screen(0x800aaf94u);
        return;
    case 17: particles(0x80081960u, 3, hit, mirror); return;
    case 18:
        arcs(hit, 4, 2048);
        particles(0x80081e30u, 10, hit, mirror);
        break;
    case 19:
        particles(0x80081e30u, 10, chest, mirror);
        f->reaction[1] += 4096;
        stagger(fighter);
        break;
    case 20:
        impact_flash(fighter, 22, 48);
        flash_screen(white);
        sound_play(0, 17, 0, 0);
        freeze(rival, 1024);
        return;
    case 21: case 22: {
        ref where = g_impact_type == 21 ? chest : joint_place(f->side, 9);
        arcs(where, 5, 2048);
        particles(0x80082ae0u, 2, where, mirror);
        break;
    }
    case 23: break;
    default: return;
    }
    flash_screen(white);
}
