#include "effect_lists.h"
#include "arena.h"
#include "reactions.h"
#include "packets.h"
#include "library.h"
#include "port_names.h"
#include <string.h>

_Static_assert(sizeof(struct quad) == 152, "particle packet stride");
_Static_assert(sizeof(struct effect) == 220, "particle state stride");
_Static_assert(sizeof(struct cycling_clut) == 92, "palette animation stride");

void quad_translate(ref face, int32_t x, int32_t y, int32_t z) {
    struct quad *q = AT(struct quad, face);
    for (int k = 0; k < 4; ++k) {
        q->corner[k][0] += x;
        q->corner[k][1] += y;
        q->corner[k][2] += z;
    }
}

void quad_next_clut(ref face, uint32_t clut) {
    struct quad *q = AT(struct quad, face);
    if (g_quad_slot) q->clut0 = clut;
    else q->clut1 = clut;
    q->flags |= 0x280;
}

void quad_next_page(ref face, uint32_t page) {
    struct quad *q = AT(struct quad, face);
    if (g_quad_slot) q->page0 = page;
    else q->page1 = page;
    q->flags |= 0x300;
}

void quad_section(ref face, int32_t u, int32_t v, int32_t w, int32_t h) {
    struct quad *q = AT(struct quad, face);
    for (int i = 0; i < 4; ++i) {
        uint8_t *p = q->packet[g_quad_slot ^ 1] + 12 + i * 8;
        p[0] = u + (i & 1 ? w : 0);
        p[1] = v + (i & 2 ? h : 0);
        q->uv[i][0] = p[0] - !!(i & 1);
        q->uv[i][1] = p[1] - !!(i & 2);
    }
    q->flags |= 0xa00;
}

void effect_rgb(ref effect, uint32_t red, uint32_t green, uint32_t blue) {
    struct quad *q = AT(struct quad, AT(struct effect, effect)->face);
    q->colour[0] = red & 255;
    q->colour[1] = green & 255;
    q->colour[2] = blue & 255;
}

void quad_sync(ref face) {
    struct quad *q = AT(struct quad, face);
    uint8_t *to = q->packet[g_quad_slot ^ 1], *from = q->packet[g_quad_slot];
    if (q->flags & 0x80) memcpy(to + 14, from + 14, 2);
    if (q->flags & 0x100) memcpy(to + 22, from + 22, 2);
    if (q->flags & 0x800)
        for (int k = 0; k < 4; ++k) memcpy(to + 12 + 8 * k, q->uv[k], 2);
    q->flags &= ~0xd80u;
}

void quad_init(ref face, uint32_t clut, uint32_t page) {
    struct quad *q = AT(struct quad, face);
    for (int i = 0; i < 2; ++i) {
        SetPolyFT4(q->packet[i]);
        SetSemiTrans(q->packet[i], 0);
        SetShadeTex(q->packet[i], 1);
        memset(q->packet[i] + 4, 128, 3);
    }
    q->width = q->height = 256;
    q->page0 = q->page1 = page;
    q->clut0 = q->clut1 = clut;
    for (int i = 0; i < 4; ++i) {
        q->corner[i][0] = i & 1 ? 256 : 0;
        q->corner[i][1] = i & 2 ? 256 : 0;
        q->corner[i][2] = 0;
        q->uv[i][0] = i & 1 ? 63 : 0;
        q->uv[i][1] = i & 2 ? 63 : 0;
    }
    for (int k = 0; k < 3; ++k) q->colour[k] = 240;
}

void quads_init(uint32_t clut, uint32_t page) {
    chain_empty(&g_free_quads);
    chain_empty(&g_quad_lists[0]);
    chain_empty(&g_quad_lists[1]);
    g_quad_slot = 0;
    for (int n = 0; n < 40; ++n) {
        ref face = ADDRESS(&g_quad_pool[n]);
        quad_init(face, clut, page);
        g_quad_pool[n].index = n;
        chain_append(&g_free_quads, face);
    }
}

void effects_init(void) {
    chain_empty(&g_free_effects);
    chain_empty(&g_effect_lists[0]);
    chain_empty(&g_effect_lists[1]);
    g_effect_slot = 0;
    for (int n = 0; n < 48; ++n) {
        g_effect_pool[n].life = n;
        chain_append(&g_free_effects, ADDRESS(&g_effect_pool[n]));
    }
}

void effects_extend(ref data, uint32_t bytes) {
    for (; bytes >= 376; data += 376, bytes -= 376) {
        AT(struct effect, data)->life = -1;
        chain_append(&g_free_effects, data);
        ref face = data + 224;
        quad_init(face, 0, 0);
        AT(struct quad, face)->index = -1;
        chain_append(&g_free_quads, face);
    }
}

int32_t quads_tick(void) {
    g_particle_counts[0] = g_particle_counts[1] = g_particle_visible = 0;
    struct chain *current = &g_quad_lists[g_quad_slot];
    chain_empty(&g_quad_lists[g_quad_slot ^ 1]);
    ref item;
    while ((item = chain_pop(current)) != 0) {
        struct quad *q = AT(struct quad, item);
        if (q->flags & 1) {
            chain_append(&g_free_quads, item);
            continue;
        }
        if (q->flags & 2) ++g_particle_visible;
        if (q->flags & 8) ++g_particle_counts[1];
        if (q->flags & 4) ++g_particle_counts[0];
        if (q->flags & 0x400) quad_sync(item);
        if (q->flags & 0x200) q->flags = (q->flags | 0x400) & ~0x200u;
        if (!(q->flags & 0x40)) scene_picture(item);
        chain_append(&g_quad_lists[g_quad_slot ^ 1], item);
    }
    g_quad_slot ^= 1;
    return g_quad_slot;
}

void effects_tick(void) {
    struct chain *current = &g_effect_lists[g_effect_slot];
    chain_empty(&g_effect_lists[g_effect_slot ^ 1]);
    ref item;
    while ((item = chain_pop(current)) != 0) {
        struct effect *e = AT(struct effect, item);
        if (e->flags & 1) {
            chain_append(&g_free_effects, item);
            continue;
        }
        if (((struct quad *)port_ram(e->face))->flags & 8) effect_scale(item);
        if (e->tick) CALL(e->tick, item);
        else e->flags |= 1;
        chain_append(&g_effect_lists[g_effect_slot ^ 1], item);
    }
    g_effect_slot ^= 1;
}

void hit_screen(void) {
    if (--g_impact_delay > 0) {
        quad_show(g_scene_layers[24]);
        effect_queue(ADDRESS_g_impact_palette);
    } else quad_hide(g_scene_layers[24]);
}

void cycles_clear(ref rows, int32_t count) {
    for (int n = 0; n < count; ++n)
        memset(port_ram(rows + n * sizeof(struct cycling_clut)), 0, sizeof(struct cycling_clut));
}

void mapping_clear(void) { g_mapping_count = 0; }

void mapping_add(uint32_t a, uint32_t b) {
    uint32_t *entry = port_ram(ADDRESS_g_effect_map + g_mapping_count * 8);
    entry[0] = a;
    entry[1] = b;
    ++g_mapping_count;
}

void reverse_colours(uint16_t colours[16]) {
    for (int n = 0; n < 8; ++n) {
        uint16_t before = colours[n];
        colours[n] = colours[15 - n];
        colours[15 - n] = before;
    }
}

void cycle_colours(ref row) {
    struct cycling_clut *seq = AT(struct cycling_clut, row);
    struct small_clut *clut = port_ram(seq->palette);
    psyq_rect area = g_cycle_area;
    /* TransferImage reads a rectangle, not a single halfword. It
     * must see this whole variable-sized source in the shared RAM. */
    struct port_room room = port_room_begin();
    uint16_t *colours = port_room_for(&room, 512);
    memcpy(colours, clut->palette, 32);
    for (int i = 0; i < 4; ++i) {
        struct cycle *c = &seq->channel[i];
        if (!(seq->active & (1u << i)) || !(c->mode & 2)) continue;
        c->phase += c->speed;
        if (c->phase > c->stop * 4096) {
            c->phase += (c->start - c->stop) * 4096;
            c->mode |= 16;
        }
        int head = c->phase >> 12;
        /* The copy has one extra entry, duplicating the first colour
         * at the end of the rotating band. */
        for (int k = c->start; k <= c->stop + 1 && (uint32_t)k < 256; ++k) {
            colours[k] = *AT(uint16_t, seq->palette + head * 2);
            if (++head > c->stop) head = c->start;
        }
    }
    area.x = clut->x;
    area.y = clut->y;
    TransferImage(&area, colours);
    port_room_end(&room);
}

ref flush_effects(void) {
    ref seq;
    while ((seq = chain_pop(&g_effect_queue)) != 0) {
        cycle_colours(seq);
        DrawSync(0);
    }
    return 0;
}
