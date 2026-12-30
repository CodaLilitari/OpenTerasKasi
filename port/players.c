/* US 29884. Sample both players before the strike test. Training
 * displays the previous contacts and the last 16 command characters. */
#include "reactions.h"
#include "animation.h"
#include "collision.h"
#include "geometry.h"
#include "joints.h"
#include "scene.h"
#include "texture.h"
#include "timers.h"
#include "text.h"
#include "port_names.h"

void replay_input(ref pad, int32_t slot) {
    int next = g_track_state[2];
    if (g_keys[next][0] == -1 || next == g_track_state[1]) {
        scene_tracks_reset();
        return;
    }
    int row = next;
    if (g_keys[next][0] == g_track_state[3]) g_track_state[2] = (next + 1) % 60;
    else row = next ? next - 1 : 59;
    uint32_t pair = g_keys[row][slot + 1];
    struct pad_edges *value = AT(struct pad_edges, pad);
    value->pressed = (int16_t)pair;
    value->down = (int16_t)(pair >> 16);
}

void hits_display(int32_t side) {
    struct hit_history *h = &g_hit_history[side];
    uint32_t age = (g_clock - h->tick) >> 9;
    if (age >= 25) {
        h->count = h->last = h->total = 0;
        h->tags[0] = 0;
        return;
    }
    if (match_mode() != 4) return;
    int light = 128 - 2 * age, colour = h->count < 4;
    int align = side ? 4 : 5, x = side ? 20 : 488;
    const ref font = 0x8008b390u;
    draw_text(4096, light, colour, align, x, 50, font, 0x80018b28u, h->count);
    draw_text(4096, light, colour, align, x, 60, font, 0x80018b34u, h->last);
    draw_text(4096, light, colour, align, x, 70, font, 0x80018b40u, h->total);
    draw_text(4096, light, colour, align, x, 80, font, 0x800aaf88u, ADDRESS(h->tags));
    if (h->count >= 4)
        draw_text(4096, light, 2, align, x, 90, font, h->count < 6 ? 0x80018b5cu : 0x80018b4cu);
}

static void inputs_display(void) {
    const struct fighter *f = &g_fighters[fighter_skill(g_fighters[0].side) != 0];
    int n = 0;
    while (n < 64 && *AT(const char, ADDRESS(f->presses) + n)) ++n;
    struct port_room room = port_room_begin();
    char *line = port_room_for(&room, 256);
    char *dst = line;
    for (int i = n > 16 ? n - 16 : 0; i < n; ++i) {
        int key = *AT(const uint8_t, ADDRESS(f->presses) + i);
        if (key >= 'A' && key <= 'D') {
            const char *colour = AT(const char, 0x800aaef4u + 12 * (key - 'A'));
            for (int j = 0; j < 3; ++j) *dst++ = colour[j];
            *dst++ = key;
            *dst++ = '%';
            *dst++ = 't';
            *dst++ = 'g';
        } else if (key == '<' || key == '>' || key == 'Q' || key == 'W' || key == 'X' || key == 'Z') {
            if (f->mirrored == 1) {
                if (key == '<' || key == '>') key ^= '<' ^ '>';
                else if (key == 'Q' || key == 'W') key ^= 'Q' ^ 'W';
                else key ^= 'X' ^ 'Z';
            }
            *dst++ = key;
        } else if (key == '+' || key == 'U' || key == 'V') {
            *dst++ = key;
        } else if (key != '.' && key != 'L' && key != 'M' && key != 'R' && key != 'S' && key != 'T') {
            /* The US program reads unrecognised symbols from slot zero. */
            char c = *AT(const char, ADDRESS(g_fighters[0].presses) + i);
            if (c) *dst++ = c;
        }
    }
    *dst = 0;
    draw_text(4096, 128, 1, 0, 20, 182, 0x8008b5f4u, ADDRESS(line));
    port_room_end(&room);
}

void stun_bar(int32_t value, int32_t side) {
    ref face = g_scene_layers[6 + side];
    if (g_obscured == 1) return;
    struct quad *q = AT(struct quad, face);
    q->width = side ? -((int32_t)(value * 120u) >> 12) : (int32_t)(value * 15u >> 9);
    quad_place(face, q->corner[0][0], q->corner[0][1], q->corner[0][2]);
}

static void input_tick(struct fighter *f, int slot) {
    uint32_t flags = match_flags();
    unsigned shift = (f->controller & 1) * 16;
    f->sampled[0] = (int32_t)pad_read(f->controller, f->keys, &f->held) >> shift;
    f->sampled[1] = (int32_t)pad_read(f->controller, f->actions, &f->buttons) >> shift;
    g_sample.pressed = f->sampled[0] & 0xffff;
    g_sample.down = f->sampled[1] & 0xffff;
    if (flags & 0x180) {
        if ((g_sample.pressed | g_sample.down) & 0x800) match_set((f->side + 1) * 4096);
        g_sample.down = g_sample.pressed = 0;
    }
    if (g_track_state[4]) replay_input(ADDRESS_g_sample, slot);
    player_tick(ADDRESS_g_sample, ADDRESS(f));
    hits_display(f->side);
    if (g_regeneration == 1 && g_buffer && !(f->flags & 0x2200)) {
        power_add(f->side, 1);
        if (match_mode() == 1) life_add(f->side, 4);
    }
    if ((unsigned)f->running >= 2) look_reset(f->side, f->flags & 0x8000);
}

void players_tick(void) {
    PushMatrix();
    for (int i = 0; i < 2; ++i) {
        struct fighter *f = &g_fighters[i];
        if (f->part.index == -1) continue;
        if (f->flags & 2) {
            if (g_clock < f->safe_until) continue;
            f->flags &= ~2u;
            f->safe_until = 0;
            anim_clear_flag(ADDRESS(f));
        }
        if (!g_skip_player[i]) input_tick(f, i);
    }
    if (match_mode() == 4) inputs_display();
    for (int i = 0; i < 2; ++i) stun_bar(g_fighters[i].reaction[1], i);
    for (int i = 0; i < 2; ++i) {
        power_add(i, g_fighters[i].reaction[2]);
        g_fighters[i].reaction[2] = 0;
    }
    if (!((g_fighters[0].flags | g_fighters[1].flags) & 2)) test_blows();
    PopMatrix();
    if (g_clock >= g_result_until && match_has(0x10000)) {
        match_clear(0x10000);
        g_result_until = 0;
    }
}

ref fighter_controller(int32_t side) { return ADDRESS(&g_fighters[side].controller); }

int32_t fighter_contacts(int32_t side) { return g_fighters[side].hits; }

int32_t fighter_special_hit(int32_t side) {
    const struct fighter *rival = AT(const struct fighter, g_fighters[side].rival);
    const struct move *m = AT(const struct move, *AT(const ref, rival->command));
    return m->response >= 6 && (int32_t)g_fighters[side].hits > 0;
}

int32_t players_ready(void) { return 1; }

int32_t both_life(void) {
    (void)life(0);
    return life(1);
}

int32_t result_query(void) {
    uint32_t flags = match_flags();
    int expired = round_tick();
    int second = both_life();
    if (expired) return second + 1;
    if ((flags & 12) == 12) return 4;
    if (flags & 4) return 5;
    if (flags & 8) return 3;
    if (!life(0)) return second + 7;
    return life(1) ? second : second + 7;
}

int32_t crouch_offset(ref item) {
    const struct fighter *f = AT(const struct fighter, component(item, PART_PLAYER));
    return f && (f->flags & 0x80) ? 800 : 0;
}
