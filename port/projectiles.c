/* Contact, lifetime and geometry for the projectiles in the US PLRs. */
#include "specials.h"
#include "collision.h"
#include "geometry.h"
#include "joints.h"
#include "reactions.h"
#include "scene.h"
#include "port_names.h"

int32_t shot_contact(ref shot, int32_t radius) {
    struct projectile *s = AT(struct projectile, shot);
    if (!s || !s->target) return 0;
    struct fighter *f = AT(struct fighter, s->target);
    int side = f->side;
    if ((unsigned)side >= 2) return 0;
    const struct hit_range *hit = AT(const struct hit_range, f->ranges);
    for (int i = 0; i < 20; ++i) {
        uint32_t n = g_target_order[i];
        const struct joint_row *row = (n & 0x2000) ? &g_equipment[side] : &g_nodes[side];
        if ((n & 0xfff) >= 32) continue;
        struct joint *j = AT(struct joint, row->slot[n & 0xfff]);
        if (!j) continue;
        int limit = radius + ((int32_t)(hit[n].radius[0] * (uint32_t)f->speed) >> 12);
        int k;
        for (k = 0; k < 3; ++k) {
            int32_t gap = s->position[k] - j->place[k];
            if (gap > limit || -gap > limit) break;
        }
        if (k < 3) continue;
        for (k = 0; k < 3; ++k) g_hit_point[side].at[k] = (s->position[k] + j->place[k]) / 2;
        uint32_t mask = 1u << (n & 31);
        /* A protected joint still intercepts the shot. */
        if (!(f->vulnerable & mask)) return 0;
        j->marks |= 0x20000;
        f->hit_nodes |= mask;
        f->hit_point = ADDRESS(&g_hit_point[side]);
        g_hit_normal[side].at[0] = s->velocity[0];
        g_hit_normal[side].at[1] = s->vertical;
        g_hit_normal[side].at[2] = s->velocity[2];
        f->hit_normal = ADDRESS(&g_hit_normal[side]);
        return 1;
    }
    return 0;
}

void bind_shot(ref item, ref shot, ref callback) {
    AT(struct projectile, shot)->effect = item;
    struct effect *e = AT(struct effect, item);
    e->source = shot;
    e->tick = callback;
}

ref make_shot(ref shot, ref point, ref callback, int32_t style) {
    ref item = effect_make(0, style, point);
    if (item) bind_shot(item, shot, callback);
    return item;
}

void end_shot(ref shot) { projectiles_clear(shot, 1); }

void vector_angles(int16_t out[3], const int32_t vector[3]) {
    int32_t length = SquareRoot0((uint32_t)vector[0] * vector[0] + (uint32_t)vector[2] * vector[2]);
    out[2] = 0;
    out[1] = ratan2(vector[0], vector[2]);
    out[0] = -ratan2(vector[1], length);
}

void quad_tint(ref face, int32_t r, int32_t g, int32_t b) {
    struct quad *q = AT(struct quad, face);
    q->colour[0] = r & 255;
    q->colour[1] = g & 255;
    q->colour[2] = b & 255;
}

void quad_palette(ref face, int32_t clut) {
    struct quad *q = AT(struct quad, face);
    q->clut0 = q->clut1 = clut;
}

void quad_page(ref face, int32_t page) {
    struct quad *q = AT(struct quad, face);
    q->page0 = q->page1 = page;
}

static void translate(struct quad *q, const int32_t d[3]) {
    for (int i = 0; i < 4; ++i)
        for (int j = 0; j < 3; ++j) q->corner[i][j] += d[j];
}

void shift_shot(ref item, const int32_t delta[3]) {
    translate(AT(struct quad, AT(struct effect, item)->face), delta);
}

void shift_quad(ref item, int32_t x, int32_t y, int32_t z) {
    struct effect *e = AT(struct effect, item);
    int32_t d[3] = {x, y, z};
    translate(AT(struct quad, e->face), d);
    for (int j = 0; j < 3; ++j) e->at[j] += d[j];
}

static void quad_matrix(struct effect *e, int w, int h) {
    struct quad *q = AT(struct quad, e->face);
    psyq_matrix m = {0};
    RotMatrix(e->spin, &m);
    PushMatrix();
    for (int i = 0; i < 4; ++i) {
        int16_t p[3] = {i & 1 ? w : -w, i & 2 ? h : -h, 0}, turned[3];
        ApplyMatrixSV(&m, p, turned);
        for (int j = 0; j < 3; ++j) q->corner[i][j] = turned[j] + e->at[j];
    }
    PopMatrix();
}

void spin_quad(ref item, int32_t x, int32_t y, int32_t z) {
    struct effect *e = AT(struct effect, item);
    const struct quad *q = AT(const struct quad, e->face);
    int w = (q->width / 2 * e->scale) >> 12;
    int h = (q->height / 2 * e->scale) >> 12;
    e->spin[0] += x;
    e->spin[1] += y;
    e->spin[2] += z;
    quad_matrix(e, w, h);
}

void relax_quad(ref item) {
    struct effect *e = AT(struct effect, item);
    const struct quad *q = AT(const struct quad, e->face);
    for (int i = 0; i < 3; ++i) e->spin[i] >>= 3;
    quad_matrix(e, q->width / 2, q->height / 2);
}

static void turn(struct quad *q, const psyq_matrix *m) {
    for (int i = 0; i < 4; ++i) {
        int16_t v[3] = {q->corner[i][0], q->corner[i][1], q->corner[i][2]};
        ApplyMatrixSV(m, v, q->corner[i]);
    }
}

void rotate_shot(ref item, const int16_t angles[3]) {
    struct effect *e = AT(struct effect, item);
    struct quad *q = AT(struct quad, e->face);
    const psyq_matrix unit = *AT(const psyq_matrix, 0x80019508u);
    psyq_matrix m = unit;
    PushMatrix();
    for (int i = 0; i < 3; ++i) e->spin[i] = angles[i];
    /* Round each axis separately. Combining them changes short bolts. */
    turn(q, RotMatrixZ(angles[2], &m));
    m = unit;
    turn(q, RotMatrixX(angles[0], &m));
    m = unit;
    turn(q, RotMatrixY(angles[1], &m));
    PopMatrix();
}

static void strip(ref item, int length, int radius, int16_t angles[3], const int32_t at[3]) {
    struct quad *q = AT(struct quad, AT(struct effect, item)->face);
    q->flags = 4;
    for (int i = 0; i < 4; ++i) {
        q->corner[i][0] = 0;
        q->corner[i][1] = i & 2 ? -radius : radius;
        q->corner[i][2] = i & 1 ? length : 0;
    }
    rotate_shot(item, angles);
    shift_shot(item, at);
}

ref shot_faces(ref shot, int32_t type, const int32_t at[3], int32_t length,
               int32_t radius, int16_t angles[3]) {
    struct projectile *s = AT(struct projectile, shot);
    ref front = s->effect, back = front ? s->cross : 0;
    int divisor = front ? 1 : 2;
    /* effect_make records the address as well as the coordinates. */
    struct port_room room = port_room_begin();
    int32_t *p = port_room_for(&room, 64);
    if (!front) {
        front = effect_make(0, type, ADDRESS(p));
        if (!front) {
            port_room_end(&room);
            return 0;
        }
    }
    for (int i = 0; i < 3; ++i) p[i] = at[i] + s->velocity[i] / divisor;
    strip(front, length, radius, angles, p);
    if (!back) back = effect_make(0, type, ADDRESS(p));
    if (back) {
        angles[2] += 1024;
        strip(back, length, radius, angles, p);
        s->cross = back;
    }
    port_room_end(&room);
    return front;
}
