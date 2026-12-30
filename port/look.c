/* Look toward the other fighter in the idle poses. The four joints
 * follow at different rates, and the weapon arm has its own animation. */
#include "joints.h"
#include "body.h"
#include "geometry.h"
#include "port_names.h"

static int small_turn(int angle) {
    if (angle > 2048) angle -= 4096;
    if (angle < -2048) angle += 4096;
    return angle;
}

static int16_t clamp(int angle, int low, int high) {
    return angle < low ? low : angle > high ? high : angle;
}

static void ease(int side, int joint, const int16_t target[3], int rate) {
    int16_t value[3], step[3];
    joint_angles(side, joint, value);
    for (int i = 0; i < 3; ++i) step[i] = (target[i] - value[i]) / rate;
    joint_rotate(side, joint, step);
}

void watch_rival(int32_t side, int32_t armed) {
    int16_t head[3], neck[3], upper[3];
    for (int i = 0; i < 3; ++i) head[i] = neck[i] = upper[i] = g_look_rest[i];
    const int32_t *a = AT(const int32_t, joint_place(side, 10));
    const int32_t *b = AT(const int32_t, joint_place(side ^ 1, 10));
    uint32_t x = (uint32_t)a[0] - b[0], z = (uint32_t)a[2] - b[2];
    int pitch = ratan2((int32_t)((uint32_t)a[1] - b[1]), SquareRoot0((int32_t)(x * x + z * z)));
    int toward = body_bearing(side, side ^ 1);
    int yaw = small_turn(small_turn(toward) - small_turn(g_bodies[side].angles[1]));
    neck[1] = clamp(yaw, -512, 341);
    int extra = clamp(yaw - neck[1], -512, 512);
    upper[1] = extra;
    if (extra > 320) pitch += ((((extra - 320) * 4096) / 21) * 380) >> 12;
    if (extra < -480) pitch += (((-extra - 480) * 128) * 380) >> 12;
    head[0] = clamp(pitch, -380, 380);
    upper[0] = clamp(upper[0] + (extra < 0 ? -extra : extra) / 4, -128, 128);
    ease(side, 10, head, 3);
    ease(side, 9, neck, 3);
    ease(side, 8, upper, 5);
    if (!armed) {
        if (extra < 0) upper[1] /= 2;
        else upper[0] = upper[1] = upper[2] = 0;
        ease(side, 11, upper, 6);
    }
}

void look_reset(int32_t side, int32_t armed) {
    ease(side, 10, g_look_rest, 3);
    ease(side, 9, g_look_rest, 3);
    ease(side, 8, g_look_rest, 5);
    if (!armed) ease(side, 11, g_look_rest, 6);
}
