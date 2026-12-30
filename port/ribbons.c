#include "ribbons.h"
#include "panorama.h"
#include "angles.h"
#include "scene.h"
#include "storage.h"
#include "port_names.h"
#include <string.h>

_Static_assert(sizeof(struct ribbon_vertex) == 68, "weapon sample");
_Static_assert(sizeof(struct ribbon) == 156, "ribbon descriptor");

void ribbons_reset(void) { g_ribbon_count = 0; }
int32_t ribbon_empty(void) { return 0; }

void ribbon_make(void) {
    ref sheet = effect_sheet(2);
    uint32_t clut = *AT(uint32_t, sheet + 0x174);
    uint32_t page = page_blend(g_effect_pages[2], 3);
    if ((uint32_t)g_ribbon_count >= 3) return;
    struct ribbon *r = &g_ribbons[g_ribbon_count];
    r->start = r->count = r->tick = 0;
    r->falloff = 24;
    r->packets[0] = allocate(3, 52);
    r->packets[1] = allocate(3, 52);
    const int16_t *uv = AT(int16_t, sheet + 0x178);
    for (int i = 0; i < 2; ++i) {
        uint8_t *p = port_ram(r->packets[i]);
        SetPolyGT4(p);
        SetSemiTrans(p, 1);
        SetShadeTex(p, 0);
        *(uint16_t *)(p + 26) = page;
        *(uint16_t *)(p + 14) = clut;
        for (int k = 0; k < 4; ++k) {
            p[12 + k * 12] = uv[0] + (k & 1 ? uv[2] * 4 - 1 : 4);
            p[13 + k * 12] = uv[1] + (k & 2 ? uv[3] - 1 : 4);
            memset(p + 4 + k * 12, 128, 3);
        }
    }
    ++g_ribbon_count;
}

static int32_t fixed(int32_t x, int32_t y) { return (int32_t)((uint32_t)x * y) >> 12; }

int32_t ribbon_cubic(int32_t t, const int32_t p[4]) {
    int32_t a = 3 * (p[1] - p[2]) + p[3] - p[0];
    int32_t b = 2 * p[0] - 5 * p[1] + 4 * p[2] - p[3];
    int32_t c = p[2] - p[0];
    int32_t mid = (p[1] + p[2]) / 2;
    int32_t curve = p[1] + fixed(t, c + fixed(t, b + fixed(t, a)));
    return curve - (curve - mid) / 4;
}

int32_t ribbon_hermite(int32_t t, const int32_t p[4]) {
    int32_t t2 = fixed(t, t), t3 = fixed(t2, t);
    int32_t blend = fixed(t2, 12288) - fixed(t3, 8192);
    int32_t from = t3 - fixed(t2, 8192) + t;
    int32_t to = t3 - t2;
    uint32_t result = (uint32_t)(4096 - blend) * p[0] + (uint32_t)blend * p[1];
    result += fixed(from, (uint32_t)p[2] << 12);
    result += fixed(to, (uint32_t)p[3] << 12);
    return (int32_t)result >> 12;
}

void ribbon_subdivide(ref line) {
    struct ribbon *r = AT(struct ribbon, line);
    struct ribbon_vertex *v = AT(struct ribbon_vertex, line);
    if (r->count - r->start < 3) return;
    for (int i = 0; i + 2 < r->count; ++i) {
        if (v[i].split == 1) continue;
        for (int end = 0; end < 2; ++end) {
            for (int k = 0; k < 3; ++k) {
                int32_t p[] = { v[i].tip[end][k], v[i+1].tip[end][k],
                                v[i+1].tangent[end][k], v[i+2].tangent[end][k] };
                v[i].midpoint[end][k] = ribbon_hermite(2048, p);
            }
        }
        v[i].split = 1;
    }
}

void ribbon_curve(ref line, int32_t index, int32_t tip) {
    struct ribbon_vertex *v = AT(struct ribbon_vertex, line) + index;
    for (int k = 0; k < 3; ++k) {
        int32_t p[4];
        for (int j = 0; j < 4; ++j) p[j] = v[j].tip[tip][k];
        v[1].tip[tip][k] = ribbon_cubic(0, p);
        v[1].midpoint[tip][k] = ribbon_cubic(2048, p);
        v[2].tip[tip][k] = ribbon_cubic(4096, p);
    }
}

void ribbon_smooth(ref line) {
    struct ribbon *r = AT(struct ribbon, line);
    struct ribbon_vertex *v = AT(struct ribbon_vertex, line);
    if (r->count - r->start < 4) return;
    for (int i = 0; i + 4 < r->count; ++i) {
        if (v[i+1].split != 1 && short_distance(v[i+1].tip[1], v[i+2].tip[1]) >= 64) {
            ribbon_curve(line, i, 0);
            ribbon_curve(line, i, 1);
            v[i+1].split = 1;
        }
    }
}

void ribbons_draw(void) {
    PushMatrix();
    for (int n = 0; n < g_ribbon_count && n < 3; ++n) {
        struct ribbon *r = &g_ribbons[n];
        if (r->start + 1 < r->count) {
            ribbon_smooth(ADDRESS(r));
            trail_draw(ADDRESS(r));
        }
    }
    PopMatrix();
}

void shadow_direction(const int16_t direction[3]) {
    g_shadow_direction.x = direction[0];
    g_shadow_direction.y = direction[1];
    g_shadow_direction.z = direction[2];
}
