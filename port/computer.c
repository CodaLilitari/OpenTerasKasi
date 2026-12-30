#include "computer.h"
#include "overlay.h"
#include "library.h"
#include "position.h"
#include "animation.h"
#include "scene.h"
#include "timers.h"
#include "port_names.h"
#include <string.h>

static ref brain_of(ref fighter) { return fighter + 0x17c; }

int32_t ai_count(ref brain) {
    const struct mind *m = AT(const struct mind, brain);
    return (m->end - m->first) & 31;
}

void ai_put(uint32_t buttons, ref brain, int32_t repeats) {
    struct mind *m = AT(struct mind, brain);
    uint32_t cursor = m->end & 31;
    /* An overfull request may touch the empty slots, but it must never
     * publish half a motion to the input reader. */
    while (repeats-- > 0) {
        uint32_t next = (cursor + 1) & 31;
        if (next == m->first) return;
        m->input[cursor] = buttons;
        cursor = next;
    }
    m->end = cursor;
}

uint32_t ai_get(ref brain) {
    struct mind *m = AT(struct mind, brain);
    if (m->first == m->end) return 0;
    uint32_t index = m->first & 31;
    m->first = (index + 1) & 31;
    return m->input[index];
}

void ai_empty(ref brain) {
    struct mind *m = AT(struct mind, brain);
    m->first = m->end = 0;
}

int32_t ai_plan(ref brain, ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    struct mind *m = AT(struct mind, brain_of(fighter));
    if (m->intent < 0 && g_clock >= g_ai_end[f->side]) {
        m->deciding |= 1;
        return ai_attack(brain, fighter);
    }
    if (m->intent > 0) {
        m->deciding |= 0x40;
        return ai_defend(brain, fighter);
    }
    m->deciding |= 0x80;
    return ai_approach(brain, fighter);
}

void computer_turn(ref pad, ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    const struct fighter *other = AT(const struct fighter, f->rival);
    struct pad_edges *keys = AT(struct pad_edges, pad);
    ref brain = brain_of(fighter);
    struct mind *m = AT(struct mind, brain);
    body_root(f->side);
    if (!g_round_state || ((f->flags | other->flags) & 0x200)) {
        keys->pressed = keys->down = 0;
        return;
    }
    if (m->skill == -1) {
        keys->pressed = keys->down = 0;
        m->react = 0;
        return;
    }

    if (body_counter(f->side) >= 23 && m->state < 2) m->deadline += 512;
    if (g_clock >= m->deadline) {
        m->deciding &= 0xe0000000;
        if (!ai_plan(brain, fighter)) ai_wait(g_clock, fighter);
        else if (g_clock >= m->deadline) m->deadline += g_clock + draw_int(10) * 512;
    } else {
        ai_wait(g_clock, fighter);
    }
    uint32_t next = ai_get(brain);
    m->pad.down = (m->pad.down | m->pad.pressed) & next;
    m->pad.pressed = next ^ m->pad.down;
    *keys = m->pad;
}

static int stance(uint32_t flags) {
    if (flags & 0x400) return 2;
    if (flags & 0x80) return 1;
    return flags & 1 ? -1 : 0;
}
static int direction_error(int16_t error) {
    if (error >= 2048) return -(error & 4095);
    if (error <= -2048) return error & 4095;
    return error;
}
static void measure_spacing(struct mind *m, int side) {
    int other = side ^ 1;
    int angle = body_bearing(side, other);
    m->angle = direction_error(angle - body_yaw(side));
    angle = body_bearing(other, side);
    m->opponent_angle = direction_error(angle - body_yaw(other));
    angle = center_bearing(side);
    m->center = direction_error(angle - body_yaw(side));

    m->target = m->intent > 0 ? m->far_range : m->close;
    m->lower = m->target - m->margin;
    m->upper = m->target + m->margin;
    if (g_distance > m->upper) m->distance = g_distance > m->upper * 2u ? 2 : 1;
    else if (g_distance < m->lower) m->distance = g_distance < m->lower / 2u ? -2 : -1;
    else m->distance = 0;
}

/* Finish a random draw before sampling the clock. The order also
 * matters when the two reads are recorded in separate replay events. */
static uint32_t ai_deadline(int delay) {
    return g_clock + delay;
}

/* A signed dwell time records which stance the AI intends to maintain.
 * Bit 1 of the input toggles it. A forced request overrides the random
 * selection, but still consumes the first draw. */
static void choose_stance(ref brain, struct mind *m, int armed, uint32_t odds) {
    int prefer = (uint32_t)draw_int(100) < odds;
    uint32_t force = armed ? 0x80000000u : 0x40000000u;
    int toggle = (prefer != armed) || (m->deciding & force);
    if (toggle) {
        ai_put(2, brain, 1);
        m->deciding &= ~force;
    }
    int want = armed != toggle;
    int duration;
    int span = 100u - odds;
    if ((odds >= 50) == want) duration = draw_int(4 * span) + 20;
    else duration = draw_int(span) >> (toggle ? 1 : 2);
    m->wait = (want ? duration : -duration) * 512;
    int delay = draw_int(4);
    m->deadline = g_clock + (delay + ai_count(brain)) * 512;
}

static void maintain_stance(ref brain, struct mind *m, uint32_t flags, uint32_t odds) {
    int armed = !!(flags & 0x8000);
    if ((!m->wait || (m->deciding & 0xc0000000)) &&
        (m->deciding & 0xe0000000) != 0x20000000) {
        choose_stance(brain, m, armed, odds);
    } else if (m->deadline < g_clock && (armed ? m->wait < 0 : m->wait > 0)) {
        ai_put(2, brain, 1);
        m->wait += m->wait < 0 ? 1 : -1;
        int delay = draw_int(16);
        m->deadline = g_clock + delay + ai_count(brain);
    }
    if (g_distance > 2560 && m->deadline < g_clock && draw_int(20) < m->delay)
        m->deadline = ai_deadline((draw_int(m->delay * 4) + 30) * 512);
}

static void evaluate(struct mind *m, ref brain, const struct fighter *f, const struct fighter *other,
                     const uint32_t *tactics) {
    /* Positive scores favor defense, negative ones an attack. Some events
     * immediately expire the outstanding decision, even when they cancel. */
    int score = !!(other->flags & 0x10);
    if ((int32_t)f->reaction[1] > 2048) ++score;
    if (m->state >= 2) ++score;
    if ((uint32_t)draw_int(100) >= tactics[1]) ++score;
    if (m->intent >= 2) ++score;
    int urgent = (int32_t)f->reaction[0] < 0;
    if (urgent || m->state >= 2) {
        m->deadline = g_clock;
        score += 2;
    }
    if (m->opponent >= 2) --score;
    if (life(other->side) < 1024) --score;
    if ((uint32_t)draw_int(100) < tactics[2]) --score;
    if (g_distance < 1528 && draw_int(100) < m->skill * 8) {
        m->deadline = g_clock;
        --score;
    }
    if ((int32_t)other->reaction[1] > 0) {
        m->deadline = g_clock;
        score -= 2;
    }
    if (m->threat >= 13 && !(m->deciding & 0x20)) {
        m->deadline = g_clock;
        score -= 2;
    }
    if (m->distance < 2 && (f->flags & 0x100)) {
        m->deadline = g_clock;
        ai_put(8192, brain, 1);
        --score;
    }
    score += m->bias;
    if (m->bias || score < -1) m->deadline = g_clock;
    m->intent = score;
    m->bias = 0;

    int skill = m->skill * 4;
    int threshold = ((int32_t)f->reaction[1] >= 1024 || f->reaction[0]) ? 60 : 35;
    m->react = m->skill != 1 && draw_int(100) < skill + threshold;
    if (m->skill >= 2) {
        if (f->running >= 39 && f->running < 57) m->react = draw_int(100) < skill + 60;
        const struct move *move = AT(const struct move, *AT(const ref, other->command));
        if (move->level == 1 && draw_int(100) < skill + 75) ai_put(16384, brain, 1);
    }
    if (urgent) g_ai_end[f->side] = 0;
}

void ai_wait(uint32_t unused, ref fighter) {
    (void)unused;
    const struct fighter *f = AT(const struct fighter, fighter);
    const struct fighter *other = AT(const struct fighter, f->rival);
    ref brain = brain_of(fighter);
    struct mind *m = AT(struct mind, brain);
    const uint32_t *tactics = AT(const uint32_t, m->tactics);
    maintain_stance(brain, m, f->flags, tactics[4]);
    m->state = stance(f->flags);
    m->opponent = stance(other->flags);
    m->threat = anim_threat(f->rival);
    measure_spacing(m, f->side);
    evaluate(m, brain, f, other, tactics);
}

static const struct move *current_move(const struct fighter *f) {
    return (const struct move *)port_ram(*(const ref *)port_ram(f->command));
}

static uint32_t constraints(const struct combo_step *step) {
    uint32_t word;
    memcpy(&word, &step->action, sizeof word);
    return word;
}

static int in_range(unsigned range) {
    switch (range) {
    case 0: return 1;
    case 1: return g_distance <= 1000;
    case 2: return g_distance <= 3000;
    case 3: return g_distance >= 2000;
    case 4: return g_distance >= 3000;
    case 5: return g_distance <= 3500;
    default: return 0;
    }
}

int32_t ai_allowed(uint32_t flags, ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    const struct fighter *other = AT(const struct fighter, f->rival);
    const struct mind *m = AT(const struct mind, brain_of(fighter));
    int cost = (flags >> 10) & 0x1c0;
    if (m->skill < 4 && cost > 64) return 0;
    if (power(f->side) < cost || !in_range((flags >> 19) & 7)) return 0;
    if (!(flags & 0x8000000) && (m->opponent >= 2 || (other->flags & 0x400))) return 0;
    if ((flags & 0x4000000) && (m->opponent != 0 || !(other->flags & 0x401))) return 0;
    if ((flags & 0x2000000) &&
        (m->opponent != -1 || !(other->flags & 1) || !(current_move(other)->flags & 0x40000000))) return 0;
    if ((flags & 0x400000) && life(f->side) > life(f->side ^ 1)) return 0;
    if ((flags & 0x10000000) && f->speed < 3072) return 0;
    return 1;
}

int32_t ai_choose(ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    if (f->deciding & 0xc0000000) return -1;
    int32_t picks[2], arena;
    match_sides(&picks[0], &picks[1], &arena);
    int alternate = (picks[f->side] >> 5) & 1;
    const struct combination *list = AT(const struct combination, f->combos);
    int selection = -1;
    for (int32_t i = 4; i < (int32_t)f->combo_count; ++i) {
        if (list[i].chance & (alternate ? 0x80 : 0x100)) continue;
        const struct combo_step *step = AT(const struct combo_step, list[i].steps);
        if (!ai_allowed(constraints(step), fighter)) continue;
        if (draw_int(100) >= (step->action & 127) || draw_int(100) >= f->skill * 8) continue;
        int weight = draw_int(100);
        const uint32_t *tactics = AT(const uint32_t, f->tactics);
        if ((uint32_t)weight < tactics[3]) continue;
        if (!!(step->action & 128) != !!(f->flags & 0x8000)) {
            if (f->deciding & 0x20000000) continue;
            if ((uint32_t)draw_int(100) >= tactics[1] && g_distance <= 2048) continue;
            f->deciding |= (step->action & 128) ? 0x60000000 : 0xa0000000;
            ai_put(2, brain_of(fighter), 1);
            return -1;
        }
        selection = i;
        if ((uint32_t)draw_int(100) < tactics[3]) break;
    }
    if (selection < 0) f->deciding &= ~0x20000000u;
    return selection;
}

static unsigned recovery(ref fighter, int id, int opener) {
    const struct fighter *f = AT(const struct fighter, fighter);
    int32_t frames = sequence_duration(fighter, id);
    const struct move *moves = AT(const struct move, f->moves);
    if (opener && f->skill >= 1 && f->skill <= 9) frames += g_skill_frames[f->skill];
    return (frames - (moves[id].window & 255)) * 512u;
}

static void face_opponent(const struct fighter *f, const struct mind *m) {
    if (body_counter(f->side) < 26 && m->state <= 0 && (current_move(f)->flags & 0x20000000))
        body_aim(f->side, f->side ^ 1);
}

static void move_cost(const struct fighter *f, const struct combo_step *s) {
    if (s->command == -1) return;
    const struct command *commands = AT(const struct command, f->commands);
    int32_t amount = (int32_t)commands[s->command].condition[1];
    power_set(f->side, power(f->side) + (amount < 3 ? amount : 3));
}

static int room(const struct fighter *f, const struct combo_step *s, int move, int16_t delta[3]) {
    const struct move *moves = AT(const struct move, f->moves);
    adjust_landing(moves[move].reach, constraints(s), 0, delta);
    return step_inside(f->side, delta);
}

enum combo_kind { ATTACK, COUNTER, CHAIN };
static int continue_combo(ref fighter, const struct combination *combo, int first,
                          int16_t delta[3], enum combo_kind kind) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct combo_step *steps = AT(const struct combo_step, combo->steps);
    const struct move *moves = AT(const struct move, f->moves);
    for (int i = first; i < combo->count; ++i) {
        const struct combo_step *s = &steps[i];
        int odds = s->action & 127;
        if (odds < 100) {
            if (draw_int(100) >= odds || draw_int(100) >= f->skill * (kind == ATTACK ? 8 : 16))
                return 0;
            if (kind != ATTACK) {
                delta[2] = -delta[2];
                if (!room(f, s, s->move, delta)) return 0;
            }
        }
        if (kind != ATTACK) f->effect_end = s->after;
        anim_recover(fighter, ADDRESS(&moves[s->move]), 1, 0);
        g_ai_end[f->side] += recovery(fighter, s->move, 0);
        if (kind == ATTACK) f->effect_end = s->after;
        /* Optional moves in the long chain charge the opener again. */
        move_cost(f, kind == CHAIN && odds < 100 ? steps : s);
    }
    return 1;
}

/* A regular attack checks initial clearance by combination number, while
 * a counter uses the actual move and tests each optional continuation. */
static int start_combo(ref fighter, int choice, int counter) {
    if (choice < 0) return 0;
    struct fighter *f = AT(struct fighter, fighter);
    ref brain = brain_of(fighter);
    struct mind *m = AT(struct mind, brain);
    const struct combination *combo = AT(const struct combination, m->combos) + choice;
    const struct combo_step *s = AT(const struct combo_step, combo->steps);
    const struct move *moves = AT(const struct move, f->moves);
    int16_t delta[3] = {0};
    if (!room(f, s, counter ? s->move : choice, delta)) return 0;
    if (!counter) ai_empty(brain);
    if (anim_recover(fighter, ADDRESS(&moves[s->move]), 0, 0) != 1) return 0;
    g_ai_end[f->side] = g_clock + recovery(fighter, s->move, 1);
    f->effect_end = s->after;
    face_opponent(f, m);
    move_cost(f, s);
    f->running = counter ? 0 : s->move;
    m->deciding |= 0x20;
    m->deadline = ai_deadline(draw_int(6) + 7680);
    continue_combo(fighter, combo, 1, delta, counter ? COUNTER : ATTACK);
    if (!counter) m->deciding &= ~0x20000000u;
    return 1;
}

int32_t ai_combo(ref fighter) {
    return start_combo(fighter, ai_choose(fighter), 0);
}

/* The first list holds single reactions. Its entries are indexed a
 * second time by move id, and the first move supplies the recovery time. */
int32_t ai_response(int32_t window, ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    struct mind *m = AT(struct mind, brain_of(fighter));
    const struct move *moves = AT(const struct move, f->moves);
    const struct combination *list = AT(const struct combination, m->combos);
    const struct combo_step *steps = AT(const struct combo_step, list->steps);
    const uint32_t *tactics = AT(const uint32_t, m->tactics);
    int chosen = -1, rank = 255;
    for (int i = 0; i < list->count; ++i) {
        const struct combo_step *s = &steps[i];
        if (!!(s->action & 128) != !!(f->flags & 0x8000)) continue;
        const struct move *move = &moves[s->move];
        int active = move->active >> 8;
        if (g_distance >= (uint32_t)(move->reach + 128) || active >= window) continue;
        if (!ai_allowed(constraints(s), fighter) || draw_int(100) >= (s->action & 127)) continue;
        if (window - active < rank || (uint32_t)draw_int(100) < tactics[3]) {
            rank = window - (int8_t)active;
            chosen = s->move;
        }
    }
    if (chosen == -1 || chosen == f->running) return 0;
    const struct combo_step *s = &steps[chosen];
    int16_t delta[3] = {0};
    if (!room(f, s, chosen, delta) || draw_int(100) >= (s->action & 127)) return 0;
    if (anim_recover(fighter, ADDRESS(&moves[chosen]), 0, 0) != 1) return 0;
    g_ai_end[f->side] = g_clock + recovery(fighter, steps[0].move, 1);
    f->running = chosen;
    f->effect_end = s->after;
    m->deciding |= 0x20;
    m->deadline = ai_deadline(draw_int(16) * 512);
    face_opponent(f, m);
    move_cost(f, s);
    return 1;
}

int32_t ai_counter(int32_t window, ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    const struct move *moves = AT(const struct move, f->moves);
    const struct combination *list = AT(const struct combination, f->combos);
    const uint32_t *tactics = AT(const uint32_t, f->tactics);
    int chosen = -1, rank = 255;
    for (int i = 4; i < (int32_t)f->combo_count; ++i) {
        const struct combo_step *s = AT(const struct combo_step, list[i].steps);
        if (s->after || !!(s->action & 128) != !!(f->flags & 0x8000)) continue;
        const struct move *move = &moves[s->move];
        int active = move->active >> 8;
        if ((g_distance >= (uint32_t)(move->reach + 64) || active >= window) &&
            (move->reach != 0 || move->active != 0xffff)) continue;
        if (draw_int(100) >= (s->action & 127) || draw_int(100) >= f->skill * 8 ||
            !ai_allowed(constraints(s), fighter)) continue;
        if (window - active < rank || (uint32_t)draw_int(100) < tactics[3]) {
            rank = window - (int8_t)active;
            chosen = i;
        }
    }
    return start_combo(fighter, chosen, 1);
}

int32_t ai_chain(int32_t window, ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    struct mind *m = AT(struct mind, brain_of(fighter));
    if (m->skill < 4) return 0;
    const struct combination *list = AT(const struct combination, f->combos);
    const struct combo_step *s = AT(const struct combo_step, list[1].steps);
    if (!!(s->action & 128) != !!(f->flags & 0x8000)) return 0;
    const struct move *move = AT(const struct move, f->moves) + s->move;
    int active = move->active >> 8;
    if (g_distance >= (uint32_t)(move->reach + 64) || active >= window) {
        if (!move->reach) active = -1;
        else active = window;
    }
    /* The opener is the fallback here, even on a missed probability roll.
     * Only an extremely long window can discard it. */
    if (active < window && draw_int(100) < (s->action & 127) &&
        draw_int(100) < m->skill * 8 && ai_allowed(constraints(s), fighter) &&
        window - active >= 255 && (uint32_t)draw_int(100) >= AT(const uint32_t, m->tactics)[3]) return 0;
    if (anim_recover(fighter, ADDRESS(move), 0, 0) != 1) return 0;
    g_ai_end[f->side] = g_clock + recovery(fighter, s->move, 1);
    move_cost(f, s);
    f->effect_end = s->after;
    int16_t delta[3] = {0};
    if (!room(f, s, s->move, delta)) return 0;
    f->running = s->move;
    m->deciding |= 0x20;
    m->deadline = ai_deadline(draw_int(6) + 12800);
    face_opponent(f, m);
    if (continue_combo(fighter, &list[1], 1, delta, CHAIN) && m->skill >= 7) {
        int next = (bios_rand() & 1) ? 2 : 3;
        if (continue_combo(fighter, &list[next], 0, delta, CHAIN))
            m->deadline += draw_int(6) + 7680;
    }
    return 1;
}

static int try_move(int chance, int skill) {
    return draw_int(100) < chance && draw_int(100) < skill * 16;
}

int32_t ai_pick(int32_t window, ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    if ((f->deciding & 0x20000000) ||
        (!(f->deciding & 0x40000000) && try_move(45, f->skill))) return ai_combo(fighter);
    if (try_move(55, f->skill)) return ai_response(window, fighter);
    if (try_move(45, f->skill)) return ai_counter(window, fighter);
    const struct fighter *other = AT(const struct fighter, f->rival);
    if (try_move(35, f->skill) || (int32_t)other->reaction[1] >= 4095) return ai_chain(window, fighter);
    return 0;
}

enum {
    AI_UP = 4096, AI_FORWARD = 8192, AI_DOWN = 16384, AI_BACK = 32768,
    AI_LEFT = 1, AI_RIGHT = 4
};

uint32_t ai_button(int32_t window, int32_t row, ref unused, ref fighter) {
    (void)unused;
    const struct fighter *f = AT(const struct fighter, fighter);
    ref brain = brain_of(fighter);
    const struct mind *m = AT(const struct mind, brain);
    const uint32_t *tactics = AT(const uint32_t, m->tactics);
    const struct move *moves = AT(const struct move, f->moves);
    const uint8_t *table = AT(const uint8_t, row == 3 ? f->attacks : f->buttons_table) + 4;
    int button = draw_int(4);
    int direction = draw_int(5);
    int rank = 255;
    for (int i = row; i <= (row ? row : 4); i += 2) {
        for (int j = 0; j < 4; ++j) {
            const struct move *move = &moves[table[i * 4 + j]];
            int active = move->active >> 8;
            if (g_distance >= (uint32_t)move->reach || active >= window) continue;
            if (window - active < rank || (uint32_t)draw_int(100) < tactics[3]) {
                rank = window - (int8_t)active;
                direction = i;
                button = j;
            }
        }
    }
    uint32_t keys = direction ? 0x800u << direction : 0;
    if (row == 1 && (uint32_t)draw_int(100) < tactics[2]) {
        keys = m->intent > 0 ? AI_UP : AI_UP | AI_FORWARD;
        int lead = draw_int(8);
        if (lead) {
            ai_put(keys, brain, lead);
            keys = 0;
        }
    }
    keys |= 16u << button;
    face_opponent(f, m);
    ai_put(keys, brain, 1);
    return keys;
}

static void double_tap(ref brain, uint32_t key) {
    ai_put(key, brain, 1);
    ai_put(0, brain, 1);
    ai_put(key, brain, 1);
}

static int forward_combo(ref fighter, const struct fighter *f) {
    body_root(f->side);
    if (!(f->deciding & 0x20000000) &&
        ((f->deciding & 0x40000000) || draw_int(100) >= 85 || draw_int(100) >= f->skill * 8)) return 0;
    ai_put(AI_FORWARD, brain_of(fighter), 1);
    return ai_combo(fighter);
}

int32_t ai_attack(ref brain, ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    const struct fighter *other = AT(const struct fighter, f->rival);
    ref address = brain_of(fighter);
    struct mind *m = AT(struct mind, address);
    const uint32_t *tactics = AT(const uint32_t, m->tactics);
    if (m->state >= 2) {
        ai_recover(brain, fighter);
        return 0;
    }
    int window = anim_threat(f->rival);
    if (m->distance >= 2) {
        if ((uint32_t)draw_int(100) < tactics[2] && forward_combo(fighter, f)) return 1;
        return ai_approach(brain, fighter);
    }
    if (window < 7 && draw_int(100) < 75 && draw_int(100) < 13) {
        ai_defend(brain, fighter);
        return 0;
    }
    int row = 0;
    if (m->opponent == 1 || current_move(other)->level == 1) {
        if (draw_int(100) < 30) {
            m->deciding |= 8;
            row = 3;
        } else {
            m->deciding |= 4;
        }
    }
    if (m->distance < 2 && (f->flags & 0x100) && (uint32_t)draw_int(100) < tactics[2]) {
        int roll = draw_int(100);
        int high = roll < m->skill * 8 || (roll & 1);
        int choose_kick = high != !!(other->flags & 0x80);
        ai_put(AI_FORWARD | (choose_kick ? 64 : 16), address, 1);
        return 1;
    }
    if (m->opponent < 0 && (uint32_t)draw_int(100) < tactics[2]) {
        m->deciding |= 2;
        row = 1;
    }
    if (m->opponent >= 2) {
        int roll = draw_int(100);
        m->deciding |= 0x10;
        int up = g_distance >= (uint32_t)(draw_int(1024) + 512) ||
                 ((uint32_t)draw_int(100) < tactics[1] && (roll & 2));
        ai_put((roll & 1 ? 64 : 16) | (up ? AI_UP : AI_DOWN), address, 1);
        face_opponent(f, m);
        return 1;
    }
    if (g_distance < 1024 && !m->opponent && body_counter(f->side ^ 1) < 23 &&
        draw_int(100) < m->skill * 4 && m->angle > -512 && m->angle < 512) {
        ai_put(bios_rand() & 1 ? 80 : 160, address, 1);
        return 1;
    }
    if (draw_int(100) < m->skill * 4 && ai_button(window, row, brain, fighter)) {
        m->deadline = ai_deadline(draw_int(m->delay * 2) * 512 + 6144);
        return 1;
    }
    if (m->combos && m->opponent < 2 && !m->state && ai_pick(window, fighter)) {
        ai_put(AI_FORWARD, address, 1);
        return 1;
    }
    return 0;
}

static int room_for_step(int side, int lateral, int forward) {
    int16_t delta[3] = {(int16_t)lateral, 0, (int16_t)-forward};
    return step_inside(side, delta);
}

int32_t ai_defend(ref brain, ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    ref address = brain_of(fighter);
    struct mind *m = AT(struct mind, address);
    const uint32_t *tactics = AT(const uint32_t, m->tactics);
    m->deciding |= 0x40;
    if (m->state >= 2) {
        ai_recover(brain, fighter);
        return 0;
    }
    if (f->flags & 0x100000) {
        ai_empty(address);
        int angle = m->center < 0 ? -m->center : m->center;
        if (angle < 512) m->bias = -4;
        if (angle >= 1536) double_tap(address, AI_BACK);
    }
    if ((m->deciding & 0x20000000) && ai_combo(fighter)) return 1;
    int count = 1, side = 0, forward = 0;
    uint32_t keys = AI_BACK;
    switch (tactics[19 + draw_int(10)]) {
    case 0:
        keys = AI_RIGHT;
        side = 2048;
        m->deadline = ai_deadline(draw_int(6) * 512);
        break;
    case 1:
        keys = AI_LEFT;
        side = -2048;
        m->deadline = ai_deadline(draw_int(6) * 512);
        break;
    case 2:
        count = draw_int(10);
        forward = -1800;
        m->deadline = g_clock + count * 512;
        break;
    case 3:
        keys = AI_BACK | AI_DOWN;
        m->deadline = ai_deadline(draw_int(6) * 512);
        break;
    case 4:
        if (room_for_step(f->side, 0, -4500)) {
            double_tap(address, AI_BACK);
            m->deadline = ai_deadline(draw_int(6) * 512);
        }
        return 0;
    default:
        forward = -900;
        break;
    }
    if (room_for_step(f->side, side, forward)) {
        ai_put(keys, address, count);
        m->deadline = g_clock + (ai_count(address) + count) * 512;
    }
    return 0;
}

int32_t ai_approach(ref brain, ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    ref address = brain_of(fighter);
    struct mind *m = AT(struct mind, address);
    const uint32_t *tactics = AT(const uint32_t, m->tactics);
    if (m->state > 0) {
        ai_recover(brain, fighter);
        return 0;
    }
    if ((m->deciding & 0x20000000) && ai_combo(fighter)) return 1;
    int count = draw_int(m->delay * 2);
    count += draw_int(20);
    uint32_t type = draw_int(100) < m->skill * 8 ? tactics[9 + draw_int(10)] : 2;
    if (type < 2) {
        m->deadline = ai_deadline(draw_int(6) * 512);
        if (room_for_step(f->side, type ? -2048 : 2048, 0)) {
            ai_put(type ? AI_LEFT : AI_RIGHT, address, 1);
            m->deadline = g_clock + ai_count(address) * 512;
        }
    } else if (m->distance) {
        int sprint = m->distance > 1 || m->distance < -1 || (uint32_t)draw_int(100) < tactics[3];
        if (m->distance > 0) {
            if (sprint) {
                face_opponent(f, m);
                double_tap(address, AI_FORWARD);
            }
            ai_put(AI_FORWARD, address, count);
        } else if (room_for_step(f->side, 0, -900 * count - (sprint ? 2400 : 0))) {
            if (sprint) double_tap(address, AI_BACK);
            else ai_put(AI_BACK, address, count);
        }
        m->deadline = g_clock + ai_count(address) + count * 512;
    }
    return 0;
}

void ai_recover(ref brain, ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    if (g_clock < f->recover_at) return;
    ref address = brain_of(fighter);
    const struct mind *m = AT(const struct mind, address);
    const uint32_t *tactics = AT(const uint32_t, m->tactics);
    int x = 0, forward = 0;
    uint32_t keys = AI_UP;
    if (f->flags & 0x4000000) {
        int roll = draw_int(100);
        if (roll < m->skill * 4) {
            keys = (roll & 1) ? AI_RIGHT : AI_LEFT;
            x = (roll & 1) ? 1024 : -1024;
        }
    } else if (m->distance <= 0 && ((uint32_t)draw_int(100) < tactics[2] || m->intent < 0)) {
        const struct fighter *other = AT(const struct fighter, f->rival);
        int roll = draw_int(100);
        int high = (roll < m->skill * 16 || (roll & 1)) != !!(other->flags & 0x80);
        if (f->flags & 0x8000) keys = high ? AI_DOWN | 64 : 64;
        else keys = high ? 64 : 32;
    } else {
        int far = m->distance > 0;
        int direction = far ? draw_int(5) : ((m->opponent_angle + 512) & 4095) >> 10;
        switch (direction) {
        case 0: keys = AI_BACK; forward = -2048; break;
        case 1: keys = AI_RIGHT; x = 2048; break;
        case 2: keys = AI_FORWARD; forward = far ? 1024 : 2048; break;
        case 3: keys = AI_LEFT; x = -2048; break;
        }
        if (!far && (uint32_t)draw_int(100) < tactics[3] && draw_int(100) < m->skill * 8)
            keys = AI_UP;
    }
    if (!room_for_step(f->side, x, forward)) keys = AI_UP;
    ai_empty(address);
    ai_put(keys, address, 1);
    ai_wait(brain, fighter);
}

/* Practice input notation. A plus joins simultaneous inputs. Interrupts
 * between the prefix and the final button are measured in fighter frames. */
static uint32_t motion_button(char mark) {
    switch (mark) {
    case '<': return AI_BACK;
    case '>': return AI_FORWARD;
    case 'V': return AI_DOWN;
    case 'A': return 64;
    case 'B': return 32;
    case 'C': return 128;
    case 'D': return 16;
    case '+': return UINT32_MAX;
    default: return 0;
    }
}

static int enqueue(ref brain, uint32_t mask, int frames) {
    int before = ai_count(brain);
    ai_put(mask, brain, frames);
    return before != ai_count(brain);
}

int32_t ai_perform(ref previous, ref step, ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    const struct combo_step *s = AT(const struct combo_step, step);
    const struct combo_step *prior = AT(const struct combo_step, previous);
    if (s->command < 0 || s->length < 1 || s->length > 32) return 0;
    const struct command *cmd = AT(const struct command, f->commands) + s->command;
    int start = prior ? prior->length : 0;
    if (start < 0 || start >= 32) return 0;
    ref brain = brain_of(fighter);
    uint32_t hold = cmd->flags & 0xffff;
    uint32_t modifier = (cmd->flags >> 9) & AI_DOWN;
    if (!enqueue(brain, 0, 3)) return 0;
    if (hold && !enqueue(brain, hold, 12)) return 0;
    int end = s->length - 1;
    uint32_t keys = motion_button(cmd->keys[start]);
    while (start < end) {
        if (cmd->keys[start + 1] == '+') {
            start += 2;
            if (start >= 32) return 0;
            keys |= motion_button(cmd->keys[start]);
        } else {
            if (!enqueue(brain, keys | modifier, 1)) return 0;
            keys = motion_button(cmd->keys[++start]);
        }
    }
    if (!enqueue(brain, modifier, cmd->earliest + 3)) return 0;
    return enqueue(brain, motion_button(cmd->keys[end]) | modifier, 1);
}
