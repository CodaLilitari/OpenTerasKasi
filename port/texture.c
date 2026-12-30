#include "texture.h"
#include "packets.h"
#include "library.h"
#include "sound.h"
#include "port_names.h"

/* The menu can load consecutive textures in one allocation. The toolkit
 * checks byte lengths before we turn image-relative offsets into refs. */
int32_t OpenTIM(ref data) {
    g_next_image = data;
    return 0;
}

struct psyq_tim *ReadTIM(struct psyq_tim *out) {
    ref start = g_next_image;
    if (!start || (start & 0x1fffffffu) > psx_ram_mask) return NULL;
    uint32_t left = psx_ram_mask + 1 - (start & psx_ram_mask);
    uint32_t used = psyq_read_tim(port_ram(start), left, out);
    if (!used) return NULL;
    if (out->clut_rect) {
        out->clut_rect += start;
        out->clut_data += start;
    }
    out->pixel_rect += start;
    out->pixel_data += start;
    g_next_image = used < left ? start + used : 0;
    return out;
}

static void upload(ref pixels, int x, int y, int w, int h) {
    psyq_rect area = {(int16_t)x, (int16_t)y, (int16_t)w, (int16_t)h};
    TransferImage(&area, port_at(pixels));
}

uint32_t LoadTPage(ref pixels, int32_t depth, int32_t blend, int32_t x, int32_t y, int32_t width, int32_t height) {
    upload(pixels, x, y, width >> (depth == 0 ? 2 : depth == 1 ? 1 : 0), height);
    return GetTPage(depth, blend, x, y);
}

uint32_t LoadClut(ref pixels, int32_t x, int32_t y) {
    upload(pixels, x, y, 256, 1);
    return GetClut(x, y);
}

uint32_t LoadClut2(ref pixels, int32_t x, int32_t y) {
    upload(pixels, x, y, 16, 1);
    return GetClut(x, y);
}

static int16_t clut_x(void) { return (g_next_clut & 31) * 16; }
static int16_t clut_y(void) { return (int16_t)(480 + (g_next_clut >> 5)); }

void upload_cluts(ref file) {
    if (!file) return;
    if (g_next_clut > 1024) {
        bios_exit(1);
        return;
    }
    g_first_clut = g_next_clut = g_next_clut / 16 * 16 + 16;
    int count = *AT(int16_t, file);
    ref pixels = file + 4;
    for (int i = 0; i < count; ++i, pixels += 512) {
        LoadClut(pixels, clut_x(), clut_y());
        g_next_clut += 16;
    }
}

void reserve_clut(int16_t xy[2]) {
    xy[0] = clut_x();
    xy[1] = clut_y();
    g_first_clut = g_next_clut++;
}

void reverse_clut(ref file, struct small_clut *clut) {
    if (!file || !clut) return;
    g_first_clut = g_next_clut;
    uint16_t data[16];
    memcpy(data, port_at(file + 4), sizeof data);
    for (int i = 0; i < 16; ++i) clut->palette[i] = data[15 - i];
    clut->x = clut_x();
    clut->y = clut_y();
}

void reserve_page(struct psyq_rect *area) {
    uint32_t page = (uint32_t)g_next_page;
    area->w = area->h = 256;
    g_first_page = (int32_t)page;
    g_next_page = (int32_t)(page + 1);
    area->x = g_page_origins[page & 15][0];
    area->y = g_page_origins[page & 15][1];
}

uint32_t colour_index(int32_t offset) {
    uint32_t slot = (uint32_t)offset + g_first_clut;
    return (480 * 64 + ((slot & 0x1e0) << 1)) | (slot & 31);
}

uint32_t page_coord(int32_t index, int32_t horizontal) {
    switch (g_texture_set) {
    case 0: index = index ? 6 : 4; break;
    case 1: index = index ? 7 : 5; break;
    case 4: index = index ? 3 : 2; break;
    }
    return g_page_origins[index & 15][!horizontal];
}

uint32_t page_number(int32_t index, uint32_t depth, uint32_t blend) {
    return GetTPage(depth, blend, page_coord(index, 1), page_coord(index, 0));
}

void upload_pages(ref file) {
    if (!file) return;
    int count = *AT(int16_t, file), depth = *AT(uint16_t, file + 2) & 1;
    ref pixels = file + 4;
    for (int i = 0; i < count && i < 16; ++i) {
        int height = i && (3u >> (g_texture_set & 31) & 1) ? 128 : 256;
        LoadTPage(pixels, depth, 0, page_coord(i, 1), page_coord(i, 0), 256, height);
        if (g_next_page >= 16) break;
        DrawSync(0);
        pixels += 32768u << depth;
    }
}

static psyq_rect clut_area(uint32_t palette) {
    return (psyq_rect){(palette & 63) * 16, (palette & 0xffff) >> 6, 16, 1};
}

void clut_translucent(uint32_t palette) {
    struct port_room room = port_room_begin();
    uint16_t *colours = port_room_for(&room, 32);
    psyq_rect area = clut_area(palette);
    StoreImage(&area, colours);
    DrawSync(0);
    for (int i = 0; i < 16; ++i)
        if (colours[i]) colours[i] |= 0x8000;
    LoadClut2(ADDRESS(colours), area.x, area.y);
    DrawSync(0);
    port_room_end(&room);
}

void clut_read(uint32_t palette, struct small_clut *out) {
    psyq_rect area = clut_area(palette);
    out->x = area.x;
    out->y = area.y;
    out->handle = palette & 65535;
    StoreImage(&area, out->palette);
    DrawSync(0);
}

void depth_range(int32_t depth, int32_t reset) {
    if (reset) {
        g_depth_min = 65535;
        g_depth_max = g_depth_count = 0;
    } else {
        g_depth_count = (int32_t)((uint32_t)g_depth_count + 1);
        if (depth < g_depth_min) g_depth_min = depth;
        if (depth > g_depth_max) g_depth_max = depth;
    }
}

void text_pulse(void) {
    g_pulse = (int32_t)((uint32_t)g_pulse + g_pulse_step);
    if (g_pulse_step < 0 ? g_pulse < 0 : g_pulse > 128) {
        g_pulse = g_pulse_step < 0 ? 0 : 128;
        g_pulse_step = (int32_t)(0u - g_pulse_step);
    }
    g_text_count = 0;
}

ref frame_begin(void) {
    text_pulse();
    sound_update();
    g_buffer = (g_buffer & 1) ^ 1;
    g_screen = ADDRESS(g_screens[g_buffer]);
    g_overlay = ADDRESS(g_overlays[g_buffer]);
    g_front = ADDRESS(g_fronts[g_buffer]);
    g_order = g_screen + 112;
    g_overlay_order = g_overlay + 112;
    g_front_order = g_front + 112;
    ClearOTagR(g_order, 2048);
    return ClearOTagR(g_front_order, 32);
}
