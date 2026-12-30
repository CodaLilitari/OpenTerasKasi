#include "arena.h"
#include "scene.h"
#include "joints.h"
#include "texture.h"
#include "port_names.h"

int32_t particle_count(void) { return (int32_t)((uint32_t)g_particle_counts[0] + g_particle_counts[1]); }

ref particles(ref pattern, int32_t count, ref location, int32_t mirror) {
    const struct particle_spec *row = AT(const struct particle_spec, pattern);
    ref item = 0;
    for (int32_t i = 0; i < count; ++i, ++row) {
        item = effect_make(0, row->type, location);
        if (!item) return 0;
        struct effect *e = AT(struct effect, item);
        struct quad *q = AT(struct quad, e->face);
        if (mirror >= 0) q->flags |= 0x1000;
        e->tick = FUNCTION(particle_tick);
        e->strength = 0;
        e->delay = (int16_t)row->delay;
        for (int j = 0; j < 3; ++j) {
            int sign = mirror && j != 1 ? -1 : 1;
            e->angles[j] = (int16_t)(sign * row->speed[j]);
            e->drag[j] = (int16_t)(sign * row->acceleration[j]);
        }
        if (e->angles[1] < -256 || e->angles[1] > 256) e->flags |= 2;
        if (mirror) q->width = (int16_t)-q->width;
        e->shade = (int16_t)row->shade;
        e->fade = (int16_t)row->fade;
        e->change = (int16_t)row->change;
        e->shade_limit = (int16_t)row->shade_limit;
        e->scale = row->scale;
        e->growth = row->growth;
        e->acceleration = row->mode;
        e->scale_limit = row->scale_limit;
    }
    return item;
}

static void displace(struct effect *e, int32_t dy) {
    struct quad *q = AT(struct quad, e->face);
    int32_t delta[3] = {e->angles[0], dy, e->angles[2]};
    for (int j = 0; j < 3; ++j) {
        if (!delta[j]) continue;
        for (int i = 0; i < 4; ++i) q->corner[i][j] = (int16_t)(q->corner[i][j] + delta[j]);
        e->at[j] = (int32_t)((uint32_t)e->at[j] + delta[j]);
    }
}

void particle_fall(ref effect) {
    struct effect *e = AT(struct effect, effect);
    e->life = (int16_t)(e->life + 81);
    displace(e, (e->angles[1] - ((e->life * 60000) >> 12)) / 60);
}

static int finished(int32_t value, int32_t limit) {
    return limit > 0 ? value >= limit : limit < 0 && value <= (int32_t)(0u - limit);
}

void particle_tick(ref effect) {
    struct effect *e = AT(struct effect, effect);
    struct quad *q = AT(struct quad, e->face);
    int age = e->strength;
    e->strength = (int16_t)(age + 1);
    if (age > 300) effect_discard(effect);

    if (e->flags & 2) {
        particle_fall(effect);
        if (e->at[1] <= 0) {
            e->life = 0;
            e->at[1] = 0;
            for (int i = 0; i < 3; ++i) e->angles[i] -= e->angles[i] / (i == 1 ? 4 : 16);
            if (e->angles[1] < 256) e->angles[1] = 0;
        }
    } else {
        for (int i = 0; i < 3; ++i) e->angles[i] = (int16_t)(e->angles[i] + e->drag[i]);
        displace(e, e->angles[1]);
    }

    int wait = e->delay;
    e->delay = (int16_t)(wait - 1);
    if (wait > 0) {
        q->flags |= 0x40;
        return;
    }
    q->flags &= ~0x40u;
    effect_uv(effect + 0x38, e->face);
    e->scale = (int32_t)((uint32_t)e->scale + e->growth);
    if (e->acceleration >= 0) e->growth = (int32_t)((uint32_t)e->growth + e->acceleration);
    else if (e->acceleration == -1) {
        e->scale = (int32_t)(0u - e->scale);
        e->growth = (int32_t)(0u - e->growth);
    } else if (e->acceleration == -2) q->width = (int16_t)-q->width;
    else if (e->acceleration == -3) q->height = (int16_t)-q->height;
    if (finished(e->scale, e->scale_limit)) effect_discard(effect);

    if (!e->shade) return;
    int dark = e->change == -1 && g_buffer;
    for (int i = 0; i < 3; ++i) q->colour[i] = dark ? 0 : e->shade;
    if (!dark) {
        e->shade = (int16_t)(e->shade + e->fade);
        e->fade = (int16_t)(e->fade + e->change);
    }
    if (finished(e->shade, e->shade_limit)) effect_discard(effect);
}

ref joint_particles(ref pattern, int32_t count, int32_t side, int32_t joint) {
    return particles(pattern, count, joint_place(side, joint), -1);
}
