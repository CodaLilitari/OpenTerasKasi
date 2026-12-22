/* OpenTerasKasi: clean-room direct-disc libcd boundary glue.
 *
 * Routes all game-called libcd, CdRead, Red Book CD-DA, and STR streaming entry points
 * in SLUS_005.62 directly to psyq-recomp's runtime/libcd_direct.c, bypassing CD-ROM
 * controller MMIO (1F801800..1F801803) and DMA3 completely so `--disable-device cdrom`
 * holds across every run while keeping XA and Red Book CD-DA audio active.
 */
#include "runtime.h"
#include "cdda.h"

void motk_cd_st_set_ring(psx_cpu *c)     { psx_libcd_direct_st_set_ring(c, 0x80067E6Cu); }
void motk_cd_init(psx_cpu *c)            { psx_libcd_direct_init(c, 0x800680E4u, 0x8006CDD8u); }
void motk_cd_sync(psx_cpu *c)            { psx_libcd_direct_sync(c, 0x80068338u); }
void motk_cd_ready(psx_cpu *c)           { psx_libcd_direct_ready(c, 0x80068358u); }
void motk_cd_sync_callback(psx_cpu *c)   { psx_libcd_direct_sync_callback(c, 0x80068378u); }
void motk_cd_data_callback(psx_cpu *c)   { psx_libcd_direct_data_callback(c, 0x80068390u); }
void motk_cd_control(psx_cpu *c)         { psx_libcd_direct_control(c, 0x800683A8u); }
void motk_cd_control_f(psx_cpu *c)       { psx_libcd_direct_control_f(c, 0x800684E0u); }
void motk_cd_control_b(psx_cpu *c)       { psx_libcd_direct_control_b(c, 0x8006860Cu); }
void motk_cd_mix(psx_cpu *c)             { psx_libcd_direct_mix(c, 0x80068750u); }
void motk_cd_get_sector(psx_cpu *c)      { psx_libcd_direct_get_sector(c, 0x80068774u); }
void motk_cd_data_sync(psx_cpu *c)       { psx_libcd_direct_data_sync(c, 0x800687BCu); }
void motk_cd_int_to_pos(psx_cpu *c)      { psx_libcd_direct_int_to_pos(c, 0x800687DCu); }
void motk_cd_pos_to_int(psx_cpu *c)      { psx_libcd_direct_pos_to_int(c, 0x800688E0u); }
void motk_cd_read(psx_cpu *c)            { psx_libcd_direct_read(c, 0x8006A42Cu); }
void motk_cd_read_sync(psx_cpu *c)       { psx_libcd_direct_read_sync(c, 0x8006A534u); }
void motk_cd_stream_start(psx_cpu *c)    { psx_libcd_direct_stream_start(c, 0x8006A618u); }
void motk_cd_st_clear_ring(psx_cpu *c)   { psx_libcd_direct_st_clear_ring(c, 0x8006A6CCu); }
void motk_cd_stream_stop(psx_cpu *c)     { psx_libcd_direct_stream_stop(c, 0x8006A72Cu); }
void motk_cd_st_set_stream(psx_cpu *c)   { psx_libcd_direct_st_set_stream(c, 0x8006A874u); }
void motk_cd_st_free_ring(psx_cpu *c)    { psx_libcd_direct_st_free_ring(c, 0x8006A8FCu); }
void motk_cd_st_get_next(psx_cpu *c)     { psx_libcd_direct_st_get_next(c, 0x8006A9F8u); }
void motk_cd_st_set_mask(psx_cpu *c)     { psx_libcd_direct_st_set_mask(c, 0x8006AABCu); }
void motk_cd_st_cd_interrupt(psx_cpu *c) { psx_libcd_direct_st_cd_interrupt(c, 0x8006AADCu); }
