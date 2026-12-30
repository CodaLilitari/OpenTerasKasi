#include "stage.h"
#include "archive.h"
#include "storage.h"
#include "library.h"
#include "scene.h"
#include "light.h"
#include "animation.h"
#include "fighter.h"
#include "body.h"
#include "reactions.h"
#include "port_names.h"
#include <string.h>

_Static_assert(sizeof(struct object) == 108, "actor stride");
_Static_assert(sizeof(struct sky_layer) == 36, "backdrop layer stride");
_Static_assert(offsetof(struct view_pose, transform) == 32, "view transform");

void actors_init(void) {
    memset(g_actors, 0, sizeof(g_actors));
    for (int n = 0; n < 31; ++n) g_actors[n].part.index = -1;
}

ref actor_reserve(int32_t slot) {
    if (slot < 0) {
        for (slot = 0; slot < 31 && g_actors[slot].part.index != -1; ++slot) {}
    }
    if (slot >= 31 || g_actors[slot].part.index != -1) {
        bios_exit(1);
        return 0;
    }
    g_actors[slot].part.index = slot;
    return ADDRESS(&g_actors[slot]);
}

ref player_reserve(int32_t slot) {
    if ((uint32_t)slot >= 2 || g_fighters[slot].part.index != -1) {
        for (slot = 0; slot < 2; ++slot)
            if (g_fighters[slot].part.index == -1) break;
    }
    if (slot == 2) {
        bios_exit(1);
        return 0;
    }
    g_fighters[slot].part.index = slot;
    return ADDRESS(&g_fighters[slot]);
}

ref actor_read(ref data, int32_t slot) {
    reader_start(data, 0x8a13d);
    ref actor = actor_reserve(slot);
    if (!actor) return 0;
    struct object *a = AT(struct object, actor);
    attach(actor, model_read(data, g_ambient), PART_MODEL);
    AT(struct part, a->model)->index = a->part.index;
    a->terrain = allocate(1, sizeof(struct packet_tree));
    model_prepare(a->terrain, AT(struct model_tree, a->model)->root);
    attach(actor, actor, PART_OBJECT);
    return actor;
}

ref actor_load(ref file, ref buffer, int32_t loaded, int32_t slot) {
    g_texture_set = slot;
    ref result = 0;
    if (file) {
        int32_t bytes = 0;
        ref data = loaded ? file : archive_read(AT(char, file), buffer, &bytes, slot);
        if (!data) { bios_exit(1); return 0; }
        const uint32_t *offsets = AT(uint32_t, data);
        if (offsets[0]) upload_cluts(data + offsets[0]);
        if (offsets[1]) upload_pages(data + offsets[1]);
        if (!offsets[2]) { bios_exit(1); return 0; }
        result = actor_read(data + offsets[2], slot);
    }
    pool_available();
    return result;
}

void faces_reset(void) { memset(g_face_totals, 0, sizeof(g_face_totals)); }

void actors_link(void) {
    for (int n = 0; n < 31; ++n) {
        struct object *a = &g_actors[n];
        if (a->part.index != -1) model_link(AT(struct model_tree, a->model)->root, a->terrain, n);
    }
    faces_reset();
}

void scene_reset(void) {
    g_round_state = 0;
    for (int n = 0; n < 31; ++n) actor_state(n, 0);
    memset(port_ram(0x80076108), 0, 244);
    camera_home(0, g_default_eyes[0], g_default_focus);
    for (int n = 1; n < 9; ++n) {
        camera_select(n, 768);
        camera_home(n, g_default_eyes[1], g_default_focus);
    }
    camera_select(2, 769);
    camera_select(0, 769);
    camera_select(1, 769);
    camera_select(4, 769);
    g_actor_list = ADDRESS_g_actors;
    g_sky_count = 0;
    DrawSync(0);
}

void scene_transform(struct view_pose *view) {
    psyq_vector point;
    RotMatrix(view->turn, &view->transform);
    ApplyMatrix(&view->transform, view->offset, &point);
    TransMatrix(&view->transform, &point);
    SetRotMatrix(&view->transform);
    SetTransMatrix(&view->transform);
}

void world_point(const psyq_vector *point, psyq_vector *out) {
    PushMatrix();
    psyq_vector p = { point->x - g_view_matrix.t[0], point->y - g_view_matrix.t[1],
                      point->z - g_view_matrix.t[2], 0 };
    psyq_matrix inverse;
    TransposeMatrix(&g_view_matrix, &inverse);
    ScaleMatrix(&inverse, &g_screen_scale);
    ApplyMatrixLV(&inverse, &p, out);
    PopMatrix();
}

void screen_point(const psyq_vector *point, psyq_vector *out) {
    PushMatrix();
    ApplyMatrixLV(&g_view_matrix, point, out);
    out->x += g_view_matrix.t[0];
    out->y += g_view_matrix.t[1];
    out->z += g_view_matrix.t[2];
    PopMatrix();
}

void scene_frame(void) {
    anim_step_all();
    bodies_tick();
    camera_transform(g_camera, (int16_t *)&g_scene_view);
    scene_transform(&g_scene_view);
    frame_begin();
    actor_state(4, g_flash_ticks || g_impact_delay);
    model_frame();
    players_tick();
    effects_tick();
    if (g_draw_hud) quads_tick();
    if (g_impact_delay) {
        frame_clear(0, 0, 0);
        hit_screen();
    } else {
        if (g_draw_hud) fight_text();
        if (g_draw_sky) {
            if (!g_flash_ticks) scene_sky();
            else frame_clear(g_flash_colour[0], g_flash_colour[1], g_flash_colour[2]);
        }
    }
    if (g_draw_hud && !match_has(2048)) fight_meters();
    flush_effects();
    frame_end();
    g_round_state = 1;
    if (--g_flash_ticks < 0) g_flash_ticks = 0;
}
