/* A fighter frame, from reactions and button sampling to a new move. */
#include "player.h"
#include "animation.h"
#include "body.h"
#include "collision.h"
#include "joints.h"
#include "scene.h"
#include "port_names.h"

static ref action_at(const struct fighter *f, int index) {
    return f->moves + index * sizeof(struct move);
}

static int doubled(const struct fighter *f, char key) {
    /* record_pressed keeps a trailing NUL in the input buffer. */
    size_t n = 0;
    while (n < sizeof f->presses && f->presses[n]) ++n;
    return n >= 2 && f->presses[n - 1] == key && f->presses[n - 2] == key;
}

static int try_throw(ref pad, ref fighter, ref rival) {
    struct fighter *f = AT(struct fighter, fighter);
    struct fighter *other = AT(struct fighter, rival);
    if (((other->flags | f->flags) & 0xc01) || f->running ||
        (other->running >= 26 && other->running <= 56) || facing_away(rival)) return 0;
    /* The game's comparison with 2367.8 has an integral left operand. */
    if ((other->character & 15) == 3 && other->speed >= 2368) return 0;
    if (body_counter(f->side) >= 45 || body_counter(other->side) >= 45) return 0;
    const struct move *active = AT(const struct move, *AT(const ref, other->command));
    if (!(active->flags & 0x20000000)) return 0;
    const struct move *moves = AT(const struct move, f->moves);
    if (!CALL(moves[68].effect, pad, fighter)) return 0;
    camera_select(4, 769);
    camera_copy(4);
    other->flags = (other->flags | 0x800) & ~0x80u;
    f->recover_at = 30 * 512;
    f->safe_until = g_clock + 30 * 512;
    other->effect = FUNCTION(face_each_other);
    return 1;
}

static void rest_pose(ref fighter, struct fighter *f) {
    if (f->running == 12 && anim_challenge(fighter, action_at(f, 25), 0, 0)) {
        f->running = 25;
        f->effect = FUNCTION(dust_tick);
        return;
    }
    int crouch = !!(f->flags & 0x80);
    unsigned move = AT(const uint8_t, f->rows)[crouch];
    if (anim_priority(fighter, action_at(f, move), 22, 1, 1)) {
        f->safe_until = 0;
        body_step(f->side, 0, 0, 0);
        f->running = crouch;
    }
    if ((uint32_t)f->running < 2) {
        watch_rival(f->side, f->flags & 0x8000);
        if (f->flags & 0x1000000) f->flags &= ~0x3200000u;
    }
}

static void recoil(struct fighter *f, ref move, int id) {
    const struct move *m = AT(const struct move, move);
    f->running = id;
    body_recoil(f->side, m->step, m->brake, 0);
}

static void walk(ref fighter, struct fighter *f, const struct pad_edges *keys) {
    const uint8_t *rows = AT(const uint8_t, f->rows);
    if (f->running == 1) {
        if (anim_priority(fighter, action_at(f, rows[0]), 22, 1, 1)) f->running = 0;
        return;
    }
    int forward = !!(keys->down & 0x2000);
    if (forward && (f->running == 12 || doubled(f, '>'))) {
        if (f->flags & 0x80000) {
            rest_pose(fighter, f);
        } else if (g_distance >= 5496 || f->running == 12) {
            f->flags |= 0x100;
            if (joint_firing(f->side, 6)) spark_at(f->side, 6, 4);
            if (joint_firing(f->side, 3)) spark_at(f->side, 3, 4);
            if (anim_defend(fighter, action_at(f, 12))) f->running = 12;
        } else {
            ref move = action_at(f, rows[4]);
            if (anim_challenge(fighter, move, 0, 1)) recoil(f, move, 4);
        }
    } else if (!forward && doubled(f, '<')) {
        int id = rows[5];
        ref move = action_at(f, id);
        if (anim_defend(fighter, move)) recoil(f, move, id);
    } else {
        /* A single tap is held for a possible dash. The walking pose
         * begins on the held frame, not on the initial press. */
        if (keys->pressed & (forward ? 0x2000 : 0x8000)) return;
        int row = forward ? 2 : 3;
        if (anim_defend(fighter, action_at(f, rows[row]))) {
            f->running = row;
            body_aim(f->side, f->side ^ 1);
        }
    }
}

static void move_on_ground(ref pad, ref fighter) {
    const struct pad_edges *p = AT(const struct pad_edges, pad);
    struct fighter *f = AT(struct fighter, fighter);
    f->flags &= ~0x100u;
    if (!(p->down & 0xb000) && !(p->pressed & 5)) {
        rest_pose(fighter, f);
        return;
    }
    if (f->running == 12) {
        if (p->down & 0x8000) {
            rest_pose(fighter, f);
            return;
        }
        if (p->down & 12) {
            if (p->down & 4) body_turn(f->side, 64);
            if (p->down & 8) body_turn(f->side, -64);
            return;
        }
    }
    if (p->pressed & 5) {
        int right = !!(p->pressed & (f->mirrored ? 1 : 4));
        int amount = AT(const int32_t, f->stats)[3];
        int id = AT(const uint8_t, f->rows)[right ? 7 : 6];
        if (id && anim_sidestep(fighter, action_at(f, id), right ? -amount : amount)) {
            f->effect = FUNCTION(face_tick);
            f->running = id;
        }
    } else if (p->down & 0xb000) {
        if (facing_away(fighter)) {
            if (anim_challenge(fighter, action_at(f, 11), 0, 0)) f->running = 11;
        } else if (p->down & 0x1000) {
            if (anim_challenge(fighter, action_at(f, 20), 0, 1)) {
                body_aim(f->side, f->side ^ 1);
                player_jump(pad, fighter, 0);
                f->running = 20;
            }
        } else {
            walk(fighter, f, p);
        }
    }
}

static void attack_input(ref pad, ref fighter, ref rival) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct pad_edges *p = AT(const struct pad_edges, pad);
    const struct fighter *other = AT(const struct fighter, rival);
    f->flags &= ~0xb0u;
    if (p->pressed & 2) {
        f->flags |= 0x40000;
        return;
    }
    if (((p->pressed & 0x50) == 0x50 || (p->pressed & 0xa0) == 0xa0) &&
        try_throw(pad, fighter, rival)) return;

    if (p->down & 0x8000) f->flags |= 0x20;
    if ((p->pressed | p->down) & 0x4000) {
        uint32_t held = held_for(fighter, 0x4000);
        f->flags |= 0x80;
        if (!(p->pressed & 0xf0)) {
            rest_pose(fighter, f);
            return;
        }
        f->flags |= 0x10;
        if ((other->flags & 0x400) && held < 2048 && button_attack(pad, fighter, rival, f->buttons_table)) {
            f->flags &= ~0x80u;
            return;
        }
        f->flags |= 0x10;
        ref table = facing_away(fighter) ? f->stops : f->attacks;
        if (table) button_attack(pad, fighter, rival, table);
    } else if (p->pressed & 0xf0) {
        f->flags |= 0x10;
        ref table = f->buttons_table;
        if ((f->flags & 0x100) && held_for(fighter, 8192) > 7680 && f->blocks) table = f->blocks;
        if (facing_away(fighter)) table = f->starts;
        if (table) button_attack(pad, fighter, rival, table);
    } else {
        move_on_ground(pad, fighter);
    }
}

static void sample_pad(ref pad, ref fighter, struct fighter *f) {
    struct pad_edges *keys = AT(struct pad_edges, pad);
    if (f->decide && !match_has(384)) {
        CALL(f->decide, pad, fighter);
        f->mirrored = mirror_side(f->side);
    } else if ((keys->down & 0xa000) || (keys->pressed & 5)) {
        f->mirrored = mirror_keys(f->side, &keys->down);
        if (keys->pressed & 0xa000) mirror_keys(f->side, &keys->pressed);
    }
}

/* A completion of 1 removes the callback. A -1 keeps control until
 * another tick. The active move takes precedence over the pending one. */
static int update_effect(ref *effect, ref pad, ref fighter) {
    int result = (int32_t)CALL(*effect, pad, fighter);
    if (result == 1) *effect = 0;
    return result;
}

void player_tick(ref pad, ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    ref rival = f->rival;
    if (match_shortcuts(pad, fighter)) return;
    footfalls(fighter);
    if (f->update) CALL(f->update, fighter);
    f->reacting = react_to_hit(fighter, rival);
    int state = 0;
    if (f->effect_next) state = update_effect(&f->effect_next, pad, fighter);
    if (f->effect) state = update_effect(&f->effect, pad, fighter);
    if (state == -1 && !(f->flags & 0x200)) return;
    if (f->flags & 0x2000) {
        ring_out(fighter);
        if (f->flags & 1) air_control(pad, fighter, rival);
        round_pose(pad, fighter);
        return;
    }
    sample_pad(pad, fighter, f);
    if ((f->flags & 0x400) && !match_has(0x10000) && get_up(pad, fighter)) return;
    if ((f->flags & 1) && air_control(pad, fighter, rival)) return;
    if (round_pose(pad, fighter)) {
        struct pad_edges *keys = AT(struct pad_edges, pad);
        keys->down = keys->pressed = 0;
    }
    if (f->reacting == 1) return;
    held_buttons(pad, fighter, UINT32_MAX);
    fighter_controls(pad, fighter);
    if (!(f->flags & 0xc01) && command_attack(pad, fighter) == 1) {
        f->flags = (f->flags | 0x10) & ~0x80u;
        return;
    }
    if (body_counter(f->side) < 23 || f->running == 12) attack_input(pad, fighter, rival);
}
