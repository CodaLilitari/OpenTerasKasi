#include "commands.h"
#include "player.h"
#include "position.h"
#include "animation.h"
#include "body.h"
#include "library.h"
#include "scene.h"
#include "port_names.h"
#include <string.h>
#ifndef SPY_REPLAY
#include "roster_api.h"
#endif

void take_moves(ref fighter) {
    const struct fighter *f = AT(const struct fighter, fighter);
    ref model = component(fighter, PART_MODEL);
    struct move *m = AT(struct move, f->moves);
    m[0].duration = m[1].duration = -1;
    for (int i = 0; i < (int32_t)f->move_count; ++i) {
        if (m[i].name[0] == '_') {
            uint32_t scale = *AT(const uint32_t, model + 0x30);
            m[i].step = (int16_t)((int32_t)(m[i].step * scale) >> 12);
        }
    }
}

int32_t count_moves(ref fighter, uint32_t flags, int32_t count) {
    const struct move *m = AT(const struct move, AT(const struct fighter, fighter)->moves);
    int32_t total = 0;
    for (int32_t i = 0; i < count; ++i) total += (m[i].flags & flags) != 0;
    return total;
}

void take_commands(ref fighter) {
    struct command *c = AT(struct command, AT(const struct fighter, fighter)->commands);
    const struct command *prev = NULL;
    while (c->count != -1) {
        c->count = (int16_t)strlen(c->keys);
        if (c->count < 0 || (prev && (c->count < prev->count ||
                (c->count == prev->count && strcmp(c->keys, prev->keys) < 0)))) {
            bios_exit(1);
            return;
        }
        prev = c++;
    }
}

void take_combos(ref fighter) {
#ifndef SPY_REPLAY
    motk_moves_prepare_computer(fighter);
#endif
    const struct fighter *f = AT(const struct fighter, fighter);
    const struct combination *combos = AT(const struct combination, f->combos);
    const struct command *commands = AT(const struct command, f->commands);
    for (int32_t i = 0; i < (int32_t)f->combo_count; ++i) {
        struct combo_step *steps = AT(struct combo_step, combos[i].steps);
        for (int32_t j = 0; j < combos[i].count; ++j) {
            struct combo_step *s = &steps[j];
            if (s->command == -1) continue;
            const struct command *c = commands;
            while (c->count != -1) {
                if (c->move == (int16_t)s->move && ((c->flags & 0x1000000) || c->after == s->after)) break;
                ++c;
            }
            if (c->count == -1) {
                bios_exit(1);
                return;
            }
            s->command = (int16_t)(c - commands);
            s->length = (int16_t)strlen(c->keys);
        }
    }
}

int32_t lowest_bit(uint32_t word) {
    if (!word) return 0;
    int32_t position = 1;
    while (!(word & 1u)) { ++position; word >>= 1; }
    return position;
}
int32_t first_button(uint32_t buttons) { return lowest_bit(buttons & 0xffffu); }

/* The table starts at bit 15. Multiple buttons in one frame are joined
 * with +, while the next frame's notation follows without a separator. */
static size_t length_up_to(const char *s, size_t limit) {
    size_t n = 0;
    while (n < limit && s[n]) ++n;
    return n;
}

static void append(char *out, size_t capacity, const char *s, size_t limit) {
    size_t used = length_up_to(out, capacity);
    if (used >= capacity) return;
    size_t room = capacity - used - 1;
    size_t n = length_up_to(s, limit < room ? limit : room);
    memcpy(out + used, s, n);
    out[used + n] = 0;
}

static void chord(char out[36], uint32_t buttons) {
    while (buttons) {
        int pos = first_button(buttons);
        if (!pos) break;
        append(out, 36, AT(const char, g_control_names[16 - pos]), 36);
        buttons &= buttons - 1;
        if (buttons) append(out, 36, "+", 1);
    }
}

void record_down(ref fighter, ref pad) {
    struct fighter *f = AT(struct fighter, fighter);
    char text[36] = {0};
    chord(text, AT(const struct pad_edges, pad)->down & 0xffffu);
    memcpy(f->holding, text, sizeof f->holding);
}

void record_pressed(ref fighter, ref pad) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct pad_edges *p = AT(const struct pad_edges, pad);
    size_t before = length_up_to(f->presses, sizeof f->presses);
    if (before >= 31) return;
    char prefix[36] = {0}, text[36] = {0};
    uint32_t keys = p->pressed & 0xffff;
    if (keys & 0xf000) {
        uint32_t arrows = (keys | p->down) & 0xf000;
        static const uint16_t pairs[4] = {0x9000, 0x3000, 0xc000, 0x6000};
        for (int i = 0; i < 4; ++i) {
            if ((arrows & pairs[i]) != pairs[i]) continue;
            append(i < 2 ? text : prefix, 36, &"QWZX"[i], 1);
            arrows ^= pairs[i];
        }
        keys |= arrows;
    }
    chord(text, keys);
    size_t n = strlen(text);
    if (n < 4) {
        if ((!strcmp(prefix, "X") && !strcmp(text, ">+V")) ||
            (!strcmp(prefix, "Z") && !strcmp(text, "V+<"))) text[0] = 0;
    } else if ((!strcmp(prefix, "X") && !strcmp(text + n - 4, "+>+V")) ||
               (!strcmp(prefix, "Z") && !strcmp(text + n - 4, "+V+<"))) {
        append(prefix, sizeof prefix, "+", 1);
        append(prefix, sizeof prefix, text, n - 4);
        text[0] = 0;
    }
    /* One byte for the terminator, even when the newest chord fills
     * the last column. The held chord is rewritten on each new frame. */
    char *out = (char *)f->all_bytes + offsetof(struct fighter, presses);
    append(out, 64, prefix, sizeof prefix);
    append(out, 64, text, 32 - before);
}

uint32_t elapsed_stamp(uint32_t previous, uint32_t limit) {
    return previous && g_clock - previous <= limit ? 0 : g_clock;
}

static void buttons(struct pad_edges *p, struct fighter *f) {
    const struct animator *a = AT(const struct animator, component(ADDRESS(f), PART_ANIMATION));
    int32_t at = (a->time >> 12) - (f->window_end - f->cursor);
    if (f->flags & 0x2000000) p->pressed = p->down = 0;
    if ((at < 0 || at > f->cursor) && (f->flags & 0x20000)) {
        if (p->pressed) {
            append((char *)f->all_bytes + offsetof(struct fighter, presses), 64, "SERR", 4);
            f->flags &= ~0x20000u;
            f->cursor = f->window_end = 0;
        }
        f->last_direction = 0;
        f->history[0] += 512;
        return;
    }
    if (p->down) record_down(ADDRESS(f), ADDRESS(p));
    else f->holding[0] = 0;

    if (p->pressed) {
        record_pressed(ADDRESS(f), ADDRESS(p));
        uint32_t now = elapsed_stamp(0, 0);
        f->since = (int32_t)(now - f->history[0]);
        f->history[0] = now;
        if (p->pressed & 0xf000) f->last_direction = p->pressed;
        return;
    }
    if (elapsed_stamp(f->history[0], 4 * 512)) f->last_direction = 0;
    uint32_t reset = elapsed_stamp(f->history[0], 12 * 512);
    if (!reset) return;
    f->history[0] = reset;
    f->since = (int32_t)reset;
    f->last_direction = 0;
    f->presses[0] = 0;
    f->flags &= ~0x20000u;
    if (f->flags & 0x200000) f->flags |= 0x1000000;
    f->cursor = f->window_end = 0;
    for (unsigned i = 0; i < 16; ++i)
        if (!f->history[i + 1]) f->recorded &= ~(1u << i);
}

void fighter_controls(ref pad, ref fighter) {
    buttons(AT(struct pad_edges, pad), AT(struct fighter, fighter));
#ifndef SPY_REPLAY
    motk_moves_after_pressed(port_cpu, pad, fighter);
#endif
}

uint32_t held_ticks(uint32_t stamp) { return g_clock - stamp; }

void held_buttons(ref pad, ref fighter, uint32_t mask) {
    struct fighter *f = AT(struct fighter, fighter);
    uint32_t held = AT(const struct pad_edges, pad)->down & mask;
    for (int i = 0; i < 16; ++i) {
        uint32_t bit = 1u << i;
        uint32_t *since = &f->history[i + 1];
        if (!(bit & held)) *since = 0;
        else if (!*since) *since = elapsed_stamp(0, 0);
        else if (elapsed_stamp(*since, 6144)) f->recorded |= bit;
    }
}

uint32_t held_for(ref fighter, uint32_t buttons) {
    const struct fighter *f = AT(const struct fighter, fighter);
    for (int i = 0; i < 16; ++i)
        if (buttons & (1u << i)) return held_ticks(f->history[i + 1]);
    return 0;
}

/* Chained commands may share the tail of an earlier input. The first
 * eligible suffix wins, in the fighter's own command order. */
int32_t keep_suffix(ref owner, ref fighter) {
    (void)owner;
    struct fighter *f = AT(struct fighter, fighter);
    size_t used = strlen(f->presses);
    for (const struct command *c = AT(const struct command, f->commands); c->count != -1; ++c) {
        if (!(c->flags & 0x200000)) continue;
        size_t n = strlen(c->keys);
        if (n >= used) continue;
        char *tail = f->presses + used - n;
        if (!strcmp(tail, c->keys) && (body_counter(f->side) < 23 || anim_elapsed(fighter) < 6)) {
            memmove(f->presses, tail, n + 1);
            return 1;
        }
    }
    return used < 6;
}

/* OMOV uses the disc grammar and the same marks in the input history.
 * A timing failure, a rejected animation and a consumed command are
 * different outcomes, even if none of them starts a new animation. */
static void mark_input(struct fighter *f, const char *mark) {
    char *text = (char *)f->all_bytes + offsetof(struct fighter, presses);
    append(text, 64, mark, 1);
}

static int start_command(struct fighter *f, const struct command *cmd) {
    uint32_t flags = cmd->flags;
    if (cmd->move == -1) {
        mark_input(f, ".");
        f->flags |= 0x200000;
        return 1;
    }
    ref fighter = ADDRESS(f);
    int started = anim_react(fighter, f->moves + cmd->move * sizeof(struct move), flags & 0x20000, 0);
    if (!started) mark_input(f, "!");
    if (started != 1 && started != -1) return 1;
    mark_input(f, ".");
    f->last_direction = 0;
    f->reaction[2] += cmd->condition[1];
    if (flags & 0x40000) {
        int32_t first, last;
        f->flags |= 0x20000;
        f->cursor = (int16_t)cmd->condition[0];
        frame_range(f->side, cmd->move, &first, &last);
        f->window_end = last;
    }
    f->flags = (f->flags | 0x200000) & ~0x1000000u;
    if (flags & 0x80000) {
        f->flags = (f->flags & ~0x20000u) | 0x2000000;
        f->window_end = f->cursor = 0;
    }
    f->effect_end = cmd->after;
    return 1;
}

int32_t command_attack(ref pad, ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct command *commands = AT(const struct command, f->commands);
    int32_t selection[2], stage;
    match_sides(&selection[0], &selection[1], &stage);
    int alternate = selection[f->side] & 32;
    char *input = (char *)f->all_bytes + offsetof(struct fighter, presses);
    int length = (int)length_up_to(input, 64);
    for (const struct command *c = commands; c->count != -1; ++c) {
        if (c->count != length) continue;
        int order = strcmp(input, c->keys);
        if (order < 0) break;
        if (order) continue;
        uint32_t flags = c->flags;
        if (flags & (alternate ? 0x2000000 : 0x4000000)) continue;
        if (c->earliest || c->latest) {
            int age = f->since / 512;
            if (age < c->earliest || age > c->latest) {
                mark_input(f, "T");
                return 0;
            }
        }
        if ((flags & 0x200000) && (facing_away(fighter) || (f->flags & 0x200000))) continue;
        if (!!(flags & 0x100000) != !!(f->flags & 0x8000)) continue;
        if ((flags & 0x800000) && !(f->flags & 0x80)) continue;
        if ((flags & 0xffff) && !(flags & f->recorded & 0xffff)) continue;
        if ((flags & 0x1000000) && !fighter_skill(f->side) &&
            ((uint32_t)f->running != c->after || anim_elapsed(fighter) >= 7)) {
            input[0] = 'K';
            input[1] = 0;
            continue;
        }
        return start_command(f, c);
    }
    if (!(f->flags & 0x200000)) keep_suffix(pad, fighter);
    length = (int)length_up_to(input, 64);
    if (length > 24 && length < 64) memmove(input, input + length - 24, 25);
    return 0;
}
