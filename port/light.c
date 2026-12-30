/* The first two rows are directional lights. The third is picked up
 * afresh when the draw list crosses from one actor to the next. */
#include "light.h"
#include "packets.h"
#include "reactions.h"
#include "storage.h"
#include "port_names.h"
#include <string.h>

void light_hit(int32_t actor, const int16_t source[3]) {
    for (int i = 0; i < 3; ++i) g_hit_direction[actor][i] = source ? source[i] : 0;
}

ref light_hit_address(int32_t actor) { return ADDRESS_g_hit_direction + 8 * actor; }
ref light_rgb_address(int32_t actor) { return ADDRESS_g_light_colors + 8 * actor; }

static psyq_vector from_short(const int16_t v[3]) {
    psyq_vector value = { v[0], v[1], v[2], 0 };
    return value;
}

int32_t light_unit(int32_t slot, int16_t out[3]) {
    psyq_vector v = from_short(g_light_axes.m[slot]);
    return VectorNormalS(&v, out);
}

void polar_z(const int32_t angle[3], int32_t out[3]) {
    out[0] = (((rcos(angle[0]) * rcos(angle[1])) >> 12) * angle[2]) >> 12;
    out[1] = (((rsin(angle[0]) * rcos(angle[1])) >> 12) * angle[2]) >> 12;
    out[2] = (rsin(angle[1]) * angle[2]) >> 12;
}

void light_source(int32_t slot, const int16_t source[3]) {
    psyq_vector v = from_short(source), normal;
    memcpy(g_light_sources[slot], source, 6);
    VectorNormal(&v, &normal);
    g_light_axes.m[slot][0] = (int16_t)normal.x;
    g_light_axes.m[slot][1] = (int16_t)normal.y;
    g_light_axes.m[slot][2] = (int16_t)normal.z;
}

void light_get(int32_t slot, int16_t out[3]) { memcpy(out, g_light_sources[slot], 6); }

void light_setup(ref settings) {
    const uint8_t *ambient = AT(uint8_t, settings + 0x138);
    SetFarColor(0, 0, 0);
    SetFogNear(5120, 512);
    SetFogFar(18432, 512);
    model_copy_matrix(settings + 0x144, ADDRESS_g_light_rgb);
    SetColorMatrix(&g_light_rgb);
    for (int i = 0; i < 3; ++i) light_source(i, AT(int16_t, settings + 0x164 + 6 * i));
    SetLightMatrix(&g_light_axes);
    SetBackColor(ambient[0], ambient[1], ambient[2]);
    light_get_column(2, g_light_colors[4]);
    light_hit(4, AT(int16_t, settings + 0x170));
}

void light_turn(const int16_t angles[3]) {
    RotMatrix(angles, &g_light_rotation);
    MulMatrix0(&g_light_axes, &g_light_rotation, &g_local_light);
    SetLightMatrix(&g_local_light);
}

void light_get_column(int32_t slot, int16_t out[3]) {
    for (int i = 0; i < 3; ++i) out[i] = g_light_rgb.m[i][slot];
}

void light_put_column(int32_t slot, const int16_t colour[3]) {
    for (int i = 0; i < 3; ++i) g_light_rgb.m[i][slot] = colour[i];
}

void light_grid(void) {
    g_light_tiles = allocate(24 * 24, sizeof(struct light_tile));
    for (int i = 0; i < 2; ++i) g_light_packets[i] = allocate(24 * 24, 52);
    g_light_edges[0] = g_light_edges[1] = 24576;
    g_light_edges[2] = g_light_edges[3] = -24576;
    /* No live caller. The old grid builder kept two unspecified incoming
     * register values for palette and page. Use the default page here. */
    struct light_tile *tiles = AT(struct light_tile, g_light_tiles);
    for (int n = 0; n < 24 * 24; ++n) {
        uint8_t u = -(n % 24) * 64, v = (n / 24) * 64;
        tiles[n] = (struct light_tile){ u ? u : 2, v, 0, 0 };
        for (int b = 0; b < 2; ++b) {
            uint8_t *p = AT(uint8_t, g_light_packets[b] + 52 * n);
            SetPolyGT4(p);
            *(uint16_t *)(p + 14) = tiles[n].palette;
            *(uint16_t *)(p + 26) = tiles[n].page;
            for (int k = 0; k < 4; ++k) {
                p[12 + k * 12] = u + (k & 1) * 63;
                p[13 + k * 12] = v + (k >> 1) * 63;
            }
            memset(p + 4, 128, 3);
        }
    }
}
