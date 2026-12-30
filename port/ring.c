#include "ring.h"
#include "animation.h"
#include "body.h"
#include "collision.h"
#include "fighter.h"
#include "geometry.h"
#include "joints.h"
#include "port_names.h"

int32_t near_throw_end(ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    const struct fighter *other = AT(const struct fighter, f->rival);
    int32_t move = other->running;
    unsigned base = other->character & 15;
    int32_t frame = anim_position(fighter);
    /* Each fighter's release point, indexed by the thrower's retail
     * template. Both entries for the shared template have the same moves. */
    static const struct { uint8_t move, frame; } end[9][3] = {
        {{79,27}, {126,29}}, {{108,35}, {145,17}}, {{162,118}, {88,34}, {138,79}},
        {{82,34}, {114,98}}, {{86,34}, {130,82}, {133,46}}, {{79,27}, {93,34}},
        {{79,27}, {126,29}}, {{90,34}, {131,29}}, {{152,59}}
    };
    if (base >= 9) return 0;
    for (int i = 0; i < 3 && end[base][i].move; ++i)
        if (move == end[base][i].move && frame >= end[base][i].frame) return 1;
    return 0;
}

void scale_step(int16_t step[3], int32_t amount) {
    for (int i = 0; i < 3; ++i)
        step[i] = (int16_t)((int32_t)((uint32_t)amount * step[i]) >> 12);
}

int32_t radius3(const int32_t v[3]) {
    uint32_t sum = 0;
    for (int i = 0; i < 3; ++i) sum += (uint32_t)v[i] * v[i];
    return SquareRoot0((int32_t)sum);
}

int32_t unit_vector(const int32_t in[3], int32_t out[3]) {
    int scale = 1;
    for (int i = 0; i < 3; ++i) {
        int32_t mag = in[i] < 0 ? (int32_t)(0u - in[i]) : in[i];
        if (mag > 8192) scale = 2;
    }
    struct psyq_vector v = {in[0] / scale, in[1] / scale, in[2] / scale, 0}, u;
    int32_t length = VectorNormal(&v, &u);
    out[0] = u.x;
    out[1] = u.y;
    out[2] = u.z;
    return length;
}

void ring_bounds(int16_t *half, int16_t *round, int32_t arena) {
    const struct ring *r = &g_rings[arena];
    *half = r->half;
    *round = r->round;
}

void fall_height(int32_t *height, const int32_t at[3]) {
    int32_t first, second, arena;
    match_sides(&first, &second, &arena);
    const struct ring *r = &g_rings[arena];
    *height = r->floor;
    if (at[2] > -1260 && at[2] < 1260) {
        if (arena == 0 && at[0] >= r->half - 1024) *height = -512;
        else if (arena == 7 && at[0] <= 1024 - r->half) *height = -640;
    }
}

static void slow_at_edge(int16_t *step, int32_t outward, int airborne, int exempt) {
    if ((int32_t)((uint32_t)*step * outward) <= 0) return;
    if (airborne) *step = 0;
    else if (!exempt) *step /= 2;
}

static void over_edge(struct fighter *f, int32_t floor) {
    f->ground = floor;
    actor_state(f->side + 2, 1);
}

void keep_in_ring(ref fighter, ref body, int16_t velocity[3]) {
    (void)body;
    struct fighter *f = AT(struct fighter, fighter);
    if (f->flags & 0x2000) return;
    int32_t first, second, arena, floor;
    int16_t half, round;
    match_sides(&first, &second, &arena);
    ring_bounds(&half, &round, arena);
    int32_t inner = (int16_t)(half - 1024);
    fall_height(&floor, port_ram(joint_place(f->side, 0)));
    f->flags &= ~0x100000u;
    int exempt = 0;
    if (f->flags & 0x800) {
        if (!near_throw_end(fighter)) return;
        exempt = 1;
    }
    int airborne = (f->flags & 1) != 0;
    int falling = airborne || f->effect == 0x80033e98u;
    ref check[3] = {0};
    if (f->flags & 0x4000811) check[0] = joint_place(f->side, 0);
    else if (f->flags & 0x400) {
        check[0] = joint_place(f->side, 0);
        check[1] = joint_place(f->side, 8);
    } else {
        for (int i = 0; i < 3; ++i) check[i] = joint_place(f->side, 3 * (i + 1));
    }
    for (int i = 0; i < 3; ++i) {
        const int32_t *at = AT(const int32_t, check[i]);
        if (!at) continue;
        if (round == 1) {
            int32_t radius = radius3(at), out[3];
            if (radius <= inner) continue;
            unit_vector(at, out);
            if (radius - inner > 1024) {
                f->flags |= 0x2000;
                if (falling) over_edge(f, floor);
                else {
                    velocity[0] = (int16_t)(out[0] >> 5);
                    velocity[2] = (int16_t)(out[2] >> 5);
                }
                return;
            }
            f->flags |= 0x100000;
            slow_at_edge(&velocity[0], out[0], airborne, exempt);
            slow_at_edge(&velocity[2], out[2], airborne, exempt);
        } else {
            for (int j = 0; j < 3; j += 2) {
                if (at[j] >= -inner && at[j] <= inner) continue;
                int32_t extra = at[j] < 0 ? at[j] + inner : at[j] - inner;
                if (extra > 1024 || extra < -1024) {
                    f->flags |= 0x2000;
                    if (falling) over_edge(f, floor);
                    else velocity[j] = extra > 0 ? 128 : -128;
                    return;
                }
                f->flags |= 0x100000;
                slow_at_edge(&velocity[j], extra, airborne, exempt);
                if (airborne && j == 2) return;
            }
        }
    }
}

void rotate_steps(ref body) {
    struct body *b = AT(struct body, body);
    struct psyq_matrix *m = AT(struct psyq_matrix, body + 0x14);
    if (b->angles[0] + b->angles[2]) b->angles[0] = b->angles[1] = 0;
    RotMatrix(b->angles, m);
    PushMatrix();
    for (int i = 0; i < 3; ++i) b->local_velocity[i] = b->velocity[i];
    ApplyMatrixSV(m, b->local_velocity, b->velocity);
    for (int i = 0; i < 3; ++i) b->local_stride[i] = b->stride[i];
    ApplyMatrixSV(m, b->local_stride, b->stride);
    PopMatrix();
}

/* Body motion is in world coordinates for travelling moves. For the other
 * moves the animation owns the displacement, so separation goes back into
 * the root pose instead of accumulating on the actor's translation. */
struct motion {
    ref body, player;
    struct body *b;
    struct fighter *f;
    int travels, speed, deflect;
    int32_t predicted[3], toward[3];
    struct psyq_vector direction;
};

static void predict(struct motion *m, int slot) {
    m->b = AT(struct body, m->body);
    m->player = component(m->body, PART_PLAYER);
    m->f = AT(struct fighter, m->player);
    ref command = *AT(const ref, m->f->command);
    m->travels = (*AT(const uint32_t, command) & 0x20000000) != 0;

    struct body *origin = &g_bodies[slot];
    actor_location(origin->actor, ADDRESS(origin->angles), origin->position, origin->root);
    for (int i = 0; i < 3; ++i)
        origin->world[i] = origin->root[i] + (m->travels ? origin->position[i] : 0);

    struct body *b = m->b;
    rotate_steps(m->body);
    if (m->f->flags & 0x1000) {
        int16_t tmp = b->velocity[0];
        b->velocity[0] = b->velocity[2];
        b->velocity[2] = tmp;
    }
    if (anim_protected(m->body)) b->velocity[0] = b->velocity[1] = b->velocity[2] = 0;
    if (!m->travels) {
        for (int i = 0; i < 3; ++i)
            b->velocity[i] = (int16_t)(b->stride[i] - b->old_stride[i]);
        ref model = component(m->body, PART_MODEL);
        scale_step(b->velocity, *AT(const int32_t, model + 0x30));
    }
    const int32_t *start = m->travels ? origin->position : origin->world;
    for (int i = 0; i < 3; ++i) m->predicted[i] = start[i] + b->velocity[i];
}

static void approach(struct motion *m, const struct motion *rival) {
    const int16_t *v = m->b->velocity;
    struct psyq_vector velocity = {v[0], v[1], v[2], 0};
    m->speed = SquareRoot0(VectorNormal(&velocity, &m->direction));
    int32_t difference[3];
    for (int i = 0; i < 3; ++i)
        difference[i] = rival->predicted[i] - m->predicted[i];
    unit_vector(difference, m->toward);
    int32_t dot = (m->direction.x * m->toward[0] + m->direction.y * m->toward[1] +
                   m->direction.z * m->toward[2]) >> 12;
    int32_t angle = dot < 0 ? -(dot & 4095) : dot & 4095;
    m->deflect = angle >= 0 && (angle < 512 || angle > 3584);
}

static void separate_motion(struct motion *m, int32_t overlap, int share) {
    int fast = overlap < m->speed;
    if (m->travels) {
        int32_t x = fast ? m->direction.x : m->toward[0];
        int32_t z = fast ? m->direction.z : m->toward[2];
        int32_t amount = share && !fast ? overlap / 2 : overlap;
        m->b->velocity[0] -= (int32_t)((uint32_t)amount * x) >> 12;
        m->b->velocity[2] -= (int32_t)((uint32_t)amount * z) >> 12;
    } else {
        ref model = component(m->body, PART_MODEL);
        int32_t scale = *AT(const int32_t, model + 0x30);
        if (!scale) return;
        int32_t amount = (int32_t)(((uint32_t)(4096 / scale) << 12) * overlap) >> 12;
        const struct animator *a = AT(const struct animator, m->b->animation);
        AT(struct pose, a->displayed)->xyz[1] -= share && !fast ? amount / 2 : amount;
    }
}

void bump_airborne(ref fighter, ref first, ref second, const int32_t a[3], const int32_t b[3]) {
    const struct fighter *f = AT(const struct fighter, fighter);
    if ((f->flags | AT(const struct fighter, f->rival)->flags) & 0x400) return;
    int air = !!(f->flags & 1);
    struct body *moving = AT(struct body, air ? first : second);
    const int32_t *here = air ? a : b, *there = air ? b : a;
    const int32_t *previous = AT(const int32_t, joint_previous(moving->actor, 0));
    const int32_t *now = AT(const int32_t, joint_place(moving->actor, 0));
    if (previous[1] >= 0) return;
    int32_t away[3] = {here[0] - there[0], now[1], here[2] - there[2]}, direction[3];
    unit_vector(away, direction);
    moving->velocity[0] += direction[0] >> 4;
    moving->velocity[2] += direction[2] >> 4;
}

static void separate_pair(struct motion pair[2]) {
    struct fighter *left = pair[0].f, *right = pair[1].f;
    g_distance = distance3(pair[0].predicted, pair[1].predicted);
    if ((left->flags | right->flags) & 0x800) return; /* scripted throws */
    uint32_t gap = *AT(const uint32_t, left->stats + 0x20) +
                   *AT(const uint32_t, right->stats + 0x20);
    if (g_distance >= gap) {
        left->flags &= ~0x80000u;
        right->flags &= ~0x80000u;
        return;
    }
    left->flags |= 0x80000;
    right->flags |= 0x80000;
    if ((left->flags ^ right->flags) & 1) {
        bump_airborne(pair[0].player, pair[0].body, pair[1].body, pair[0].predicted, pair[1].predicted);
        return;
    }
    int fixed[2] = {(left->flags & 0x100400) && pair[1].travels,
                    (right->flags & 0x100400) && pair[0].travels};
    if (fixed[0] && fixed[1]) fixed[0] = fixed[1] = 0;
    for (int i = 0; i < 2; ++i)
        if (pair[i].deflect && !fixed[i])
            separate_motion(&pair[i], (int32_t)(gap - g_distance), !fixed[1 - i]);
}

void resolve_pair(ref first, ref second) {
    struct motion pair[2] = {0};
    pair[0].body = first;
    pair[1].body = second;
    for (int i = 0; i < 2; ++i) predict(&pair[i], i);
    for (int i = 0; i < 2; ++i) approach(&pair[i], &pair[1 - i]);
    separate_pair(pair);
    for (int i = 0; i < 2; ++i)
        keep_in_ring(pair[i].player, pair[i].body, pair[i].b->velocity);
    for (int i = 0; i < 2; ++i) {
        struct body *b = pair[i].b;
        const struct fighter *f = pair[i].f;
        if (!pair[i].travels) b->velocity[0] = b->velocity[1] = b->velocity[2] = 0;
        for (int j = 0; j < 3; ++j) b->position[j] += b->velocity[j];
        if (b->position[1] < f->ground || (!(f->flags & 1) && !f->falling))
            b->position[1] = f->ground;
        if (b->velocity[0] || b->velocity[1] || b->velocity[2]) {
            joint_clear(f->side, 3, 16);
            joint_clear(f->side, 6, 16);
        }
    }
}
