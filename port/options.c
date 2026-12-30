#include "options.h"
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
