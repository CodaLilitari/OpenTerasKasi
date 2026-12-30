/* Sprites for the static and turning panoramas, and a strip of
 * connected gradient quads for a weapon in motion. */
#ifndef OTK_PANORAMA_H
#define OTK_PANORAMA_H
#include "display.h"

struct backdrop { uint16_t width, height, size, pad; ref strips[2], packets[2]; };
struct tile_info { uint16_t palette, page, u, v, flags, size; uint32_t layer; };
struct tile_projection { int16_t x, y; int32_t z, shade; int16_t outside, pad; };
DATA(800aae58, int32_t g_sky_tint[3])
DATA(800ab908, uint8_t g_sky_strips[2][36])
DATA(800ab950, uint32_t g_sky_mode[2][3])
DATA(800ab968, uint32_t g_sky_window[2][3])
DATA(800ab998, int32_t g_sky_bounds[4])
DATA(800ab9a8, int32_t g_sky_region[4])

/* 8006ef30 */ void DrawPrim(const uint8_t packet[16]);
/* 8001fa70 */ void strip_colour(ref strip, ref a, ref b, ref c, ref d);
/* 8001fbf0 */ void fade_colour(ref a, ref b, ref c, ref d);
/* 8001fdd0 */ void panorama(ref image, const struct psyq_rect *view, uint32_t size, uint32_t mode, int32_t shift, ref info);
/* 8001ffc0 */ void panorama_page(uint32_t page);
/* 80020058 */ void panorama_window(const struct psyq_rect *rect);
/* 800200a4 */ void panorama_colour(int32_t red, int32_t green, int32_t blue);
/* 800200b8 */ void panorama_row(ref image, const struct psyq_rect *screen, const struct psyq_rect *tiles, uint32_t size, uint32_t mode, ref info);
/* 80020240 */ int32_t outside(int32_t x, int32_t y, const int32_t bounds[4]);
/* 80020290 */ int32_t quadrant(int32_t x, int32_t y);
/* 800202d8 */ int32_t off_screen(int32_t x, int32_t y, int32_t width, int32_t height);
/* 800204f8 */ void trail_piece(ref work, ref unused, ref first, ref second, int32_t left, int32_t right);
/* 80020738 */ void trail_draw(ref line);
/* 80020d80 */ void panorama_grid(ref image, ref points, ref unused, ref view, int32_t size, int32_t origin);
GONE(80021160, "Empty return after the panorama vertex loop")
/* 80021168 */ void panorama_init(ref image, ref info, uint32_t width, uint32_t height);
/* 800211f4 */ void panorama_strip(ref image);
/* 80021240 */ void panorama_discard(ref image);
/* 800212a4 */ void panorama_sprites(ref buffers, ref info, uint32_t width, uint32_t height);
/* 800214c4 */ void outline(const struct psyq_rect *rect);
/* 800215a8 */ void outline_alt(const struct psyq_rect *rect);
/* 8002168c */ void draw_edges(int32_t colour, const int16_t a[3], const int16_t b[3], const int16_t c[3], const int16_t d[3]);
#endif
