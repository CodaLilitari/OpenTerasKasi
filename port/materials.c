/* Build the textured portions of the fighters' double-buffered draw lists. */
#include "materials.h"
#include "packets.h"
#include "port_names.h"

static void grey(uint8_t *rgb, int value) {
    rgb[0] = rgb[1] = rgb[2] = value;
}

static void textured(const struct face_group *group, ref packets, int vertices, int smooth) {
    int n = group->corners / vertices;
    int displace = smooth ? 12 : 8;
    int stride = 8 + displace * vertices - (smooth ? 4 : 0);
    const uint8_t *uv = AT(const uint8_t, group->uv);
    uint8_t *packet = AT(uint8_t, packets);
    for (int i = 0; i < n; i++, packet += stride) {
        *(uint16_t *)(packet + 14) = g_surface_palette;
        *(uint16_t *)(packet + 14 + displace) = g_surface_page;
        if (smooth && vertices == 4) {
            grey(packet + 4, 128);
            grey(packet + 16, 176);
            grey(packet + 28, 176);
            grey(packet + 40, 128);
        } else {
            if (g_surface_blended) {
                if (vertices == 4) SetPolyFT4(packet);
                SetSemiTrans(packet, 1);
                SetShadeTex(packet, 0);
            }
            if (!smooth) grey(packet + 4, 160);
        }
        for (int j = 0; j < vertices; j++, uv += 4) {
            packet[12 + j * displace] = uv[2];
            packet[13 + j * displace] = uv[3];
        }
    }
}

void texture_quads(ref group, ref packets) {
    textured(AT(struct face_group, group), packets, 4, 0);
}

void shade_quads(ref group, ref packets) {
    textured(AT(struct face_group, group), packets, 4, 1);
}

void apply_surface(ref surface, ref model, int32_t buffer) {
    const struct surface *s = AT(const struct surface, surface);
    struct face_group *group = AT(struct face_group, s->groups);
    const ref *stream = AT(const ref, AT(const ref, model)[buffer]);
    g_surface_palette = s->palette;
    g_surface_page = s->page;
    g_surface_blended = s->blended;
    for (int i = 0; i < s->count; i++, group++) {
        int type = (group->flags >> 8) & 31;
        int counter = type - 8;
        switch (type) {
        case 8:
        case 12: {
            int points = type == 8 ? 3 : 4;
            uint8_t *packet = AT(uint8_t, stream[i]);
            for (int j = 0; j < group->corners / points; j++) {
                grey(packet + 4, 128);
                packet += 8 + 4 * points;
            }
            break;
        }
        case 9:
        case 11:
            textured(group, stream[i], 3, type == 11 && !g_flat_faces);
            if (type == 11 && g_flat_faces) group->flags &= ~0x200u;
            break;
        case 13:
        case 15:
            if (type == 15 && !g_flat_faces) {
                shade_quads(ADDRESS(group), stream[i]);
            } else {
                texture_quads(ADDRESS(group), stream[i]);
                group->flags &= ~0x200u;
                counter = 5;
            }
            break;
        case 20: counter = 8; break;
        case 28: counter = 9; break;
        default: return;
        }
        g_face_totals[counter] += group->length;
    }
}

/* Every three vertices share a five-word block: three XY pairs, then
 * the three depths. The retail writer sign-extends the low Z values. */
void vertex_get(ref packed, int32_t n, int16_t xyz[3]) {
    const int16_t *block = AT(const int16_t, packed + (n / 3) * 20);
    int index = n % 3;
    if (index < 0) return;
    xyz[0] = block[2 * index];
    xyz[1] = block[2 * index + 1];
    xyz[2] = block[6 + index];
}

void vertex_put(ref packed, int32_t n, const int16_t xyz[3]) {
    uint32_t *block = AT(uint32_t, packed + (n / 3) * 20);
    int index = n % 3;
    if (index < 0) return;
    block[index] = (uint16_t)xyz[0] | (uint32_t)(uint16_t)xyz[1] << 16;
    if (!index) block[3] = (block[3] & 0xffff0000u) | (uint32_t)xyz[2];
    else if (index == 1) block[3] = (block[3] & 0xffffu) | (uint32_t)xyz[2] << 16;
    else block[4] = (uint32_t)xyz[2];
}

void angle_step(int16_t out[3], const int16_t now[3], const int16_t goal[3], int32_t ticks) {
    for (int i = 0; i < 3; ++i) out[i] = (goal[i] - now[i]) / ticks;
}
