#include "selection.h"
#include "scene.h"
#include "sound.h"
#include "load.h"
#include "display.h"
#include "stage.h"
#include "music.h"
#include "library.h"
#include "roster_api.h"
#include "port_names.h"
#include <string.h>

void choices_reset(int32_t side) {
    int32_t *available = g_available[side];
    if (side == 2) {
        memset(available, 0, 8 * sizeof *available);
        available[8] = -1;
        g_choice_count[side] = 8;
        return;
    }
    memset(available, 0, 14 * sizeof *available);
    available[4] = 1;
    g_choice_count[side] = 13;
    int locked = g_match_mode == 7 ||
                 ((g_match_mode == 0 || g_match_mode == 2) && !(g_selection_flags & (1u << side)));
    for (int i = 9; i < 14; ++i) {
        if (locked || !(g_unlocked & (1u << (i - 9)))) {
            available[i] = -1;
            --g_choice_count[side];
        }
    }
}

/* A nearly exhausted arcade ladder visits the unlocked characters
 * before the last opponent. The last fight can force the ninth arena. */
static void next_opponent(int side) {
    if (g_extra_opponent) {
        while (++g_extra_opponent < 14)
            if ((g_unlocked >> ((g_extra_opponent - 9) & 31)) & 1) break;
        if (g_extra_opponent >= 14) g_extra_opponent = 0;
    }
    int i = g_extra_opponent;
    if (!i) {
        if (g_final_choice < 0) {
            const struct contender *p = &g_contenders[CURRENT_HUMAN];
            g_final_choice = (p->team[p->picked] & 15) == 8 && !g_match_mode ? 37 : 8;
            g_available[2][8] = 0;
            g_last_opponent = 1;
            ++g_choice_count[2];
        }
        i = g_character_codes[g_final_choice] & 15;
        g_final_choice = -1;
    }
    g_available[side][i] = 0;
    ++g_choice_count[side];
}

int32_t choose_random(int32_t side) {
    if (!g_choice_count[side]) {
        if (side == 2) choices_reset(2);
        else next_opponent(side);
    }
    int index = ((bios_rand() & 127) * g_choice_count[side]) >> 7;
    --g_choice_count[side];
    int pick = 0;
    for (; pick < 14; ++pick)
        if (!g_available[side][pick] && index-- == 0) break;
    if (pick >= 14) return 0;
    if (side == 2) {
        if (g_available[2][8]) g_available[2][pick] = 1;
        else { ++g_choice_count[2]; pick = 8; }
        return pick;
    }
    int costume = pick == 9 ? 0 : (bios_rand() & 1) << 4;
    if (g_available[side ^ 1][pick] == 1 + costume) costume ^= 16;
    g_available[side][pick] = 1 + costume;
    return pick | costume;
}

enum { TEAM = 64, TRAINER = 128, DUMMY = 256, DEMO = 512, REMATCH = 1024 };

static uint8_t *selected(int side) {
    struct contender *p = &g_contenders[side];
    return &p->team[p->picked];
}

static void remove_face(ref *face) {
    if (*face) quad_discard(*face);
    *face = 0;
}

static void remove_portrait(int side) {
    unsigned slot = g_contenders[side].picked;
    if (slot < 4) remove_face(&g_portraits[side][slot]);
}

static int leave_selection(int side) {
    if (g_match_mode != 0 && g_match_mode != 3) return -1;
    uint32_t bit = 1u << side;
    int other = 1 - side;
    g_picked &= ~bit;
    g_selection_flags = (g_selection_flags & ~bit) | (bit << 2);
    if (!(g_selection_flags & 3)) return -1;
    choices_reset(side);
    if (g_selection_flags & REMATCH) {
        if (side + 1 != g_human) {
            int choice = g_saved_pick[side], index = choice & 15;
            g_joining = 0;
            g_picks[side] = choice;
            g_available[side][index] = (choice & 16) + 1;
            if (g_available[other][index] == (choice & 16) + 1) {
                g_picks[other] = choice ^ 16;
                *selected(other) = g_choices[choice ^ 16];
                portrait_pick(other);
            }
        } else {
            g_final_choice = -1;
            g_difficulty = g_continuing = 0;
            choices_reset(2);
            *selected(side) = 9;
            g_last_opponent = 0;
            g_selection_flags &= ~REMATCH;
        }
    }
    if (g_saved_pick[side] != -1) portrait_reset(side);
    g_human = 2 - side;
    while (g_contenders[side].picked) {
        --g_contenders[side].picked;
        *selected(side) = 255;
        remove_portrait(side);
    }
    remove_portrait(side);
    remove_face(&g_selector[side]);
    if (!((g_selection_flags ^ g_picked) & (1u << other))) pick_done(other);
    return 0;
}

int32_t pick_leave(int32_t side) {
    int32_t result = leave_selection(side);
#ifndef SPY_REPLAY
    motk_pick_exit(port_cpu, side);
#endif
    return result;
}

void pick_cancel(int32_t side) {
    uint32_t flags = g_selection_flags;
    int who = side;
    sound_play(0, 24, 0, 0);
    if (flags & DUMMY) {
        remove_face(&g_selector[who]);
        remove_portrait(who);
        portrait_reset(who);
        g_selection_flags = (flags & ~((1u << who) | DUMMY)) | TRAINER;
        who ^= 1;
    }
    if (flags & TEAM) --g_contenders[who].picked;
    uint8_t code = *selected(who);
    if (code != 9 && code < 64) {
        g_available[who][g_character_codes[code] & 15] = 0;
        ++g_choice_count[who];
    }
    if (flags & TEAM) remove_portrait(who);
    else portrait_pick(who);
    *selected(who) = 255;
    if (g_picked & (1u << who)) {
        g_picked &= ~(1u << who);
        cursor_init(who);
    }
#ifndef SPY_REPLAY
    motk_pick_undo(port_cpu, side, flags);
#endif
}

void pick_confirm(int32_t side) {
#ifndef SPY_REPLAY
    int32_t custom = motk_pick_code(side);
#endif
    uint8_t *picked = selected(side);
    int choice = g_picks[side];
    if ((choice & 15) != 4) {
        g_available[side][choice & 15] = (choice & 16) + 1;
        --g_choice_count[side];
    }
    if (g_selection_flags & TEAM) {
        *picked = g_choices[choice];
        portrait_pick(side);
        portrait_reset(side);
        ++g_contenders[side].picked;
    } else {
        if (choice == 4) choice = choose_random(side);
        *picked = g_choices[choice];
    }
#ifndef SPY_REPLAY
    if (custom >= 0) *picked = custom;
#endif
}

static void reserve_rival(int other, int code) {
    if ((unsigned)other >= 3 || (unsigned)code >= 64 || (g_character_codes[code] & 15) >= 14) {
        g_final_choice = -1;
        return;
    }
    int choice = g_character_codes[code];
    int32_t *used = &g_available[other][choice & 15];
    g_final_choice = code;
    if (*used == 0) {
        *used = (choice & 16) + 1;
        --g_choice_count[other];
    } else g_final_choice = -1;
}

void hold_opponent(void) {
    int other = 2 - g_human;
    int code = *selected(CURRENT_HUMAN);
    if ((unsigned)other >= 3) return;
    if ((unsigned)g_final_choice < 64 && g_final_choice != code && (g_character_codes[g_final_choice] & 15) < 14) {
        g_available[other][g_character_codes[g_final_choice] & 15] = 0;
        ++g_choice_count[other];
    }
    reserve_rival(other, code);
}

void pick_done(int32_t side) {
    int other = side ^ 1;
    uint32_t partner = 1u << other;
    if (g_selection_flags & TEAM) portrait_reset(side);
    g_picked |= 1u << side;
    remove_face(&g_selector[side]);
    if (g_selection_flags & TRAINER) {
        g_picks[other] = g_picks[side];
        portrait_pick(other);
        g_select_pad[other] = 0;
        g_selection_flags = (g_selection_flags & ~TRAINER) | DUMMY | partner;
        cursor_init(other);
    }
    if (g_picked == (g_selection_flags & 3)) {
        if ((!g_choose_arena || (g_match_mode != 1 && g_match_mode != 4)) && !(g_selection_flags & REMATCH))
            g_arena = choose_random(2);
        music_stop();
        arena_read(g_arena);
        g_selected_wait = 50;
    }
    if (g_selection_flags & partner) return;
    g_selection_flags &= ~(partner << 2);
    if (g_selection_flags & TEAM) {
        for (int i = 0; i < g_contenders[side].picked; ++i) {
            *selected(other) = 9;
            ++g_contenders[other].picked;
        }
        sound_play(0, 23, 0, 0);
    } else {
        hold_opponent();
        sound_play(0, 23, 0, 0);
        int choice = g_difficulty ? g_character_codes[g_ladder[other][g_difficulty - 1]] : choose_random(other);
        g_picks[other] = choice;
        *selected(other) = g_choices[choice];
        portrait_pick(other);
    }
}

void pick_step(int32_t side) {
    if (g_picks[side] & 16) {
        g_picks[side] &= 15;
        costume_icon(side);
    }
    int advance = g_select_pad[side] & 0x8000 ? 13 : 1;
    for (int i = 0; i < 14; ++i) {
        g_picks[side] = (g_picks[side] + advance) % 14;
        if (g_available[side][g_picks[side]] != -1) break;
    }
    portrait_reset(side);
    sound_play(0, 21, 0, 32);
    if (!(g_selection_flags & TEAM)) portrait_pick(side);
}

void demo_choose(void) {
    g_match_mode = 7;
    g_selection_flags = 0;
    for (int side = 0; side < 2; ++side) {
        g_contenders[side].picked = 0;
        memset(g_contenders[side].team, 255, 4);
        choices_reset(side);
        *selected(side) = g_choices[choose_random(side)];
    }
    g_contenders[0].cpu = g_contenders[1].cpu = 3;
    choices_reset(2);
    g_arena = choose_random(2);
}

void ladder_restore(void) {
    g_selection_flags = 0;
    int other = 2 - g_human;
    choices_reset(other);
    for (int i = 0; i < g_difficulty; ++i) {
        uint8_t choice = g_character_codes[g_ladder[other][i]];
        g_available[other][choice & 15] = (choice & 16) + 1;
    }
    g_choice_count[other] -= g_difficulty;
    g_contenders[other].team[0] = g_difficulty ? g_ladder[other][--g_difficulty] : 9;
    reserve_rival(other, *selected(CURRENT_HUMAN));
    g_contenders[other].cpu = g_cpu_level + 1;
    g_human_count = 1;
}

_Static_assert(sizeof(struct hologram) == 6524, "hologram stride");

void portrait_reset(int32_t side) {
    int32_t *gate = &g_holograms[side].gate;
    if (*gate < 20) *gate = 40 - *gate;
}

void portrait_tick(int32_t side) {
    struct hologram *h = &g_holograms[side];
    if (h->gate != 20) {
        if (h->gate) --h->gate;
        hologram_draw(side, 171 + side * 90, 67, 80, 100, side == 0);
    }
    uint32_t bit = 1u << side;
    int choice = g_picks[side] & 15;
    int shown = (g_selection_flags & TEAM)
              ? !g_available[side][choice] && ((g_selection_flags ^ g_picked) & bit)
              : (g_selection_flags & bit) || (g_picked & (3 ^ bit));
    if (!shown && (!(g_selection_flags & REMATCH) || (g_human ^ 3u) != bit)) return;
    if (choice == 4 || --h->ticks >= 0) return;
    h->ticks = 7;
    if (++h->frame >= 10) h->frame = 0;
    g_portrait_queue[side + 2].number = h->frame + g_icon_order[choice] * 10;
    if (h->gate == 20) h->gate = 19;
}

static void read_selection(void) {
    if (g_selection_flags & DEMO) {
        int i = 11 - (g_demo_step >> 5);
        int press = (g_demo_step & 31) == 31 && (unsigned)i < 12;
        g_select_pad[CURRENT_HUMAN] = press ? g_demo_pads[0][i] : 0;
        g_select_pad[!CURRENT_HUMAN] = press ? g_demo_pads[1][i] : 0;
    } else {
        uint32_t keys = pad_read(0, 0x57ac57ac, &g_previous_pad);
        g_select_pad[0] = (uint16_t)keys;
        g_select_pad[1] = (uint16_t)(keys >> 16);
        if (keys) g_menu_timeout = 3600;
    }
    if (g_selection_flags & DUMMY) {
        g_select_pad[!CURRENT_HUMAN] = g_select_pad[CURRENT_HUMAN];
        g_select_pad[CURRENT_HUMAN] = 0;
    }
}

static void try_join(int side) {
    uint32_t bit = 1u << side;
    if (!(g_select_pad[side] & 0x800) || !(g_selection_flags & (bit << 2))) return;
    sound_play(0, 18, 0, 32);
    g_selection_flags = (g_selection_flags | bit) & ~(bit << 2);
    g_picked &= ~bit;
    if (!g_continuing) portrait_reset(side);
    choices_reset(side);
    cursor_init(side);
    if (!(g_selection_flags & TEAM)) portrait_pick(side);
    g_joining = 1;
}

static void pick_costume(int side) {
    uint32_t bit = 1u << side;
    int index = g_picks[side] & 15, choice = index;
    if (!g_available[side][index] && index != 4) {
        if ((g_select_pad[side] & 4) && ((g_selection_flags ^ g_picked) & bit)) choice |= 16;
        if (g_available[side ^ 1][index] == (choice & 16) + 1) choice ^= 16;
    }
    if (choice != g_picks[side]) {
        g_picks[side] = choice;
        if (!(g_selection_flags & TEAM) && !(g_picked & bit)) portrait_pick(side);
        costume_icon(side);
    }
}

static void choose_arena(int side) {
    if (g_arena >= 9) g_arena = 8;
    if (!g_choose_arena || (g_match_mode != 1 && g_match_mode != 4)
        || g_picked == (g_selection_flags & 3)) return;
    if (g_select_pad[side] & 1) {
        sound_play(0, 20, 0, 0);
        g_arena = g_arena ? g_arena - 1 : 8;
    }
    if (g_select_pad[side] & 2) {
        sound_play(0, 20, 0, 0);
        if (++g_arena >= 9) g_arena = 0;
    }
}

static int pick_buttons(void) {
    read_selection();
    try_join(0);
    try_join(1);
    /* Practice can hand control to the other side during this loop. */
    for (int side = !(g_selection_flags & 1); side <= !!(g_selection_flags & 2); ++side) {
        uint32_t bit = 1u << side;
        if ((g_select_pad[side] & 0xa000) && !(g_picked & bit)) pick_step(side);
        pick_costume(side);
        if (g_select_pad[side] & 16) {
            if (g_contenders[side].picked || (g_selection_flags & DUMMY) || (g_picked & bit)) pick_cancel(side);
            else if (pick_leave(side) < 0) return -1;
        }
        if ((g_select_pad[side] & 64) && ((g_selection_flags ^ g_picked) & bit)) {
            int i = g_picks[side] & 15;
            if (i == 4 || !g_available[side][i]) {
                sound_play(0, 23, 0, 0);
                pick_confirm(side);
                if (g_contenders[side].picked == 4 || !(g_selection_flags & TEAM)) pick_done(side);
            } else sound_play(0, 19, 0, 0);
        }
        if ((g_select_pad[side] & 0x800) && g_contenders[side].picked && ((g_selection_flags ^ g_picked) & bit)) {
            sound_play(0, 23, 0, 0);
            pick_done(side);
        }
        choose_arena(side);
    }
    return 0;
}

int32_t pick_input(void) {
#ifndef SPY_REPLAY
    int active = motk_input_begin();
#endif
    int result = pick_buttons();
#ifndef SPY_REPLAY
    motk_input_end(port_cpu, active);
#endif
    return result;
}

static int selection_banner(void) {
    switch (g_match_mode) {
    case 0: return 1;
    case 1: return g_choose_arena ? 8 : 0;
    case 2: return 2;
    case 3: return 3;
    case 4: return g_choose_arena ? 9 : 5;
    case 8: return 4;
    default: return 0;
    }
}

static void start_picks(uint32_t flags, uint32_t first, uint32_t second) {
    g_demo_step = 414;
    banner_set(selection_banner(), 30, first, second);
    g_selection_flags = flags;
    choices_reset(0);
    choices_reset(1);
    memset(port_at(ADDRESS_g_selection_title), 0, 32 * sizeof(ref));
    for (int side = 0; side < 2; ++side) {
        g_contenders[side].picked = 0;
        if (!(flags & REMATCH)) memset(g_contenders[side].team, 255, 4);
    }
    name_lines_init();
    icons_init();
    g_selection_title = sprite_icon(256, 511, 512, 384, 228, 75, 1);
    sprite_move(g_selection_title, 28, 153, 456, 75, 40, 0);
    if (flags & DEMO) {
        g_picks[CURRENT_HUMAN] = 0;
        g_picks[!CURRENT_HUMAN] = 8;
    } else if (flags & REMATCH) {
        memcpy(g_picks, g_saved_pick, sizeof g_picks);
        int other = !CURRENT_HUMAN;
        int choice = g_picks[other];
        if (!g_joining && (choice & 15) < 14) g_available[other][choice & 15] = (choice & 16) + 1;
    }
    for (int side = 0; side < 2; ++side) {
        int choice = g_picks[side];
        while ((choice & 15) >= 14 || g_available[side][choice & 15] == -1)
            if (--choice < 0) choice = 13;
        g_picks[side] = choice;
    }
    g_picked = 0;
    cursor_init(0);
    cursor_init(1);
    if (!(flags & TEAM)) {
        if (flags & 1) portrait_pick(0);
        if (flags & 2) portrait_pick(1);
    }
    hologram_init(224, 592, 0);
    hologram_init(240, 602, 1);
}

static int picks_complete(void) { return g_picked == (g_selection_flags & 3); }

static int selection_tick(void) {
    if (g_demo_step) --g_demo_step;
    frame_begin();
    for (int side = 0; side < 2; ++side)
        AddPrim(AT(uint32_t, g_order) + 2, ADDRESS(g_name_lines[side][g_buffer]));
    banner_tick();
    choice_names();
    icons_tick();
    if (!picks_complete() && pick_input() < 0) return 0;
    stars_queue(star_field(g_star_points, g_star_packets[g_buffer], 3795));
    portrait_tick(0);
    portrait_tick(1);
    effects_tick();
    quads_tick();
    DrawSync(0);
    portrait_load();
    frame_end();
    --g_menu_timeout;
    --g_selected_wait;
    return 1;
}

static int finish_picks(int accepted) {
    ref *faces = port_at(ADDRESS_g_selection_title);
    for (int i = 0; i < 32; ++i) remove_face(&faces[i]);
    if (!accepted) {
        sound_play(0, 24, 0, 0);
        return 0;
    }
    if (g_selection_flags & DEMO) {
        g_human_count = 1;
        g_contenders[CURRENT_HUMAN].cpu = 0;
        g_contenders[!CURRENT_HUMAN].cpu = g_cpu_level + 1;
    } else {
        g_human_count = 0;
        for (int side = 0; side < 2; ++side) {
            if (g_selection_flags & (1u << side)) {
                ++g_human_count;
                g_contenders[side].cpu = 0;
            } else g_contenders[side].cpu = g_match_mode == 2 ? 2 : g_cpu_level + 1;
        }
        if (g_match_mode == 4) {
            g_contenders[!CURRENT_HUMAN].cpu = -1;
            g_human_count = 1;
        }
        if (g_menu_timeout) {
            for (int side = 0; side < 2; ++side) {
                if (!(g_selection_flags & (1u << side))) continue;
                for (int i = 0; i < 4; ++i) {
                    uint8_t code = g_contenders[side].team[i];
                    if (code != 9 && code < 64 && g_code_order[code] < 13)
                        ++AT(uint16_t, ADDRESS_g_records)[g_code_order[code]];
                }
            }
        }
    }
    if (!g_menu_timeout) sound_play(0, 25, 0, 0);
    return g_menu_timeout;
}

int32_t selection_run(uint32_t flags, ref unused, uint32_t first, uint32_t second) {
    (void)unused;
#ifndef SPY_REPLAY
    motk_select_begin(flags);
#endif
    start_picks(flags, first, second);
    int accepted = 1;
    while ((!picks_complete() || g_selected_wait) && g_menu_timeout) {
        if (!selection_tick()) { accepted = 0; break; }
    }
    int result = finish_picks(accepted);
#ifndef SPY_REPLAY
    motk_select_end();
#endif
    return result;
}
