/* Fighter registration runs after the game has loaded a PLR into one of
 * two slots. The addresses below identify records within those files. No
 * commands, combo lists, model files or samples are embedded in the port. */
#include "overlay.h"
#include "commands.h"
#include "specials.h"
#include "port_names.h"

struct layout {
    uint16_t player, scale, moves, commands, rows, buttons;
    uint16_t update, interrupt, charged;
    uint16_t count;
};

static const struct layout layouts[] = {
/*    owner   scale   moves   keys    rows    buttons tick    cancel  charge  moves */
    {0x7bcc, 0x7ba8, 0x2518, 0x57dc, 0x75c4, 0x76fc, 0x1ae8, 0x1e84, 0x2460, 171},
    {0x702c, 0x6f2c, 0x2850, 0x581c, 0x6998, 0x6a7c, 0x1a94, 0x1f88, 0x2774, 161},
    {0x7898, 0x72b4, 0x3080, 0x60e4, 0x6d80, 0x6e2c, 0x259c, 0x295c, 0x2fc8, 163},
    {0x7d6c, 0x6644, 0x28dc, 0x53e8, 0x609c, 0x619c, 0x1fdc, 0x2280, 0x2844, 145},
    {0x7794, 0x7760, 0x288c, 0x5ccc, 0x71b4, 0x72b4, 0x20a0, 0x1d74, 0x26e4, 176},
    {0x79f8, 0x781c, 0x3044, 0x6308, 0x7208, 0x7340, 0x2670, 0x2234, 0x2f90, 171},
    {0x8420, 0x8194, 0x3a18, 0x6cdc, 0x7ccc, 0x7cec, 0x2e70, 0x32fc,      0, 171},
    {0x8460, 0x83a8, 0x37e4, 0x6cbc, 0x7dcc, 0x7eb0, 0x2e04, 0x3144, 0x3700, 178},
    {0x77e4, 0x738c, 0x3320, 0x62ec, 0x6e38, 0x6ee4, 0x25d8, 0x2bf8, 0x326c, 161}
};

static void fighter_limits(enum template_id id, int32_t *out) {
    /* Horizontal and vertical limits, speed, turning, contact radius. */
    static const int16_t limits[][4] = {
        {-60,39,-120,90}, {-57,37,-114,85}, {-69,45,-138,103},
        {-51,33,-132,71}, {-58,38,-117,88}, {-42,37,-114,85},
        {-60,39,-120,90}, {-55,36,-111,89}, {-49,43,-130,104}
    };
    int agile = id == THOK || id == HOAR || id == LUKE || id == VADER;
    for (int i = 0; i < 4; ++i) out[i] = limits[id][i];
    out[4] = agile ? 8000 : id == LEIA ? 18000 : 16000;
    out[5] = agile ? 14000 : id == LEIA ? 22000 : id == FETT || id == CHEWIE ? 20000 : 18000;
    out[6] = 683;
    out[7] = 1365;
    out[8] = id == THOK ? 626 : id == CHEWIE || id == VADER ? 594 : 432;
}

static void register_effects(enum template_id id, ref base, struct move *m) {
    m[68].effect = base + layouts[id].interrupt;
    if (id != THOK) m[71].effect = FUNCTION(start_restore);
    if (id == SOLO || id == ARDEN) {
        m[94].effect = FUNCTION(land_reversed);
        m[94].twist = 2048;
    }
    switch (id) {
    case SOLO:
        m[104].effect = m[131].effect = m[144].effect = base + 0x1008;
        for (int i = 111; i <= 115; ++i) m[i].effect = base + 0x11e0;
        m[121].effect = m[122].effect = m[159].effect = m[160].effect = m[147].effect = base + 0x11e0;
        m[118].effect = base + 0x1818;
        m[93].effect = m[128].effect = base + 0x24e0;
        m[80].flags |= 2;
        m[125].flags |= 2;
        m[127].flags |= 2;
        break;
    case ARDEN:
        m[94].kind = 30;
        m[120].effect = base + 0x2818;
        m[110].effect = m[116].effect = base + 0x1028;
        m[111].effect = base + 0x1760;
        m[83].effect = m[92].effect = m[101].effect = m[103].effect = base + 0x14e4;
        m[104].effect = m[143].effect = m[154].effect = base + 0x14e4;
        m[119].flags |= 2;
        m[146].flags |= 2;
        m[147].flags |= 2;
        break;
    case CHEWIE:
        m[80].effect = m[118].effect = base + 0x153c;
        m[104].effect = base + 0x1db0;
        m[103].effect = m[158].effect = m[117].effect = base + 0x217c;
        m[111].effect = base + 0x1c10;
        m[92].effect = m[105].effect = base + 0x3048;
        m[116].flags |= 2;
        m[133].flags |= 2;
        m[139].flags |= 2;
        break;
    case THOK:
        m[100].effect = base + 0x1d0c;
        m[119].effect = base + 0x1858;
        m[108].effect = base + 0x27bc;
        m[107].flags |= 2;
        m[115].flags |= 2;
        break;
    case HOAR:
        m[137].effect = m[138].effect = base + 0x1380;
        m[122].effect = m[124].effect = base + 0x2854;
        m[117].effect = base + 0x27bc;
        m[118].effect = m[119].effect = base + 0x1960;
        m[161].effect = base + 0x16b8;
        m[116].flags |= 2;
        m[131].flags |= 2;
        m[134].flags |= 2;
        break;
    case LUKE:
        m[124].effect = m[125].effect = base + 0x15f8;
        m[97].effect = m[126].effect = base + 0x300c;
        m[120].effect = m[121].effect = base + 0x1bd4;
        m[121].flags &= ~0x80000000u;
        m[135].effect = 0x8003625cu;
        m[165].effect = base + 0x1f6c;
        m[123].flags |= 2;
        m[80].flags |= 2;
        break;
    case FETT:
        m[81].effect = m[130].effect = base + 0x1ca8;
        m[154].effect = m[113].effect = m[155].effect = m[156].effect = m[114].effect = base + 0x2134;
        m[121].effect = m[168].effect = base + 0x283c;
        m[120].effect = base + 0x269c;
        m[86].effect = m[97].effect = base + 0x39e0;
        m[151].effect = m[152].effect = m[153].effect = base + 0x390c;
        m[80].flags |= 2;
        m[127].flags |= 2;
        m[110].flags |= 0x40000002;
        break;
    case LEIA:
        m[135].effect = m[136].effect = base + 0x15f8;
        m[121].effect = base + 0x2150;
        m[98].effect = m[127].effect = base + 0x37ac;
        m[125].flags |= 2;
        m[132].flags |= 2;
        break;
    case VADER:
        m[118].effect = m[119].effect = base + 0x14e0;
        m[94].effect = m[120].effect = base + 0x32e8;
        for (int i = 129; i <= 132; ++i) m[i].effect = base + 0x3174;
        m[153].effect = base + 0x2288;
        m[125].effect = 0x8003625cu;
        m[154].flags &= ~0x80000000u;
        m[151].flags |= 2;
        break;
    }
}

static void variant(enum template_id id, ref base, const struct fighter *f) {
    if (id != LUKE && id != FETT && id != LEIA) return;
    int32_t sides[2], arena;
    match_sides(&sides[0], &sides[1], &arena);
    int flags = sides[f->side & 1];
    int alternate = (flags & 0x20) != 0;
    if (id == LUKE) {
        *AT(int32_t, base + 0x79f0) = !alternate && (flags & 0x10);
        *AT(int32_t, base + 0x79f4) = alternate;
        if (alternate) {
            uint8_t *order = AT(uint8_t, base + 0x7218);
            order[0] = 136;
            order[1] = 137;
            order[2] = 151;
            order[3] = 152;
        }
    } else {
        *AT(int32_t, base + (id == FETT ? 0x841c : 0x8a50)) = alternate;
    }
}

static void register_template(ref fighter, enum template_id id, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct layout *l = &layouts[id];
    const struct template_attack *p = &templates[id].powered;
    ref base = in_slot(0x80150000u, slot);
    *AT(ref, base + l->player) = fighter;
    f->vulnerable = 0xfff04fffu;
    f->vulnerable_low = id == ARDEN || id == LEIA ? 0xfff001ffu : 0xfff049ffu;
    ref model = component(fighter, PART_MODEL);
    const int32_t *scale = AT(const int32_t, base + l->scale);
    for (int i = 0; i < 3; ++i) AT(int32_t, model + 0x30)[i] = scale[i];
    if (id == CHEWIE || id == LUKE) *AT(int32_t, model + 0x40) = 800;
    if (id == THOK || id == HOAR || id == LUKE || id == LEIA || id == VADER)
        f->speed = scale[0];

    /* Tables of starts, stops and responses use the same offsets in all
     * nine files. Moves and commands have different lengths in each. */
    f->moves = base + l->moves;
    f->move_count = l->count;
    f->commands = base + l->commands;
    f->rows = base + l->rows;
    f->buttons_table = base + l->buttons;
    f->attacks = f->buttons_table + 0x18;
    f->movement = f->buttons_table + 0x30;
    f->blocks = f->buttons_table + 0xf0;
    f->starts = f->buttons_table + 0x90;
    f->stops = f->buttons_table + 0xa8;
    f->responses = f->buttons_table + 0x120;
    f->ranges = f->buttons_table + 0x1c8;
    register_effects(id, base, AT(struct move, f->moves));
    f->update = base + l->update;
    if (p->count)
        powered_moves(fighter, in_slot(p->table, slot), p->count, base + l->charged);
    if (id != ARDEN && id != THOK) move_aliases(f->rows + 16, fighter);
    f->stats = base + l->player + 4;
    fighter_limits(id, AT(int32_t, f->stats));
    take_moves(fighter);
    take_commands(fighter);
    variant(id, base, f);
}

void hs_register_a(ref fighter) { register_template(fighter, SOLO, 0); }
void hs_register_b(ref fighter) { register_template(fighter, SOLO, 1); }

void al_register_a(ref fighter) { register_template(fighter, ARDEN, 0); }
void al_register_b(ref fighter) { register_template(fighter, ARDEN, 1); }

void ch_register_a(ref fighter) { register_template(fighter, CHEWIE, 0); }
void ch_register_b(ref fighter) { register_template(fighter, CHEWIE, 1); }

void th_register_a(ref fighter) { register_template(fighter, THOK, 0); }
void th_register_b(ref fighter) { register_template(fighter, THOK, 1); }

void ho_register_a(ref fighter) { register_template(fighter, HOAR, 0); }
void ho_register_b(ref fighter) { register_template(fighter, HOAR, 1); }

void ls_register_a(ref fighter) { register_template(fighter, LUKE, 0); }
void ls_register_b(ref fighter) { register_template(fighter, LUKE, 1); }

void bf_register_a(ref fighter) { register_template(fighter, FETT, 0); }
void bf_register_b(ref fighter) { register_template(fighter, FETT, 1); }

void le_register_a(ref fighter) { register_template(fighter, LEIA, 0); }
void le_register_b(ref fighter) { register_template(fighter, LEIA, 1); }

void dv_register_a(ref fighter) { register_template(fighter, VADER, 0); }
void dv_register_b(ref fighter) { register_template(fighter, VADER, 1); }
