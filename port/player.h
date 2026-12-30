/* Main player logic shared by the disc fighters and imported move sets. */
#ifndef OTK_PLAYER_H
#define OTK_PLAYER_H
#include "commands.h"
#include "arena.h"

DATA(800aae08, int32_t g_half_rate)
DATA(800832c0, struct particle_spec g_foot_dust[4])
DATA(800aafe0, int32_t g_adjust_joint[2])

DATA(800aaed0, uint32_t g_result_until)
/* 8002aab8 */ int32_t face_each_other(ref unused, ref fighter);
/* 8002ab0c */ void take_off(ref fighter, int32_t speed, int32_t angle);
/* 8002abf4 */ void jump_vector(ref fighter, int32_t speed, int32_t angle);
/* 8002ac9c */ void bounce(ref fighter, int32_t speed, int32_t angle);
/* 8002ad88 */ void player_jump(ref pad, ref fighter, int32_t short_jump);
/* 8002aee4 */ int32_t air_control(ref pad, ref fighter, ref rival);
/* 8002b1ec */ int32_t roll_tick(ref unused, ref fighter);
/* 8002b290 */ int32_t face_tick(ref unused, ref fighter);
/* 8002b300 */ int32_t dust_tick(ref unused, ref fighter);
/* 8002b380 */ void footfalls(ref fighter);
/* 8002b510 */ int32_t get_up(ref pad, ref fighter);
/* 8002bb84 */ void ring_out(ref fighter);
/* 8002c1ec */ int32_t round_pose(ref unused, ref fighter);
/* 80033b0c */ int32_t match_shortcuts(ref pad, ref fighter);
/* 8002c634 */ void player_tick(ref pad, ref fighter);
/* 8002d8a4 */ int32_t react_to_hit(ref fighter, ref rival);
/* 80036d58 */ int32_t command_attack(ref pad, ref fighter);
/* 8003022c */ int32_t facing_away(ref fighter);
/* 80030284 */ int32_t start_button_move(int32_t index, ref fighter, ref table); // index: 0 to 19
/* 80030334 */ int32_t button_attack(ref pad, ref fighter, ref rival, ref table);
/* 800305a4 */ void adjust_pose(ref pad, ref fighter);
#endif
