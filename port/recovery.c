#include "player.h"
#include "animation.h"
#include "body.h"
#include "scene.h"
#include "ring.h"
#include "joints.h"
#include "geometry.h"
#include "sound.h"
#include "specials.h"
#include "timers.h"
#include "port_names.h"

static int rise_choice(ref fighter, const struct pad_edges *pad) {
    const struct fighter *f = AT(const struct fighter, fighter);
    uint32_t pressed = pad->pressed;
    int next = f->running;
    if (next == 50 || next == 63) {
        if (pressed & 0x1000) next = 66;
        if (pressed & 4) next = 15;
        if (pressed & 1) next = 17;
        if (pressed & 5) body_turn(f->side, 2048);
        return next;
    }
    if (!(pressed & 0xb065)) return next;
    if (pressed & 0x1000) next = 67;
    if (pressed & 4) next = 14;
    if (pressed & 1) next = 16;
    int reverse = facing_away(fighter) && !fighter_skill(f->side);
    if (pressed & 0x8000) next = reverse ? 18 : 19;
    if (pressed & 0x2000) next = reverse ? 19 : 18;
    if (pressed & 0x60) {
        body_aim(f->side, f->side ^ 1);
        if (f->flags & 0x8000) next = pad->down & 0x4000 ? 69 : 70;
        else next = pressed & 0x20 ? 70 : 69;
    }
    return next;
}

int32_t get_up(ref pad, ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct animator *anim = AT(const struct animator, component(fighter, PART_ANIMATION));
    struct pad_edges *keys = AT(struct pad_edges, pad);
    if (f->flags & 0x200) return 0;
    struct move *moves = AT(struct move, f->moves);
    if ((anim->flags & 8) || (f->flags & 0x4000000)) {
        if (!f->recover_at) f->recover_at = 4096;
        if (f->recover_at < g_clock) f->recover_at += g_clock;
        if (moves[f->running].damage) f->recover_at = g_clock;
        camera_select(0, 769);
        f->flags &= ~0x800u;
        int reverse = f->running == 61 || f->running == 43 || f->running == 50 ||
                      f->running == 39 || (f->flags & 0x4000000);
        const struct move *current = AT(const struct move, *AT(const ref, f->command));
        if (current->twist != -1 && current->twist != 0) body_turn(f->side, current->twist);
        anim_force(fighter, ADDRESS(&moves[reverse ? 63 : 62]), 1, 1);
        if (reverse) f->flags &= ~0x4000000u;
        return 1;
    }
    if (life(f->side) <= 0) {
        f->flags |= 0x200;
        return (int32_t)match_set(32u << f->side);
    }
    if (g_clock < f->safe_until || g_clock < f->recover_at || (f->flags & 0x200)) {
        if (((f->recover_at - g_clock) >> 9) > 45) f->recover_at = g_clock + 45 * 512;
        return 1;
    }
    f->reaction[1] = 0;
    f->presses[0] = 0;
    f->flags &= ~0x10000000u;
    if (f->running == 62 || f->running == 63) body_limit(f->side, 40);
    int timeout = match_mode() == 4 && fighter_skill(f->side) == -1 ? 15 : 90;
    if (f->recover_at + timeout * 512 < g_clock) {
        keys->pressed |= 0x1000;
        f->recover_at = 0;
    }
    int next = rise_choice(fighter, keys);
    if (next == f->running) return 1;
    if (next >= 14 && next <= 17) {
        if (anim_challenge(fighter, ADDRESS(&moves[next]), 1, 0)) {
            moves[next].flags |= 0x2000000;
            f->running = next;
            anim_append(fighter, ADDRESS(&moves[62]));
            f->effect = FUNCTION(roll_tick);
        }
        return 1;
    }
    if (!anim_force(fighter, ADDRESS(&moves[next]), 1, 0)) return 1;
    f->running = next;
    f->flags &= ~0x400u;
    moves[next].flags |= 0x2000000;
    f->recover_at = 0;
    return 0;
}

int32_t match_shortcuts(ref pad, ref fighter) {
    int side = AT(const struct fighter, fighter)->side;
    const struct pad_edges *p = AT(const struct pad_edges, pad);
    int held = !!(p->down & 0x100);
    if (held) match_set(0x200000u << side);
    if ((held ? p->down : p->pressed) & 0x800) match_set(4096u << side);
    return 0;
}

static void aim_camera(int view) {
    camera_select(view, 769);
    camera_copy(view);
}

static void fall_from_rim(ref fighter, struct fighter *f) {
    const int32_t *previous = AT(const int32_t, joint_previous(f->side, 0));
    int angle = ratan2(previous[1], radius3(previous));
    body_face(f->side, 0, center_bearing(f->side), 0);
    if (anim_force(fighter, f->moves + 53 * sizeof(struct move), 1, 1)) f->running = 53;
    body_follow_root(fighter);
    jump_vector(fighter, (int32_t)(-60u * previous[1]), 2048 - angle);
}

void ring_out(ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    uint32_t flag = 4u << f->side;
    if (match_has(flag)) {
        if (AT(const struct fighter, f->rival)->flags & 0x2000) aim_camera(6);
        f->flags |= 0x200;
        return;
    }
    actor_state(f->side + 2, 1);
    const struct move *current = AT(const struct move, *AT(const ref, f->command));
    const int32_t *stats = AT(const int32_t, f->stats);
    int id = f->running;
    if ((f->flags & 0x800) || !(current->flags & 0x20000000)) {
        fall_from_rim(fighter, f);
    } else if (id == 61 || id == 63 || id == 50 || id == 65 || id == 66) {
        int angle = stats[6];
        anim_force(fighter, f->moves + 61 * sizeof(struct move), 1, 0);
        take_off(fighter, 10240, angle);
        anim_scale_speed(fighter, 2048);
        f->flags |= 0x4000000;
        body_face(f->side, 0, center_bearing(f->side) - 2048, 0);
    } else if (f->flags & 0x400) {
        int angle = stats[7] + 512;
        anim_force(fighter, f->moves + 60 * sizeof(struct move), 1, 0);
        take_off(fighter, 10240, angle);
        body_face(f->side, 0, center_bearing(f->side), 0);
    } else if (!(current->flags & 0x40000000)) {
        anim_force(fighter, f->moves + 38 * sizeof(struct move), 1, 0);
        take_off(fighter, 8192, stats[7] + 512);
        body_face(f->side, 0, center_bearing(f->side), 0);
    } else if (current->flags & 0x8000000) {
        take_off(fighter, 8192, stats[7] + 256);
        anim_scale_speed(fighter, 3276);
        body_face(f->side, 0, center_bearing(f->side), 0);
    } else {
        fall_from_rim(fighter, f);
    }
    f->flags &= ~1u;
    int32_t ground;
    fall_height(&ground, AT(const int32_t, joint_place(f->side, 0)));
    f->effect = FUNCTION(airborne_step);
    f->ground = ground;
    airborne_step(0, fighter);
    f->safe_until = UINT32_MAX;
    life_set(f->side, 0);
    anim_reset_queue(fighter);
    match_set(flag);
}

static int celebrate(ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    int alternate = (f->flags & 0x8000) && draw_int(100) >= 50;
    if (!anim_force(fighter, f->moves + (75 + alternate) * sizeof(struct move), 0, 0)) return 0;
    return 5 + alternate;
}

static void timeout_pose(ref fighter, struct fighter *f, struct fighter *other) {
    if (life(f->side) > life(f->side ^ 1) || f->running == 77) return;
    f->flags |= 0x200;
    if (anim_force(fighter, f->moves + 77 * sizeof(struct move), 0, 0))
        sound_play(f->side + 2, 4, 0, 0);
    int draw = life(f->side) == life(f->side ^ 1);
    if (!draw) {
        int sound = celebrate(f->rival);
        if (!sound) return;
        sound_play((f->side + 2) ^ 1, sound, 0, 0);
    }
    body_start(f->side);
    body_start(f->side ^ 1);
    aim_camera(6);
    if (!draw) other->flags |= 0x200;
}

int32_t round_pose(ref unused, ref fighter) {
    (void)unused;
    struct fighter *f = AT(struct fighter, fighter);
    struct fighter *other = AT(struct fighter, f->rival);
    const struct animator *anim = AT(const struct animator, component(fighter, PART_ANIMATION));
    if (f->flags & 0x200) {
        body_step(f->side, 0, 0, 0);
        if ((anim->flags & 8) && f->running >= 75 && f->running <= 77) match_clear(0x10000);
        return 1;
    }
    int timeout = !round_centiseconds() && life(f->side) > 0 && life(f->side ^ 1) > 0;
    if (!timeout && !(other->flags & 0x200)) {
        if (!match_has(4) || !match_has(8)) return 0;
        match_clear(0x10000);
        return 1;
    }
    if (!match_has(0x10000)) return !timeout;
    g_result_until = g_clock + 150 * 512;
    f->flags &= ~2u;
    if (timeout) timeout_pose(fighter, f, other);
    else {
        int sound = celebrate(fighter);
        if (sound) {
            f->flags |= 0x200;
            sound_play(f->side + 2, sound, 0, 0);
            aim_camera(f->side + 1);
        }
    }
    return 1;
}
