/* Animate the old screen on 240 quads while the next picture or arena
 * arrives. The last projection is a triple even though only two corners
 * remain. It still consumes the same random draws as the other triples. */
#include "menu.h"
#include "archive.h"
#include "display.h"
#include "effect_lists.h"
#include "geometry.h"
#include "library.h"
#include "load.h"
#include "roster_api.h"
#include "screen.h"
#include "selection.h"
#include "storage.h"
#include "text.h"
#include "port_names.h"

struct motion {
    int on[6], step[6];
    int scatter;
};
struct grid_node { int16_t x, y, z, pad; };
struct projected { int16_t x, y; };
typedef uint8_t cell[52];

static void choose_motion(struct motion *m) {
    int active = 0;
    const int range[] = {5, 5, 10, 5, 5, 32};
    for (int i = 0; i < 6; ++i) {
        m->on[i] = bios_rand() % 2;
        active += m->on[i];
        m->step[i] = bios_rand() % (2 * range[i] + 1) - range[i];
    }
    if (!active) m->on[bios_rand() % 6] = 1;
    int rotations = !!m->step[3] + !!m->step[4] + !!m->step[5];
    if (rotations != 1) m->on[2] = 1;
    m->step[0] = bios_rand() % 10 + 5;
    m->step[1] = bios_rand() % 10 + 5;
    if (bios_rand() & 1) m->step[0] *= -1;
    if (bios_rand() & 1) m->step[1] *= -1;
    g_grid_mode = bios_rand() % 10;
    m->scatter = 0;
}

static void grid_init(struct grid_node *nodes, cell *packets) {
    for (int y = 0; y < 16; ++y) {
        for (int x = 0; x < 17; ++x) {
            struct grid_node *v = &nodes[17 * y + x];
            v->x = 16 * x - 128;
            v->y = 16 * y - 120;
            v->z = 0;
            if (x == 16 || y == 15) continue;
            for (int side = 0; side < 2; ++side) {
                uint8_t *p = packets[side * 240 + y * 16 + x];
                SetPolyGT4(p);
                for (int i = 0; i < 4; ++i) {
                    uint8_t *corner = p + 4 + i * 12;
                    corner[0] = corner[1] = corner[2] = 128;
                    int u = 16 * (x + (i & 1));
                    int t = 16 * (y + (i >> 1));
                    corner[8] = u == 256 ? 255 : u;
                    corner[9] = t == 240 ? 239 : t;
                }
                *(uint16_t *)(p + 26) = GetTPage(2, 1, 512, 0);
                SetSemiTrans(p, 1);
            }
        }
    }
}

static void orient_grid(const struct motion *m, int tick) {
    psyq_matrix view = {{{4096, 0, 0}, {0, 4096, 0}, {0, 0, 4096}}, 0, {0, 0, 256}};
    if (g_grid_mode == 7 || g_grid_mode == 0) view.t[2] += 30 * tick;
    else if (g_grid_mode == 8) RotMatrixZ(-96 * (tick + 1), &view);
    else if (g_grid_mode != 2) {
        if (m->on[0]) view.t[0] = m->step[0] * tick;
        if (m->on[1]) view.t[1] = m->step[1] * tick;
        if (m->on[2]) view.t[2] += (m->step[2] + 30) * tick;
        if (m->on[3]) RotMatrixX((m->step[3] - 32) * (tick + 1), &view);
        if (m->on[4]) RotMatrixY((m->step[4] - 32) * (tick + 1), &view);
        if (m->on[5]) RotMatrixZ((m->step[5] + 128) * (tick + 1), &view);
    }
    for (int k = 0; k < 3; ++k) view.m[0][k] *= 2;
    view.t[0] *= 2;
    SetRotMatrix(&view);
    SetTransMatrix(&view);
}

static void deform(struct motion *m, int tick, struct projected *p) {
    if (g_grid_mode == 2) {
        int sx = tick < 25 ? 100 + 8 * tick : 300 - 7 * tick;
        int sy = 100 - tick * 4;
        if (sx < 2) sx = 2;
        if (sy < 2) sy = 2;
        for (int i = 0; i < 3; ++i) {
            p[i].x = (p[i].x - 256) * sx / 100 + 256;
            p[i].y = (p[i].y - 120) * sy / 100 + 120;
        }
    } else if (g_grid_mode == 0 || g_grid_mode == 7) {
        int spread = 16;
        if (g_grid_mode == 7) {
            if (m->scatter < 8192) m->scatter = 8192;
            spread = m->scatter++ >> 11;
        }
        for (int i = 0; i < 3; ++i) {
            p[i].x += bios_rand() % spread;
            p[i].y += bios_rand() % spread;
        }
    }
}

static void project_grid(struct motion *m, int tick, const struct grid_node *nodes,
                         struct projected *xy, cell *packets) {
    orient_grid(m, tick - 1);
    for (int i = 0; i < 272; i += 3) {
        for (int k = 0; k < 3; ++k) {
            const struct grid_node *v = &nodes[i + k];
            gte_set(GTE_VXY0 + 2 * k, (uint16_t)v->x | (uint32_t)(uint16_t)v->y << 16);
            gte_set(GTE_VZ0 + 2 * k, v->z);
        }
        gte_do(GTE_RTPT);
        for (int k = 0; k < 3; ++k) {
            uint32_t point = gte_get(GTE_SXY0 + k);
            xy[i + k].x = point;
            xy[i + k].y = point >> 16;
        }
        deform(m, tick, &xy[i]);
    }
    for (int i = 0; i < 240; ++i) {
        uint8_t *p = packets[g_buffer * 240 + i];
        for (int k = 0; k < 4; ++k) {
            uint8_t *corner = p + 4 + k * 12;
            corner[0] = corner[1] = corner[2] = 128 - tick * 4 / 5;
            int node = i + i / 16 + (k & 1) + (k >> 1) * 17;
            memcpy(corner + 4, &xy[node], 4);
        }
        AddPrim(AT(uint32_t, g_order + 8), ADDRESS(p));
    }
}

void grid_transition(int32_t into_fight, ref message) {
#ifndef SPY_REPLAY
    motk_grid_change(1);
#endif
    struct motion motion;
    choose_motion(&motion);
    DrawSync(0);
    for (int i = 0; i < 4; ++i) pool_clear(i);
    ref front = 0;
    if (into_fight == 1) {
        text_init(pool_allocate(256, 40, 2), 128);
        if (!g_read_pending) arena_read((int8_t)g_arena);
    } else {
        int32_t bytes = 0;
        text_init(0x8013f800u, 640);
        front = archive_read(AT(const char, 0x8001b8e0u), 0, &bytes, 0);
    }
    SetGeomScreen(256);
    screen_copy();
    new_screen(129, 512, 240, 0);
    struct grid_node *nodes = port_ram(0x80131800u);
    struct projected *xy = port_ram(0x80132098u);
    cell *packets = port_ram(0x801324e4u);
    grid_init(nodes, packets);
    VSync(0);
    int tick = 0, finished = 0;
    while ((g_read_pending && CdReadSync(1, NULL)) || !finished) {
        frame_begin();
        stars_queue(star_field(g_star_points, g_star_packets[g_buffer], 3795));
        /* Motion starts at zero, shading at one. At the end the matrix
         * stays still, but we still project it and consume the jitter. */
        if (tick >= 160) finished = 1;
        else ++tick;
        project_grid(&motion, tick, nodes, xy, packets);
        if (message) draw_text(4096, 128, 2, 2, 256, 83, LARGE_TYPE, message);
        DrawSync(0);
        frame_end();
    }
    if (!into_fight) {
        picture_fixed(front);
        new_screen(1, 480, 96, 0x80010704u);
    }
    quads_init(0, 0);
    effects_init();
    g_read_pending = 0;
#ifndef SPY_REPLAY
    motk_grid_change(0);
#endif
}
