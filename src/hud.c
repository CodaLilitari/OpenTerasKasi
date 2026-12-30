/* OpenTerasKasi: a new display.
 *
 * With `--option hud=...` the lightsabers, names, clock and power that the game lays over a fight give way to new
 * ones, drawn at the window's resolution (psx_render_overlay), and all of its texts get new letters. The filter in
 * picture.c hands over what the game has drawn flat. The pieces of its display and its letters are not shown. What
 * they say is noted instead: how long a bar is, where a letter stands and in which color. So the new display is there
 * whenever the game's own is, and as far along.
 *
 * Nothing is written to the game's memory, no time passes for it, and its video memory stays the same. Each player of
 * an online game may choose for himself. How things are drawn is in hud_draw.c.
 */
#include <math.h>
#include <stdlib.h>
#include <string.h>

#include "devices.h"
#include "hud.h"
#include "hud_draw.h"
#include "roster.h"

#define PIECES_TABLE 0x800C2FF0u        /* the display's flat pictures, two packets of 40 bytes in each */
#define FIGHTERS     0x800AC26Cu        /* for each side: marks of won rounds as a text, life at +8, power at +12 */
#define COLUMN       0x800AB298u        /* how far apart letters of a table are, in the game's columns */
#define SMALL_FONT   0x8008B390u        /* 6 bytes for each sign from the space on: place in the page, size, offset */
#define LARGE_FONT   0x8008B818u

enum { SABER = 0, LIFE = 2, LOST = 4, STUN = 6, FRAME = 8, CELLS_LEFT = 10, CELLS_RIGHT = 15, CHARGE = 20, SPARKS = 22, PIECES = 24 };

enum {
    SCREEN = 512, LINES = 240,
    LETTER_PAGE = 0x1F, SMALL_COLORS = 0x7FFC, LARGE_COLORS = 0x7FFD,
    FULL = 4096,                        /* of life, of power and of what daunts a fighter */
    LIFE_WIDE = 126, STUN_WIDE = 120,   /* in the game's columns */
    SIDE = 24,                          /* bytes for each fighter */
    PACKET = 40,                        /* bytes of a printed letter */
    IN_COLUMNS = 4, ROUND = 32,         /* flags for print: all letters are equally far apart; the text goes round */
    LAST_SIGN = 133,                    /* the font has more, for the lists of moves: the same pictures again */
    NOTES = 200, LETTERS = 1024,        /* the pages with records have the most */
    CROWDED = 260,                      /* so many letters do without an edge */
    LIST = 3 * 65000,                   /* corners of the new display's triangles */
};

enum { NAME, SECONDS, HUNDREDTHS, ENDLESS, WON, OTHER };           /* what a line says */

typedef struct note {                   /* a line of text */
    uint32_t from, to;                  /* its packets */
    uint8_t kind, side, large;
    uint8_t column;                     /* how far apart its letters are, if that is always the same */
    uint8_t named;                      /* a fighter's name, which gets a second line */
    uint16_t slot, count, beyond;       /* its letters: those with a packet, and those outside the console's screen */
} note;

typedef struct letter {
    float x0, y0, x1, y1;
    uint32_t packet;
    uint8_t rgb[3], sign;               /* its code in the game's small font, a capital for a small letter */
    int8_t down;                        /* how much lower than a capital the game begins it */
    uint8_t wide, seen, large;          /* wide: in the font, the game may stretch it */
} letter;

typedef struct page {                   /* lines of text and their letters */
    note line[NOTES];
    letter at[LETTERS];
    unsigned lines, letters;
} page;

typedef struct half {                   /* what the game shows of one fighter */
    float life, stun, power;
    int saber, frame, named;
    char name[32];
    uint8_t blade[3];
} half;

typedef struct shown {                  /* one of the two pictures that the game draws by turns */
    int32_t y;                          /* its place in video memory */
    half side[2];
    page text;                          /* the lines that are something special */
    letter other[LETTERS];              /* and the letters of all others, until they are put into lines */
    unsigned others;
} shown;

typedef struct moving {                 /* what moves by itself, for each side */
    float blade, trail, power;          /* how long the blade is, where it ended before, how full the power */
    float hit;                          /* 1 at a hit, 0 a moment later */
    unsigned held;                      /* frames until the trail follows */
} moving;

typedef struct hud {
    int names;                          /* the alphabets for the names in a fight */
    int in_fight;                       /* the game draws its display right now */
    uint64_t fought;                    /* the frame in which it did last */
    uint32_t name[2];
    page printed[2];                    /* special lines as the game prints them, one page for each set of packets */
    shown picture[2];
    shown *drawn;                       /* the one that the filter works on, or NULL */
    moving side[2];
    int visible;                        /* was the display there the last time? */
    uint64_t when, moved;               /* the frames of the last drawing and of the last one with the display */
    psx_overlay_vertex list[LIST];
    float wide, pixel;                  /* of the picture that is being drawn */
    float column, left;                 /* where the game's own columns are in it: how wide one is, where they begin */
} hud;

static hud *it;

static uint8_t guest_byte(uint32_t address) { return psx_ram[address & (PSX_RAM_SIZE - 1u)]; }

static uint32_t guest_word(uint32_t address) {
    uint32_t value = 0;
    memcpy(&value, psx_ram + (address & (PSX_RAM_SIZE - 4u)), 4);
    return value;
}

/* ---- what the game prints and draws -------------------------------------------------------------------- */

void motk_hud_fight(int begins, uint32_t left, uint32_t right) {
    if (!it) return;
    it->in_fight = begins;
    if (!begins) return;
    it->fought = psx_frames;
    it->name[0] = left;
    it->name[1] = right;
}

void motk_hud_new_screen(void) {
    if (it) it->printed[0].lines = it->printed[0].letters = it->printed[1].lines = it->printed[1].letters = 0;
}

/* Which letter has this picture? The first one, if several share it. */
static letter letter_at(int large, uint32_t u, uint32_t v) {
    letter l;
    memset(&l, 0, sizeof l);
    for (uint32_t i = 1; i <= LAST_SIGN - ' '; i++) {
        uint32_t cell = (large ? LARGE_FONT : SMALL_FONT) + 6 * i, sign = i + ' ';
        if (guest_byte(cell) != u || guest_byte(cell + 1) != v || !guest_byte(cell + 2)) continue;
        l.sign = (uint8_t)(sign >= 'a' && sign <= 'z' ? sign - 32 : sign);
        l.down = (int8_t)guest_byte(cell + 5);
        l.wide = guest_byte(cell + 2);
        l.large = (uint8_t)large;
        break;
    }
    return l;
}

/* The names of two fighters slide in from the sides, and letters outside the console's screen have no packet. A wide view
 * shows those too: they follow the others, or come before them. */
static void slide_in(unsigned set, const note *n, uint32_t said) {
    char all[32];
    float at[33] = {0};
    unsigned length = 0;
    psx_guest_read(said, all, sizeof all);
    for (; length < 31 && all[length] >= ' '; length++) {
        uint32_t cell = LARGE_FONT + 6 * (uint32_t)(all[length] - ' ');
        at[length + 1] = at[length] + (float)(guest_byte(cell + 2) + (int8_t)guest_byte(cell + 4));
    }
    const letter *seen = &it->printed[set & 1].at[n->slot];
    for (unsigned first = 0; first < length; first++) {            /* where do those with a packet begin? */
        unsigned k = 0, end = first;
        for (; end < length && k < n->count; end++) {
            if (all[end] == ' ') continue;
            char c = all[end] >= 'a' && all[end] <= 'z' ? (char)(all[end] - 32) : all[end];
            if (seen[k].sign != (uint8_t)c) break;
            k++;
        }
        if (k < n->count || all[first] == ' ') continue;
        uint32_t xy = guest_word(n->from + 8), rgb = guest_word(n->from + 4);
        uint8_t color[3] = {(uint8_t)rgb, (uint8_t)(rgb >> 8), (uint8_t)(rgb >> 16)};
        for (unsigned i = 0; i < length; i++) {
            if ((i >= first && i < end) || all[i] == ' ') continue;
            motk_hud_beyond(set, (float)(int16_t)xy + at[i] - at[first], (float)(int16_t)(xy >> 16), LARGE_FONT + 6 * (uint32_t)(all[i] - ' '), color);
        }
        return;
    }
}

static int kind_of(int large, uint32_t text, int32_t x) {
    if (!it->in_fight) return OTHER;
    if (text == it->name[0] || text == it->name[1]) return NAME;
    if (text == FIGHTERS || text == FIGHTERS + SIDE) return WON;
    if (large && x == 260) return SECONDS;
    if (!large && (x == 278 || x == 270)) return HUNDREDTHS;
    return !large && x == SCREEN / 2 ? ENDLESS : OTHER;
}

void motk_hud_printed(unsigned set, uint32_t from, uint32_t to, uint32_t font, uint32_t text, uint32_t flags, int32_t x,
                      uint32_t said) {
    if (!it || (font != SMALL_FONT && font != LARGE_FONT)) return;
    page *p = &it->printed[set & 1];
    uint32_t count = (to - from) / PACKET;
    int large = font == LARGE_FONT, kind = kind_of(large, text, x);
    int named = large && !it->in_fight && motk_roster_is_name(text);
    /* The game takes one packet after the other. It begins again with every frame, or after what stays the same. */
    while (p->lines && p->line[p->lines - 1].from >= from) p->letters = p->line[--p->lines].slot;
    if (kind == OTHER && !named && !(flags & (IN_COLUMNS | ROUND))) return;        /* its letters say all there is */
    if (to <= from || p->lines == NOTES || count > LETTERS - p->letters) return;
    note *n = &p->line[p->lines++];
    *n = (note){from, to, (uint8_t)kind, x > SCREEN / 2, (uint8_t)large, flags & IN_COLUMNS ? guest_byte(COLUMN) : 0, (uint8_t)named,
                (uint16_t)p->letters, (uint16_t)count, 0};
    p->letters += count;
    for (uint32_t i = 0; i < count; i++) {
        uint32_t uv = guest_word(from + PACKET * i + 12);
        p->at[n->slot + i] = letter_at(large, uv & 0xFF, uv >> 8 & 0xFF);
    }
    if (named) slide_in(set, n, said);
}

/* `cell` is where the font describes the letter. */
void motk_hud_beyond(unsigned set, float x, float y, uint32_t cell, const uint8_t rgb[3]) {
    page *p = it ? &it->printed[set & 1] : NULL;
    if (!p || !p->lines || p->letters == LETTERS) return;
    note *n = &p->line[p->lines - 1];
    letter l = letter_at(n->large, guest_byte(cell), guest_byte(cell + 1));
    l.x0 = x;
    l.y0 = y;
    l.x1 = x + l.wide;
    l.y1 = y + guest_byte(cell + 3);
    memcpy(l.rgb, rgb, 3);
    l.seen = 1;
    n->beyond++;
    p->at[p->letters++] = l;
}

static void name_of(char out[32], uint32_t text) {
    unsigned n = 0;
    for (; n < 31; n++) {
        char c = (char)guest_byte(text + n);
        if (c < ' ' || c > 'z') break;
        out[n] = c >= 'a' && c <= 'z' ? (char)(c - 32) : c;
    }
    out[n] = 0;
}

/* The color of a fighter's blade. The game's fighters have theirs by name, and those without a lightsaber get one that
 * says where they belong: blue for the Rebels and their friends, red for the Empire, orange for hunters and pirates. */
static void blade_of(uint8_t rgb[3], unsigned side, const char *name) {
    static const struct { const char *name; uint8_t rgb[3]; } known[] = {
        {"LUKE", {24, 160, 255}}, {"DARTH VADER", {255, 24, 16}}, {"MARA", {205, 80, 255}},
        {"HAN", {50, 130, 255}}, {"PRINCESS", {50, 130, 255}}, {"LEIA", {50, 130, 255}}, {"CHEW", {50, 130, 255}},
        {"JAN", {50, 130, 255}}, {"C-3PO", {50, 130, 255}}, {"REBEL", {50, 130, 255}},
        {"STORM", {255, 40, 30}}, {"IMP", {255, 40, 30}}, {"ADMIRAL", {255, 40, 30}}, {"SCOUT", {255, 40, 30}},
        {"TIE", {255, 40, 30}}, {"AT-AT", {255, 40, 30}}, {"ARDEN", {255, 40, 30}},
    };
    static const uint8_t other[3] = {255, 110, 24};
    uint32_t blade = motk_roster_blade(side);
    if (blade != 0xFFFFFFu) {
        for (unsigned i = 0; i < 3; i++) rgb[i] = (uint8_t)(blade >> 8 * i);
        return;
    }
    memcpy(rgb, other, 3);
    for (unsigned i = 0; i < sizeof known / sizeof *known; i++)
        if (!strncmp(name, known[i].name, strlen(known[i].name))) { memcpy(rgb, known[i].rgb, 3); return; }
}

/* When nobody has asked for the display for a while, a movie was shown. What was there before it is gone. */
static void forget(void) {
    if (psx_frames - it->when > 2) memset(it->picture, 0, sizeof it->picture);
    it->when = psx_frames;
}

void motk_hud_begin(const psx_render_edit *e, uint32_t triangles) {
    if (!it) return;
    it->drawn = NULL;
    forget();
    for (uint32_t i = 0; i < triangles; i++) {
        if (e[i].area[0] != 0 || e[i].area[2] != SCREEN - 1 || e[i].area[3] - e[i].area[1] != LINES - 1) continue;
        it->drawn = &it->picture[e[i].area[1] >= LINES];
        memset(it->drawn, 0, sizeof *it->drawn);
        it->drawn->y = e[i].area[1];
        return;
    }
}

static int piece_of(uint32_t packet) {
    for (int i = 0; i < PIECES; i++) {
        uint32_t at = packet - guest_word(PIECES_TABLE + 4 * (uint32_t)i);
        if (at == 8 || at == 48) return i;
    }
    return -1;
}

/* A letter of a line that is something special. The packet must still have the letter that was printed into it. */
static int belongs_to_a_note(const letter *l) {
    page *to = &it->drawn->text;
    for (unsigned set = 0; set < 2; set++) {
        const page *p = &it->printed[set];
        for (unsigned k = 0; k < p->lines; k++) {
            const note *n = &p->line[k];
            uint32_t index = (l->packet - n->from) / PACKET;
            if (l->packet < n->from || l->packet >= n->to || p->at[n->slot + index].sign != l->sign || n->large != l->large) continue;
            unsigned line = 0, all = n->count + n->beyond;
            while (line < to->lines && to->line[line].from != n->from) line++;
            if (line == to->lines) {
                if (to->lines == NOTES || all > LETTERS - to->letters) return 0;
                to->line[line] = *n;
                to->line[line].slot = (uint16_t)to->letters;
                memcpy(&to->at[to->letters], &p->at[n->slot], all * sizeof *to->at);
                to->letters += all;
                to->lines++;
            }
            to->at[to->line[line].slot + index] = *l;
            if (n->kind == NAME) it->drawn->side[n->side].named = 1;
            return 1;
        }
    }
    return 0;
}

static int takes_letter(const psx_render_vertex *v, const letter *box, float u, float w) {
    if ((v->tpage & 0x1F) != LETTER_PAGE || (v->clut != SMALL_COLORS && v->clut != LARGE_COLORS)) return 0;
    letter l = letter_at(v->clut == LARGE_COLORS, (uint32_t)u, (uint32_t)w);
    if (!l.sign) return 0;
    l.x0 = box->x0; l.y0 = box->y0; l.x1 = box->x1; l.y1 = box->y1;
    l.packet = box->packet;
    memcpy(l.rgb, box->rgb, 3);
    l.seen = 1;
    if (belongs_to_a_note(&l)) return 1;
    if (!can_write(READABLE, l.sign) || it->drawn->others == LETTERS) return 0;
    it->drawn->other[it->drawn->others++] = l;
    return 1;
}

int motk_hud_takes(const psx_render_vertex *v, const psx_render_edit *e, uint32_t triangles) {
    if (!it || !it->drawn || !e->packet || !(v->flags & 1)) return 0;
    letter box = {.x0 = 1e9f, .y0 = 1e9f, .x1 = -1e9f, .y1 = -1e9f, .packet = e->packet - 4, .rgb = {v->r, v->g, v->b}};
    float u = 1e9f, w = 1e9f;
    for (uint32_t k = 0; k < 3 * triangles; k++) {
        float x = v[k].x - e->area[0], y = v[k].y - e->area[1];
        if (x < box.x0) box.x0 = x;
        if (x > box.x1) box.x1 = x;
        if (y < box.y0) box.y0 = y;
        if (y > box.y1) box.y1 = y;
        if (v[k].u < u) u = v[k].u;
        if (v[k].v < w) w = v[k].v;
    }
    if (takes_letter(v, &box, u, w)) return 1;
    /* A piece of the game's display? The table of them stays when the fight is over, and other things use the memory. */
    int piece = psx_frames - it->fought <= 8 ? piece_of(e->packet) : -1;
    if (piece < 0 || v->clut < 0x7800) return 0;
    unsigned side = piece >= CELLS_LEFT && piece < CHARGE ? piece >= CELLS_RIGHT : (unsigned)piece & 1;
    half *h = &it->drawn->side[side];
    uint32_t fighter = FIGHTERS + SIDE * side;
    switch (piece & ~1) {
    case SABER:
        h->saber = 1;
        name_of(h->name, it->name[side]);
        blade_of(h->blade, side, h->name);
        break;
    case LIFE: {
        float exact = clamp((float)(int32_t)guest_word(fighter + 8) / FULL, 0, 1), rough = (box.x1 - box.x0) / LIFE_WIDE;
        h->life = fabsf(exact - rough) < 0.02f ? exact : clamp(rough, 0, 1);
        break;
    }
    case STUN:
        h->stun = clamp((box.x1 - box.x0) / STUN_WIDE, 0, 1);
        break;
    case FRAME:
        h->frame = 1;
        h->power = clamp((float)(int32_t)guest_word(fighter + 12) / FULL, 0, 1);
        break;
    default: break;
    }
    return 1;
}

static int by_packet(const void *a, const void *b) {
    uint32_t p = ((const letter *)a)->packet, q = ((const letter *)b)->packet;
    return (p > q) - (p < q);
}

/* The other letters, line by line: print makes one packet after the other, from left to right. */
static void put_into_lines(shown *s) {
    page *to = &s->text;
    qsort(s->other, s->others, sizeof *s->other, by_packet);
    note *n = NULL;
    for (unsigned i = 0; i < s->others && to->letters < LETTERS; i++) {
        const letter *l = &s->other[i], *was = i ? l - 1 : NULL;
        float stretch = was ? (l->x1 - l->x0) / (float)l->wide - (was->x1 - was->x0) / (float)was->wide : 0;
        if (!was || l->packet - was->packet != PACKET || l->large != was->large || l->x0 < was->x0 || fabsf(stretch) > 0.2f ||
            (float)(l->y0 - l->down) != (float)(was->y0 - was->down)) {
            if (to->lines == NOTES) break;
            n = &to->line[to->lines++];
            *n = (note){.from = l->packet, .kind = OTHER, .large = l->large, .slot = (uint16_t)to->letters};
        }
        to->at[to->letters++] = *l;
        n->to = l->packet + PACKET;
        n->count++;
    }
    s->others = 0;
}

/* ---- the new display ------------------------------------------------------------------------------------ */

static const float ICE[3] = {0.52f, 0.80f, 1.0f};

static int mirrored;                                               /* the right fighter's half */

static float at(float from_edge) { return mirrored ? it->wide - from_edge : from_edge; }

/* A round bar along the display, from light to light: what it is made of at each distance from its middle. */
static void round_bar(float from, float to, float y, const float *radius, const ink *c, unsigned n, int open) {
    enum { STEPS = 10 };
    float dir = mirrored ? -1.0f : 1.0f, x0 = at(from), x1 = at(to);
    for (unsigned i = 0; i + 1 < n; i++) {
        float r0 = radius[i], r1 = radius[i + 1];
        for (float up = -1; up <= 1; up += 2)
            draw_four((point){x0, y + up * r0}, c[i], (point){x1, y + up * r0}, c[i], (point){x1, y + up * r1}, c[i + 1], (point){x0, y + up * r1}, c[i + 1]);
        for (int end = open; end < 2; end++) {
            float x = end ? x1 : x0, way = end ? dir : -dir;
            for (unsigned k = 0; k < STEPS; k++) {
                float a = 3.14159265f * ((float)k / STEPS - 0.5f), b = 3.14159265f * ((float)(k + 1) / STEPS - 0.5f);
                point pa = {way * cosf(a), sinf(a)}, pb = {way * cosf(b), sinf(b)}, o = {x, y};
                draw_four(moved(o, pa, r0), c[i], moved(o, pb, r0), c[i], moved(o, pb, r1), c[i + 1], moved(o, pa, r1), c[i + 1]);
            }
        }
    }
}

typedef struct metal { float base[3], shine; } metal;
static const metal STEEL = {{0.60f, 0.64f, 0.70f}, 1.0f}, DARK = {{0.26f, 0.28f, 0.32f}, 0.45f},
                   RUBBER = {{0.085f, 0.09f, 0.11f}, 0.22f}, COPPER = {{0.62f, 0.33f, 0.20f}, 0.6f};

/* A piece of the hilt: a turned body, from one radius to another, lit from above. */
static void turned(float from, float to, float y, float r0, float r1, const metal *m) {
    static const float across[] = {-1, -0.84f, -0.56f, -0.36f, -0.1f, 0.3f, 0.66f, 0.88f, 1};
    static const float body[] = {0.22f, 0.52f, 0.98f, 1.12f, 0.80f, 0.50f, 0.30f, 0.40f, 0.20f};
    static const float high[] = {0, 0.04f, 0.34f, 0.46f, 0.06f, 0, 0, 0.05f, 0};
    enum { N = sizeof across / sizeof *across };
    ink c[N];
    float x0 = at(from), x1 = at(to), s = it->pixel;
    for (unsigned i = 0; i < N; i++) {
        float w = high[i] * m->shine;
        c[i] = solid(m->base[0] * body[i] + w, m->base[1] * body[i] + w, m->base[2] * body[i] + w, 1);
    }
    for (unsigned i = 0; i + 1 < N; i++)
        draw_four((point){x0, y + across[i] * r0}, c[i], (point){x1, y + across[i] * r1}, c[i],
             (point){x1, y + across[i + 1] * r1}, c[i + 1], (point){x0, y + across[i + 1] * r0}, c[i + 1]);
    draw_four((point){x0, y - r0}, c[0], (point){x1, y - r1}, c[0], (point){x1, y - r1 - s}, NOTHING, (point){x0, y - r0 - s}, NOTHING);
    draw_four((point){x0, y + r0}, c[N - 1], (point){x1, y + r1}, c[N - 1], (point){x1, y + r1 + s}, NOTHING, (point){x0, y + r0 + s}, NOTHING);
}

enum { HILT = 82 };

static void hilt(float from, float y, const float c[3], float lit) {
    static const struct { float from, to, r0, r1; const metal *m; } part[] = {
        {0, 2.5f, 5.6f, 7.4f, &DARK}, {2.5f, 8, 7.8f, 7.8f, &STEEL}, {8, 10, 6.4f, 6.4f, &DARK},
        {10, 13, 7.6f, 7.6f, &RUBBER}, {13, 14.5f, 6.3f, 6.3f, &RUBBER}, {14.5f, 17.5f, 7.6f, 7.6f, &RUBBER}, {17.5f, 19, 6.3f, 6.3f, &RUBBER},
        {19, 22, 7.6f, 7.6f, &RUBBER}, {22, 23.5f, 6.3f, 6.3f, &RUBBER}, {23.5f, 26.5f, 7.6f, 7.6f, &RUBBER}, {26.5f, 28, 6.3f, 6.3f, &RUBBER},
        {28, 31, 7.6f, 7.6f, &RUBBER}, {31, 32.5f, 6.6f, 6.6f, &DARK},
        {32.5f, 35, 8.4f, 8.4f, &STEEL}, {35, 53, 7.3f, 7.3f, &STEEL}, {53, 55, 8.2f, 8.2f, &DARK},
        {55, 57, 5.6f, 5.2f, &DARK}, {57, 63, 4.6f, 4.6f, &COPPER}, {63, 67, 5.0f, 7.8f, &DARK},
        {67, 70, 8.6f, 8.6f, &STEEL}, {70, 78, 7.9f, 7.9f, &STEEL}, {78, 80, 8.8f, 8.8f, &STEEL}, {80, HILT, 6.8f, 6.0f, &DARK},
    };
    /* The switch stands out at the top. */
    draw_box(fminf(at(from + 39), at(from + 50)), y - 9.6f, fmaxf(at(from + 39), at(from + 50)), y - 6, solid(0.62f, 0.66f, 0.72f, 1), solid(0.20f, 0.22f, 0.26f, 1));
    for (unsigned i = 0; i < sizeof part / sizeof *part; i++)
        turned(from + part[i].from, from + part[i].to, y, part[i].r0, part[i].r1, part[i].m);
    /* Grooves around the shroud, a dark plate with a light in the blade's color. */
    for (int i = 0; i < 3; i++) turned(from + 71.6f + 2.2f * (float)i, from + 72.4f + 2.2f * (float)i, y, 7.9f, 7.9f, &DARK);
    float x0 = fminf(at(from + 38), at(from + 50.5f)), x1 = fmaxf(at(from + 38), at(from + 50.5f));
    draw_box(x0, y - 2.6f, x1, y + 2.4f, solid(0.05f, 0.06f, 0.08f, 1), solid(0.12f, 0.13f, 0.16f, 1));
    float l0 = fminf(at(from + 45), at(from + 49)), l1 = fmaxf(at(from + 45), at(from + 49));
    ink light = solid(0.35f + 0.65f * c[0], 0.35f + 0.65f * c[1], 0.35f + 0.65f * c[2], 1);
    draw_box(l0, y - 1.3f, l1, y + 1.1f, between(solid(0.1f, 0.1f, 0.12f, 1), light, lit), between(solid(0.08f, 0.08f, 0.1f, 1), light, lit));
    float d0 = fminf(at(from + 40), at(from + 43)), d1 = fmaxf(at(from + 40), at(from + 43));
    draw_box(d0, y - 0.9f, d1, y + 0.7f, solid(0.42f, 0.44f, 0.48f, 1), solid(0.30f, 0.32f, 0.35f, 1));
}

/* The blade. Its end is round, its light spreads. */
static void blade(float from, float to, float y, const float c[3], float bright) {
    enum { N = 8 };
    static const float radius[N] = {0, 2.3f, 3.6f, 4.6f, 5.6f, 8.0f, 12.0f, 19.0f};
    float white = 0.94f, end = fmaxf(from, to - 4.2f);
    ink l[N];
    l[0] = l[1] = solid(white + 0.06f * c[0], white + 0.06f * c[1], white + 0.06f * c[2], 1);
    l[2] = solid(0.55f + 0.45f * c[0], 0.55f + 0.45f * c[1], 0.55f + 0.45f * c[2], 1);
    l[3] = solid(0.10f + 0.90f * c[0], 0.10f + 0.90f * c[1], 0.10f + 0.90f * c[2], 0.92f);
    l[4] = (ink){0.62f * c[0] * bright, 0.62f * c[1] * bright, 0.62f * c[2] * bright, 0.35f};
    l[5] = shine(c, 0.34f * bright);
    l[6] = shine(c, 0.13f * bright);
    l[7] = NOTHING;
    if (to > from) round_bar(from, end, y, radius, l, N, 0);
}

/* A shadow keeps the hilt apart from what is behind it. */
static void hilt_shadow(float from, float y) {
    static const float radius[] = {0, 7.5f, 13};
    const ink dark[] = {solid(0, 0, 0, 0.5f), solid(0, 0, 0, 0.46f), NOTHING};
    round_bar(from + 6, from + HILT - 6, y, radius, dark, 3, 0);
}

/* Where the blade has been: dark, with its full length marked. */
static void track(float from, float to, float y, const float c[3]) {
    static const float radius[] = {0, 2.6f, 5.4f};
    const ink dark[] = {solid(0.01f, 0.02f, 0.04f, 0.62f), solid(0.01f, 0.02f, 0.04f, 0.55f), NOTHING};
    static const float thin[] = {0, 0.35f, 1.1f};
    const ink line[] = {shine(c, 0.42f), shine(c, 0.34f), NOTHING};
    round_bar(from, to - 3, y, radius, dark, 3, 0);
    round_bar(from, to - 3, y, thin, line, 3, 0);
    float x = at(to), in = at(to - 3.2f);
    const point end[] = {{in, y - 6}, {x, y - 6}, {x, y + 6}, {in, y + 6}};
    draw_stroke(end, 4, 1.2f, solid(0.72f, 0.86f, 1, 0.75f));
}

static void name(float from, float y, const half *h, const float c[3]) {
    hand a = {AUREBESH, 13, 1, 2.1f, ramp_of(solid(1, 1, 1, 1), solid(0.62f + 0.30f * c[0], 0.70f + 0.24f * c[1], 0.74f + 0.24f * c[2], 1)),
              solid(0, 0.01f, 0.03f, 0.85f), NOTHING, 3.4f, 0};
    if (it->names & AUREBESH) {
        write_text(&a, h->name, at(from), y + a.high, mirrored);
        y += a.high + 5.5f;
    }
    if (!(it->names & READABLE)) return;
    a.alphabet = READABLE;
    if (it->names & AUREBESH) {
        a.high = 8.4f;
        a.gap = 1.7f;
        a.edge_wide = 2.8f;
        a.fill = ramp_of(solid(0.80f, 0.90f, 1, 0.95f), solid(0.80f, 0.90f, 1, 0.95f));
    }
    write_text(&a, h->name, at(from), y + a.high, mirrored);
}

/* Four cells for the power, filled one after the other. */
static void power(float from, const half *h, float full, const float c[3], uint64_t frame) {
    const float y0 = 446, y1 = 458, lean = 8, gap = 4.5f, wide = it->wide > 700 ? 62 : 51;
    float value = full * 4;
    int all = h->power >= 4095.0f / FULL;
    float pulse = 0.5f + 0.5f * sinf((float)(frame % 60) * 6.2831853f / 60);
    for (unsigned i = 0; i < 4; i++) {
        float d = from + (float)i * (wide + gap), part = clamp(value - (float)i, 0, 1);
        point cell[4] = {{at(d), y1}, {at(d + lean), y0}, {at(d + wide + lean), y0}, {at(d + wide), y1}};
        draw_plate(cell, 4, solid(0.01f, 0.03f, 0.07f, 0.72f), solid(0.02f, 0.06f, 0.12f, 0.60f));
        if (part > 0.004f) {
            point fill[4] = {{at(d + 1.2f), y1 - 1.6f}, {at(d + lean - 0.8f), y0 + 1.6f},
                             {at(d + lean - 0.8f + (wide - 0.4f) * part), y0 + 1.6f}, {at(d + 1.2f + (wide - 0.4f) * part), y1 - 1.6f}};
            int whole_cell = part >= 1;
            ink top = whole_cell ? solid(0.80f, 0.95f, 1, 1) : solid(0.30f, 0.62f, 0.95f, 0.95f);
            ink low = whole_cell ? solid(0.16f, 0.56f, 1, 1) : solid(0.05f, 0.24f, 0.62f, 0.95f);
            if (all) {
                top = solid(0.86f + 0.14f * c[0], 0.86f + 0.14f * c[1], 0.86f + 0.14f * c[2], 1);
                low = solid(0.15f + 0.85f * c[0], 0.15f + 0.85f * c[1], 0.15f + 0.85f * c[2], 1);
            }
            draw_plate(fill, 4, top, low);
            if (all) draw_halo(fill, 4, 9 + 4 * pulse, shine(c, 0.45f + 0.35f * pulse));
            else if (whole_cell) draw_halo(fill, 4, 6, shine(ICE, 0.34f));
        }
        draw_outline(cell, 4, 1, solid(0.55f, 0.76f, 0.96f, 0.80f));
    }
    /* What it is, in small letters: decoration, like the rest of a cockpit. */
    hand a = {AUREBESH, 5.6f, 1, 1.1f, ramp_of(solid(0.70f, 0.86f, 1, 0.85f), solid(0.70f, 0.86f, 1, 0.85f)), solid(0, 0, 0, 0.6f), NOTHING, 2, 0};
    write_text(&a, "POWER", at(from + lean + 1), y0 - 4.5f, mirrored);
}

/* A letter's mark for a won round: V for victory, P for perfect, a clock, a cross, or an arrow over the edge. */
static void mark(float x, float y, uint8_t sign) {
    const ink light = solid(0.70f, 0.93f, 1, 1), dark = solid(0, 0.02f, 0.05f, 0.75f);
    const float r = 6;
    if (sign == '{' || sign == '|') {
        hand a = {READABLE, 11, 1, 0, ramp_of(light, solid(0.36f, 0.72f, 1, 1)), dark, shine(ICE, 0.35f), 3, 5};
        write_text(&a, sign == '{' ? "V" : "P", x, y + 5.5f, 2);
        return;
    }
    for (int pass = 0; pass < 2; pass++) {
        float wide = pass ? 1.8f : 5;
        ink c = pass ? light : faded(dark, 0.75f);
        if (sign == 127) {
            point ring[17], hands[3] = {{x, y - 3.6f}, {x, y}, {x + 2.6f, y}};
            for (unsigned i = 0; i < 16; i++) ring[i] = (point){x + r * cosf((float)i * 0.39269908f), y + r * sinf((float)i * 0.39269908f)};
            draw_outline(ring, 16, wide, c);
            draw_stroke(hands, 3, pass ? 1.4f : 4, c);
        } else if (sign == 128) {
            const point a[2] = {{x - 4, y - 5}, {x + 4, y + 5}}, b[2] = {{x + 4, y - 5}, {x - 4, y + 5}};
            draw_stroke(a, 2, wide + 0.4f, c);
            draw_stroke(b, 2, wide + 0.4f, c);
        } else if (sign == 129) {
            const point a[3] = {{x - 5, y - 4}, {x + 2, y - 4}, {x + 2, y + 4}}, b[3] = {{x - 1.6f, y + 1.4f}, {x + 2, y + 5.2f}, {x + 5.6f, y + 1.4f}};
            draw_stroke(a, 3, wide, c);
            draw_stroke(b, 3, wide, c);
        }
    }
}

static void clock_of(const page *text) {
    char seconds[4] = "", hundredths[3] = "  ";
    int endless = 0, shown_at_all = 0;
    unsigned n = 0;
    for (unsigned k = 0; k < text->lines; k++) {
        const note *l = &text->line[k];
        const letter *s = &text->at[l->slot];
        if (l->kind == SECONDS) for (unsigned i = 0; i < l->count && n < 3; i++) if (s[i].seen) seconds[n++] = (char)s[i].sign;
        if (l->kind == HUNDREDTHS && s->seen) hundredths[s->x0 > 268] = (char)s->sign;
        if (l->kind == ENDLESS) endless = 1;
        shown_at_all |= l->kind == SECONDS || l->kind == ENDLESS;
    }
    if (!shown_at_all) return;
    float x = 0.5f * it->wide;
    const point p[] = {{x - 28, 17}, {x + 28, 17}, {x + 39, 28}, {x + 39, 50}, {x + 28, 61}, {x - 28, 61}, {x - 39, 50}, {x - 39, 28}};
    int late = !endless && atoi(seconds) < 10;
    draw_halo(p, 8, 9, solid(0, 0, 0, 0.35f));
    draw_plate(p, 8, solid(0.02f, 0.05f, 0.10f, 0.66f), solid(0.01f, 0.03f, 0.07f, 0.74f));
    draw_outline(p, 8, 1.1f, late ? solid(1, 0.42f, 0.30f, 0.85f) : solid(0.52f, 0.76f, 0.98f, 0.80f));
    if (endless) {
        enum { STEPS = 64 };
        point ring[STEPS];
        for (unsigned i = 0; i < STEPS; i++) {
            float a = (float)i * 6.2831853f / STEPS;
            ring[i] = (point){x + 17 * cosf(a) / (1 + sinf(a) * sinf(a)) * 1.15f, 39 + 26 * sinf(a) * cosf(a) / (1 + sinf(a) * sinf(a)) * 0.95f};
        }
        for (unsigned i = 0; i < STEPS; i++) {
            const point two[2] = {ring[i], ring[(i + 1) % STEPS]};
            draw_stroke(two, 2, 3.4f, solid(0.86f, 0.95f, 1, 1));
        }
        return;
    }
    hand a = {READABLE, 25, 0.92f, 3, ramp_of(solid(1, 1, 1, 1), solid(0.62f, 0.82f, 1, 1)), solid(0, 0, 0, 0.55f), NOTHING, 2.2f, 0};
    if (late) a.fill = ramp_of(solid(1, 0.86f, 0.80f, 1), solid(1, 0.36f, 0.24f, 1));
    /* Digits of the same width, so that nothing jumps. */
    float cell = text_width(&a, "0") + a.gap, left = x - 7.5f - 0.5f * cell * (float)(n > 1 ? n : 2);
    if (n == 1) left += cell;
    for (unsigned i = 0; i < n; i++) {
        const char one[2] = {seconds[i], 0};
        write_text(&a, one, left + cell * ((float)i + 0.5f), 51.5f, 2);
    }
    a.high = 9.4f;
    a.gap = 1.5f;
    a.edge_wide = 0;
    cell = text_width(&a, "0") + a.gap;
    for (unsigned i = 0; i < 2; i++) {
        const char one[2] = {hundredths[i], 0};
        write_text(&a, one, x + 17 + cell * ((float)i + 0.5f), 35.9f, 2);
    }
}

/* How far a letter is faded in: the game shows that by its color alone. */
static float light_of(const uint8_t rgb[3]) { return clamp(fmaxf(fmaxf(rgb[0], rgb[1]), rgb[2]) / 200.0f, 0, 1); }

/* The game's color for a text, as ours: its yellow becomes a white like ice. */
static void tone(const uint8_t rgb[3], float c[3]) {
    float most = fmaxf(fmaxf(rgb[0], rgb[1]), rgb[2]);
    for (unsigned i = 0; i < 3; i++) c[i] = most > 0 ? (float)rgb[i] / most : 0;
    if (c[0] > 0.9f && c[1] > 0.9f && c[2] < 0.8f) { c[0] = 0.86f; c[1] = 0.95f; c[2] = 1; }
    else if (c[2] >= 0.99f && c[0] < 0.7f && fabsf(c[0] - c[1]) < 0.05f) { c[0] = 0.42f; c[1] = 0.66f; }      /* its blue */
}

/* Large letters shine like metal under a wide sky. */
static ramp chrome(const float c[3]) {
    static const float up[] = {0, 0.41f, 0.47f, 0.53f, 1}, light[] = {1.0f, 0.80f, 0.46f, 1.0f, 1.0f}, white[] = {0.88f, 0.12f, 0.02f, 0.46f, 0.96f};
    ramp r = {.n = 5};
    for (unsigned i = 0; i < 5; i++) {
        float k[3];
        for (unsigned j = 0; j < 3; j++) k[j] = (c[j] + (1 - c[j]) * white[i]) * light[i];
        r.up[i] = up[i];
        r.c[i] = solid(k[0], k[1], k[2], 1);
    }
    return r;
}

static int before(const letter *a, const letter *b, float row) {
    float ya = a->y0 - a->down, yb = b->y0 - b->down;
    return fabsf(ya - yb) > row ? ya < yb : a->x0 < b->x0;
}

/* The same color, but for its brightness? Light runs through some of the game's titles, letter by letter. */
static int same_color(const uint8_t a[3], const uint8_t b[3]) {
    float p[3], q[3];
    if (light_of(a) < 0.1f || light_of(b) < 0.1f) return 1;
    tone(a, p);
    tone(b, q);
    return fabsf(p[0] - q[0]) + fabsf(p[1] - q[1]) + fabsf(p[2] - q[2]) < 0.15f;
}

static int is_arrow(uint8_t sign) { return sign == '<' || sign == '>' || sign == '#' || sign == '$' || sign >= 130; }

/* Do two letters that follow each other belong to one word? */
static int together(const letter *a, const letter *b, float row, float stretch, int large, int column) {
    if (fabsf((float)(b->y0 - b->down) - (float)(a->y0 - a->down)) > row || !same_color(a->rgb, b->rgb) || is_arrow(a->sign) != is_arrow(b->sign)) return 0;
    if (column) return b->x0 - a->x0 < 1.5f * (float)column * stretch;
    return b->x0 - a->x1 < (large ? 8 : 4) * stretch;
}

/* A line of text in our letters. Each word stays where the game has put it, and is stretched as far. */
static void other_line(const note *l, const letter *at_first, float edge, int fight, int crowded) {
    enum { MOST = 200, WORDS = 48, LONGEST = 40 };
    const letter *s[MOST];
    unsigned n = 0;
    int large = l->large;
    float row = large ? 14 : 5, sum = 0, was_wide = 0, has_wide = 0;
    for (unsigned i = 0; i < l->count + l->beyond && n < MOST; i++) {
        const letter *k = &at_first[i];
        if (!k->seen) continue;
        unsigned j = n++;
        for (; j && before(k, s[j - 1], row); j--) s[j] = s[j - 1];
        s[j] = k;
        sum += 0.5f * (k->x0 + k->x1);
        was_wide += k->wide;
        has_wide += k->x1 - k->x0;
    }
    if (!n) return;
    float middle = sum / (float)n, stretch = was_wide > 0 ? has_wide / was_wide : 1, shift = it->left, column = it->column;
    /* In a fight, what stands at a side goes with the names there: the game has them in column 16. */
    if (fight && middle < 170) shift = edge + 2 - 16 * column;
    if (fight && middle > 342) shift = it->wide - SCREEN * column - (edge + 2 - 16 * column);
    int above = fight && !large && s[0]->y0 - s[0]->down < 19;          /* above the lightsabers there is less room */
    struct { char text[LONGEST]; float lit[LONGEST], x0, x1, y; uint8_t rgb[3]; } word[WORDS];
    unsigned words = 0;
    for (unsigned i = 0; i < n && words < WORDS; words++) {
        unsigned k = 0, first = i;
        memcpy(word[words].rgb, s[first]->rgb, 3);
        do {
            if (light_of(s[i]->rgb) > light_of(word[words].rgb)) memcpy(word[words].rgb, s[i]->rgb, 3);
            word[words].lit[k] = light_of(s[i]->rgb);
            word[words].text[k++] = (char)s[i++]->sign;
        } while (i < n && k + 1 < LONGEST && together(s[i - 1], s[i], row, stretch, large, l->column));
        word[words].text[k] = 0;
        word[words].x0 = s[first]->x0 * column + shift;
        word[words].x1 = s[i - 1]->x1 * column + shift;
        word[words].y = (s[first]->y0 - s[first]->down) * 2;
    }
    float scale = large ? (s[0]->y1 - s[0]->y0) / 29.0f : 1;
    hand h = {READABLE, large ? 45 * scale : above ? 9.5f : 12.2f, 1, large ? 5.5f * scale : 1.8f, {0}, NOTHING, NOTHING, large ? 5 * scale : crowded ? 0 : 3, 0};
    float narrow = (large ? 1 : 0.92f) * stretch * column / 1.25f;        /* 1.25: how wide a console's column is in 4:3 */
    for (unsigned i = 0; i < words; i++) {
        float was = word[i].x1 - word[i].x0, wide = text_width(&h, word[i].text);
        if (strlen(word[i].text) > 2 && wide * narrow > was + 2) narrow = (was + 2) / wide;
    }
    h.narrow = narrow < 0.5f ? 0.5f : narrow;
    h.gap *= h.narrow;
    for (unsigned i = 0; i < words; i++) {
        float c[3];
        tone(word[i].rgb, c);
        h.edge = solid(0, 0.01f, 0.04f, large ? 0.9f : 0.8f);
        h.fill = large ? chrome(c) : ramp_of(solid(0.35f + 0.65f * c[0], 0.35f + 0.65f * c[1], 0.35f + 0.65f * c[2], 1), solid(c[0] * 0.94f, c[1] * 0.94f, c[2] * 0.94f, 1));
        float centre = above ? 14 : word[i].y + (large ? 29 * scale : 10);
        write_lit(&h, word[i].text, 0.5f * (word[i].x0 + word[i].x1), centre + 0.5f * h.high, 2, word[i].lit);
    }
    if (!l->named || !(it->names & AUREBESH)) return;
    /* Where two fighters meet: the name once more above it, small and in the color of the blade. */
    char all[64];
    size_t used = 0;
    for (unsigned i = 0; i < words; i++) {
        size_t length = strlen(word[i].text);
        if (used + length + 2 >= sizeof all) break;
        if (i) all[used++] = ' ';
        memcpy(all + used, word[i].text, length);
        used += length;
    }
    all[used] = '\0';
    uint8_t blade[3];
    blade_of(blade, word[0].y > LINES, all);
    ink light = solid(0.30f + 0.70f * (float)blade[0] / 255, 0.30f + 0.70f * (float)blade[1] / 255, 0.30f + 0.70f * (float)blade[2] / 255, light_of(word[0].rgb));
    hand a = {AUREBESH, 10, 1, 2.2f, ramp_of(light, light), NOTHING, NOTHING, 0, 0};
    write_text(&a, all, 0.5f * (word[0].x0 + word[words - 1].x1), word[0].y + 29 * scale - 0.5f * h.high - 7, 2);
}

static float noise(uint32_t n) {
    n = (n ^ 61u ^ (n >> 16)) * 9u;
    n = (n ^ (n >> 4)) * 0x27D4EB2Du;
    return (float)((n ^ (n >> 15)) & 0xFFFFu) / 65535.0f;
}

/* What moves by itself between two pictures of the game. */
static void go_on(const shown *s) {
    int first = !it->visible;
    uint64_t passed = first ? 0 : psx_frames - it->moved;
    float t = clamp((float)passed, 0, 30);
    it->visible = 1;
    it->moved = psx_frames;
    for (unsigned i = 0; i < 2; i++) {
        moving *m = &it->side[i];
        const half *h = &s->side[i];
        if (first) *m = (moving){.power = h->power};
        if (h->life < m->blade - 0.002f) {                          /* hit */
            if (m->trail < m->blade) m->trail = m->blade;
            m->held = 24;
            m->hit = 1;
            m->blade = h->life;
        } else m->blade += clamp(h->life - m->blade, 0, 0.055f * t);    /* switched on, also for a new round */
        if (m->held > passed) m->held -= (unsigned)passed;
        else {
            m->held = 0;
            m->trail -= 0.011f * t;
        }
        if (m->trail < m->blade) m->trail = m->blade;
        m->hit = clamp(m->hit - 0.07f * t, 0, 1);
        m->power += (h->power - m->power) * (1 - powf(0.80f, t));
        if (fabsf(m->power - h->power) < 0.0015f) m->power = h->power;
    }
}

static void draw(const shown *s, uint64_t frame) {
    float edge = it->wide > 700 ? 24 : 13, y = 39;
    float start = edge + HILT, end = 0.5f * it->wide - 39 - 11;
    if (s->side[0].saber || s->side[1].saber) go_on(s);
    else it->visible = 0;
    clock_of(&s->text);
    for (unsigned i = 0; i < 2; i++) {
        const half *h = &s->side[i];
        const moving *m = &it->side[i];
        float c[3] = {(float)h->blade[0] / 255, (float)h->blade[1] / 255, (float)h->blade[2] / 255};
        float whole_blade = end - start, tip = start + whole_blade * m->blade;
        mirrored = (int)i;
        if (h->saber) {
            float unrest = noise((uint32_t)frame * 2u + i), bright = 0.93f + 0.07f * unrest + 0.6f * m->hit;
            if (h->life < 0.2f) bright *= 0.72f + 0.38f * noise((uint32_t)(frame / 3) * 2u + i + 77u);
            hilt_shadow(edge, y);
            track(start, end, y, c);
            if (m->trail > m->blade + 0.004f) {
                static const float radius[] = {0, 1.6f, 3.2f, 8};
                float w = 0.25f + 0.75f * m->hit, a = 0.9f;        /* white for a moment, then in its own color */
                const ink ember[] = {solid(w + (1 - w) * c[0], w + (1 - w) * c[1], w + (1 - w) * c[2], a),
                                     solid(w * 0.6f + (1 - w * 0.6f) * c[0], w * 0.6f + (1 - w * 0.6f) * c[1], w * 0.6f + (1 - w * 0.6f) * c[2], 0.7f * a),
                                     shine(c, 0.32f), NOTHING};
                round_bar(tip - 4, start + whole_blade * m->trail - 3, y, radius, ember, 4, 0);
            }
            if (m->blade > 0) blade(start - 3, tip, y, c, bright);
            hilt(edge, y, c, h->life > 0 ? 1.0f : 0.0f);
            if (h->stun > 0.004f) {                                /* the game's thin line: how dazed he is */
                static const float radius[] = {0, 0.7f, 1.5f};
                const ink line[] = {solid(1, 1, 1, 0.95f), solid(0.85f, 0.94f, 1, 0.9f), NOTHING};
                round_bar(start + 2, start + 2 + (whole_blade - 6) * h->stun, y + 11, radius, line, 3, 0);
            }
            if (h->named) name(edge + 2, y + 17, h, c);
        }
        if (h->frame) power(edge, h, m->power, c, frame);
    }
    mirrored = 0;
    for (unsigned k = 0; k < s->text.lines; k++) {
        const note *l = &s->text.line[k];
        const letter *p = &s->text.at[l->slot];
        if (l->kind == OTHER) other_line(l, p, edge, s->side[0].saber, s->text.letters > CROWDED);
        if (l->kind != WON) continue;
        for (unsigned i = 0; i < l->count; i++) {
            if (!p[i].seen) continue;
            float from_end = l->side ? p[i].x0 - 296 : 216 - p[i].x1;
            mirrored = l->side;
            mark(at(end - 6 - from_end * 0.9f), y + 24, p[i].sign);
        }
    }
    mirrored = 0;
}

static uint32_t overlay(const psx_overlay_view *view, const psx_overlay_vertex **vertices) {
    shown *s = &it->picture[view->display_y >= LINES];
    int num, den;
    forget();
    if (view->display_x || view->display_y != s->y) return 0;
    psx_gte_get_widescreen(&num, &den);
    it->wide = view->width;
    it->pixel = view->pixel;
    it->column = view->width / SCREEN * (float)num / (float)den;   /* the wide view shows flat pictures narrower */
    it->left = 0.5f * (view->width - SCREEN * it->column);
    if (s->others) put_into_lines(s);
    draw_begin(it->list, LIST, view->pixel);
    draw(s, psx_frames);
    *vertices = it->list;
    return draw_end();
}

int motk_hud_init(void) {
    const char *wanted = psx_picture_option("hud");
    if (!wanted || !*wanted || !strcmp(wanted, "0") || !psx_gpu_hw) return 0;
    it = calloc(1, sizeof *it);
    if (!it) return 0;
    it->fought = it->when = (uint64_t)-100;
    it->names = !strcmp(wanted, "aurebesh") ? AUREBESH : !strcmp(wanted, "basic") ? READABLE : AUREBESH | READABLE;
    psx_render_overlay = overlay;
    return 1;
}
