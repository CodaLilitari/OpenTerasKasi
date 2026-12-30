/* Front-end stills and the half-width image behind the pause menu. */
#ifndef OTK_SCREEN_H
#define OTK_SCREEN_H
#include "movie.h"

DATA(80019c48, struct picture_rect g_screen_layout[7])
DATA(800ab5d4, ref g_still)
DATA(800ab5d8, int32_t g_canvas_width)
DATA(800ab5dc, int32_t g_canvas_height)
DATA(800ab5e8, int32_t g_layout)
DATA(800ab5f0, int32_t g_left_x)
DATA(800ab5f4, int32_t g_left_y)
DATA(800ab5f8, int32_t g_left_width)
DATA(800ab5fc, int32_t g_right_x)
DATA(800ab600, int32_t g_right_y)
DATA(800ab604, int32_t g_right_width)
DATA(800ab60c, int32_t g_top_margin)
DATA(800ab61c, ref g_frame_data)

GONE(800509d4, "Only the epilogue of the preceding loop")
/* 800509e4 */ void prepare_screen(void);
/* 80050c7c */ void stretch_left(void);
/* 80050cc8 */ void show_still(ref frame);
/* 80050f80 */ void new_screen(int32_t layout, int32_t width, int32_t height, ref picture); // layout: 0 to 6
/* 80051124 */ void draw_backdrop(void);
#endif
