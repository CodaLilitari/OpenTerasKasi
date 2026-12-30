/* Two consecutive clips can express the same joint orientation in
 * different ways. Resolve both through the actual rotation matrices,
 * then interpolate the shortest arc, retaining the sign for a half turn. */
#include "animation.h"
#include "geometry.h"
#include "port_names.h"

struct blend_work {
    int32_t joint, count, distance, step;
    ref frame, last, new_root, old_root, from, to, sample, delta;
    struct psyq_matrix new_turn, old_turn;
    int16_t start[4], finish[4];
};

static struct pose *pose_at(ref at) { return port_ram(at); }

static int difference(int start, int finish) {
    int d = (finish & 4095) - (start & 4095);
    if (d > 2048) d -= 4096;
    if (d < -2048) d += 4096;
    return d;
}

int32_t anim_blend(ref animator) {
    struct animator *a = AT(struct animator, animator);
    int32_t frames = a->blend;
    if (frames <= 0) return 0;
    struct blend_work *w = AT(struct blend_work, 0x1f800000);
    ref next = anim_decode(animator);
    w->frame = w->new_root = next;
    w->last = w->old_root = a->previous;
    a->flags |= 0x40;
    const struct pose *to = pose_at(next), *from = pose_at(a->previous);
    struct pose *sample = a->intermediate, *delta = a->delta;
    for (int i = 0; i < 3; ++i) {
        int smooth = i == 2 || (a->flags & 0x20000000);
        int d = to->xyz[i] - from->xyz[i];
        delta->xyz[i] = smooth ? (int16_t)(d / frames) : 0;
        sample->xyz[i] = smooth ? (int16_t)(from->xyz[i] + delta->xyz[i]) : to->xyz[i];
    }
    sample->marks = to->marks;

    w->count = to->marks & 63;
    w->to = next + sizeof *to;
    w->from = a->previous + sizeof *from;
    w->sample = ADDRESS(sample + 1);
    w->delta = ADDRESS(delta + 1);
    for (w->joint = 0; w->joint < w->count && w->joint < 33; ++w->joint) {
        RotMatrix(pose_at(w->to)->xyz, &w->new_turn);
        RotMatrix(pose_at(w->from)->xyz, &w->old_turn);
        matrix_angles(&w->new_turn, w->finish);
        matrix_angles(&w->old_turn, w->start);

        delta = pose_at(w->delta);
        sample = pose_at(w->sample);
        for (int i = 0; i < 3; ++i) {
            w->distance = difference(w->start[i], w->finish[i]);
            w->step = w->distance / frames;
            delta->xyz[i] = (int16_t)w->step;
            sample->xyz[i] = (int16_t)(w->start[i] + w->step);
        }
        sample->marks = pose_at(w->from)->marks;
        w->from += sizeof *from;
        w->to += sizeof *to;
        w->sample += sizeof *sample;
        w->delta += sizeof *delta;
    }
    a->state = frames - 1;
    a->displayed = ADDRESS(a->intermediate);
    a->root_delta = ADDRESS(a->delta);
    a->turn_delta = ADDRESS(a->delta + 1);
    return 0;
}

int32_t anim_blend_tick(ref animator) {
    struct animator *a = AT(struct animator, animator);
    if (--a->state <= 0) a->flags &= ~0x40u;
    *AT(int32_t, ADDRESS_g_anim_phase + 4u * a->body) = 2;
    int count = a->intermediate[0].marks & 63;
    const struct pose *delta = pose_at(a->root_delta);
    for (int joint = 0; joint <= count; ++joint) {
        struct pose *current = &a->intermediate[joint];
        if (joint) delta = pose_at(a->turn_delta + (joint - 1) * sizeof *delta);
        for (int i = 0; i < 3; ++i)
            current->xyz[i] = (int16_t)(current->xyz[i] + delta->xyz[i]);
    }
    return 1;
}
