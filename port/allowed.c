/* The US sound routines pass partially initialised structures. Compare
 * the selectors and the fields they select. See runtime/libspu.c in
 * psyq-recomp. This definition is linked into BOTH comparison programs. */
#include "port.h"
#include "psyq.h"
#include "display.h"
#include "geometry.h"
#include "library.h"
#include "movie.h"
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

/* Both directions use a 16-bit rectangle. The screen-copy loop reads
 * 8 x 240 words into a local buffer and writes back 4 x 240 words. */
uint32_t port_looks_at(uint32_t function, unsigned argument, uint32_t first, uint32_t bytes) {
    if ((function == FUNCTION(TransferImage) || function == FUNCTION(StoreImage)) && argument == 1 && first) {
        const struct psyq_rect *area = port_at(first);
        if (area->w > 0 && area->h > 0 && area->w <= 1024 && area->h <= 512)
            return 2u * area->w * area->h;
    }
    return bytes;
}

#ifdef SPY_REPLAY
int port_never_changes(uint32_t address) {
    /* The library's tables of the codes in a movie. psyq-recomp has its own. */
    if (address >= 0x80092508 && address < 0x800a4508) return 1;
    /* A frame in the ring of 50 sectors. Other bits are not a frame. */
    return address >= 0x800d1800 && address < 0x800d1800 + 50 * 2048 && port_visited(FUNCTION(movie_unpack));
}

int port_may_differ(uint32_t address) {
    /* Only the original moves a handler into the firmware. The host BIOS
     * already owns that handler. Its cursor and three vacated words are
     * not card data. Keep the event buffers and every BIOS call checked. */
    if (address == 0x800ab6e4 || (address >= 0x80075f20 && address < 0x80075f2c))
        return port_visited(FUNCTION(card_init));
    /* The original can unpack a movie's frame in parts, though the game never
     * asks for that. For the next part it writes down the version, its place
     * and the last three levels. Each frame starts by setting them again. */
    if ((address >= 0x80010378 && address < 0x80010394) || address == 0x800ac250 || address == 0x800bed54 ||
        address == 0x800c3190 || address == 0x800c4bac)
        return port_visited(FUNCTION(movie_unpack));
    return 0;
}

int port_is_stack(uint32_t address) {
    /* InitGeom leaves two return addresses in static save slots: the
     * incoming ra and a return into InitGeom. The C library keeps these
     * on the host stack. Do not exclude the adjoining matrix state. */
    if (address == 0x800a5f9c || address == 0x800ab6d0) return port_visited(FUNCTION(InitGeom));
    if (address == 0x800ab6c0) return port_visited(FUNCTION(PadInit)) || port_visited(FUNCTION(InitPAD));
    if (address == 0x800ab6e0) return port_visited(FUNCTION(card_init));
    /* The star renderer uses scratchpad space for s0, ra, s1, s2, s3. Only
     * count these as saved registers when this replay entered that routine.
     * Its three input words and the rest of the scratchpad still compare. */
    return address >= 0x1f80000c && address < 0x1f800020 && port_visited(FUNCTION(star_field));
}
#endif
