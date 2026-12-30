/* Starting and interrupting a move. The command's kind doubles as the
 * priority below which the current animation can be replaced. */
#include "animation.h"
#include "body.h"
#include "fighter.h"
#include "port_names.h"

static int stop_walking(struct body *b) {
    if (!b) return 0;
    b->step[0] = b->step[2] = 0;
    return 1;
}

static int32_t priority(ref action) {
    return action ? AT(const struct move, action)->kind : 0;
}

static void start(ref item, ref animator, ref action, int blend) {
    anim_advance(animator, blend);
    anim_effect(item, action);
}

/* For a normal interruption, stop the previous step before advancing.
 * For a forced reaction, stop the step of the new move instead. */
static int interrupt(ref item, ref action, int blend, int stop, int inclusive) {
    ref animator = component(item, PART_ANIMATION);
    const struct animator *a = AT(const struct animator, animator);
    if (!a || !action) return 0;
    int rank = priority(action);
    if (a->counter > rank || (!inclusive && a->counter == rank)) return 0;
    if (anim_enqueue(animator, action, 1)) return 0;
    if (stop == 1 && !stop_walking(AT(struct body, component(item, PART_BODY)))) return 0;
    start(item, animator, action, blend);
    return 1;
}

int32_t anim_challenge(ref item, ref action, int32_t blend, int32_t stop) {
    return interrupt(item, action, blend, stop, 0);
}

int32_t anim_interrupt(ref item, ref action, int32_t blend, int32_t stop) {
    return interrupt(item, action, blend, stop, 1);
}

static int replace(ref item, ref animator, ref action, int blend, int stop) {
    if (!animator || !action || anim_enqueue(animator, action, 1)) return 0;
    start(item, animator, action, blend);
    return stop != 1 || stop_walking(AT(struct body, component(item, PART_BODY)));
}

int32_t anim_priority(ref item, ref action, int32_t rank, int32_t blend, int32_t stop) {
    ref animator = component(item, PART_ANIMATION);
    if (!animator || AT(const struct animator, animator)->counter >= rank) return 0;
    return replace(item, animator, action, blend, stop);
}

int32_t anim_force(ref item, ref action, int32_t blend, int32_t stop) {
    return replace(item, component(item, PART_ANIMATION), action, blend, stop);
}

void anim_at_time(ref item, ref action, int32_t frame) {
    ref animator = component(item, PART_ANIMATION);
    if (!animator || !action || anim_enqueue(animator, action, 1)) return;
    struct body *b = AT(struct body, component(item, PART_BODY));
    start(item, animator, action, 0);
    anim_decode(animator);
    anim_seek(animator, frame);
    stop_walking(b);
}

static void face_opponent(struct body *b) {
    int slot = b->part.index;
    b->angles[1] = (int16_t)body_bearing(slot, slot ^ 1);
}

void anim_walk(ref item, int32_t step, ref action, int32_t turn) {
    ref animator = component(item, PART_ANIMATION);
    struct body *b = AT(struct body, component(item, PART_BODY));
    if (!animator || AT(const struct animator, animator)->counter >= priority(action)) return;
    replace(item, animator, action, 0, 0);
    if (turn && b) {
        face_opponent(b);
        b->step[2] = (int16_t)((uint32_t)step * 2);
    }
}

int32_t anim_sidestep(ref item, ref action, int32_t amount) {
    ref animator = component(item, PART_ANIMATION);
    struct body *b = AT(struct body, component(item, PART_BODY));
    if (!animator || !b) return 0;
    int accepted = AT(const struct animator, animator)->counter < priority(action) &&
                   replace(item, animator, action, 1, 0);
    if (accepted) {
        b->step[0] = (int16_t)amount;
        b->step[2] = 0;
    }
    face_opponent(b);
    return accepted;
}

int32_t anim_defend(ref item, ref action) {
    return anim_priority(item, action, 22, 1, 0);
}

void anim_append(ref item, ref action) {
    anim_enqueue(component(item, PART_ANIMATION), action, 0);
}

void anim_reverse(ref item) {
    struct animator *a = AT(struct animator, component(item, PART_ANIMATION));
    if (a && !a->state) a->speed = (int32_t)(0u - a->speed);
}

static int reaction(ref item, ref action, int append, int stop, int limit) {
    ref animator = component(item, PART_ANIMATION);
    if (!animator || !action) return 0;
    AT(struct move, action)->flags |= 0x2000000;
    if (append) return anim_enqueue(animator, action, 0) ? 0 : -1;
    if (AT(const struct animator, animator)->counter >= limit) return 0;
    return replace(item, animator, action, 1, stop);
}

int32_t anim_react(ref item, ref action, int32_t append, int32_t stop) {
    return reaction(item, action, append, stop, 30);
}

int32_t anim_recover(ref item, ref action, int32_t append, int32_t stop) {
    return reaction(item, action, append, stop, 25);
}
