/* The game's STR player. A ring of 50 sectors from the disc, two buffers of
 * codes for the decoder, two strips from it and three pictures in video
 * memory. A strip is 16 pixels at 24 bits per pixel. */
#ifndef OTK_PORT_MOVIE_H
#define OTK_PORT_MOVIE_H
#include "port.h"

struct picture_rect { int16_t x, y, w, h; };
struct display_area {
    struct picture_rect shown;
    struct picture_rect screen;
    uint8_t interlaced, rgb24, pad[2];
};
struct rgb { uint8_t red, green, blue; };
struct fade_vertex { int16_t x, y; uint32_t uv; };
struct fade_polygons {
    union {
        SIZE(80)
        FIELD(4, struct rgb first)
        FIELD(8, struct fade_vertex left[4])
        FIELD(44, struct rgb second)
        FIELD(48, struct fade_vertex right[4])
    };
};
struct movie {
    ref name;                   /* a file of the archive's directory */
    int16_t width, height, layout;
    uint16_t rate;              /* pictures a second */
    uint16_t last;              /* the frame that ends it */
    int16_t first;
};
enum { MOVIE_LOGO, MOVIE_INTRO, FIRST_ENDING, MOVIES = 11 };   /* g_ending has the one of each fighter */

DATA(8008ba84, struct movie g_movies[11])
DATA(800ab5c8, uint32_t g_movie_patience)
DATA(800ab5cc, ref g_movie_head)
DATA(800ab5d0, ref g_movie_frame)
DATA(800ab5e0, int32_t g_movie_width)
DATA(800ab5e4, int32_t g_movie_height)
DATA(800ab5ec, int32_t g_movie_format)
DATA(800ab608, int32_t g_margin)
DATA(800ab610, struct picture_rect g_strip)
DATA(800ab620, ref g_codes[2])
DATA(800ab628, ref g_strips[2])
DATA(800ab630, uint32_t g_ticks)
DATA(800ab634, uint32_t g_last_flip)
DATA(800ab638, int16_t g_codes_index)         // 0 to 1
DATA(800ab63c, int16_t g_output_index)        // 0 to 2
DATA(800ab640, int16_t g_visible_index)       // -1 to 2
DATA(800ab644, int16_t g_strip_index)         // 0 to 1
DATA(800ab648, int16_t g_movie_last)
DATA(800ab64c, int16_t g_movie_fps)           // 1 to 60
DATA(800ab650, int16_t g_movie_sound)         // 0 to 256
DATA(800ab654, int16_t g_movie_number)
DATA(800ab658, uint16_t g_movie_skipped)      // 0 to 1
DATA(800ab65c, uint16_t g_movie_ended)
DATA(800ab660, uint16_t g_blank_counter)
DATA(800ab664, uint16_t g_frame_ready)
DATA(800ab668, uint16_t g_flipped)
DATA(800ab66c, uint16_t g_movie_running)
DATA(800abda8, struct display_area g_displays[3])
DATA(800abde4, struct picture_rect g_frames[3])
DATA(800baae0, int32_t g_stream_interrupt)
DATA(800becb0, struct fade_polygons g_fade[2])

/* 80010034 */ void movie_unpack(ref frame, ref codes);
/* 80042334 */ void movie_volume(int32_t level);   // level: 0 to 256
/* 80063460 */ void fade_area(int32_t x, int32_t y, int32_t width, int32_t height);
/* 8005128c */ void movie_flip(void);
/* 80051340 */ int32_t movie_strip(void);
/* 800514b8 */ void movie_run(void);
/* 800516f8 */ void movie_play(const struct movie *movie);
/* 80051b94 */ void fade_tone(uint8_t grey);
/* 80051bf0 */ int32_t movie_finish(void);
/* 80051c38 */ uint32_t count_blank(void);

GONE(80010000, "Limits how much of a frame movie_unpack does at once. The game only asks for whole frames")
GONE(800105bc, "The level of a block, a part of movie_unpack")
GONE(80051c54, "Unused empty return after the movie callbacks")
#endif
