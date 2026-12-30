/* Moves registered by the nine fighter overlays. */
#ifndef OTK_SPECIALS_H
#define OTK_SPECIALS_H
#include "fighter.h"

struct attack_values {
    int16_t damage, response, impact, sound;
    uint32_t joint;
};
struct attack_pair {
    int32_t move;
    struct attack_values base, powered;
};
struct projectile {
    union {
        SIZE(0x5c)
        FIELD(0x00, ref owner)
        FIELD(0x04, ref effect)
        FIELD(0x08, ref cross)
        FIELD(0x0c, int32_t position[3])
        FIELD(0x1c, int32_t origin[3])
        FIELD(0x2c, int32_t velocity[3])
        FIELD(0x3c, int32_t vertical)
        FIELD(0x40, int32_t lifetime)
        FIELD(0x44, ref target)
        FIELD(0x48, ref action)
        FIELD(0x4c, int32_t distance)
        FIELD(0x50, int32_t age)
        FIELD(0x54, ref trail)
        FIELD(0x58, int32_t sparks)
    };
};
DATA(800ab110, ref g_glow[2])
/* 80033b90 */ void move_aliases(ref indices, ref fighter);
/* 80033c10 */ void powered_moves(ref fighter, ref table, int32_t count, ref handler); // count: 0 to 8
/* 80033c88 */ ref powered_attack(ref fighter, ref table, int32_t count, int32_t cost); // count: 0 to 8
/* 80033de8 */ void launch_fighter(ref fighter, uint32_t frames, int32_t maximum); // frames: 1 to 60
/* 80033e74 */ int32_t land_reversed(ref owner, ref fighter);
/* 80033e98 */ int32_t airborne_step(ref owner, ref fighter);
/* 80034168 */ void track_shot(ref fighter, ref projectile);
/* 80035784 */ void launch_shot(ref projectile, ref fighter, ref end, ref start, int32_t lifetime, int32_t speed);
/* 80036584 */ int32_t restore_health(ref owner, ref fighter);
/* 800367e0 */ void clear_glow(ref fighter);
/* 80036850 */ int32_t start_restore(ref owner, ref fighter);

/* 80037950 */ void spin_quad(ref item, int32_t x, int32_t y, int32_t z);
/* 80037bd4 */ void relax_quad(ref item);
/* 80037e44 */ void rotate_shot(ref item, const int16_t angles[3]);
/* 8003826c */ void shift_quad(ref item, int32_t x, int32_t y, int32_t z);
/* 8003834c */ void quad_palette(ref face, int32_t clut);
/* 80038358 */ void quad_page(ref face, int32_t page);
/* 8003857c */ void quad_tint(ref face, int32_t r, int32_t g, int32_t b);
/* 8003a818 */ ref shot_faces(ref shot, int32_t type, const int32_t at[3], int32_t length, int32_t radius, int16_t angles[3]);
/* 8003aa60 */ void shift_shot(ref item, const int32_t delta[3]);
/* 8003ba10 */ void bind_shot(ref item, ref shot, ref callback);
/* 8003ba20 */ ref make_shot(ref shot, ref point, ref callback, int32_t style);
/* 8003ba78 */ void end_shot(ref shot);
/* 8003f980 */ void vector_angles(int16_t out[3], const int32_t vector[3]);
/* 80041338 */ int32_t shot_contact(ref shot, int32_t radius);

/* 80034450 */ int32_t bow_tick(ref item);
/* 8003479c */ int32_t heavy_tick(ref item);
/* 80034b10 */ int32_t blaster_tick(ref item);
/* 80034d94 */ int32_t grenade_tick(ref item);
/* 800350b0 */ int32_t blast_tick(ref item);
/* 800353e0 */ int32_t seeker_tick(ref item);
DATA(800ab118, int32_t g_force_cursor)
DATA(800ab9f8, struct projectile g_force_pool[3])
/* 80035db0 */ int32_t lightning_tick(ref item);
/* 80036058 */ int32_t force_lightning(ref pad, ref fighter);
/* 8003625c */ int32_t force_wave(ref pad, ref fighter);
#endif
