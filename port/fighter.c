#include "animation.h"
#include "body.h"
#include "fighter.h"
#include "library.h"
#include "scene.h"
#include "port_names.h"
#ifndef SPY_REPLAY
#include "roster_api.h"
#endif

void fighters_reset(void) {
    scene_visibility(0);
    for (int i = 0; i < 2; ++i) {
        struct fighter *f = &g_fighters[i];
        memset(f, 0, sizeof *f);
        f->part.index = -1;
        memcpy(f->all_bytes + 8, g_fighter_default, sizeof g_fighter_default);
    }
}

ref fighter_add(ref owner, ref entry) {
#ifndef SPY_REPLAY
    entry = motk_moves_entry(owner, entry);
#endif
    const struct part *part = AT(const struct part, owner);
    int slot = part->index;
    if ((unsigned)slot >= 2 || g_fighters[slot].part.index != -1) {
        for (slot = 0; slot < 2 && g_fighters[slot].part.index != -1; ++slot) {}
        if (slot == 2) {
            bios_exit(1);
            return 0;
        }
    }
    struct fighter *f = &g_fighters[slot];
    f->part.index = slot;
    int32_t active[2], arena;
    match_sides(&active[0], &active[1], &arena);
    f->character = (int16_t)active[part->index & 1];
    attach(owner, ADDRESS(f), PART_PLAYER);
    ref animation = component(owner, PART_ANIMATION);
    if (animation) f->command = animation + offsetof(struct animator, command);
    ref player = component(owner, PART_PLAYER);
    int32_t side = *AT(const int32_t, player + 4);
    if (player) body_start(side);
    memset(f->reaction, 0, sizeof f->reaction);
    f->held = f->buttons = f->keys = 0;
    f->side = (int16_t)part->index;
    f->actions = 0xf90fu << (16 * (side & 1));
    CALL(entry, ADDRESS(f));
    anim_enqueue(animation, f->moves, 1);
    anim_advance(animation, 0);
    anim_step(animation);
    actor_frame(part->index, AT(struct animator, animation)->displayed);
    return ADDRESS(f);
}

static void start_round(struct fighter *f) {
    f->skill = (int16_t)fighter_skill(f->side);
    f->delay = (int16_t)(9 - f->skill);
    f->combo = f->step = f->deciding = 0;
    f->wait = 0;
    memset(f->reaction, 0, sizeof f->reaction);
    f->safe_until = 0;
    f->flags = 0x800000;
    memset(f->history, 0, sizeof f->history);
    f->cursor = 0;
    f->held = f->buttons = 0;
    f->speed = 4096;
    f->effect = f->effect_next = f->effect_end = 0;
    f->flight_time = f->ground = f->horizontal = f->falling = 0;
    f->flight_extra[0] = f->flight_extra[1] = 0;
    struct body *b = AT(struct body, component(ADDRESS(f), PART_BODY));
    if (b) {
        memset(b->step, 0, sizeof b->step);
        memset(b->velocity, 0, sizeof b->velocity);
    }
    ref animation = component(ADDRESS(f), PART_ANIMATION);
    if (animation) {
        anim_reset_queue(ADDRESS(f));
        anim_enqueue(animation, f->moves, 1);
        anim_advance(animation, 0);
        anim_step(animation);
        AT(struct animator, animation)->control |= 0x20000000;
        body_aim(f->side, f->side ^ 1);
    }
}

void fighters_start(void) {
    int32_t origin[3];
    int16_t turn[3];
    memcpy(origin, g_initial_origin, sizeof origin);
    memcpy(turn, g_initial_turn, sizeof turn);
    for (int i = 0; i < 2; ++i) {
        actor_state(i, 0);
        actor_state(i + 2, 0);
        start_round(&g_fighters[i]);
    }
    scene_tracks_reset();
    camera_select(0, 769);
    camera_home(0, origin, turn);
    g_round_state = 0;
}
