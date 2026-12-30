/* Move and particle tuning left in the US build, 80030750..80033b0b.
 * These pages have no normal menu route. Their old drawing loops have
 * no side effects, but the cursors, edits and preview sounds do. */
#include "editor.h"
#include "animation.h"
#include "collision.h"
#include "position.h"
#include "scene.h"
#include "selection.h"
#include "sound.h"
#include "port_names.h"
#include <string.h>

static struct move *entry(ref item, int id) {
    const struct fighter *f = AT(const struct fighter, item);
    return AT(struct move, f->moves) + id;
}

static int bound(int v, int low, int high) {
    return v < low ? low : v > high ? high : v;
}

static int adjustment(uint32_t keys) {
    return keys & 0x4000 ? -1 : (keys & 0x1000) != 0;
}

static int navigate(uint32_t keys, int value, int low, int high) {
    return bound(value + !!(keys & 8) - !!(keys & 4), low, high);
}

static int field(uint32_t keys, int32_t *row, int32_t *cursor, int first, int last, int offset) {
    *cursor = *row > offset ? *row - offset : 0;
    if (++g_edit_blink >= 6) g_edit_blink = 0;
    *row = navigate(keys, *row, first, last);
    return *row;
}

void edit_trim(uint32_t keys, ref item, int32_t id) {
    if ((keys & 0xa0) == 0x20) {
        int change = keys & 8 ? -1 : !!(keys & 4);
        if (change) trim_end(item, id, 0, change);
    }
}

static void mark(int row, char c) {
    char *line = g_edit_marks[row];
    /* Leave room for the terminator, even on an overlong sequence. */
    for (int i = 0; i < 63; ++i) if (!line[i]) {
        line[i] = c;
        line[i + 1] = 0;
        break;
    }
}

int32_t edit_survey(uint32_t keys, ref item, int32_t id) {
    const struct fighter *f = AT(const struct fighter, item);
    const struct animator *a = AT(const struct animator, component(item, PART_ANIMATION));
    const struct body *body = AT(const struct body, component(item, PART_BODY));
    int32_t first, last;
    frame_range(f->side, id, &first, &last);
    if ((keys & 0x80) || g_surveyed_move != id) {
        g_first_active = 255;
        g_edit_elapsed = g_last_active = g_farthest_joint = 0;
        g_surveyed_move = id;
        for (int i = 0; i < 4; ++i) g_edit_marks[i][0] = 0;
    }
    unsigned frame = (unsigned)(a->time >> 12);
    if (frame >= (unsigned)first && frame <= (unsigned)last) {
        ++g_edit_elapsed;
        int n = 0;
        while (n < 64 && g_edit_marks[1][n]) ++n;
        if (n < 64 && !a->state) {
            int hit = f->flags & 0x10000;
            if (hit && n < g_first_active) g_first_active = n;
            if (hit && n > g_last_active) g_last_active = n;
            mark(0, a->speed >= 4096 ? '+' : a->speed == 4095 ? ' ' : '-');
            mark(1, hit ? 'H' : '-');
            mark(2, a->counter < 25 ? 'D' : '-');
            mark(3, body->step[2] > 0 ? '+' : body->step[2] == 0 ? ' ' : '-');
        }
    }
    struct move *m = entry(item, id);
    m->active = (uint16_t)(g_first_active * 256 | ((g_edit_elapsed - g_last_active - 1) & 255));
    m->reach = (int16_t)g_farthest_joint;
    return id;
}

void edit_window(uint32_t keys, ref item, int32_t id) {
    int32_t first, last;
    frame_range(AT(const struct fighter, item)->side, id, &first, &last);
    struct move *m = entry(item, id);
    int d = adjustment(keys);
    int choice = field(keys, &g_edit_window, &g_window_cursor, 1, 5, 0);
    if (choice == 1) m->kind = (uint8_t)bound(m->kind + d, 0, 255);
    if (choice == 3 || choice == 4) {
        unsigned shift = choice == 3 ? 0 : 8;
        int value = (uint8_t)(m->window >> shift) + d;
        limit_value(&value, 0, last - first);
        m->window = (uint16_t)((m->window & ~(255u << shift)) | (uint8_t)value << shift);
    }
}

void edit_combat(uint32_t keys, ref item, int32_t id) {
    struct move *m = entry(item, id);
    int d = adjustment(keys);
    int choice = field(keys, &g_edit_combat, &g_combat_cursor, 1, 8, 0);
    switch (choice) {
    case 1: m->damage = (uint8_t)bound(m->damage + d, -127, 127); break;
    case 2: m->impact = (int16_t)bound(m->impact + d, 0, 64); break;
    case 3: m->hit_sound = (int16_t)bound(m->hit_sound + d, -1, 78); break;
    case 4: m->level = (uint8_t)bound(m->level + d, 0, 6); break;
    case 5: m->response = (int16_t)bound(m->response + d, -1, 23); break;
    case 6:
    case 7: {
        const struct fighter *f = AT(const struct fighter, item);
        int shift = choice == 6 ? 8 : 0;
        int cue = (int8_t)((m->sounds >> shift) + d);
        cue = bound(cue, -6, fighter_sound_count(f->character) + 7);
        m->sounds = (uint16_t)((m->sounds & ~(255u << shift)) | (uint8_t)cue << shift);
        if (cue && d) move_sound(f->side, choice == 7, (int16_t)m->sounds);
        break;
    }
    }
}

void edit_flag(uint32_t keys, ref item, int32_t id) {
    int bit = field(keys, &g_edit_flag, &g_flag_cursor, 0, 5, 0);
    uint32_t mask = g_edit_masks[bit];
    struct move *m = entry(item, id);
    if (adjustment(keys) > 0 && !(m->flags & mask)) m->flags |= mask;
    if (adjustment(keys) < 0 && (m->flags & mask)) m->flags ^= mask;
}

void edit_motion(uint32_t keys, ref item, int32_t id) {
    struct move *m = entry(item, id);
    int d = adjustment(keys);
    switch (field(keys, &g_edit_motion, &g_motion_cursor, 1, 8, 1)) {
    case 1: m->duration = (int16_t)bound(m->duration + d * 16, -1, 4095); break;
    case 2: m->slow = (int16_t)bound(m->slow + d * 16, 0, 1024); break;
    case 3: m->step = (int16_t)bound(m->step + d * 4, -512, 512); break;
    case 4: m->brake = (int8_t)bound(m->brake + d, -64, 128); break;
    case 5: m->push = (int16_t)bound(m->push + d * 4, -512, 512); break;
    case 6: m->friction = (uint8_t)bound(m->friction + d, 0, 128); break;
    case 7: m->blend = (uint8_t)bound(m->blend + d, 0, 32); break;
    case 8: m->twist = (int16_t)bound(m->twist + d * 512, -2048, 2048); break;
    }
}

static void edit_effect(struct particle_spec *p, int row, int d) {
    switch (row) {
    case 1: p->shade = bound(p->shade + d, 0, 255); break;
    case 2: p->fade = bound(p->fade + d, -255, 255); break;
    case 3: p->change = bound(p->change + d, -255, 255); break;
    case 4: p->shade_limit = bound(p->shade_limit + d, -255, 255); break;
    case 5: p->scale = bound(p->scale + d * 32, 0, 16384); break;
    case 6: p->growth = bound(p->growth + d * 8, -16384, 16384); break;
    case 7: p->mode = bound(p->mode + d, -16384, 16384); break;
    case 8: p->scale_limit = bound(p->scale_limit + d * 32, -16384, 16384); break;
    case 9: p->type = bound(p->type + d, 0, 53); break;
    case 10: p->delay = bound(p->delay + d, 0, 255); break;
    case 11: case 13:
        p->speed[row - 11] = (int16_t)bound(p->speed[row - 11] + d, -512, 512);
        break;
    case 12: {
        int y = p->speed[1];
        if (y < -256 || y > 256) d *= 128;
        p->speed[1] = (int16_t)bound(y + d, -32768, 32768);
        break;
    }
    case 14: case 15: case 16:
        p->acceleration[row - 14] = (int16_t)bound(p->acceleration[row - 14] + d, -512, 512);
        break;
    }
}

void edit_particles(uint32_t keys) {
    g_particle_cursor = 16;
    if ((unsigned)g_edit_bank <= 1) {
        int base = g_edit_bank * 8;
        field(keys, &g_edit_parameter, &g_particle_cursor, base + 1, base + 8, 1);
    }
    if (keys & 0x80) {
        g_edit_particle = navigate(keys, g_edit_particle, 0, 15);
        return;
    }
    if (keys & 0x20) {
        if ((unsigned)g_edit_particle < 16) {
            if (keys & 4) g_edit_particles[g_edit_particle] = g_edit_copy;
            else if (keys & 8) g_edit_copy = g_edit_particles[g_edit_particle];
        }
        return;
    }
    g_edit_particle = bound(g_edit_particle, 0, 15);
    struct particle_spec *p = &g_edit_particles[g_edit_particle];
    if (keys & 2) {
        g_edit_bank ^= 1;
        g_edit_parameter = g_edit_bank * 8 + 3;
    }
    if (keys & 0x100) *p = g_edit_default;
    edit_effect(p, g_edit_parameter, adjustment(keys));
    if (keys & 1) g_particle_cursor = 16;
    if (keys & 0x800) {
        /* Zero means unused. The live effect numbers are zero-based. */
        for (int i = 0; i < 16; ++i) {
            p = &g_edit_particles[i];
            if (!p->type) continue;
            --p->type;
            particles(ADDRESS(p), 1, ADDRESS_g_edit_origin, 0);
            ++p->type;
        }
    }
}

static void choose_move(int side, int step) {
    int32_t first, last;
    /* Skip empty sequences. Don't walk off either end of the clip table. */
    while (step > 0 ? g_edit_move < 255 : g_edit_move > 0) {
        g_edit_move += step;
        frame_range(side, g_edit_move, &first, &last);
        if (step < 0) body_aim(side, side ^ 1);
        if (first) break;
    }
}

static void preview(ref item, struct fighter *f, uint32_t keys) {
    if (g_edit_stance == 1) f->flags ^= 0x80;
    const uint8_t *rows = AT(const uint8_t, f->rows);
    if (keys & 0xa000) {
        int block = keys & 0x2000 ? 2 : 3;
        if (anim_defend(item, ADDRESS(entry(item, rows[block])))) f->running = block;
    } else if (keys & 0x800) {
        const int32_t *start = AT(const int32_t, body_location(f->side));
        if (anim_force(item, ADDRESS(entry(item, g_edit_move)), 0, 0)) {
            memcpy(g_distance_origin, start, 3 * sizeof *start);
            g_farthest_joint = 0;
            f->running = g_edit_move;
            body_aim(f->side, f->side ^ 1);
        }
    } else if (anim_priority(item, ADDRESS(entry(item, rows[g_edit_stance])), 22, 1, 1)) {
        body_step(f->side, 0, 0, 0);
        f->running = g_edit_stance;
    }
}

void move_editor(ref unused, ref item) {
    (void)unused;
    struct fighter *f = AT(struct fighter, item);
    const struct animator *a = AT(const struct animator, component(item, PART_ANIMATION));
    uint32_t keys = pad_read(0, (uint32_t)-2400, &g_previous_pad);
    uint32_t once = pad_read(0, (uint32_t)-2432, &g_edit_pad);
    if ((keys & 12) == 12) {
        match_clear(2048);
        f->flags &= ~4u;
        sound_play(0, 25, 0, 0);
        scene_visibility(0);
        return;
    }
    match_set(2048);
    if (keys & 0x40) { ++g_edit_page; sound_play(0, 20, 0, 0); }
    if (keys & 0x10) { --g_edit_page; sound_play(0, 20, 0, 0); }
    if (g_edit_page > 8) g_edit_page = 0;
    if (g_edit_page < 0) g_edit_page = 8;
    if (g_edit_page == 8) {
        edit_particles(keys);
        return;
    }
    if (g_edit_page != 7 && a->counter >= 23) return;
    switch (g_edit_page) {
    case 0: edit_motion(keys, item, g_edit_move); break;
    case 1: edit_flag(keys, item, g_edit_move); break;
    case 2: edit_combat(keys, item, g_edit_move); break;
    case 3: edit_window(keys, item, g_edit_move); break;
    case 5:
        edit_trim(keys, item, g_edit_move);
        preview(item, f, keys);
        return;
    case 7: g_edit_move = edit_survey(keys, item, g_edit_move); break;
    default: return;
    }
    if (once & 0x20) ++g_edit_toggle;
    if ((unsigned)g_edit_toggle >= 2) g_edit_toggle = 0;
    g_edit_stance = g_edit_stances[g_edit_toggle];
    if (keys & 1) choose_move(f->side, -1);
    if (keys & 2) choose_move(f->side, 1);
    preview(item, f, keys);
}
