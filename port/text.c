#include "text.h"
#include "texture.h"
#include "packets.h"
#include "port_names.h"
#ifndef SPY_REPLAY
#include "roster_api.h"
#endif

void text_init(ref pool, int32_t count) {
    uint32_t page = GetTPage(0, 0, 960, 256);
    g_letter_capacity = count;
    g_letter_pool = pool;
    g_pulse = 0;
    g_pulse_step = 4;
    for (int n = 0; n < count * 2; ++n) {
        uint8_t *packet = port_ram(pool + n * 40);
        SetPolyFT4(packet);
        *(uint16_t *)(packet + 22) = page;
    }
    text_pulse();
}

struct substitutions {
    const uint32_t *values;
    unsigned count, next;
    int guest;
};

static uint32_t take_value(struct substitutions *s) {
    unsigned i = s->next++;
    if (i < s->count) return s->values[i];
    if (s->guest && i < 32) return port_stacked(port_cpu, s->guest + i);
    return 0;
}

static int colour_code(uint8_t c) {
    switch (c) {
    case 'b': return 253;
    case 'g': return 254;
    case 'p': return 246;
    case 'r': return 255;
    case 'w': return 247;
    case 'y': return 252;
    default: return 0;
    }
}

static unsigned number(uint8_t *out, unsigned pos, uint32_t value, int decimal) {
    uint8_t digits[11];
    int n = 0;
    unsigned base = decimal ? 10 : 16;
    if (decimal && (int32_t)value < 0) {
        if (pos < 255) out[pos++] = '-';
        value = 0u - value;
    }
    do {
        digits[n++] = "0123456789abcdef"[value % base];
        value /= base;
    } while (value);
    while (n && pos < 255) out[pos++] = digits[--n];
    return pos;
}

/* The disc uses only three numeric/string substitutions, %c and the
 * two-letter colour codes. Unknown escapes leave the percent intact. */
static const uint8_t *format_line(uint8_t out[256], const uint8_t *src,
                                  struct substitutions *args, int colours) {
    unsigned n = 0;
    while (*src && *src != '\n') {
        uint8_t c = *src++;
        if (c == '%' && *src) {
            uint8_t kind = *src;
            if (kind == 't') {
                ++src;
                int index = colour_code(*src);
                if (colours && index && n < 255) out[n++] = index;
                if (*src) ++src;
                continue;
            }
            if (kind == 's') {
                ++src;
                const uint8_t *s = port_ram(take_value(args));
                while (n < 255 && *s) out[n++] = *s++;
                continue;
            }
            if (kind == 'c') { ++src; c = (uint8_t)take_value(args); }
            else if (kind == 'd' || kind == 'x') {
                ++src;
                n = number(out, n, take_value(args), kind == 'd');
                continue;
            }
        }
        if (n < 255) out[n++] = c;
    }
    out[n] = 0;
    return *src ? src + 1 : src;
}

static const struct letter_cell *glyph(ref font, uint32_t index) {
    return port_ram(font + 6 * index);
}

static int advance(const struct letter_cell *c, uint32_t flags) {
    return flags & 4 ? g_column_width : c->width + c->x;
}

static int width(ref font, const uint8_t *line, uint32_t flags, int filter) {
    int length = 0;
    while (*line) {
        unsigned index = (uint8_t)(*line++ - 32);
        if (!filter || index < 200) length += advance(glyph(font, index), flags);
    }
    return length;
}

static int measure(ref font, ref format, struct substitutions *args) {
    uint8_t line[256];
    format_line(line, port_ram(format), args, 0);
    return width(font, line, 0, 0);
}

int32_t font_measure(ref font, ref format, uint32_t first, uint32_t second) {
    uint32_t values[] = { first, second };
    struct substitutions args = { values, 2, 0, 2 };
    return measure(font, format, &args);
}

int32_t measure_values(const uint32_t *v, unsigned count) {
    if (count < 2) return 0;
    struct substitutions args = { v + 2, count - 2, 0, 0 };
    return measure(v[0], v[1], &args);
}

static void tint(int rgb[3], uint32_t index, uint8_t light) {
    const uint8_t *p = port_ram(ADDRESS_g_text_colors + index * 4);
    for (int i = 0; i < 3; ++i) rgb[i] = (p[i] * light) >> 7;
}

/* Keep the unmodulated colour in the two unused packet halfwords.
 * The selection sweep modulates only the colour sent to the GPU. */
static void submit_letter(ref address, uint8_t *p, const int rgb[3], int left, int top, int sweep) {
    if (!sweep) {
        for (int i = 0; i < 3; ++i) p[4 + i] = rgb[i];
    } else {
        int across = left & 0x7fff;
        int fade = across - g_text_edge + 64;
        if ((g_text_direction > 0) == (fade >= 0)) return;
        int wave = 64 - (((across >> 1) + top + g_text_sweep) & 127);
        if (wave < 0) wave = -wave;
        if (g_text_direction) fade = -fade;
        if (fade > 64) fade = 64;
        for (int i = 0; i < 3; ++i) p[4 + i] = rgb[i] * fade * (wave + 72) >> 13;
    }
    AddPrim(AT(uint32_t, g_order + 4), address);
}

static void paint(int x, int y, int scale, const struct letter_cell *c, uint16_t clut, const int rgb[3]) {
    ref address = g_letter_pool + 40 * (g_text_count++ + g_buffer * g_letter_capacity);
    uint8_t *p = port_ram(address);
    int left = (int16_t)(x + c->x), top = (int16_t)(y + c->y);
    for (int k = 0; k < 4; ++k) {
        uint8_t *vertex = p + 8 + 8 * k;
        *(int16_t *)vertex = left + (k & 1 ? c->width * scale >> 12 : 0);
        *(int16_t *)(vertex + 2) = top + (k & 2 ? c->height : 0);
        vertex[4] = c->u + (k & 1 ? c->width : 0);
        vertex[5] = c->v + (k & 2 ? c->height : 0);
    }
    *(uint16_t *)(p + 14) = clut;
    *(uint16_t *)(p + 30) = rgb[0] | (rgb[1] << 8);
    *(uint16_t *)(p + 38) = rgb[2];
    submit_letter(address, p, rgb, left, top, g_text_sweep);
}

void redraw_text(int32_t first, int32_t end) {
    ref old = g_letter_pool + 40 * (first + !g_buffer * g_letter_capacity);
    while (first++ < end && g_text_count < g_letter_capacity) {
        ref address = g_letter_pool + 40 * (g_text_count++ + g_buffer * g_letter_capacity);
        uint8_t *p = port_ram(address);
        memcpy(p + 8, (uint8_t *)port_ram(old) + 8, 32);
        old += 40;
        int rgb[3] = {p[30], p[31], *(int16_t *)(p + 38)};
        submit_letter(address, p, rgb, *(int16_t *)(p + 8), *(int16_t *)(p + 10), 1);
    }
}

static void print_lines(int16_t scale, uint8_t light, uint32_t colour, uint32_t flags, int x, int y,
                        ref font, ref format, struct substitutions *args) {
    ref message = format;
#ifndef SPY_REPLAY
    int start_y = y;
    uint32_t before = g_text_count;
    message = motk_roster_print_name(x, y, message);
#endif
    int large = font == LARGE_TYPE;
    uint16_t clut = GetClut(large ? 976 : 960, 511);
    int rgb[3], edge = -(scale * 5 >> 10);
    tint(rgb, colour, light);
    const uint8_t *src = port_ram(message);
    uint8_t line[256] = {0};
    while (*src) {
        src = format_line(line, src, args, 1);
        if (flags & 8) {
            int n = (int)strlen((const char *)line);
            for (int k = 0; k < n / 2; ++k) {
                uint8_t first = line[k];
                line[k] = line[n - 1 - k];
                line[n - 1 - k] = first;
            }
        }
        int total = flags & 0x23 ? width(font, line, flags, 1) : 0;
        int at = x;
        if (flags & 1) at -= total * scale >> 12;
        else if (flags & 2) at -= total * scale >> 13;
        for (int i = 0; line[i]; ++i) {
            if ((flags & 32) && at >= total + edge) at -= total;
            unsigned index = (uint8_t)(line[i] - 32);
            if (index > 200) {
                tint(rgb, 223 - index, light);
                continue;
            }
            const struct letter_cell *c = glyph(font, index);
            if (c->height && at < 512 && at > edge) {
                if (g_text_count >= g_letter_capacity) break;
                paint(at, y, scale, c, clut, rgb);
            }
            at += advance(c, flags) * scale >> 12;
        }
        y += large ? 37 : 12;
    }
#ifndef SPY_REPLAY
    /* The widescreen banner and sliding names consult the assembled
     * text, including substituted names, as well as the visible packets. */
    struct port_room room = port_room_begin();
    uint8_t *copy = port_room_for(&room, sizeof(line));
    memcpy(copy, line, sizeof(line));
    motk_picture_print(light, colour, flags, x, start_y, font, format, before, ADDRESS(copy));
    port_room_end(&room);
#endif
}

void text_print(int32_t scale, uint32_t light, uint32_t colour, uint32_t flags,
                int32_t x, int32_t y, ref font, ref format) {
    struct substitutions args = { NULL, 0, 0, 8 };
    print_lines((int16_t)scale, (uint8_t)light, colour, flags, x, y, font, format, &args);
}

void text_values(const uint32_t *v, unsigned count) {
    if (count < 8) return;
    struct substitutions args = { v + 8, count - 8, 0, 0 };
    print_lines((int16_t)v[0], (uint8_t)v[1], v[2], v[3], v[4], v[5], v[6], v[7], &args);
}
