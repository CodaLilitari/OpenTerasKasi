#include "screen.h"
#include "display.h"
#include "library.h"
#include "options.h"
#include "selection.h"
#include "roster_api.h"
#include "port_names.h"

struct corner { int16_t x, y; uint8_t u, v; uint16_t page; };
struct panel { uint32_t link, colour; struct corner vertex[4]; };
_Static_assert(sizeof(struct panel) == 40, "polygon size");

static struct panel *panels(int frame) {
    return (struct panel *)&g_fade[frame];
}

void prepare_screen(void) {
    for (int i = 0; i < 2; ++i) {
        struct panel *pair = panels(i);
        SetPolyFT4((uint8_t *)&pair[0]);
        SetPolyFT4((uint8_t *)&pair[1]);
        g_fade[i].first = g_fade[i].second = (struct rgb){128, 128, 128};
        int x = g_margin;
        for (int half = 0; half < 2; ++half) {
            int w = half ? g_right_width : g_left_width;
            for (int j = 0; j < 4; ++j) {
                struct corner *v = &pair[half].vertex[j];
                v->x = x + (j >= 2 ? w : 0);
                v->y = g_top_margin + ((j & 1) ? 0 : g_movie_height);
                v->u = j >= 2 ? w - 1 : 0;
                v->v = (j & 1) ? 0 : g_movie_height;
            }
            x += w;
        }
        pair[0].vertex[1].page = GetTPage(2, 0, g_left_x, g_left_y);
        pair[1].vertex[1].page = GetTPage(2, 0, g_right_x, g_right_y);
    }
    g_frame_data = 0x800d1800;
    g_strips[0] = 0x800ea800;
    g_strips[1] = 0x800ed500;
    g_codes[0] = 0x800f0200;
    g_codes[1] = 0x80100ba0;
}

void stretch_left(void) {
    int edge = g_margin + g_left_width + g_right_width;
    for (int i = 0; i < 2; ++i)
        panels(i)[0].vertex[2].x = panels(i)[0].vertex[3].x = edge;
}

/* A still is one ordinary MDEC image. Draw strips directly to the
 * display for 24-bit layouts, or into two texture pages for 16-bit. */
void show_still(ref frame) {
    g_strip_index = 0;
    int end;
    if (g_layout < 3) end = g_left_x + g_left_width;
    else {
        g_left_width = g_movie_width;
        const struct display_area *area = (const struct display_area *)&g_screens[g_buffer][92];
        g_left_x = area->shown.x + g_margin;
        g_left_y = area->shown.y + g_top_margin;
        end = g_left_x + g_movie_width / 2 * g_movie_format;
    }
    g_strip = (struct picture_rect){g_left_x, g_left_y, g_movie_format * 8, g_movie_height};
    DecDCTReset(0);
    DecDCToutCallback(0);
    DecDCTinCallback(0);
    CALL(0x8006bd20u, 0);
    CALL(0x8006bd40u, frame, g_codes[0]);
    DecDCTin(g_codes[0], g_movie_format);
    for (int side = 0; side < 2 && end && g_strip.w > 0; ++side) {
        while (g_strip.x < end) {
            ref address = g_strips[g_strip_index];
            int words = g_movie_format * g_movie_height * 4;
            DecDCTout(address, words);
            DecDCToutSync(0);
            uint16_t *pixels = port_at(address);
            for (int p = 0; p < words * 2; ++p) if (pixels[p] == 0x8000) pixels[p] = 0;
            DrawSync(0);
            LoadImage(ADDRESS_g_strip, address);
            g_strip_index ^= 1;
            g_strip.x += g_movie_format * 8;
        }
        if (end != g_left_x + g_left_width) break;
        g_strip.x = g_right_x;
        g_strip.y = g_right_y;
        end = g_right_x + g_right_width;
    }
    DrawSync(0);
    fade_tone(128);
}

void new_screen(int32_t layout, int32_t width, int32_t height, ref picture) {
#ifndef SPY_REPLAY
    motk_screen_change(1);
#endif
    const struct picture_rect *size = AT(struct picture_rect, ADDRESS_g_screen_layout + 8u * layout);
    g_layout = layout;
    g_still = picture;
    g_movie_width = width;
    g_movie_height = height;
    g_canvas_width = size->w;
    g_canvas_height = size->h;
    int split = (layout & 15) < 3;
    if (split) {
        g_left_width = ((width + 16) / 2) & 0xfff0;
        g_right_width = (width / 2) & 0xfff0;
        g_left_x = size->x;
        g_left_y = size->y;
        g_right_x = 768;
        g_right_y = 0;
    }
    g_margin = (g_canvas_width - width) / 2;
    g_top_margin = (g_canvas_height - height) / 2;
    prepare_screen();
    if (!split) {
        g_screens[0][109] = g_screens[1][109] = 1;
        g_movie_format = 3;
    } else {
        g_movie_format = 2;
        if (g_still) show_still(g_still);
        else stretch_left();
    }
    if (layout & 128) stars_init();
    frame_clear(0, 0, 0);
#ifndef SPY_REPLAY
    motk_screen_change(0);
#endif
}

void draw_backdrop(void) {
    if (!g_menu_player && g_layout >= 3) show_still(g_still);
    else {
        uint32_t *slot = AT(uint32_t, g_order) + 100;
        ref left = ADDRESS(&g_fade[g_buffer]);
        AddPrim(slot, left);
        if (g_menu_player) return;
        AddPrim(slot, left + 40);
    }
    stars_queue(star_field(g_star_points, g_star_packets[g_buffer], 3795));
}
