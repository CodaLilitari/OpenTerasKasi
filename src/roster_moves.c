/* OpenTerasKasi: movesets of the roster's fighters. tools/jk_roster/moves.py writes the file and has its format.
 *
 * Where the game takes them from (SLUS_005.62):
 *   0x800AB2D0, 0x800AB2D4  the two animation libraries, handed to f_80026C8C and f_80026DCC
 *   f_8002A36C              sets a player's record up and calls the fighter's own entry routine, which registers
 *                           the tables: +0x130 number of moves, +0x134 moves, +0x138 commands, +0x13C the stance's
 *                           moves, +0x140... the buttons; the routine writes its code's addresses into the moves
 *   f_8002F8E8, f_8002F9DC  take a move table and a command list into use
 *   f_8004F484              looks up the commands behind the computer's combinations (+0x1D0, +0x1D4)
 *   f_80036A1C              a0 the pad (new presses, held), a1 player: every frame, notes the keys at +0x38
 *   f_80029014              a0 player, a1 a move, a2 0 to start it, 1 to put it behind the others that wait
 *   f_800275A8              a0 what f_8002A724 gives for a player and 8, a1 a move, a2 1 to have it wait alone: 0 if it
 *                           does; the running one then ends in its last frames, +0x28 of its entry says how many
 *
 * The entry routine runs as ever. What it registered is then exchanged, and moves that stay are copied with
 * all that it wrote into them. The button tables stay where they are: drawing a weapon switches between two
 * sets of them by address.
 */
#include "roster_moves.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "guest.h"
#include "roster.h"
#include "roster_shots.h"
#include "roster_sounds.h"

enum {
    ADDR_LIBRARY      = 0x800AB2D0u,    /* player 1's, then player 2's */
    LIBRARY_P1        = 0x80159000u,
    LIBRARY_P2        = 0x801AF800u,

    ADDR_JOINTS       = 0x8008A200u,    /* a node for each joint, 128 bytes a side */
    ADDR_ACTORS       = 0x8007610Cu,    /* -> 0x6C bytes for each body, +0x34 the frame it shows */
    ACTOR_BYTES       = 0x6Cu,
    ACTOR_FRAME       = 0x34u,
    FRAME_MARKS       = 6u,
    MARK_FREE         = 0x200u,         /* another move may follow */
    ADDR_DISTANCE     = 0x800AB7F4u,    /* g_distance, horizontal separation measured by the game */
    ADDR_CLOCK        = 0x800AAE04u,
    NODE_MARKS        = 0x8Cu,          /* of a joint's node: 2 strikes, 4 leaves a trail, 8 is "now" */
    NODE_PLACE        = 0x34u,          /* s32 x, y, z in the world */
    NODE_BEFORE       = 0x54u,          /* the same, a frame ago */
    WEAPON_ROOT       = 0x11u,          /* the weapon in hand, up to 0x14 */
    WEAPON_MIDDLE     = 0x12u,
    WEAPON_TIP        = 0x13u,
    WEAPON_LAST       = 0x14u,
    BLADE_ROOT        = 0x15u,
    BLADE_TIP         = 0x17u,
    PLACES_ALONG      = 6u,

    FN_TAKE_MOVES     = 0x8002F8E8u,
    FN_TAKE_COMMANDS  = 0x8002F9DCu,
    FN_PART           = 0x8002A724u,    /* a0 player, a1 which: a part of his record */
    PART_ANIMATION    = 8u,
    FN_QUEUE          = 0x800275A8u,
    FN_FRAME          = 0x8002839Cu,    /* a0 player: how far the running move is */
    FN_STRIKE         = 0x80041638u,    /* a0 player, a1 joint, a2 the other: does it hit him? */

    PLAYER_KEYS       = 0x38u,
    PLAYER_SIDE       = 0x78u,
    PLAYER_SINCE      = 0xC8u,          /* the time from one key to the next, 512 a frame */
    PLAYER_SAFE_UNTIL = 0xFCu,
    PLAYER_MOVE       = 0x10Cu,         /* -> the entry of the running one */
    PLAYER_FLAGS      = 0x110u,
    FLAG_ARMED        = 0x8000u,
    PLAYER_MOVES      = 0x130u,
    PLAYER_MOVE_TABLE = 0x134u,
    PLAYER_COMMANDS   = 0x138u,
    PLAYER_ROWS       = 0x13Cu,
    PLAYER_BUTTONS    = 0x140u,
    PLAYER_RUNNING    = 0x16Cu,         /* the number of the running one */
    PLAYER_KEEP_NEAR  = 0x198u,
    PLAYER_KEEP_FAR   = 0x19Au,
    PLAYER_COMBOS     = 0x1D0u,
    PLAYER_COMBOS_N   = 0x1D4u,

    MOVE_BYTES        = 76u,
    MOVE_WORDS        = 19u,
    MOVE_CHOSEN       = 0x02000000u,    /* in its first word: by the player, so it cannot be broken off */
    MOVE_ROUTINE      = 0x10u,
    MOVE_PUSH_WORD    = 7u,             /* f_8002F8E8 scales it, so it starts as the file has it */
    MOVE_RECORD       = 8u + MOVE_BYTES,
    COMMAND_BYTES     = 60u,            /* +0 how many keys, +2 the move, +4 what for, +0xC the keys */
    COMMAND_TEXT      = 0x0Cu,
    COMMAND_TIMES     = 0x2Cu,          /* the least and the most time between its last two keys, if there is a most */
    COMMAND_AFTER_WHICH = 0x38u,        /* the move during whose first frames it counts, with this flag: */
    COMMAND_AFTER     = 0x01000000u,
    COMMAND_ARMED     = 0x00100000u,
    COMMAND_FOLLOW    = 0x00020000u,    /* goes on with one that has begun */
    KEYS_MAX          = 31u,
    PAD_BUTTONS       = 0xF0u,
    STEP_BYTES        = 12u,
    ROWS_BYTES        = 32u,            /* the moves of the stance without the weapon, then with it */
    ROWS_STANCE       = 8u,             /* standing, crouching, steps and hops; what follows is blocking */
    BUTTONS_BYTES     = 0x120u,
    STRING_BYTES      = 8u,             /* +0 a move, +2 the button, +4 what follows; button 0: a sound that it begins with */
    STRING_SLIDE      = 0x4000u,        /* one signed pose component translates one axis of a joint */
    STRING_LIMIT      = 0x4001u,        /* optional reach envelope for the preceding slide */
    STRING_PARRY      = 0x8000u,        /* as the button: the move that sends shots back, and the sound of that */
    STRING_STATE      = 0x7F00u,        /* in a side's part of MOVES_SHOTS, which snapshots hold */

    FILE_MAGIC        = 0x564F4D4Fu,    /* "OMOV" */
    FILE_VERSION      = 2u,
    PARTS             = 8u,
    HEADER_BYTES      = 12u + 16u + 8u + PARTS * 8u,

    NATIVE_ENTRY      = 0x803F0000u,    /* no memory of the game's: names for native functions */
};

enum { PART_LIBRARY, PART_MOVES, PART_COMMANDS, PART_ROWS, PART_BUTTONS, PART_COMBOS, PART_STEPS, PART_STRINGS };

typedef struct side_moves {
    uint8_t *file;
    size_t   size;
    uint32_t moves, commands, combos, steps;
    int slides;
    uint32_t near_far[2];
    uint32_t offset[PARTS], length[PARTS];
    uint32_t library, move_table, command_list, combo_list;     /* in the game's memory */
    uint32_t entry;                                             /* the fighter's own routine */
} side_moves;

static side_moves sides[2];

static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static uint32_t le16(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8; }

static uint8_t *read_file(const char *path, size_t *size) {
    FILE *fp = fopen(path, "rb");
    if (!fp) return NULL;
    uint8_t *data = NULL;
    long length = 0;
    if (fseek(fp, 0, SEEK_END) == 0 && (length = ftell(fp)) > 0 && length <= (long)MOVES_SIDE_SIZE &&
        fseek(fp, 0, SEEK_SET) == 0 && (data = malloc((size_t)length)) != NULL &&
        fread(data, 1, (size_t)length, fp) != (size_t)length) {
        free(data);
        data = NULL;
    }
    fclose(fp);
    if (data) *size = (size_t)length;
    return data;
}

/* What the file says of itself has to add up before any of it reaches the game. */
static int sound(side_moves *s) {
    const uint8_t *f = s->file;
    if (s->size < HEADER_BYTES || le32(f) != FILE_MAGIC || le32(f + 4) != FILE_VERSION || le32(f + 8) != s->size) return 0;
    s->moves = le32(f + 12);
    s->commands = le32(f + 16);
    s->combos = le32(f + 20);
    s->steps = le32(f + 24);
    s->near_far[0] = le32(f + 28);
    s->near_far[1] = le32(f + 32);
    for (unsigned i = 0; i < PARTS; i++) {
        s->offset[i] = le32(f + 36 + 8 * i);
        s->length[i] = le32(f + 40 + 8 * i);
        if ((s->offset[i] & 3u) || s->offset[i] > s->size || s->length[i] > s->size - s->offset[i]) return 0;
    }
    if (s->moves < 79u || s->moves > 255u || s->commands > 512u || s->combos < 4u || s->combos > 128u || s->steps > 2048u) return 0;
    if (s->length[PART_LIBRARY] < 20u || s->length[PART_MOVES] != s->moves * MOVE_RECORD ||
        s->length[PART_COMMANDS] != (s->commands + 1u) * COMMAND_BYTES || s->length[PART_ROWS] != ROWS_BYTES ||
        s->length[PART_BUTTONS] != BUTTONS_BYTES || s->length[PART_COMBOS] != s->combos * 8u ||
        s->length[PART_STEPS] != s->steps * STEP_BYTES || s->length[PART_STRINGS] % STRING_BYTES) return 0;
    for (uint32_t i = 0; i < s->combos; i++) {
        const uint8_t *p = f + s->offset[PART_COMBOS] + 8u * i;
        if (le32(p) > s->steps || le32(p + 4) > s->steps - le32(p)) return 0;
    }
    const uint8_t *records = f + s->offset[PART_STRINGS];
    for (uint32_t i = 0; i < s->length[PART_STRINGS]; i += STRING_BYTES) {
        if (le16(records + i + 2) == STRING_LIMIT) {
            const uint8_t *p = records + i;
            if (!i || le16(p - STRING_BYTES + 2) != STRING_SLIDE || !le16(p) || le16(p) > 2047u ||
                le16(p + 4) >= le16(p + 6)) return 0;
            continue;
        }
        if (le16(records + i + 2) != STRING_SLIDE) continue;
        uint32_t key = le16(records + i), channel = (key >> 7) & 31u;
        if (!(key & 31u) || ((key >> 5) & 3u) >= 3u || (key >> 12) >= 3u ||
            channel >= 24u || channel >= le16(f + s->offset[PART_LIBRARY] + 8)) return 0;
        s->slides = 1;
    }
    uint32_t end = MOVES_MEMORY;
    s->library = end;
    end += (s->length[PART_LIBRARY] + 15u) & ~15u;
    s->move_table = end;
    end += (s->moves * MOVE_BYTES + 15u) & ~15u;
    s->command_list = end;
    end += (s->length[PART_COMMANDS] + 15u) & ~15u;
    s->combo_list = end;
    end += s->combos * 12u + s->length[PART_STEPS];
    return end - MOVES_MEMORY <= MOVES_SIDE_SIZE;
}

void motk_moves_load(int side, const char *path) {
    side_moves *s = &sides[side];
    free(s->file);
    memset(s, 0, sizeof *s);
    put_u32(ADDR_LIBRARY + 4u * (uint32_t)side, side ? LIBRARY_P2 : LIBRARY_P1);
    if (!path) return;
    s->file = read_file(path, &s->size);
    if (!s->file) return;                               /* a pack made before there were movesets */
    if (!sound(s)) {
        fprintf(stderr, "roster: %s is not a moveset this version can use; the template's moves stay\n", path);
        free(s->file);
        memset(s, 0, sizeof *s);
        return;
    }
    uint32_t shift = side ? MOVES_SIDE_SIZE : 0u;
    s->library += shift;
    s->move_table += shift;
    s->command_list += shift;
    s->combo_list += shift;
    psx_guest_write(s->library, s->file + s->offset[PART_LIBRARY], s->length[PART_LIBRARY]);
    put_u32(ADDR_LIBRARY + 4u * (uint32_t)side, s->library);
}

/* The entry routine has registered the template's tables; put this fighter's in their place. */
static void install(psx_cpu *c, side_moves *s, uint32_t player) {
    uint32_t old = guest_u32(player + PLAYER_MOVE_TABLE), old_count = guest_u32(player + PLAYER_MOVES);
    for (uint32_t i = 0; i < s->moves; i++) {
        const uint8_t *r = s->file + s->offset[PART_MOVES] + i * MOVE_RECORD;
        int16_t kept = (int16_t)le16(r);
        uint32_t routine = le16(r + 2);
        uint32_t ours = le32(r + 4), to = s->move_table + i * MOVE_BYTES;
        if (kept >= 0 && (uint32_t)kept >= old_count) ours = 0xFFFFFFFFu;
        for (uint32_t w = 0; w < MOVE_WORDS; w++) {
            int live = kept >= 0 && !(ours >> w & 1u) && w != MOVE_PUSH_WORD;
            put_u32(to + 4u * w, live ? guest_u32(old + (uint32_t)kept * MOVE_BYTES + 4u * w) : le32(r + 8 + 4u * w));
        }
        if (routine) put_u32(to + MOVE_ROUTINE, motk_shots_routine(routine & 0xFFu));   /* and the shot in the high byte */
    }
    psx_guest_write(s->command_list, s->file + s->offset[PART_COMMANDS], s->length[PART_COMMANDS]);
    psx_guest_write(guest_u32(player + PLAYER_ROWS), s->file + s->offset[PART_ROWS], ROWS_BYTES);
    psx_guest_write(guest_u32(player + PLAYER_BUTTONS), s->file + s->offset[PART_BUTTONS], BUTTONS_BYTES);
    put_u32(player + PLAYER_MOVES, s->moves);
    put_u32(player + PLAYER_MOVE_TABLE, s->move_table);
    put_u32(player + PLAYER_COMMANDS, s->command_list);
    call_guest(c, FN_TAKE_MOVES, player, 0, 0, 0, NULL, 0);
    call_guest(c, FN_TAKE_COMMANDS, player, 0, 0, 0, NULL, 0);
}

/* Stands in for a fighter's entry routine: a0 is the player's record. */
static void enter(psx_cpu *c, uint32_t address, uint32_t pc) {
    side_moves *s = &sides[(address - NATIVE_ENTRY) >> 2 & 1u];
    uint32_t player = c->r[4];
    psx_call(c, s->entry, pc);
    if (s->file) install(c, s, player);
}

uint32_t motk_moves_entry(uint32_t owner, uint32_t entry) {
    uint32_t side = guest_u32(owner + 4u);
    if (side >= 2u || !sides[side].file) return entry;
    sides[side].entry = entry;
    return NATIVE_ENTRY + 4u * side;
}

void motk_moves_fighter(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    c->r[5] = motk_moves_entry(c->r[4], c->r[5]);
    original(c);
}

void motk_moves_computer(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_moves_prepare_computer(c->r[4]);
    original(c);
}

void motk_moves_prepare_computer(uint32_t player) {
    side_moves *s = &sides[guest_u16(player + PLAYER_SIDE) & 1u];
    if (s->file && guest_u32(player + PLAYER_COMMANDS) == s->command_list) {
        uint32_t steps = s->combo_list + s->combos * 12u;
        for (uint32_t i = 0; i < s->combos; i++) {
            const uint8_t *p = s->file + s->offset[PART_COMBOS] + 8u * i;
            put_u32(s->combo_list + 12u * i, steps + le32(p) * STEP_BYTES);
            put_u32(s->combo_list + 12u * i + 4u, le32(p + 4));
            put_u32(s->combo_list + 12u * i + 8u, 100u);
        }
        psx_guest_write(steps, s->file + s->offset[PART_STEPS], s->length[PART_STEPS]);
        put_u32(player + PLAYER_COMBOS, s->combo_list);
        put_u32(player + PLAYER_COMBOS_N, s->combos);
        if (s->near_far[1]) {
            put_u16(player + PLAYER_KEEP_NEAR, (uint16_t)s->near_far[0]);
            put_u16(player + PLAYER_KEEP_FAR, (uint16_t)s->near_far[1]);
        }
    }
}

/* Do the keys end in a command of the fighter's? Those go before a string: "VX>D" after a cut is the Force. */
static int commanded(psx_cpu *c, const side_moves *s, uint32_t player) {
    char keys[KEYS_MAX + 1];
    uint32_t n = 0;
    while (n < KEYS_MAX && (keys[n] = (char)guest_u8(player + PLAYER_KEYS + n)) != 0) n++;
    if (n && keys[n - 1] == '.') n--;                               /* nothing held with it */
    uint32_t armed = guest_u32(player + PLAYER_FLAGS) & FLAG_ARMED ? COMMAND_ARMED : 0u;
    int32_t since = (int32_t)guest_u32(player + PLAYER_SINCE) / 512;
    const uint8_t *k = s->file + s->offset[PART_COMMANDS];
    for (uint32_t i = 0; i < s->commands; i++, k += COMMAND_BYTES) {
        uint32_t length = le16(k), flags = le32(k + 4);
        if (length < 2u || length > KEYS_MAX || (flags & (COMMAND_ARMED | COMMAND_FOLLOW)) != armed) continue;
        const uint8_t *text = k + COMMAND_TEXT;
        if (text[length - 1u] == '.') length--;
        if (length < 2u || length > n || memcmp(keys + n - length, text, length)) continue;
        int32_t least = (int16_t)le16(k + COMMAND_TIMES), most = (int16_t)le16(k + COMMAND_TIMES + 2u);
        if (most && (since < least || since > most)) continue;
        if (!(flags & COMMAND_AFTER)) return 1;
        if (guest_u32(player + PLAYER_RUNNING) == le32(k + COMMAND_AFTER_WHICH) &&
            call_guest(c, FN_FRAME, player, 0, 0, 0, NULL, 0) < 7u) return 1;
    }
    return 0;
}

/* Blows that follow one another, a button each. In the game's own strings the second press comes within a few frames
 * and exchanges the blow for one that holds both; in the roster's every blow lands, and a press counts for as long as
 * the one before it lasts. A press that a string takes is not seen by the rest of the game, which would start that
 * button's own blow in the last frames of the running one. */
void motk_moves_pressed(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    uint32_t pad = c->r[4], player = c->r[5];
    original(c);
    motk_moves_after_pressed(c, pad, player);
}

void motk_moves_after_pressed(psx_cpu *c, uint32_t pad, uint32_t player) {
    enum { RUNNING = 0, BEGUN = 4, NEXT = 8, LATER = 12 };
    uint32_t side = guest_u16(player + PLAYER_SIDE) & 1u;
    const side_moves *s = &sides[side];
    uint32_t m = MOVES_SHOTS + side * MOVES_SHOTS_SIDE + STRING_STATE;
    if (!s->file || !s->length[PART_STRINGS] || guest_u32(player + PLAYER_MOVE_TABLE) != s->move_table) return;
    uint32_t record = guest_u32(player + PLAYER_MOVE), entry = record ? guest_u32(record) : 0u;
    uint32_t move = entry >= s->move_table ? (entry - s->move_table) / MOVE_BYTES : s->moves;
    uint32_t begun = guest_u32(m + BEGUN), pressed = guest_u32(pad) & PAD_BUTTONS;
    if (begun && move == begun) {                                   /* one of ours has taken over */
        put_u32(m + BEGUN, begun = 0);
    } else if (move != guest_u32(m + RUNNING)) {                    /* something else came between */
        put_u32(m + BEGUN, begun = 0);
        put_u32(m + NEXT, 0);
        put_u32(m + LATER, 0);
    }
    put_u32(m + RUNNING, move);
    uint32_t next = guest_u32(m + NEXT);
    if (pressed && !commanded(c, s, player)) {
        const uint8_t *p = s->file + s->offset[PART_STRINGS];
        uint32_t from = next ? next : begun ? begun : move, to = m + (next ? LATER : NEXT);
        for (uint32_t i = 0; i < s->length[PART_STRINGS] / STRING_BYTES; i++, p += STRING_BYTES) {
            if (le16(p) != from || !(pressed & le16(p + 2))) continue;
            put_u32(to, le16(p + 4));
            put_u32(pad, guest_u32(pad) & ~PAD_BUTTONS);
            put_u8(player + PLAYER_KEYS, 0);
        }
        next = guest_u32(m + NEXT);
    }
    if (!next || next >= s->moves || begun) return;
    uint32_t frame = guest_u32(guest_u32(ADDR_ACTORS) + side * ACTOR_BYTES + ACTOR_FRAME);
    if (!frame || !(guest_u16(frame + FRAME_MARKS) & MARK_FREE)) return;
    /* As f_80029014 puts a move behind the running one, but before the stance if that waits already. */
    uint32_t chosen = s->move_table + next * MOVE_BYTES;
    put_u32(chosen, guest_u32(chosen) | MOVE_CHOSEN);
    if (call_guest(c, FN_QUEUE, call_guest(c, FN_PART, player, PART_ANIMATION, 0, 0, NULL, 0), chosen, 1, 0, NULL, 0) == 0) {
        put_u32(m + BEGUN, next);
        put_u32(m + NEXT, guest_u32(m + LATER));
        put_u32(m + LATER, 0);
    }
}

/* Every frame of either fighter: has a move begun that has a sound to begin with? */
void motk_moves_begin_strike(unsigned side, uint32_t player) {
    const side_moves *s = &sides[side];
    uint32_t last = MOVES_SHOTS + side * MOVES_SHOTS_SIDE + STRING_STATE + 16u;
    if (!s->file || !s->length[PART_STRINGS] || guest_u32(player + PLAYER_MOVE_TABLE) != s->move_table) return;
    uint32_t record = guest_u32(player + PLAYER_MOVE), entry = record ? guest_u32(record) : 0u;
    if (entry == guest_u32(last)) return;
    put_u32(last, entry);
    if (entry < s->move_table) return;
    const uint8_t *p = s->file + s->offset[PART_STRINGS];
    for (uint32_t i = 0; i < s->length[PART_STRINGS] / STRING_BYTES; i++, p += STRING_BYTES)
        if (!le16(p + 2) && le16(p) == (entry - s->move_table) / MOVE_BYTES) motk_sounds_play(side, (int32_t)le16(p + 4));
}

/* Boc's second lightsaber, joints 0x15 to 0x17 (tools/jk_roster/bmd.py). The game knows the weapon's own only. */
static uint32_t second_blade(unsigned side) {
    return sides[side].file ? guest_u32(ADDR_JOINTS + side * 128u + BLADE_TIP * 4u) : 0u;
}

static uint32_t joint_node(unsigned side, uint32_t joint) {
    return guest_u32(ADDR_JOINTS + side * 128u + joint * 4u);
}

/* The game asks for a weapon's root, middle and tip, and a long blade goes through a man between two of them. This
 * asks for the places in between as well: the middle's node stands there for as long as the question takes. */
static uint32_t strikes_along(psx_cpu *c, unsigned side, uint32_t player, uint32_t other, uint32_t root, uint32_t middle, uint32_t tip) {
    static const uint32_t places[2] = {NODE_PLACE, NODE_BEFORE};
    uint32_t from = joint_node(side, root), node = joint_node(side, middle), to = joint_node(side, tip), kept[6], hits = 0u;
    if (!from || !node || !to) return 0u;
    for (unsigned k = 0; k < 6u; k++) kept[k] = guest_u32(node + places[k / 3u] + 4u * (k % 3u));
    for (int32_t i = 1; i < (int32_t)PLACES_ALONG && !hits; i++) {
        for (unsigned k = 0; k < 6u; k++) {
            uint32_t at = places[k / 3u] + 4u * (k % 3u);
            int32_t start = guest_s32(from + at), way = guest_s32(to + at) - start;
            put_u32(node + at, (uint32_t)(start + way * i / (int32_t)PLACES_ALONG));
        }
        hits = call_guest(c, FN_STRIKE, player, middle, other, 0, NULL, 0);
    }
    for (unsigned k = 0; k < 6u; k++) put_u32(node + places[k / 3u] + 4u * (k % 3u), kept[k]);
    return hits;
}

void motk_moves_strikes(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    uint32_t player = c->r[4], other = c->r[5], side = guest_u16(player + PLAYER_SIDE) & 1u;
    motk_moves_begin_strike(side, player);
    original(c);
    c->r[2] = motk_moves_finish_strike(c, side, player, other, c->r[2]);
}

uint32_t motk_moves_finish_strike(psx_cpu *c, unsigned side, uint32_t player, uint32_t other, uint32_t hits) {
    if (!sides[side].file || !(guest_u32(player + PLAYER_FLAGS) & FLAG_ARMED)) return hits;
    uint32_t second = joint_node(side, BLADE_TIP), marks = 0u, others = second ? guest_u32(second + NODE_MARKS) : 0u;
    if (others & 4u) motk_shots_ribbon(c, side, BLADE_ROOT, BLADE_TIP, motk_roster_blade(side));
    for (uint32_t joint = WEAPON_ROOT; joint <= WEAPON_LAST; joint++) {
        uint32_t node = joint_node(side, joint);
        if (node) marks |= guest_u32(node + NODE_MARKS);
    }
    if (hits || guest_u32(ADDR_CLOCK) < guest_u32(other + PLAYER_SAFE_UNTIL)) return hits;
    if (marks & 2u) hits = strikes_along(c, side, player, other, WEAPON_ROOT, WEAPON_MIDDLE, WEAPON_TIP);
    if (hits || !(others & 2u)) return hits;
    for (uint32_t joint = BLADE_TIP; joint > BLADE_ROOT && !hits; joint--)
        hits = call_guest(c, FN_STRIKE, player, joint, other, 0, NULL, 0);
    if (!hits) hits = strikes_along(c, side, player, other, BLADE_ROOT, BLADE_ROOT + 1u, BLADE_TIP);
    return hits;
}

/* A blow lands once: the game takes the marks off the joints that it knows. */
void motk_moves_end_strike(unsigned side) {
    if (!second_blade(side)) return;
    for (uint32_t joint = BLADE_ROOT; joint <= BLADE_TIP; joint++) {
        uint32_t node = guest_u32(ADDR_JOINTS + side * 128u + joint * 4u);
        if (node) put_u32(node + NODE_MARKS, guest_u32(node + NODE_MARKS) & ~2u);
    }
}

/* a0 side, a1 joint. The gun on a fighter's back is joint 0x2000; the parts it has besides go by joint 0x1F
 * (tools/jk_roster/bmd.py), so what happens to the one happens to the other. */
void motk_moves_struck(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    uint32_t side = guest_u16(c->r[4] + PLAYER_SIDE) & 1u;
    original(c);
    motk_moves_end_strike(side);
}

uint32_t motk_moves_partner(unsigned side, uint32_t joint) {
    return joint == 0x2000u && side < 2u && guest_u32(ADDR_JOINTS + side * 128u + 0x1fu * 4u) ? 0x1fu : 0;
}

void motk_moves_part(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    uint32_t partner = motk_moves_partner(c->r[4], c->r[5]);
    if (partner) {
        uint32_t saved[32];
        memcpy(saved, c->r, sizeof saved);
        c->r[5] = partner;
        original(c);
        memcpy(c->r, saved, sizeof saved);
    }
    original(c);
}

/* A piston slides without bending. An optional OMOV record maps a spare
 * rotation component to displacement. Rebuild from the rest point on every
 * displayed frame, including blends, pauses and restored snapshots. The normal
 * model walk then puts the rendered part, its hit test and its shots together. */
void motk_moves_pose(unsigned side, uint32_t frame) {
    if (side >= 2 || !sides[side].slides || !sides[side].file || !frame) return;
    const side_moves *s = &sides[side];
    if (guest_u32(ADDR_LIBRARY + 4u * side) != s->library) return;
    const uint8_t *p = s->file + s->offset[PART_STRINGS];
    for (uint32_t i = 0; i < s->length[PART_STRINGS]; i += STRING_BYTES, p += STRING_BYTES) {
        if (le16(p + 2) != STRING_SLIDE) continue;
        uint32_t key = le16(p), id = key & 31u, axis = (key >> 5) & 3u;
        uint32_t node = joint_node(side, id);
        if (!node || guest_u32(node) != (0x1000u | id)) continue;
        uint32_t channel = (key >> 7) & 31u, component = key >> 12;
        int32_t value = guest_s16(frame + (1u + channel) * 8u + component * 2u);
        /* Stop each stage at the same fraction of its maximum travel. A
         * short jab inside that envelope still goes its full distance. */
        if (value > 0 && i + STRING_BYTES < s->length[PART_STRINGS] && le16(p + STRING_BYTES + 2) == STRING_LIMIT) {
            uint32_t gap = guest_u32(ADDR_DISTANCE);
            uint32_t start = le16(p + STRING_BYTES + 4), end = le16(p + STRING_BYTES + 6);
            uint32_t limit = le16(p + STRING_BYTES);
            if (gap <= start) limit = 0;
            else if (gap < end) limit = limit * (gap - start) / (end - start);
            if ((uint32_t)value > limit) value = (int32_t)limit;
        }
        int32_t rest = (int16_t)le16(p + 4), gain = (int16_t)le16(p + 6);
        put_u32(node + 0x1cu + axis * 4u, (uint32_t)(rest + value * gain / 4096));
    }
}

void motk_moves_model(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    if (c->r[5] < 2 && sides[c->r[5]].slides)
        motk_moves_pose(c->r[5], guest_u32(c->r[4] + ACTOR_FRAME));
    original(c);
}

uint32_t motk_moves_shot(unsigned side, uint32_t entry) {
    side_moves *s = &sides[side & 1u];
    uint32_t i = (entry - s->move_table) / MOVE_BYTES;
    if (!s->file || entry < s->move_table || i >= s->moves) return 0xFFFFFFFFu;
    return s->file[s->offset[PART_MOVES] + i * MOVE_RECORD + 3u];
}

int motk_moves_parry(uint32_t player, int32_t *sound) {
    const side_moves *s = &sides[guest_u16(player + PLAYER_SIDE) & 1u];
    if (!s->file || guest_u32(player + PLAYER_MOVE_TABLE) != s->move_table) return NO_PARRY;
    if (!(guest_u32(player + PLAYER_FLAGS) & FLAG_ARMED)) return NO_PARRY;
    const uint8_t *p = s->file + s->offset[PART_STRINGS];
    for (uint32_t i = 0; i < s->length[PART_STRINGS] / STRING_BYTES; i++, p += STRING_BYTES) {
        if (le16(p + 2) != STRING_PARRY) continue;
        uint32_t move = guest_u32(player + PLAYER_RUNNING), rows = guest_u32(player + PLAYER_ROWS) + ROWS_BYTES / 2u;
        *sound = (int32_t)(int16_t)le16(p + 4);
        if (move == le16(p)) return SENDS_BACK;
        for (uint32_t row = 0; row < ROWS_STANCE; row++) if (guest_u8(rows + row) == move) return MAY_GLANCE;
    }
    return NO_PARRY;
}

int motk_moves_mark(unsigned side) {
    static const uint8_t joints[] = {0x11, 0x0D, 0x10};
    for (unsigned i = 0; i < sizeof joints; i++) {
        uint32_t node = guest_u32(ADDR_JOINTS + (side & 1u) * 128u + joints[i] * 4u);
        if (node && guest_u32(node + 0x8Cu) & 8u) return 1;
    }
    return 0;
}

void motk_moves_init(void) {
    psx_memory_set_ram_4mb(1);
    psx_register_native(NATIVE_ENTRY, enter);
    psx_register_native(NATIVE_ENTRY + 4u, enter);
    motk_shots_init();
}
