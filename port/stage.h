/* A stage consists of one or more backdrop layers and a perspective
 * view shared by the actor list, lighting and particles. */
#ifndef OTK_STAGE_H
#define OTK_STAGE_H
#include "panorama.h"
#include "model.h"

struct sky_layer {
    uint16_t scroll, width, height, mode, page, pad;
    struct backdrop image;
};
struct view_pose {
    int16_t turn[4], offset[4];
    uint8_t pad[16];
    struct psyq_matrix transform;
};

DATA(800185ec, int32_t g_default_eyes[2][4])
DATA(800aae88, int16_t g_default_focus[4])
DATA(80076110, struct view_pose g_scene_view)
DATA(80076168, int16_t g_sky_count)
DATA(80076190, struct sky_layer g_sky_layers[3])
DATA(8007620c, struct psyq_vector g_screen_scale)
DATA(800aae6c, ref g_stage_settings)
DATA(800aae80, uint8_t g_draw_hud)
DATA(800aae82, uint8_t g_draw_sky)
DATA(800ab7cc, uint8_t g_sky_red)
DATA(800ab7c8, uint8_t g_sky_green)
DATA(800ab7bc, uint8_t g_sky_blue)
DATA(800bac98, struct tile_info g_sky_tiles[1024])

/* 80021978 */ ref actor_load(ref file, ref buffer, int32_t loaded, int32_t slot); // slot: 0 to 4
/* 80021a40 */ void actors_init(void);
/* 80021aa8 */ ref actor_reserve(int32_t slot); // slot: -1 to 30
/* 80021b54 */ void scene_reset(void);
/* 80021ce8 */ void scene_frame(void);
/* 80021e78 */ void scene_sky(void);
/* 80021ef0 */ void actors_link(void);
/* 80021f7c */ void scene_transform(struct view_pose *view);
/* 80021fe0 */ void world_point(const struct psyq_vector *point, struct psyq_vector *out);
/* 8002208c */ void screen_point(const struct psyq_vector *point, struct psyq_vector *out);
/* 8002239c */ ref actor_read(ref data, int32_t slot); // slot: -1 to 30
/* 800224cc */ void stage_setup(ref settings, ref file, int32_t loaded, int32_t wait);
/* 8002913c */ void sky_rotate(ref layer, const int32_t eye[2]);
/* 800292d4 */ void sky_strip(ref layer);
/* 800292f4 */ void sky_fade(ref layer);
GONE(80029314, "Only calculates two local rectangles and returns")
/* 80029394 */ void sky_read(ref layer, ref data);
/* 80029588 */ void sky_repeat(ref layer, ref data);
/* 800296ec */ void sky_gradient(ref settings, ref layer);
/* 800297e8 */ ref player_reserve(int32_t slot); // slot: -1 to 1
/* 80046a20 */ void faces_reset(void);

/* Called once per frame, in this order. */
/* 80038da0 */ void effects_tick(void);
/* 80038b0c */ int32_t quads_tick(void);
/* 8003d8bc */ void hit_screen(void);
/* 8005a8b4 */ void fight_text(void);
/* 8003d6b0 */ void fight_meters(void);
/* 8003bf9c */ ref flush_effects(void);
#endif
