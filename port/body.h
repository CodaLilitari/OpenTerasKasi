/* Object-space transforms seen by the renderer and the fight simulation. */
#ifndef OTK_PORT_BODY_H
#define OTK_PORT_BODY_H
#include "object.h"
struct body {
    union {
        SIZE(0xe4)
        struct part part;
        FIELD(0x34, int32_t actor)
        FIELD(0x38, int32_t previous[3])
        FIELD(0x48, int16_t angles[3])
        FIELD(0x50, int32_t position[3])
        FIELD(0x60, int32_t root[3])
        FIELD(0x70, int32_t world[3])
        FIELD(0x80, int16_t step[3])
        FIELD(0x88, int16_t velocity[3])
        FIELD(0x90, int16_t stride[3])
        FIELD(0x98, int16_t local_velocity[3])
        FIELD(0xa0, int16_t local_stride[3])
        FIELD(0xa8, int16_t old_stride[3])
        FIELD(0xb4, int16_t brake)
        FIELD(0xe0, ref animation)
    };
};
DATA(800ac548, struct object g_actors[31])
DATA(8008af10, struct body g_bodies[5])
DATA(800bef78, uint32_t g_actor_state[31])
DATA(800ab818, int32_t g_facing)
DATA(800aae90, uint8_t g_ambient[3])

/* 80022144 */ void actor_state(int32_t slot, uint32_t state); // slot: 0 to 4
/* 8002215c */ uint32_t actor_get_state(int32_t slot); // slot: 0 to 4
/* 80022174 */ void actor_location(int32_t slot, ref unused, int32_t out[3], int32_t root[3]); // slot: 0 to 4
/* 800221dc */ void actor_get(int32_t slot, int16_t turn[3], int32_t out[3]); // slot: 0 to 4
/* 80022244 */ void actor_shift(int32_t slot, const int32_t xyz[3]); // slot: 0 to 4
/* 800222ac */ void actor_xz(int32_t slot, int32_t xyz[3]); // slot: 0 to 4
/* 800222e4 */ void actor_set(int32_t slot, const int16_t turn[3], const int32_t xyz[3]); // slot: 0 to 4
/* 80022348 */ void actor_frame(int32_t slot, ref pose); // slot: 0 to 4
/* 80022370 */ void model_ambient(const uint8_t rgb[3]);
/* 80046b74 */ void body_start(int32_t side); // side: 0 to 1
/* 80046c18 */ ref body_add(ref owner);
/* 8004709c */ void body_follow_root(ref item);
/* 80047238 */ void body_clear(int32_t side, uint32_t mask); // side: 0 to 1
/* 8004727c */ void body_mark(int32_t side, uint32_t mask); // side: 0 to 1
/* 800472c0 */ void body_limit(int32_t side, int32_t count); // side: 0 to 1
/* 80047304 */ int32_t body_counter(int32_t side); // side: 0 to 1
/* 80047334 */ int32_t mirror_keys(int32_t side, uint32_t *buttons); // side: 0 to 1
/* 80047388 */ int32_t mirror_side(int32_t side); // side: 0 to 1
/* 800473c4 */ void body_turn(int32_t side, int32_t yaw); // side: 0 to 1
/* 800473f8 */ void body_face(int32_t side, int32_t x, int32_t y, int32_t z); // side: 0 to 1
/* 80047450 */ void body_rotate(int32_t side, int32_t x, int32_t y, int32_t z); // side: 0 to 1
/* 80047498 */ int32_t body_yaw(int32_t side); // side: 0 to 1
/* 800474c0 */ ref body_angles(int32_t side); // side: 0 to 1
/* 800474e4 */ void body_position(int32_t side, int32_t x, int32_t y, int32_t z); // side: 0 to 1
/* 800475ac */ void body_step(int32_t side, int32_t x, int32_t y, int32_t z); // side: 0 to 1
/* 800475dc */ void body_get_step(int32_t side, int16_t out[3]); // side: 0 to 1
/* 80047620 */ void body_brake(int32_t side, int32_t brake); // side: 0 to 1
/* 80047658 */ void body_get_brake(int32_t side, int32_t *out); // side: 0 to 1
/* 80047680 */ void body_approach(int32_t side, int32_t speed, int32_t brake); // side: 0 to 1
/* 80047778 */ void body_advance(int32_t side, int32_t speed, int32_t brake); // side: 0 to 1
/* 800477b8 */ void body_recoil(int32_t side, int32_t speed, int32_t brake, int32_t backwards); // side: 0 to 1
/* 80047868 */ ref body_steps(int32_t side); // side: 0 to 1
/* 8004788c */ void body_put_step(int32_t side, const int16_t in[3]); // side: 0 to 1
/* 800478cc */ int32_t body_rest(int32_t side); // side: 0 to 1
/* 80049090 */ int32_t center_bearing(int32_t side); // side: 0 to 1
/* 80049140 */ int32_t body_bearing(int32_t side, int32_t target); // side: 0 to 1; target: 0 to 1
/* 800492c4 */ void body_aim(int32_t side, int32_t target); // side: 0 to 1; target: 0 to 1
/* 80047bcc */ ref body_location(int32_t side); // side: 0 to 1
/* 80046d18 */ void bodies_tick(void);
GONE(80047094, "Empty return after placing both players")
/* 80049b00 */ void resolve_pair(ref first, ref second);
/* 80046a50 */ void bodies_init(void);
/* 80046ad8 */ ref body_take(int32_t preferred);
GONE(80048e10, "Only adjusts and restores the stack")
/* 8004930c */ void body_add_yaw(int32_t side, int32_t amount); // side: 0 to 4
/* 80049340 */ void body_wrap_yaw(int32_t side, int32_t other); // side: 0 to 1; other: 0 to 1
/* 8004997c */ void swap_axes(ref fighter, ref body);
/* 800499a8 */ void bump_airborne(ref fighter, ref first, ref second, const int32_t a[3], const int32_t b[3]);
/* 8004ad60 */ void body_pose_first(int32_t slot, int32_t index); // slot: 0 to 4
/* 8004adbc */ void body_pose_last(int32_t slot, int32_t index); // slot: 0 to 4
/* 8004ae18 */ void body_pose_at(int32_t slot, int32_t index, int32_t frame); // slot: 0 to 4
#endif
