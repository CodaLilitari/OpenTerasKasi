/* Transform three points at a time, then unpack and light their normals.
 * The original scratchpad holds 66 corners, followed by the draw cursor. */
#include "render.h"
#include "reactions.h"
#include "packets.h"
#include "texture.h"
#include "port_names.h"
#include <string.h>
#ifndef SPY_REPLAY
#include "roster_api.h"
#endif

static struct render_work *work(void) { return port_ram(0x1f800000); }

static void project_three(struct render_work *w, int first) {
    gte_do(GTE_RTPT);
    for (int i = 0; i < 3; ++i) {
        w->xy[first + i] = gte_get(GTE_SXY0 + i);
        w->depth[first + i] = gte_get(GTE_SZ1 + i);
    }
}

static void corner_begin(void) {
#ifndef SPY_REPLAY
    motk_picture_model_begin();
#endif
}

static void corner_end(void) {
#ifndef SPY_REPLAY
    motk_picture_model_end();
#endif
}

void part_corners(ref vertices, ref normals, int32_t count) {
    struct render_work *w = work();
    corner_begin();
    for (int i = 0; i < count && i < 66; i += 3, vertices += 20) {
        const uint32_t *p = AT(uint32_t, vertices);
        for (int k = 0; k < 3; ++k) {
            gte_set(GTE_VXY0 + 2 * k, p[k]);
            gte_set(GTE_VZ0 + 2 * k, p[3 + k / 2] >> ((k & 1) * 16));
        }
        project_three(w, i);
        for (int k = 0; k < 3; ++k) {
            uint32_t n = *AT(uint32_t, normals + 4 * (i + k));
            uint32_t x = (int32_t)(n << 10) >> 19;
            uint32_t y = (int32_t)(n << 21) >> 3;
            gte_set(GTE_VXY0 + 2 * k, (x & 0xffff) | y);
            gte_set(GTE_VZ0 + 2 * k, (int32_t)n >> 19);
        }
        gte_do(GTE_NCCT);
        for (int k = 0; k < 3; ++k) w->rgb[i + k] = gte_get(GTE_RGB0 + k);
    }
    corner_end();
}

static void faces(ref list, ref packets, int32_t count, uint32_t flags, unsigned corners) {
    struct render_work *w = work();
    unsigned stride = 1 + !!(flags & 0x100) + !!(flags & 0x200);
    unsigned words = 2 + corners * stride - !!(flags & 0x200);
    int scenery = 0;
#ifndef SPY_REPLAY
    scenery = motk_scenery_faces(flags);
#endif
    for (int n = 0; n < count; ++n) {
        const uint8_t *indices = AT(uint8_t, list + n * 4);
        uint32_t clipped = 0x80008000;
        int32_t farthest = INT32_MIN;
        for (unsigned k = 0; k < corners; ++k) {
            unsigned i = indices[k];
            if (i >= 66) { clipped = 1; break; }
            clipped &= w->xy[i];
            int32_t z = w->depth[i];
            if (scenery && (int32_t)(((uint32_t)z >> 4) + w->bias) >= 8) z += 2048 << 4;
            if (z > farthest) farthest = z;
        }
        if (clipped) continue;
        /* The quad winding is checked across its diagonal. */
        gte_set(GTE_SXY0, w->xy[indices[0]]);
        gte_set(GTE_SXY1, w->xy[indices[corners == 4 ? 2 : 1]]);
        gte_set(GTE_SXY2, w->xy[indices[corners == 4 ? 1 : 2]]);
        gte_do(GTE_NCLIP);
        if (farthest < 0 || ((int32_t)gte_get(GTE_MAC0) >= 0 && !(flags & 0x4000))) continue;
        ref packet = packets + n * words * 4;
        uint32_t *dst = AT(uint32_t, packet);
        uint32_t colour = flags & 0x2000 ? 0x808080 : w->rgb[indices[0]];
        dst[1] = (dst[1] & 0xff000000) | colour;
        for (unsigned k = 0; k < corners; ++k) {
            dst[2 + stride * k] = w->xy[indices[k]];
            if (k && (flags & 0x2200) == 0x200) dst[1 + stride * k] = w->rgb[indices[k]];
        }
        int step = (farthest >> 4) + w->bias;
        if (step < 8) continue;
        if (step > 2047) step = 2047;
        uint32_t *head = AT(uint32_t, w->order + step * 4);
        dst[0] = (dst[0] & 0xff000000) | *head;
        *head = packet & 0xffffff;
    }
#ifndef SPY_REPLAY
    if (count > 0) motk_picture_faces(list, packets, count, flags, corners);
#endif
}

void part_quads(ref list, ref packets, int32_t count, uint32_t flags) {
    faces(list, packets, count, flags, 4);
}
void part_triangles(ref list, ref packets, int32_t count, uint32_t flags) {
    faces(list, packets, count, flags, 3);
}

static int32_t dot(const psyq_vector *a, const psyq_vector *b) {
    return a->x * b->x + a->y * b->y + a->z * b->z;
}

ref view_transform(void) { return ADDRESS_g_view_matrix; }

void floor_plane(const psyq_vector *normal, const psyq_vector *point, struct ground_plane *plane) {
    memcpy(&plane->normal, normal, 12);
    plane->distance = dot(normal, point);
}

void render_light(void) {
    PushMatrix();
    psyq_matrix *m = AT(psyq_matrix, view_transform());
    psyq_vector ground;
    ApplyMatrixLV(m, &g_shadow_ground, &ground);
    ground.x += m->t[0];
    ground.y += m->t[1];
    ground.z += m->t[2];
    ApplyMatrixLV(m, &g_shadow_normal, &g_floor_normal);
    floor_plane(&g_floor_normal, &ground, &g_floor_plane);
    ApplyMatrixLV(m, &g_shadow_direction, &g_shadow_ray);
    VectorNormal(&g_shadow_ray, &g_shadow_ray);
    PopMatrix();
}

void shadow_begin(ref area) {
    struct render_work *w = port_ram(area);
    PushMatrix();
    memcpy(&w->ray, &g_shadow_ray, 12);
    memcpy(&w->plane.normal, &g_floor_plane.normal, 12);
    w->plane.distance = g_floor_plane.distance;
    w->slope = dot(&w->plane.normal, &w->ray) >> 12;
    g_faces_a = g_faces_b = g_faces_c = g_faces_d = g_faces_e = g_faces_f = g_shadow_faces = 0;
    g_shadow_size = 1024;
    g_shadow_dim = 64;
}

void shadow_point(ref area, const psyq_vector *point, int16_t out[3]) {
    const struct render_work *w = port_ram(area);
    int32_t delta = w->plane.distance - dot(point, &w->plane.normal);
    int32_t scale = w->slope ? (int32_t)((int64_t)delta / w->slope) : 0;
    out[0] = point->x + ((scale * w->ray.x) >> 12);
    out[1] = point->y + ((scale * w->ray.y) >> 12);
    out[2] = point->z + ((scale * w->ray.z) >> 12);
}

static void transform(uint32_t xy, int32_t z, psyq_vector *out) {
    gte_set(GTE_VXY0, xy);
    gte_set(GTE_VZ0, z);
    gte_do(GTE_MVMVA(1, 0, 0, 0, 0));
    out->x = gte_get(GTE_MAC1);
    out->y = gte_get(GTE_MAC2);
    out->z = gte_get(GTE_MAC3);
}

void shadow_corners(ref area) {
    struct render_work *w = port_ram(area);
    const struct surface *s = AT(struct surface, w->surface);
    corner_begin();
    /* Shadow geometry shares the light result buffer. Project in
     * triples and retain the next three points across each projection. */
    for (int i = 0; i < s->vertices && i < 33; ++i) {
        const uint32_t *block = AT(uint32_t, s->points + i / 3 * 20);
        int k = i % 3;
        transform(block[k], block[3 + k / 2] >> ((k & 1) * 16), &w->point);
        shadow_point(area, &w->point, (int16_t *)&w->rgb[i * 2]);
    }
    SetRotMatrix(&g_world_identity);
    SetTransMatrix(&g_world_identity);
    memcpy(w->local, w->rgb, 24);
    for (int i = 0; i < s->vertices && i < 33; i += 3) {
        for (int k = 0; k < 3; ++k) {
            gte_set(GTE_VXY0 + k * 2, *(uint32_t *)w->local[k]);
            gte_set(GTE_VZ0 + k * 2, w->local[k][2]);
        }
        project_three(w, i);
        memcpy(w->local, port_ram(area + 0x210 + (i + 3) * 8), 24);
    }
    corner_end();
}

void shadow_quads(ref group, ref packets) {
    struct render_work *w = work();
    unsigned count = AT(struct face_group, w->group)->corners / 4;
    const uint8_t *indices = AT(uint8_t, AT(struct face_group, group)->indices);
    for (unsigned i = 0; i < count; ++i, indices += 4) {
        ref packet = packets + i * 24;
        uint32_t *xy = AT(uint32_t, packet + 8);
        int32_t farthest = INT32_MIN;
        for (int j = 0; j < 4; ++j) {
            unsigned k = indices[j];
            if (k >= 66) return;
            if (w->depth[k] > farthest) farthest = w->depth[k];
            xy[j] = w->xy[k];
        }
        w->packet = packet;
        w->bucket = farthest / 16 + w->bias;
        if (w->bucket >= 9 && w->bucket < 2048) {
            ++g_shadow_faces;
            AddPrim(AT(uint32_t, w->order + 4 * w->bucket), packet);
        }
    }
#ifndef SPY_REPLAY
    motk_picture_shadow(group, packets);
#endif
}

static void render_groups(struct render_work *w, struct surface *s) {
    if (!s->vertices || s->vertices > 66) return;
    int shadow = AT(struct face_group, w->group)->flags & 0x1000;
    if (shadow) shadow_corners(ADDRESS(w));
    else {
        SetBackColor(g_surface_light[0] << 2, g_surface_light[1] << 2, g_surface_light[2] << 2);
        gte_set(GTE_RGBC, g_surface_rgb);
        part_corners(s->points, s->colours, s->vertices);
    }
    while (w->left > 0) {
        const struct face_group *g = AT(struct face_group, w->group);
        ref packets = *AT(ref, w->stream);
        if (shadow) {
            w->type = (g->flags >> 8) & 31;
            shadow_quads(w->group, packets);
        } else if (g->flags & 0x400) part_quads(g->indices, packets, g->corners / 4, g->flags);
        else part_triangles(g->indices, packets, g->corners / 3, g->flags);
        w->group += sizeof(*g);
        --w->left;
        w->stream += 4;
    }
}

void render_chain(ref surface, ref packets, const psyq_matrix *pose) {
    struct render_work *w = work();
    SetRotMatrix(pose);
    SetTransMatrix(pose);
    while (surface && packets) {
        struct surface *s = AT(struct surface, surface);
        struct packet_tree *p = AT(struct packet_tree, packets);
        w->surface = surface;
        w->order = g_order;
        w->streams = p->stream[g_buffer];
        w->group = s->groups;
        w->stream = w->streams;
        w->left = s->count;
        render_groups(w, s);
        surface = s->next;
        packets = p->next;
        s->next = p->next = 0;
    }
}

void light_column(int32_t slot, const int16_t colour[3]) {
    for (int i = 0; i < 3; ++i) g_light_rgb.m[i][slot] = colour[i];
    SetColorMatrix(&g_light_rgb);
}

void light_take(int32_t actor) {
    memcpy(g_light_axes.m[2], port_ram(ADDRESS_g_hit_direction + 8 * actor), 6);
    light_column(2, port_ram(ADDRESS_g_light_colors + 8 * actor));
    if (actor < 4) memset(g_hit_direction[actor], 0, 6);
}

static void light_axis(struct render_work *w, int row) {
    const int16_t *v = g_light_axes.m[row];
    if (row) memcpy(w->local[0], v, 6);
    transform((uint16_t)v[0] | (uint32_t)(uint16_t)v[1] << 16, v[2], &w->point);
    g_local_light.m[row][0] = w->point.x;
    g_local_light.m[row][1] = w->point.y;
    g_local_light.m[row][2] = w->point.z;
}

void render_parts(void) {
    struct render_work *w = work();
    shadow_begin(ADDRESS(w));
    int previous = -1;
    for (int i = 0; i < g_part_count && i < 179; ++i) {
        struct draw_part *p = &g_parts[i];
        const struct surface *s = AT(struct surface, p->first);
        if (!s) continue;
        if (!(*(uint32_t *)port_ram(s->groups) & 0x1000)) {
            SetRotMatrix(&p->inverse);
            SetTransMatrix(&g_world_identity);
            if (previous != p->actor) light_take(p->actor);
            previous = p->actor;
            if (previous == 4) memset(g_local_light.m, 0, 12);
            else {
                light_axis(w, 0);
                light_axis(w, 1);
            }
            if (previous < 2 || previous == 4) light_axis(w, 2);
            SetColorMatrix(&g_light_rgb);
            SetLightMatrix(&g_local_light);
            memcpy(g_surface_light, port_ram(p->colour), 3);
        }
        w->joint = p->joint;
        w->bias = p->material;
        render_chain(p->first, p->packets, &p->screen);
        p->tail = p->end = 0;
    }
    PopMatrix();
}
