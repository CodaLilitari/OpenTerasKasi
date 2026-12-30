#include "selection.h"
#include "display.h"
#include "library.h"
#include "archive.h"
#include "load.h"
#include "scene.h"
#include "text.h"
#include "roster_api.h"
#include "port_names.h"
#include <string.h>

void stars_init(void) {
    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 3; ++col)
            g_star_rotation.m[row][col] = row == col ? 4096 : 0;
        g_star_rotation.t[row] = 0;
    }
    g_star_points = 0x80113800u;
    g_star_packets[0] = 0x8011ae98u;
    g_star_packets[1] = 0x8012607cu;
    for (int i = 0; i < 3795; ++i) {
        int16_t *v = AT(int16_t, g_star_points + i * 8);
        v[3] = 0;
        v[2] = bios_rand();
        v[0] = (i % 61) * 1024 + (bios_rand() >> 5) - 32768;
        v[1] = (i / 61) * 1024 + (bios_rand() >> 5) - 32768;
        int light = (127 - (v[2] >> 8)) >> 2;
        for (int b = 0; b < 2; ++b) {
            uint8_t *p = AT(uint8_t, g_star_packets[b] + i * 12);
            *(uint32_t *)p = i % 5 ? 0 : 0x0e000000;
            p[4] = p[5] = light + 50;
            p[6] = light + 90;
            p[7] = 104;
        }
    }
}

void stars_queue(int32_t count) {
    for (int i = 0; i < count; i += 5)
        AddPrim(AT(uint32_t, g_order) + 100, g_star_packets[g_buffer] + 12 * i);
}

void sprite_move(ref face, int32_t x, int32_t y, int32_t w, int32_t h, int32_t z, uint32_t flip) {
    quad_size(face, (flip & 1) ? -w : w, (flip & 2) ? -h : h);
    quad_place(face, x, y, z);
}

static ref tile(int cx, int cy, int x, int y, int w, int h, int depth) {
    ref face = quad_take();
    struct quad *q = AT(struct quad, face);
    q->flags |= 2;
    SetShadeTex(q->packet[0], 0);
    SetShadeTex(q->packet[1], 0);
    q->colour[0] = q->colour[1] = q->colour[2] = 128;
    q->page0 = q->page1 = GetTPage(depth, 0, x, y);
    q->clut0 = q->clut1 = GetClut(cx, cy);
    int u = (x & 63) * (depth ? 2 : 4);
    for (int corner = 0; corner < 4; ++corner) {
        q->uv[corner][0] = u + (corner & 1 ? w - 1 : 0);
        q->uv[corner][1] = y + (corner & 2 ? h - 1 : 0);
    }
    return face;
}

ref sprite_icon(int32_t cx, int32_t cy, int32_t x, int32_t y, int32_t w, int32_t h, int32_t depth) {
    uint32_t pos[] = {cx, cy, x, y};
#ifndef SPY_REPLAY
    motk_icon_position(pos);
#endif
    return tile(pos[0], pos[1], pos[2], pos[3], w, h, depth);
}

static int tile_number(int selection) {
    return g_icon_order[selection & 15] + (selection & 16 ? 14 : 0);
}

static void set_icon(int index, int choice) {
    int n = tile_number(choice);
    ref face = tile(256 * (n & 1), 496 + n / 2, 640 + (n & 7) * 16,
                    384 + 32 * (n >> 3), 32, 32, 1);
    g_icons[index] = face;
    sprite_move(face, index * 56 + 4, 198, 56, 24, 30, 0);
    struct quad *q = AT(struct quad, face);
    q->colour[0] = q->colour[1] = q->colour[2] = 55;
}

void icons_init(void) {
    for (int i = 0; i < 14; ++i) {
        g_hover[i].intensity = 0;
        g_hover[i].choice = i;
        set_icon(i, i);
    }
}

void costume_icon(int32_t side) {
    int choice = g_picks[side], i = choice & 15;
    if (i >= 14 || g_hover[i].choice == choice) return;
    g_hover[i].choice = choice;
    if (i < 9) {
        if (g_icons[i]) quad_discard(g_icons[i]);
        g_icons[i] = 0;
        set_icon(i, choice);
    }
}

void portrait_pick(int32_t side) {
    unsigned slot = g_contenders[side].picked;
    if (slot >= 4) return;
    struct position_uv pos = g_portrait_place[side][slot];
    ref *face = &g_portraits[side][slot];
    if (!*face) *face = tile(pos.cx, pos.cy, pos.x, pos.y, 80, 128, 1);
    int small = (g_selection_flags & 64) != 0;
    sprite_move(*face, (side ? 320 : 32) + (slot & 1) * 80, slot & 2 ? 87 : 24,
                small ? 80 : 160, small ? 63 : 127, 50, 0);
    g_portrait_queue[side].place = pos;
    g_portrait_queue[side].number = tile_number(g_picks[side]);
}

int32_t portrait_load(void) {
#ifndef SPY_REPLAY
    motk_selected_images();
#endif
    for (int i = 0; i < 4; ++i) {
        struct portrait_read *slot = &g_portrait_queue[i];
        if (slot->number < 0) continue;
        if (i >= 2) {
            int gate = g_holograms[i - 2].gate;
            if (gate != 0 && gate != 19) continue;
        }
        ref image = i < 2 ? g_picture_end + 10784 * slot->number
                          : g_picture_tail + 2064 * slot->number;
        const struct position_uv *p = &slot->place;
        DrawSync(0);
        picture_load(image, p->cx, p->cy, p->x, p->y);
        slot->number = -1;
    }
    return 0;
}

void cursor_init(int32_t side) {
    if (!(g_selection_flags & (1u << side))) return;
    ref face = tile(976 + 16 * side, 510, 960 + 8 * side, 475, 32, 36, 0);
    g_selector[side] = face;
    sprite_move(face, (g_picks[side] & 15) * 56 + 4, 194, 64, 32, 0, 0);
    struct quad *q = AT(struct quad, face);
    for (int b = 0; b < 2; ++b) SetSemiTrans(q->packet[b], 1);
    quad_blend(face, 1);
}

void name_lines_init(void) {
    for (int side = 0; side < 2; ++side) {
        for (int b = 0; b < 2; ++b) {
            uint8_t *line = g_name_lines[side][b];
            SetLineG4(line);
            for (int i = 0; i < 4; ++i) {
                uint8_t *colour = line + 4 + 8 * i;
                int16_t *point = (int16_t *)(colour + 4);
                colour[0] = colour[1] = colour[2] = i == 1 ? 128 : 0;
                if (i == 1 || i == 2) colour[side + 1] = i == 1 ? 240 : 128;
                point[0] = 32 + side * 288 + (i >= 2 ? 160 : 0);
                point[1] = i == 1 || i == 2 ? 24 : 151;
            }
        }
    }
}

void banner_set(int32_t index, int32_t line, uint32_t a, uint32_t b) {
    g_scroll_id = index;
    g_scroll_line = line;
    g_scroll_at = 0;
    g_scroll_width = measure_text(SMALL_TYPE, g_banners[index], a, b);
}

void banner_tick(void) {
    if (++g_scroll_at >= g_scroll_width) g_scroll_at = 0;
    int sweep = g_text_sweep;
    g_text_sweep = 0;
    draw_text(4096, 96, 3, 32, g_scroll_at, g_scroll_line, SMALL_TYPE, g_banners[g_scroll_id]);
    g_text_sweep = sweep;
}

static int can_hover(int side) {
    int index = g_picks[side] & 15;
    return !g_available[side][index] || index == 4;
}

void icons_tick(void) {
    unsigned live = g_selection_flags ^ g_picked;
    for (int i = 0; i < 9; ++i) g_hover[i].phase = 0;
    for (int side = 0; side < 2; ++side) {
        int i = g_picks[side] & 15;
        if ((live & (1u << side)) && can_hover(side)) g_hover[i].phase |= 1;
    }
    for (int i = 0; i < 9; ++i) {
        int size = g_hover[i].intensity + (g_hover[i].phase ? 1 : -1);
        size = size < 0 ? 0 : size > 8 ? 8 : size;
        g_hover[i].intensity = (uint8_t)size;
        struct quad *face = AT(struct quad, g_icons[i]);
        face->colour[0] = face->colour[1] = face->colour[2] = 80 + size * 6;
        sprite_move(g_icons[i], i * 56 + 4 - size / 2, 198 - size / 2, 56 + size, 24 + size, size ? 10 : 30, 0);
    }
    for (int side = 0; side < 2; ++side) {
        if (!(live & (1u << side))) continue;
        ref cursor = g_selector[side];
        struct quad *q = AT(struct quad, cursor);
        SetShadeTex(q->packet[0], 0);
        SetShadeTex(q->packet[1], 0);
        int light = can_hover(side) ? (side ? g_pulse + 64 : 192 - g_pulse) : 32;
        q->colour[0] = q->colour[1] = q->colour[2] = light;
        int index = g_picks[side] & 15;
        if (index < 9) {
            q->flags &= ~64u;
            quad_place(cursor, index * 56, 194, 0);
        } else q->flags |= 64;
    }
    /* Two costumes of one visible character share an icon. Alternate
     * with the text pulse while both players are choosing. */
    int a = g_picks[0] & 15, b = g_picks[1] & 15;
    if (a == b && g_picks[0] != g_picks[1] && !g_available[0][a] && !g_available[1][b] &&
        (g_selection_flags & 3) == 3) {
        costume_icon(g_pulse < 65);
    } else {
        if ((live & 1) && !g_available[0][a]) costume_icon(0);
        if ((live & 2) && !g_available[1][b]) costume_icon(1);
    }
}

void choice_names(void) {
#ifndef SPY_REPLAY
    int active = motk_names_begin();
#endif
    if (g_arena >= 9) g_arena = 8;
    if (g_choose_arena && (g_match_mode == 1 || g_match_mode == 4))
        draw_text(4096, 128, 1, 2, 256, 49, SMALL_TYPE, 0x800ab31cu, ADDRESS(g_arenas[g_arena]));
    for (int side = 0; side < 2; ++side) {
        if (!(g_selection_flags & (4u << side))) continue;
        int x = side ? 400 : 110;
        draw_text(4096, g_pulse, 2, 2, x, 84, SMALL_TYPE, 0x8001a6c0u);
        draw_text(4096, g_pulse, 2, 2, x, 94, SMALL_TYPE, side ? 0x8001a6d8u : 0x8001a6ccu);
    }
    for (int side = 0; side < 2; ++side) {
        uint32_t bit = 1u << side;
        if (!(g_selection_flags & bit)) continue;
        int choice = g_picks[side];
        int colour = choice & 16 ? 1 : 2;
        ref label = g_pick_names[g_icon_order[choice & 15]];
        if (g_picked & bit) {
            if (g_pulse_step < 0) continue;
            label = 0x800ab324u;
            colour = 8;
        }
        draw_text(4096, 128, colour, side, side ? 486 : 26, 150, SMALL_TYPE, label);
    }
#ifndef SPY_REPLAY
    motk_names_end(port_cpu, active);
#endif
}
