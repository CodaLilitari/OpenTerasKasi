/* A separate textured triangle for each scan line lets the two
 * holograms fade vertically and break up along different seams. */
#include "selection.h"
#include "display.h"
#include "sound.h"
#include "library.h"
#include "port_names.h"

static void hologram_texture(uint8_t *p, int palette, int x, int stride) {
    *(uint16_t *)(p + 14) = GetClut(palette, 511);
    *(uint16_t *)(p + 14 + stride) = GetTPage(0, 1, x, 256);
    SetShadeTex(p, 0);
    SetSemiTrans(p, 1);
}

void hologram_init(int32_t palette, int32_t x, int32_t side) {
    struct hologram *h = &g_holograms[side];
    int u = (x & 63) * 4;
    g_scan_line = 0;
    h->gate = 20;
    h->noise = h->frame = 0;
    h->ticks = 7;
    for (int i = 0; i < 100; ++i) {
        for (int b = 0; b < 2; ++b) {
            uint8_t *p = h->slices[b][i];
            SetPolyFT3(p);
            p[12] = u;
            p[20] = p[28] = u + 39;
            p[13] = p[21] = p[29] = (uint8_t)i;
            hologram_texture(p, palette, x, 8);
        }
    }
    for (int b = 0; b < 2; ++b) {
        uint8_t *p = h->window[b];
        SetPolyGT4(p);
        for (int i = 0; i < 4; ++i) {
            uint8_t *colour = p + 4 + 12 * i;
            int16_t *xy = (int16_t *)(colour + 4);
            int brightness = i & 2 ? 47 : 255;
            colour[0] = i & 2 ? 23 : 126;
            colour[1] = ((side ? 127 : 255) * brightness) >> 8;
            colour[2] = ((side ? 255 : 127) * brightness) >> 8;
            xy[0] = 171 + side * 90 + (((i & 1) ^ side) ? 79 : 0);
            xy[1] = i & 2 ? 179 : 167;
            colour[8] = u + (i & 1 ? 39 : 0);
            colour[9] = i & 2 ? 79 : 99;
        }
        hologram_texture(p, palette, x, 12);
    }
}

void hologram_draw(int32_t side, int32_t x, int32_t y, int32_t width, int32_t height, int32_t forward) {
    struct hologram *h = &g_holograms[side];
    if (++g_scan_line >= 109) g_scan_line = -10;
    if (!h->noise) {
        h->noise = bios_rand() < 64 ? 8 : 0;
        if (h->noise) sound_play(0, 22, 0, 32);
    } else --h->noise;
    int start = bios_rand() & 63;
    start += bios_rand() & 31;
    uint32_t bits = (uint32_t)bios_rand() << 16;
    bits |= bios_rand();
    uint32_t *head = port_at(g_order);
    if (h->gate < 6 || h->gate >= 35) AddPrim(head, ADDRESS(h->window[g_buffer]));
    int stride = h->gate < 20 ? h->gate + 1 : 41 - h->gate;
    int broken = 0;
    for (int i = 0; i < height && i < 100; ++i) {
        uint8_t *p = h->slices[g_buffer][i];
        int delta = i - g_scan_line;
        int falloff = delta * delta / 2;
        if (falloff > 96) falloff = 96;
        int light = (side ? 255 : 239) - falloff;
        int left = forward ? x : x + width - 1;
        int right = forward ? x + width - 1 : x;
        if (i > start) {
            if (!(bits & 1)) broken = 0;
            else if (h->noise || h->gate) {
                int shift = bits & (h->noise ? 15 : 63);
                left = x - shift;
                right = x + width - 1 + shift;
            } else if (!broken) {
                light = 96;
                broken = 1;
            }
            bits >>= 1;
        }
        p[4] = p[5] = p[6] = light >> 1;
        p[5 + side] = (light * 255) >> 8;
        for (int k = 0; k < 3; ++k) {
            int16_t *xy = (int16_t *)(p + 8 + k * 8);
            xy[0] = k ? right : left;
            xy[1] = y + i + (k == 2);
        }
        if (h->gate != 20 && stride > 0 && !(i % stride))
            AddPrim(head, ADDRESS(p));
    }
}
