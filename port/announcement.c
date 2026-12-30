#include "announcement.h"
#include "stage.h"
#include "text.h"
#include "texture.h"
#include "timers.h"
#include "reactions.h"
#include "sound.h"
#include "roster_api.h"
#include "port_names.h"

/* Text remains in the user's executable, including the single glyph for
 * an unlimited clock. Use the addresses as well for name substitution. */
static void title_at(int y, ref message) {
    draw_text(4096, 128, 2, 2, 256, y, LARGE_TYPE, message);
}

static void speak(int word) {
    g_speech_channel = sound_play(0, word, 0, 0);
}

static int said(void) {
    if (g_speech_channel < 0 || sound_playing(g_speech_channel)) return 0;
    g_speech_channel = -1;
    return 1;
}

static void number_or_final(void) {
    if (g_round_goal < 2) {
        title_at(140, 0x800ab360);
        if (g_banner_time == 30) speak(37);
        return;
    }
    int last = g_round_goal == g_contenders[0].rounds + 1 && g_round_goal == g_contenders[1].rounds + 1;
    if (last) title_at(140, 0x8001a8a8);
    else draw_text(4096, 128, 2, 2, 256, 140, LARGE_TYPE, 0x8001a8b4, (uint8_t)g_match_result + 1);
    if (g_banner_time == 30) speak(last ? 50 : 26);
    else if (said() && !last) sound_play(0, (uint8_t)g_match_result + 28, 0, 0);
}

static void winner_name(int side) {
    unsigned code = *current_pick(side);
    if (code >= 64 || g_code_order[code] >= 14) return;
    if (g_banner_time == 30) speak(g_speaker_code[code] + 52);
    else if (said()) sound_play(0, 49, 0, 0);
    title_at(120, g_pick_names[g_code_order[code]]);
    title_at(160, 0x800ab388);
}

static void count_down(void) {
    if (g_banner_time == 30) {
        speak(43);
        g_countdown = 351;
        g_last_number = 10;
    }
    title_at(140, 0x8001a89c);
    int digit = g_countdown >> 5;
    draw_text(4096, 128, 2, 2, 256, 170, LARGE_TYPE, 0x800ab354, digit);
    if (g_last_number != digit) {
        g_last_number = digit;
        sound_play(0, digit + 27, 0, 0);
    }
}

void fight_message(void) {
#ifndef SPY_REPLAY
    motk_bout_message(1);
#endif
    int first = g_banner_time == 30;
    switch (g_announcements & 127) {
    case 1: title_at(140, 0x8001a8c0); break; /* double KO */
    case 2: number_or_final(); break;
    case 3: if (first) speak(46); title_at(140, 0x800ab368); break; /* ring out */
    case 4: if (first) speak(47); title_at(140, 0x8001a8cc); break; /* KO */
    case 5: if (first) speak(44); title_at(140, 0x800ab378); break; /* time */
    case 6:
        if (first) sound_play(0, 41, 0, 0);
        title_at(140, 0x800ab380);
        break;
    case 7: case 8: winner_name((g_announcements & 127) - 7); break;
    case 9: case 10: {
        int won = (g_announcements & 127) == 9;
        if (first) sound_play(0, won ? 39 : 40, 0, 0);
        title_at(140, won ? 0x800ab390 : 0x8001a8d8);
        break;
    }
    case 11: if (first) speak(38); title_at(140, 0x800ab358); break;
    case 12: count_down(); break;
    case 13: title_at(140, 0x8001a8e4); break;
    case 15:
        if (first) {
            speak(42);
            g_banner_time = 18;
        }
        break;
    case 16: if (first) speak(51); title_at(140, 0x800ab370); break;
    }
#ifndef SPY_REPLAY
    motk_bout_message(0);
#endif
}

static void clock_face(void) {
    int ticks = round_centiseconds();
    if (ticks == -1) {
        draw_text(8192, 128, 3, 2, 256, 20, SMALL_TYPE, 0x800ab398);
        return;
    }
    g_column_width = 30;
    draw_text(2048, 128, 3, 5, 260, 20, LARGE_TYPE, 0x800ab354, ticks / 100);
    draw_text(4096, 128, 3, 1, 278, 20, SMALL_TYPE, 0x800ab354, ticks % 10);
    draw_text(4096, 128, 3, 1, 270, 20, SMALL_TYPE, 0x800ab354, (ticks % 100) / 10);
    g_column_width = 10;
}

static void advance_message(void) {
    if (g_fight_flags & 0x10000) return;
    if (g_announcements && !(g_fight_flags & 0x800)) {
        fight_message();
        g_fight_flags |= 0x100;
    } else g_fight_flags &= ~0x100u;
    if (!g_banner_time) return;
    if (g_countdown) {
        ref controller = fighter_controller(CURRENT_HUMAN);
        g_banner_time = 16;
        if (controller && (AT(uint32_t, controller)[6] & 0xf6ff)) {
            sound_play(0, 20, 0, 0);
            g_countdown = (g_countdown & 0x7fe0) - 1;
            if (g_countdown < 0) g_countdown = 0;
            g_last_number = g_countdown >> 5;
        } else --g_countdown;
    } else if (!--g_banner_time) {
        if (g_announcements & 0x80) {
            g_announcements &= ~255u;
            g_banner_time = 15;
            g_fight_flags |= 0x10000;
        } else {
            g_announcements >>= 8;
            if (g_announcements) g_banner_time = 30;
            else if (g_fight_flags & 0x80) g_break_round = 1;
        }
    }
}

void fight_text(void) {
#ifndef SPY_REPLAY
    motk_fight_ui(1);
#endif
    if (g_last_banner != g_announcements) g_banner_time = 30;
    int demo = g_match_mode == 7;
    if (!demo) {
        draw_text(4096, 128, 3, 0, 16, 38, SMALL_TYPE, g_hud_names[0]);
        draw_text(4096, 128, 3, 1, 496, 38, SMALL_TYPE, g_hud_names[1]);
    }
    if ((demo || (!g_match_mode && g_human_count == 1 && !(g_fight_flags & 0x80))) && g_pulse_step >= 0) {
        int y = demo ? 28 : 10;
        if (demo || g_human == 1) draw_text(4096, 128, 3, 1, 488, y, SMALL_TYPE, 0x8001a8f0);
        if (demo || g_human == 2) draw_text(4096, 128, 3, 0, 24, y, SMALL_TYPE, 0x8001a8f0);
    }
    if (demo) g_fight_flags &= ~0x100u;
    else {
        if (g_match_mode != 4) clock_face();
        draw_text(4096, 96, 5, 9, 216, 35, SMALL_TYPE, ADDRESS_g_contenders + 4);
        draw_text(4096, 96, 5, 0, 296, 35, SMALL_TYPE, ADDRESS_g_contenders + 28);
        advance_message();
    }
    g_last_banner = g_announcements;
#ifndef SPY_REPLAY
    motk_fight_ui(0);
#endif
}
