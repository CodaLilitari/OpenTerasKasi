/* Reading the model stream. Indices occupy a byte per corner, padded
 * to four bytes per face. The actual UVs use the upper half of a word. */
#include "model.h"
#include "packets.h"
#include "storage.h"
#include "texture.h"
#include "port_names.h"
#include <string.h>

void read_points(uint32_t count, ref points) {
    count &= 0xffff;
    /* Each group of three points occupies five packed words. */
    for (uint32_t i = 0; i < count / 3; ++i, points += 20) {
        int32_t *block = AT(int32_t, points);
        for (int j = 0; j < 5; ++j) block[j] = reader_word();
    }
}

void read_colours(uint32_t count, ref colours) {
    for (uint32_t i = 0; i < (count & 0xffff); ++i)
        *AT(uint32_t, colours + 4 * i) = reader_word();
}

void read_vectors(ref vectors, int32_t count) {
    int16_t *v = AT(int16_t, vectors);
    do {
        v[0] = (int16_t)reader_short();
        v[1] = (int16_t)reader_short();
        v[2] = (int16_t)reader_word();
        v += 4;
    } while (--count > 0);
}

void read_indices(uint32_t flags, uint32_t length, uint32_t count, ref uv, ref indices) {
    (void)flags;
    length &= 0xffff;
    if (!length) return;
    uint32_t corners = (count & 0xffff) / length;
    for (uint32_t i = 0; i < length; ++i) {
        for (uint32_t j = 0; j < corners; ++j, uv += 4, ++indices) {
            *AT(uint8_t, indices) = (uint8_t)reader_short();
            *AT(uint8_t, uv + 2) = (uint8_t)reader_byte();
            *AT(uint8_t, uv + 3) = (uint8_t)reader_byte();
        }
        if (corners == 3) ++indices;
    }
}

void read_group(ref group) {
    struct face_group *g = AT(struct face_group, group);
    g->flags = reader_word();
    g->length = (uint16_t)reader_short();
    g->corners = (uint16_t)reader_short();
    if (g->flags & 0x800) {
        g->uv = pool_allocate(g->corners, 4, 3);
        g->indices = allocate(g->length, 4);
        read_indices(g->flags, g->length, g->corners, g->uv, g->indices);
    }
}

void read_surface(ref surface) {
    struct surface *s = AT(struct surface, surface);
    s->page = (uint8_t)reader_byte();
    s->blended = (uint8_t)reader_byte();
    s->page = (uint16_t)page_number(s->page, 0, s->blended ? s->blended - 1 : 0);
    s->palette = (uint16_t)reader_short();
    s->palette = (uint16_t)colour_index(s->palette);
    s->vertices = (uint16_t)reader_word();
    s->points = allocate(s->vertices, 8);
    s->colours = allocate(s->vertices, 4);
    read_points(s->vertices, s->points);
    read_colours(s->vertices, s->colours);
    s->count = (uint16_t)reader_word();
    s->groups = allocate(s->count, sizeof(struct face_group));
    for (int i = 0; i < s->count; ++i) read_group(s->groups + i * sizeof(struct face_group));
}

void packet_blend(ref first, ref second, int32_t blend) {
    SetSemiTrans(port_ram(first), !!blend);
    SetSemiTrans(port_ram(second), !!blend);
}

void packet_allocate(ref first, ref second, uint32_t flags, int32_t length) {
    const struct packet_type *t = &g_packet_types[(flags >> 8) & 7];
    uint32_t size = t->size;
    *AT(ref, first) = allocate(length, size);
    *AT(ref, second) = allocate(length, size);
    ref a = *AT(ref, first), b = *AT(ref, second);
    for (int i = 0; i < length; ++i, a += size, b += size) {
        CALL(t->init, a);
        CALL(t->init, b);
        packet_blend(a, b, AT(struct surface, g_read_surface)->blended);
    }
}

void model_packets(ref surface, ref packets) {
    struct packet_tree *p = AT(struct packet_tree, packets);
    const struct surface *s = AT(struct surface, surface);
    g_read_surface = surface;
    int length = s->count;
    for (int i = 0; i < 2; ++i) p->stream[i] = allocate(length, 4);
    for (int i = 0; i < length; ++i) {
        const struct face_group *group = AT(struct face_group, s->groups + i * sizeof(*group));
        packet_allocate(p->stream[0] + 4 * i, p->stream[1] + 4 * i, group->flags, group->length);
    }
}

void read_joint(ref joint) {
    struct joint *j = port_ram(joint);
    memcpy(j->colour, g_model_colour, 3);
    j->id = reader_word();
    for (int i = 0; i < 3; ++i) j->shift[i] = reader_short();
    reader_short();
    j->count = reader_word();
    j->surface = allocate(1, sizeof(struct surface));
    read_surface(j->surface);
    if (j->count) {
        j->children = allocate(j->count, sizeof(*j));
        for (int i = 0; i < j->count; ++i) read_joint(j->children + i * sizeof(*j));
    }
}

ref model_read(ref unused, const uint8_t colour[3]) {
    (void)unused;
    memcpy(g_model_colour, colour, 3);
    ref tree = allocate(1, sizeof(struct model_tree));
    struct model_tree *m = AT(struct model_tree, tree);
    for (int i = 0; i < 3; ++i) m->scale[i] = 4096;
    for (int i = 0; i < 16; ++i) m->name[i] = (uint8_t)reader_byte();
    m->root = allocate(1, sizeof(struct joint));
    read_joint(m->root);
    return tree;
}

void model_prepare(ref packets, ref joint) {
    struct packet_tree *p = AT(struct packet_tree, packets);
    const struct joint *j = port_ram(joint);
    model_packets(j->surface, packets);
    if (j->count) {
        p->children = allocate(j->count, sizeof(*p));
        for (int i = 0; i < j->count; ++i)
            model_prepare(p->children + i * sizeof(*p), j->children + i * sizeof(*j));
    }
}

void model_link(ref joint, ref packets, int32_t actor) {
    const struct joint *j = port_ram(joint);
    const struct packet_tree *p = AT(struct packet_tree, packets);
    apply_surface(j->surface, packets, 0);
    apply_surface(j->surface, packets, 1);
    joint_add(actor, joint, packets);
    for (int i = 0; i < j->count; ++i)
        model_link(j->children + i * sizeof(*j), p->children + i * sizeof(*p), actor);
}
