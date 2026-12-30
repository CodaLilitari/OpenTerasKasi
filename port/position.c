#include "position.h"
#include "animation.h"
#include "collision.h"
#include "geometry.h"
#include "ring.h"
#include "port_names.h"

void actor_origin(int32_t slot, int32_t out[3], ref unused) {
    int32_t root[3];
    actor_location(g_bodies[slot].actor, unused, out, root);
}

ref body_root(int32_t slot) {
    struct body *b = &g_bodies[slot];
    actor_location(b->actor, ADDRESS(b->angles), b->position, b->root);
    for (int i = 0; i < 3; ++i) b->world[i] = b->root[i];
    return ADDRESS(b->world);
}

void throw_align(int32_t side, int16_t offset[3]) {
    struct body *source = &g_bodies[side], *other = &g_bodies[side ^ 1];
    struct psyq_matrix rotation = {0};
    int16_t local[3];
    RotMatrix(source->angles, &rotation);
    PushMatrix();
    for (int i = 0; i < 3; ++i) local[i] = (int16_t)(offset[i] - other->step[i]);
    ApplyMatrixSV(&rotation, local, offset);
    PopMatrix();
    for (int i = 0; i < 3; ++i) {
        offset[i] = (int16_t)((uint32_t)source->position[i] + offset[i]);
        other->position[i] = offset[i];
        source->step[i] = other->step[i] = 0;
    }
    for (int i = 0; i < 2; ++i)
        actor_set(g_bodies[i].actor, g_bodies[i].angles, g_bodies[i].position);
}

static int in_bounds(const int32_t point[3], const int32_t *from) {
    int32_t a, b, arena;
    int16_t half, round;
    match_sides(&a, &b, &arena);
    ring_bounds(&half, &round, arena);
    uint32_t radius = radius3(point);
    if (from) distance3(from, point);
    if (round == 1) return radius <= (uint32_t)(int32_t)half;
    return point[0] >= -half && point[0] <= half && point[2] >= -half && point[2] <= half;
}

int32_t inside_ring(const int32_t point[3]) { return in_bounds(point, NULL); }

int32_t step_inside(int32_t side, const int16_t delta[3]) {
    const struct body *b = &g_bodies[side];
    struct psyq_matrix rotation = {0};
    int16_t advance[3];
    PushMatrix();
    RotMatrix(b->angles, &rotation);
    ApplyMatrixSV(&rotation, delta, advance);
    PopMatrix();
    int32_t point[3];
    for (int i = 0; i < 3; ++i) point[i] = (int32_t)((uint32_t)b->position[i] + advance[i]);
    return in_bounds(point, b->position);
}

static struct animator *actor_anim(int side) {
    return AT(struct animator, g_bodies[side].animation);
}

static struct sequence *clip(struct animator *a, int sequence) {
    return AT(struct sequence, a->sequences) + sequence;
}

static struct pose *sample(struct animator *a, int frame) {
    return AT(struct pose, a->frames + (uint32_t)frame * a->joints);
}

void tag_frames(int32_t side, int32_t sequence, uint32_t joint, int32_t first, int32_t after) {
    struct animator *a = actor_anim(side);
    const struct sequence *seq = clip(a, sequence);
    for (int i = first; i < after; ++i)
        sample(a, seq->first + i)[(joint & 4095) + 1].marks |= 2;
}

static void translate(struct pose *p, int32_t x, int32_t y, int32_t z) {
    p->xyz[0] = (int16_t)(p->xyz[0] + (uint32_t)x);
    p->xyz[1] = (int16_t)(p->xyz[1] + (uint32_t)y);
    p->xyz[2] = (int16_t)(p->xyz[2] + (uint32_t)z);
}

void shift_clip(int32_t side, int32_t sequence, int32_t x, int32_t y, int32_t z) {
    struct animator *a = actor_anim(side);
    const struct sequence *seq = clip(a, sequence);
    for (int i = seq->first; i <= seq->last; ++i) translate(sample(a, i), x, y, z);
}

void shift_joint(int32_t side, int32_t joint, int32_t x, int32_t y, int32_t z) {
    struct pose *poses = AT(struct pose, actor_anim(side)->displayed);
    translate(&poses[joint + 1], x, y, z);
}

void shift_frame(int32_t side, int32_t sequence, int32_t frame, int32_t x, int32_t y) {
    struct animator *a = actor_anim(side);
    translate(sample(a, clip(a, sequence)->first + frame), x, y, 0);
}

void first_root(int32_t side, int32_t sequence, int32_t out[3]) {
    struct animator *a = actor_anim(side);
    const struct pose *p = sample(a, clip(a, sequence)->first);
    out[0] = p->xyz[0];
    out[1] = p->xyz[2];
    out[2] = p->xyz[1];
}

int32_t frame_span(int32_t side, int32_t sequence) {
    const struct sequence *seq = clip(actor_anim(side), sequence);
    return seq->last - seq->first;
}

void frame_range(int32_t side, int32_t sequence, int32_t *first, int32_t *last) {
    const struct sequence *seq = clip(actor_anim(side), sequence);
    *first = seq->first;
    *last = seq->last;
}

void trim_end(ref item, int32_t sequence, int32_t unused, int32_t frames) {
    (void)unused;
    struct animator *a = AT(struct animator, component(item, PART_ANIMATION));
    if (a) clip(a, sequence)->last -= (uint32_t)frames;
}

void adjust_landing(int32_t distance, uint32_t flags, int32_t shift, int16_t out[3]) {
    out[2] -= (uint32_t)distance;
    uint32_t amount = shift ? (uint32_t)shift : 4096;
    if (flags & 0x800000) out[0] -= amount;
    if (flags & 0x1000000) out[0] += amount;
}
