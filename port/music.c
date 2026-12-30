/* CD-DA selection, volume and looping from the game's US release.
 * Track boundaries come from the mounted disc, including its pregaps. */
#include "music.h"
#include "sound.h"
#include "library.h"
#include "port_names.h"

enum { PLAY = 3, STOP = 8, PAUSE = 9, SETMODE = 14, REPORT_AUDIO = 5, DATA_READY = 1 };

void cd_silence(void) {
    const uint8_t silent[4] = {0};
    CdMix(silent);
}

void music_startup(void) {
    CdSetDebug(0);
    cd_silence();
    if (CdGetToc(ADDRESS_g_toc)) {
        g_old_data_callback = CdDataCallback(FUNCTION(music_repeat));
        g_music_on = g_music_paused = g_track_report = 0;
    }
}

void music_shutdown(void) {
    cd_silence();
    CdDataCallback(g_old_data_callback);
    CdControlF(STOP, 0);
    g_music_on = 0;
}

void music_volume(int32_t fade) {
    int32_t volume = g_music_levels[g_music_volume];
    if (fade >= 0) volume = (volume * fade) >> 8;
    if (!g_stereo) volume = (volume * 80) >> 7;
    uint8_t gain = (uint8_t)((volume * 11) >> 4);
    uint8_t cross = g_stereo ? 0 : gain;
    const uint8_t mix[4] = {gain, cross, gain, cross};
    CdMix(mix);
}

void music_play(int32_t track) {
    if (g_music_enabled) {
        const struct position *at = &g_toc[track + g_track_offset + 1];
        g_track_begin = CdPosToInt(at[0].msf);
        g_track_end = CdPosToInt(at[1].msf);
        CdIntToPos(g_track_begin, g_toc[0].msf);
        const uint8_t mode = REPORT_AUDIO;
        CdControlB(SETMODE, &mode, 0);
        CdControl(PLAY, ADDRESS_g_toc, 0);
    }
    g_track = track;
    g_music_on = 1;
    music_volume(-1);
    g_music_paused = g_track_report = 0;
}

void music_stop(void) {
    if (g_music_enabled) {
        CdControlF(PAUSE, 0);
        cd_silence();
    }
    g_music_on = g_track_report = 0;
}

void music_pause(void) {
    if (g_music_enabled) CdControlF(PAUSE, 0);
    g_music_paused = 1;
    g_music_on = g_track_report = 0;
}

void music_resume(void) {
    if (g_music_paused && g_music_enabled) CdControlF(PLAY, 0);
    g_music_paused = 0;
    g_music_on = 1;
}

/* The drive alternates absolute reports with track-relative ones. Only
 * absolute reports can be compared with the start of the following track. */
int32_t music_repeat(uint8_t event, const uint8_t report[8]) {
    if (!g_music_on) return 0;
    if (event != DATA_READY) return bios_print(ADDRESS_g_repeat_error, CdIntstr(event));
    if (report[4] & 0x80) return 0x80;
    g_track_report = 1;
    const uint8_t absolute[3] = {report[3], report[4], report[5]};
    if (CdPosToInt(absolute) < g_track_end) return 1;
    int32_t result = CdControl(PLAY, ADDRESS_g_toc, 0);
    g_track_report = 0;
    return result;
}
