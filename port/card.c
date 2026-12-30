/* The on-card record has an unused byte after the options. Preserve it.
 * Each array is a byte copy, including the unaligned block of button maps. */
#include "card.h"
#include "music.h"
#include "sound.h"
#include "port_names.h"

_Static_assert(sizeof(struct save_game) == 170, "US save payload");
_Static_assert(sizeof(struct icon) == 512, "US save header");

void options_defaults(void) {
    const uint8_t defaults[11] = {1, 1, 3, 1, 1, 0, 0, 0, 0, 7, 7};
    memcpy(port_ram(ADDRESS_g_first_option), defaults, sizeof defaults);
}

void options_pack(void) {
    memcpy(g_save.options, port_ram(ADDRESS_g_first_option), sizeof g_save.options);
    memcpy(g_save.scores, g_scores, sizeof g_save.scores);
    memcpy(g_save.records, g_records, sizeof g_save.records);
    memcpy(g_save.buttons, g_buttons, sizeof g_save.buttons);
}

void options_restore(void) {
    memcpy(port_ram(ADDRESS_g_first_option), g_save.options, sizeof g_save.options);
    memcpy(g_scores, g_save.scores, sizeof g_save.scores);
    memcpy(g_records, g_save.records, sizeof g_save.records);
    memcpy(g_buttons, g_save.buttons, sizeof g_save.buttons);
    g_want_auto = g_auto_save;
    music_volume(-1);
    sound_set_mode(UNSET(g_stereo));
}

int32_t card_status(int32_t slot) {
    int32_t result = card_probe(slot);
    if (result == -2) {
        g_card_changed[slot] = 0;
        result = g_card_state[slot];
    } else {
        g_card_state[slot] = result;
        g_card_changed[slot] = 1;
        g_want_auto = g_auto_save = 0;
    }
    g_card_present[slot] = result >= 0;
    return result;
}

int32_t card_find(void) {
    for (int i = 0; i < 2; ++i) {
        int32_t result = card_status(i);
        if (result >= 0) return result == 1 ? i + 2 : i;
    }
    return -1;
}

int32_t card_header_bytes(void) { return sizeof(struct icon); }
int32_t card_sector_bytes(void) { return 128; }

int32_t card_load(int32_t slot) {
    if (!card_exists(g_read_path[slot])) return -2;
    return card_read(g_read_path[slot], ADDRESS_g_save, sizeof g_save) ? -1 : 0;
}

static uint32_t space_needed(void) {
    return (card_header_bytes() + sizeof g_save + card_sector_bytes() + 8191u) & ~8191u;
}

void options_startup(void) {
    g_start_index = 8;
    g_start_player = g_start_round = g_start_mode = 0;
    g_fight_flags = 0;
    g_arena = 4;
    g_no_space = g_slot = g_card_result = 0;
    int32_t slot = card_find();
    if ((unsigned)slot < 2) {
        g_slot = slot;
        if (!card_load(slot)) {
            options_restore();
            return;
        }
        if (card_space(slot) < space_needed()) g_no_space = 1;
    }
    options_defaults();
}

/* The card's browser reads the title in double-byte Shift JIS. The game
 * keeps three contiguous ranges and a separate table for punctuation. */
uint16_t card_letter(uint8_t ch, uint32_t fallback) {
    int punctuation = -1;
    uint32_t group = fallback & 255;
    if (ch >= 32 && ch <= 47) punctuation = ch - 32;
    else if (ch >= '0' && ch <= '9') group = 0;
    else if (ch >= 58 && ch <= 64) punctuation = ch - 42;
    else if (ch >= 'A' && ch <= 'Z') group = 1;
    else if (ch >= 91 && ch <= 96) punctuation = ch - 68;
    else if (ch >= 'a' && ch <= 'z') group = 2;
    else if (ch >= 123 && ch <= 126) punctuation = ch - 94;
    uint16_t value;
    if (punctuation >= 0) {
        value = g_card_punctuation[punctuation];
    } else {
        const uint16_t *range = AT(const uint16_t, ADDRESS_g_card_alphabet + group * 4);
        value = (uint16_t)(range[0] + ch - range[1]);
    }
    return (uint16_t)((value << 8) | (value >> 8));
}

/* The only caller supplies exactly 32 characters. Longer arbitrary menu
 * strings would overflow the card title. Keep this field bounded in C. */
CHECK_ONLY_WITH(card_name, "name=&g_card_title")
void card_name(uint16_t out[32], const char *name) {
    for (int i = 0; i < 32; ++i) {
        out[i] = *name ? card_letter((uint8_t)*name++, 0) : 0;
    }
}

int32_t card_save(int32_t slot) {
    g_icon.type = 19;
    memcpy(g_icon.palette, g_icon_palette, sizeof g_icon.palette);
    memcpy(g_icon.frames, g_icon_frames, sizeof g_icon.frames);
    card_name(g_icon.title, g_card_title);
    if (card_space(slot) < space_needed() && !card_exists(g_write_path[slot])) return -2;
    options_pack();
    return card_write(g_write_path[slot], &g_icon, ADDRESS_g_save, sizeof g_save) ? -1 : 0;
}

void save_if_enabled(void) {
    if (card_status(g_slot) || g_card_changed[g_slot]) {
        g_auto_save = 0;
        return;
    }
    g_card_result = card_save(g_slot) == 0;
    if (!g_card_result) g_auto_save = 0;
}
