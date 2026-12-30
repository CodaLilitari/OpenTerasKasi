/* The 256x256 texture pages and 16-colour rows at the bottom of VRAM. */
#ifndef OTK_TEXTURE_H
#define OTK_TEXTURE_H
#include "port.h"
#include "psyq.h"

struct small_clut { uint16_t palette[16], x, y; uint32_t handle; };
DATA(8001858c, uint16_t g_page_origins[16][2])
DATA(800aae1c, int32_t g_first_clut)
DATA(800aae20, int32_t g_first_page)
DATA(800aae24, int32_t g_next_page)
DATA(800aae28, int32_t g_next_clut)
DATA(800aae2c, int32_t g_buffer)
DATA(800aae38, int32_t g_depth_min)
DATA(800aae3c, int32_t g_depth_max)
DATA(800aae40, int32_t g_depth_count)
DATA(800aae68, int32_t g_texture_set)
DATA(800ab740, ref g_order)
DATA(800ab744, ref g_overlay_order)
DATA(800ab74c, int32_t g_pulse_step)
DATA(800ab7fc, int32_t g_text_count)
DATA(800ab804, ref g_front_order)
DATA(800ab848, int32_t g_pulse)
DATA(800ab85c, ref g_screen)
DATA(800ab864, ref g_overlay)
DATA(800ab8b8, ref g_front)
DATA(800b19c0, uint8_t g_screens[2][8308])
DATA(800b5de8, uint8_t g_overlays[2][1136])
DATA(800bed70, uint8_t g_fronts[2][240])

/* 8006d908 */ uint32_t LoadTPage(ref pixels, int32_t depth, int32_t blend, int32_t x, int32_t y, int32_t width, int32_t height);
/* 8006d9f4 */ uint32_t LoadClut(ref pixels, int32_t x, int32_t y);
/* 8006da5c */ uint32_t LoadClut2(ref pixels, int32_t x, int32_t y);
/* 8001daf8 */ void upload_cluts(ref file);
/* 8001dbe8 */ void reserve_clut(int16_t xy[2]);
/* 8001dc1c */ void reverse_clut(ref file, struct small_clut *clut);
GONE(8001dd3c, "Empty return between palette and texture page functions")
/* 8001dd44 */ void reserve_page(struct psyq_rect *area);
/* 8001dd88 */ void upload_pages(ref file);
/* 8001df20 */ uint32_t colour_index(int32_t offset);
/* 8001df44 */ uint32_t page_number(int32_t index, uint32_t depth, uint32_t blend); // index: 0 to 15
/* 8001e0b0 */ uint32_t page_coord(int32_t index, int32_t horizontal); // index: 0 to 15
/* 8001e260 */ void clut_translucent(uint32_t palette);
/* 8001e314 */ void clut_read(uint32_t palette, struct small_clut *out);
/* 8001e374 */ ref frame_begin(void);
/* 8001e444 */ void depth_range(int32_t depth, int32_t reset);
/* 8004f9ec */ void text_pulse(void);
DATA(800ac238, ref g_next_image)
/* 80071364 */ int32_t OpenTIM(ref data);
/* 80071374 */ struct psyq_tim *ReadTIM(struct psyq_tim *out);
#endif
