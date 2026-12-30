#include "props.h"
#include "animation.h"
#include "angles.h"
#include "archive.h"
#include "body.h"
#include "storage.h"
#include "timers.h"
#include "port_names.h"
#include <string.h>

int32_t cast_short(int16_t out[3], const int32_t start[3], const int16_t ray[3],
                   const struct ground_plane *plane) {
    int32_t n[] = {plane->normal.x, plane->normal.y, plane->normal.z};
    uint32_t distance = plane->distance;
    int32_t slope = 0;
    for (int i = 0; i < 3; ++i) {
        distance -= (uint32_t)n[i] * start[i];
        slope += (uint32_t)n[i] * ray[i];
    }
    int32_t t = slope ? (int32_t)((int64_t)(int32_t)distance / slope) : 0;
    int32_t v = 0;
    for (int i = 0; i < 3; ++i) {
        v = start[i] + (uint32_t)t * ray[i];
        out[i] = (int16_t)v;
    }
    return v;
}
void plane_init(void) { g_plane_intersect = FUNCTION(cast_plane) & 0x1fffffffu; }

void props_init(void) {
    g_prop_ticks = 0;
    for (int n = 0; n < 3; ++n) {
        struct prop *p = &g_props[n];
        for (int k = 0; k < 3; ++k) p->step[k] = p->last[k] = 0;
        p->slot = -1;
    }
}

void prop_prime(ref motion) {
    int ready = anim_step(motion);
    *AT(int16_t, motion + 0xc32) = ready ? 0x6969 : 0;
}

static void prop_start(int actor, ref motion) {
    anim_enqueue(motion, 0, 1);
    anim_advance(motion, 0);
    prop_prime(motion);
    actor_frame(actor, AT(struct animator, motion)->displayed);
}

void prop_play(ref actor, ref motion) { prop_start(AT(struct object, actor)->part.index, motion); }

void prop_load(int32_t index, ref model, ref motion, int32_t loaded, int32_t actor) {
    struct prop *p = &g_props[index];
    if (model) {
        int bytes = 0;
        ref data = loaded ? model : archive_read(AT(char, model), 0, &bytes, 0);
        if (data) {
            const ref *offsets = AT(ref, data);
            if (offsets[0]) upload_cluts(data + offsets[0]);
            if (offsets[1]) upload_pages(data + offsets[1]);
            ref object = offsets[2] ? actor_read(data + offsets[2], actor) : 0;
            p->actor = (int16_t)((struct object *)port_ram(object))->part.index;
        }
    }
    if (motion) {
        int bytes = 0;
        ref data = loaded ? motion : archive_read(AT(char, motion), 0, &bytes, 0);
        if (data) {
            p->animator = animator_take(actor);
            struct animator *a = AT(struct animator, p->animator);
            a->sequences = data + *AT(ref, data + 4);
            a->frames = data + *AT(ref, data);
            a->joints = *AT(int16_t, data + 8);
        }
    }
    actor_location(p->actor, ADDRESS(p->angles), p->position, p->root);
    p->position[1] = p->previous[1] = -7;
    p->previous[0] = p->previous[2] = p->position[2] = 0;
    p->angles[0] = p->angles[2] = 0;
    p->angles[1] = 1024;
    p->slot = index;
    actor_set(p->actor, p->angles, p->position);
    prop_start(p->actor, p->animator);
    pool_available();
}

void props_tick(void) {
    for (int n = 0; n < 3; ++n) {
        struct prop *p = &g_props[n];
        if (p->slot == -1) continue;
        actor_location(p->actor, 0, p->position, p->root);
        memcpy(p->last, p->step, sizeof(p->last));
        struct animator *a = AT(struct animator, p->animator);
        if (a->flags & 32) {
            if (!(a->flags & 0x20000000)) {
                p->position[0] += p->root[0];
                p->position[1] += p->root[1];
            }
            a->flags &= ~32u;
        }
        actor_set(p->actor, p->angles, p->position);
        actor_frame(p->actor, a->displayed);
    }
}

void floor_place(ref body) {
    struct body *p = AT(struct body, body);
    actor_location(p->actor, ADDRESS(p->angles), p->position, p->root);
    p->previous[0] = p->previous[2] = p->position[2] = 0;
    p->position[1] = p->previous[1] = -7;
    p->angles[0] = p->angles[1] = p->angles[2] = 0;
    actor_set(p->actor, p->angles, p->position);
}

void scatter_point(psyq_vector *out, const int16_t offset[3], const int32_t origin[3]) {
    int16_t turn[3] = { 0, draw_int(4095), 0 };
    psyq_matrix m = {0};
    PushMatrix();
    RotMatrix(turn, &m);
    ApplyMatrix(&m, offset, out);
    PopMatrix();
    out->x += origin[0];
    out->y += origin[1];
    out->z += origin[2];
}
