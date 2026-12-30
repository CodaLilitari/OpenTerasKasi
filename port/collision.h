/* Hits are tested against both the joint position and its center.
 * The two masks at +0xec and +0xf0 are consumed separately by reactions. */
#ifndef OTK_COLLISION_H
#define OTK_COLLISION_H
#include "fighter.h"

struct hit_range {
    int32_t radius[2], other[4];
};
struct contact { int32_t at[3], pad; };

DATA(8008372c, int32_t g_distance_origin[4])
DATA(8008a1b0, uint32_t g_target_order[20])
DATA(800aafa0, int32_t g_farthest_joint)
DATA(800ac2d8, struct contact g_hit_normal[2])
DATA(800bf2d0, struct contact g_hit_point[2])
/* 8002f5c0 */ int32_t ignore_contact(ref defender, ref move);
/* 8002f710 */ void impact_flash(ref defender, int32_t mark, int32_t spark);
/* 800390ac */ void follow_mark(ref effect);
/* 8003b294 */ void impact_style(ref effect, int32_t style, int32_t width, int32_t height); // style: 0 to 12
/* 8003b900 */ ref spark_at(int32_t side, uint32_t id, int32_t type); // side: 0 to 1; id: 0 to 20
/* 8003b938 */ ref mark_joint_at(int32_t side, uint32_t id, int32_t type); // side: 0 to 1; id: 0 to 20
/* 8003b9b4 */ ref mark_center_at(int32_t side, uint32_t id, int32_t type); // side: 0 to 1; id: 0 to 20
/* 8003fb5c */ int32_t distance3(const int32_t a[3], const int32_t b[3]);
/* 800400e8 */ int32_t intersects(int32_t radius, const int32_t point[3], const int32_t first[3], const int32_t last[3]);
/* 80041638 */ int32_t strike_node(ref attacker, uint32_t joint, ref defender); // joint: 0 to 20
/* 80041200 */ int32_t moving_contact(const int32_t a[3], const int32_t b[3], const int32_t c[3], const int32_t d[3], int32_t radius);
/* 80041e2c */ int32_t weapon_strike(ref attacker, ref defender);
/* 80041f50 */ int32_t fighter_strikes(ref attacker, ref defender);
/* 800421c0 */ void test_blows(void);

#endif
