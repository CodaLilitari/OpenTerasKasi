#include "scene.h"
#include "body.h"
#include "fighter.h"
#include "port_names.h"

void camera_select(int32_t view, uint32_t flags) {
    g_view = view;
    g_camera = ADDRESS(&g_cameras[view]);
    g_cameras[view].flags = flags;
}
int32_t camera_view(void) { return g_view; }
uint32_t camera_flags(void) { return *(const uint32_t *)port_ram(g_camera); }
void camera_shake(int32_t x, int32_t y, int32_t time, int32_t amount) {
    if (!time) g_shake[0] = 0;
    else {
        g_shake[1] = (int16_t)time;
        g_shake[2] = (int16_t)amount;
        g_shake[3] = (int16_t)x;
        g_shake[4] = (int16_t)y;
    }
}

void camera_wait(int32_t view, int32_t next, int32_t frames) {
    g_cameras[view].next = next;
    g_cameras[view].deadline = g_clock + (uint32_t)frames * 512;
}

static void copy_view(int32_t eye[3], int16_t focus[3], const int32_t pos[3], const int16_t angles[3]) {
    for (int i = 0; i < 3; ++i) eye[i] = pos[i];
    for (int i = 0; i < 3; ++i) focus[i] = angles[i];
}

void camera_get(int32_t view, int32_t eye[3], int16_t focus[3]) {
    struct camera *c = &g_cameras[view];
    copy_view(eye, focus, c->eye, c->focus);
}
void camera_set(int32_t view, const int32_t eye[3], const int16_t focus[3]) {
    struct camera *c = &g_cameras[view];
    copy_view(c->eye, c->focus, eye, focus);
}
void camera_hold(int32_t view) { g_cameras[view].flags |= 0x400; }
void camera_release(int32_t view) { g_cameras[view].flags &= ~0x400u; }

void camera_home(int32_t view, const int32_t eye[3], const int16_t focus[3]) {
    struct camera *c = &g_cameras[view];
    for (int i = 0; i < 3; ++i) c->eye[i] = c->goal[i] = eye[i];
    for (int i = 0; i < 3; ++i) c->focus[i] = c->target[i] = focus[i];
}

void camera_offset(int32_t view, const int32_t eye[3], const int16_t focus[3]) {
    struct camera *c = &g_cameras[view];
    c->offset[0] = (int32_t)((uint32_t)eye[0] - focus[0]);
    c->offset[1] = -368;
    c->offset[2] = (int32_t)((uint32_t)eye[2] - focus[2]);
}

void camera_goal(int32_t view, const int32_t eye[3], const int16_t focus[3]) {
    struct camera *c = &g_cameras[view];
    copy_view(c->goal, c->target, eye, focus);
}

void camera_get_goal(int32_t view, int32_t eye[3], int16_t focus[3]) {
    struct camera *c = &g_cameras[view];
    copy_view(eye, focus, c->goal, c->target);
}

void camera_copy(int32_t view) {
    int32_t eye[3];
    int16_t focus[3];
    camera_get_goal(0, eye, focus);
    camera_home(view, eye, focus);
}

void camera_side(int32_t view) {
    int32_t eye[3];
    int16_t focus[3];
    camera_get(0, eye, focus);
    int upper = g_facing == 1 ? 2 : 1;
    eye[1] = (int32_t)((uint32_t)eye[1] + (view == upper ? 2048 : -2048));
    eye[2] = 12096;
    focus[0] = focus[2] = 0;
    focus[1] = 336;
    if (g_cameras[view].flags & 0x100) camera_goal(view, eye, focus);
    else camera_home(view, eye, focus);
}

void scene_track_tick(void) { ++g_track_state[3]; }

void scene_tracks_reset(void) {
    for (int i = 0; i < 3; ++i) memset(g_tracks[i], 0xff, 8);
    memset(g_keys, 0xff, sizeof g_keys);
    memset(g_track_state, 0, sizeof g_track_state);
    match_clear(16);
}
