/* Pose a model into the shared draw list. Half vertical scale is applied
 * at the root. On a fighter, the head and weapon can both have an
 * override even when they share the same animation track. */
#include "model.h"
#include "roster_api.h"
#include "body.h"
#include "animation.h"
#include "library.h"
#include "scene.h"
#include "port_names.h"
#include <string.h>

_Static_assert(sizeof(struct draw_part) == 100, "render list stride");
_Static_assert(sizeof(struct joint) == 180, "joint stride");
_Static_assert(sizeof(struct surface) == 52, "surface stride");
_Static_assert(sizeof(struct model_tree) == 72, "model header");

struct model_work {
    union {
        psyq_matrix stack[16];
        FIELD(0x200, int32_t level)
        FIELD(0x204, psyq_vector relative)
        FIELD(0x214, psyq_vector pivot)
        FIELD(0x224, psyq_vector origin)
        FIELD(0x264, psyq_matrix rotation)
        FIELD(0x284, int32_t actor)
        FIELD(0x288, ref object)
        FIELD(0x28c, ref cursor)
        FIELD(0x290, ref matrix)
        FIELD(0x2a8, ref model)
        FIELD(0x2ac, ref frame)
        FIELD(0x2b0, psyq_vector scale)
        FIELD(0x2c0, psyq_vector adjusted)
        FIELD(0x2d0, int32_t flags)
        FIELD(0x2d4, ref joint)
        FIELD(0x2d8, ref packets)
        FIELD(0x2dc, int32_t attach)
        FIELD(0x2e4, int32_t begin[31])
        FIELD(0x360, int32_t end[31])
        FIELD(0x3dc, int32_t count)
    };
};
static struct model_work *work(void) { return port_ram(0x1f800000); }

void model_copy_matrix(ref from, ref to) {
    memcpy(port_ram(to), port_ram(from), sizeof(psyq_matrix));
}

int32_t model_append(ref part, ref surface, ref packets) {
    struct draw_part *p = AT(struct draw_part, part);
    if (!p->first || !p->packets) return 0;
    int linked = p->tail && p->end;
    AT(struct surface, linked ? p->tail : p->first)->next = surface;
    AT(struct packet_tree, linked ? p->end : p->packets)->next = packets;
    p->tail = surface;
    p->end = packets;
    return 1;
}

void model_list(ref unused, ref surface, ref packets, const psyq_matrix *pose) {
    (void)unused;
    struct model_work *w = work();
    int slot = w->count++;
    if ((uint32_t)slot >= 179) return;
    struct draw_part *p = &g_parts[slot];
    struct joint *j = AT(struct joint, w->joint);
    j->draw = slot;
    p->first = surface;
    p->packets = packets;
    ref groups = AT(struct surface, surface)->groups;
    if (!(*(uint32_t *)port_ram(groups) & 0x1000)) TransposeMatrix(pose, &p->inverse);
    /* The inline multiply writes nine halfwords, leaving the
     * alignment halfword of the previous frame in place. */
    int16_t pad = p->screen.pad;
    MulMatrix0(&g_view_matrix, pose, &p->screen);
    p->screen.pad = pad;
    psyq_vector pos = { pose->t[0] + g_view_shift[0], pose->t[1] + g_view_shift[1],
                         pose->t[2] + g_view_shift[2], 0 };
    if (j->marks & 0x400000) ScaleMatrix(&p->screen, (const psyq_vector *)j->proportions);
    ApplyMatrixLV(&g_view_matrix, &pos, (psyq_vector *)p->screen.t);
    p->actor = w->actor;
    p->joint = w->actor < 2 ? j->id : 0;
    p->material = j->material;
    p->colour = ADDRESS(j->colour);
}

void model_copy_part(ref surface, ref packets, int32_t index) {
    int slot = work()->count++;
    if ((uint32_t)slot >= 179 || (uint32_t)index >= 180) return;
    g_parts[slot].first = surface;
    g_parts[slot].packets = packets;
    g_parts[slot].screen = g_parts[index].screen;
}

void model_flags(void) {
    struct model_work *w = work();
    struct joint *j = AT(struct joint, w->joint);
    if (!(w->flags & 2)) j->fresh = 0;
    else if (!(j->marks & 2)) j->fresh = 1;
    j->marks = (j->marks & ~26u) | (w->flags & (g_round_state ? 26u : 10u));
}

static struct joint *attachment(struct joint *j, int actor) {
    if (!j->attachment) j->attachment = joint_address(actor, j->id & 0x3fff);
    return port_ram(j->attachment);
}

void model_attach(ref joint, ref packets) {
    struct model_work *w = work();
    w->joint = joint;
    w->packets = packets;
    struct joint *j = AT(struct joint, joint);
    struct joint *parent = attachment(j, w->actor - 2);
    if (!(parent->marks & 1) && (uint32_t)parent->draw < 180)
        model_append(ADDRESS(&g_parts[parent->draw]), j->surface, packets);
    ref branch = AT(struct packet_tree, packets)->children;
    for (int i = 0; i < j->count; ++i)
        model_attach(j->children + i * sizeof(*j), branch + i * sizeof(struct packet_tree));
}

static void turn_joint(struct joint *j, struct model_work *w, psyq_matrix *m) {
    if (!(j->id & 0x2000)) {
        ref sample = w->frame + 8 + (j->id & 0xfff) * sizeof(struct pose);
        memcpy(j->base, port_ram(sample), 6);
    }
    if (j->marks & 0x800000) {
        memcpy(j->base, j->scale, 6);
        j->marks &= ~0x800000u;
    }
    if (j->marks & 0x1000000) {
        for (int i = 0; i < 3; ++i) j->base[i] += j->turn[i];
        j->marks &= ~0x1000000u;
    }
    if (j->marks & 0x8000000) memcpy(m, port_ram(w->matrix), 20);
    RotMatrixZYX(j->base, &w->rotation);
    MulMatrix(m, &w->rotation);
}

static void place_joint(struct joint *j, struct model_work *w, psyq_matrix *m) {
    ApplyMatrixLV(m, (const psyq_vector *)j->shift, &w->relative);
    m->t[0] += w->relative.x;
    m->t[1] += w->relative.y;
    m->t[2] += w->relative.z;
    if (j->marks & 0x10) {
        if (!(j->id & 0x2000)) memcpy(m->t, j->place, 12);
        j->marks &= ~0x10u;
    }
    if (j->marks & 0x10000000) {
        memcpy(m->t, j->override, 12);
        j->marks &= ~0x10000000u;
    }
}

void model_walk(ref joint, ref packets) {
    struct model_work *w = work();
    w->joint = joint;
    w->packets = packets;
    struct joint *j = AT(struct joint, joint);
    if ((uint32_t)w->level >= 16) return;
    psyq_matrix *m = &w->stack[w->level];
    place_joint(j, w, m);
    if (j->id & 0x1000) turn_joint(j, w, m);
    else {
        struct joint *parent = attachment(j, w->actor);
        if (!AT(struct surface, j->surface)->vertices || (parent->marks & 1)) return;
        if ((uint32_t)parent->draw < 180 &&
            model_append(ADDRESS(&g_parts[parent->draw]), j->surface, packets)) return;
    }
    for (int k = 0; k < 3; ++k) j->last[k] = m->t[k] - j->place[k];
    if (!(j->marks & 0x10)) {
        memcpy(j->place, m->t, 12);
        if (j->marks & 0x2000000) {
            ApplyMatrix(m, j->pivot, &w->pivot);
            j->center[0] = m->t[0] + w->pivot.x;
            j->center[1] = m->t[1] + w->pivot.y;
            j->center[2] = m->t[2] + w->pivot.z;
        }
    }
    int visible = 1;
    if (w->actor < 2 && (j->id & 0x1000) && g_round_state) {
        ref sample = w->frame + 8 + (j->id & 0xfff) * sizeof(struct pose);
        w->flags = (int16_t)AT(struct pose, sample)->marks;
        j->marks = (j->marks & ~0xfeu) | (w->flags & 0xfe);
        visible = !(j->marks & 1);
    }
    if (visible) model_list(joint, j->surface, packets, m);
    ref branch = AT(struct packet_tree, packets)->children;
    if (w->level == 15) return;
    for (int i = 0; i < j->count; ++i) {
        w->stack[++w->level] = *m;
        model_walk(j->children + i * sizeof(*j), branch + i * sizeof(struct packet_tree));
        --w->level;
    }
}

void model_pose(ref object, int32_t actor) {
    struct model_work *w = work();
    struct object *a = AT(struct object, object);
    w->object = object;
    w->matrix = ADDRESS(a->transform);
    w->model = a->model;
    w->frame = a->frame;
    if ((uint32_t)actor < 2) motk_moves_pose((unsigned)actor, w->frame);
    const struct model_tree *model = AT(struct model_tree, w->model);
    psyq_matrix *m = AT(psyq_matrix, w->matrix);
    RotMatrix(a->angles, m);
    for (int i = 0; i < 3; ++i) m->t[i] = a->origin[i];
    /* Static props read the zero page when they have no frame. */
    const int16_t *offset = port_ram(w->frame);
    w->origin.x = offset[0];
    w->origin.y = offset[2];
    w->origin.z = offset[1];
    if (w->actor < 2) w->origin.y += (w->origin.y * model->lift) >> 12;
    w->adjusted.x = (w->scale.x * model->scale[0]) >> 12;
    w->adjusted.y = (w->scale.y * model->scale[1]) >> 12;
    w->adjusted.z = (w->scale.z * model->scale[2]) >> 12;
    ScaleMatrixL(m, &w->adjusted);
    ApplyMatrixLV(m, &w->origin, &w->relative);
    a->root[0] = m->t[0] += w->relative.x;
    a->root[1] = m->t[1] += w->relative.y;
    a->root[2] = m->t[2] += w->relative.z;
    if ((uint32_t)w->level >= 15) return;
    w->stack[w->level] = *m;
    w->stack[++w->level] = *m;
    w->actor = actor;
    if (actor == 2 || actor == 3) {
        w->attach = w->begin[actor - 2];
        model_attach(model->root, a->terrain);
    } else model_walk(model->root, a->terrain);
}

void profile_mark(void) {
    uint32_t now = GetRCnt(0xf2000001);
    if ((uint32_t)g_profile_count < 20) {
        g_profile_ticks[g_profile_count++] = now - g_profile_ticks[0];
        g_profile_ticks[0] = now;
    }
}

void model_frame(void) {
    struct model_work *w = work();
    PushMatrix();
    render_light();
    w->count = g_part_count = 0;
    w->scale.x = w->scale.z = 4096;
    w->scale.y = 2048;
    profile_mark();
    w->actor = 0;
    w->cursor = g_actor_list;
    for (; w->actor < g_actor_count && w->actor < 31; ++w->actor, w->cursor += sizeof(struct object)) {
        if (*AT(uint32_t, ADDRESS_g_actor_state + 4 * w->actor) == 1) continue;
        w->level = 0;
        if (AT(struct object, w->cursor)->part.index == -1) continue;
        w->begin[w->actor] = w->count;
        model_pose(w->cursor, w->actor);
        w->end[w->actor] = w->count;
    }
    g_part_count = w->count;
    profile_mark();
    render_parts();
    profile_mark();
    PopMatrix();
}
