/* Two memory card slots. The same eleven options, scores and versus records
 * are used by the original and the enhanced game. */
#ifndef OTK_PORT_CARD_H
#define OTK_PORT_CARD_H
#include "port.h"

struct survival_score {
    uint8_t initials[4], fighter, wins;
    int16_t tenths;
};
struct save_game {
    uint8_t options[11], pad;
    uint8_t scores[80], records[26], versus[52];
};
struct icon {
    uint8_t magic[2], type, blocks;
    uint16_t title[32];
    uint8_t reserved[28], palette[32], frames[384];
};

DATA(8001385c, uint8_t g_icon_palette[32])
DATA(80013888, uint8_t g_icon_frames[384])
DATA(8001bb40, char g_card_title[33])
DATA(8008f968, uint16_t g_records[13])
DATA(8008f984, uint16_t g_versus[13][2])
DATA(8008f9b8, struct survival_score g_scores[10])
DATA(80091534, uint16_t g_card_alphabet[3][2])
DATA(80091540, uint16_t g_card_punctuation[33])
DATA(800ab4ec, char g_device_paths[2][8])
DATA(800ab4fc, char g_card_pattern[2][8])
DATA(800ab50c, int32_t g_slot)          // 0 to 1
DATA(800ab510, ref g_read_path[2])
DATA(800ab518, ref g_write_path[2])
DATA(800ab698, int32_t g_card_events[8])
DATA(800ab708, int32_t g_card_state[2])
DATA(800ab788, int32_t g_picks[2])
DATA(800ab798, int32_t g_card_changed[2])
DATA(800ab7ac, int32_t g_no_space)
DATA(800ab7f0, int32_t g_card_wait)
DATA(800ab7f8, int32_t g_card_result)
DATA(800ab810, int32_t g_card_present[2])
DATA(800ab838, uint8_t g_want_auto)   // 0 to 1
DATA(800ab839, uint8_t g_want_slot)   // 0 to 1
DATA(800abeb0, struct icon g_icon)
DATA(800ac27c, int32_t g_start_player)
DATA(800ac294, int32_t g_start_round)
DATA(800ac299, uint8_t g_arena)
DATA(800ac2f8, struct save_game g_save)
DATA(800bef58, uint8_t g_first_option)
DATA(800bef5f, uint8_t g_auto_save)     // 0 to 1

/* 8005ef28 */ int32_t options_card(void);
/* 8005f03c */ int32_t options_autosave(void);
/* 8005f2a0 */ int32_t options_load(void);
/* 8005f2f4 */ int32_t options_save(void);
/* 80061544 */ int32_t options_format_now(void);
/* 80061630 */ int32_t options_load_now(void);
/* 80061734 */ int32_t options_save_now(void);
/* 800618d4 */ int32_t options_save_auto(void);

/* 80063ac4 */ void drain_files(void);
/* 80063b0c */ void drain_sectors(void);
/* 80063b54 */ int32_t wait_file(void);
/* 80063be4 */ int32_t wait_sector(void);
/* 80063c74 */ int32_t card_probe(int32_t slot);   // slot: 0 to 1
/* 80063fd4 */ int32_t card_format(int32_t slot);   // slot: 0 to 1
/* 8006418c */ int32_t card_slot(ref name);
/* 800641b4 */ int32_t card_header_bytes(void);
/* 800641bc */ int32_t card_sector_bytes(void);
/* 800641c4 */ int32_t card_write(ref name, struct icon *icon, ref data, int32_t bytes);   // bytes: 170 to 170
/* 80064534 */ int32_t card_exists(ref name);
/* 80064570 */ int32_t card_read(ref name, ref data, int32_t bytes);   // bytes: 170 to 170
/* 80064784 */ uint32_t card_space(int32_t slot);  // slot: 0 to 1
/* 800647ec */ uint16_t card_letter(uint8_t ch, uint32_t fallback);   // ch: 32 to 126
/* 8006490c */ void card_name(uint16_t out[32], const char *name);
/* 800649a8 */ void cards_start(void);
/* 80064b18 */ void cards_stop(void);
/* 80064bf8 */ int32_t card_status(int32_t slot);   // slot: 0 to 1
/* 80064cb4 */ int32_t card_find(void);
/* 80064dc8 */ int32_t card_load(int32_t slot);   // slot: 0 to 1
/* 80064e34 */ int32_t card_save(int32_t slot);   // slot: 0 to 1
/* 8006506c */ void save_if_enabled(void);
/* 80065190 */ void options_defaults(void);
/* 800651fc */ void options_restore(void);
/* 80065454 */ void options_pack(void);
/* 80065668 */ void options_startup(void);

#endif
