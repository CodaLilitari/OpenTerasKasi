/* Movement relative to the actor's body, used by throws and the computer. */
#ifndef OTK_PORT_POSITION_H
#define OTK_PORT_POSITION_H
#include "body.h"

/* 80047c78 */ void actor_origin(int32_t slot, int32_t out[3], ref unused); // slot: 0 to 4
/* 80047cc4 */ ref body_root(int32_t slot); // slot: 0 to 4
/* 8004a904 */ void throw_align(int32_t side, int16_t offset[3]); // side: 0 to 1
/* 8004aaf8 */ int32_t step_inside(int32_t side, const int16_t delta[3]); // side: 0 to 1
/* 8004acb0 */ int32_t inside_ring(const int32_t point[3]);
GONE(8004ae74, "Empty return between the pose helpers")
/* 8004ae7c */ void tag_frames(int32_t side, int32_t sequence, uint32_t joint, int32_t first, int32_t after); // side: 0 to 1
/* 8004af20 */ void shift_clip(int32_t side, int32_t sequence, int32_t x, int32_t y, int32_t z); // side: 0 to 1
/* 8004afc0 */ void shift_joint(int32_t side, int32_t joint, int32_t x, int32_t y, int32_t z); // side: 0 to 1; joint: 0 to 20
/* 8004b01c */ void shift_frame(int32_t side, int32_t sequence, int32_t frame, int32_t x, int32_t y); // side: 0 to 1
/* 8004b088 */ void first_root(int32_t side, int32_t sequence, int32_t out[3]); // side: 0 to 1
/* 8004b0f8 */ int32_t frame_span(int32_t side, int32_t sequence); // side: 0 to 1
/* 8004b138 */ void frame_range(int32_t side, int32_t sequence, int32_t *first, int32_t *last); // side: 0 to 1
/* 8004b180 */ void trim_end(ref item, int32_t sequence, int32_t unused, int32_t frames);
GONE(8004b1e4, "Empty return following the endpoint adjustment")
/* 8004b1ec */ void adjust_landing(int32_t distance, uint32_t flags, int32_t shift, int16_t out[3]);
#endif
