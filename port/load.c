#include "load.h"
#include "menu.h"
#include "announcement.h"
#include "archive.h"
#include "library.h"
#include "stage.h"
#include "storage.h"
#include "display.h"
#include "body.h"
#include "props.h"
#include "animation.h"
#include "fighter.h"
#include "joints.h"
#include "sound.h"
#include "ribbons.h"
#include "meters.h"
#include "effect_lists.h"
#include "roster_api.h"
#include "port_names.h"
#include <string.h>

_Static_assert(sizeof(struct team_model) == 209, "packed character record");
_Static_assert(sizeof(struct bank_cell) == 48, "effect cell");

void sheet_load(ref source, const struct psyq_rect *place, ref cells) {
    int32_t bytes = 4;
    ref cursor = *AT(const uint32_t, source) == 16 ? source
                 : archive_read(AT(const char, source), 0, &bytes, 1);
    if (!cursor) { bios_exit(0); return; }
    ref end = cursor + bytes;
    ClearImage(place, 0, 0, 0);
    DrawSync(0);
    OpenTIM(cursor);
    struct bank_cell *cell = AT(struct bank_cell, cells);
    while (cursor < end) {
        struct psyq_tim image;
        if (!ReadTIM(&image)) return;
        if (image.clut_data) {
            struct psyq_rect *palette = AT(struct psyq_rect, image.clut_rect);
            int16_t xy[2];
            reserve_clut(xy);
            cell->x = palette->x = xy[0];
            cell->y = palette->y = xy[1];
            cell->clut = GetClut(xy[0], xy[1]) & 0xffff;
            memcpy(cell->palette, port_at(image.clut_data), sizeof cell->palette);
            LoadImage(image.clut_rect, image.clut_data);
            DrawSync(0);
        }
        if (!image.pixel_data) return;
        struct psyq_rect *area = AT(struct psyq_rect, image.pixel_rect);
        cell->u = area->x * 4;
        cell->v = area->y;
        cell->width = area->w;
        cell->height = area->h;
        mapping_add(cell->u, cell->v);
        area->x += place->x;
        area->y += place->y;
        LoadImage(image.pixel_rect, image.pixel_data);
        DrawSync(0);
        ++cell;
        if (g_next_image <= cursor) break;
        cursor = g_next_image;
    }
}

void front_load(void) {
    int32_t length = 0;
    ref file = archive_read(AT(const char, 0x80019f10u), 0, &length, 1);
    if (!file) { bios_exit(0); return; }
    ref end = file + length;
    /* The first 28 tiles share a tightly packed atlas. The rest carry
     * absolute positions. Keep the retail atlas to restore after paging. */
    for (int i = 0; i < 28; ++i)
        file = picture_next(file, (i & 1) * 256, 496 + i / 2,
                            640 + (i & 7) * 16, 384 + (i / 8) * 32);
    while (file < end) file = picture_next(file, 0, 0, 0, 0);
    mapping_clear();
    for (int n = 0; n < 3; ++n) g_sheet_address[n] = effect_sheet(n);
    static const ref paths[] = {0x80019f30u, 0x80019f58u, 0x80019f84u};
    for (int n = 0; n < 3; ++n) {
        struct psyq_rect place = {768 + 64 * n, 256, 64, 256};
        g_effect_pages[n] = GetTPage(0, 0, place.x, place.y);
        sheet_load(paths[n], &place, g_sheet_address[n]);
    }
    g_reserved_rows = g_next_clut;
#ifndef SPY_REPLAY
    motk_front_loaded();
#endif
}

void front_space(void) {
    g_read_capacity = 0xad000;
    g_read_buffer = g_load_memory + 0x7b800;
}

void backdrop_setup(ref settings, ref unused1, ref unused2, int32_t wait) {
    (void)unused1; (void)unused2;
    stage_setup(settings, settings + 16, 1, wait);
    if (!(*AT(uint32_t, settings + 0x194) & 32)) props_init();
}

static size_t stem(char *out, const char *model) {
    size_t i = 0;
    while (i < 56 && model[i] && model[i] != '.') {
        out[i] = model[i];
        ++i;
    }
    return i;
}

void outfit_path(char name[64], const char *model, uint32_t costume) {
    size_t i = stem(name, model);
    if (costume & 32) name[i++] = 'a';
    if (costume & 16) name[i++] = '2';
    if (costume & 64) name[i++] = 'b';
    memcpy(name + i, ".plr", 5);
}

static ref fighter_data(int side) { return side ? 0x80173000u : 0x8011c800u; }

void fighter_seek(int32_t side, uint32_t choice) {
    char path[64];
    outfit_path(path, g_characters[choice & 15].model, choice + 64 * side);
    archive_seek(path);
}

void fighter_read(int32_t side, uint32_t choice) {
    char path[64];
    outfit_path(path, g_characters[choice & 15].model, choice + 64 * side);
    int32_t length = 0x8b000;
    archive_read(path, fighter_data(side), &length, 0);
}

void arena_read(int32_t number) {
#ifndef SPY_REPLAY
    number = motk_requested_arena(number);
#endif
    char path[64];
    size_t i = stem(path, (const char *)g_arenas[number] + 80);
    memcpy(path + i, ".arn", 5);
    int32_t length = 0x39800;
    archive_read(path, 0x800da000u, &length, 0);
}

/* The shadow is its own body with the same animation stream as the
 * visible model. Keep the association by index through scene resets. */
static ref build_pair(uint32_t choice, int side, ref model, ref motion, ref shadow) {
    uint32_t row = choice & 15;
    pool_select(side);
    model_ambient(g_character_light[row][(choice >> 4) & 3]);
    ref actor = actor_load(model, 0, 1, side);
    animator_add(actor, motion, 0, 0, 1);
    body_add(actor);
    unsigned kind = g_characters[row].actor;
#ifdef PSYQ_PORT_ONLY
    /* data/overlays-us.tsv, in the order of the two entry tables at
     * 8008d4c0. Different costumes and imports can share one moveset. */
    static const char *const modules[9][2] = {
        {"hs_a", "hs_b"}, {"al_a", "al_b"}, {"ch_a", "ch_b"},
        {"th_a", "th_b"}, {"ho_a", "ho_b"}, {"ls_a", "ls_b"},
        {"bf_a", "bf_b"}, {"le_a", "le_b"}, {"dv_a", "dv_b"},
    };
    if (kind >= 9 || (unsigned)side > 1) {
        bios_exit(1);
        return 0;
    }
    port_overlay_loaded(modules[kind][side]);
#endif
    ref player = fighter_add(actor, g_actor_entry[side][kind][0]);
    struct fighter *f = AT(struct fighter, player);
    f->side = side;
    f->mirrored = side ^ 1;
    f->controller = side;
    f->decide = 0;
    ref twin = actor_load(shadow, 0, 1, side + 2);
    animator_add(twin, 0, actor, 0, 1);
    struct body *body = AT(struct body, body_add(twin));
    AT(struct animator, body->animation)->body = AT(struct part, actor)->index;
    pool_select(3);
    return player;
}

void fighter_build(uint32_t choice, ref unused, int32_t side, ref model, ref motion, ref shadow) {
    (void)unused;
    build_pair(choice, side, model, motion, shadow);
}

void arena_build(ref settings, int32_t number) {
    pool_select(2);
    stage_setup(ADDRESS(g_arenas[number]), 0x800e8000u, 1, 0);
    model_ambient(AT(uint8_t, settings + 316));
    ref stage = actor_load(0x800f9000u, 0, 1, 4);
    ref motion = animator_add(stage, g_stage_motion, 0, 0, 1);
    ref body = body_add(stage);
    part_enable(stage, PART_BODY, 32);
    anim_library(AT(struct animator, motion), g_stage_motion);
    prop_play(stage, motion);
    floor_place(body);
    pool_select(3);
}

static ref add_player(int side, uint32_t choice) {
    ref file = fighter_data(side);
    sound_upload(side + 2, file, choice, 0x19c00);
    ref player = build_pair(choice, side, file + 0x1a000, g_fighter_motion[side], file + 0x30800);
    anim_library(AT(struct animator, component(player, PART_ANIMATION)), g_fighter_motion[side]);
    return player;
}

void match_load(uint32_t left, uint32_t right, int32_t stage) {
#ifndef SPY_REPLAY
    uint32_t choices[3] = {left, right, stage};
    motk_match_begin(choices);
    left = choices[0]; right = choices[1]; stage = choices[2];
#endif
    sound_play(0, 25, 0, 0);
    grid_transition(1, (g_match_mode == 8 && g_difficulty == 1) ? 0x80019fb0u : 0);

    /* Queue the next read while consuming the previous one. sound_upload
     * waits for the previous data and is also the roster file boundary. */
    fighter_read(1, right);
    sound_upload(1, 0x800da000u, stage, 56320);
    joints_reset();
    texture_reset();
    actors_init();
    fighters_reset();
    bodies_init();
    anim_init();
    arena_build(ADDRESS(g_arenas[stage]), stage);
    versus_show();
    fighter_read(0, left);
    ref second = add_player(1, right);
    versus_wait();
    ref first = add_player(0, left);
    AT(struct fighter, first)->rival = second;
    AT(struct fighter, second)->rival = first;
    actors_link();
    ribbons_reset();
    ribbon_make();
    ribbon_make();
    pool_available();
    quads_init(AT(struct bank_cell, g_sheet_address[0])->clut, g_effect_pages[0]);
    effects_init();
    meters_init();
    uint32_t available;
    ref extra = pool_take_rest(&available, 3);
    effects_extend(extra, available);
    for (int i = 0; i < 24; ++i) {
        const struct colour_change *tint = &g_arena_colours[stage][i];
        if (tint->owner == 4) joint_tint(4, tint->joint, tint->rgb);
    }
#ifndef SPY_REPLAY
    motk_match_end();
#endif
}

/* Save the current frame in half the horizontal space. The pause menu
 * and the grid animation both sample the right-hand copy in VRAM. */
void screen_copy(void) {
    struct port_room room = port_room_begin();
    uint16_t *pixels = port_room_for(&room, 8 * 240 * sizeof *pixels);
    struct psyq_rect saved = {640, 0, 128, 240};
    DrawSync(0);
    MoveImage(&saved, 512, 240);
    DrawSync(0);
    struct psyq_rect source = {0, 0, 8, 240}, target = {512, 0, 4, 240};
    for (; source.x < 512; source.x += 8, target.x += 4) {
        StoreImage(&source, pixels);
        DrawSync(0);
        for (int i = 0; i < 4 * 240; ++i) pixels[i] = pixels[2 * i] | 0x8000;
        TransferImage(&target, pixels);
        DrawSync(0);
    }
    port_room_end(&room);
#ifndef SPY_REPLAY
    motk_picture_copy();
#endif
}
