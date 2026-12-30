/* Sprites, attached effects and colour cycling. The pending changes on
 * a sprite get copied to the other packet on the next display frame. */
#ifndef OTK_EFFECT_LISTS_H
#define OTK_EFFECT_LISTS_H
#include "scene.h"
#include "stage.h"

struct cycle {
    int16_t start, stop;
    int32_t pad, phase, speed;
    uint32_t mode;
};
struct cycling_clut {
    ref next, palette;
    struct cycle channel[4];
    uint32_t active;
};

DATA(80083e2c, struct quad g_quad_pool[40])
DATA(800855ec, struct effect g_effect_pool[48])
DATA(800ab14c, int32_t g_particle_visible)
DATA(800ab17c, int32_t g_mapping_count)
DATA(800ab180, struct psyq_rect g_cycle_area)
DATA(80089a54, struct cycling_clut g_impact_palette)

/* 800381bc */ void quad_translate(ref face, int32_t x, int32_t y, int32_t z);
/* 80038364 */ void quad_next_clut(ref face, uint32_t clut);
/* 800383c0 */ void quad_next_page(ref face, uint32_t page);
/* 8003841c */ void quad_section(ref face, int32_t u, int32_t v, int32_t w, int32_t h);
/* 80038598 */ void effect_rgb(ref effect, uint32_t red, uint32_t green, uint32_t blue);
/* 800385b8 */ void quad_sync(ref face);
/* 800387e8 */ void quad_init(ref face, uint32_t clut, uint32_t page);
/* 80038920 */ void quads_init(uint32_t clut, uint32_t page);
/* 800389c8 */ void effects_init(void);
/* 80038a48 */ void effects_extend(ref data, uint32_t bytes);
GONE(80038cc0, "Read-only pairwise effect overlap scan with no observable result or callers")
/* 8003bc1c */ void cycles_clear(ref rows, int32_t count);
/* 8003bc7c */ void mapping_clear(void);
/* 8003bc88 */ void mapping_add(uint32_t a, uint32_t b);
/* 8003bd74 */ void reverse_colours(uint16_t colours[16]);
/* 8003bde4 */ void cycle_colours(ref row);
DATA(800ab160, int16_t g_orbit_origin[4])
DATA(800ab168, ref g_ground_marks[2])
/* 80038f74 */ void spinning_light(ref item);
/* 80038ff0 */ void focus_plane(ref item);
/* 800390fc */ void shrinking_mark(ref item);
/* 8003922c */ void orbit_mark(ref item);
/* 8003a244 */ ref panel_create(uint32_t page, int32_t x, int32_t y);
/* 8003a53c */ int32_t ground_tick(ref item);
/* 8003a60c */ void ground_mark(int32_t side, int32_t width); // side: 0 to 1
/* 8003a68c */ void ground_remove(int32_t side); // side: 0 to 1
/* 8003ab58 */ void expanding_mark(ref item);
/* 8003ad04 */ void flicker_mark(ref item);
/* 8003ad58 */ void launch_mark(ref item, int32_t speed, int32_t turn);
/* 8003b050 */ void falling_mark(ref item);
/* 8003b120 */ void rolling_mark(ref item);
/* 8003b398 */ void mark_animation(ref item, int32_t type, int32_t start, int32_t end, int32_t rate); // type: 0 to 45
#endif
