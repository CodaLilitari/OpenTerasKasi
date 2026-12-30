/* Per-frame callbacks for short-lived marks attached to a joint, the
 * ground, a light, or a point in world coordinates. */
#include "effect_lists.h"
#include "body.h"
#include "arena.h"
#include "light.h"
#include "specials.h"
#include "timers.h"
#include "port_names.h"

void spinning_light(ref item) {
    struct effect *e = AT(struct effect, item);
    for (int k = 0; k < 3; ++k) e->spin[k] = (e->spin[k] + e->step[k]) & 4095;
    light_source(e->source, e->spin);
}

/* The unused focus-plane callback predates numbered cameras. Select
 * the active camera explicitly instead of treating its output as a view. */
void focus_plane(ref item) {
    struct effect *e = AT(struct effect, item);
    struct quad *q = AT(struct quad, e->face);
    int32_t eye[3];
    int16_t focus[3];
    camera_get(g_view, eye, focus);
    for (int k = 0; k < 3; ++k) e->at[k] = focus[k];
    for (int k = 0; k < 4; ++k) {
        q->corner[k][0] = focus[2];
        q->corner[k][1] = focus[1] + (k & 2 ? 1 : -1) * (q->height / 2);
        q->corner[k][2] = focus[0] + (k & 1 ? 1 : -1) * (q->width / 2);
    }
}

void shrinking_mark(ref item) {
    struct effect *e = AT(struct effect, item);
    const int32_t *target = port_ram(e->source);
    e->scale -= 327;
    for (int k = 0; k < 3; ++k) e->at[k] += target[k] < e->at[k] ? -32 : 32;
    e->strength -= 16;
    if (e->strength <= 0 || e->scale < 409) effect_discard(item);
    effect_tick(item);
}

void orbit_mark(ref item) {
    struct effect *e = AT(struct effect, item);
    const int32_t *center = port_ram(e->source);
    int step = e->strength / 8;
    int16_t origin[3] = { 2048 - e->strength - (step < 256 ? 256 : step),
                          g_orbit_origin[1], g_orbit_origin[2] };
    e->strength += step;
    PushMatrix();
    psyq_matrix matrix = {0};
    psyq_vector shift;
    RotMatrix(e->spin, &matrix);
    ApplyMatrix(&matrix, origin, &shift);
    effect_tick(item);
    e->at[0] = center[0] + shift.x;
    e->at[1] = center[1] + shift.y;
    e->at[2] = center[2] + shift.z;
    for (int k = 0; k < 3; ++k) e->spin[k] += e->step[k];
    if (e->strength >= 1792) effect_discard(item);
    PopMatrix();
}

ref panel_create(uint32_t page, int32_t x, int32_t y) {
    ref item = quad_take();
    if (!item) return 0;
    struct quad *q = AT(struct quad, item);
    q->flags |= 2;
    q->width = 256;
    q->height = 180;
    q->page0 = q->page1 = page;
    for (int k = 0; k < 4; ++k) {
        q->corner[k][0] = x + (k & 1 ? q->width : 0);
        q->corner[k][1] = y + (k & 2 ? q->height : 0);
        q->corner[k][2] = 0;
        q->uv[k][0] = k & 1 ? 255 : 0;
        q->uv[k][1] = k & 2 ? 255 : 0;
    }
    return item;
}

int32_t ground_tick(ref item) {
    struct effect *e = AT(struct effect, item);
    struct quad *q = AT(struct quad, e->face);
    const int32_t *point = port_ram(e->source);
    int width = e->life;
    effect_uv(item + 56, e->face);
    for (int k = 0; k < 4; ++k) {
        q->corner[k][0] = point[0] + (k & 1 ? width : -width);
        q->corner[k][1] = 32;
        q->corner[k][2] = point[2] + (k & 2 ? -width : width);
    }
    return point[2] - width;
}

void ground_mark(int32_t side, int32_t width) {
    ref pos = body_location(side);
    ref item = effect_make(0, 43, pos);
    if (!item) return;
    struct effect *e = AT(struct effect, item);
    AT(struct quad, e->face)->flags = 4;
    e->source = pos;
    e->life = width;
    e->tick = FUNCTION(ground_tick);
    g_ground_marks[side] = item;
}

void ground_remove(int32_t side) {
    if (g_ground_marks[side]) effect_discard(g_ground_marks[side]);
}

void expanding_mark(ref item) {
    struct effect *e = AT(struct effect, item);
    for (int k = 0; k < 3; ++k) e->angles[k] -= e->drag[k];
    shift_quad(item, e->angles[0], e->angles[1], e->angles[2]);
    effect_rgb(item, 255, 255, 255);
    e->scale += 409;
    if (e->scale >= 6144) effect_discard(item);
    effect_uv(item + 56, e->face);
}

void flicker_mark(ref item) {
    struct quad *q = AT(struct quad, AT(struct effect, item)->face);
    for (int k = 0; k < 3; ++k) q->colour[k] = draw_int(128) + 128;
}

void launch_mark(ref item, int32_t speed, int32_t turn) {
    struct effect *e = AT(struct effect, item);
    e->strength = 0;
    e->angles[0] = speed * rcos(turn) >> 12;
    int rise = speed * rsin(turn) >> 12;
    e->angles[1] = rise < 0 ? -rise : rise;
    e->angles[2] = speed * rcos(turn) >> 12;
}

void falling_mark(ref item) {
    struct effect *e = AT(struct effect, item);
    struct quad *q = AT(struct quad, e->face);
    particle_fall(item);
    effect_uv(item + 56, e->face);
    e->strength -= 8;
    for (int k = 0; k < 3; ++k) q->colour[k] = e->strength;
    if (e->at[1] < 0 || e->strength < 16) effect_discard(item);
}

void rolling_mark(ref item) {
    struct effect *e = AT(struct effect, item);
    shift_quad(item, e->angles[0], e->angles[1], e->angles[2]);
    spin_quad(item, 24, 0, 36);
    e->scale -= 20;
    if (e->scale <= 0) effect_discard(item);
    effect_uv(item + 56, e->face);
}

void mark_animation(ref item, int32_t type, int32_t start, int32_t end, int32_t rate) {
    struct effect *e = AT(struct effect, item);
    int sheet = type < 25 ? 0 : type < 40 ? 1 : 2;
    int slot = type - (sheet == 0 ? 0 : sheet == 1 ? 25 : 40);
    e->texture = effect_sheet(sheet) + 48 * slot;
    e->phase = start * 4096;
    e->first = start;
    e->last = end;
    e->loops = 0;
    e->rate = rate;
    e->layers |= 1;
    e->mode |= 2;
}
