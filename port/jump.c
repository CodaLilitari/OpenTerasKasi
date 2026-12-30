#include "player.h"
#include "body.h"
#include "collision.h"
#include "geometry.h"
#include "animation.h"
#include "position.h"
#include "joints.h"
#include "sound.h"
#include "timers.h"
#include "port_names.h"

int32_t face_each_other(ref unused, ref fighter) {
    (void)unused;
    const struct fighter *f = AT(const struct fighter, fighter);
    body_aim(f->side ^ 1, f->side);
    body_aim(f->side, f->side ^ 1);
    return 1;
}

int32_t facing_away(ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    int toward = body_bearing(f->side, f->side ^ 1);
    int error = body_yaw(f->side) - toward;
    int angle = (error < 0 ? -error : error) & 4095;
    return angle > 1664 && angle < 2432;
}

static void airborne(struct fighter *f) {
    f->flags |= 1;
    body_step(f->side, 0, 0, 0);
}
static void trajectory(struct fighter *f, int32_t speed, int32_t angle, int lift) {
    f->flight_extra[0] = speed;
    f->flight_extra[1] = angle;
    uint32_t magnitude = speed < 0 ? 0u - (uint32_t)speed : (uint32_t)speed;
    f->horizontal = (int32_t)(magnitude * rcos(angle)) >> 12;
    int32_t vertical = (int32_t)((uint32_t)speed * rsin(angle)) >> 12;
    f->falling = lift && vertical < 0 ? -vertical : vertical;
    airborne(f);
}
void jump_vector(ref fighter, int32_t speed, int32_t angle) {
    trajectory(AT(struct fighter, fighter), speed, angle, 0);
}
void take_off(ref fighter, int32_t speed, int32_t angle) {
    struct fighter *f = AT(struct fighter, fighter);
    const int16_t *steps = AT(const int16_t, body_steps(f->side));
    if (steps[1] <= 0) f->flight_time = 0;
    trajectory(f, speed, angle == -1 ? f->flight_extra[1] : angle, 1);
}
void bounce(ref fighter, int32_t speed, int32_t angle) {
    struct fighter *f = AT(struct fighter, fighter);
    if (angle != -1) f->flight_extra[1] = angle;
    const int16_t *steps = AT(const int16_t, body_steps(f->side));
    f->flight_extra[0] = speed;
    int z = steps[2], d = z + 1;
    int scale = d ? z / (d < 0 ? -d : d) : 1;
    f->flight_time = 0;
    f->falling = 512;
    f->horizontal = (int32_t)(60 * z + (uint32_t)speed * scale);
    airborne(f);
}

void player_jump(ref pad, ref fighter, int32_t short_jump) {
    const struct fighter *f = AT(const struct fighter, fighter);
    uint32_t down = AT(const struct pad_edges, pad)->down;
    const int32_t *stats = AT(const int32_t, f->stats);
    int speed = stats[5];
    int angle = 1024;
    if ((down & 0x2000) && !(f->flags & 0x80000)) angle = stats[6];
    if (down & 0x8000) angle = stats[7];
    take_off(fighter, short_jump ? speed / 2 : speed, angle);
}

int32_t start_button_move(int32_t index, ref fighter, ref table) {
    struct fighter *f = AT(struct fighter, fighter);
    const uint8_t *moves = AT(const uint8_t, table + 4);
    uint8_t id = moves[index];
    if (!id || !anim_challenge(fighter, f->moves + id * sizeof(struct move), 0, 1)) return 0;
    f->last_direction = 0;
    f->running = moves[index];
    sound_play(0, 3, 0, -96);
    f->flags |= 0x10;
    return 1;
}

int32_t button_attack(ref pad, ref fighter, ref rival, ref table) {
    const struct fighter *f = AT(const struct fighter, fighter);
    const struct pad_edges *keys = AT(const struct pad_edges, pad);
    int button = lowest_bit((keys->pressed >> 4) & 15);
    if (!button) return 0;
    uint32_t directions = (f->last_direction >> 12) & 15;
    if (!(f->flags & 0x80)) directions &= ~4u;
    int row = lowest_bit(directions);
    uint32_t type = *AT(const uint32_t, table);
    int index = button - 1 + (type ? 0 : row * 4);
    if ((f->flags & 1) && f->running != 20)
        return *AT(const uint8_t, table + index + (f->running == 21 ? 8 : 4));
    if (!type && row == 1 && (AT(const struct fighter, rival)->flags & 0x400) &&
        *AT(const uint32_t, f->movement)) {
        table = f->movement;
        index += 4;
    }
    if (!start_button_move(index, fighter, table)) return 0;
    type = *AT(const uint32_t, table);
    if (row == 1 && (!type || type == 3)) player_jump(pad, fighter, 1);
    return 1;
}

static void sparks(int side) {
    spark_at(side, 6, 4);
    spark_at(side, 3, 4);
}

static int frames_left(ref fighter) {
    const struct animator *anim = AT(const struct animator, component(fighter, PART_ANIMATION));
    const struct sequence *seq = AT(const struct sequence, anim->current);
    return seq->last - (anim->time >> 12);
}

int32_t air_control(ref pad, ref fighter, ref rival) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct pad_edges *keys = AT(const struct pad_edges, pad);
    const struct move *current = AT(const struct move, *AT(const ref, f->command));
    if (current->flags & 0x40000000) {
        if (f->running == 20) {
            if (frames_left(fighter) == 2) {
                int next = f->flight_extra[1] > 1024 ? 24 : 22;
                if (!(keys->down & 0x1000)) next = 21;
                anim_append(fighter, f->moves + next * sizeof(struct move));
                if (next == 21) f->horizontal /= 2;
            }
            if ((keys->pressed & 0xf0) && ((keys->pressed | keys->down) & 0x1000))
                button_attack(pad, fighter, rival, f->buttons_table);
            return 1;
        }
        f->flight_time += 81;
        int rate = g_half_rate ? 30 : 60;
        if (joint_firing(f->side, 6)) sparks(f->side);
        if (!joint_firing(f->side, 3)) {
            if ((keys->pressed & 255) && !f->air_action)
                f->air_action = button_attack(pad, fighter, rival, f->movement);
            if (joint_firing(f->side, 0) && f->running >= 21 && f->running <= 24 &&
                f->air_action && anim_force(fighter, f->moves + f->air_action * sizeof(struct move), 0, 0))
                f->air_action = 0;
            body_step(f->side, 0, 0, f->horizontal / rate);
            return 1;
        }
    }
    f->horizontal = 0;
    sound_play(1, 0, 0, 0);
    f->flags &= ~1u;
    f->air_action = 0;
    body_step(f->side, 0, 0, 0);
    return 0;
}

int32_t roll_tick(ref unused, ref fighter) {
    (void)unused;
    const struct fighter *f = AT(const struct fighter, fighter);
    int16_t step[3];
    body_get_step(f->side, step);
    if (step[2]) body_step(f->side, step[2], step[1], step[0]);
    if (frames_left(fighter) > 2) return -1;
    body_step(f->side, 0, 0, 0);
    return 1;
}
int32_t face_tick(ref unused, ref fighter) {
    (void)unused;
    const struct fighter *f = AT(const struct fighter, fighter);
    if (frames_left(fighter) < 0) return 1;
    if (!(f->flags & 0x80000)) body_aim(f->side, f->side ^ 1);
    return -1;
}
int32_t dust_tick(ref unused, ref fighter) {
    (void)unused;
    if (frames_left(fighter) < 0) return 1;
    if (draw_int(100) < 33) sparks(AT(const struct fighter, fighter)->side);
    return -1;
}

void footfalls(ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    if ((f->flags & 0x2101) || f->running == 12) return;
    int heavy = (f->running >= 39 && f->running <= 59) || (f->flags & 0x800);
    if (joint_firing(f->side, 6)) {
        if (heavy) {
            joint_particles(ADDRESS_g_foot_dust, 4, f->side, 0);
            if (f->flags & 0x800) {
                sound_play(1, 16, 0, 0);
                joint_particles(ADDRESS_g_foot_dust, 4, f->side, 9);
                joint_particles(ADDRESS_g_foot_dust, 4, f->side, 3);
            }
        } else {
            sparks(f->side);
        }
    }
    if (joint_firing(f->side, 3)) {
        sound_play(1, heavy, 0, 0);
        if (heavy) body_step(f->side, 0, 0, 0);
    }
}

void adjust_pose(ref pad, ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct pad_edges *keys = AT(const struct pad_edges, pad);
    int32_t *joint = &g_adjust_joint[f->side];
    if (keys->pressed & 0x40) f->flags &= ~4u;
    if (keys->pressed & 0x20) --*joint;
    if (keys->pressed & 0x80) ++*joint;
    if (*joint >= 18) *joint = 0;
    if (*joint < 0) *joint = 17;
    int x = keys->down & 0x2000 ? 198 : keys->down & 0x8000 ? -198 : 0;
    int y = keys->down & 0x4000 ? 198 : keys->down & 0x1000 ? -198 : 0;
    int z = keys->down & 8 ? 198 : keys->down & 4 ? -198 : 0;
    shift_joint(f->side, *joint, x, y, z);
    f->running = 78;
    anim_force(fighter, f->moves + 78 * sizeof(struct move), 1, 1);
}
