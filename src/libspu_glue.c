/* OpenTerasKasi: clean-room direct libspu boundary glue.
 *
 * Routes all 13 game-called libspu entries in SLUS_005.62 directly to psyq-recomp's
 * runtime/libspu.c over spu.c's host synthesizer, bypassing SPU MMIO (1F801C00..1F801FFF),
 * DMA4 (SPU), and SPU_DELAY completely so `--disable-device spu` holds while preserving
 * full 44.1 kHz voice + XA + Red Book CD-DA audio mixing.
 */
#include "runtime.h"
#include "devices.h"

static uint32_t motk_spu_key_mask;

void motk_spu_init(psx_cpu *c) {
    motk_spu_key_mask = 0u;
    psx_libspu_init(c, 0x80065BC4u, 0x8006CDD8u);
}

void motk_spu_quit(psx_cpu *c) {
    motk_spu_key_mask = 0u;
    c->r[2] = 0u;
}

void motk_spu_set_reverb(psx_cpu *c)         { psx_libspu_set_reverb(c, 0x800669A4u); }
void motk_spu_set_reverb_voice(psx_cpu *c)   { psx_libspu_set_reverb_voice(c, 0x80066B80u); }

void motk_spu_set_key(psx_cpu *c) {
    uint32_t on_off = c->r[4], bits = c->r[5] & 0x00FFFFFFu;
    if (on_off == 1u) motk_spu_key_mask |= bits;
    else if (on_off == 0u) motk_spu_key_mask &= ~bits;
    psx_libspu_set_key(c, 0x80066DACu);
}

void motk_spu_set_key_on_with_attr(psx_cpu *c) {
    uint32_t bits = 0u;
    psx_guest_read(c->r[4], &bits, 4u);
    motk_spu_key_mask |= (bits & 0x00FFFFFFu);
    psx_libspu_set_key_on_with_attr(c, 0x80066FB0u);
}

void motk_spu_get_key_status(psx_cpu *c) {
    uint32_t mask = c->r[4];
    int v = -1;
    for (int i = 0; i < 24; i++) {
        if (mask & (1u << i)) { v = i; break; }
    }
    if (v < 0) { c->r[2] = 0xFFFFFFFFu; return; }
    uint16_t envx = psx_spu_direct_read_reg((uint32_t)v * 16u + 12u);
    int keyed = (int)((motk_spu_key_mask >> v) & 1u);
    if (keyed) c->r[2] = envx ? 1u : 3u;   /* SPU_ON : SPU_ON_ENV_OFF */
    else       c->r[2] = envx ? 2u : 0u;   /* SPU_OFF_ENV_ON : SPU_OFF */
}

void motk_spu_write(psx_cpu *c)                 { psx_libspu_write(c, 0x80067078u); }
void motk_spu_set_transfer_start_addr(psx_cpu *c) { psx_libspu_set_transfer_start_addr(c, 0x800670D8u); }
void motk_spu_set_transfer_mode(psx_cpu *c)     { psx_libspu_set_transfer_mode(c, 0x8006712Cu); }
void motk_spu_is_transfer_completed(psx_cpu *c) { psx_libspu_is_transfer_completed(c, 0x80067160u); }
void motk_spu_set_common_attr(psx_cpu *c)       { psx_libspu_set_common_attr(c, 0x80067208u); }
void motk_spu_set_voice_attr(psx_cpu *c)        { psx_libspu_set_voice_attr(c, 0x8006759Cu); }
