/* Libraries attached to a fighter or a stage model. See tools/jk_roster/anim.py
 * for the independent writer used by imported fighters. */
#ifndef OTK_PORT_ANIMATION_H
#define OTK_PORT_ANIMATION_H
#include "object.h"

struct pose {
    int16_t xyz[3];
    uint16_t marks;
};
struct sequence {
    uint32_t offset;
    int16_t first, last, kind, rate;
    ref action;
};
struct animator {
    union {
        SIZE(0xc50)
        struct part part;
        FIELD(0x14, int32_t sequence_count)
        FIELD(0x18, ref sequences)
        FIELD(0x1c, ref frames)
        FIELD(0x20, int32_t joints)
        FIELD(0x24, ref displayed)
        FIELD(0x28, ref previous)
        FIELD(0x2c, struct pose ring[8][33])
        FIELD(0x86c, int32_t head)
        FIELD(0x870, ref stream)
        FIELD(0x874, int32_t time)
        FIELD(0x878, int32_t decoded)
        FIELD(0x87c, int32_t speed)
        FIELD(0x880, int32_t base_speed)
        FIELD(0x884, int32_t running)
        FIELD(0x888, int32_t pending)   // 0 to 31
        FIELD(0x88c, int32_t queued)    // 0 to 31
        FIELD(0x890, ref queue[32])
        FIELD(0x910, ref current)
        FIELD(0x914, int32_t blend)
        FIELD(0x918, int32_t state)
        FIELD(0x91c, struct pose intermediate[65])
        FIELD(0xb24, struct pose delta[34])
        FIELD(0xc34, ref root_delta)
        FIELD(0xc38, ref turn_delta)
        FIELD(0xc3c, uint32_t flags)
        FIELD(0xc40, int32_t body)
        FIELD(0xc44, int32_t counter)
        FIELD(0xc48, uint32_t control)
        FIELD(0xc4c, ref command)
    };
};
DATA(8007c510, struct animator g_anims[5])
DATA(800ab520, ref g_anim_stream)

/* 8001c5d8 */ void joint_read(struct pose *out, int32_t root);    // root: 0 to 1
/* 8001c9dc */ ref pose_read(ref stream, struct pose *out, int32_t first, int32_t joints);  // first: 0 to 1; joints: 0 to 32
/* 8001cae4 */ void pose_accumulate(const struct pose *base, struct pose *delta, int32_t joints);  // joints: 0 to 32
/* 8001cbd0 */ void pose_root(ref address, struct pose *out);
/* 80026be8 */ ref animator_take(int32_t preferred);
/* 80026c8c */ ref animator_add(ref owner, ref file, ref share, ref destination, int32_t present);
/* 80026dcc */ void anim_library(struct animator *anim, ref base);
/* 80026eac */ ref anim_decode(ref animator);
/* 800280d0 */ void anim_scale_speed(ref item, int32_t rate);
/* 80028114 */ void anim_set_speed(ref item, int32_t speed);
/* 80028144 */ void anim_set_flag(ref item);
/* 80028180 */ void anim_clear_flag(ref item);
/* 800281bc */ int32_t anim_position(ref item);
/* 800281ec */ int32_t anim_duration(ref item);
/* 8002821c */ void anim_seek(ref item, int32_t frame);
/* 80028264 */ int32_t sequence_duration(ref item, int32_t index);
/* 800282ac */ int32_t anim_state(ref item);
/* 800282d0 */ int32_t anim_type(ref item);
/* 800282fc */ void sequence_root(ref item, int32_t index, struct pose *out);
/* 80028354 */ void anim_reset_queue(ref item);
/* 8002839c */ int32_t anim_elapsed(ref item);
/* 8002856c */ ref rival_frames(ref item);
/* 800285e4 */ int32_t rival_joints(ref item);

DATA(800aae64, int32_t g_anim_rate)
DATA(800ab760, int32_t g_anim_phase[2])

/* 80026e14 */ void anim_step_all(void);
/* 8002705c */ int32_t anim_step(ref animator);
/* 800272c4 */ void anim_begin_move(ref animator);
/* 800273d4 */ int32_t anim_advance(ref animator, int32_t blend); // blend: 0 to 1
/* 800275a8 */ int32_t anim_enqueue(ref animator, ref action, int32_t replace); // replace: 0 to 1
/* 800277f8 */ int32_t anim_blend_tick(ref animator);
/* 800278f0 */ int32_t anim_blend(ref animator);
/* 80027e48 */ void anim_init(void);
GONE(80027f30, "No result or writes while walking the queue")
GONE(80027f64, "Empty return after adding a sequence")
GONE(80027f6c, "Empty return after adding a sequence")
GONE(80027f74, "Empty countdown without a caller")
/* 80027f8c */ void anim_first(ref animator, int32_t index);
/* 80027fd0 */ void anim_last(ref animator, int32_t index);
/* 80028014 */ void anim_frame(ref animator, int32_t index, int32_t frame);
/* 8002805c */ void anim_restart(ref item);
/* 800283dc */ int32_t anim_threat(ref item);
/* 800284cc */ int32_t anim_protected(ref item);
/* 8002859c */ ref rival_sequence(ref item, ref action);
/* 80028614 */ void anim_effect(ref item, ref action);

/* 80028674 */ int32_t anim_challenge(ref item, ref action, int32_t blend, int32_t stop);
/* 80028778 */ int32_t anim_interrupt(ref item, ref action, int32_t blend, int32_t stop);
/* 80028880 */ int32_t anim_priority(ref item, ref action, int32_t priority, int32_t blend, int32_t stop);
/* 8002898c */ int32_t anim_force(ref item, ref action, int32_t blend, int32_t stop);
/* 80028a78 */ void anim_at_time(ref item, ref action, int32_t frame);
/* 80028b6c */ void anim_walk(ref item, int32_t step, ref action, int32_t turn);
/* 80028c84 */ int32_t anim_sidestep(ref item, ref action, int32_t amount);
/* 80028d90 */ int32_t anim_defend(ref item, ref action);
/* 80028e68 */ void anim_append(ref item, ref action);
/* 80028ea8 */ void anim_reverse(ref item);
/* 80028eec */ int32_t anim_react(ref item, ref action, int32_t append, int32_t stop);
/* 80029014 */ int32_t anim_recover(ref item, ref action, int32_t append, int32_t stop);

#endif
