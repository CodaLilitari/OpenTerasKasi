/* Secondary movement on the original packed geometry. The attachments
 * carry a private history in each player's copy of its PLR. */
#include "cloth.h"
#include "body.h"
#include "geometry.h"
#include "joints.h"
#include "materials.h"
#include "timers.h"
#include "port_names.h"

struct vector { int16_t v[3], pad; };
struct moving_vertex {
    struct vector current, target, divisor;
};

static struct surface *mesh(int side, int id) {
    const struct joint *j = AT(const struct joint, joint_address(side, id));
    return AT(struct surface, j->surface);
}

static void two_sided(struct surface *s) {
    AT(struct face_group, s->groups)->flags |= 0x4000;
}

void vader_init(ref fighter, int slot) {
    int side = AT(const struct fighter, fighter)->side;
    struct surface *s = mesh(side, 8194);
    two_sided(s);
    struct vector *rest = AT(struct vector, in_slot(0x801578a0u, slot));
    for (int i = 0; i < 28; i++) {
        vertex_get(s->points, i, rest[i].v);
        rest[i].v[1] -= rest[i].v[1] / 2;
    }
    *AT(int32_t, in_slot(0x801573bcu, slot)) = 1;
}

/* Each vertex follows a delayed pair of reference shapes and a sine.
 * Running shortens the shape delay. */
struct cape {
    uint16_t speed, wave, phase, history, points;
};
static const struct cape vader = {0x73c0, 0x7668, 0x76a8, 0x76e4, 28};
static const struct cape fett = {0x81b8, 0x82e0, 0x8300, 0x831c, 12};
struct shapes { ref a[16], b[16]; int32_t weight[32]; };

static void shape_pair(ref base, const struct cape *cape, ref a, ref b) {
    struct shapes *shapes = AT(struct shapes, base + cape->history);
    int32_t *phase = AT(int32_t, base + cape->phase);
    uint8_t *ready = AT(uint8_t, base + cape->wave + 4);
    uint8_t *delay = ready + 4, *offset = delay + cape->points;
    if (!*ready) {
        for (int i = 0; i < 16; i++) {
            shapes->a[i] = a;
            shapes->b[i] = b;
        }
        for (int i = 0; i < 32; i++) shapes->weight[i] = 0;
        for (int i = 0; i < cape->points; i++) {
            delay[i] *= 2;
            offset[i] *= 8;
        }
        *ready = 1;
    }
    for (int i = 31; i > 0; i--) shapes->weight[i] = shapes->weight[i - 1];
    shapes->weight[0] = rsin(*phase);
    *phase += 100;
    for (int i = 15; i > 0; i--) {
        shapes->a[i] = shapes->a[i - 1];
        shapes->b[i] = shapes->b[i - 1];
    }
    shapes->a[0] = a;
    shapes->b[0] = b;

    const int fast = *AT(const int32_t, base + cape->speed + 4) != 0;
    struct moving_vertex *v = AT(struct moving_vertex, base + cape->speed + 8);
    for (int i = 0; i < cape->points; i++) {
        int frame = delay[i] >> fast;
        int k = shapes->weight[offset[i]];
        const struct vector *p = AT(const struct vector, shapes->a[frame]);
        const struct vector *q = AT(const struct vector, shapes->b[frame]);
        for (int j = 0; j < 3; j++)
            v[i].target.v[j] = ((4000 + k) * p[i].v[j] + (4000 - k) * q[i].v[j]) / 8000;
    }
}

static void settle(ref base, const struct cape *cape) {
    int16_t speed = *AT(const int32_t, base + cape->speed);
    struct moving_vertex *v = AT(struct moving_vertex, base + cape->speed + 8);
    for (int i = 0; i < cape->points; i++) {
        for (int j = 0; j < 3; j++) {
            v[i].divisor.v[j] = speed;
            v[i].current.v[j] += (v[i].target.v[j] - v[i].current.v[j]) / speed;
        }
        if (cape == &fett) v[i].current.v[2] -= 10;
    }
    if (cape == &fett) *AT(int32_t, base + 0x81b4) = 1;
}

static void fett_shape(ref base, const struct fighter *f, const int16_t *step, int rise, int heading) {
    int32_t *clock = AT(int32_t, base + 0x830c);
    ref *idle = AT(ref, base + 0x8304);
    if (++*clock >= 31) {
        *clock = 0;
        int choice = draw_int(100);
        idle[0] = choice < 20 ? 0x80080800u : choice < 40 ? 0x800808c0u :
                  choice < 70 ? 0x80080860u : 0x80080aa0u;
    }
    ref a = idle[0], b = idle[1];
    int speed = step[0] || step[1] || step[2] ? 3 : 9;
    if (step[2] > 0) {
        a = 0x80080a40u;
        b = 0x80080980u;
        if (step[2] >= 201) speed = 2;
    }
    if (step[2] < 0) {
        a = 0x800808c0u;
        b = 0x80080800u;
    }
    if (f->flags & 1) {
        int32_t *lift = AT(int32_t, base + 0x8310);
        if (rise >= 163) *lift = 1;
        if (*lift > 0) {
            a = 0x800808c0u;
            if (rise >= 163) { b = 0x80080800u; speed = 2; }
            else if (rise <= 0) { a = b = 0x800809e0u; speed = 4; }
            else { b = 0x80080860u; speed = 6; }
        }
    }
    *AT(int32_t, base + fett.speed) = speed;
    *AT(int32_t, base + fett.speed + 4) = 1;
    *AT(int32_t, base + 0x8314) = heading;
    shape_pair(base, &fett, a, b);
}

static void vader_shape(ref base, const struct fighter *f, const int16_t *step, int rise, int heading) {
    int32_t *clock = AT(int32_t, base + 0x76b8);
    ref *idle = AT(ref, base + 0x76ac);
    if (++*clock >= 31) {
        *clock = 0;
        idle[0] = draw_int(100) >= 50 ? 0x80080ee0u : 0x800816c0u;
        idle[1] = 0x80080d20u;
    }
    ref a = idle[0], b = idle[1];
    int speed = step[0] || step[1] || step[2] ? 3 : 9, fast = 0;
    if (f->flags & 0x80) { a = base + 0x78a0; b = 0x80080e00u; }
    if (step[2] > 0) {
        a = 0x80081180u;
        b = 0x80081260u;
        if (step[2] >= 201) { speed = 2; fast = 1; }
    }
    if (step[2] < 0) a = b = 0x80080d20u;
    if (step[0]) {
        fast = 1;
        a = 0x80081260u;
        b = step[0] > 0 ? 0x80080c40u : 0x80080b60u;
    }
    if (step[1]) a = b = step[1] > 0 ? 0x800816c0u : 0x800815e0u;

    int32_t *land = AT(int32_t, base + 0x76bc);
    int32_t *lift = AT(int32_t, base + 0x76c0);
    if ((f->flags & 1) && rise >= 163) *lift = 1;
    if ((f->flags & 1) && *lift > 0) {
        *land = 15;
        fast = rise >= 163;
        if (fast) { speed = 2; a = b = 0x800816c0u; }
        else if (rise <= 0) { speed = 4; a = idle[0]; b = idle[1]; }
        else { speed = 6; a = 0x80081500u; b = 0x80080e00u; }
    } else if (*land > 0) {
        *land = *lift = 0;
        fast = 1;
        speed = 5;
        a = idle[0];
        b = idle[1];
    }

    /* The cape uses 4000 units per turn here, distinct from GTE angles. */
    int32_t *previous = AT(int32_t, base + 0x76c8);
    int32_t *left = AT(int32_t, base + 0x76cc), *right = AT(int32_t, base + 0x76d0);
    int delta = *previous - heading;
    while (delta < 0) delta += 4000;
    if (delta >= 100 && delta < 2000) *left = 30;
    if (*left > 0) {
        --*left;
        speed = 8;
        fast = 0;
        a = 0x80080b60u;
        b = 0x80081340u;
    }
    while (delta > 0) delta -= 4000;
    if (delta <= -100 && delta > -2000) *right = 30;
    if (*right > 0) {
        --*right;
        speed = 8;
        fast = 0;
        a = 0x80080c40u;
        b = 0x80081420u;
    }
    *previous = heading;
    *AT(int32_t, base + vader.speed) = speed;
    *AT(int32_t, base + vader.speed + 4) = fast;
    shape_pair(base, &vader, a, b);
}

static void cape_swing(ref fighter, enum template_id id, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    int side = f->side;
    ref base = in_slot(0x80150000u, slot);
    const struct cape *cape = id == FETT ? &fett : &vader;
    joint_base(side, 8);
    int16_t *mount = AT(int16_t, joint_base(side, 8194));
    const int16_t *root = AT(const int16_t, joint_base(side, 0));
    const int16_t *waist = AT(const int16_t, joint_base(side, 7));
    const int16_t *torso = AT(const int16_t, joint_base(side, 8));
    struct joint *j = AT(struct joint, joint_address(side, 8194));
    const int16_t *step = AT(const int16_t, body_steps(side));
    const int32_t *motion = AT(const int32_t, joint_previous(side, 0));
    const int16_t *angles = AT(const int16_t, body_angles(side));
    int16_t now[3], move[3], goal[3] = {192, -306, 0};
    body_get_step(side, move);
    j->marks |= 0x8000000;
    mount[0] = mount[1] = mount[2] = 0;
    int16_t bend = *torso + *root + *waist;
    if (bend > 512 || bend < -512) goal[0] = 384;
    joint_angles(side, 8194, now);
    angle_step(move, now, goal, 4);
    joint_rotate(side, 8194, move);

    if (id == FETT) fett_shape(base, f, step, motion[1], angles[1]);
    else vader_shape(base, f, step, motion[1], angles[1]);
    settle(base, cape);
    ref points = mesh(side, 8194)->points;
    const struct moving_vertex *v = AT(const struct moving_vertex, base + cape->speed + 8);
    for (int i = 0; i < cape->points; i++) vertex_put(points, i, v[i].current.v);
    int32_t *wave = AT(int32_t, base + cape->wave);
    *wave = (*wave + 192) & 4095;
}

void cape_update(ref fighter, enum template_id id, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    if (f->flags & 0x400) joint_set(f->side, 8194, 1);
    else {
        joint_clear(f->side, 8194, 1);
        cape_swing(fighter, id, slot);
    }
}

/* One or two strips. The first row stays fixed and each other vertex
 * follows two samples of a moving chain, with gravity on the split pair. */
void leia_init(ref fighter, int slot) {
    int side = AT(const struct fighter, fighter)->side;
    ref base = in_slot(0x80150000u, slot);
    int split = *AT(int32_t, base + 0x8a50) != 0;
    for (int i = 0; i <= split; i++) {
        struct surface *s = mesh(side, split ? 8198 + i * 2 : 8194);
        if (split) {
            for (int j = 0; j < 12; j++) {
                int16_t xyz[3];
                vertex_get(s->points, j, xyz);
                if (!(j & 4)) {
                    xyz[1] += 20;
                    vertex_put(s->points, j, xyz);
                }
            }
        }
        for (int j = 0; j < 16; j++) {
            ref at = base + 0x8b10 + i * 128 + j * 8;
            for (int k = 0; k < 3; k++) AT(int16_t, at)[k] = AT(int16_t, at + 256)[k] = 0;
        }
        two_sided(s);
    }
    *AT(int32_t, base + 0x8458) = 1;
}

static void drag_strip(struct vector *pose, struct vector *speed,
                       const int32_t *motion, int split) {
    for (int j = 15; j > 0; j--) {
        for (int k = 0; k < 3; k++) {
            speed[j].v[k] = speed[j-1].v[k] - (split && k == 1);
            pose[j].v[k] = pose[j-1].v[k] + speed[j].v[k];
        }
    }
    int16_t *v = speed[0].v;
    for (int k = 0; k < 3; k++) {
        pose[0].v[k] = 0;
        v[k] = (k == 1 ? -65 : 0) - motion[k] * (split ? 1 : 2);
        if (k == 1) {
            if (v[k] > -32) v[k] = -32;
        } else {
            if (v[k] > 16) v[k] = 16;
            if (v[k] < -16) v[k] = -16;
        }
    }
    int n = SquareRoot0(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]);
    if (n) for (int k = 0; k < 3; k++) v[k] = v[k] * 65 / n;
}

static void deform_strip(ref points, const struct vector *pose, const uint8_t *span,
                         int i, int split) {
    for (int j = 0; j < (split ? 12 : 16); ++j) {
        int row = j % 4, col = j / 4;
        if (!row) continue;
        struct vector pair[2] = {pose[4 * row], pose[4 * row + 1]};
        for (int k = 0; k < 2; ++k) {
            int16_t *v = pair[k].v;
            if (!split) {
                v[0] += col * 150 - 225;
                v[2] -= (col & 1) * 60;
            } else {
                if (col != 1) v[0] += (col == 0 ? -1 : 1) * (i ? -1 : 1) * span[row];
                if (!i) v[0] -= 60;
            }
        }
        int16_t xyz[3];
        vertex_get(points, j, xyz);
        for (int k = 0; k < 3; k++) xyz[k] += (pair[0].v[k] + pair[1].v[k]) >> 1;
        if (split) {
            xyz[0] >>= 1;
            xyz[1] = (xyz[1] >> 1) - col * 30;
            xyz[2] = (xyz[2] >> 1) + (i ? col & 1 : col) * 20;
        } else {
            xyz[0] = (xyz[0] - 8) >> 1;
            xyz[1] = (xyz[1] + 268) >> 1;
            xyz[2] = (xyz[2] - 199) >> 1;
        }
        vertex_put(points, j, xyz);
    }
}

void leia_swing(ref fighter, int slot) {
    int side = AT(const struct fighter, fighter)->side;
    ref base = in_slot(0x80150000u, slot);
    int split = *AT(int32_t, base + 0x8a50) != 0;
    ref source[2];
    source[0] = joint_previous(side, split ? 8198 : 8);
    if (split) {
        source[1] = joint_previous(side, 8200);
        joint_address(side, 8194);
    }
    for (int i = 0; i <= split; i++) {
        ref points = mesh(side, split ? 8198 + i * 2 : 8194)->points;
        struct vector *pose = AT(struct vector, base + 0x8b10 + 128 * i);
        struct vector *speed = AT(struct vector, base + 0x8c10 + 128 * i);
        drag_strip(pose, speed, AT(const int32_t, source[i]), split);
        deform_strip(points, pose, AT(const uint8_t, base + 0x845c), i, split);
    }
}

void bf_shapes_a(ref fighter, ref a, ref b) { (void)fighter; shape_pair(in_slot(0x80150000u, 0), &fett, a, b); }
void bf_shapes_b(ref fighter, ref a, ref b) { (void)fighter; shape_pair(in_slot(0x80150000u, 1), &fett, a, b); }
void bf_settle_a(void) { settle(in_slot(0x80150000u, 0), &fett); }
void bf_settle_b(void) { settle(in_slot(0x80150000u, 1), &fett); }
void bf_cape_a(ref fighter) { cape_swing(fighter, FETT, 0); }
void bf_cape_b(ref fighter) { cape_swing(fighter, FETT, 1); }

void dv_rest_a(ref fighter) { vader_init(fighter, 0); }
void dv_rest_b(ref fighter) { vader_init(fighter, 1); }
void dv_shapes_a(ref fighter, ref a, ref b) { (void)fighter; shape_pair(in_slot(0x80150000u, 0), &vader, a, b); }
void dv_shapes_b(ref fighter, ref a, ref b) { (void)fighter; shape_pair(in_slot(0x80150000u, 1), &vader, a, b); }
void dv_settle_a(void) { settle(in_slot(0x80150000u, 0), &vader); }
void dv_settle_b(void) { settle(in_slot(0x80150000u, 1), &vader); }
void dv_cape_a(ref fighter) { cape_swing(fighter, VADER, 0); }
void dv_cape_b(ref fighter) { cape_swing(fighter, VADER, 1); }

void le_rest_a(ref fighter) { leia_init(fighter, 0); }
void le_rest_b(ref fighter) { leia_init(fighter, 1); }
void le_cloth_a(ref fighter) { leia_swing(fighter, 0); }
void le_cloth_b(ref fighter) { leia_swing(fighter, 1); }
