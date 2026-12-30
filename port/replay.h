/* The fight keeps three paired position snapshots and a separate
 * ring of 60 changes to the buttons. The addresses are also used by
 * the pause screen while a round is running. */
#ifndef OTK_REPLAY_H
#define OTK_REPLAY_H
#include "fighter.h"
#include "body.h"
#include "animation.h"

struct replay_pose {
    uint32_t time;
    int16_t action[2], frame[2];
    int32_t position[2][4];
    int16_t turn[2][4], step[2][4];
    int32_t brake[2];
};
DATA(80076618, struct fighter g_saved_fighter[2][3])
DATA(800775d8, struct animator g_saved_animation[2][3])
DATA(8007bfb8, struct body g_saved_body[2][3])

/* 80024278 */ void replay_save_player(ref from, ref to);
/* 800242b8 */ void replay_save_anim(ref from, ref to);
/* 800242f8 */ void replay_save_body(ref from, ref to);
/* 8002433c */ void replay_snapshot(ref player, int32_t side, int32_t row); // side: 0 to 1, row: 0 to 2
/* 800244ec */ void replay_get_player(ref to, ref from);
/* 8002452c */ void replay_get_anim(ref to, ref from);
/* 8002456c */ void replay_get_body(ref to, ref from);
/* 800245b0 */ void replay_restore(ref player, int32_t side, int32_t row); // side: 0 to 1, row: 0 to 2
/* 80024760 */ void replay_record(ref first, ref second);
/* 80024b84 */ void replay_buttons(ref input, int32_t force);
/* 80024cc4 */ void replay_begin(ref first, ref second);
#endif
