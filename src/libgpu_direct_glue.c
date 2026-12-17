/* OpenTerasKasi: clean-room direct libgpu boundary glue.
 *
 * Routes all 14 hardware-touching libgpu entries in SLUS_005.62 (sys.c v1.126) directly
 * to psyq-recomp's runtime/libgpu_direct.c, bypassing GPU MMIO (1F801810..1F801817),
 * DMA2 (GPU), and DMA6 (OTC) completely so `--disable-device gpu` holds across every run.
 */
#include "runtime.h"

void motk_gpu_reset_graph(psx_cpu *c)   { psx_libgpu_direct_reset_graph(c, 0x8006E4F0u, 0x8006CDD8u); }
void motk_gpu_set_debug(psx_cpu *c)     { psx_libgpu_direct_set_debug(c, 0x8006E760u); }
void motk_gpu_draw_sync_cb(psx_cpu *c)  { psx_libgpu_direct_draw_sync_cb(c, 0x8006E898u); }
void motk_gpu_set_disp_mask(psx_cpu *c) { psx_libgpu_direct_set_disp_mask(c, 0x8006E8F4u); }
void motk_gpu_draw_sync(psx_cpu *c)     { psx_libgpu_direct_draw_sync(c, 0x8006E990u); }
void motk_gpu_clear_image(psx_cpu *c)   { psx_libgpu_direct_clear_image(c, 0x8006EB24u); }
void motk_gpu_load_image(psx_cpu *c)    { psx_libgpu_direct_load_image(c, 0x8006EC54u); }
void motk_gpu_store_image(psx_cpu *c)   { psx_libgpu_direct_store_image(c, 0x8006ECB8u); }
void motk_gpu_move_image(psx_cpu *c)    { psx_libgpu_direct_move_image(c, 0x8006ED1Cu); }
void motk_gpu_clear_otag_r(psx_cpu *c)  { psx_libgpu_direct_clear_otag_r(c, 0x8006EE98u); }
void motk_gpu_draw_prim(psx_cpu *c)     { psx_libgpu_direct_draw_prim(c, 0x8006EF30u); }
void motk_gpu_draw_otag(psx_cpu *c)     { psx_libgpu_direct_draw_otag(c, 0x8006EF90u); }
void motk_gpu_put_draw_env(psx_cpu *c)  { psx_libgpu_direct_put_draw_env(c, 0x8006F004u); }
void motk_gpu_put_disp_env(psx_cpu *c)  { psx_libgpu_direct_put_disp_env(c, 0x8006F1DCu); }
