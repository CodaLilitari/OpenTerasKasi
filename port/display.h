/* Double-buffered display, drawing order and input to the 2D passes. */
#ifndef OTK_DISPLAY_H
#define OTK_DISPLAY_H
#include "texture.h"
#include "packets.h"

DATA(800ac2b8, struct psyq_matrix g_star_rotation)
DATA(800185cc, struct psyq_matrix g_billboard)
DATA(800aae4c, int32_t g_resolution)
DATA(800aae81, uint8_t g_show_profile)
DATA(800ab338, int32_t g_sync_mode)
DATA(800ab528, int32_t g_display_wait)
DATA(800ab828, int32_t g_reserved_rows)
DATA(800ab8c0, uint8_t g_fades[2][36])
DATA(800ac258, int32_t g_bar_count)
DATA(800ac264, int32_t g_display_count)
DATA(800bf2f0, uint8_t g_bars[2][4][20][16])
DATA(800c3238, uint32_t g_bar_ticks[20])
DATA(800c3328, uint32_t g_display_ticks[20])

/* 8006c954 */ int32_t ResetRCnt(uint32_t id);
/* 8006ef90 */ void DrawOTag(ref tail);
/* 8006f004 */ ref PutDrawEnv(ref draw);
/* 80017f98 */ int32_t star_field(ref stars, ref packets, int32_t count);
/* 8001dadc */ void texture_reset(void);
/* 8001e4a0 */ void bars_init(void);
/* 8001e5cc */ void bars_update(void);
/* 8001e648 */ ref order_pack(ref head);
/* 8001e6e4 */ void frame_end(void);
/* 8001e8b0 */ void order_low(void);
/* 8001e8ec */ void frame_display(void);
/* 8001e91c */ void frame_cycle(void);
/* 8001ea24 */ int32_t arc_sine(int32_t y);
/* 8001ea84 */ void scene_picture(ref face);
/* 8001ef58 */ void frame_clear(uint32_t red, uint32_t green, uint32_t blue);
/* 8001ef90 */ void frame_setup(int32_t width, int32_t height, int32_t distance, int32_t clear);
/* 8001f0b4 */ void fade_draw(void);
/* 8001f12c */ void fade_init(void);
/* 8001f2a0 */ void fade_bounds(ref unused, int32_t top, int32_t bottom);
/* 8001f94c */ void strip_bounds(ref strip, int32_t top, int32_t bottom);
/* 8001fa0c */ void strip_draw(ref strip);
#endif
