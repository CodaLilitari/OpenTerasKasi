#include "stage.h"
#include "library.h"
#include "archive.h"
#include "storage.h"
#include "scene.h"
#include "light.h"
#include "port_names.h"

void scene_sky(void) {
    frame_clear(g_sky_red, g_sky_green, g_sky_blue);
    if (!g_sky_count) {
        sky_strip(ADDRESS_g_sky_layers);
        sky_fade(ADDRESS_g_sky_layers);
    } else sky_rotate(ADDRESS_g_sky_layers, AT(struct camera, g_camera)->eye);
}

void sky_rotate(ref layer, const int32_t eye[2]) {
    const struct sky_layer *s = AT(struct sky_layer, layer);
    int width = s->width, height = s->height;
    if (!width || width > 4096) return;
    int x = ((uint32_t)(eye[1] / (4096 / width)) << (s->scroll & 31)) & (width - 1);
    int dip = ((eye[0] + 32) >> 1) & 255;
    int y = height - (dip < 128 ? 256 - dip : 256);
    int over = x + 512 - width;
    int span = over > 0 ? width - 1 - x : 512;
    int mode = (s->mode & 14) + 2;
    panorama_page(s->page);
    sky_strip(layer);
    psyq_rect view = { x, y, span, height - y };
    panorama(layer + 12, &view, 16, mode, 0, ADDRESS_g_sky_tiles);
    if (over > 0) {
        view.x = 0;
        view.w = over;
        panorama(layer + 12, &view, 16, mode, (uint16_t)(span + 1), ADDRESS_g_sky_tiles);
    }
}

void sky_strip(ref layer) { strip_draw(layer + 12); }
void sky_fade(ref layer) { (void)layer; fade_draw(); }

static void read_tiles(ref layer, ref data, int repeat) {
    const uint16_t *src = AT(uint16_t, data);
    struct sky_layer *s = AT(struct sky_layer, layer);
    unsigned width = src[1] & 255, height = src[1] >> 8;
    if (width * height > sizeof(g_sky_tiles) / sizeof(g_sky_tiles[0])) {
        bios_exit(1);
        return;
    }
    s->mode = src[0];
    s->width = repeat ? 640 : width * 16;
    s->height = height * 16;
    if (!repeat) s->page = page_number((src[2] >> 8) & 3, s->mode & 1, 0);
    for (unsigned n = 0; n < width * height; ++n) {
        uint16_t info = src[n + 2];
        struct tile_info *tile = &g_sky_tiles[n];
        tile->palette = colour_index((info >> 10) & 15);
        tile->page = page_number((info >> 8) & 3, s->mode & 1, 0);
        tile->flags = info >> 14;
        tile->u = (info & 15) << 4;
        tile->v = info & 240;
        tile->size = 16;
        if (!repeat) {
            tile->layer = (tile->u >> 5) * (tile->v >> 6);
            if (!(info & 0x3ff)) tile->u = tile->v = 255;
        }
    }
    panorama_init(layer + 12, ADDRESS_g_sky_tiles, repeat ? 32 : width, height);
}

void sky_read(ref layer, ref data) { read_tiles(layer, data, 0); }
void sky_repeat(ref layer, ref data) { read_tiles(layer, data, 1); }

void sky_gradient(ref settings, ref layer) {
    const uint8_t *p = AT(uint8_t, settings);
    uint32_t flags = *AT(uint32_t, settings + 0x194);
    frame_clear(p[0x134], p[0x135], p[0x136]);
    ref strip = layer + 12;
    panorama_strip(strip);
    if (flags & 8) {
        strip_bounds(strip, *AT(int16_t, settings + 272), *AT(int16_t, settings + 274));
        strip_colour(strip, settings + 276, settings + 280, settings + 284, settings + 288);
    } else strip_bounds(strip, 1, 1);
    fade_init();
    if (flags & 16) {
        fade_bounds(strip, 0, 240);
        fade_colour(settings + 292, settings + 296, settings + 300, settings + 304);
    } else fade_bounds(strip, 1, 1);
}

void stage_setup(ref settings, ref file, int32_t loaded, int32_t wait) {
    const uint8_t *p = AT(uint8_t, settings);
    uint32_t flags = *AT(uint32_t, settings + 0x194);
    g_stage_settings = settings;
    g_texture_set = 5;
    if (!(flags & 64)) g_sky_count = 0;
    else {
        int32_t bytes = 0;
        ref data = loaded ? file : archive_read(AT(char, file), 0, &bytes, wait);
        if (!data || (uint32_t)g_sky_count >= 3) { bios_exit(1); return; }
        const uint32_t *offsets = AT(uint32_t, data);
        upload_cluts(data + offsets[0]);
        upload_pages(data + offsets[1]);
        if (g_sky_count) sky_repeat(ADDRESS(&g_sky_layers[g_sky_count]), data + offsets[2]);
        else sky_read(ADDRESS_g_sky_layers, data + offsets[2]);
    }
    sky_gradient(settings, ADDRESS(&g_sky_layers[g_sky_count]));
    panorama_colour(p[0x140], p[0x141], p[0x142]);
    g_sky_red = p[0x134];
    g_sky_green = p[0x135];
    g_sky_blue = p[0x136];
    light_setup(settings);
    if (flags & 64) ++g_sky_count;
    g_sky_layers[0].scroll = !(flags & 256);
    pool_available();
}
