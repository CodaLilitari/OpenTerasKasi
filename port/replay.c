#include "replay.h"
#include "scene.h"
#include "port_names.h"
#include <string.h>

_Static_assert(sizeof(struct replay_pose) == 84, "replay header stride");
_Static_assert(sizeof(struct fighter) == 672, "saved fighter");
_Static_assert(sizeof(struct animator) == 3152, "saved animation");
_Static_assert(sizeof(struct body) == 228, "saved position");

void replay_save_player(ref from, ref to) {
    memcpy(port_ram(to), port_ram(from), sizeof(struct fighter));
}
void replay_save_anim(ref from, ref to) {
    memcpy(port_ram(to), port_ram(from), sizeof(struct animator));
}
void replay_save_body(ref from, ref to) {
    memcpy(port_ram(to), port_ram(from), sizeof(struct body));
}

void replay_snapshot(ref player, int32_t side, int32_t row) {
    ref anim = component(player, PART_ANIMATION);
    ref body = component(player, PART_BODY);
    replay_save_player(player, ADDRESS(&g_saved_fighter[side][row]));
    replay_save_anim(anim, ADDRESS(&g_saved_animation[side][row]));
    replay_save_body(body, ADDRESS(&g_saved_body[side][row]));
}

void replay_get_player(ref to, ref from) { replay_save_player(from, to); }
void replay_get_anim(ref to, ref from) { replay_save_anim(from, to); }
void replay_get_body(ref to, ref from) { replay_save_body(from, to); }

void replay_restore(ref player, int32_t side, int32_t row) {
    ref anim = component(player, PART_ANIMATION);
    ref body = component(player, PART_BODY);
    replay_get_player(player, ADDRESS(&g_saved_fighter[side][row]));
    replay_get_anim(anim, ADDRESS(&g_saved_animation[side][row]));
    replay_get_body(body, ADDRESS(&g_saved_body[side][row]));
}

/* The playback search reads one timestamp on either side of the ring.
 * Use guest addresses for those reads, never an out-of-range C subscript. */
static struct replay_pose *pose_at(int row) {
    return AT(struct replay_pose, ADDRESS_g_tracks + row * sizeof(struct replay_pose));
}

void replay_record(ref first, ref second) {
    if (match_has(128) || anim_state(first) || anim_state(second)) return;
    const struct fighter *a = AT(struct fighter, first), *b = AT(struct fighter, second);
    int row = g_track_state[0];
    struct replay_pose *p = pose_at(row);
    if (p->action[0] == a->running && p->action[1] == b->running) return;
    g_track_state[0] = row = (row + 1) % 3;
    p = pose_at(row);
    p->time = g_clock >> 9;
    p->action[0] = (int16_t)a->running;
    p->action[1] = (int16_t)b->running;
    for (int i = 0; i < 2; ++i) actor_get(i, p->turn[i], p->position[i]);
    for (int i = 0; i < 2; ++i) memcpy(p->step[i], port_ram(body_steps(i)), 6);
    for (int i = 0; i < 2; ++i) body_get_brake(i, &p->brake[i]);
    p->frame[0] = (int16_t)anim_position(first);
    p->frame[1] = (int16_t)anim_position(second);
    replay_snapshot(first, 0, row);
    replay_snapshot(second, 1, row);
}

void replay_buttons(ref input, int32_t force) {
    if (match_has(128)) return;
    int row = g_track_state[1];
    const int32_t *buttons = AT(int32_t, input);
    int16_t *keys = (int16_t *)&g_keys[row][1];
    if (!force && keys[0] == buttons[0] && keys[1] == buttons[1] &&
        keys[2] == buttons[2] && keys[3] == buttons[3]) return;
    g_track_state[1] = row = (row + 1) % 60;
    g_keys[row][0] = g_clock >> 9;
    keys = (int16_t *)&g_keys[row][1];
    for (int i = 0; i < 4; ++i) keys[i] = (int16_t)buttons[i];
}

static int find_input(int start, int32_t time, int oldest) {
    int next = start;
    do {
        if (oldest ? g_keys[next][0] != -1 : g_keys[next][0] == time) return next;
        next = (next + 1) % 60;
    } while (next != start);
    return -1;
}

void replay_begin(ref first, ref second) {
    int key = find_input((g_track_state[1] + 1) % 60, 0, 1);
    if (key < 0) { scene_tracks_reset(); return; }
    int row = g_track_state[0] - 2;
    uint32_t earliest = g_keys[key][0];
    /* A partial recording may contain no usable keyframe. Never spin
     * forever in the pause menu when a recording was interrupted. */
    for (int i = 0; earliest < pose_at(row)->time; ++i) {
        if (i == 3) { scene_tracks_reset(); return; }
        if (--row <= 0) row = 3;
    }
    if (++row >= 3) row = 0;
    if (row < 0) { scene_tracks_reset(); return; }
    struct replay_pose *p = pose_at(row);
    key = find_input(key, p->time, 0);
    if (key < 0) { scene_tracks_reset(); return; }
    g_track_state[0] = row;
    g_track_state[2] = key;
    g_track_state[3] = p->time - 1;
    ref players[2] = { first, second };
    for (int i = 0; i < 2; ++i) {
        ref moves = AT(struct fighter, players[i])->moves;
        anim_force(players[i], moves + p->action[i] * sizeof(struct move), 0, 0);
        body_position(i, p->position[i][0], p->position[i][1], p->position[i][2]);
        body_face(i, p->turn[i][0], p->turn[i][1], p->turn[i][2]);
    }
    for (int i = 0; i < 2; ++i) body_put_step(i, p->step[i]);
    for (int i = 0; i < 2; ++i) body_brake(i, p->brake[i]);
    for (int i = 0; i < 2; ++i) replay_restore(players[i], i, row);
    match_clear(4);
    match_clear(8);
}
