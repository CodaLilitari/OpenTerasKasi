/* OpenTerasKasi: shapes and letters for a drawing over the picture (psx_render_overlay), as triangles with soft edges.
 *
 * Whatever is drawn between draw_begin and draw_end lies over what came before. Places and sizes are in the units of the
 * overlay: the picture is 480 of them high.
 */
#ifndef MOTK_HUD_DRAW_H
#define MOTK_HUD_DRAW_H

#include "presentation.h"

typedef struct point { float x, y; } point;
typedef struct ink { float r, g, b, a; } ink;                      /* the light it adds, and how much it hides */

static const ink NOTHING = {0, 0, 0, 0};

static inline float clamp(float x, float lo, float hi) { return x < lo ? lo : x > hi ? hi : x; }
static inline ink solid(float r, float g, float b, float a) { return (ink){r * a, g * a, b * a, a}; }
static inline ink shine(const float c[3], float much) { return (ink){c[0] * much, c[1] * much, c[2] * much, 0}; }
static inline ink faded(ink c, float to) { return (ink){c.r * to, c.g * to, c.b * to, c.a * to}; }
static inline ink between(ink p, ink q, float t) {
    return (ink){p.r + (q.r - p.r) * t, p.g + (q.g - p.g) * t, p.b + (q.b - p.b) * t, p.a + (q.a - p.a) * t};
}
static inline point moved(point p, point step, float by) { return (point){p.x + step.x * by, p.y + step.y * by}; }

void     draw_begin(psx_overlay_vertex *into, unsigned vertices, float pixel);     /* what does not fit is left out */
unsigned draw_end(void);                                                           /* how many vertices there are */

void draw_four(point a, ink ca, point b, ink cb, point c, ink cc, point d, ink cd);      /* four corners, in order around */
void draw_box(float x0, float y0, float x1, float y1, ink top, ink bottom);
void draw_plate(const point *p, unsigned n, ink top, ink bottom);  /* any shape without dents */
void draw_outline(const point *p, unsigned n, float wide, ink c);
void draw_halo(const point *p, unsigned n, float wide, ink c);     /* light or shadow around it */
void draw_stroke(const point *p, unsigned n, float wide, ink c);   /* a line through points, open at its ends */

/* ---- letters ---- */

enum { AUREBESH = 1, READABLE = 2 };    /* the two alphabets of hud_font.h */
enum { STEPS_MOST = 6 };

typedef struct ramp {                   /* colors from a letter's foot to its top */
    unsigned n;
    float up[STEPS_MOST];               /* 0 to 1 */
    ink c[STEPS_MOST];
} ramp;

typedef struct hand {                   /* how a text is written */
    int alphabet;
    float high, narrow, gap;            /* a capital's height, how narrow its letters are, what is between them */
    ramp fill;
    ink edge, glow;                     /* around the letters, 0 wide: none */
    float edge_wide, glow_wide;
} hand;

int   can_write(int alphabet, uint8_t sign);
ramp  ramp_of(ink top, ink bottom);
float text_width(const hand *h, const char *text);

/* At x, which is the text's left end (align 0), its right end (1) or its middle (2), standing on `base`. */
void write_text(const hand *h, const char *text, float x, float base, int align);
void write_lit(const hand *h, const char *text, float x, float base, int align, const float *lit);   /* lit: each letter's own light */

#endif
