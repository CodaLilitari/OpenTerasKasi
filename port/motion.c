/* A sequence owns the compressed clip, and a move can assign it new
 * timing, cues and gameplay. Each animator has one current sequence
 * and a 32-entry circular queue, also used for throws on the other side. */
#include "animation.h"
#include "body.h"
#include "fighter.h"
#include "storage.h"
#include "port_names.h"

enum {
    HOLD_LAST = 0x04000000u, NO_BLEND = 0x10000000u,
    KEEP_ROOT = 0x20000000u, FORCE_KIND = 0x02000000u,
    FIX = 4096, PAUSED = 4, HELD = 8, STARTED = 32, OTHER = 2
};

static struct sequence *sequence(ref value) { return port_ram(value); }
static struct move *action(ref value) { return port_ram(value); }
static struct animator *member(ref item) { return port_ram(component(item, PART_ANIMATION)); }
static int32_t fixed_frame(int32_t frame) { return (int32_t)((uint32_t)frame << 12); }

void anim_init(void) {
    for (unsigned i = 0; i < 5; ++i) {
        struct animator *a = &g_anims[i];
        memset(a, 0, sizeof *a);
        a->part.index = -1;
        a->speed = 7168;
        a->base_speed = FIX;
        a->head = 1;
        a->queued = 1;
        for (int n = 0; n < 32; ++n) a->queue[n] = UINT32_MAX;
        a->control = 0xa0000000;
    }
}

void anim_step_all(void) {
    g_anim_phase[0] = g_anim_phase[1] = 8;
    for (int i = 0; i < 5; ++i) {
        struct animator *a = &g_anims[i];
        if (a->part.index == -1 || (a->flags & PAUSED)) continue;
        anim_step(ADDRESS(a));
        actor_frame(i, a->displayed);
    }
}

static void display(ref animator, int32_t index, int32_t offset, int end) {
    struct animator *a = AT(struct animator, animator);
    a->current = a->sequences + (uint32_t)index * sizeof(struct sequence);
    const struct sequence *seq = sequence(a->current);
    uint32_t at = end ? (uint32_t)seq->last : (uint32_t)seq->first + offset;
    a->time = fixed_frame(at);
    a->displayed = a->frames + at * a->joints;
}
void anim_first(ref animator, int32_t index) { display(animator, index, 0, 0); }
void anim_last(ref animator, int32_t index) { display(animator, index, 0, 1); }
void anim_frame(ref animator, int32_t index, int32_t frame) { display(animator, index, frame, 0); }

void anim_restart(ref item) {
    struct animator *a = member(item);
    const struct sequence *seq = sequence(a->current);
    ref fighter = component(ADDRESS(a), PART_PLAYER);
    a->time = fixed_frame(seq->first);
    move_sound(*AT(const int16_t, fighter + 0x78), 0, (int16_t)action(seq->action)->sounds);
}

ref rival_sequence(ref item, ref move) {
    ref fighter = component(item, PART_PLAYER);
    ref other = *AT(const ref, fighter + 0x14);
    return member(other)->sequences + action(move)->clip * sizeof(struct sequence);
}

void anim_effect(ref item, ref move) {
    ref fighter = component(item, PART_PLAYER);
    if (fighter && move) AT(struct fighter, fighter)->effect = action(move)->effect;
}

int32_t anim_threat(ref item) {
    const struct animator *a = member(item);
    const struct sequence *seq = sequence(a->current);
    const struct move *m = action(seq->action);
    int duration = seq->last - seq->first;
    int start = m->active >> 8;
    int end = duration - (m->active & 255);
    if (m->damage && (uint32_t)(m->reach + 1024) < g_distance) return 255;
    if (!m->damage || start == 255) return a->counter >= 23 ? duration : 6;
    int frame = (a->time >> 12) - seq->first;
    if (frame < start) return start - frame;
    return frame > end ? duration - frame + 6 : frame - end;
}

int32_t anim_protected(ref item) {
    const struct animator *a = member(item);
    const struct sequence *seq = sequence(a->current);
    if (!item || !seq->action) return seq->action;
    const struct move *m = action(a->command);
    int frame = a->time >> 12;
    if (frame < seq->first + (m->window >> 8)) return 1;
    return m->brake < 0 && frame > seq->last + m->brake;
}

static int16_t clip_rate(struct move *m, const struct sequence *seq) {
    if (m->duration < -1) m->duration = -1;
    if (m->duration == -1) return FIX;
    /* Both products are 32-bit before the signed shift and division. */
    int32_t duration = (int32_t)((uint32_t)(m->duration * 15) << 14) >> 12;
    if (!duration) duration = 60 * FIX;
    int32_t distance = (int32_t)((uint32_t)(seq->last - seq->first) << 24);
    return (int16_t)(distance / duration);
}

int32_t anim_enqueue(ref animator, ref move, int32_t replace) {
    struct animator *a = AT(struct animator, animator);
    struct move *m = action(move);
    ref at = a->sequences;
    if (!move) sequence(at)->action = animator + offsetof(struct animator, control);
    else if (m->flags & OTHER) at = rival_sequence(animator, move);
    else at += m->clip * sizeof(struct sequence);
    unsigned next = ((unsigned)a->pending + 1) & 31;
    if (replace) {
        while ((unsigned)a->queued != next) {
            a->queue[a->queued & 31] = UINT32_MAX;
            a->queued = (a->queued - 1u) & 31;
        }
    }
    if (((a->queued + 1u) & 31) == (unsigned)a->pending) {
        game_abort();
        return -1;
    }
    if (a->queue[(a->queued - 1u) & 31] == at) return -1;

    struct sequence *seq = sequence(at);
    if (!move) {
        seq->rate = FIX;
        seq->kind = 0;
    } else {
        seq->rate = clip_rate(m, seq);
        seq->action = move;
        seq->kind = (m->flags & FORCE_KIND) ? 30 : m->kind;
        m->flags &= ~FORCE_KIND;
    }
    a->queue[a->queued & 31] = at;
    a->queued = (a->queued + 1u) & 31;
    return 0;
}

void anim_begin_move(ref animator) {
    struct animator *a = AT(struct animator, animator);
    ref player = component(animator, PART_PLAYER);
    ref move = sequence(a->current)->action;
    if (!player || !move) return;
    struct fighter *f = AT(struct fighter, player);
    struct move *m = action(move);
    if (m->step && !m->twist) body_approach(f->side, m->step, m->brake);
    else body_advance(f->side, m->step, m->brake);
    f->was_running = f->running;
    f->running = m->flags & 1 ? m->alias : m->clip;
    a->running = f->running;
    move_sound(f->side, 0, (int16_t)m->sounds);
    if (m->effect) anim_effect(animator, move);
}

int32_t anim_advance(ref animator, int32_t blend) {
    struct animator *a = AT(struct animator, animator);
    if (a->current && (action(sequence(a->current)->action)->flags & KEEP_ROOT))
        a->flags |= KEEP_ROOT;
    a->flags |= STARTED;
    if (a->pending == a->queued) {
        game_abort();
        return 0;
    }
    if (((a->pending + 1u) & 31) == (unsigned)a->queued && body_rest(a->body)) return 1;
    a->queue[a->pending & 31] = UINT32_MAX;
    a->pending = (a->pending + 1u) & 31;
    a->current = a->queue[a->pending];
    const struct sequence *seq = sequence(a->current);
    a->time = a->decoded = fixed_frame(seq->first);
    a->blend = action(a->command)->blend;
    a->speed = (int32_t)((uint32_t)seq->rate * g_anim_rate) >> 12;
    a->counter = seq->kind;
    a->command = seq->action;
    if ((action(a->command)->flags & NO_BLEND) || !a->blend) blend = 0;
    a->state = 0;
    anim_begin_move(animator);
    return blend ? anim_blend(animator) : anim_step(animator);
}

static ref next_pose(ref animator, struct animator *a, const struct sequence *seq) {
    int32_t first = fixed_frame(seq->first);
    if (a->time < first) return 0;
    if ((a->time >> 12) > seq->last) {
        uint32_t flags = action(seq->action)->flags;
        if (flags & HOLD_LAST) {
            a->time = fixed_frame(seq->last);
            a->flags |= HELD;
        } else if (flags & 0x80000000u) {
            int32_t start = (int32_t)((uint32_t)first + a->time - fixed_frame(seq->last));
            a->time = a->decoded = start > first ? first : start;
        } else return 0;
    }
    ref frame = anim_decode(animator);
    a->time = (int32_t)((uint32_t)a->time + a->speed);
    return frame;
}

int32_t anim_step(ref animator) {
    struct animator *a = AT(struct animator, animator);
    a->flags &= ~HELD;
    if (a->state) return anim_blend_tick(animator);
    const struct sequence *seq = sequence(a->current);
    a->previous = a->displayed;
    ref pose = next_pose(animator, a, seq);

    const struct move *m = action(a->command);
    int extra = m->window & 0xff;
    if (extra && seq->last - extra < (a->time >> 12) && a->counter >= 23) {
        a->counter = a->counter == 27 || a->counter == 30 ? 27 : 22;
        if (((a->pending + 1u) & 31) != (unsigned)a->queued) pose = 0;
    }
    if (a->speed > FIX && m->slow) {
        *AT(int32_t, ADDRESS_g_anim_phase + 4u * a->body) = 0;
        a->speed = (int32_t)((uint32_t)a->speed - m->slow);
    }
    if (pose) {
        a->displayed = pose;
        return 1;
    }
    a->state = a->counter = 0;
    return anim_advance(animator, 1) != 0;
}
