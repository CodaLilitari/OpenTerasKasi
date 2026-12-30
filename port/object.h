/* The game links its systems through a small owner record. The same
 * component can be found from a fighter, its model or its animation. */
#ifndef OTK_PORT_OBJECT_H
#define OTK_PORT_OBJECT_H
#include "port.h"

enum part_type {
    PART_OBJECT = 1, PART_MODEL = 2, PART_BODY = 4, PART_ANIMATION = 8, PART_PLAYER = 16
};
struct part {
    uint32_t types;
    int32_t index;
    ref next, previous, owner;
};
struct object {
    union {
        struct part part;
        SIZE(0x6c)
        FIELD(0x14, int16_t angles[3])
        FIELD(0x1c, int16_t origin[3])
        FIELD(0x24, int32_t root[3])
        FIELD(0x34, ref frame)
        FIELD(0x38, ref terrain)
        FIELD(0x3c, uint8_t transform[32])
        FIELD(0x5c, ref model)
        FIELD(0x60, ref body)
        FIELD(0x64, ref animation)
        FIELD(0x68, ref player)
    };
};
/* 8002a724 */ ref component(ref item, uint32_t kind);
/* 8002a7b8 */ void attach(ref owner, ref child, uint32_t kind);
GONE(8002a7b0, "Empty return between component lookup and attachment")
/* 8002a840 */ int32_t part_has(ref item, uint32_t kind, uint32_t mask);
/* 8002a8dc */ void part_enable(ref item, uint32_t kind, uint32_t mask);
/* 8002a978 */ void part_disable(ref item, uint32_t kind, uint32_t mask);
#endif
