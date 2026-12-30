#include "overlay.h"
#include "body.h"
#include "collision.h"
#include "commands.h"
#include "joints.h"
#include "scene.h"
#include "sound.h"
#include "specials.h"
#include "port_names.h"

/* The first three refs locate the tactics, combo list and decision routine
 * of the slot A executable. Its partner loads the same layout 0x56800 bytes
 * higher. The incoming slot is authoritative, even for a custom skin. */
const struct fighter_template templates[9] = {
    {SOLO,   {0x80157aec, 0x80157474, 0x801523e8, 1700,3200,28}, {0x801575e4,10,63}, 128,25,35},
    {ARDEN,  {0x80156e70, 0x80156890, 0x801524c0, 1900,2800,22}, {0x801569b8, 7,63}, 120,25,35},
    {CHEWIE, {0x801571f8, 0x80156c6c, 0x80152f50, 1800,3400,23}, {0x80156da0, 5,63}, 105,25,35},
    {THOK,   {0x80156588, 0x80155fc4, 0x80152744, 1800,2800,18}, {0x801560bc, 8,31},   0,33,33},
    {HOAR,   {0x801576a4, 0x801570ac, 0x8015266c, 2000,3800,22}, {0x801571d4, 8,63}, 122,33,35},
    {LUKE,   {0x80157760, 0x8015710c, 0x80152f18, 1900,2800,21}, {0x80157228,10,63},  97,35,33},
    {FETT,   {0x801580d8, 0x80157bf4, 0x80153894, 2048,4096,18}, {0,0,0},             86,25,35},
    {LEIA,   {0x801582ec, 0x80157cc4, 0x80153688, 2200,3800,22}, {0x80157dec, 7,63}, 127,41,35},
    {VADER,  {0x801572d0, 0x80156d90, 0x801530fc, 2100,3600,14}, {0x80156e58, 5,63},  94,35,33}
};

static void assign_ai(ref fighter, int id, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct template_ai *ai = &templates[id].ai;
    f->tactics = in_slot(ai->tactics, slot);
    f->keep_near = ai->near_range;
    f->keep_far = ai->far_range;
    f->combos = in_slot(ai->combos, slot);
    f->combo_count = ai->count;
    f->decide = in_slot(ai->think, slot);
    take_combos(fighter);
}

void equip_ai(ref fighter, enum template_id id, int slot) {
    struct fighter *f = AT(struct fighter, fighter);
    if (fighter_skill(f->side) && f->decide != in_slot(templates[id].ai.think, slot))
        assign_ai(fighter, id, slot);
}

static int32_t leap(ref fighter, int id) {
    struct fighter *f = AT(struct fighter, fighter);
    const struct fighter_template *t = &templates[id];
    int ticks = f->running == t->short_move ? t->short_time : t->long_time;
    launch_fighter(fighter, (uint32_t)ticks, id == THOK ? 8736 : 8224);
    if (id == THOK) {
        static const uint8_t legs[] = {0, 2, 5, 1, 4};
        for (int n = 0; n < 5; ++n) mark_joint_at(f->side, legs[n], 20);
    }
    return 1;
}

static int32_t decide(ref pad, ref fighter) {
    computer_turn(pad, fighter);
    return 0;
}

static void arden_arm(ref fighter, int slot) {
    const struct fighter *f = AT(const struct fighter, fighter);
    static const uint8_t arm[] = {13, 12, 17, 18, 19};
    int32_t *move = AT(int32_t, in_slot(0x80157004, slot));
    if (*move == -1) *move = f->running;
    for (int n = 0; n < 5; ++n) {
        ref joint = joint_address(f->side, arm[n]);
        int32_t *scale = AT(int32_t, joint + 0x64);
        if (scale[0] < 5120)
            for (int j = 0; j < 3; ++j) scale[j] += 544;
        AT(struct joint, joint)->marks |= 0x400000;
    }
    if (f->running != *move) *move = -1;
}

static struct effect *flash(int side, uint32_t joint, int kind) {
    return AT(struct effect, mark_joint_at(side, joint, kind));
}

static void charged_flash(int side, uint32_t joint) {
    struct effect *spark = flash(side, joint, 48);
    if (spark) {
        spark->life = 7;
        spark->scale = (int32_t)((uint32_t)spark->scale * 4);
    }
}

static int32_t charge(ref fighter, int id, int slot) {
    const struct template_attack *p = &templates[id].powered;
    ref attack = powered_attack(fighter, in_slot(p->table, slot), p->count, p->cost);
    const struct fighter *f = AT(const struct fighter, fighter);
    if (attack) {
        int side = f->side;
        uint32_t joint = AT(const struct attack_values, attack)->joint;
        if (id == ARDEN) {
            struct effect *e = flash(side, joint, 26);
            if (e) {
                e->life = 7;
                e->scale = 1351;
            }
            *AT(int32_t, in_slot(0x80156f3c, slot)) = f->running;
            sound_play(side + 2, 14, 0, 0);
        } else {
            if (id == HOAR || id == THOK) {
                static const uint8_t fists[] = {17, 20, 18, 19};
                for (int n = 0; n < 4; ++n) {
                    struct effect *e = flash(side, fists[n], id == THOK ? 20 : 45);
                    if (e && id == HOAR) e->scale = (int32_t)((uint32_t)e->scale * 2);
                }
            } else if (id == LEIA) {
                charged_flash(side, 18);
                charged_flash(side, 19);
            } else {
                charged_flash(side, id == LUKE || id == VADER ? 17 : joint);
            }
            sound_play(0, 7, 0, 0);
        }
    }
    if (id == ARDEN) arden_arm(fighter, slot);
    return 1;
}

int32_t hs_think_a(ref pad, ref fighter) { return decide(pad, fighter); }
int32_t hs_think_b(ref pad, ref fighter) { return decide(pad, fighter); }
void hs_tactics_a(ref fighter) { assign_ai(fighter, SOLO, 0); }
void hs_tactics_b(ref fighter) { assign_ai(fighter, SOLO, 1); }
int32_t hs_leap_a(ref owner, ref fighter) { (void)owner; return leap(fighter, SOLO); }
int32_t hs_leap_b(ref owner, ref fighter) { (void)owner; return leap(fighter, SOLO); }
int32_t hs_charge_a(ref owner, ref fighter) { (void)owner; return charge(fighter, SOLO, 0); }
int32_t hs_charge_b(ref owner, ref fighter) { (void)owner; return charge(fighter, SOLO, 1); }

int32_t al_think_a(ref pad, ref fighter) { return decide(pad, fighter); }
int32_t al_think_b(ref pad, ref fighter) { return decide(pad, fighter); }
void al_tactics_a(ref fighter) { assign_ai(fighter, ARDEN, 0); }
void al_tactics_b(ref fighter) { assign_ai(fighter, ARDEN, 1); }
int32_t al_leap_a(ref owner, ref fighter) { (void)owner; return leap(fighter, ARDEN); }
int32_t al_leap_b(ref owner, ref fighter) { (void)owner; return leap(fighter, ARDEN); }
int32_t al_charge_a(ref owner, ref fighter) { (void)owner; return charge(fighter, ARDEN, 0); }
int32_t al_charge_b(ref owner, ref fighter) { (void)owner; return charge(fighter, ARDEN, 1); }
void al_arm_a(ref owner, ref fighter) { (void)owner; arden_arm(fighter, 0); }
void al_arm_b(ref owner, ref fighter) { (void)owner; arden_arm(fighter, 1); }

int32_t ch_think_a(ref pad, ref fighter) { return decide(pad, fighter); }
int32_t ch_think_b(ref pad, ref fighter) { return decide(pad, fighter); }
void ch_tactics_a(ref fighter) { assign_ai(fighter, CHEWIE, 0); }
void ch_tactics_b(ref fighter) { assign_ai(fighter, CHEWIE, 1); }
int32_t ch_leap_a(ref owner, ref fighter) { (void)owner; return leap(fighter, CHEWIE); }
int32_t ch_leap_b(ref owner, ref fighter) { (void)owner; return leap(fighter, CHEWIE); }
int32_t ch_charge_a(ref owner, ref fighter) { (void)owner; return charge(fighter, CHEWIE, 0); }
int32_t ch_charge_b(ref owner, ref fighter) { (void)owner; return charge(fighter, CHEWIE, 1); }

int32_t th_think_a(ref pad, ref fighter) { return decide(pad, fighter); }
int32_t th_think_b(ref pad, ref fighter) { return decide(pad, fighter); }
void th_tactics_a(ref fighter) { assign_ai(fighter, THOK, 0); }
void th_tactics_b(ref fighter) { assign_ai(fighter, THOK, 1); }
int32_t th_leap_a(ref owner, ref fighter) { (void)owner; return leap(fighter, THOK); }
int32_t th_leap_b(ref owner, ref fighter) { (void)owner; return leap(fighter, THOK); }
int32_t th_charge_a(ref owner, ref fighter) { (void)owner; return charge(fighter, THOK, 0); }
int32_t th_charge_b(ref owner, ref fighter) { (void)owner; return charge(fighter, THOK, 1); }

int32_t ho_think_a(ref pad, ref fighter) { return decide(pad, fighter); }
int32_t ho_think_b(ref pad, ref fighter) { return decide(pad, fighter); }
void ho_tactics_a(ref fighter) { assign_ai(fighter, HOAR, 0); }
void ho_tactics_b(ref fighter) { assign_ai(fighter, HOAR, 1); }
int32_t ho_leap_a(ref owner, ref fighter) { (void)owner; return leap(fighter, HOAR); }
int32_t ho_leap_b(ref owner, ref fighter) { (void)owner; return leap(fighter, HOAR); }
int32_t ho_charge_a(ref owner, ref fighter) { (void)owner; return charge(fighter, HOAR, 0); }
int32_t ho_charge_b(ref owner, ref fighter) { (void)owner; return charge(fighter, HOAR, 1); }

int32_t ls_think_a(ref pad, ref fighter) { return decide(pad, fighter); }
int32_t ls_think_b(ref pad, ref fighter) { return decide(pad, fighter); }
void ls_tactics_a(ref fighter) { assign_ai(fighter, LUKE, 0); }
void ls_tactics_b(ref fighter) { assign_ai(fighter, LUKE, 1); }
int32_t ls_leap_a(ref owner, ref fighter) { (void)owner; return leap(fighter, LUKE); }
int32_t ls_leap_b(ref owner, ref fighter) { (void)owner; return leap(fighter, LUKE); }
int32_t ls_charge_a(ref owner, ref fighter) { (void)owner; return charge(fighter, LUKE, 0); }
int32_t ls_charge_b(ref owner, ref fighter) { (void)owner; return charge(fighter, LUKE, 1); }

int32_t bf_think_a(ref pad, ref fighter) { return decide(pad, fighter); }
int32_t bf_think_b(ref pad, ref fighter) { return decide(pad, fighter); }
void bf_tactics_a(ref fighter) { assign_ai(fighter, FETT, 0); }
void bf_tactics_b(ref fighter) { assign_ai(fighter, FETT, 1); }
int32_t bf_leap_a(ref owner, ref fighter) { (void)owner; return leap(fighter, FETT); }
int32_t bf_leap_b(ref owner, ref fighter) { (void)owner; return leap(fighter, FETT); }

int32_t le_think_a(ref pad, ref fighter) { return decide(pad, fighter); }
int32_t le_think_b(ref pad, ref fighter) { return decide(pad, fighter); }
void le_tactics_a(ref fighter) { assign_ai(fighter, LEIA, 0); }
void le_tactics_b(ref fighter) { assign_ai(fighter, LEIA, 1); }
int32_t le_leap_a(ref owner, ref fighter) { (void)owner; return leap(fighter, LEIA); }
int32_t le_leap_b(ref owner, ref fighter) { (void)owner; return leap(fighter, LEIA); }
int32_t le_charge_a(ref owner, ref fighter) { (void)owner; return charge(fighter, LEIA, 0); }
int32_t le_charge_b(ref owner, ref fighter) { (void)owner; return charge(fighter, LEIA, 1); }

int32_t dv_think_a(ref pad, ref fighter) { return decide(pad, fighter); }
int32_t dv_think_b(ref pad, ref fighter) { return decide(pad, fighter); }
void dv_tactics_a(ref fighter) { assign_ai(fighter, VADER, 0); }
void dv_tactics_b(ref fighter) { assign_ai(fighter, VADER, 1); }
int32_t dv_leap_a(ref owner, ref fighter) { (void)owner; return leap(fighter, VADER); }
int32_t dv_leap_b(ref owner, ref fighter) { (void)owner; return leap(fighter, VADER); }
int32_t dv_charge_a(ref owner, ref fighter) { (void)owner; return charge(fighter, VADER, 0); }
int32_t dv_charge_b(ref owner, ref fighter) { (void)owner; return charge(fighter, VADER, 1); }
