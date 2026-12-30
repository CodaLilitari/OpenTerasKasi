/* The US image retains controls for inspecting move data. The shipped
 * menu does not call them. These edit in-memory records, never a disc. */
#ifndef OTK_EDITOR_H
#define OTK_EDITOR_H
#include "arena.h"
#include "fighter.h"

DATA(800193e8, int32_t g_edit_origin[4])
DATA(8008362c, char g_edit_marks[4][64])
DATA(800839c0, uint32_t g_edit_masks[6])
DATA(80083a14, struct particle_spec g_edit_default)
DATA(80083a4c, struct particle_spec g_edit_copy)
DATA(80083a84, struct particle_spec g_edit_particles[16])
DATA(80083e04, int32_t g_edit_stances[2])
DATA(800aaf98, int32_t g_first_active)
DATA(800aaf9c, int32_t g_last_active)
DATA(800ab0a4, int32_t g_edit_blink)
DATA(800ab0c0, int32_t g_edit_window)
DATA(800ab0c4, int32_t g_edit_combat)
DATA(800ab0c8, int32_t g_edit_flag)
DATA(800ab0cc, int32_t g_edit_motion)
DATA(800ab0d0, int32_t g_edit_particle)
DATA(800ab0d4, int32_t g_edit_parameter)
DATA(800ab0d8, int32_t g_edit_bank)
DATA(800ab0e0, uint32_t g_edit_pad)
DATA(800ab0e4, int32_t g_edit_move)
DATA(800ab0e8, int32_t g_edit_page)
DATA(800ab0ec, int32_t g_edit_stance)
DATA(800ab0f4, int32_t g_edit_toggle)
DATA(800ab550, int32_t g_edit_elapsed)
DATA(800ab554, int32_t g_surveyed_move)
DATA(800ab558, int32_t g_window_cursor)
DATA(800ab55c, int32_t g_combat_cursor)
DATA(800ab560, int32_t g_flag_cursor)
DATA(800ab564, int32_t g_motion_cursor)
DATA(800ab568, int32_t g_particle_cursor)

GONE(80030750, "Bar widths computed and counted down without drawing or returning a value")
GONE(80030850, "Two empty passes over the rows")
GONE(8003089c, "An empty editor page")
GONE(800308ac, "An empty editor page")
/* 800308b4 */ void edit_trim(uint32_t keys, ref item, int32_t id);
/* 80030940 */ int32_t edit_survey(uint32_t keys, ref item, int32_t id);
/* 80030c50 */ void edit_window(uint32_t keys, ref item, int32_t id);
/* 800310f0 */ void edit_combat(uint32_t keys, ref item, int32_t id);
/* 800316dc */ void edit_flag(uint32_t keys, ref item, int32_t id);
/* 80031848 */ void edit_motion(uint32_t keys, ref item, int32_t id);
/* 8003213c */ void edit_particles(uint32_t keys);
/* 80033538 */ void move_editor(ref unused, ref item);
#endif
