/* Roster and arena records in SLUS_005.62. Fighters are selected by
 * character (low nibble), outfit and allegiance. Both sides have their
 * own destination and overlay entry, even in a mirror match. */
#ifndef OTK_LOAD_H
#define OTK_LOAD_H
#include "port.h"
#include "psyq.h"

struct bank_cell {
    uint16_t palette[16], x, y;
    uint32_t clut;
    int16_t u, v, width, height;
};
struct team_model {
    char name[16], model[64];
    uint8_t detail[128], actor;
};
struct colour_change {
    uint8_t owner, joint, rgb[3];
};
DATA(8008d4c0, ref g_actor_entry[2][9][2])
DATA(8008d54c, struct team_model g_characters[11])
DATA(8008de48, uint8_t g_character_light[11][4][4])
DATA(8008def8, struct colour_change g_arena_colours[9][24])
DATA(8008e330, uint8_t g_arenas[9][408])
DATA(800ab2cc, ref g_stage_motion)
DATA(800ab2d0, ref g_fighter_motion[2])
DATA(800bef68, ref g_sheet_address[3])

/* 80053140 */ void front_load(void);
/* 80053538 */ void sheet_load(ref source, const struct psyq_rect *place, ref cells);
GONE(8005378c, "Empty return after sprite loading")
/* 8005379c */ void front_space(void);
/* 800537c4 */ void backdrop_setup(ref settings, ref unused1, ref unused2, int32_t wait);
/* 80053810 */ void outfit_path(char name[64], const char *model, uint32_t costume);
/* 800538ac */ void fighter_build(uint32_t choice, ref unused, int32_t side, ref model, ref motion, ref shadow); // side: 0 to 1
/* 80053a5c */ void arena_build(ref settings, int32_t number); // number: 0 to 8
/* 80053b80 */ void fighter_seek(int32_t side, uint32_t choice); // side: 0 to 1
/* 80053c68 */ void fighter_read(int32_t side, uint32_t choice); // side: 0 to 1
/* 80053d7c */ void arena_read(int32_t number); // number: 0 to 8
/* 80053e78 */ void match_load(uint32_t left, uint32_t right, int32_t stage); // stage: 0 to 8
/* 8005f374 */ void screen_copy(void);
#endif
