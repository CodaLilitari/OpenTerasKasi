/* The fighter skeleton has independent ordinary and equipment joint tables.
 * Reference numbers in the overlays and OMOV use the same low twelve bits. */
#ifndef OTK_PORT_JOINTS_H
#define OTK_PORT_JOINTS_H
#include "port.h"

struct joint_row { ref slot[32]; };
struct joint {
    union {
        SIZE(180)
        uint32_t id;
        FIELD(4, int16_t base[3])
        FIELD(0x0c, int16_t turn[3])
        FIELD(0x14, int16_t scale[3])
        FIELD(0x1c, int32_t shift[3])
        FIELD(0x2c, int16_t pivot[3])
        FIELD(0x34, int32_t place[3])
        FIELD(0x44, int32_t center[3])
        FIELD(0x54, int32_t last[3])
        FIELD(0x60, int32_t fresh)
        FIELD(0x64, int32_t proportions[3])
        FIELD(0x74, ref surface)
        FIELD(0x78, int32_t draw)
        FIELD(0x7c, uint32_t material)
        FIELD(0x80, uint8_t colour[3])
        FIELD(0x84, int32_t count)
        FIELD(0x88, ref children)
        FIELD(0x8c, uint32_t marks)
        FIELD(0x90, int32_t override[3])
        FIELD(0xb0, ref attachment)
    };
};
DATA(8008a200, struct joint_row g_nodes[6])
DATA(8008a500, struct joint_row g_node_models[6])
DATA(8008a800, struct joint_row g_equipment[6])
DATA(8008ab00, int32_t g_node_count[5])

/* 80040664 */ void joints_reset(void);
/* 800406e0 */ void joint_add(int32_t body, ref node, ref model);   // body: 0 to 4
/* 80040830 */ ref joint_node(int32_t body, uint32_t id);   // body: 0 to 4; id: 0 to 31
/* 80040880 */ void joint_arm(int32_t body, int32_t id);    // body: 0 to 4; id: 0 to 31
/* 80040918 */ ref joint_place(int32_t body, uint32_t id);  // body: 0 to 4; id: 0 to 31
/* 80040968 */ ref joint_center(int32_t body, uint32_t id); // body: 0 to 4; id: 0 to 31
/* 800409b8 */ ref joint_address(int32_t body, uint32_t id); // body: 0 to 4; id: 0 to 31
/* 80040a08 */ ref joint_model(int32_t body, uint32_t id);  // body: 0 to 4; id: 0 to 31
/* 80040a30 */ ref joint_previous(int32_t body, uint32_t id); // body: 0 to 4; id: 0 to 31
/* 80040a80 */ ref joint_base(int32_t body, uint32_t id);   // body: 0 to 4; id: 0 to 31
/* 80040ad0 */ ref joint_offset(int32_t body, uint32_t id); // body: 0 to 4; id: 0 to 31
/* 80040b20 */ void joint_center_xz(int32_t body, uint32_t id); // body: 0 to 4; id: 0 to 31
/* 80040b74 */ uint32_t joint_striking(int32_t body, uint32_t id); // body: 0 to 4; id: 0 to 31
/* 80040bc8 */ uint32_t joint_trailing(int32_t body, uint32_t id); // body: 0 to 4; id: 0 to 31
/* 80040c1c */ uint32_t joint_firing(int32_t body, uint32_t id); // body: 0 to 4; id: 0 to 31
/* 80040c70 */ void joint_translate(int32_t body, uint32_t id, const int32_t shift[3]); // body: 0 to 4; id: 0 to 31
/* 80040ce0 */ void joint_pivot(int32_t body, uint32_t id, const int32_t xyz[3]); // body: 0 to 4; id: 0 to 31
/* 80040d8c */ void joint_turn(int32_t body, uint32_t id, const int16_t xyz[3]); // body: 0 to 4; id: 0 to 31
/* 80040e14 */ void joint_set(int32_t body, uint32_t id, uint32_t mask); // body: 0 to 4; id: 0 to 31
/* 80040e80 */ void joint_clear(int32_t body, uint32_t id, uint32_t mask); // body: 0 to 4; id: 0 to 31
/* 80040eec */ void joint_angles(int32_t body, uint32_t id, int16_t out[3]); // body: 0 to 4; id: 0 to 31
/* 80040f64 */ void joint_rotate(int32_t body, uint32_t id, const int16_t delta[3]); // body: 0 to 4; id: 0 to 31
/* 80041008 */ void joint_scale(int32_t body, uint32_t id, const int16_t xyz[3]); // body: 0 to 4; id: 0 to 31
/* 80041090 */ ref joint_size(int32_t body, uint32_t id); // body: 0 to 4; id: 0 to 31
/* 800410e0 */ void joint_material(int32_t body, uint32_t id, uint32_t material); // body: 0 to 4; id: 0 to 31
/* 80041130 */ ref joint_colour(int32_t body, uint32_t id); // body: 0 to 4; id: 0 to 31
/* 80041180 */ void joint_tint(int32_t body, uint32_t id, const uint8_t rgb[3]); // body: 0 to 4; id: 0 to 31
/* 80042160 */ void strike_end(ref fighter);

DATA(800ab284, int16_t g_look_rest[4])
/* 80047ea8 */ void watch_rival(int32_t side, int32_t armed); // side: 0 to 1
/* 8004883c */ void look_reset(int32_t side, int32_t armed); // side: 0 to 1
#endif
