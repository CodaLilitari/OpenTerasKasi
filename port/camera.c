/* Framing and camera moves during a fight. Angles make one turn in 4096
 * units. The scripted zoom uses thousandths of a turn segment instead. */
#include "scene.h"
#include "body.h"
#include "fighter.h"
#include "geometry.h"
#include "joints.h"
#include "library.h"
#include "position.h"
#include "port_names.h"

void project_point(const int16_t point[3], uint32_t *xy) {
    int32_t depth, flags;
    RotTransPers(point, xy, &depth, &flags);
}

void camera_project(int32_t view) {
    struct camera *c = &g_cameras[view];
    project_point(c->focus, &c->screen);
}

static int wrap(int angle) {
    return angle < -2048 ? angle + 4096 : angle > 2048 ? angle - 4096 : angle;
}

void camera_ease(ref camera) {
    struct camera *c = AT(struct camera, camera);
    if (c->flags & 0x400) {
        c->flags &= ~0x400u;
        return;
    }
    for (int i = 0; i < 2; ++i)
        c->eye[i] = (c->eye[i] + (wrap(c->goal[i] - c->eye[i]) >> 3)) & 4095;
    int distance = c->goal[2] - c->eye[2];
    c->eye[2] += distance >> (distance > 0 ? 1 : 4);
    for (int i = 0; i < 3; ++i) {
        c->focus[i] += (c->target[i] - c->focus[i]) >> 2;
        c->focus[i] += c->focus[i] & 1;
    }
}

void camera_vector(const int32_t eye[3], int32_t out[3]) {
    int x = rcos(eye[1]);
    out[0] = ((x * rcos(eye[0])) >> 12) * eye[2] >> 12;
    out[1] = rsin(eye[0]) * eye[2] >> 12;
    int z = rsin(eye[1]);
    out[2] = ((z * rcos(eye[0])) >> 12) * eye[2] >> 12;
}

static int range_limit(int distance) {
    return distance < 3456 ? 3456 : distance > 24192 ? 24192 : distance;
}

void camera_transform(ref camera, int16_t *pose) {
    struct camera *c = AT(struct camera, camera);
    c->eye[0] &= 0xffe;
    c->eye[2] &= 0x7fff;
    if (c->flags & 0x100) camera_ease(camera);
    int distance;
    if (c->flags & 0x200) {
        camera_vector(c->eye, c->offset);
        distance = c->eye[2];
    } else {
        distance = range_limit((int32_t)g_distance);
    }
    for (int i = 0; i < 3; ++i) pose[4 + i] = c->offset[i] - c->focus[i];
    pose[0] = ratan2(distance, c->offset[1] + 1) + 1024;
    pose[1] = ratan2(-c->offset[0], c->offset[2] + 1) - 2048;
    pose[2] = 0;
}

static void apply_view(int view, const int32_t eye[3], const int16_t focus[3]) {
    if (g_cameras[view].flags & 0x100) camera_goal(view, eye, focus);
    else camera_home(view, eye, focus);
}

static void begin_zoom(const int32_t eye[3]) {
    if (g_match_mode == 7 && --g_zoom_wait <= 0) {
        g_zoom_wait = bios_rand() % 200;
        int speed = bios_rand() % 30 + 10;
        int amount = bios_rand() % 40 + 10;
        camera_shake(1, 3, speed, amount);
    }
    if (!g_shake[1]) return;
    g_shake[0] = 1;
    g_zoom_phase = 0;
    if (g_shake[3] == 1) g_zoom_side = bios_rand() & 1;
    else if (g_shake[3] == 2) g_zoom_side = -1;
    g_zoom_speed[1] = g_shake[2];
    g_zoom_speed[0] = g_shake[1];
    g_shake[1] = g_shake[2] = 0;
    if (g_shake[4] == 1) {
        g_zoom_path[0][0] = eye[0];
        g_zoom_path[0][1] = eye[1];
        int angle = bios_rand() % 1999;
        g_zoom_path[0][1] = eye[1] < 0 ? -angle : angle;
        g_zoom_path[0][2] = eye[2];
        for (int i = 0; i < 3; ++i) g_zoom_path[1][i] = eye[i];
    } else {
        for (int i = 0; i < 3; ++i) {
            int32_t *point = g_zoom_path[i];
            point[0] = eye[0];
            point[1] = bios_rand() % 1000;
            if (bios_rand() & 1) point[1] = -point[1];
            point[2] = eye[2] / (bios_rand() % 2 + 1);
        }
    }
}

static int height(int side, int joint) {
    return AT(const int32_t, joint_place(side, joint))[1];
}

static int average_height(int joint) {
    int a = height(0, joint);
    return (int16_t)((a + height(1, joint)) / 2);
}

static void zoom(int32_t eye[3], int16_t focus[3], const int32_t a[3], const int32_t b[3]) {
    if (g_zoom_side == -1) {
        for (int i = 0; i < 3; ++i) g_zoom_target[i] = focus[i];
    } else {
        int side = g_zoom_side != 1;
        const int32_t *at = side ? b : a;
        g_zoom_target[0] = at[0];
        int y = height(side, 10);
        g_zoom_target[1] = y < 672 ? 672 : y;
        g_zoom_target[2] = at[2];
    }
    int phase = g_zoom_phase / 1000;
    g_zoom_phase += g_zoom_speed[phase == 1 || phase == 2];
    int weight = rsin(g_zoom_phase);
    if (weight < 0) weight = -weight;
    if (phase > g_shake[4]) {
        g_shake[0] = 0;
        g_zoom_phase = 0;
    }
    for (int i = 0; i < 3; ++i) {
        if (phase == 0 || phase == g_shake[4])
            focus[i] += (g_zoom_target[i] - focus[i]) * weight / 4000;
        else focus[i] = g_zoom_target[i];
    }
    if ((unsigned)phase > 3) return;
    const int32_t *from = phase == 1 || phase == 2 ? g_zoom_path[1] : eye;
    const int32_t *to = g_zoom_path[phase < 2 ? 0 : 2];
    for (int i = 0; i < 3; ++i)
        eye[i] = from[i] + (to[i] - from[i]) * weight / 4000;
}

int32_t camera_frame(const int32_t a[3], const int32_t b[3]) {
    int x = a[0] - b[0], z = a[2] - b[2], y = a[1] - b[1];
    if (!x) x = 1;
    int angle = ratan2(z, x);
    if (angle == INT32_MIN) return 0;
    int yaw = (angle - 1024) & 4095;
    int span = SquareRoot0((uint32_t)x * x + (uint32_t)z * z) & ~63;
    if ((int16_t)span < 3456) span += 4 * (y < 0 ? -y : y);

    int32_t eye[3];
    int16_t focus[3];
    camera_get(0, eye, focus);
    int diff = wrap(eye[1] - yaw);
    if (diff < -1024 || diff > 1024) {
        g_battle_side = -1;
        yaw = (yaw - 2048) & 4095;
    } else {
        g_battle_side = 1;
    }
    eye[0] = 2080;
    eye[1] = yaw;
    eye[2] = range_limit((int16_t)(span + 2304));
    focus[0] = ((uint32_t)a[0] + b[0]) >> 1;
    focus[2] = ((uint32_t)a[2] + b[2]) >> 1;
    focus[1] = 672;
    if (average_height(0) > 672) {
        focus[1] = average_height(10);
        eye[2] += 1024;
    }
    if (g_match_mode != 7) g_shake[0] = 0;
    if (!g_shake[0]) begin_zoom(eye);
    if (g_shake[0]) zoom(eye, focus, a, b);
    apply_view(0, eye, focus);
    return (int16_t)g_battle_side;
}

void camera_close(int32_t view, const int32_t a[3], const int32_t b[3]) {
    int32_t eye[3], first, second, arena;
    int16_t focus[3];
    camera_get(0, eye, focus);
    const int32_t *at = view == 1 ? a : b;
    focus[0] = at[0];
    focus[1] = 672;
    focus[2] = at[2];
    eye[1] += view == (g_facing == 1 ? 2 : 1) ? 1024 : -1024;
    eye[2] -= eye[2] / 3;
    match_sides(&first, &second, &arena);
    int character = (view == 1 ? first : second) & 15;
    if (character == 2 || character == 8 || character == 3) focus[1] += 128;
    if (character == 5) eye[2] += 2048;
    if (character == 3) eye[2] += 1536;
    apply_view(view, eye, focus);
}

void camera_throw(int32_t view) {
    int32_t eye[3], first, second, arena;
    int16_t focus[3];
    camera_get_goal(0, eye, focus);
    eye[2] = 3456;
    eye[0] += 96;
    eye[1] += 2048;
    focus[1] -= 336;
    match_sides(&first, &second, &arena);
    int character = 0;
    if (g_fighters[0].flags & 0x800) character = second & 15;
    if (g_fighters[1].flags & 0x800) character = first & 15;
    if (character == 4) eye[2] += 1800;
    else if (character == 2 || character == 8) eye[2] += 1824;
    else if (character == 3) eye[2] += 1600;
    apply_view(view, eye, focus);
}

void camera_return(int32_t view) {
    /* In the US build the delay slot clears next for either deadline. */
    g_cameras[view].next = 0;
    camera_select(0, 769);
}

static const int32_t *tracked_point(int side) {
    ref origin = move_flags(side) & 0x20000000 ? body_location(side) : body_root(side);
    return AT(const int32_t, origin);
}

static void follow_both(int starting) {
    const int32_t *a = tracked_point(0);
    const int32_t *b = tracked_point(1);
    g_facing = (int16_t)camera_frame(a, b);
    if (starting) {
        camera_close(1, a, b);
        camera_close(2, a, b);
        camera_side(6);
        camera_throw(4);
    } else {
        switch (g_view) {
        case 1: case 2: camera_close(g_view, a, b); break;
        case 4: camera_throw(4); break;
        case 6: camera_side(6); break;
        }
    }
}

void camera_setup(void) { follow_both(1); }
void camera_follow(void) { follow_both(0); }
