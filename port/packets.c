/* US library calls. The game selects NTSC on this disc. */
#include "packets.h"

int32_t GetGraphType(void) { return 0; }

/* NTSC console, standard 1024x512 VRAM. Preserve the page coordinates and depth. */
uint32_t page_blend(uint32_t page, uint32_t blend) {
    return (page & 0x99f) | ((blend & 3) << 5);
}

psyq_draw_env *SetDefDrawEnv(psyq_draw_env *env, int32_t x, int32_t y, int32_t w, int32_t h) {
    psyq_set_def_draw_env(env, x, y, w, h, 0);
    return env;
}

psyq_disp_env *SetDefDispEnv(psyq_disp_env *env, int32_t x, int32_t y, int32_t w, int32_t h) {
    psyq_set_def_disp_env(env, x, y, w, h);
    return env;
}

uint32_t GetTPage(int32_t depth, int32_t blend, int32_t x, int32_t y) { return psyq_get_tpage(depth, blend, x, y); }
uint32_t GetClut(int32_t x, int32_t y) { return psyq_get_clut(x, y); }

void AddPrim(uint32_t *head, ref packet_address) {
    uint32_t *packet = port_at(packet_address);
    uint32_t link = *head & 0x00ffffff;
    *packet = (*packet & 0xff000000) | link;
    *head = (*head & 0xff000000) | (packet_address & 0x00ffffff);
}

void SetSemiTrans(uint8_t packet[8], int32_t on) { psyq_set_semi_trans(packet, on); }
void SetShadeTex(uint8_t packet[8], int32_t raw) { psyq_set_shade_tex(packet, raw); }
void SetPolyF3(uint8_t packet[20]) { psyq_set_poly_f3(packet); }
void SetPolyFT3(uint8_t packet[32]) { psyq_set_poly_ft3(packet); }
void SetPolyG3(uint8_t packet[28]) { psyq_set_poly_g3(packet); }
void SetPolyGT3(uint8_t packet[40]) { psyq_set_poly_gt3(packet); }
void SetPolyF4(uint8_t packet[24]) { psyq_set_poly_f4(packet); }
void SetPolyFT4(uint8_t packet[40]) { psyq_set_poly_ft4(packet); }
void SetPolyG4(uint8_t packet[36]) { psyq_set_poly_g4(packet); }
void SetPolyGT4(uint8_t packet[52]) { psyq_set_poly_gt4(packet); }
void SetSprt16(uint8_t packet[16]) { psyq_set_sprt16(packet); }
void SetTile(uint8_t packet[16]) { psyq_set_tile(packet); }
void SetLineF2(uint8_t packet[16]) { psyq_set_line_f2(packet); }
void SetLineG4(uint8_t packet[40]) { psyq_set_line_g4(packet); }
void SetTexWindow(uint32_t packet[3], const psyq_rect *window) { psyq_set_tex_window(packet, window); }
void SetDrawMode(uint32_t packet[3], int32_t shown, int32_t dither, uint32_t page, const psyq_rect *window) {
    psyq_set_draw_mode(packet, shown, dither, page, window);
}
