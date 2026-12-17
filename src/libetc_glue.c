/* OpenTerasKasi: clean-room native libetc / interrupt-DMA callback glue.
 *
 * Replaces VSync (0x8006cbe4) and the four DPCR/DICR-touching callback setup routines
 * (startIntr 0x8006cf70, StopCallback 0x8006d388, RestartCallback 0x8006d434, and
 * startIntrDMA 0x8006d660) using psyq-recomp's runtime/libetc.c and runtime/libcd.c
 * helpers, which skip GPUSTAT when `gpu` is disabled and DPCR/DICR when `dma` is disabled.
 * All addresses are verified directly from SLUS_005.62 (intr.c v1.73).
 */
#include "runtime.h"

void motk_libetc_vsync(psx_cpu *c) {
    static const psx_libetc_vsync_layout layout = {
        0x800A55F4u,    /* vblank counter (0x800a0000 + 22004) */
        0x800A4534u,    /* last_counter   (0x800a0000 + 17716) */
        0x800A4530u,    /* last_timer     (0x800a0000 + 17712) */
        0x800A4528u,    /* gpustat_ptr    (0x800a0000 + 17704) */
        0x800A452Cu,    /* timer_ptr      (0x800a0000 + 17708) */
    };
    psx_libetc_vsync(c, 0x8006CBE4u, &layout);
}

void motk_libetc_block_init(psx_cpu *c) {
    static const psx_libetc_blockinit_layout layout = {
        0x800A4538u,    /* callback block (0x800a0000 + 17720) */
        0x800A55C4u,    /* ptr_a: I_STAT  (0x800a0000 + 21956) */
        0x800A55C8u,    /* ptr_b: I_MASK  (0x800a0000 + 21960) */
        0x800A55CCu,    /* ptr_c: DPCR    (0x800a0000 + 21964) */
        0x8006D4BCu,    /* clear_fn */
        0x041Au,        /* clear_count */
        0x8006CFD0u,    /* ret1 */
        0x800748DCu,    /* ser_fn (SaveState) */
        0x8006CFD8u,    /* ret2 */
        0x8006CFD8u,    /* next */
    };
    psx_libetc_block_init(c, 0x8006CF70u, &layout);
}

void motk_libetc_block_close(psx_cpu *c) {
    static const psx_libetc_blockclose_layout layout = {
        0x800A4538u,    /* callback block */
        0x800A55C4u,    /* word_low:  I_STAT */
        0x800A55C8u,    /* word_mid:  I_MASK */
        0x800A55CCu,    /* word_high: DPCR */
        0x8006C764u,    /* stub_a (EnterCriticalSection) */
        0x8006D3B4u,    /* ret_a */
        0x8006D518u,    /* stub_b */
        0x8006D418u,    /* ret_b */
    };
    psx_libetc_block_close(c, 0x8006D388u, &layout);
}

void motk_libetc_block_open(psx_cpu *c) {
    static const psx_libetc_blockopen_layout layout = {
        0x800A4538u,    /* callback block */
        0x8006D528u,    /* ser_fn */
        0x8006D460u,    /* ret1 */
        0x800A55C8u,    /* ptr_b: I_MASK */
        0x800A55CCu,    /* ptr_c: DPCR */
        0x8006C774u,    /* sync_fn (ExitCriticalSection) */
        0x8006D49Cu,    /* ret2 */
    };
    psx_libetc_block_open(c, 0x8006D434u, &layout);
}

void motk_libetc_dma_install(psx_cpu *c) {
    static const psx_libcd_install_layout layout = {
        0x8006D8DCu,    /* clear_fn */
        0x800A5600u,    /* clear_addr (0x800a0000 + 22016) */
        8u,             /* clear_count */
        0x8006D678u,    /* ret1 */
        0x800A55FCu,    /* ptr_word: DICR (0x800a0000 + 22012) */
        0x8006CE08u,    /* reg_fn (InterruptCallback) */
        3u,             /* IRQ_DMA */
        0x8006D6B0u,    /* handler (0x80070000 - 10576) */
        0x8006D698u,    /* ret2 */
        0x8006D834u,    /* answer  (0x80070000 - 10188) */
    };
    psx_libcd_install_handler(c, 0x8006D660u, &layout);
}
