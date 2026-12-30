/* OpenTerasKasi, US movie player. The CD controller mixes XA directly.
 * In mono the two inputs feed both outputs, each at 5/8 of the stereo gain. */
#include "movie.h"
#include "sound.h"
#include "library.h"
#include "port_names.h"

void movie_volume(int32_t level) {
    uint32_t gain = ((uint32_t)level * 130) >> 8;
    uint8_t mono = (uint8_t)(gain * 5 >> 3);
    uint8_t mix[4] = {mono, mono, mono, mono};
    if (g_stereo) {
        mix[0] = mix[2] = (uint8_t)gain;
        mix[1] = mix[3] = 0;
    }
    CdMix(mix);
}

CHECK_WITH(movie_flip, "g_movie_running=1", "g_movie_fps=15", "g_visible_index=1", "g_ticks=9", "g_last_flip=6")
void movie_flip(void) {
    if (!g_movie_running) return;
    ++g_ticks;
    if (g_visible_index == -1 || !g_movie_fps || g_ticks - g_last_flip < (uint32_t)(60 / g_movie_fps)) return;
    g_last_flip = g_ticks;
    PutDispEnv(ADDRESS(&g_displays[g_visible_index]));
    SetDispMask(1);
    g_flipped = 1;
}

/* The transfer-complete callback runs once for each vertical strip. */
int32_t movie_strip(void) {
    if ((g_movie_format & 1) && g_stream_interrupt) {
        StCdInterrupt();
        g_stream_interrupt = 0;
    }
    LoadImage(ADDRESS_g_strip, g_strips[g_strip_index]);
    g_strip.x += g_movie_format * 8;
    g_strip_index ^= 1;
    if (g_strip.x < (g_margin + g_movie_width) / 2 * 3)
        return DecDCTout(g_strips[g_strip_index], g_movie_format * g_movie_height * 4);

    g_output_index = (g_output_index + 1) % 3;
    g_strip = (struct picture_rect){g_margin / 2 * 3, g_frames[g_output_index].y, g_movie_format * 8, g_movie_height};
    g_frame_ready = 1;
    return 1;
}

void fade_tone(uint8_t grey) {
    const struct rgb color = {grey, grey, grey};
    for (int i = 0; i < 2; ++i) g_fade[i].first = g_fade[i].second = color;
}

int32_t movie_finish(void) {
    g_movie_ended = 1;
    StSetMask(1, 0, 0);
    movie_volume(0);
    return CdControl(9, 0, 0);
}

uint32_t count_blank(void) { return ++g_blank_counter; }

void fade_area(int32_t x, int32_t y, int32_t width, int32_t height) {
    int half = width / 2;
    for (int i = 0; i < 2; ++i) {
        for (int k = 0; k < 4; ++k) {
            int left = x + (k >= 2 ? half : 0);
            int line = y + (k & 1 ? 0 : height);
            g_fade[i].left[k].x = left;
            g_fade[i].right[k].x = left + half;
            g_fade[i].left[k].y = g_fade[i].right[k].y = line;
        }
    }
}
