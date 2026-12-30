/* US 3595c. The startup buttons are sampled before the fighters take
 * their first steps. The original PLR interprets these as whole chords. */
#include "reactions.h"
#include "joints.h"
#include "overlay.h"
#include "scene.h"
#include "sound.h"
#include "port_names.h"
#include <string.h>

static void resize(int32_t side, int point, struct joint *j, int size) {
    for (int i = 0; i < 3; ++i) j->proportions[i] = size;
    joint_set(side, point, 0x400000);
}

static void long_limbs(int side) {
    const int points[] = {2,5,3,6,12,15,13,16};
    struct joint *j[8];
    for (int i = 0; i < 8; ++i) j[i] = AT(struct joint, joint_address(side, points[i]));
    for (int i = 0; i < 8; ++i) resize(side, points[i], j[i], i & 2 ? 6200 : 5500);
}

void fighter_modifiers(ref fighter) {
    struct fighter *f = AT(struct fighter, fighter);
    int side = f->side, id = f->character & 15;
    struct joint *head = AT(struct joint, joint_address(side, 10));
    uint16_t keys = f->sampled[1];
    match_mode();
    if (id != CHEWIE && id != THOK && id != VADER &&
        !((id == SOLO || id == LUKE) && (f->character & 0x20)))
        resize(side, 10, head, id == SOLO ? 4300 : 4500);
    if (!(keys & 0x100)) return;

    if (keys == 0x106) {
        scene_visibility(1);
        sound_play(0, 6, 0, 0);
    } else if ((keys == 0x9118 || keys == 0x6182) && (match_mode() == 4 || match_mode() == 1)) {
        if (keys == 0x9118) g_auto_block = 1;
        else g_regeneration = 1;
        sound_play(0, 12, 0, 0);
    } else if (keys == 0x4140) {
        long_limbs(side);
        sound_play(0, 17, 0, 0);
        resize(side, 10, head, 7000);
    } else if (keys == 0x4142 && match_mode() == 1) {
        sound_play(0, 17, 0, 0);
        ref model = component(fighter, PART_MODEL);
        memcpy(AT(int32_t, model + 0x30), port_ram(0x80019428u), 12);
        int32_t *radius = AT(int32_t, f->stats + 0x20);
        f->speed = 1277;
        *radius = (*radius * 1277) >> 12;
        resize(side, 10, head, 15000);
        match_set(0x80000u << side);
    } else {
        sound_play(0, 7, 0, 0);
        resize(side, 10, head, 7000);
    }
}

void projectiles_clear(ref base, int32_t count) {
    for (int i = 0; i < count; ++i) {
        ref *shot = AT(ref, base + 92 * i);
        for (int j = 2; j > 0; --j) {
            struct effect *e = AT(struct effect, shot[j]);
            if (e) {
                e->flags |= 1;
                AT(struct quad, e->face)->flags |= 1;
            }
        }
        memset(shot, 0, 92);
    }
}
