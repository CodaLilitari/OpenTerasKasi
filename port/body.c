/* The origin kept by an actor is in shorts. The fight runs on words
 * and has a second position from the root of the current animation. */
#include "body.h"
#include "animation.h"
#include "fighter.h"
#include "geometry.h"
#include "joints.h"
#include "library.h"
#include "scene.h"
#include "arena.h"
#include "port_names.h"
#ifndef SPY_REPLAY
#include "roster_api.h"
#endif

void actor_state(int32_t slot, uint32_t state) { g_actor_state[slot] = state; }
uint32_t actor_get_state(int32_t slot) { return g_actor_state[slot]; }

static struct object *actor(int32_t slot) {
    return AT(struct object, ADDRESS_g_actors + (uint32_t)slot * sizeof(struct object));
}

void actor_location(int32_t slot, ref unused, int32_t out[3], int32_t root[3]) {
    (void)unused;
    const struct object *a = actor(slot);
    for (int i = 0; i < 3; ++i) out[i] = a->origin[i];
    for (int i = 0; i < 3; ++i) root[i] = a->root[i];
}

void actor_get(int32_t slot, int16_t turn[3], int32_t out[3]) {
    const struct object *a = actor(slot);
    for (int i = 0; i < 3; ++i) turn[i] = a->angles[i];
    for (int i = 0; i < 3; ++i) out[i] = a->origin[i];
}

void actor_shift(int32_t slot, const int32_t xyz[3]) {
    struct object *a = actor(slot);
    for (int i = 0; i < 3; ++i) a->root[i] = a->origin[i] = (int16_t)xyz[i];
}
void actor_xz(int32_t slot, int32_t xyz[3]) {
    const struct object *a = actor(slot);
    xyz[0] = a->root[0];
    xyz[2] = a->root[2];
}

void actor_set(int32_t slot, const int16_t turn[3], const int32_t xyz[3]) {
    struct object *a = actor(slot);
    for (int i = 0; i < 3; ++i) a->angles[i] = turn[i];
    for (int i = 0; i < 3; ++i) a->origin[i] = (int16_t)xyz[i];
}

void actor_frame(int32_t slot, ref pose) { actor(slot)->frame = pose; }

void model_ambient(const uint8_t rgb[3]) {
    for (int i = 0; i < 3; ++i) g_ambient[i] = rgb[i];
#ifndef SPY_REPLAY
    motk_roster_ambient();
#endif
}

void body_start(int32_t side) {
    struct body *b = &g_bodies[side];
    for (int i = 0; i < 3; ++i) {
        b->previous[i] = b->position[i] = b->root[i] = 0;
        b->angles[i] = 0;
    }
    b->angles[1] = side & 1 ? 2048 : 4096;
    b->position[0] = side & 1 ? 2048 : -2048;
    actor_set(b->part.index, b->angles, b->position);
}

void bodies_init(void) {
    g_facing = 0;
    for (int i = 0; i < 5; ++i) {
        g_bodies[i] = (struct body){0};
        g_bodies[i].part.index = 4095;
    }
}

ref body_take(int32_t preferred) {
    int i = preferred;
    if ((unsigned)i >= 5 || g_bodies[i].part.index != 4095) {
        for (i = 0; i < 5 && g_bodies[i].part.index != 4095; ++i) {}
        if (i == 5) {
            bios_exit(1);
            return 0;
        }
    }
    struct body *b = &g_bodies[i];
    b->part.index = i;
    return ADDRESS(b);
}

ref body_add(ref owner) {
    int32_t slot = AT(const struct object, owner)->part.index;
    struct body *b = AT(struct body, body_take(slot));
    if (!b) return 0;
    int i = b->part.index;
    attach(owner, ADDRESS(b), PART_BODY);
    b->animation = component(owner, PART_ANIMATION);
    *AT(int32_t, b->animation + 0xc40) = i;
    b->actor = slot;
    actor_set(slot, b->angles, b->position);
    return ADDRESS(b);
}

void body_follow_root(ref item) {
    struct body *b = AT(struct body, component(item, PART_BODY));
    ref f = component(item, PART_PLAYER);
    ref root = joint_place(*AT(const int16_t, f + 0x78), 0);
    actor_location(b->actor, ADDRESS(b->angles), b->position, b->root);
    b->position[0] = b->root[0];
    b->position[2] = b->root[2];
    b->position[1] = *AT(const int32_t, root + 4);
    actor_set(b->actor, b->angles, b->position);
}

static struct animator *body_anim(int32_t side) { return port_ram(g_bodies[side].animation); }
void body_clear(int32_t side, uint32_t mask) {
    struct animator *a = body_anim(side);
    if (a->flags & mask) a->flags ^= mask;
}
void body_mark(int32_t side, uint32_t mask) {
    struct animator *a = body_anim(side);
    if (!(a->flags & mask)) a->flags |= mask;
}
void body_limit(int32_t side, int32_t count) {
    struct animator *a = body_anim(side);
    if (count < a->counter) a->counter = count;
}
int32_t body_counter(int32_t side) { return body_anim(side)->counter; }

int32_t mirror_side(int32_t side) { return g_facing == (side ? 1 : -1); }

int32_t mirror_keys(int32_t side, uint32_t *buttons) {
    if (!mirror_side(side)) return 0;
    *buttons ^= 0xa000;
    return 1;
}

void body_turn(int32_t side, int32_t yaw) {
    int16_t *a = g_bodies[side].angles;
    a[1] = (int16_t)((uint32_t)a[1] + yaw);
}
void body_face(int32_t side, int32_t x, int32_t y, int32_t z) {
    struct body *b = &g_bodies[side];
    b->angles[0] = (int16_t)x;
    b->angles[1] = (int16_t)y;
    b->angles[2] = (int16_t)z;
    actor_set(b->actor, b->angles, b->position);
}
void body_rotate(int32_t side, int32_t x, int32_t y, int32_t z) {
    int16_t *a = g_bodies[side].angles;
    a[0] = (int16_t)((uint32_t)a[0] + x);
    a[1] = (int16_t)((uint32_t)a[1] + y);
    a[2] = (int16_t)((uint32_t)a[2] + z);
}
int32_t body_yaw(int32_t side) { return g_bodies[side].angles[1]; }
ref body_angles(int32_t side) { return ADDRESS(g_bodies[side].angles); }
void body_position(int32_t side, int32_t x, int32_t y, int32_t z) {
    struct body *b = &g_bodies[side];
    b->position[0] = b->root[0] = x;
    b->position[1] = b->root[1] = y;
    b->position[2] = b->root[2] = z;
    actor_set(b->actor, b->angles, b->position);
}
void body_step(int32_t side, int32_t x, int32_t y, int32_t z) {
    int16_t *v = g_bodies[side].step;
    v[0] = (int16_t)x;
    v[1] = (int16_t)y;
    v[2] = (int16_t)z;
}
void body_get_step(int32_t side, int16_t out[3]) {
    for (int i = 0; i < 3; ++i) out[i] = g_bodies[side].step[i];
}
void body_put_step(int32_t side, const int16_t in[3]) {
    for (int i = 0; i < 3; ++i) g_bodies[side].step[i] = in[i];
}
ref body_steps(int32_t side) { return ADDRESS(g_bodies[side].step); }
void body_brake(int32_t side, int32_t brake) { g_bodies[side].brake = brake < 0 ? 0 : (int16_t)brake; }
void body_get_brake(int32_t side, int32_t *out) { *out = g_bodies[side].brake; }

static void world_position(struct body *b) {
    actor_location(b->actor, ADDRESS(b->angles), b->position, b->root);
    for (int i = 0; i < 3; ++i) b->world[i] = (int32_t)((uint32_t)b->position[i] + b->root[i]);
}

int32_t center_bearing(int32_t side) {
    struct body *b = &g_bodies[side];
    world_position(b);
    return (ratan2(b->position[0], b->position[2]) - 2048) & 4095;
}
int32_t body_bearing(int32_t side, int32_t target) {
    struct body *a = &g_bodies[side], *b = &g_bodies[target];
    world_position(a);
    world_position(b);
    return ratan2(b->position[0] - a->position[0], b->position[2] - a->position[2]) & 4095;
}
void body_aim(int32_t side, int32_t target) {
    g_bodies[side].angles[1] = (int16_t)body_bearing(side, target);
}

void body_advance(int32_t side, int32_t speed, int32_t brake) {
    struct body *b = &g_bodies[side];
    b->step[0] = 0;
    b->step[2] = (int16_t)speed;
    body_brake(side, brake);
}

void body_approach(int32_t side, int32_t speed, int32_t brake) {
    int32_t toward = body_bearing(side, side ^ 1);
    int32_t delta = body_yaw(side) - toward;
    if (delta > 2048) delta -= 4096;
    else if (delta < -2048) delta += 4096;
    limit_value(&delta, -342, 342);
    body_turn(side, -delta);
    body_advance(side, speed, brake);
}

void body_recoil(int32_t side, int32_t speed, int32_t brake, int32_t backwards) {
    if (backwards) speed = (int32_t)(0u - (uint32_t)speed);
    else body_aim(side, side ^ 1);
    g_bodies[side].step[2] = (int16_t)speed;
    body_brake(side, brake);
}

/* Return the horizontal root to the stance origin before entering idle.
 * A fighter holding down has a separate return to crouch. */
int32_t body_rest(int32_t side) {
    struct fighter *f = &g_fighters[side];
    struct body *b = &g_bodies[side];
    pad_read(f->controller, f->keys, &f->held);
    uint32_t pressed = pad_read(f->controller, f->actions, &f->buttons);
    f->safe_until = 0;
    int crouch = (f->flags & 0x80) || ((pressed >> ((f->controller & 1) * 16)) & 0x4000);
    struct animator *a = body_anim(side);
    const struct move *move = port_ram(*(const ref *)port_ram(f->command));
    if (move->twist != -1 && move->twist) body_turn(f->side, move->twist);
    if (f->flags & 0x401) return 1;
    if (!(a->flags & 0x20000000)) {
        actor_xz(f->side, b->position);
        b->position[0] = b->root[0];
        b->position[2] = b->root[2];
        if (!crouch) {
            struct pose root;
            sequence_root(ADDRESS(f), 0, &root);
            root.xyz[2] = root.xyz[1];
            root.xyz[1] = 0;
            ref owner = component(ADDRESS(f), PART_OBJECT);
            if (owner) {
                int16_t relative[3];
                ApplyMatrixSV(AT(const struct psyq_matrix, owner + 0x3c), root.xyz, relative);
                b->position[0] = (int32_t)((uint32_t)b->position[0] - relative[0]);
                b->position[2] = (int32_t)((uint32_t)b->position[2] - relative[2]);
            }
        }
        actor_shift(f->side, b->position);
    }
    uint32_t row = *AT(const uint8_t, f->rows + crouch);
    if (anim_enqueue(b->animation, f->moves + row * sizeof(struct move), 1)) return 1;
    if (f->flags & 0x1000000) f->flags &= ~0x3200000u;
    f->running = crouch;
    b->step[0] = b->step[2] = 0;
    return 0;
}

ref body_location(int32_t side) {
    struct body *b = &g_bodies[side];
    actor_location(b->actor, ADDRESS(b->angles), b->position, b->root);
    for (int i = 0; i < 3; ++i) b->world[i] = (int32_t)((uint32_t)b->position[i] + b->root[i]);
    return ADDRESS(b->position);
}

static void step_fighter(struct body *b, struct fighter *f) {
    for (int i = 0; i < 3; ++i) b->velocity[i] = b->step[i];
    if (b->brake > 0 && !anim_protected(ADDRESS(b))) {
        int reversed = b->step[2] < 0 && !anim_protected(ADDRESS(b));
        b->step[2] = (int16_t)(b->step[2] + (reversed ? b->brake : -b->brake));
        if (reversed ? b->step[2] > 0 : b->step[2] < 0) b->step[2] = b->brake = 0;
    }
    for (int i = 0; i < 3; ++i) b->old_stride[i] = b->stride[i];
    struct animator *a = port_ram(b->animation);
    const struct pose *current = port_ram(a->displayed);
    b->stride[0] = current->xyz[0];
    b->stride[2] = current->xyz[1];
    if (!g_round_state || !b->animation) return;

    if (a->flags & 0x20) {
        if (a->flags & 0x20000000) a->flags &= ~0x20000000u;
        else {
            b->position[0] = b->root[0];
            b->position[2] = b->root[2];
            actor_shift(f->side, b->position);
        }
        a->flags &= ~0x20u;
        b->old_stride[0] = b->old_stride[1] = b->old_stride[2] = 0;
    }
    if (a->flags & 8) {
        ref move = *AT(const ref, f->command);
        if (*AT(const uint32_t, move) & 0x8000000) f->flags |= 0x400;
    }
}

/* The two fighters, two attached models, then the arena model. A frozen
 * player ends the step immediately. The final positions are always sent. */
void bodies_tick(void) {
    int i;
    for (i = 0; i < 4; ++i) {
        struct body *b = &g_bodies[i];
        if (b->part.index == 4095) continue;
        for (int j = 0; j < 3; ++j) b->angles[j] &= 0xfff;
        if (i < 2) {
            actor_location(b->actor, ADDRESS(b->angles), b->position, b->root);
            if (g_fighters[i].flags & 2) break;
            step_fighter(b, &g_fighters[i]);
        } else {
            const struct body *holder = &g_bodies[i - 2];
            for (int j = 0; j < 3; ++j) {
                b->angles[j] = holder->angles[j];
                b->position[j] = holder->position[j];
            }
        }
        actor_set(b->actor, b->angles, b->position);
    }
    if (i == 4) {
        arena_frame(ADDRESS(&g_bodies[4]));
        if (g_round_state) resolve_pair(ADDRESS(&g_bodies[0]), ADDRESS(&g_bodies[1]));
    }
    for (i = 0; i < 2; ++i) actor_set(g_bodies[i].actor, g_bodies[i].angles, g_bodies[i].position);
}

void body_add_yaw(int32_t side, int32_t amount) {
    g_bodies[side].angles[1] += amount;
}

void body_wrap_yaw(int32_t side, int32_t other) {
    body_bearing(side, other);
    g_bodies[side].angles[1] &= 4095;
}

void swap_axes(ref fighter, ref body) {
    if (AT(const struct fighter, fighter)->flags & 0x1000) {
        int16_t *v = AT(struct body, body)->velocity;
        int16_t t = v[0];
        v[0] = v[2];
        v[2] = t;
    }
}

/* The three individual pose commands in this build pass the address of
 * the animation slot, then read the displayed frame via the slot itself. */
static void body_pose(int slot, int index, int how, int frame) {
    struct body *b = &g_bodies[slot];
    ref at = ADDRESS(&b->animation);
    if (!how) anim_frame(at, index, frame);
    else if (how < 0) anim_first(at, index);
    else anim_last(at, index);
    actor_frame(b->actor, AT(const struct animator, b->animation)->displayed);
}

void body_pose_first(int32_t slot, int32_t index) { body_pose(slot, index, -1, 0); }
void body_pose_last(int32_t slot, int32_t index) { body_pose(slot, index, 1, 0); }
void body_pose_at(int32_t slot, int32_t index, int32_t frame) { body_pose(slot, index, 0, frame); }
