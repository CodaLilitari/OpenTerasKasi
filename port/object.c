#include "object.h"

ref component(ref item, uint32_t kind) {
    ref owner = AT(struct part, item)->owner;
    if (!owner) return 0;
    const struct object *obj = AT(struct object, owner);
    if (!(obj->part.types & kind)) return 0;
    switch (kind) {
    case PART_OBJECT: return owner;
    case PART_MODEL: return obj->model;
    case PART_BODY: return obj->body;
    case PART_ANIMATION: return obj->animation;
    case PART_PLAYER: return obj->player;
    default: return 0;
    }
}

void attach(ref owner, ref child, uint32_t kind) {
    struct object *obj = AT(struct object, owner);
    if (obj->part.types & kind) return;
    obj->part.types |= kind;
    struct part *part = AT(struct part, child);
    if (!part->owner) part->owner = owner;
    switch (kind) {
    case PART_OBJECT: obj->part.owner = child; break;
    case PART_MODEL: obj->model = child; break;
    case PART_BODY: obj->body = child; break;
    case PART_ANIMATION: obj->animation = child; break;
    case PART_PLAYER: obj->player = child; break;
    }
}

int32_t part_has(ref item, uint32_t kind, uint32_t mask) {
    const struct part *part = port_ram(component(item, kind));
    return (part->types & mask) != 0;
}

void part_enable(ref item, uint32_t kind, uint32_t mask) {
    struct part *part = port_ram(component(item, kind));
    if (!(part->types & mask)) part->types |= mask;
}

void part_disable(ref item, uint32_t kind, uint32_t mask) {
    struct part *part = port_ram(component(item, kind));
    if (part->types & mask) part->types ^= mask;
}
