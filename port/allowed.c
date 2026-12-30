/* The US sound routines pass partially initialised structures. Compare
 * the selectors and the fields they select. See runtime/libspu.c in
 * psyq-recomp. This definition is linked into BOTH comparison programs. */
#include "port.h"
#include "psyq.h"
#include "port_names.h"
#include <string.h>

struct selection { uint32_t bit; uint8_t offset, bytes; };

static uint64_t unrelated(const struct selection *s, const uint8_t *selectors) {
    uint32_t mask;
    memcpy(&mask, selectors, sizeof mask);
    if (!mask) return 0;  /* zero means every field */
    uint64_t skipped = 0;
    for (; s->bit; ++s)
        if (!(s->bit & mask))
            skipped |= ((UINT64_C(1) << s->bytes) - 1) << s->offset;
    return skipped;
}

uint64_t port_ignores(uint32_t function, unsigned argument, const void *what) {
    static const struct selection common[] = {
        {1, 4, 2}, {2, 6, 2}, {4, 8, 2}, {8, 10, 2},
        {0x40, 16, 2}, {0x80, 18, 2}, {0x100, 20, 4}, {0x200, 24, 4},
        {0x400, 28, 2}, {0x800, 30, 2}, {0x1000, 32, 4}, {0x2000, 36, 4}, {0}
    };
    static const struct selection voice[] = {
        {1, 8, 2}, {2, 10, 2}, {4, 12, 2}, {8, 14, 2},
        {0x10, 20, 2}, {0x20, 22, 2}, {0x40, 24, 2}, {0x80, 28, 4},
        {0x10000, 32, 4}, {0x100, 36, 4}, {0x200, 40, 4}, {0x400, 44, 4},
        {0x800, 48, 2}, {0x1000, 50, 2}, {0x2000, 52, 2}, {0x4000, 54, 2},
        {0x8000, 56, 2}, {0x20000, 58, 2}, {0x40000, 60, 2}, {0}
    };
    if (argument || !what) return 0;
    if (function == FUNCTION(SpuSetCommonAttr)) return unrelated(common, what);
    if (function == FUNCTION(SpuSetVoiceAttr) || function == FUNCTION(SpuSetKeyOnWithAttr))
        return unrelated(voice, (const uint8_t *)what + 4);
    return 0;
}

/* Compare every transferred pixel even if the temporary rectangle and
 * palette moved between the guest stack and native code. */
uint32_t port_looks_at(uint32_t function, unsigned argument, uint32_t first, uint32_t bytes) {
    if (function == FUNCTION(TransferImage) && argument == 1 && first) {
        const struct psyq_rect *area = port_at(first);
        if (area->w > 0 && area->h > 0 && area->w <= 1024 && area->h <= 512)
            return 2u * area->w * area->h;
    }
    return bytes;
}
