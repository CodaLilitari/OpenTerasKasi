#include "joints.h"
#include "library.h"
#include "port_names.h"
#include <string.h>
#ifndef SPY_REPLAY
#include "roster_api.h"
#endif

enum {
    NUMBER = 0xfff, BODY_NODE = 0x1000, WEAPON_NODE = 0x2000,
    HITS = 2, RIBBON = 4, FIRE = 8,
    RESIZED = 0x800000, TURNED = 0x1000000, PIVOTED = 0x2000000
};

void joints_reset(void) {
    memset(g_node_count, 0, sizeof g_node_count);
    memset(g_nodes, 0, sizeof g_nodes);
    memset(g_node_models, 0, sizeof g_node_models);
    memset(g_equipment, 0, sizeof g_equipment);
}

void joint_add(int32_t body, ref node, ref model) {
    if ((uint32_t)body >= 5 || g_node_count[body] >= 32) {
        bios_exit(1);
        return;
    }
    uint32_t id = AT(const struct joint, node)->id, n = id & NUMBER;
    if (!(id & (BODY_NODE | WEAPON_NODE))) {
        /* Pieces that just reference an existing joint use the full
         * index for a read. They never register a node. */
        ref entry = ADDRESS_g_nodes + ((unsigned)body * 32 + n) * 4;
        if (!*AT(const ref, entry)) bios_exit(1);
        return;
    }
    if (n >= 32) {
        bios_exit(1);
        return;
    }
    if (id & WEAPON_NODE) {
        if (!g_equipment[body].slot[n]) g_equipment[body].slot[n] = node;
    } else {
        if (!g_nodes[body].slot[n]) {
            g_nodes[body].slot[n] = node;
            g_node_models[body].slot[n] = model;
        }
    }
    ++g_node_count[body];
}

ref joint_node(int32_t body, uint32_t id) {
    if ((unsigned)body >= 6 || (id & NUMBER) >= 32) return 0;
    const struct joint_row *rows = (id & WEAPON_NODE) ? g_equipment : g_nodes;
    return rows[body].slot[id & NUMBER];
}

ref joint_model(int32_t body, uint32_t id) {
    if ((unsigned)body >= 6 || (id & NUMBER) >= 32) return 0;
    return g_node_models[body].slot[id & NUMBER];
}

/* These accessors add the offset even when a node is absent. Physical
 * address zero is then the base in guest RAM, never a host null pointer. */
static struct joint *node_of(int32_t body, uint32_t id) {
    return port_ram(joint_node(body, id));
}

ref joint_address(int32_t body, uint32_t id) { return joint_node(body, id); }
ref joint_place(int32_t body, uint32_t id) { return joint_node(body, id) + 0x34; }
ref joint_center(int32_t body, uint32_t id) { return joint_node(body, id) + 0x44; }
ref joint_previous(int32_t body, uint32_t id) { return joint_node(body, id) + 0x54; }
ref joint_base(int32_t body, uint32_t id) { return joint_node(body, id) + 4; }
ref joint_offset(int32_t body, uint32_t id) { return joint_node(body, id) + 0x1c; }
ref joint_size(int32_t body, uint32_t id) { return joint_node(body, id) + 0x14; }
ref joint_colour(int32_t body, uint32_t id) { return joint_node(body, id) + 0x80; }

void joint_center_xz(int32_t body, uint32_t id) {
    struct joint *j = node_of(body, id);
    j->shift[0] = j->shift[2] = 0;
}

uint32_t joint_striking(int32_t body, uint32_t id) { return node_of(body, id)->marks & HITS; }
uint32_t joint_trailing(int32_t body, uint32_t id) { return node_of(body, id)->marks & RIBBON; }
uint32_t joint_firing(int32_t body, uint32_t id) { return node_of(body, id)->marks & FIRE; }

void joint_translate(int32_t body, uint32_t id, const int32_t shift[3]) {
    struct joint *j = node_of(body, id);
    for (int i = 0; i < 3; ++i) j->shift[i] = shift[i];
}

void joint_pivot(int32_t body, uint32_t id, const int32_t xyz[3]) {
    struct joint *j = node_of(body, id);
    for (int i = 0; i < 3; ++i) j->pivot[i] = (int16_t)(0u - (uint32_t)xyz[i]);
    j->marks |= PIVOTED;
}

void joint_turn(int32_t body, uint32_t id, const int16_t xyz[3]) {
    struct joint *j = node_of(body, id);
    for (int i = 0; i < 3; ++i) j->turn[i] = xyz[i];
    j->marks |= TURNED;
}

void joint_angles(int32_t body, uint32_t id, int16_t out[3]) {
    const struct joint *j = node_of(body, id);
    for (int i = 0; i < 3; ++i) out[i] = j->turn[i];
}

void joint_rotate(int32_t body, uint32_t id, const int16_t delta[3]) {
    struct joint *j = node_of(body, id);
    for (int i = 0; i < 3; ++i) j->turn[i] = (int16_t)(j->turn[i] + delta[i]);
    j->marks |= TURNED;
}

void joint_scale(int32_t body, uint32_t id, const int16_t xyz[3]) {
    struct joint *j = node_of(body, id);
    for (int i = 0; i < 3; ++i) j->scale[i] = xyz[i];
    j->marks |= RESIZED;
}

void joint_material(int32_t body, uint32_t id, uint32_t material) {
    node_of(body, id)->material = material;
}

void joint_tint(int32_t body, uint32_t id, const uint8_t rgb[3]) {
    struct joint *j = AT(struct joint, joint_node(body, id));
    if (j) for (int i = 0; i < 3; ++i) j->colour[i] = rgb[i];
}

void joint_arm(int32_t body, int32_t id) {
    if ((unsigned)body >= 2 || id >= g_node_count[body]) return;
    struct joint *j = AT(struct joint, joint_node(body, id));
    if (j) j->marks |= HITS;
}

/* The test is for any bit. Clearing a multi-bit mask toggles all of it. */
static void mark_joint(int32_t body, uint32_t id, uint32_t mask, int on) {
    struct joint *j = node_of(body, id);
    if (((j->marks & mask) != 0) != on) j->marks ^= mask;
}

static void change_marks(int32_t body, uint32_t id, uint32_t mask, int on) {
#ifndef SPY_REPLAY
    uint32_t extra = motk_moves_partner(body, id);
    if (extra) mark_joint(body, extra, mask, on);
#endif
    mark_joint(body, id, mask, on);
}

void joint_set(int32_t body, uint32_t id, uint32_t mask) { change_marks(body, id, mask, 1); }
void joint_clear(int32_t body, uint32_t id, uint32_t mask) { change_marks(body, id, mask, 0); }

void strike_end(ref fighter) {
    int32_t body = *AT(const int16_t, fighter + 0x78);
    if ((unsigned)body >= 6) return;
    for (int i = 0; i < 21; ++i) {
        struct joint *j = AT(struct joint, g_nodes[body].slot[i]);
        if (j) j->marks &= ~HITS;
    }
#ifndef SPY_REPLAY
    motk_moves_end_strike(body & 1);
#endif
}
