/* Both copies of each fighter overlay use the same behaviour. Only the
 * addresses of the fighter's private tables and callbacks change. */
#ifndef OTK_OVERLAY_H
#define OTK_OVERLAY_H
#include "fighter.h"

enum template_id { SOLO, ARDEN, CHEWIE, THOK, HOAR, LUKE, FETT, LEIA, VADER };
struct template_ai {
    ref tactics, combos, think;
    int16_t near_range, far_range, count;
};
struct template_attack {
    ref table;
    uint16_t count, cost;
};
struct fighter_template {
    enum template_id id;
    struct template_ai ai;
    struct template_attack powered;
    int16_t short_move, short_time, long_time;
};
extern const struct fighter_template templates[9];
static inline ref in_slot(ref slot_a, int slot) { return slot_a + (slot ? 0x56800u : 0); }

void weapon_table(struct fighter *f, enum template_id id, ref base, int armed);
void equip_ai(ref fighter, enum template_id id, int slot);
int outfit_ready(enum template_id id, int slot);
void outfit_apply(ref fighter, enum template_id id, int slot);

/* 8004f148 */ void computer_turn(ref pad, ref fighter);

/* hs_a:801523e8 */ int32_t hs_think_a(ref pad, ref fighter);
/* hs_b:801a8be8 */ int32_t hs_think_b(ref pad, ref fighter);
/* hs_a:80152408 */ void hs_tactics_a(ref fighter);
/* hs_b:801a8c08 */ void hs_tactics_b(ref fighter);
/* hs_a:801524e0 */ int32_t hs_leap_a(ref owner, ref fighter);
/* hs_b:801a8ce0 */ int32_t hs_leap_b(ref owner, ref fighter);
/* hs_a:80152460 */ int32_t hs_charge_a(ref owner, ref fighter);
/* hs_b:801a8c60 */ int32_t hs_charge_b(ref owner, ref fighter);

/* al_a:801524c0 */ int32_t al_think_a(ref pad, ref fighter);
/* al_b:801a8cc0 */ int32_t al_think_b(ref pad, ref fighter);
/* al_a:801524e0 */ void al_tactics_a(ref fighter);
/* al_b:801a8ce0 */ void al_tactics_b(ref fighter);
/* al_a:80152818 */ int32_t al_leap_a(ref owner, ref fighter);
/* al_b:801a9018 */ int32_t al_leap_b(ref owner, ref fighter);
/* al_a:80152774 */ int32_t al_charge_a(ref owner, ref fighter);
/* al_b:801a8f74 */ int32_t al_charge_b(ref owner, ref fighter);
/* al_a:801514e4 */ void al_arm_a(ref owner, ref fighter);
/* al_b:801a7ce4 */ void al_arm_b(ref owner, ref fighter);

/* ch_a:80152f50 */ int32_t ch_think_a(ref pad, ref fighter);
/* ch_b:801a9750 */ int32_t ch_think_b(ref pad, ref fighter);
/* ch_a:80152f70 */ void ch_tactics_a(ref fighter);
/* ch_b:801a9770 */ void ch_tactics_b(ref fighter);
/* ch_a:80153048 */ int32_t ch_leap_a(ref owner, ref fighter);
/* ch_b:801a9848 */ int32_t ch_leap_b(ref owner, ref fighter);
/* ch_a:80152fc8 */ int32_t ch_charge_a(ref owner, ref fighter);
/* ch_b:801a97c8 */ int32_t ch_charge_b(ref owner, ref fighter);

/* th_a:80152744 */ int32_t th_think_a(ref pad, ref fighter);
/* th_b:801a8f44 */ int32_t th_think_b(ref pad, ref fighter);
/* th_a:80152764 */ void th_tactics_a(ref fighter);
/* th_b:801a8f64 */ void th_tactics_b(ref fighter);
/* th_a:801527bc */ int32_t th_leap_a(ref owner, ref fighter);
/* th_b:801a8fbc */ int32_t th_leap_b(ref owner, ref fighter);
/* th_a:80152844 */ int32_t th_charge_a(ref owner, ref fighter);
/* th_b:801a9044 */ int32_t th_charge_b(ref owner, ref fighter);

/* ho_a:8015266c */ int32_t ho_think_a(ref pad, ref fighter);
/* ho_b:801a8e6c */ int32_t ho_think_b(ref pad, ref fighter);
/* ho_a:8015268c */ void ho_tactics_a(ref fighter);
/* ho_b:801a8e8c */ void ho_tactics_b(ref fighter);
/* ho_a:80152854 */ int32_t ho_leap_a(ref owner, ref fighter);
/* ho_b:801a9054 */ int32_t ho_leap_b(ref owner, ref fighter);
/* ho_a:801526e4 */ int32_t ho_charge_a(ref owner, ref fighter);
/* ho_b:801a8ee4 */ int32_t ho_charge_b(ref owner, ref fighter);

/* ls_a:80152f18 */ int32_t ls_think_a(ref pad, ref fighter);
/* ls_b:801a9718 */ int32_t ls_think_b(ref pad, ref fighter);
/* ls_a:80152f38 */ void ls_tactics_a(ref fighter);
/* ls_b:801a9738 */ void ls_tactics_b(ref fighter);
/* ls_a:8015300c */ int32_t ls_leap_a(ref owner, ref fighter);
/* ls_b:801a980c */ int32_t ls_leap_b(ref owner, ref fighter);
/* ls_a:80152f90 */ int32_t ls_charge_a(ref owner, ref fighter);
/* ls_b:801a9790 */ int32_t ls_charge_b(ref owner, ref fighter);

/* bf_a:80153894 */ int32_t bf_think_a(ref pad, ref fighter);
/* bf_b:801aa094 */ int32_t bf_think_b(ref pad, ref fighter);
/* bf_a:801538b4 */ void bf_tactics_a(ref fighter);
/* bf_b:801aa0b4 */ void bf_tactics_b(ref fighter);
/* bf_a:801539e0 */ int32_t bf_leap_a(ref owner, ref fighter);
/* bf_b:801aa1e0 */ int32_t bf_leap_b(ref owner, ref fighter);

/* le_a:80153688 */ int32_t le_think_a(ref pad, ref fighter);
/* le_b:801a9e88 */ int32_t le_think_b(ref pad, ref fighter);
/* le_a:801536a8 */ void le_tactics_a(ref fighter);
/* le_b:801a9ea8 */ void le_tactics_b(ref fighter);
/* le_a:801537ac */ int32_t le_leap_a(ref owner, ref fighter);
/* le_b:801a9fac */ int32_t le_leap_b(ref owner, ref fighter);
/* le_a:80153700 */ int32_t le_charge_a(ref owner, ref fighter);
/* le_b:801a9f00 */ int32_t le_charge_b(ref owner, ref fighter);

/* dv_a:801530fc */ int32_t dv_think_a(ref pad, ref fighter);
/* dv_b:801a98fc */ int32_t dv_think_b(ref pad, ref fighter);
/* dv_a:8015311c */ void dv_tactics_a(ref fighter);
/* dv_b:801a991c */ void dv_tactics_b(ref fighter);
/* dv_a:801532e8 */ int32_t dv_leap_a(ref owner, ref fighter);
/* dv_b:801a9ae8 */ int32_t dv_leap_b(ref owner, ref fighter);
/* dv_a:8015326c */ int32_t dv_charge_a(ref owner, ref fighter);
/* dv_b:801a9a6c */ int32_t dv_charge_b(ref owner, ref fighter);

/* hs_a:801520b8 */ void hs_register_a(ref fighter);
/* hs_b:801a88b8 */ void hs_register_b(ref fighter);

/* al_a:801521e0 */ void al_register_a(ref fighter);
/* al_b:801a89e0 */ void al_register_b(ref fighter);

/* ch_a:80152c88 */ void ch_register_a(ref fighter);
/* ch_b:801a9488 */ void ch_register_b(ref fighter);

/* th_a:80152504 */ void th_register_a(ref fighter);
/* th_b:801a8d04 */ void th_register_b(ref fighter);

/* ho_a:801523b0 */ void ho_register_a(ref fighter);
/* ho_b:801a8bb0 */ void ho_register_b(ref fighter);

/* ls_a:80152b90 */ void ls_register_a(ref fighter);
/* ls_b:801a9390 */ void ls_register_b(ref fighter);

/* bf_a:80153530 */ void bf_register_a(ref fighter);
/* bf_b:801a9d30 */ void bf_register_b(ref fighter);

/* le_a:801533c4 */ void le_register_a(ref fighter);
/* le_b:801a9bc4 */ void le_register_b(ref fighter);

/* dv_a:80152e40 */ void dv_register_a(ref fighter);
/* dv_b:801a9640 */ void dv_register_b(ref fighter);

/* hs_a:80151e84 */ int32_t hs_throw_a(ref pad, ref fighter);
/* hs_b:801a8684 */ int32_t hs_throw_b(ref pad, ref fighter);

/* al_a:80151f88 */ int32_t al_throw_a(ref pad, ref fighter);
/* al_b:801a8788 */ int32_t al_throw_b(ref pad, ref fighter);

/* ch_a:8015295c */ int32_t ch_throw_a(ref pad, ref fighter);
/* ch_b:801a915c */ int32_t ch_throw_b(ref pad, ref fighter);

/* th_a:80152280 */ int32_t th_throw_a(ref pad, ref fighter);
/* th_b:801a8a80 */ int32_t th_throw_b(ref pad, ref fighter);

/* ho_a:80151d74 */ int32_t ho_throw_a(ref pad, ref fighter);
/* ho_b:801a8574 */ int32_t ho_throw_b(ref pad, ref fighter);

/* ls_a:80152234 */ int32_t ls_throw_a(ref pad, ref fighter);
/* ls_b:801a8a34 */ int32_t ls_throw_b(ref pad, ref fighter);

/* bf_a:801532fc */ int32_t bf_throw_a(ref pad, ref fighter);
/* bf_b:801a9afc */ int32_t bf_throw_b(ref pad, ref fighter);

/* le_a:80153144 */ int32_t le_throw_a(ref pad, ref fighter);
/* le_b:801a9944 */ int32_t le_throw_b(ref pad, ref fighter);

/* dv_a:80152bf8 */ int32_t dv_throw_a(ref pad, ref fighter);
/* dv_b:801a93f8 */ int32_t dv_throw_b(ref pad, ref fighter);

/* dv_a:80153174 */ int32_t dv_lift_a(ref pad, ref fighter);
/* dv_b:801a9974 */ int32_t dv_lift_b(ref pad, ref fighter);
/* dv_a:801531d8 */ int32_t dv_choke_a(ref pad, ref fighter);
/* dv_b:801a99d8 */ int32_t dv_choke_b(ref pad, ref fighter);

/* ch_a:80151010 */ void ch_outfit_a(ref fighter);
/* ch_b:801a7810 */ void ch_outfit_b(ref fighter);

/* th_a:80151040 */ void th_outfit_a(ref fighter);
/* th_b:801a7840 */ void th_outfit_b(ref fighter);

/* ho_a:80151008 */ void ho_outfit_a(ref fighter);
/* ho_b:801a7808 */ void ho_outfit_b(ref fighter);

/* ls_a:80151004 */ void ls_outfit_a(ref fighter);
/* ls_b:801a7804 */ void ls_outfit_b(ref fighter);

/* bf_a:8015101c */ void bf_outfit_a(ref fighter);
/* bf_b:801a781c */ void bf_outfit_b(ref fighter);

/* le_a:80151000 */ void le_outfit_a(ref fighter);
/* le_b:801a7800 */ void le_outfit_b(ref fighter);

/* hs_a:80151008 */ int32_t hs_swap_a(ref pad, ref fighter);
/* hs_b:801a7808 */ int32_t hs_swap_b(ref pad, ref fighter);
/* hs_a:80151ae8 */ int32_t hs_update_a(ref fighter);
/* hs_b:801a82e8 */ int32_t hs_update_b(ref fighter);

/* ch_a:8015153c */ int32_t ch_swap_a(ref pad, ref fighter);
/* ch_b:801a7d3c */ int32_t ch_swap_b(ref pad, ref fighter);
/* ch_a:8015259c */ int32_t ch_update_a(ref fighter);
/* ch_b:801a8d9c */ int32_t ch_update_b(ref fighter);

/* ho_a:80151380 */ int32_t ho_swap_a(ref pad, ref fighter);
/* ho_b:801a7b80 */ int32_t ho_swap_b(ref pad, ref fighter);
/* ho_a:801527bc */ int32_t ho_plume_a(ref owner, ref fighter);
/* ho_b:801a8fbc */ int32_t ho_plume_b(ref owner, ref fighter);

/* ls_a:801515f8 */ int32_t ls_swap_a(ref pad, ref fighter);
/* ls_b:801a7df8 */ int32_t ls_swap_b(ref pad, ref fighter);

/* bf_a:80151ca8 */ int32_t bf_swap_a(ref pad, ref fighter);
/* bf_b:801a84a8 */ int32_t bf_swap_b(ref pad, ref fighter);
/* bf_a:80152d8c */ void bf_jet_a(ref fighter, int32_t flying);
/* bf_b:801a958c */ void bf_jet_b(ref fighter, int32_t flying);
/* bf_a:8015390c */ int32_t bf_steer_a(ref pad, ref fighter);
/* bf_b:801aa10c */ int32_t bf_steer_b(ref pad, ref fighter);

/* le_a:801515f8 */ int32_t le_swap_a(ref pad, ref fighter);
/* le_b:801a7df8 */ int32_t le_swap_b(ref pad, ref fighter);

/* dv_a:801514e0 */ int32_t dv_swap_a(ref pad, ref fighter);
/* dv_b:801a7ce0 */ int32_t dv_swap_b(ref pad, ref fighter);

/* al_a:80151a94 */ int32_t al_update_a(ref fighter);
/* al_b:801a8294 */ int32_t al_update_b(ref fighter);
/* al_a:80151638 */ void al_release_a(ref fighter);
/* al_b:801a7e38 */ void al_release_b(ref fighter);
/* al_a:80151d44 */ void al_idle_a(ref fighter);
/* al_b:801a8544 */ void al_idle_b(ref fighter);

/* ls_a:8015110c */ void ls_edge_a(ref fighter);
/* ls_b:801a790c */ void ls_edge_b(ref fighter);

/* dv_a:80151004 */ void dv_edge_a(ref fighter);
/* dv_b:801a7804 */ void dv_edge_b(ref fighter);

/* le_a:80151144 */ void le_edge_a(ref fighter);
/* le_b:801a7944 */ void le_edge_b(ref fighter);

/* th_a:80151300 */ void th_edge_a(ref fighter);
/* th_b:801a7b00 */ void th_edge_b(ref fighter);

/* ho_a:801510fc */ void ho_edge_a(ref fighter);
/* ho_b:801a78fc */ void ho_edge_b(ref fighter);

/* ho_a:801520a0 */ int32_t ho_tick_a(ref fighter);
/* ho_b:801a88a0 */ int32_t ho_tick_b(ref fighter);

/* th_a:80151fdc */ int32_t th_tick_a(ref fighter);
/* th_b:801a87dc */ int32_t th_tick_b(ref fighter);

/* dv_a:801525d8 */ int32_t dv_tick_a(ref fighter);
/* dv_b:801a8dd8 */ int32_t dv_tick_b(ref fighter);

/* ls_a:80152670 */ int32_t ls_tick_a(ref fighter);
/* ls_b:801a8e70 */ int32_t ls_tick_b(ref fighter);

/* le_a:80152e04 */ int32_t le_tick_a(ref fighter);
/* le_b:801a9604 */ int32_t le_tick_b(ref fighter);

/* bf_a:80152e70 */ int32_t bf_tick_a(ref fighter);
/* bf_b:801a9670 */ int32_t bf_tick_b(ref fighter);

/* ls_a:80152468 */ void ls_hood_a(ref fighter);
/* ls_b:801a8c68 */ void ls_hood_b(ref fighter);

/* bf_a:801513e0 */ void bf_shapes_a(ref fighter, ref a, ref b);
/* bf_b:801a7be0 */ void bf_shapes_b(ref fighter, ref a, ref b);
/* bf_a:80151708 */ void bf_settle_a(void);
/* bf_b:801a7f08 */ void bf_settle_b(void);
/* bf_a:80151850 */ void bf_cape_a(ref fighter);
/* bf_b:801a8050 */ void bf_cape_b(ref fighter);

/* dv_a:801516a8 */ void dv_rest_a(ref fighter);
/* dv_b:801a7ea8 */ void dv_rest_b(ref fighter);
/* dv_a:801517a8 */ void dv_shapes_a(ref fighter, ref a, ref b);
/* dv_b:801a7fa8 */ void dv_shapes_b(ref fighter, ref a, ref b);
/* dv_a:80151ad0 */ void dv_settle_a(void);
/* dv_b:801a82d0 */ void dv_settle_b(void);
/* dv_a:80151c00 */ void dv_cape_a(ref fighter);
/* dv_b:801a8400 */ void dv_cape_b(ref fighter);

/* le_a:8015251c */ void le_rest_a(ref fighter);
/* le_b:801a8d1c */ void le_rest_b(ref fighter);
/* le_a:801526d0 */ void le_cloth_a(ref fighter);
/* le_b:801a8ed0 */ void le_cloth_b(ref fighter);

/* hs_a:801511e0 */ int32_t hs_fire_a(ref pad, ref fighter);
/* hs_b:801a79e0 */ int32_t hs_fire_b(ref pad, ref fighter);
/* hs_a:80151818 */ int32_t hs_toss_a(ref pad, ref fighter);
/* hs_b:801a8018 */ int32_t hs_toss_b(ref pad, ref fighter);

/* al_a:80151028 */ int32_t al_fire_a(ref pad, ref fighter);
/* al_b:801a7828 */ int32_t al_fire_b(ref pad, ref fighter);
/* al_a:80151760 */ int32_t al_blast_a(ref pad, ref fighter);
/* al_b:801a7f60 */ int32_t al_blast_b(ref pad, ref fighter);
/* al_a:80152538 */ int32_t al_pulse_a(ref item);
/* al_b:801a8d38 */ int32_t al_pulse_b(ref item);
/* al_a:80152664 */ int32_t al_field_a(ref item);
/* al_b:801a8e64 */ int32_t al_field_b(ref item);

/* ch_a:80151700 */ int32_t ch_power_a(ref pad, ref fighter);
/* ch_b:801a7f00 */ int32_t ch_power_b(ref pad, ref fighter);
/* ch_a:80151c10 */ int32_t ch_toss_a(ref pad, ref fighter);
/* ch_b:801a8410 */ int32_t ch_toss_b(ref pad, ref fighter);
/* ch_a:80151db0 */ int32_t ch_scatter_a(ref pad, ref fighter);
/* ch_b:801a85b0 */ int32_t ch_scatter_b(ref pad, ref fighter);
/* ch_a:8015217c */ int32_t ch_fire_a(ref pad, ref fighter);
/* ch_b:801a897c */ int32_t ch_fire_b(ref pad, ref fighter);

/* bf_a:80152134 */ int32_t bf_fire_a(ref pad, ref fighter);
/* bf_b:801a8934 */ int32_t bf_fire_b(ref pad, ref fighter);

/* th_a:8015153c */ int32_t th_orbit_a(ref item);
/* th_b:801a7d3c */ int32_t th_orbit_b(ref item);

/* th_a:80151858 */ int32_t th_wave_a(ref pad, ref fighter);
/* th_b:801a8058 */ int32_t th_wave_b(ref pad, ref fighter);
/* th_a:80151a84 */ int32_t th_shrink_a(ref pad, ref fighter);
/* th_b:801a8284 */ int32_t th_shrink_b(ref pad, ref fighter);
/* th_a:80151d0c */ int32_t th_grow_a(ref pad, ref fighter);
/* th_b:801a850c */ int32_t th_grow_b(ref pad, ref fighter);

/* ho_a:8015154c */ int32_t ho_grain_a(ref item);
/* ho_b:801a7d4c */ int32_t ho_grain_b(ref item);
/* ho_a:801516b8 */ int32_t ho_sand_a(ref pad, ref fighter);
/* ho_b:801a7eb8 */ int32_t ho_sand_b(ref pad, ref fighter);
/* ho_a:80151960 */ int32_t ho_barrage_a(ref pad, ref fighter);
/* ho_b:801a8160 */ int32_t ho_barrage_b(ref pad, ref fighter);

/* ls_a:801517c0 */ int32_t ls_return_a(ref item);
/* ls_b:801a7fc0 */ int32_t ls_return_b(ref item);
/* ls_a:80151bd4 */ int32_t ls_cast_a(ref pad, ref fighter);
/* ls_b:801a83d4 */ int32_t ls_cast_b(ref pad, ref fighter);
/* ls_a:80151f6c */ int32_t ls_bolt_a(ref pad, ref fighter);
/* ls_b:801a876c */ int32_t ls_bolt_b(ref pad, ref fighter);

/* dv_a:80152288 */ int32_t dv_bolt_a(ref pad, ref fighter);
/* dv_b:801a8a88 */ int32_t dv_bolt_b(ref pad, ref fighter);

/* bf_a:80151e80 */ int32_t bf_wire_a(ref item);
/* bf_b:801a8680 */ int32_t bf_wire_b(ref item);
/* bf_a:8015269c */ int32_t bf_grenade_a(ref pad, ref fighter);
/* bf_b:801a8e9c */ int32_t bf_grenade_b(ref pad, ref fighter);
/* bf_a:8015283c */ int32_t bf_wrist_a(ref pad, ref fighter);
/* bf_b:801a903c */ int32_t bf_wrist_b(ref pad, ref fighter);

/* le_a:801517c4 */ void le_dampen_a(ref amplitude, ref output, ref unused, ref clock);
/* le_b:801a7fc4 */ void le_dampen_b(ref amplitude, ref output, ref unused, ref clock);
/* le_a:80151958 */ void le_scatter_a(ref fighter, ref at, ref action, int32_t generation);
/* le_b:801a8158 */ void le_scatter_b(ref fighter, ref at, ref action, int32_t generation);
/* le_a:80151b58 */ int32_t le_split_a(ref item);
/* le_b:801a8358 */ int32_t le_split_b(ref item);
/* le_a:80151dc8 */ int32_t le_sentry_a(ref item);
/* le_b:801a85c8 */ int32_t le_sentry_b(ref item);
/* le_a:80152150 */ int32_t le_grenade_a(ref pad, ref fighter);
/* le_b:801a8950 */ int32_t le_grenade_b(ref pad, ref fighter);
#endif
