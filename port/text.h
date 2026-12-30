/* Text the player sees. A font is a sequence of six-byte glyphs.
 * The original two entry points take a variable tail of 32-bit values.
 * Native call sites pass a counted array instead of relying on host ABI. */
#ifndef OTK_TEXT_H
#define OTK_TEXT_H
#include "port.h"

struct letter_cell {
    uint8_t u, v, width, height;
    int8_t x, y;
};
DATA(8008b390, struct letter_cell g_small_font[102])
DATA(8008b5f4, struct letter_cell g_input_font[91])
DATA(8008b818, struct letter_cell g_big_font[96])
DATA(8008ba5c, uint8_t g_text_colors[23][4])
DATA(800ab294, int32_t g_text_sweep)
DATA(800ab298, int32_t g_column_width)
DATA(800ab29c, int16_t g_text_edge)
DATA(800ab730, ref g_letter_pool)
DATA(800ab7e4, int16_t g_text_direction)
DATA(800ab84c, int32_t g_letter_capacity)

/* 8004fa44 */ void text_init(ref pool, int32_t count);
/* 8004fb38 */ int32_t font_measure(ref font, ref format, uint32_t first, uint32_t second);
/* 8004fd14 */ void text_print(int32_t scale, uint32_t light, uint32_t colour, uint32_t flags, int32_t x, int32_t y, ref font, ref format);
/* 800505e0 */ void redraw_text(int32_t first, int32_t end);
HOST(800749ec, sprintf)

void text_values(const uint32_t *values, unsigned count);
int32_t measure_values(const uint32_t *values, unsigned count);
#define draw_text(...) text_values((const uint32_t[]){__VA_ARGS__}, sizeof((const uint32_t[]){__VA_ARGS__}) / 4)
#define measure_text(...) measure_values((const uint32_t[]){__VA_ARGS__}, sizeof((const uint32_t[]){__VA_ARGS__}) / 4)

#define SMALL_TYPE 0x8008b390u
#define INPUT_TYPE 0x8008b5f4u
#define LARGE_TYPE 0x8008b818u
#endif
