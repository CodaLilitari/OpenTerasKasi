#include "meters.h"
#include "fighter.h"
#include "specials.h"
#include "port_names.h"

static ref layer(int slot) { return g_scene_layers[slot]; }

static void bounds(int slot, int w, int h, int x, int y, int z) {
    quad_size(layer(slot), w, h);
    quad_place(layer(slot), x, y, z);
}

static void area(int slot, int left, int top, int right, int bottom) {
    struct quad *q = AT(struct quad, layer(slot));
    for (int i = 0; i < 4; ++i) {
        q->uv[i][0] = i & 1 ? right : left;
        q->uv[i][1] = i & 2 ? bottom : top;
    }
}

static void raw(int slot, int on) {
    struct quad *q = AT(struct quad, layer(slot));
    SetShadeTex(q->packet[0], on);
    SetShadeTex(q->packet[1], on);
}

static void use_sheet(int slot, int page, ref data, int tint) {
    quad_page(layer(slot), g_effect_pages[page]);
    quad_palette(layer(slot), *AT(uint32_t, data + 36));
    if (tint) raw(slot, 0);
    const int16_t *box = AT(int16_t, data + 40);
    area(slot, box[0], box[1], box[0] + 4 * box[2] - 1, box[1] + box[3] - 1);
}

static void cycle(struct cycling_clut *seq, ref palette) {
    seq->palette = palette;
    seq->active |= 1;
    struct cycle *c = &seq->channel[0];
    c->start = 1;
    c->stop = 13;
    *(int16_t *)&c->pad = 0;
    c->phase = c->speed = 4096;
    c->mode |= 2;
}

void meters_init(void) {
    uint32_t page = GetTPage(0, 0, 960, 458);
    uint32_t palette = GetClut(992, 511);
    g_obscured = 0;
    for (int n = 0; n < 28; ++n) {
        ref piece = quad_take();
        if (!piece) return;
        struct quad *q = AT(struct quad, piece);
        q->flags |= 0x8002;
        SetShadeTex(q->packet[0], 1);
        SetShadeTex(q->packet[1], 1);
        q->page0 = q->page1 = page;
        q->clut0 = q->clut1 = palette;
        g_scene_layers[n] = piece;
    }
    bounds(0, 216, 17, 10, 19, 4);
    area(0, 0, 202, 215, 218);
    bounds(1, 216, 17, 286, 19, 4);
    area(1, 215, 202, 0, 218);
    for (int i = 2; i <= 5; ++i) {
        bounds(i, 0, 13, i & 1 ? 416 : 97, 21, i >= 4 ? 8 : 0);
        area(i, 216, 202, 216, 214);
        quad_palette(layer(i), GetClut(1008, 511));
        if (i >= 4) {
            raw(i, 0);
            quad_tint(layer(i), 64, 64, 64);
        }
    }
    bounds(6, 240, 2, 20, 48, 0);
    bounds(7, -240, 2, 476, 48, 0);
    area(6, 216, 202, 216, 214);
    area(7, 216, 202, 216, 214);
    for (int side = 0; side < 2; ++side) {
        int sign = side ? -1 : 1;
        int left = side ? 499 : 13;
        bounds(8 + side, sign * 216, 19, side ? 512 : 0, 208, 8);
        use_sheet(8 + side, 1, effect_sheet(1) + 336, 1);
        bounds(20 + side, 0, 3, side ? 484 : 28, 221, 0);
        area(20 + side, 216, 202, 216, 214);
        raw(20 + side, 0);
        ref first = effect_sheet(0) + 672;
        if (!side) g_bar_fill = *AT(uint32_t, first + 36);
        for (int k = 0; k < 5; ++k) {
            int slot = 10 + side * 5 + k;
            ref data = first + k * 48;
            bounds(slot, sign * (k == 4 ? 224 : 64), 8, left + (k == 4 ? 0 : sign * k * 49), 212, 0);
            if (k == 4 && !side) g_bar_full = *AT(uint32_t, data + 36);
            use_sheet(slot, 0, data, 0);
            cycle(&g_bar_cycles[k], data);
        }
        bounds(22 + side, sign * 216, 27, side ? 515 : -3, 204, 0);
        ref border = effect_sheet(1) + 672;
        use_sheet(22 + side, 1, border, 0);
        cycle(&g_bar_cycles[5], border);
    }
    ref flash = effect_sheet(2) - 336;
    for (int k = 24; k < 28; ++k) {
        use_sheet(k, 2, flash, 0);
        quad_hide(layer(k));
    }
    cycle(&g_impact_palette, flash);
    bounds(24, 512, 240, 0, 0, 4000);
    bounds(25, -256, 120, 512, 0, 4096);
    bounds(26, 256, 120, 0, 120, 4096);
    bounds(27, -256, 120, 512, 120, 4096);
}

static void align_piece(ref piece, ref origin) {
    const struct quad *q = AT(struct quad, origin);
    quad_place(piece, q->corner[0][0], q->corner[0][1], q->corner[0][2]);
}

void force_segment(int32_t value, int32_t side, int32_t slot) {
    ref piece = layer(10 + 5 * side + slot);
    int light = (int32_t)((uint32_t)value * 45 << 14) >> 24;
    if (value) { quad_show(piece); light += g_bar_glint; }
    else quad_hide(piece);
    if (value >= 4095) light = 128;
    quad_palette(piece, value < 4095 ? g_bar_fill : g_bar_full);
    quad_tint(piece, light, light, light);
    align_piece(piece, piece);
}

void force_meter(int32_t value, int32_t pulse, int32_t side) {
    int complete = value / 1024, part = value % 1024 * 4;
    for (int i = 0; i < 4; ++i)
        force_segment(value >= 4095 || i > complete ? 0 : i < complete ? 4096 : part, side, i);
    force_segment(value >= 4095 ? 4096 : 0, side, 4);
    ref bar = layer(20 + side), frame = layer(22 + side);
    struct quad *q = AT(struct quad, bar);
    int target = (part * 170 >> 12) * (side ? -1 : 1);
    q->width += (target - q->width) / 4;
    int light = g_bar_fade[side] < 255 ? g_bar_fade[side] / 2 : 128;
    if (g_bar_fade[side] < 255) pulse = light;
    quad_tint(layer(8 + side), light, light, light);
    quad_tint(bar, 255, pulse + 32, pulse + 32);
    align_piece(bar, bar);
    if (value < 3073) quad_hide(frame);
    else {
        int level = value * 128 >> 12;
        quad_show(frame);
        quad_tint(frame, level, level, level);
    }
    if (!side)
        for (int i = 0; i < 6; ++i) effect_queue(ADDRESS(&g_bar_cycles[i]));
}

void power_spent(int32_t side, int32_t before) {
    if (power(side) < before) g_bar_fade[side] = 0;
}

void health_meter(int32_t value, int32_t unused, int32_t side) {
    (void)unused;
    ref bar = layer(2 + side), trail = layer(4 + side);
    int width = (value * 126 >> 12) * (side ? -1 : 1);
    AT(struct quad, bar)->width = width;
    struct quad *t = AT(struct quad, trail);
    if (g_buffer) t->width += (t->width < width) - (t->width > width);
    align_piece(bar, bar);
    align_piece(trail, bar);
}

void power_pulse(uint32_t light, int32_t side) { g_bar_pulse[side] = light; }

void fight_meters(void) {
    if (g_obscured == 1) return;
    for (int i = 0; i < 2; ++i) force_meter(g_contenders[i].power, g_bar_pulse[i], i);
    for (int i = 0; i < 2; ++i) health_meter(g_contenders[i].health, 0, i);
    uint8_t value = g_bar_pulse[0] + g_bar_speed;
    g_bar_pulse[0] = g_bar_pulse[1] = value;
    if (value < 68 || value > 180) g_bar_speed = -g_bar_speed;
    for (int i = 0; i < 2; ++i)
        if (g_bar_fade[i] < 255) g_bar_fade[i] += 16;
    g_bar_glint = value / 6;
}
