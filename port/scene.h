/* Camera and effect state used when a round is restarted. */
#ifndef OTK_PORT_SCENE_H
#define OTK_PORT_SCENE_H
#include "port.h"
#include "storage.h"

struct camera {
    union {
        SIZE(0x50)
        uint32_t flags;
        FIELD(0x04, int32_t eye[3])
        FIELD(0x14, int32_t offset[3])
        FIELD(0x24, int16_t focus[3])
        FIELD(0x2c, int32_t goal[3])
        FIELD(0x3c, int16_t target[3])
        FIELD(0x44, uint32_t screen)
        FIELD(0x48, uint32_t deadline)
        FIELD(0x4c, int32_t next)
    };
};
struct quad {
    union {
        ref next;
        FIELD(0x04, uint8_t packet[2][40])
        FIELD(0x12, uint16_t clut0)
        FIELD(0x1a, uint16_t page0)
        FIELD(0x3a, uint16_t clut1)
        FIELD(0x42, uint16_t page1)
        FIELD(0x74, int16_t center[3])
        FIELD(0x54, int16_t corner[4][4])
        FIELD(0x7c, uint8_t uv[4][2])
        FIELD(0x84, int16_t colour[3])
        FIELD(0x8e, int16_t width)
        FIELD(0x90, int16_t height)
        FIELD(0x92, int16_t index)
        FIELD(0x94, uint32_t flags)
    };
};
struct effect {
    union {
        FIELD(0x04, ref face)
        FIELD(0x08, int32_t at[3])
        FIELD(0x18, int16_t angles[3])
        FIELD(0x20, int16_t drag[3])
        FIELD(0x28, int16_t spin[3])
        FIELD(0x30, int16_t step[3])
        FIELD(0x38, ref mapping)
        FIELD(0x3c, int16_t w)
        FIELD(0x3e, int16_t h)
        FIELD(0x40, int16_t kind)
        FIELD(0x42, int16_t end)
        FIELD(0x44, int32_t frame)
        FIELD(0x48, int32_t speed)
        FIELD(0x54, ref texture)
        FIELD(0x58, int16_t first)
        FIELD(0x5a, int16_t last)
        FIELD(0x5c, int16_t loops)
        FIELD(0x60, int32_t phase)
        FIELD(0x64, int32_t rate)
        FIELD(0x68, uint32_t mode)
        FIELD(0xa8, uint32_t layers)
        FIELD(0xac, ref tick)
        FIELD(0xb0, int16_t strength)
        FIELD(0xb2, int16_t delay)
        FIELD(0xb4, ref source)
        FIELD(0xb8, uint32_t flags)
        FIELD(0xc0, int32_t scale)
        FIELD(0xc4, int32_t growth)
        FIELD(0xc8, int32_t acceleration)
        FIELD(0xcc, int32_t scale_limit)
        FIELD(0xd0, int16_t shade)
        FIELD(0xd2, int16_t fade)
        FIELD(0xd4, int16_t change)
        FIELD(0xd6, int16_t shade_limit)
        FIELD(0xd8, int16_t life)
    };
};
DATA(8001880c, int32_t g_initial_origin[4])
DATA(80076160, ref g_camera)
DATA(80076164, int32_t g_view)
DATA(8007624c, uint8_t g_tracks[3][84])
DATA(80076348, int32_t g_keys[60][3])
DATA(800aae04, uint32_t g_clock)
DATA(800aae94, ref g_focus_marker)
DATA(800aae98, ref g_spot)
DATA(800aae9c, int16_t g_shake[5])
DATA(800aaeb4, int32_t g_track_state[5])
DATA(800aaf28, uint8_t g_fighter_default[7])
DATA(800aaf30, int16_t g_initial_turn[4])
DATA(800ab194, int32_t g_obscured)
DATA(800ab884, int32_t g_round_state)
DATA(800beff8, struct camera g_cameras[9])
DATA(800c2ff0, ref g_scene_layers[28])

/* 80022768 */ void effect_marker(void);
/* 800227d0 */ void effect_spot(const int16_t xyz[3], const int16_t colour[3]);
/* 800228d8 */ void effect_spot_hide(void);
GONE(80022900, "Only adjusts and restores the caller stack")
/* 8002294c */ void camera_select(int32_t view, uint32_t flags); // view: 0 to 8
/* 80022988 */ int32_t camera_view(void);
/* 80022998 */ uint32_t camera_flags(void);
/* 80022ad4 */ void camera_shake(int32_t x, int32_t y, int32_t time, int32_t amount);
/* 80023b30 */ void camera_wait(int32_t view, int32_t next, int32_t frames); // view: 0 to 8
/* 80023b64 */ void camera_side(int32_t view); // view: 0 to 8
/* 80023c4c */ void camera_get(int32_t view, int32_t eye[3], int16_t focus[3]); // view: 0 to 8
/* 80023cac */ void camera_set(int32_t view, const int32_t eye[3], const int16_t focus[3]); // view: 0 to 8
/* 80023d08 */ void camera_hold(int32_t view); // view: 0 to 8
/* 80023d40 */ void camera_release(int32_t view); // view: 0 to 8
/* 80023d78 */ void camera_home(int32_t view, const int32_t eye[3], const int16_t focus[3]); // view: 0 to 8
/* 80023df0 */ void camera_offset(int32_t view, const int32_t eye[3], const int16_t focus[3]); // view: 0 to 8
/* 80023e38 */ void camera_copy(int32_t view); // view: 0 to 8
/* 80023ee0 */ void camera_goal(int32_t view, const int32_t eye[3], const int16_t focus[3]); // view: 0 to 8
/* 80023f3c */ void camera_get_goal(int32_t view, int32_t eye[3], int16_t focus[3]); // view: 0 to 8
GONE(80024cbc, "Empty return before the camera update")
/* 80025374 */ void scene_track_tick(void);
/* 8002538c */ void scene_tracks_reset(void);

/* 800377b4 */ void effect_at(ref effect, int32_t x, int32_t y, int32_t z);
/* 800377c4 */ void effect_colour(ref effect, const uint8_t rgb[3]);
/* 800377ec */ void effect_hide(ref effect);
/* 80037814 */ void effect_show(ref effect);
/* 8003783c */ void quad_hide(ref face);
/* 8003785c */ void quad_show(ref face);
/* 8003787c */ void effect_line(ref effect, const int32_t start[3], const int32_t end[3]);
/* 800378c8 */ void effect_center(ref effect, int32_t x, int32_t y, int32_t z);
/* 8003b430 */ ref effect_make(ref reuse, int32_t type, ref source); // type: 0 to 45
/* 8003bcc0 */ void effect_uv(ref mapping, ref face);
/* 8003bdb8 */ void effect_queue(ref sequence);
DATA(800ab580, struct chain g_effect_queue)
/* 8003944c */ void effect_tick(ref effect);
/* 80037288 */ void quad_shade(ref face);
/* 800372c4 */ void effect_blend(ref effect, int32_t mode);
/* 80037300 */ void quad_blend(ref face, int32_t mode);
/* 80037338 */ ref effect_sheet(int32_t index);
/* 8003735c */ void quad_discard(ref face);
/* 8003737c */ void effect_discard(ref effect);
/* 800373bc */ ref quad_take(void);
/* 800374b4 */ ref effect_take(uint32_t flags);
/* 800376a0 */ void quad_size(ref face, int32_t w, int32_t h);
/* 800376ac */ void quad_place(ref face, int32_t x, int32_t y, int32_t z);
/* 800376f0 */ void effect_scale(ref effect);
DATA(80087f2c, uint8_t g_effect_sheet[3][28][48])
DATA(8008942c, uint8_t g_effect_map[1])
DATA(800ab140, int32_t g_quad_slot)       // 0 to 1
DATA(800ab144, int32_t g_effect_slot)     // 0 to 1
DATA(800ab570, struct chain g_free_quads)
DATA(800ab578, struct chain g_free_effects)
DATA(800ab808, uint16_t g_effect_pages[3])
DATA(800abb10, struct chain g_quad_lists[2])
DATA(800abb20, struct chain g_effect_lists[2])
/* 8003d928 */ void scene_visibility(int32_t hidden);

DATA(800aaea6, int16_t g_zoom_phase)
DATA(800aaea8, int16_t g_zoom_wait)
DATA(800aaeaa, int16_t g_zoom_speed[2])
DATA(800aaeae, int16_t g_zoom_side)
DATA(800ab540, int32_t g_battle_side)
DATA(800ab9b8, int32_t g_zoom_path[3][4])
DATA(800ab9e8, int32_t g_zoom_target[3])
/* 80022120 */ void project_point(const int16_t point[3], uint32_t *xy);
/* 80022910 */ void camera_project(int32_t view); // view: 0 to 8
/* 800229b0 */ void camera_transform(ref camera, int16_t *pose);
/* 80022b00 */ int32_t camera_frame(const int32_t a[3], const int32_t b[3]);
/* 800236c4 */ void camera_close(int32_t view, const int32_t a[3], const int32_t b[3]); // view: 1 to 2
/* 800238b0 */ void camera_throw(int32_t view); // view: 0 to 8
/* 80023a20 */ void camera_return(int32_t view); // view: 0 to 8
/* 80023f9c */ void camera_ease(ref camera);
/* 80024104 */ void camera_follow(void);
/* 8003ddd4 */ void camera_vector(const int32_t eye[3], int32_t out[3]);
/* 80048e20 */ void camera_setup(void);
#endif
