"""The comparison sees selected SPU values even in otherwise noisy stack records."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_headless  # noqa: E402


NAMES = """
#define FUNCTION_InitGeom 0x80072d34u
#define FUNCTION_card_init 0x80075d54u
#define FUNCTION_InitPAD 0x8006c9f4u
#define FUNCTION_PadInit 0x8006cb24u
#define FUNCTION_star_field 0x80017f98u
#define FUNCTION_movie_unpack 0x80010034u
#define FUNCTION_StoreImage 0x8006ecb8u
#define FUNCTION_TransferImage 0x8006ec54u
#define FUNCTION_SpuSetCommonAttr 0x80067208u
#define FUNCTION_SpuSetVoiceAttr 0x8006759cu
#define FUNCTION_SpuSetKeyOnWithAttr 0x80066fb0u
"""
CHECK = r"""
#include <assert.h>
#include "library.h"
#include "port_names.h"

uint8_t psx_ram[PSX_RAM_MAX_SIZE], psx_scratchpad[PSX_SCRATCH_SIZE];
uint32_t psx_ram_mask = PSX_RAM_MAX_SIZE - 1;
static uint32_t entered;
int port_visited(uint32_t pc) { return pc == entered; }
static void require_field(uint64_t ignored, int offset, int bytes, int compared) {
    for (int i = offset; i < offset + bytes; ++i)
        assert(((ignored >> i) & 1u) == !compared);
}

int main(void) {
    struct psyq_rect *area = port_at(0x80300000u);
    *area = (struct psyq_rect){0, 0, 128, 256};
    assert(port_looks_at(FUNCTION(TransferImage), 1, ADDRESS(area), 2) == 65536);
    assert(port_looks_at(FUNCTION(TransferImage), 0, ADDRESS(area), 8) == 8);
    assert(port_looks_at(FUNCTION(StoreImage), 1, ADDRESS(area), 2) == 65536);
    assert(port_looks_at(FUNCTION(StoreImage), 0, ADDRESS(area), 8) == 8);
    assert(!port_is_stack(0x1f80000c));
    entered = FUNCTION(star_field);
    assert(!port_is_stack(0x1f800008));
    assert(port_is_stack(0x1f80000c));
    assert(port_is_stack(0x1f80001c));
    assert(!port_is_stack(0x1f800020));
    assert(!port_is_stack(0x800a5f9c));
    entered = FUNCTION(InitGeom);
    assert(port_is_stack(0x800a5f9c));
    assert(port_is_stack(0x800ab6d0));
    assert(!port_is_stack(0x800ab6d4));
    assert(!port_is_stack(0x1f80000c));
    assert(!port_is_stack(0x800ab6c0));
    assert(!port_may_differ(0x800ab6e4));
    entered = FUNCTION(InitPAD);
    assert(port_is_stack(0x800ab6c0));
    entered = FUNCTION(PadInit);
    assert(port_is_stack(0x800ab6c0));
    assert(!port_is_stack(0x800ab6e0));
    entered = FUNCTION(card_init);
    assert(!port_is_stack(0x800ab6c0));
    assert(port_is_stack(0x800ab6e0));
    assert(port_may_differ(0x800ab6e4));
    assert(port_may_differ(0x80075f20));
    assert(port_may_differ(0x80075f2b));
    assert(!port_may_differ(0x80075f2c));
    /* What the original leaves behind a movie's frame, the library's tables, and the ring of sectors */
    const uint32_t left[] = {0x80010378u, 0x80010390u, 0x800ac250u, 0x800bed54u, 0x800c3190u, 0x800c4bacu};
    for (unsigned i = 0; i < sizeof left / sizeof *left; ++i) {
        entered = 0;
        assert(!port_may_differ(left[i]));
        entered = FUNCTION(movie_unpack);
        assert(port_may_differ(left[i]));
    }
    assert(!port_may_differ(0x80010394u) && !port_may_differ(0x80010374u));
    assert(port_never_changes(0x800d1800u) && port_never_changes(0x800ea7fcu) && !port_never_changes(0x800ea800u));
    entered = 0;
    assert(!port_never_changes(0x800d1800u));
    assert(port_never_changes(0x80092508u) && port_never_changes(0x800a4504u));
    assert(!port_never_changes(0x80092504u) && !port_never_changes(0x800a4508u));
    area->w = -1;
    assert(port_looks_at(FUNCTION(TransferImage), 1, ADDRESS(area), 2) == 2);
    struct spu_common common = {.fields = 3};
    struct spu_voice volume = {.fields = 3}, sample = {.fields = 0x9c};
    uint64_t master = port_ignores(FUNCTION(SpuSetCommonAttr), 0, &common);
    uint64_t m = port_ignores(FUNCTION(SpuSetVoiceAttr), 0, &volume);
    uint64_t s = port_ignores(FUNCTION(SpuSetKeyOnWithAttr), 0, &sample);
    require_field(master, 0, 8, 1);    /* selector and master left/right */
    require_field(master, 8, 4, 0);
    require_field(master, 16, 24, 0);
    require_field(m, 0, 12, 1);        /* voice set, selector and voice left/right */
    require_field(m, 12, 4, 0);
    require_field(m, 20, 2, 0);
    require_field(s, 0, 8, 1);
    require_field(s, 8, 4, 0);
    require_field(s, 12, 4, 1);
    require_field(s, 20, 2, 1);        /* pitch */
    require_field(s, 22, 4, 0);
    require_field(s, 28, 4, 1);        /* sample address */
    common.fields = 0x80;
    require_field(port_ignores(FUNCTION(SpuSetCommonAttr), 0, &common), 18, 2, 1);
    sample.fields = 0;
    assert(!port_ignores(FUNCTION(SpuSetVoiceAttr), 0, &sample));
    assert(!port_ignores(FUNCTION(SpuSetVoiceAttr), 1, &volume));
    assert(!port_ignores(0x80052788, 0, &volume));
    return 0;
}
"""


class AudioSelectors(unittest.TestCase):
    def test_only_the_selected_fields_contribute(self):
        cc = build_headless.find_cc()
        if not cc:
            self.skipTest("no C11 compiler")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exe = root / ("fields.exe" if sys.platform == "win32" else "fields")
            (root / "port_names.h").write_text(NAMES)
            (root / "check.c").write_text(CHECK)
            subprocess.run([cc, "-std=c11", "-DSPY_REPLAY", "-Wall", "-Wextra", "-Werror", "-I", str(root),
                            "-I", str(build_headless.toolkit() / "runtime"), "-I", str(ROOT / "port"),
                            str(ROOT / "port" / "allowed.c"), str(root / "check.c"), "-o", str(exe)],
                           check=True, timeout=60)
            subprocess.run([str(exe)], check=True, timeout=10)
