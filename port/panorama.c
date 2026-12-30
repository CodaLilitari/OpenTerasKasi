#include "panorama.h"
#include "storage.h"
#include "geometry.h"
#include "port_names.h"
#include <string.h>
#ifndef SPY_REPLAY
#include "roster_api.h"
#endif

static void gradient(ref packet, ref a, ref b, ref c, ref d) {
    ref colours[4] = {a, b, c, d};
    for (int i = 0; i < 4; ++i)
        memcpy(port_ram(packet + 4 + i * 8), port_ram(colours[i]), 3);
}

void strip_colour(ref strip, ref a, ref b, ref c, ref d) {
    for (int i = 0; i < 2; ++i) gradient(*AT(ref, strip + 8 + 4 * i), a, b, c, d);
}

void fade_colour(ref a, ref b, ref c, ref d) {
    for (int i = 0; i < 2; ++i) gradient(*(ref *)&g_screens[i][8304], a, b, c, d);
}

void panorama_page(uint32_t page) {
    uint32_t *packet = g_sky_mode[g_buffer];
    SetDrawMode(packet, 1, 1, (uint16_t)page, NULL);
    AddPrim(AT(uint32_t, g_front_order + 124), ADDRESS(packet));
}

void panorama_window(const psyq_rect *rect) {
    for (int i = 0; i < 2; ++i) SetTexWindow(g_sky_window[i], rect);
}

void panorama_colour(int32_t red, int32_t green, int32_t blue) {
    g_sky_tint[0] = red;
    g_sky_tint[1] = green;
    g_sky_tint[2] = blue;
}

void panorama_row(ref image, const psyq_rect *screen, const psyq_rect *tiles,
                  uint32_t size, uint32_t mode, ref info) {
    (void)mode;
    const struct backdrop *b = AT(struct backdrop, image);
    ref base = *AT(ref, b->packets[g_buffer]);
    for (int y = 0; y < tiles->h; ++y) {
        int first = (y + tiles->y) * b->width + tiles->x;
        const struct tile_info *row = AT(struct tile_info, info + first * 16);
        for (int x = 0; x < tiles->w; ++x) {
            ref address = base + (first + x) * 16;
            uint8_t *packet = AT(uint8_t, address);
            for (int i = 0; i < 3; ++i) packet[4 + i] = (uint8_t)g_sky_tint[i];
            *(int16_t *)&packet[8] = screen->x + x * (uint16_t)size;
            *(int16_t *)&packet[10] = screen->y + y * (uint16_t)size;
            if (*(uint16_t *)&packet[12] != 65535)
                AddPrim(AT(uint32_t, g_front_order + row->layer * 4), address);
        }
    }
}

void panorama(ref image, const psyq_rect *view, uint32_t size, uint32_t mode,
              int32_t shift, ref info) {
    const struct backdrop *b = AT(struct backdrop, image);
    int tile = (uint16_t)size;
    if (!tile) return;
    psyq_rect offset = { shift - (view->x & (tile - 1)), -(view->y & (tile - 1)),
                         view->w / tile, view->h / tile };
    psyq_rect tiles = { view->x / tile, view->y / tile, view->w / tile + 1, view->h / tile };
    if (tiles.w > b->width) tiles.w = b->width;
    panorama_row(image, &offset, &tiles, tile, (uint16_t)mode, info);
#ifndef SPY_REPLAY
    motk_picture_panorama(image);
#endif
}

void panorama_sprites(ref buffers, ref info, uint32_t width, uint32_t height) {
    ref *out = AT(ref, buffers);
    unsigned count = (uint16_t)width * (uint32_t)(uint16_t)height;
    for (int i = 0; i < 2; ++i) *AT(ref, out[i]) = allocate(count, 16);
    struct tile_info *tile = AT(struct tile_info, info);
    for (unsigned n = 0; n < count; ++n) {
        unsigned u = tile[n].u, v = tile[n].v;
        if (u == 255) v = tile[n].v = 255;
        else {
            if (tile[n].flags & 2) u += tile[n].size - 1;
            if (tile[n].flags & 1) v += tile[n].size - 1;
        }
        for (int i = 0; i < 2; ++i) {
            uint8_t *p = port_ram(*AT(ref, out[i]) + 16 * n);
            SetSprt16(p);
            memset(p + 4, 128, 3);
            p[12] = u;
            p[13] = v;
            *(uint16_t *)(p + 14) = tile[n].palette;
        }
    }
}

void panorama_init(ref image, ref info, uint32_t width, uint32_t height) {
    struct backdrop *b = AT(struct backdrop, image);
    b->width = width;
    b->height = height;
    b->size = AT(struct tile_info, info)->size;
    for (int i = 0; i < 2; ++i) b->packets[i] = allocate(1, 4);
    panorama_sprites(image + 16, info, width, height);
}

void panorama_strip(ref image) {
    struct backdrop *b = AT(struct backdrop, image);
    for (int i = 0; i < 2; ++i) {
        b->strips[i] = ADDRESS(g_sky_strips[i]);
        SetPolyG4(g_sky_strips[i]);
    }
}

void panorama_discard(ref image) {
    struct backdrop *b = AT(struct backdrop, image);
    for (int i = 0; i < 2; ++i) heap_release(*AT(ref, b->packets[i]));
    for (int i = 0; i < 2; ++i) heap_release(b->packets[i]);
}



int32_t outside(int32_t x, int32_t y, const int32_t bounds[4]) {
    return x < bounds[0] || x > bounds[1] || y < bounds[2] || y > bounds[3];
}

int32_t quadrant(int32_t x, int32_t y) {
    if (!x || !y) return 0;
    if (y > 0) return x > 0 ? 1 : 2;
    return x > 0 ? 4 : 3;
}

static void load_point(int index, const int16_t *p) {
    gte_set(GTE_VXY0 + 2 * index, (uint16_t)p[0] | ((uint32_t)p[1] << 16));
    gte_set(GTE_VZ0 + 2 * index, p[2]);
}

static void project_quad(const int16_t points[4][4], uint32_t xy[4]) {
    load_point(0, points[0]);
    gte_do(GTE_RTPS);
    xy[0] = gte_get(GTE_SXY2);
    for (int i = 0; i < 3; ++i) load_point(i, points[i + 1]);
    gte_do(GTE_RTPT);
    for (int i = 0; i < 3; ++i) xy[i + 1] = gte_get(GTE_SXY0 + i);
}

int32_t off_screen(int32_t x, int32_t y, int32_t width, int32_t height) {
    int16_t points[4][4] = { {x, y, -128}, {x + width, y, -128},
                             {x, y + height, -128}, {x + width, y + height, -128} };
    uint32_t xy[4];
    project_quad(points, xy);
    for (int i = 0; i < 4; ++i)
        if (!outside((int16_t)xy[i], (int16_t)(xy[i] >> 16), AT(int32_t, 0x1f800000))) return 0;
    return 1;
}

struct ribbon_work {
    union {
        FIELD(0x10, int16_t points[4][4])
        FIELD(0x44, uint32_t depth)
        FIELD(0x4c, ref packet)
        FIELD(0x58, int32_t index)
        FIELD(0x68, int32_t cue)
    };
};

void trail_piece(ref work, ref unused, ref first, ref second, int32_t left, int32_t right) {
    (void)unused;
    struct ribbon_work *w = AT(struct ribbon_work, work);
    ref ends[4] = {first, second, first + 8, second + 8};
    for (int i = 0; i < 4; ++i) memcpy(w->points[i], port_ram(ends[i]), 6);
    uint32_t xy[4];
    project_quad(w->points, xy);
    uint8_t *packet = AT(uint8_t, w->packet);
    for (int i = 0; i < 4; ++i) memcpy(packet + 8 + i * 12, &xy[i], 4);
    w->cue = gte_get(GTE_IR0);
    w->depth = gte_get(GTE_SZ3) >> 4;
    if (w->depth < 2048) {
        for (int i = 0; i < 4; ++i) memset(packet + 4 + i * 12, (i & 1) ? right : left, 3);
        AddPrim(AT(uint32_t, g_order + w->depth * 4), w->packet);
        w->packet += 52;
    }
}

void trail_draw(ref line) {
#ifndef SPY_REPLAY
    uint32_t length = motk_ribbon_begin(line);
#endif
    const ref work = 0x1f800000;
    struct ribbon_work *w = AT(struct ribbon_work, work);
    int16_t *start = AT(int16_t, line + 144), *count = start + 1;
    int rate = start[3];
    w->packet = *AT(ref, line + 136 + g_buffer * 4);
    for (w->index = *start; w->index + 1 < *count; ++w->index) {
        ref first = line + w->index * 68, second = first + 68;
        int16_t *intensity = AT(int16_t, first + 32);
        int left = *intensity, right = *AT(int16_t, second + 32);
        if (intensity[1]) {
            int middle = left + rate / 2;
            trail_piece(work, 0, first, first + 36, left, middle);
            trail_piece(work, 0, first + 36, second, middle, right);
        } else trail_piece(work, 0, first, second, left, right);
        *intensity -= rate;
        if (*intensity <= rate) {
            *intensity = 0;
            if (++*start == *count - 1) {
                *start = *count = 0;
                break;
            }
        }
    }
#ifndef SPY_REPLAY
    motk_ribbon_end(line, length);
#endif
}

static int clip_tile(int16_t v, int limit) {
    return v < 0 ? 0 : v >= limit ? limit - 1 : v;
}

void panorama_grid(ref image, ref points, ref unused, ref view, int32_t size, int32_t origin) {
    (void)unused;
    (void)view;
    const struct backdrop *b = AT(struct backdrop, image);
    if (!size || !b->width || !b->height) return;
    int left = clip_tile((g_sky_region[0] - origin) / size - 2, b->width);
    int right = clip_tile((g_sky_region[2] - origin) / size + 2, b->width);
    int top = clip_tile((g_sky_region[1] - origin) / size - 2, b->height);
    int bottom = clip_tile((g_sky_region[3] - origin) / size + 2, b->height);
    for (int y = top; y <= bottom; ++y) {
        struct tile_projection *row = AT(struct tile_projection, points + 16 * y * (b->width + 1));
        for (int x = left; x <= right; ++x) {
            int16_t pos[3] = { x * size + origin, y * size + origin, 0 };
            load_point(0, pos);
            gte_do(GTE_RTPS);
            uint32_t screen = gte_get(GTE_SXY2);
            row[x].x = screen;
            row[x].y = screen >> 16;
            row[x].z = gte_get(GTE_SZ3) >> 2;
            row[x].shade = gte_get(GTE_IR0);
            row[x].outside = row[x].x < g_sky_bounds[0] || row[x].x > g_sky_bounds[2] ||
                             row[x].y < g_sky_bounds[1] || row[x].y > g_sky_bounds[3];
        }
    }
}

void draw_edges(int32_t colour, const int16_t a[3], const int16_t b[3],
                const int16_t c[3], const int16_t d[3]) {
    const int16_t *corners[] = {a, b, c, d, a};
    uint8_t line[16] = {0};
    SetLineF2(line);
    memset(line + 4, colour, 3);
    for (int i = 0; i < 4; ++i) {
        memcpy(line + 8, corners[i], 4);
        memcpy(line + 12, corners[i + 1], 4);
        DrawPrim(line);
    }
}

void outline(const psyq_rect *rect) {
    int32_t x, y;
    ReadGeomOffset(&x, &y);
    x += rect->x;
    y += rect->y;
    int16_t a[3] = {x, y, 0}, b[3] = {x + rect->w, y, 0};
    int16_t c[3] = {x + rect->w, y + rect->h, 0}, d[3] = {x, y + rect->h, 0};
    draw_edges(255, a, b, c, d);
}

void outline_alt(const psyq_rect *rect) { outline(rect); }
