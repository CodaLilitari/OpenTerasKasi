#include "scene.h"
#include "packets.h"
#include <string.h>
#include "port_names.h"

static struct quad *face_of(ref effect) {
    const struct effect *e = port_ram(effect);
    return port_ram(e->face);
}

void effect_at(ref effect, int32_t x, int32_t y, int32_t z) {
    struct effect *e = port_ram(effect);
    e->at[0] = x;
    e->at[1] = y;
    e->at[2] = z;
}

void effect_colour(ref effect, const uint8_t rgb[3]) {
    struct quad *p = face_of(effect);
    for (int i = 0; i < 3; ++i) p->colour[i] = rgb[i];
}

void quad_hide(ref face) { *AT(uint32_t, face + 0x94) |= 0x40; }
void quad_show(ref face) { *AT(uint32_t, face + 0x94) &= ~0x40u; }
void effect_hide(ref effect) { face_of(effect)->flags |= 0x40; }
void effect_show(ref effect) { face_of(effect)->flags &= ~0x40u; }

void effect_line(ref effect, const int32_t start[3], const int32_t end[3]) {
    struct quad *p = face_of(effect);
    for (int i = 0; i < 3; ++i) p->corner[0][i] = (int16_t)start[i];
    for (int i = 0; i < 3; ++i) p->corner[1][i] = (int16_t)end[i];
}

void effect_center(ref effect, int32_t x, int32_t y, int32_t z) {
    struct quad *p = face_of(effect);
    int32_t w = p->width / 2, h = p->height / 2;
    effect_at(effect, x, y, z);
    for (int i = 0; i < 4; ++i) {
        p->corner[i][0] = (int16_t)z;
        p->corner[i][1] = (int16_t)((uint32_t)y + (i & 2 ? h : -h));
        p->corner[i][2] = (int16_t)((uint32_t)x + (i & 1 ? w : -w));
    }
}

void effect_marker(void) {
    const int16_t *focus = AT(const int16_t, g_camera + 0x24);
    if (g_focus_marker) effect_center(g_focus_marker, focus[0], focus[1], focus[2]);
    else {
        g_focus_marker = effect_make(0, 4, g_camera + 0x24);
        if (!g_focus_marker) return;
        *AT(int16_t, g_focus_marker + 0xd8) = -1;
    }
}

void effect_spot(const int16_t xyz[3], const int16_t colour[3]) {
    if (g_spot) {
        effect_center(g_spot, xyz[0] / 8, xyz[1] / 24, xyz[2] / 8);
        struct quad *p = face_of(g_spot);
        for (int i = 0; i < 3; ++i) p->colour[i] = colour[i] / 16;
    } else {
        g_spot = effect_make(0, 0, ADDRESS(xyz));
        if (!g_spot) return;
        struct effect *e = port_ram(g_spot);
        e->life = -1;
        e->strength = 255;
    }
}

void effect_spot_hide(void) { if (g_spot) effect_hide(g_spot); }

void scene_visibility(int32_t hidden) {
    g_obscured = hidden;
    for (int i = 0; i < 28; ++i) {
        if (hidden) quad_hide(g_scene_layers[i]);
        else quad_show(g_scene_layers[i]);
    }
}

void quad_shade(ref face) {
    struct quad *p = port_ram(face);
    for (int i = 0; i < 2; ++i) SetShadeTex(p->packet[i], 0);
}

void quad_blend(ref face, int32_t mode) {
    struct quad *p = port_ram(face);
    p->page0 = p->page1 = (uint16_t)page_blend(p->page0, mode);
}

void effect_blend(ref effect, int32_t mode) {
    const struct effect *e = port_ram(effect);
    quad_blend(e->face, mode);
}

ref effect_sheet(int32_t index) { return ADDRESS_g_effect_sheet + 1344u * index; }
void quad_discard(ref face) { *AT(uint32_t, face + 0x94) |= 1; }

void effect_discard(ref effect) {
    struct effect *e = port_ram(effect);
    e->flags |= 1;
    quad_discard(e->face);
}

/* The game keeps the newest (last) face. Recycle an older,
 * unpinned one when the free list runs out. */
ref quad_take(void) {
    struct chain *active = &g_quad_lists[g_quad_slot & 1];
    ref face = chain_pop(&g_free_quads);
    if (!face) {
        for (ref at = active->first; at && *AT(ref, at); at = *AT(ref, at)) {
            if (!(AT(struct quad, at)->flags & 0x8000)) {
                face = chain_detach(active, at);
                break;
            }
        }
    }
    if (!face) return 0;
    struct quad *p = port_ram(face);
    for (int i = 0; i < 2; ++i) SetPolyFT4(p->packet[i]);
    p->flags = 0;
    chain_append(active, face);
    return face;
}

ref effect_take(uint32_t flags) {
    struct chain *active = &g_effect_lists[g_effect_slot & 1];
    ref item = chain_pop(&g_free_effects);
    if (!item) item = chain_pop(active);
    if (!item) return 0;
    struct effect *e = port_ram(item);
    e->flags = 0;
    if (flags) {
        e->face = quad_take();
        if (!e->face) {
            chain_append(&g_free_effects, item);
            return 0;
        }
        struct quad *p = port_ram(e->face);
        p->flags = flags;
        if (flags & 0x20)
            for (int i = 0; i < 2; ++i) SetLineF2(p->packet[i]);
    }
    chain_append(active, item);
    e->scale = 4096;
    memset(e->spin, 0, sizeof e->spin);
    memset(e->step, 0, sizeof e->step);
    memset(e->angles, 0, sizeof e->angles);
    struct quad *p = port_ram(e->face);
    for (int i = 0; i < 3; ++i) p->colour[i] = 128;
    e->tick = 0;
    return item;
}

void quad_size(ref face, int32_t w, int32_t h) {
    struct quad *p = port_ram(face);
    p->width = (int16_t)w;
    p->height = (int16_t)h;
}

void quad_place(ref face, int32_t x, int32_t y, int32_t z) {
    struct quad *p = port_ram(face);
    for (int i = 0; i < 4; ++i) {
        p->corner[i][0] = (int16_t)((uint32_t)x + (i & 1 ? p->width : 0));
        p->corner[i][1] = (int16_t)((uint32_t)y + (i & 2 ? p->height : 0));
        p->corner[i][2] = (int16_t)z;
    }
}

void effect_scale(ref effect) {
    struct effect *e = port_ram(effect);
    struct quad *p = port_ram(e->face);
    int w = (int32_t)((p->width / 2) * (uint32_t)e->scale) >> 12;
    int h = (int32_t)((p->height / 2) * (uint32_t)e->scale) >> 12;
    for (int i = 0; i < 4; ++i) {
        p->corner[i][0] = (int16_t)(i & 1 ? w : -w);
        p->corner[i][1] = (int16_t)(i & 2 ? h : -h);
        p->corner[i][2] = 0;
    }
    for (int i = 0; i < 3; ++i) p->center[i] = (int16_t)e->at[i];
}

/* Some callers pass a short vector they update on the following frame.
 * The spawn path itself reads three words and remembers their address. */
ref effect_make(ref reuse, int32_t type, ref source) {
    int page = type < 25 ? 0 : type < 40 ? 1 : 2;
    int frame = type - (page == 0 ? 0 : page == 1 ? 25 : 40);
    int w = 512, h = 256, life = -1, scale = 4096;
    switch (type) {
    case 0: case 1: case 2: w = 1024; h = 512; life = 8; scale = 1024; break;
    case 3: life = 0; break;
    case 4: case 27: case 40: case 45: life = 3; break;
    case 5: case 19: case 23: h = 96; break;
    case 6: w = 256; h = 128; life = 0; break;
    case 7: case 25: case 44: life = 8; break;
    case 8: w = 256; h = 128; break;
    case 9: case 33: case 34: life = 1; break;
    case 10: w = 384; h = 128; break;
    case 11: w = 128; h = 192; break;
    case 20: case 21: case 22: w = 1024; h = 512; life = 7; break;
    case 24: w = h = 1024; life = 3; scale = 1024; break;
    case 26: w = 1024; h = 512; life = 8; break;
    case 28: w = 192; h = 96; life = 3; break;
    case 29: w = 128; h = 64; life = 3; break;
    case 30: w = 256; h = 128; life = 3; break;
    case 31: w = 1024; h = 512; life = 3; break;
    case 41: w = 2048; h = 1024; break;
    case 42: w = 2048; h = 1024; life = 3; break;
    case 43: w = h = 1024; break;
    }
    ref item = reuse ? reuse : effect_take(8);
    if (!item) return 0;
    struct effect *e = port_ram(item);
    struct quad *p = port_ram(e->face);
    quad_size(e->face, w, h);
    int32_t at[3];
    memcpy(at, source ? port_at(source) : port_ram(0), sizeof at);
    effect_center(item, at[0], at[1], at[2]);
    e->strength = life == 8 || !life ? 0 : 128;
    e->scale = scale;
    p->page0 = p->page1 = g_effect_pages[page];
    for (int i = 0; i < 2; ++i) SetSemiTrans(p->packet[i], 1);
    quad_shade(e->face);
    quad_blend(e->face, type == 4 || type == 27 ? 3 : 1);
    ref cell = effect_sheet(page) + 48u * frame;
    e->texture = cell;
    e->first = 1;
    e->last = type == 41 ? 13 : 15;
    e->loops = 0;
    e->phase = 4096;
    e->rate = type == 41 ? 4096 : 4915;
    e->layers |= 1;
    e->mode |= 2;
    p->clut0 = p->clut1 = *AT(uint16_t, cell + 0x24);
    e->source = source;
    e->life = (int16_t)life;
    e->tick = FUNCTION(effect_tick);
    e->frame = (int32_t)((uint32_t)type << 12);
    e->mapping = ADDRESS_g_effect_map;
    e->kind = (int16_t)type;
    e->end = (int16_t)(type + 1u);
    e->speed = 0;
    e->w = (int16_t)(*AT(int16_t, cell + 0x2c) * 4);
    e->h = *AT(int16_t, cell + 0x2e);
    return item;
}

/* The endpoints on a sprite strip are inclusive. Only one wrap is done,
 * so a large authored step is not equivalent to taking a remainder. */
void effect_uv(ref mapping, ref face) {
    struct strip { ref base; int16_t w, h, first, end; int32_t frame, speed; };
    struct strip *s = port_ram(mapping);
    struct quad *p = port_ram(face);
    int32_t start = s->first * 4096, end = s->end * 4096;
    int32_t cursor = (int32_t)((uint32_t)s->frame + s->speed);
    if (cursor > end) cursor = (int32_t)(start + (uint32_t)cursor - end);
    else if (cursor < start) cursor = (int32_t)(end + (uint32_t)cursor - start);
    s->frame = cursor;
    ref cell = s->base + 8u * (cursor >> 12);
    uint8_t x = *(uint8_t *)port_ram(cell), y = *(uint8_t *)port_ram(cell + 4);
    for (int i = 0; i < 4; ++i) {
        p->uv[i][0] = (uint8_t)(x + (i & 1 ? s->w - 1 : 0));
        p->uv[i][1] = (uint8_t)(y + (i & 2 ? s->h - 1 : 0));
    }
}

void effect_queue(ref sequence) { chain_append(&g_effect_queue, sequence); }

static void grey(struct quad *p, int16_t level) {
    p->colour[0] = p->colour[1] = p->colour[2] = level;
}

void effect_tick(ref item) {
    struct effect *e = port_ram(item);
    struct quad *p = port_ram(e->face);
    for (int i = 0; i < 3; ++i) {
        e->angles[i] = (int16_t)(e->angles[i] - e->drag[i]);
        int delta = e->angles[i];
        if (delta) {
            for (int j = 0; j < 4; ++j) p->corner[j][i] = (int16_t)(p->corner[j][i] + delta);
            e->at[i] = (int32_t)((uint32_t)e->at[i] + delta);
        }
    }
    int wait = e->delay;
    e->delay = (int16_t)(wait - 1);
    if (wait > 0) {
        effect_hide(item);
        return;
    }
    effect_show(item);
    effect_uv(item + 0x38, e->face);

    int age = e->strength;
    switch (e->life) {
    case 0:
        if (!age) e->scale = 2048;
        if (age == 1) e->scale = 3686;
        if (age == 2) {
            e->scale = 4096;
            grey(p, 32);
        }
        e->strength = (int16_t)(age + 1);
        if (age >= 4) effect_discard(item);
        break;
    case 1: case 11:
        if (e->life == 11) grey(p, (int16_t)age);
        e->strength = (int16_t)(age - 8);
        if (e->strength < 25) e->strength = 24;
        e->scale = (int32_t)((uint32_t)e->scale + (e->life == 1 ? 1024 : 901));
        if (e->scale >= 16384) effect_discard(item);
        break;
    case 2: case 10:
        e->scale = (int32_t)((uint32_t)e->scale - 409);
        if (e->life == 10 && age < 128) {
            grey(p, (int16_t)age);
            e->strength = (int16_t)(age + 32);
        }
        if (e->scale <= (e->life == 10 ? 2048 : 0)) effect_discard(item);
        break;
    case 3: case 4:
        e->scale = (int32_t)((uint32_t)e->scale + 40);
        grey(p, (int16_t)age);
        e->strength = (int16_t)(age - 12);
        if (e->strength < 12 || (e->frame >> 12) == e->end) effect_discard(item);
        break;
    case 5:
        grey(p, (int16_t)age);
        e->strength = (int16_t)(age - 8);
        effect_queue(item + 0x50);
        if (e->mode & 0x10) {
            effect_discard(item);
            e->mode &= ~0x10u;
        }
        break;
    case 6:
        effect_queue(item + 0x50);
        break;
    case 7: case 8: case 9: {
        if (e->life == 7) p->width = (int16_t)-p->width;
        int fast = e->life == 9;
        if (!fast && !age) grey(p, 160);
        int growing = age < (fast ? 3 : 8);
        int delta = fast ? (growing ? 1351 : -614) : (growing ? 614 : -327);
        int fade = fast ? (growing ? 18 : 12) : (growing ? 9 : 6);
        e->scale = (int32_t)((uint32_t)e->scale + delta);
        if (e->scale < 3072 && age >= 4) e->scale = 3072;
        for (int i = 0; i < 3; ++i) p->colour[i] = (int16_t)(p->colour[i] - fade);
        if (p->colour[0] < 9 || (fast && (p->colour[1] < 9 || p->colour[2] < 9)))
            effect_discard(item);
        e->strength = (int16_t)(age + 1);
        break;
    }
    }
}
