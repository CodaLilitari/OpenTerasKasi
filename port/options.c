#include "options.h"
#include "display.h"
#include "records.h"
#include "screen.h"
#include "text.h"
#include "texture.h"
#include "music.h"
#include "sound.h"
#include "port_names.h"

enum { SELECT_SOUND = 18, ERROR_SOUND = 19, MENU_BACK = 0x810 };

int32_t options_sound(void) {
    if (!g_menu_player) {
        if (!g_music_enabled) {
            /* music_stop needs the enable bit to send the stop command. */
            g_music_enabled = 1;
            music_stop();
            g_music_enabled = 0;
        } else if (!g_music_on) {
            music_play(g_track);
        }
    }
    music_volume(-1);
    /* The US executable leaves the argument unset after CdMix. Only the
     * menu's actual stereo setting is read by the game mixer. */
    sound_set_mode(UNSET(g_stereo));
    return (g_menu_keys & MENU_BACK) != 0;
}

int32_t options_sound_test(void) {
    sound_play(0, SELECT_SOUND, 0, 0);
    g_test_channel = -1;
    options_page(138, 1);
    if (g_track != 1) music_play(1);
    return 0;
}

int32_t options_stay(void) { return 0; }

int32_t options_more(void) {
    sound_play(0, SELECT_SOUND, 0, 0);
    options_page(107, 1);
    return 0;
}

int32_t test_track(void) {
    if (g_music_enabled) music_play(g_test_music);
    else sound_play(0, ERROR_SOUND, 0, 0);
    return 0;
}

int32_t test_effect(void) {
    if (g_test_channel < 0 || !sound_playing(g_test_channel))
        g_test_channel = sound_play(0, g_test_sound, 0, 0);
    return 0;
}

int32_t options_leave(void) { return 1; }

int32_t options_ask(void) {
    g_choice = 0;
    return options_page(9, 0);
}

_Static_assert(sizeof(struct option_page) == 328, "US menu table");

static void show_row(const struct option_row *row, int y, int active) {
    draw_text(4096, 128, active ? 3 : 2, 1, 246, y, SMALL_TYPE, row->label);
    if (!row->limit || !row->value) return;
    int value = *AT(const int8_t, row->value);
    int ink = active ? 8 : 1;
    if (row->choices) {
        ref text = *AT(const ref, row->choices + 4u * value);
        draw_text(4096, 128, ink, 0, 266, y, SMALL_TYPE, text);
    } else draw_text(4096, 128, ink, 0, 266, y, SMALL_TYPE, 0x800ab4b4u, value);
}

static void adjust_option(const struct option_row *row, int direction) {
    if (!row->limit || !row->value) return;
    int8_t *value = AT(int8_t, row->value);
    int next = *value + direction, sound = 20;
    if (next < 0 || next > row->limit) {
        if (row->limit < 5) next = next < 0 ? row->limit : 0;
        else {
            next = next < 0 ? 0 : row->limit;
            sound = ERROR_SOUND;
        }
    }
    *value = next;
    sound_play(0, sound, 0, 0);
}

int32_t options_page(uint32_t page, int32_t nested) {
    const struct option_page *menu = &g_options[page & 15];
    unsigned which = page >> 4;
    if (which > 16) return 0;
    const struct option_row *message = which ? &menu->row[which - 1] : NULL;
    g_page_time = 1800;
    g_previous_pad = UINT32_MAX;
    g_menu_keys = g_card_wait = 0;
    int cursor = 0, result = 0;
    while (--g_page_time >= 0 && !result) {
        frame_begin();
        if (g_menu_player || g_freeze_menu) g_page_time = 1;
        if (g_page_time > 1790) g_previous_pad = UINT32_MAX;
        uint32_t keys = pad_read(0, 0, &g_previous_pad);
        if (g_menu_player == 1) g_menu_keys = keys & 0xffff;
        else if (g_menu_player == 2) g_menu_keys = keys >> 16;
        else g_menu_keys = keys | (keys >> 16);
        draw_backdrop();
        draw_text(4096, 128, 3, 2, 256, 32, LARGE_TYPE, menu->title);
        if (!menu->rows && message)
            draw_text(4096, 128, 3, 2, 256, 112, SMALL_TYPE, message->label);
        for (int i = 0; i < menu->rows; ++i)
            show_row(&menu->row[i], 80 + i * 16, cursor == i);
        frame_end();
        if (message && message->action) result = CALL(message->action);
        if (!g_menu_keys) continue;
        if (nested) g_page_time = 1794;
        if (!message && (g_menu_keys & (menu->row[cursor].action ? 0x10 : MENU_BACK)))
            result = 1;
        if (!menu->rows) continue;
        if (g_menu_keys & 0x1000) {
            sound_play(0, 20, 0, 0);
            --cursor;
        }
        if (g_menu_keys & 0x4000) {
            sound_play(0, 20, 0, 0);
            ++cursor;
        }
        if (cursor < 0) cursor = menu->rows - 1;
        if (cursor >= menu->rows) cursor = 0;
        const struct option_row *row = &menu->row[cursor];
        if (g_menu_keys & 0x8000) adjust_option(row, -1);
        if ((g_menu_keys & 0x2000) || ((g_menu_keys & 0x40) && !row->action))
            adjust_option(row, 1);
        if ((g_menu_keys & 0x840) && row->action) result = CALL(row->action);
    }
    return result;
}
