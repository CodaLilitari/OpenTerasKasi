/* Surface groups point to coordinates and to one packet stream per buffer. */
#ifndef OTK_MATERIALS_H
#define OTK_MATERIALS_H
#include "port.h"

struct surface {
    union {
        SIZE(52)
        uint16_t palette;
        FIELD(2, uint16_t page)
        FIELD(4, uint16_t blended)
        FIELD(6, uint16_t vertices)
        FIELD(8, ref points)
        FIELD(0x0c, ref colours)
        FIELD(0x10, uint16_t count)
        FIELD(0x14, ref groups)
        FIELD(0x2c, ref next)
    };
};
struct face_group {
    uint32_t flags;
    uint16_t length, corners;
    ref uv, indices;
};
DATA(800aae84, uint8_t g_flat_faces)
DATA(800ab244, uint32_t g_face_totals[10])
DATA(800ab5b8, uint16_t g_surface_palette)
DATA(800ab5bc, uint16_t g_surface_page)
DATA(800ab5c0, uint16_t g_surface_blended)

/* 8001f3a0 */ void read_surface(ref surface);
/* 8001f4ac */ void read_group(ref group);
/* 8001f538 */ void read_points(uint32_t count, ref points);
/* 8001f5a8 */ void read_colours(uint32_t count, ref colours);
/* 8001f5f8 */ void read_vectors(ref vectors, int32_t count);
/* 8001f660 */ void read_indices(uint32_t flags, uint32_t length, uint32_t count, ref uv, ref indices);
/* 8001f7dc */ void packet_blend(ref first, ref second, int32_t blend);
/* 8001f830 */ void packet_allocate(ref first, ref second, uint32_t flags, int32_t length);
struct packet_type { ref init; uint32_t size; };
DATA(800760c8, struct packet_type g_packet_types[8])
DATA(800ab840, ref g_read_surface)
/* 8001f738 */ void model_packets(ref surface, ref packets);
/* 8004620c */ void texture_quads(ref group, ref packets);
/* 80046344 */ void shade_quads(ref group, ref packets);
/* 80046454 */ void apply_surface(ref surface, ref model, int32_t buffer); // buffer: 0 to 1
/* 8003a3fc */ int32_t weapon_trail(ref trail);
/* 8003db70 */ void light_set(int32_t side, const int16_t rgb[3]); // side: 0 to 4
/* 800217c4 */ void vertex_get(ref packed, int32_t n, int16_t xyz[3]); // n: 0 to 11
/* 800218a0 */ void vertex_put(ref packed, int32_t n, const int16_t xyz[3]); // n: 0 to 11
/* 80047d34 */ void angle_step(int16_t out[3], const int16_t now[3], const int16_t goal[3], int32_t ticks); // ticks: 1 to 10
#endif
