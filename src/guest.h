/* OpenTerasKasi: the game's memory and functions, as its own native code uses them. */
#ifndef MOTK_GUEST_H
#define MOTK_GUEST_H

#include <stdint.h>
#include <string.h>

#include "psx.h"
#include "runtime.h"

static inline uint8_t guest_u8(uint32_t addr) {
    return psx_ram[addr & psx_ram_mask];
}

static inline void put_u8(uint32_t addr, uint8_t v) {
    psx_ram[addr & psx_ram_mask] = v;
}

static inline uint16_t guest_u16(uint32_t addr) {
    uint16_t v = 0;
    memcpy(&v, psx_ram + (addr & (psx_ram_mask & ~1u)), 2);
    return v;
}

static inline int16_t guest_s16(uint32_t addr) {
    return (int16_t)guest_u16(addr);
}

static inline void put_u16(uint32_t addr, uint16_t v) {
    memcpy(psx_ram + (addr & (psx_ram_mask & ~1u)), &v, 2);
}

static inline uint32_t guest_u32(uint32_t addr) {
    uint32_t v = 0;
    memcpy(&v, psx_ram + (addr & (psx_ram_mask & ~3u)), 4);
    return v;
}

static inline int32_t guest_s32(uint32_t addr) {
    return (int32_t)guest_u32(addr);
}

static inline void put_u32(uint32_t addr, uint32_t v) {
    memcpy(psx_ram + (addr & (psx_ram_mask & ~3u)), &v, 4);
}

/* Call one of the game's functions and come back with every register as it was; returns its v0. */
static inline uint32_t call_guest(psx_cpu *c, uint32_t addr, uint32_t a0, uint32_t a1, uint32_t a2, uint32_t a3,
                                  const uint32_t *stack_args, unsigned n_stack_args) {
    psx_func fn = psx_find_function(addr);
    if (!fn) return 0;
    uint32_t saved_r[32];
    memcpy(saved_r, c->r, sizeof saved_r);
    uint32_t frame = 16u + n_stack_args * 4u;
    frame = (frame + 15u) & ~15u;
    c->r[29] -= frame;
    for (unsigned i = 0; i < n_stack_args; i++)
        put_u32(c->r[29] + 16u + i * 4u, stack_args[i]);
    c->r[4] = a0;
    c->r[5] = a1;
    c->r[6] = a2;
    c->r[7] = a3;
    c->r[31] = 0x80010000u;
    fn(c);
    uint32_t result = c->r[2];
    memcpy(c->r, saved_r, sizeof saved_r);
    return result;
}

#endif
