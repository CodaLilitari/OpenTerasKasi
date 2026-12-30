/* OpenTerasKasi: shapes and letters as triangles, see hud_draw.h. */
#include <math.h>
#include <stddef.h>
#include <string.h>

#include "hud_draw.h"
#include "hud_font.h"

enum { RING = 256 };                    /* corners of a closed line, or of a letter */

static psx_overlay_vertex *list;
static unsigned room, used;
static float soft;                      /* half a pixel of the window */
static float faint = 1;                 /* how visible is what is being drawn */

void draw_begin(psx_overlay_vertex *into, unsigned vertices, float pixel) {
    list = into;
    room = vertices;
    used = 0;
    soft = 0.5f * pixel;
}

unsigned draw_end(void) { return used; }

static uint8_t whole(float c) { return (uint8_t)(clamp(c, 0, 1) * 255.0f + 0.5f); }

static void corner(point p, ink c) {
    list[used++] = (psx_overlay_vertex){p.x, p.y, whole(c.r * faint), whole(c.g * faint), whole(c.b * faint), whole(c.a * faint)};
}

static void triangle(point a, ink ca, point b, ink cb, point c, ink cc) {
    if (used + 3 > room) return;
    corner(a, ca);
    corner(b, cb);
    corner(c, cc);
}

void draw_four(point a, ink ca, point b, ink cb, point c, ink cc, point d, ink cd) {
    triangle(a, ca, b, cb, c, cc);
    triangle(a, ca, c, cc, d, cd);
}

void draw_box(float x0, float y0, float x1, float y1, ink top, ink bottom) {
    draw_four((point){x0, y0}, top, (point){x1, y0}, top, (point){x1, y1}, bottom, (point){x0, y1}, bottom);
}

/* A closed line of points has an outer side. These are the steps to it, for a distance of 1. */
static void steps_out(const point *p, unsigned n, point *out) {
    float area = 0;
    for (unsigned i = 0; i < n; i++) {
        const point *q = &p[(i + 1) % n];
        area += p[i].x * q->y - q->x * p[i].y;
    }
    float turn = area < 0 ? -1.0f : 1.0f;
    for (unsigned i = 0; i < n; i++) {
        const point *a = &p[(i + n - 1) % n], *b = &p[i], *c = &p[(i + 1) % n];
        float x1 = b->x - a->x, y1 = b->y - a->y, x2 = c->x - b->x, y2 = c->y - b->y;
        float l1 = hypotf(x1, y1) + 1e-6f, l2 = hypotf(x2, y2) + 1e-6f;
        float nx1 = y1 / l1, ny1 = -x1 / l1, nx2 = y2 / l2, ny2 = -x2 / l2;
        float both = 1.0f + nx1 * nx2 + ny1 * ny2;
        if (both < 0.35f) both = 0.35f;
        out[i] = (point){turn * (nx1 + nx2) / both, turn * (ny1 + ny2) / both};
    }
}

/* A band along a closed line, from one distance to another. */
static void band(const point *p, const point *step, unsigned n, float from, ink inner, float to, ink outer) {
    for (unsigned i = 0; i < n; i++) {
        unsigned k = (i + 1) % n;
        draw_four(moved(p[i], step[i], from), inner, moved(p[k], step[k], from), inner,
             moved(p[k], step[k], to), outer, moved(p[i], step[i], to), outer);
    }
}

void draw_plate(const point *p, unsigned n, ink top, ink bottom) {
    point step[RING];
    float lo = p[0].y, hi = p[0].y, h = soft;
    for (unsigned i = 1; i < n; i++) { lo = fminf(lo, p[i].y); hi = fmaxf(hi, p[i].y); }
    if (hi <= lo) hi = lo + 1e-3f;
    steps_out(p, n, step);
    #define AT(i) between(top, bottom, (p[i].y - lo) / (hi - lo))
    for (unsigned i = 1; i + 1 < n; i++)
        triangle(moved(p[0], step[0], -h), AT(0), moved(p[i], step[i], -h), AT(i), moved(p[i + 1], step[i + 1], -h), AT(i + 1));
    for (unsigned i = 0; i < n; i++) {
        unsigned k = (i + 1) % n;
        draw_four(moved(p[i], step[i], -h), AT(i), moved(p[k], step[k], -h), AT(k), moved(p[k], step[k], h), NOTHING, moved(p[i], step[i], h), NOTHING);
    }
    #undef AT
}

void draw_outline(const point *p, unsigned n, float wide, ink c) {
    point step[RING];
    float h = 0.5f * wide, s = soft;
    steps_out(p, n, step);
    band(p, step, n, -h - s, NOTHING, -h + s, c);
    band(p, step, n, -h + s, c, h - s, c);
    band(p, step, n, h - s, c, h + s, NOTHING);
}

void draw_halo(const point *p, unsigned n, float wide, ink c) {
    point step[RING];
    steps_out(p, n, step);
    band(p, step, n, 0, c, 0.4f * wide, faded(c, 0.4f));
    band(p, step, n, 0.4f * wide, faded(c, 0.4f), wide, NOTHING);
}

void draw_stroke(const point *p, unsigned n, float wide, ink c) {
    float h = 0.5f * wide, s = soft;
    for (unsigned i = 0; i + 1 < n; i++) {
        float x = p[i + 1].x - p[i].x, y = p[i + 1].y - p[i].y, l = hypotf(x, y) + 1e-6f;
        point along = {x / l * h * 0.6f, y / l * h * 0.6f}, a = {p[i].x - along.x, p[i].y - along.y}, b = {p[i + 1].x + along.x, p[i + 1].y + along.y};
        point across = {-y / l, x / l};
        draw_four(moved(a, across, -h - s), NOTHING, moved(b, across, -h - s), NOTHING, moved(b, across, -h + s), c, moved(a, across, -h + s), c);
        draw_four(moved(a, across, -h + s), c, moved(b, across, -h + s), c, moved(b, across, h - s), c, moved(a, across, h - s), c);
        draw_four(moved(a, across, h - s), c, moved(b, across, h - s), c, moved(b, across, h + s), NOTHING, moved(a, across, h + s), NOTHING);
    }
}

/* ---- letters ------------------------------------------------------------------------------------------- */

static const hud_glyph *glyph_of(int alphabet, uint8_t sign) {
    if (sign < HUD_FIRST || sign >= HUD_FIRST + HUD_LETTERS) return NULL;
    const hud_glyph *g = &hud_glyphs[alphabet == AUREBESH][sign - HUD_FIRST];
    return g->wide ? g : NULL;
}

int can_write(int alphabet, uint8_t sign) { return glyph_of(alphabet, sign) != NULL; }

ramp ramp_of(ink top, ink bottom) { return (ramp){2, {0, 1}, {bottom, top}}; }

typedef struct node { point p; float cover; } node;

/* What of a shape without dents is above (or below) a height. */
static unsigned cut(const node *in, unsigned n, node *out, float y, int above) {
    unsigned m = 0;
    for (unsigned i = 0; i < n; i++) {
        const node *a = &in[i], *b = &in[(i + 1) % n];
        float da = above ? y - a->p.y : a->p.y - y, db = above ? y - b->p.y : b->p.y - y;
        if (da >= 0) out[m++] = *a;
        if ((da >= 0) == (db >= 0)) continue;
        float t = da / (da - db);
        out[m++] = (node){{a->p.x + (b->p.x - a->p.x) * t, a->p.y + (b->p.y - a->p.y) * t}, a->cover + (b->cover - a->cover) * t};
    }
    return m;
}

/* Fill a shape of up to four corners. The colors change evenly between two steps, so it is cut at every step. */
static void fill(const ramp *r, const node *q, unsigned n, float base, float high) {
    for (unsigned k = 0; k + 1 < r->n; k++) {
        node a[8], b[8];
        unsigned m = n;
        float low = base - r->up[k] * high, top = base - r->up[k + 1] * high;
        /* An animated letter can shrink until both stops round to the same row. */
        if (!(low > top)) continue;
        memcpy(a, q, n * sizeof *q);
        if (k) { m = cut(a, m, b, low, 1); memcpy(a, b, m * sizeof *b); }
        if (k + 2 < r->n) { m = cut(a, m, b, top, 0); memcpy(a, b, m * sizeof *b); }
        #define AT(i) a[i].p, faded(between(r->c[k], r->c[k + 1], clamp((low - a[i].p.y) / (low - top), 0, 1)), a[i].cover)
        for (unsigned i = 1; i + 1 < m; i++) triangle(AT(0), AT(i), AT(i + 1));
        #undef AT
    }
}

float text_width(const hand *h, const char *text) {
    float x = 0, k = h->high / HUD_HIGH;
    for (const char *c = text; *c; c++) {
        const hud_glyph *g = glyph_of(h->alphabet, (uint8_t)*c);
        x += g ? g->wide * k * h->narrow + h->gap : 0.42f * h->high;
    }
    return x > 0 ? x - h->gap : 0;
}

/* One layer of a letter: 0 its dark edge, 1 its glow, 2 itself. */
static void write_letter(const hand *h, const hud_glyph *g, float x, float base, int layer) {
    point p[RING], step[RING], in[RING];
    float ky = h->high / HUD_HIGH, kx = ky * h->narrow, s = soft;
    for (unsigned r = 0, first = 0; r < g->rings; r++) {
        unsigned n = hud_rings[g->ring + r];
        float area = 0;
        for (unsigned i = 0; i < n; i++) {
            const int16_t *q = hud_points[g->point + first + i];
            p[first + i] = (point){x + q[0] * kx, base - q[1] * ky};
        }
        for (unsigned i = 0; i < n; i++) {
            const point *a = &p[first + i], *b = &p[first + (i + 1) % n];
            area += a->x * b->y - b->x * a->y;
        }
        steps_out(p + first, n, step + first);
        /* The outside runs one way round and holes the other. A hole's outer side is within the letter. */
        if (area > 0) for (unsigned i = 0; i < n; i++) step[first + i] = (point){-step[first + i].x, -step[first + i].y};
        if (layer == 0) band(p + first, step + first, n, -s, h->edge, h->edge_wide, NOTHING);
        if (layer == 1) band(p + first, step + first, n, -s, h->glow, h->glow_wide, NOTHING);
        for (unsigned i = 0; i < n; i++) in[first + i] = moved(p[first + i], step[first + i], -s);
        for (unsigned i = 0; layer == 2 && i < n; i++) {
            unsigned j = first + i, k = first + (i + 1) % n;
            const node rim[4] = {{in[j], 1}, {in[k], 1}, {moved(p[k], step[k], s), 0}, {moved(p[j], step[j], s), 0}};
            fill(&h->fill, rim, 4, base, h->high);
        }
        first += n;
    }
    for (unsigned k = 0; layer == 2 && k + 2 < g->threes; k += 3) {
        const uint8_t *q = &hud_threes[g->three + k];
        const node body[3] = {{in[q[0]], 1}, {in[q[1]], 1}, {in[q[2]], 1}};
        fill(&h->fill, body, 3, base, h->high);
    }
}

void write_lit(const hand *h, const char *text, float x, float base, int align, const float *lit) {
    float wide = text_width(h, text), k = h->high / HUD_HIGH;
    if (align == 1) x -= wide;
    if (align == 2) x -= 0.5f * wide;
    for (int layer = 0; layer < 3; layer++) {
        if (layer == 0 && h->edge_wide <= 0) continue;
        if (layer == 1 && h->glow_wide <= 0) continue;
        float at = x;
        for (const char *c = text; *c; c++) {
            const hud_glyph *g = glyph_of(h->alphabet, (uint8_t)*c);
            if (lit) faint = lit[c - text];
            if (g) write_letter(h, g, at, base, layer);
            at += g ? g->wide * k * h->narrow + h->gap : 0.42f * h->high;
        }
    }
    faint = 1;
}

void write_text(const hand *h, const char *text, float x, float base, int align) { write_lit(h, text, x, base, align, NULL); }
