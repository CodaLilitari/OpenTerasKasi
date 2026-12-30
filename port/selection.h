/* Selection is shared by versus, team and arcade. Cards count from
 * zero. The session stores the active human side as one or two. */
#ifndef OTK_SELECTION_H
#define OTK_SELECTION_H
#include "card.h"
#include "fighter.h"

struct position_uv { int16_t cx, cy, x, y; };
struct portrait_read { int16_t number; struct position_uv place; };
struct icon_state { uint8_t intensity, phase, choice; };

DATA(80019fc8, struct position_uv g_portrait_place[2][4])
DATA(8001a008, uint8_t g_choices[32])
DATA(8001a028, uint8_t g_icon_order[32])
DATA(8001a048, uint8_t g_code_order[64])
DATA(8001a088, uint8_t g_character_codes[64])
DATA(8008f8d8, struct portrait_read g_portrait_queue[4])
DATA(8008f928, ref g_pick_names[14])
DATA(8008f900, ref g_banners[10])
DATA(8001a690, uint16_t g_demo_pads[2][12])
DATA(800ab0dc, uint32_t g_previous_pad)
DATA(800ab86c, int32_t g_demo_step)
DATA(800ab8ac, int32_t g_menu_timeout)
DATA(800ab340, int32_t g_extra_opponent)
DATA(800ab344, int32_t g_last_opponent)
DATA(800ab770, ref g_star_packets[2])
DATA(800ab7c0, int32_t g_scroll_at)
DATA(800ab7c4, int32_t g_scroll_line)
DATA(800ab7d0, int32_t g_scroll_width)
DATA(800ab7e0, int32_t g_scroll_id)
DATA(800ab858, int32_t g_final_choice)
DATA(800ab878, ref g_star_points)
DATA(800ab8b0, uint32_t g_picked)
DATA(800ab8b4, uint32_t g_selection_flags)
DATA(800abe00, ref g_selection_title)
DATA(800abe08, ref g_selector[2])
DATA(800abe10, ref g_portraits[2][4])
DATA(800abe30, ref g_icons[14])
DATA(800abe80, struct icon_state g_hover[14])
DATA(800ac29d, uint8_t g_human)
DATA(800b18b8, uint8_t g_name_lines[2][2][40])
DATA(800bef5e, uint8_t g_unlocked)
struct hologram {
    int32_t unused, frame, ticks, gate, noise;
    uint8_t slices[2][100][32];
    uint8_t window[2][52];
};
DATA(800bfcf0, struct hologram g_holograms[2])
DATA(800ab34c, int32_t g_joining)
DATA(800ab350, int32_t g_continuing)
DATA(800ab690, int32_t g_scan_line)
DATA(800ab680, int32_t g_selected_wait)
DATA(800ab7d8, int32_t g_saved_pick[2])
DATA(800ab880, uint16_t g_select_pad[2])
DATA(800bef60, uint8_t g_choose_arena)
DATA(800bef59, uint8_t g_cpu_level)
DATA(800ac29c, uint8_t g_human_count)
DATA(800c3060, uint8_t g_ladder[2][13])
DATA(800c30e8, int32_t g_available[3][14])
DATA(800c3378, int32_t g_choice_count[3])

/* 80054ddc */ void stars_queue(int32_t count);
/* 80054e74 */ void stars_init(void);
/* 80055144 */ void sprite_move(ref face, int32_t x, int32_t y, int32_t w, int32_t h, int32_t z, uint32_t flip);
/* 800551c4 */ ref sprite_icon(int32_t cx, int32_t cy, int32_t x, int32_t y, int32_t w, int32_t h, int32_t depth);
/* 80055344 */ void costume_icon(int32_t side); // side: 0 to 1
/* 8005555c */ void portrait_pick(int32_t side); // side: 0 to 1
/* 800558f8 */ int32_t portrait_load(void);
/* 80055a94 */ void icons_init(void);
/* 80055c58 */ void choices_reset(int32_t side); // side: 0 to 2
/* 80055dd8 */ void name_lines_init(void);
/* 800560c0 */ int32_t choose_random(int32_t side); // side: 0 to 2
/* 80056448 */ void cursor_init(int32_t side); // side: 0 to 1
/* 8005667c */ void banner_set(int32_t index, int32_t line, uint32_t a, uint32_t b); // index: 0 to 9
/* 800566c4 */ void banner_tick(void);
/* 80056764 */ int32_t selection_run(uint32_t flags, ref unused, uint32_t first, uint32_t second);
/* 80057180 */ int32_t pick_leave(int32_t side); // side: 0 to 1
/* 80057568 */ void pick_cancel(int32_t side); // side: 0 to 1
/* 80057814 */ void pick_confirm(int32_t side); // side: 0 to 1
/* 8005797c */ void hold_opponent(void);
/* 80057b00 */ void pick_done(int32_t side); // side: 0 to 1
/* 80057e30 */ void pick_step(int32_t side); // side: 0 to 1
/* 80057f9c */ int32_t pick_input(void);
/* 80058634 */ void icons_tick(void);
/* 80058b54 */ void choice_names(void);
/* 80058f00 */ void demo_choose(void);
/* 80058fe0 */ void ladder_restore(void);
/* 8005ca34 */ void hologram_init(int32_t palette, int32_t x, int32_t side); // side: 0 to 1
/* 8005cf10 */ void hologram_draw(int32_t side, int32_t x, int32_t y, int32_t width, int32_t height, int32_t forward); // side: 0 to 1; height: 1 to 100
/* 8005d67c */ void portrait_reset(int32_t side); // side: 0 to 1
/* 8005d6d8 */ void portrait_tick(int32_t side); // side: 0 to 1
#define CURRENT_HUMAN (g_human == 2)
#endif
