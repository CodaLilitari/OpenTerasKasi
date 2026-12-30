#include "timers.h"
#include "geometry.h"
#include "library.h"
#include "movie.h"
#include "port_names.h"

static const uint32_t CLOCK_LINES = 0xf2000001u, CLOCK_TICKS = 0xf2000002u;

void timer_sample(void) {
    uint32_t count = GetRCnt(CLOCK_LINES);
    if ((unsigned)g_timer_samples < 20) {
        g_intervals[g_timer_samples++] = count - g_intervals[0];
        g_intervals[0] = count;
    }
}

void timer_start(void) {
    critical_enter();
    SetRCnt(CLOCK_TICKS, 65535, 8192);
    StartRCnt(CLOCK_TICKS);
    StartRCnt(CLOCK_LINES);
    uint32_t frame = (uint32_t)VSync(-1);
    bios_seed((frame << (frame & 7)) ^ (frame * frame));
    critical_leave();
    g_timing_mode = 0;
}

void round_clock(int32_t setting) {
    g_round_time = g_round_times[setting];
}

int32_t round_centiseconds(void) {
    if (g_round_time < 0) return -1;
    return (int32_t)((uint32_t)g_round_time * 100) / (30 * 512);
}

int32_t round_tick(void) {
    if (g_round_time <= 0) return 0;
    g_round_time -= 512;
    if (g_round_time > 0) return 0;
    g_round_time = 0;
    return 1;
}

void timer_flip(void) { movie_flip(); }

/* Deliberately advance the generator even when the caller offers no choices.
 * Clamping a rare high draw changes the game and the following decision. */
int32_t draw_int(int32_t limit) {
    int value = bios_rand() + 1;
    if (limit <= 0) return 0;
    return limit > 32767 ? -1 : value / (32767 / limit);
}

int32_t draw_fixed(int32_t limit) {
    int high = draw_int(limit);
    int low = (bios_rand() + 1) / 7;
    return (high - 1) * 4096 + low;
}
