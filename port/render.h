/* Geometry pass shared by stage scenery, fighter parts and their shadows. */
#ifndef OTK_RENDER_H
#define OTK_RENDER_H
#include "model.h"

struct ground_plane { struct psyq_vector normal; int32_t distance; };
DATA(8008a0ec, struct psyq_matrix g_light_rgb)
DATA(8008a10c, struct psyq_matrix g_light_axes)
DATA(8008a12c, struct psyq_matrix g_local_light)
DATA(8008ae58, struct psyq_matrix g_world_identity)
DATA(8008ae78, struct psyq_vector g_shadow_direction)
DATA(8008ae88, struct psyq_vector g_shadow_ground)
DATA(8008aeb8, struct psyq_vector g_shadow_normal)
DATA(800ab224, int32_t g_shadow_size)
DATA(800ab228, int32_t g_shadow_dim)
DATA(800ab22c, uint8_t g_surface_light[3])
DATA(800ab230, uint32_t g_surface_rgb)
DATA(800ab75a, int16_t g_faces_a)
DATA(800ab75c, int16_t g_faces_b)
DATA(800ab7a8, int16_t g_faces_c)
DATA(800ab7ca, int16_t g_faces_d)
DATA(800ab7ce, int16_t g_faces_e)
DATA(800ab820, int16_t g_faces_f)
DATA(800ab890, uint16_t g_shadow_faces)
DATA(800abd70, struct psyq_vector g_floor_normal)
DATA(800abd80, struct psyq_vector g_shadow_ray)
DATA(800abd90, struct ground_plane g_floor_plane)

struct render_work {
    union {
        uint32_t xy[66];
        FIELD(0x108, int32_t depth[66])
        FIELD(0x210, uint32_t rgb[66])
        FIELD(0x318, ref order)
        FIELD(0x31c, int32_t bias)
        FIELD(0x320, int32_t left)
        FIELD(0x324, ref surface)
        FIELD(0x328, ref group)
        FIELD(0x32c, ref streams)
        FIELD(0x330, ref stream)
        FIELD(0x334, uint32_t type)
        FIELD(0x338, uint32_t joint)
        FIELD(0x33c, ref packet)
        FIELD(0x348, int32_t bucket)
        FIELD(0x374, struct ground_plane plane)
        FIELD(0x388, struct psyq_vector ray)
        FIELD(0x39c, struct psyq_vector point)
        FIELD(0x3b0, int32_t slope)
        FIELD(0x3b4, int16_t local[3][4])
    };
};

/* 80017a0c */ void part_corners(ref vertices, ref normals, int32_t count);
/* 80017bdc */ void part_quads(ref list, ref packets, int32_t count, uint32_t flags);
/* 80017dd8 */ void part_triangles(ref list, ref packets, int32_t count, uint32_t flags);
/* 80021f6c */ ref view_transform(void);
/* 8003dbf8 */ void light_take(int32_t actor); // actor: 0 to 4
/* 8003e2b4 */ void light_column(int32_t slot, const int16_t colour[3]); // slot: 0 to 2
/* 800404c0 */ void floor_plane(const struct psyq_vector *normal, const struct psyq_vector *point, struct ground_plane *plane);
/* 80045428 */ void render_chain(ref surface, ref packets, const struct psyq_matrix *pose);
/* 80045ab8 */ void shadow_corners(ref work);
/* 80045d68 */ void shadow_point(ref work, const struct psyq_vector *point, int16_t out[3]);
/* 80045e5c */ void shadow_quads(ref group, ref packets);
/* 80046000 */ void shadow_begin(ref work);
#endif
