#include "display.h"
#include "scene.h"
#include "render.h"
#include "library.h"
#include "timers.h"
#include "port_names.h"
#include <string.h>
#ifndef SPY_REPLAY
#include "roster_api.h"
#endif

void texture_reset(void) {
    g_first_page = g_next_page = 0;
    g_first_clut = g_next_clut = g_reserved_rows;
}

void bars_init(void) {
    for (int row = 0; row < 4; ++row) {
        for (int n = 0; n < 20; ++n) {
            for (int b = 0; b < 2; ++b) {
                uint8_t *p = g_bars[b][row][n];
                int16_t *xy = (int16_t *)(p + 8);
                xy[0] = 16;
                xy[1] = 37 + 8 * row;
                xy[2] = 260;
                xy[3] = 3;
                p[4] = p[5] = 0;
                p[6] = 8 * row;
                SetTile(p);
            }
        }
    }
}

void bars_update(void) {
    g_bar_ticks[1] = g_bar_ticks[2] = 256;
    g_bar_count = 3;
}

ref order_pack(ref head) {
    const uint32_t last = 0x04ffffff;
    if (*(uint32_t *)port_ram(0) == last) return 0;
    ref first = 0, previous = 0;
    /* Skip empty entries. End a corrupt cycle rather than walking RAM
     * indefinitely. A valid list fits in the number of words of RAM. */
    for (int i = 0; i < 0x100000; ++i) {
        uint32_t next = *(uint32_t *)port_ram(head);
        if (next & 0xff000000) {
            if (!first) first = head;
            if (previous) {
                uint32_t *p = AT(uint32_t, previous);
                *p = (*p & 0xff000000) | (head & 0xffffff);
            }
            if (next == last) break;
            previous = head;
        }
        if ((next & 0xffffff) == 0xffffff) break;
        head = next & 0xffffff;
    }
    return first;
}

void frame_display(void) {
    PutDrawEnv(g_screen);
    PutDispEnv(g_screen + 92);
}

void frame_end(void) {
    uint32_t now = GetRCnt(0xf2000001);
    if ((unsigned)g_display_count < 20) {
        g_display_ticks[g_display_count++] = now - g_display_ticks[0];
        g_display_ticks[0] = now;
    }
    if (g_show_profile) bars_update();
    VSync(g_sync_mode);
    if (g_display_wait && !--g_display_wait) SetDispMask(1);
    frame_display();
    DrawOTag(g_front_order + 31 * 4);
    DrawOTag(g_order + 2047 * 4);
    ResetRCnt(0xf2000001);
    g_bar_count = g_timer_samples = g_profile_count = g_display_count = 1;
    g_bar_ticks[0] = g_intervals[0] = g_profile_ticks[0] = g_display_ticks[0] = 0;
    g_clock += 512;
}

void order_low(void) { DrawOTag(g_order + (g_shadow_dim - 1) * 4); }

static void environments(int width, int height, int dx, int dy) {
    for (int i = 0; i < 2; ++i) {
        SetDefDrawEnv((psyq_draw_env *)g_screens[i], i * dx, i * dy, width, height);
        SetDefDispEnv((psyq_disp_env *)&g_screens[i][92], (1 - i) * dx, (1 - i) * dy, width, height);
    }
}

void frame_cycle(void) {
    static const int widths[3] = {320, 384, 512};
    unsigned mode = (unsigned)g_resolution % 3;
    int width = widths[mode];
    SetGeomOffset(width / 2, mode == 2 ? 170 : 160);
    g_resolution = (mode + 1) % 3;
    environments(width, 240, width, 0);
}

int32_t arc_sine(int32_t y) {
    int x = 4096 - (int32_t)((uint32_t)y * y) / 4096;
    return ratan2(y, SquareRoot12(x < 0 ? -x : x) + 1);
}

void frame_clear(uint32_t red, uint32_t green, uint32_t blue) {
    for (int i = 0; i < 2; ++i) {
        g_screens[i][25] = (uint8_t)red;
        g_screens[i][26] = (uint8_t)green;
        g_screens[i][27] = (uint8_t)blue;
    }
}

void frame_setup(int32_t width, int32_t height, int32_t distance, int32_t clear) {
    DrawSync(0);
    VSync(0);
    SetDispMask(0);
    bars_init();
    SetGeomOffset(width / 2, height / 2);
    SetGeomScreen(distance);
    g_buffer = 0;
    environments(width, height, 0, height);
    g_screens[0][22] = g_screens[1][22] = 1;
    g_screens[0][24] = g_screens[1][24] = (uint8_t)clear;
    g_display_wait = 3;
}

static ref *fade_at(int buffer) { return (ref *)&g_screens[buffer][8304]; }

void fade_draw(void) { AddPrim(AT(uint32_t, g_order), *fade_at(g_buffer)); }

static void strip(ref packet, int top, int bottom) {
    uint32_t *p = AT(uint32_t, packet);
    p[2] = (uint32_t)top << 16;
    p[4] = p[2] | 512;
    p[6] = (uint32_t)bottom << 16;
    p[8] = p[6] | 512;
}

void fade_bounds(ref unused, int32_t top, int32_t bottom) {
    (void)unused;
    for (int i = 0; i < 2; ++i) strip(*fade_at(i), top, bottom);
}

void fade_init(void) {
    for (int i = 0; i < 2; ++i) {
        *fade_at(i) = ADDRESS(g_fades[i]);
        SetPolyG4(g_fades[i]);
        SetSemiTrans(g_fades[i], 1);
    }
    fade_bounds(0, 0, 240);
}

void strip_bounds(ref item, int32_t top, int32_t bottom) {
    for (int i = 0; i < 2; ++i) strip(*AT(ref, item + 8 + 4 * i), top, bottom);
}

void strip_draw(ref item) {
    ref p = *AT(ref, item + 8 + 4 * g_buffer);
    if (p) AddPrim(AT(uint32_t, g_front_order + 120), p);
}

static void queue(ref packet, int depth) {
    if ((uint32_t)depth < 2048) AddPrim(AT(uint32_t, g_order + depth * 4), packet);
}

static void set_corner(int n, const int16_t point[3]) {
    gte_set(GTE_VXY0 + 2 * n, (uint16_t)point[0] | (uint32_t)(uint16_t)point[1] << 16);
    gte_set(GTE_VZ0 + 2 * n, point[2]);
}

static int project(const struct quad *q, uint32_t *packet) {
    set_corner(0, q->corner[0]);
    gte_do(GTE_RTPS);
    packet[2] = gte_get(GTE_SXY2);
    for (int i = 0; i < 3; ++i) set_corner(i, q->corner[i + 1]);
    gte_do(GTE_RTPT);
    for (int i = 0; i < 3; ++i) packet[4 + i * 2] = gte_get(GTE_SXY0 + i);
    return gte_get(GTE_SZ3) >> 4;
}

void scene_picture(ref face) {
    const struct quad *q = AT(struct quad, face);
    ref packet = face + 4 + 40 * g_buffer;
    uint32_t *p = AT(uint32_t, packet);
#ifndef SPY_REPLAY
    motk_billboard_begin();
#endif
    for (int i = 0; i < 4; ++i) memcpy(&p[3 + i * 2], q->uv[i], 2);
    if (q->flags & 2) {
        int z = q->corner[0][2];
        for (int i = 0; i < 4; ++i) {
            memcpy(&p[2 + i * 2], q->corner[i], 4);
            if (z < q->corner[i][2]) z = q->corner[i][2];
        }
        queue(packet, z);
    } else if (q->flags & 4) {
        queue(packet, project(q, p));
    } else if (q->flags & 0x20) {
        set_corner(0, q->corner[0]);
        set_corner(1, q->corner[1]);
        /* This two-point path has no specified third vertex. */
        int16_t origin[3] = {0, 0, 0};
        set_corner(2, origin);
        gte_do(GTE_RTPT);
        p[2] = gte_get(GTE_SXY0);
        p[3] = gte_get(GTE_SXY1);
        queue(packet, gte_get(GTE_SZ3) >> 4);
    } else if (q->flags & 8) {
        psyq_matrix m = g_billboard;
        int32_t flags;
        psyq_vector position;
        PushMatrix();
        if (q->flags & 0x2000) RotMatrixY(1280, &m);
        if (q->flags & 0x4000) RotMatrixX(1024, &m);
        RotTrans(q->center, &position, &flags);
        memcpy(m.t, &position, 12);
        SetRotMatrix(&m);
        SetTransMatrix(&m);
        queue(packet, project(q, p) - (q->flags & 0x1000 ? 16 : 0));
        PopMatrix();
    }
    for (int i = 0; i < 3; ++i) ((uint8_t *)p)[4 + i] = (uint8_t)q->colour[i];
#ifndef SPY_REPLAY
    motk_billboard_end(face);
#endif
}

struct star { uint32_t xy; int32_t z; };

int32_t star_field(ref stars, ref packets, int32_t count) {
    uint32_t *saved = port_ram(0x1f800000);
    saved[0] = stars;
    saved[1] = packets;
    saved[2] = count;
    /* The scratchpad also serves as the star routine's save area on
     * entry from a translated menu. Keep it intact for the return. */
    saved[3] = port_cpu->r[16];
    saved[4] = port_cpu->r[31];
    saved[5] = port_cpu->r[17];
    saved[6] = port_cpu->r[18];
    saved[7] = port_cpu->r[19];
#ifndef SPY_REPLAY
    motk_sky_begin(packets);
#endif
    RotMatrixZ(1, &g_star_rotation);
    psyq_matrix m = g_star_rotation;
    for (int k = 0; k < 3; ++k) m.m[0][k] = (m.m[0][k] * 6554) >> 12;
    SetRotMatrix(&m);
    SetTransMatrix(&m);
    int drawn = 0;
    for (int n = 0; n < count; n += 3) {
        struct star *batch = AT(struct star, stars + n * sizeof(struct star));
        for (int k = 0; k < 3; ++k) {
            struct star *p = &batch[k];
            p->z -= 16;
            if (p->z < (k == 2 ? 0 : 1)) {
                uint32_t next = p->xy - ((int32_t)p->xy >> 17);
                p->xy = next - ((int32_t)((next >> 1) << 17) >> 1);
                p->z = 32767;
            }
            gte_set(GTE_VXY0 + 2 * k, p->xy);
            gte_set(GTE_VZ0 + 2 * k, p->z);
        }
        gte_do(GTE_RTPT);
        for (int k = 0; k < 3; ++k) {
            uint32_t xy = gte_get(GTE_SXY0 + k);
            if (xy & 0xff00fe00u) {
                batch[k].z = 0;
                continue;
            }
            uint8_t *p = AT(uint8_t, packets + drawn * 12);
            p[4] = p[5] = (uint8_t)(86 - (batch[k].z >> 9));
            p[6] = p[4] + 30;
            *(uint32_t *)(p + 8) = xy;
            ++drawn;
        }
    }
#ifndef SPY_REPLAY
    motk_sky_end();
#endif
    return drawn;
}
