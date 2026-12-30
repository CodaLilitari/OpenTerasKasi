/* Curves between successive samples on a moving weapon. */
#ifndef OTK_RIBBONS_H
#define OTK_RIBBONS_H
#include "port.h"

struct ribbon_vertex {
    int16_t tip[2][4], tangent[2][4];
    int16_t intensity, split;
    int16_t midpoint[2][4], spare[2][4];
};
struct ribbon {
    struct ribbon_vertex initial[2];
    ref packets[2];
    int16_t start, count, tick, falloff;
    int32_t unused;
};
DATA(800ab21c, int32_t g_ribbon_count)
DATA(800ac410, struct ribbon g_ribbons[3])
GONE(800358c4, "Reads two current and two previous joint addresses, then discards them and the empty ribbon result")
/* 80044204 */ void ribbons_reset(void);
/* 80044210 */ void ribbon_make(void);
/* 80044470 */ int32_t ribbon_empty(void);
/* 80044484 */ void ribbons_draw(void);
/* 8004450c */ int32_t ribbon_cubic(int32_t t, const int32_t p[4]); // t: 0 to 4096
/* 800445b0 */ int32_t ribbon_hermite(int32_t t, const int32_t p[4]); // t: 0 to 4096
/* 8004465c */ void ribbon_subdivide(ref line);
GONE(80044cc0, "Empty return between the two smoothing passes")
/* 80044cc8 */ void ribbon_curve(ref line, int32_t index, int32_t tip); // index: 0 to 4; tip: 0 to 1
/* 80045340 */ void ribbon_smooth(ref line);
/* 800461e0 */ void shadow_direction(const int16_t direction[3]);
#endif
