/* OpenTerasKasi, US movie player. The CD controller mixes XA directly.
 * In mono the two inputs feed both outputs, each at 5/8 of the stereo gain. */
#include "movie.h"
#include "archive.h"
#include "display.h"
#include "fighter.h"
#include "geometry.h"
#include "library.h"
#include "music.h"
#include "roster_api.h"
#include "screen.h"
#include "selection.h"
#include "sound.h"
#include "port_names.h"

/* LucasArts scrambled the movies with one of two keys. The top bit of a
 * frame's version says which. The bits below it mean nothing. All frames
 * on the disc have it set. */
CHECK_CAPTURED(movie_unpack, "other bits than a frame's never end")
void movie_unpack(ref frame, ref codes) {
    const uint16_t *head = port_at(frame);
    int newer = head[3] >> 15;
    psyq_dec_dct_vlc_scrambled(head, port_at(codes), newer ? 3 : 2, newer ? 0xe67b : 0xbe67);
}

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

/* The next frame from the disc. If none comes for half a second, 0: that is
 * how the game finds out that a movie is over. */
static ref next_frame(void) {
    for (g_movie_patience = TRIES(0xc0000, 0x18000); g_movie_patience; --g_movie_patience) {
        if (StGetNext(&g_movie_frame, &g_movie_head)) continue;
        g_movie_number = (int16_t)*AT(const uint32_t, g_movie_head + 8);
        return g_movie_frame;
    }
    return 0;
}

/* Start on either pad skips a movie. In the player, so do the buttons for
 * the right thumb, as people try those first. They leave an ending alone:
 * the last blows of the fight should not cost it. */
enum { START = 0x08000800, THUMB = 0x00f000f0 };
static uint32_t skip_with = START;

/* Unpacks a frame while the picture before it is still decoded and shown.
 * A skipped movie goes on for eight frames as its sound fades. */
void movie_run(void) {
    while (!g_movie_ended && g_movie_sound) {
        ref frame = next_frame();
        if (frame) {
            ref codes = g_codes[g_codes_index];
            movie_unpack(frame, codes);
            StFreeRing(frame);
            while (!g_frame_ready) port_wait();
            while (!g_flipped) port_wait();
            g_flipped = g_frame_ready = 0;
            g_visible_index = (g_visible_index + 1) % 3;
            DecDCTin(codes, g_movie_format);
            DecDCTout(g_strips[g_strip_index], g_movie_format * g_movie_height * 4);
            g_codes_index ^= 1;
        }
        if (pad_read(0, ~skip_with, &g_previous_pad) & skip_with) g_movie_skipped = 1;
        if (g_movie_skipped) {
            g_movie_sound = g_movie_sound > 32 ? g_movie_sound - 32 : 0;
            movie_volume(g_movie_sound);
        }
    }
    while (!g_flipped) port_wait();
    if (!g_movie_ended) CdControl(9, 0, 0);
}

static void copy_image(int x, int y, int to_x, int to_y) {
    const struct psyq_rect area = {x, y, 256, 128};
    DrawSync(0);
    MoveImage(&area, to_x, to_y);
    DrawSync(0);
}

/* The three pictures lie below each other from the left edge of video
 * memory, 24 bits a pixel. What else is there has to be loaded again. */
void movie_play(const struct movie *movie) {
#ifndef SPY_REPLAY
    if (!motk_movie_wanted(ADDRESS(movie))) return;
#endif
#ifdef PSYQ_PORT_ONLY
    skip_with = movie < &g_movies[FIRST_ENDING] ? START | THUMB : START;
#endif
    copy_image(512, 384, 768, 0);
    ref file = archive_find(port_at(movie->name));
    if (!file) return;
    g_movie_sound = 256;
    g_top_margin = 0;
    g_movie_format = 3;
    g_movie_width = movie->width;
    g_movie_height = movie->height;
    g_movie_fps = movie->rate;
    g_movie_last = movie->last;
    g_canvas_width = g_screen_layout[movie->layout].w;
    g_canvas_height = g_screen_layout[movie->layout].h;
    g_margin = (g_canvas_width - g_movie_width) / 2;

    critical_enter();
    VSync(0);
    SetDispMask(0);
    g_movie_running = 0;
    ref drawn = DrawSyncCallback(0);
    VSyncCallback(FUNCTION(movie_flip));
    critical_leave();
    g_movie_skipped = 0;
    CdInit();
    const struct psyq_rect pictures = {0, 0, 768, 384};
    ClearImage(&pictures, 0, 0, 0);

    g_ticks = g_last_flip = 0;
    g_movie_number = 0;
    g_strip_index = g_codes_index = 0;
    g_output_index = 1;
    g_visible_index = -1;
    g_frame_ready = g_flipped = 1;
    for (int i = 0; i < 3; ++i) {
        g_frames[i] = (struct picture_rect){0, 128 * i, g_movie_width * g_movie_format / 2, g_movie_height};
        SetDefDispEnv((struct psyq_disp_env *)&g_displays[i], 0, 128 * i, g_canvas_width, 128);
        g_displays[i].screen.y = 56;
        g_displays[i].screen.h = 128;
        g_displays[i].rgb24 = 1;
    }
    g_strip = (struct picture_rect){g_margin / 2 * 3, g_frames[1].y, g_movie_format * 8, g_movie_height};
    for (int i = 0; i < 2; ++i) g_screens[i][109] = 1;

    DecDCToutCallback(0);
    DecDCTinCallback(0);
    DecDCTReset(0);
    DecDCToutCallback(FUNCTION(movie_strip));
    StSetRing(g_frame_data, 50);
    StClearRing();
    StSetStream(1, movie->first, g_movie_last, FUNCTION(count_blank), FUNCTION(movie_finish));
    g_movie_ended = g_blank_counter = 0;
    movie_volume(256);
    CdControlB(21, AT(struct file_entry, file)->position, 0);
    while (!CdRead2(0x1e0))
        while ((int16_t)g_blank_counter <= 0) port_wait();
    g_movie_running = 1;
    movie_run();
    g_movie_running = 0;

    DecDCTReset(0);
    DecDCToutCallback(0);
    StUnSetRing();
    cd_silence();
    music_startup();
    VSync(0);
    SetDispMask(0);
    critical_enter();
    VSyncCallback(0);
    DrawSyncCallback(drawn);
    critical_leave();
    copy_image(768, 0, 512, 384);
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
