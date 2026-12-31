/* OpenTerasKasi: optional enhanced fighter roster runtime (OTK-ROSTER v1).
 *
 * Clean-room C11 implementation: loads an external user-built fighter roster pack
 * (`--option roster=<dir>`) without embedding or distributing any copyrighted
 * game data. At match load time, retail template `.plr` files (Slot A / Slot B
 * fighter code overlays and `.cad` animations) are read normally from the user's
 * PlayStation disc, and custom fighter `.bmd`, `shadow.bmd`, and optional `OWSF` v1
 * vocal patches are overlaid in RAM right after `CdReadSync` completes.
 */
#include "hud.h"
#include "roster.h"
#include "../port/roster_api.h"

#include <ctype.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "devices.h"
#include "guest.h"
#include "roster_arenas.h"
#include "roster_moves.h"
#include "roster_shots.h"
#include "roster_sounds.h"

/* ---- Guest addresses verified in US SLUS_005.62 ($gp = 0x800AAE04) ----------------------------- */
/* The Windows C ABI makes these enum values signed. Keep address
 * comparisons unsigned on either ABI. */
static const uint32_t ADDR_TRAIL_BASE      = 0x800AC410u;  /* trail[0]=P1, trail[1]=+156=P2 */
static const uint32_t SCRATCH_P1_NAME      = 0x800D1000u;  /* 64 B */
static const uint32_t SCRATCH_P2_NAME      = 0x800D1040u;  /* 64 B */
static const uint32_t PLR_BASE_P1          = 0x8011C800u;
static const uint32_t PLR_BASE_P2          = 0x80173000u;
static const uint32_t ARENA_BASE           = 0x800DA000u;  /* an arena's file, its sounds first */

enum {
    ADDR_GP              = 0x800AAE04u,
    ADDR_DRAWN_BUFFER    = 0x800AAE2Cu,  /* 0 or 1 */
    ADDR_AMBIENT_RGB     = 0x800AAE90u,  /* gp+140..142: current fighter ambient RGB */

    ADDR_SLOT_TO_CODE    = 0x8001A008u,  /* u8[16]: select slot 0..13 -> fighter code (c1) */
    ADDR_SLOT_TO_NAME    = 0x8001A028u,  /* u8[14]: select slot 0..13 -> name/portrait idx */
    ADDR_CODE_TO_NAME    = 0x8001A048u,  /* u8[64]: fighter code -> name/portrait idx */
    ADDR_CODE_TO_HOLO    = 0x8001A0C8u,  /* u8[64]: fighter code -> announcer/holo idx */

    ADDR_WSF_FIGHTERS    = 0x8008D254u,  /* 64 x {u32 tbl_ptr, u32 count} */
    ADDR_SPU_BANKS       = 0x8008D49Cu,  /* 4 x {u32 spu_addr, u32 tbl_ptr}; bank2=+20, bank3=+28 */
    ADDR_VRAM_QUEUE      = 0x8008F8D8u,  /* 4 x 10B {s16 idx, s16 cx, cy, px, py} */
    ADDR_NAME_TABLE      = 0x8008F928u,  /* u32[14]: retail display name pointers (13=RANDOM) */
    ADDR_FONT_SMALL      = 0x8008B390u,  /* 0x8009-19568: standard UI font */

    ADDR_CURSOR_SLOT     = 0x800AB788u,  /* u32[2]: P1/P2 cursor slot (0..13 | 0x10 c2) */
    ADDR_CHAR_PAD        = 0x800AB880u,  /* u16[2]: P1/P2 byte-swapped active-high buttons */
    ADDR_HUD_NAME_P1     = 0x800AB888u,  /* gp+2692 */
    ADDR_HUD_NAME_P2     = 0x800AB88Cu,  /* gp+2696 */
    ADDR_LOCKED_MASK     = 0x800AB8B0u,  /* gp+2732: bit 0=P1 locked, bit 1=P2 locked */
    ADDR_CHAR_FLAGS      = 0x800AB8B4u,  /* gp+2736: mode/phase bitmask */
    ADDR_STRIP_SPRITES   = 0x800ABE30u,  /* u32[14]: strip face sprite objects */

    ADDR_TEAM_P1         = 0x800AC268u,  /* u8[4]: P1 locked-in team fighter codes */
    ADDR_TEAM_IDX_P1     = 0x800AC270u,  /* u8: P1 current team slot count/index */
    ADDR_TEAM_P2         = 0x800AC280u,  /* u8[4]: P2 locked-in team fighter codes */
    ADDR_TEAM_IDX_P2     = 0x800AC288u,  /* u8: P2 current team slot count/index */
    ADDR_GAME_MODE       = 0x800AC298u,  /* s8: 0=Arc,1=VS,2=Surv,3=Team,4=Prac,7=Demo,8=Spec */
    ADDR_ARENA           = 0x800AC299u,
    ADDR_HUMAN_SIDE      = 0x800AC29Du,  /* u8: 1=P1, 2=P2 in 1P modes */
    ADDR_BANNER_STATE    = 0x800AC2A8u,  /* u32: & 0x7F -> 7=P1 WINS, 8=P2 WINS */
    TRAIL_STRIDE         = 156u,

    ADDR_HOLO_STATE_BASE = 0x800BFCF4u,  /* stride 6524: +0=frame, +4=delay, +8=timer */
    HOLO_STATE_STRIDE    = 6524u,

    ADDR_SLOT_AVAIL      = 0x800C30E8u,  /* s32[2][14] stride 56 B: 0=ok, -1=skip, 1/17=picked */
    ADDR_SLOT_AVAIL_CNT  = 0x800C3378u,  /* s32[2] */

    /* Verified untouched guest scratch RAM between BSS end (<=0x800C66C8) and Heap 2 (0x800D1800). */
    SCRATCH_PAGE_BANNER  = 0x800D1080u,  /* 128 B */
    SCRATCH_WSF_TBL_P1   = 0x800D1200u,  /* 512 B (<= 32 x 16 B) */
    SCRATCH_WSF_TBL_P2   = 0x800D1400u,  /* 512 B (<= 32 x 16 B) */

    /* Fixed P1/P2 .plr buffers and internal sub-slot budgets. */
    PLR_WSF_MAX          = 0x00019C00u,  /* 105,472 B at +0x00000 */
    PLR_BMD_OFFSET       = 0x0001A000u,
    PLR_BMD_MAX          = 0x00016800u,  /*  92,160 B at +0x1A000 */
    PLR_SHADOW_OFFSET    = 0x00030800u,
    PLR_SHADOW_MAX       = 0x00004000u,  /*  16,384 B at +0x30800 */

    /* Guest function addresses called cleanly via psx_find_function(). */
    FN_PRINT             = 0x8004FD14u,
    FN_PLAY_SFX          = 0x80052258u,
    FN_UPDATE_PORTRAIT   = 0x8005555Cu,
    FN_INIT_SLOTS        = 0x80055C58u,
    FN_RESET_HOLO        = 0x8005D67Cu,

    /* Pad bits in ADDR_CHAR_PAD[p]. */
    PAD_UP               = 0x1000u,
    PAD_DOWN             = 0x4000u,

    /* Hard contract limits (OTK-ROSTER v1). */
    MAX_FIGHTERS         = 64u,
    MAX_PAGES            = 16u,
    MAX_PATH_LEN         = 1024u,
    FRONT_ICON_COUNT     = 28u,
    FRONT_ICON_PIX_HW    = 16u * 32u,    /* 32x32 8bpp = 512 halfwords */
    FRONT_ICON_CLUT_HW   = 256u,         /* 256-color CLUT */

    TIM_STRIP_BYTES      = 1568u,        /* 8 + 12+512 + 12+1024 */
    TIM_PORTRAIT_BYTES   = 10784u,       /* 8 + 12+512 + 12+10240 */
    TIM_HOLO_FRAME_BYTES = 2064u,        /* 8 + 12+32  + 12+2000 */
    TIM_HOLO_FRAMES      = 10u,
    TIM_HOLO_BYTES       = TIM_HOLO_FRAME_BYTES * TIM_HOLO_FRAMES,

    /* Combat VRAM CLUT slots for recolored lightsaber swing trails (unused outside Char Select). */
    SABER_CLUT_CX_P1     = 224u,
    SABER_CLUT_CX_P2     = 240u,
    SABER_CLUT_CY        = 511u,

    OWSF_MAGIC           = 0x4653574Fu,  /* "OWSF" */
    OWSF_VERSION         = 1u,
    OWSF_MAX_ENTRIES     = 32u,
};

/* Visible strip slots for custom fighters (slot 4 is ALWAYS RANDOM). */
static const uint8_t VISIBLE_FIGHTER_SLOTS[8] = {0, 1, 2, 3, 5, 6, 7, 8};
static const uint8_t SLOT_TO_NAME_IDX[14] = {0, 1, 2, 3, 13, 4, 5, 6, 7, 8, 9, 10, 11, 12};

/* ---- Data structures --------------------------------------------------------------------------- */
typedef struct custom_fighter {
    char     id[32];
    char     name[24];
    char     group[16];
    uint8_t  template_code;   /* 0x00..0x08, 0x20, 0x25, 0x26, 0x27 */
    uint8_t  has_ambient;
    uint8_t  ambient_rgb[3];
    uint8_t  has_saber;
    uint8_t  saber_rgb[2][3];           /* a color for each costume */
    uint32_t flags;

    /* Required UI assets cached in host memory (small: ~33 KB per fighter). */
    uint8_t  strip[TIM_STRIP_BYTES];
    uint8_t  strip2[TIM_STRIP_BYTES];
    uint8_t  portrait[TIM_PORTRAIT_BYTES];
    uint8_t  portrait2[TIM_PORTRAIT_BYTES];
    uint8_t  holo[TIM_HOLO_BYTES];

    /* Optional binary presence flags (grouped after TIM buffers for alignment hygiene). */
    uint8_t  has_strip2;
    uint8_t  has_portrait2;
    uint8_t  has_model2;
    uint8_t  has_voice;
} custom_fighter;

typedef struct roster_page {
    char    label[48];        /* e.g. "TERAS KASI", "JKDF2 1/3", "MOTS 2/2" */
    int16_t slot_fighter[9];  /* custom fighter index (0..count-1) or -1 (empty/RANDOM/retail) */
} roster_page;

typedef struct roster_state {
    char            dir[MAX_PATH_LEN];
    custom_fighter *fighters;
    uint32_t        count;

    roster_page     pages[MAX_PAGES];
    uint32_t        num_pages;      /* >= 2: page 0 = retail, pages 1.. = custom */

    /* Retail front.spr VRAM snapshot (captured once after f_80053140). */
    int             front_saved;
    uint16_t        front_pix[FRONT_ICON_COUNT][FRONT_ICON_PIX_HW];
    uint16_t        front_clut[FRONT_ICON_COUNT][FRONT_ICON_CLUT_HW];

    /* Character select & match tracking state. */
    uint32_t        cur_page;
    uint16_t        prev_pad[2];
    uint32_t        rng_step;
    int16_t         team_custom[2][4];    /* -1 = retail, >=0 = custom fighter index */
    uint8_t         team_costume2[2][4];  /* 0 = c1, 1 = c2 */
    int16_t         active_custom[2];     /* active match P1/P2 custom index (-1 = retail) */
    uint8_t         active_costume2[2];   /* active match P1/P2 Costume-2 flag */

    /* Re-entrancy / context flags across wrapped calls. */
    int             in_char_select;
    int             in_char_text;
    int             in_internal_print;
    int             in_match_load;
    int             ambient_side;         /* -1 = none, 0 = P1, 1 = P2 */
    int             in_vs_screen;
    int             in_fight_banner;
    int             vs_call_idx;
    int             vs_announce_step;     /* 0 = P1 announce, 1 = P2 announce inside f_800627a0 */
    int16_t         vs_slot_for_call[12]; /* allocated front.spr VRAM idx per f_800551c4 call, or -1 */
    int             vs_vram_dirty;
    uint16_t        saber_clut_src[2];    /* cached source retail CLUT hw uploaded for P1/P2 saber trail */
} roster_state;

static roster_state *roster;
static int trace_selection;
static uint32_t previous_message;

/* ---- Guest RAM helpers ------------------------------------------------------------------------- */
static void put_cstr(uint32_t addr, const char *s, size_t max_len) {
    size_t n = strlen(s);
    if (n >= max_len) n = max_len - 1u;
    psx_guest_write(addr, s, (uint32_t)n);
    put_u8(addr + (uint32_t)n, 0);
}

static uint16_t rd_le16(const uint8_t *p) {
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

static uint32_t rd_le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static void wr_le16(uint8_t *p, uint16_t v) {
    p[0] = (uint8_t)(v & 0xFFu);
    p[1] = (uint8_t)(v >> 8);
}

/* ---- Direct Host -> VRAM upload (zero guest RAM, CPU + SDL3 gpu_hw safe) ----------------------- */
static void vram_upload_rect(uint16_t x, uint16_t y, uint16_t w_hw, uint16_t h, const uint16_t *src) {
    uint32_t total = (uint32_t)w_hw * (uint32_t)h;
    uint32_t words = (total + 1u) >> 1;
    psx_gpu_finish_list();
    psx_gpu_gp0(0xA0000000u);
    psx_gpu_gp0(((uint32_t)y << 16) | (uint32_t)x);
    psx_gpu_gp0(((uint32_t)h << 16) | (uint32_t)w_hw);
    for (uint32_t i = 0; i < words; i++) {
        uint32_t lo = src[2u * i];
        uint32_t hi = (2u * i + 1u < total) ? src[2u * i + 1u] : 0u;
        psx_gpu_gp0(lo | (hi << 16));
    }
}

static void vram_upload_rect_bytes(uint16_t x, uint16_t y, uint16_t w_hw, uint16_t h, const uint8_t *src) {
    uint32_t total = (uint32_t)w_hw * (uint32_t)h;
    uint32_t words = (total + 1u) >> 1;
    psx_gpu_finish_list();
    psx_gpu_gp0(0xA0000000u);
    psx_gpu_gp0(((uint32_t)y << 16) | (uint32_t)x);
    psx_gpu_gp0(((uint32_t)h << 16) | (uint32_t)w_hw);
    for (uint32_t i = 0; i < words; i++) {
        uint32_t lo = rd_le16(src + (size_t)(2u * i) * 2u);
        uint32_t hi = (2u * i + 1u < total) ? rd_le16(src + (size_t)(2u * i + 1u) * 2u) : 0u;
        psx_gpu_gp0(lo | (hi << 16));
    }
}

/* Upload a validated PlayStation TIM buffer directly to explicit VRAM (cx,cy) & (px,py). */
static void vram_upload_tim(const uint8_t *tim, size_t len, uint16_t cx, uint16_t cy, uint16_t px, uint16_t py) {
    if (len < 20u || rd_le32(tim) != 0x00000010u) return;
    uint32_t flags = rd_le32(tim + 4u);
    size_t pos = 8u;
    if (flags & 8u) {
        if (pos + 12u > len) return;
        uint32_t bnum = rd_le32(tim + pos);
        uint16_t cw = rd_le16(tim + pos + 8u);
        uint16_t ch = rd_le16(tim + pos + 10u);
        if (bnum < 12u || pos + bnum > len || (size_t)cw * ch * 2u > bnum - 12u) return;
        vram_upload_rect_bytes(cx, cy, cw, ch, tim + pos + 12u);
        pos += bnum;
    }
    if (pos + 12u > len) return;
    uint32_t bnum = rd_le32(tim + pos);
    uint16_t pw = rd_le16(tim + pos + 8u);
    uint16_t ph = rd_le16(tim + pos + 10u);
    if (bnum < 12u || pos + bnum > len || (size_t)pw * ph * 2u > bnum - 12u) return;
    vram_upload_rect_bytes(px, py, pw, ph, tim + pos + 12u);
}

static void front_icon_coords(uint32_t idx, uint16_t *cx, uint16_t *cy, uint16_t *px, uint16_t *py) {
    *cx = (uint16_t)((idx & 1u) * 256u);
    *cy = (uint16_t)(496u + (idx >> 1));
    *px = (uint16_t)(640u + (idx & 7u) * 16u);
    *py = (uint16_t)(384u + (idx >> 3) * 32u);
}

static void snapshot_retail_front_vram(void) {
    if (!roster) return;
    psx_gpu_finish_list();
    for (uint32_t idx = 0; idx < FRONT_ICON_COUNT; idx++) {
        uint16_t cx, cy, px, py;
        front_icon_coords(idx, &cx, &cy, &px, &py);
        for (uint32_t i = 0; i < FRONT_ICON_CLUT_HW; i++)
            roster->front_clut[idx][i] = psx_gpu_peek_vram(cx + i, cy);
        for (uint32_t row = 0; row < 32u; row++)
            for (uint32_t col = 0; col < 16u; col++)
                roster->front_pix[idx][row * 16u + col] = psx_gpu_peek_vram(px + col, py + row);
    }
    roster->front_saved = 1;
}

static void restore_retail_front_vram(void) {
    if (!roster || !roster->front_saved) return;
    for (uint32_t idx = 0; idx < FRONT_ICON_COUNT; idx++) {
        uint16_t cx, cy, px, py;
        front_icon_coords(idx, &cx, &cy, &px, &py);
        vram_upload_rect(cx, cy, FRONT_ICON_CLUT_HW, 1u, roster->front_clut[idx]);
        vram_upload_rect(px, py, 16u, 32u, roster->front_pix[idx]);
    }
    roster->vs_vram_dirty = 0;
}

/* Clean Costume-2 BGR555 color shift (subtle cool/gold shift preserving STP bit & pure black). */
static uint16_t tint_bgr555_c2(uint16_t c) {
    if ((c & 0x7FFFu) == 0u) return c;
    uint32_t stp = c & 0x8000u;
    uint32_t r = c & 31u;
    uint32_t g = (c >> 5) & 31u;
    uint32_t b = (c >> 10) & 31u;
    /* Rotate channels slightly (cool blue-steel / warm contrast) while keeping luminance balanced. */
    uint32_t nr = (r * 3u + b * 2u + 2u) / 5u;
    uint32_t ng = (g * 4u + r * 1u + 2u) / 5u;
    uint32_t nb = (b * 2u + g * 2u + r * 1u + 3u) / 5u;
    if (nr > 31u) nr = 31u;
    if (ng > 31u) ng = 31u;
    if (nb > 31u) nb = 31u;
    return (uint16_t)(stp | nr | (ng << 5) | (nb << 10));
}

static void make_tinted_strip_tim(const uint8_t *src, uint8_t *dst) {
    memcpy(dst, src, TIM_STRIP_BYTES);
    /* CLUT starts at offset 20 (8 TIM hdr + 12 CLUT hdr), 256 halfwords. */
    for (uint32_t i = 0; i < 256u; i++) {
        uint16_t c = rd_le16(dst + 20u + i * 2u);
        wr_le16(dst + 20u + i * 2u, tint_bgr555_c2(c));
    }
}

/* Recolor a 4bpp BGR555 lightsaber trail CLUT entry to target RGB while preserving white core,
 * semi-transparency (STP) bit, and PSX transparent 0x0000. */
static uint16_t recolor_saber_clut_entry(uint16_t c, const uint8_t rgb[3]) {
    if ((c & 0x7FFFu) == 0u) return c;
    uint32_t stp = c & 0x8000u;
    uint32_t r = c & 31u;
    uint32_t g = (c >> 5) & 31u;
    uint32_t b = (c >> 10) & 31u;
    uint32_t lo = r < g ? (r < b ? r : b) : (g < b ? g : b);
    uint32_t hi = r > g ? (r > b ? r : b) : (g > b ? g : b);
    uint32_t white, chroma;
    if (hi == lo && hi < 31u) {
        /* Neutral grey ramp (e.g. effects.tim[10]): tint full intensity. */
        white = 0u;
        chroma = hi;
    } else {
        /* Chromatic saber ramp (effects2.tim[10..13]): keep white core + recolor outer halo. */
        white = lo;
        chroma = hi - lo;
    }
    uint32_t nr = white + (chroma * (uint32_t)rgb[0] + 127u) / 255u;
    uint32_t ng = white + (chroma * (uint32_t)rgb[1] + 127u) / 255u;
    uint32_t nb = white + (chroma * (uint32_t)rgb[2] + 127u) / 255u;
    if (nr > 31u) nr = 31u;
    if (ng > 31u) ng = 31u;
    if (nb > 31u) nb = 31u;
    if ((nr | ng | nb) == 0u) {
        if (rgb[0] >= rgb[1] && rgb[0] >= rgb[2]) nr = 1u;
        else if (rgb[1] >= rgb[0] && rgb[1] >= rgb[2]) ng = 1u;
        else nb = 1u;
    }
    return (uint16_t)(stp | nr | (ng << 5) | (nb << 10));
}

/* Fallback Costume-2 tint on fighter CLUTs 0..23 inside a loaded .bmd (leaves weapon CLUTs 24..31 intact). */
static void tint_bmd_costume2_cluts(uint32_t bmd_addr, uint32_t bmd_size) {
    if (bmd_size < 12u + 24u * 32u) return;
    uint32_t depth_flag = guest_u32(bmd_addr + 0u);
    uint32_t num_blocks = guest_u32(bmd_addr + 4u);
    if (depth_flag != 0u || num_blocks == 0u) return; /* only 4bpp fighter CLUTs */
    uint32_t cluts = num_blocks * 16u;
    if (cluts > 24u) cluts = 24u; /* preserve weapon CLUTs 24..31 */
    uint32_t base = bmd_addr + 12u;
    for (uint32_t i = 0; i < cluts * 16u; i++) {
        uint16_t c = guest_u16(base + i * 2u);
        put_u16(base + i * 2u, tint_bgr555_c2(c));
    }
}

/* ---- File I/O & OTK-ROSTER v1 parsing ---------------------------------------------------------- */
static int join_path(char *out, size_t out_sz, const char *a, const char *b) {
    int n = snprintf(out, out_sz, "%s/%s", a, b);
    return n > 0 && (size_t)n < out_sz;
}

static int fighter_file_path(char *out, size_t out_sz, const char *dir, const char *id, const char *file) {
    int n = snprintf(out, out_sz, "%s/fighters/%s/%s", dir, id, file);
    return n > 0 && (size_t)n < out_sz;
}

static int file_exists_and_size(const char *path, size_t *out_size) {
    FILE *fp = fopen(path, "rb");
    if (!fp) return 0;
    if (fseek(fp, 0, SEEK_END) != 0) { fclose(fp); return 0; }
    long sz = ftell(fp);
    fclose(fp);
    if (sz < 0) return 0;
    if (out_size) *out_size = (size_t)sz;
    return 1;
}

static int read_exact_file(const char *path, uint8_t *buf, size_t exact_len) {
    FILE *fp = fopen(path, "rb");
    if (!fp) return 0;
    if (fseek(fp, 0, SEEK_END) != 0) { fclose(fp); return 0; }
    long sz = ftell(fp);
    if (sz != (long)exact_len || fseek(fp, 0, SEEK_SET) != 0) { fclose(fp); return 0; }
    size_t got = fread(buf, 1, exact_len, fp);
    fclose(fp);
    return got == exact_len;
}

static int read_bounded_file(const char *path, uint8_t *buf, size_t max_len, size_t *out_len) {
    FILE *fp = fopen(path, "rb");
    if (!fp) return 0;
    if (fseek(fp, 0, SEEK_END) != 0) { fclose(fp); return 0; }
    long sz = ftell(fp);
    if (sz <= 0 || (size_t)sz > max_len || fseek(fp, 0, SEEK_SET) != 0) { fclose(fp); return 0; }
    size_t got = fread(buf, 1, (size_t)sz, fp);
    fclose(fp);
    if (got != (size_t)sz) return 0;
    if (out_len) *out_len = got;
    return 1;
}

static int validate_tim(const uint8_t *buf, size_t len, uint32_t expected_bpp, uint16_t exp_cw,
                        uint16_t exp_pw, uint16_t exp_ph) {
    if (len < 32u || rd_le32(buf) != 0x00000010u) return 0;
    uint32_t flags = rd_le32(buf + 4u);
    if ((flags & 0x0Fu) != (0x08u | expected_bpp)) return 0;
    uint32_t cbnum = rd_le32(buf + 8u);
    uint16_t cw = rd_le16(buf + 16u), ch = rd_le16(buf + 18u);
    if (cw != exp_cw || ch != 1u || cbnum != 12u + (uint32_t)cw * 2u) return 0;
    size_t img_off = 8u + cbnum;
    if (img_off + 12u > len) return 0;
    uint32_t pbnum = rd_le32(buf + img_off);
    uint16_t pw = rd_le16(buf + img_off + 8u), ph = rd_le16(buf + img_off + 10u);
    if (pw != exp_pw || ph != exp_ph || pbnum != 12u + (uint32_t)pw * ph * 2u) return 0;
    return img_off + pbnum == len;
}

static int parse_template_code(const char *s, uint8_t *out) {
    static const struct { const char *stem; uint8_t code; } map[] = {
        {"hs", 0x00}, {"al", 0x01}, {"ch", 0x02}, {"th", 0x03}, {"ho", 0x04},
        {"ls", 0x05}, {"bf", 0x06}, {"le", 0x07}, {"dv", 0x08},
    };
    for (unsigned i = 0; i < sizeof map / sizeof map[0]; i++) {
        if (strcmp(s, map[i].stem) == 0) { *out = map[i].code; return 1; }
    }
    if (s[0] == '0' && (s[1] == 'x' || s[1] == 'X')) {
        char *end = NULL;
        unsigned long v = strtoul(s, &end, 16);
        if (end && *end == '\0' &&
            (v <= 0x08u || v == 0x20u || v == 0x25u || v == 0x26u || v == 0x27u)) {
            *out = (uint8_t)v;
            return 1;
        }
    }
    return 0;
}

static int parse_hex_rgb(const char *s, uint8_t out[3], uint8_t *has_val) {
    if (strcmp(s, "-") == 0 || s[0] == '\0') { *has_val = 0; return 1; }
    if (strlen(s) != 6u) return 0;
    for (int i = 0; i < 6; i++)
        if (!isxdigit((unsigned char)s[i])) return 0;
    unsigned long v = strtoul(s, NULL, 16);
    out[0] = (uint8_t)((v >> 16) & 0xFFu);
    out[1] = (uint8_t)((v >> 8) & 0xFFu);
    out[2] = (uint8_t)(v & 0xFFu);
    *has_val = 1;
    return 1;
}

/* `RRGGBB`, or `RRGGBB/RRGGBB` for a blade that has another color in the second costume. */
static int parse_blade(char *s, uint8_t out[2][3], uint8_t *has_val) {
    char *second = strchr(s, '/');
    if (second) *second++ = '\0';
    if (!parse_hex_rgb(s, out[0], has_val)) return 0;
    memcpy(out[1], out[0], 3u);
    uint8_t has_second = 0;
    return !second || (*has_val && parse_hex_rgb(second, out[1], &has_second) && has_second);
}

static int valid_slug(const char *s) {
    size_t n = strlen(s);
    if (n == 0u || n > 31u) return 0;
    for (size_t i = 0; i < n; i++) {
        unsigned char ch = (unsigned char)s[i];
        if (!((ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9') || ch == '_')) return 0;
    }
    return 1;
}

static void strip_eol(char *line) {
    size_t n = strlen(line);
    while (n > 0u && (line[n - 1u] == '\n' || line[n - 1u] == '\r')) line[--n] = '\0';
}

static void build_pages(roster_state *r) {
    /* Page 0 is always vanilla Teras Kasi. */
    memset(r->pages, 0, sizeof r->pages);
    snprintf(r->pages[0].label, sizeof r->pages[0].label, "TERAS KASI");
    for (int s = 0; s < 9; s++) r->pages[0].slot_fighter[s] = -1;
    r->num_pages = 1u;

    /* Group contiguous fighters with identical `group` string into <=8-fighter pages. */
    uint32_t i = 0;
    while (i < r->count && r->num_pages < MAX_PAGES) {
        const char *grp = r->fighters[i].group;
        uint32_t end = i;
        while (end < r->count && strcmp(r->fighters[end].group, grp) == 0) end++;
        uint32_t span = end - i;
        uint32_t grp_pages = (span + 7u) / 8u;
        for (uint32_t gp = 0; gp < grp_pages && r->num_pages < MAX_PAGES; gp++) {
            roster_page *p = &r->pages[r->num_pages++];
            for (int s = 0; s < 9; s++) p->slot_fighter[s] = -1;
            if (grp_pages > 1u)
                snprintf(p->label, sizeof p->label, "%s %u/%u", grp, gp + 1u, grp_pages);
            else
                snprintf(p->label, sizeof p->label, "%s", grp);
            for (uint32_t k = 0; k < 8u && i < end; k++, i++)
                p->slot_fighter[VISIBLE_FIGHTER_SLOTS[k]] = (int16_t)i;
        }
    }
}

static int load_roster_pack(roster_state *r, const char *dir) {
    char tsv_path[MAX_PATH_LEN];
    if (!join_path(tsv_path, sizeof tsv_path, dir, "roster.tsv")) {
        fprintf(stderr, "roster: path too long: %s\n", dir);
        return 0;
    }
    FILE *fp = fopen(tsv_path, "r");
    if (!fp) {
        fprintf(stderr, "roster: cannot open %s\n", tsv_path);
        return 0;
    }

    char line[512];
    if (!fgets(line, (int)sizeof line, fp)) {
        fprintf(stderr, "roster: empty %s\n", tsv_path);
        fclose(fp);
        return 0;
    }
    strip_eol(line);
    if (strcmp(line, "# OTK-ROSTER v1") != 0) {
        fprintf(stderr, "roster: %s line 1 must be '# OTK-ROSTER v1'\n", tsv_path);
        fclose(fp);
        return 0;
    }
    if (!fgets(line, (int)sizeof line, fp)) {
        fprintf(stderr, "roster: %s missing column header\n", tsv_path);
        fclose(fp);
        return 0;
    }
    strip_eol(line);
    if (strcmp(line, "id\tname\tgroup\ttemplate\tambient_rgb\tsaber_rgb\tflags") != 0) {
        fprintf(stderr, "roster: %s unexpected header: %s\n", tsv_path, line);
        fclose(fp);
        return 0;
    }

    r->fighters = calloc(MAX_FIGHTERS, sizeof(custom_fighter));
    if (!r->fighters) { fclose(fp); return 0; }

    unsigned lineno = 2u;
    while (fgets(line, (int)sizeof line, fp)) {
        lineno++;
        strip_eol(line);
        if (line[0] == '\0' || line[0] == '#') continue;
        if (r->count >= MAX_FIGHTERS) {
            fprintf(stderr, "roster: %s exceeds maximum %u fighters\n", tsv_path, (unsigned)MAX_FIGHTERS);
            fclose(fp);
            return 0;
        }

        char *cols[7];
        char *cur = line;
        int ncols = 0;
        while (ncols < 7) {
            cols[ncols++] = cur;
            char *tab = strchr(cur, '\t');
            if (!tab) break;
            *tab = '\0';
            cur = tab + 1;
        }
        if (ncols != 7 || strchr(cols[6], '\t') != NULL) {
            fprintf(stderr, "roster: %s:%u expected 7 tab-separated columns\n", tsv_path, lineno);
            fclose(fp);
            return 0;
        }

        custom_fighter *f = &r->fighters[r->count];
        if (!valid_slug(cols[0])) {
            fprintf(stderr, "roster: %s:%u invalid fighter id '%s'\n", tsv_path, lineno, cols[0]);
            fclose(fp);
            return 0;
        }
        for (uint32_t j = 0; j < r->count; j++) {
            if (strcmp(r->fighters[j].id, cols[0]) == 0) {
                fprintf(stderr, "roster: %s:%u duplicate fighter id '%s'\n", tsv_path, lineno, cols[0]);
                fclose(fp);
                return 0;
            }
        }
        size_t name_len = strlen(cols[1]);
        size_t grp_len = strlen(cols[2]);
        if (name_len == 0u || name_len > 16u || grp_len == 0u || grp_len > 12u) {
            fprintf(stderr, "roster: %s:%u invalid name/group length\n", tsv_path, lineno);
            fclose(fp);
            return 0;
        }
        if (!parse_template_code(cols[3], &f->template_code)) {
            fprintf(stderr, "roster: %s:%u unknown template '%s'\n", tsv_path, lineno, cols[3]);
            fclose(fp);
            return 0;
        }
        if (!parse_hex_rgb(cols[4], f->ambient_rgb, &f->has_ambient) ||
            !parse_blade(cols[5], f->saber_rgb, &f->has_saber)) {
            fprintf(stderr, "roster: %s:%u invalid RGB hex\n", tsv_path, lineno);
            fclose(fp);
            return 0;
        }
        char *fend = NULL;
        f->flags = (uint32_t)strtoul(cols[6], &fend, 0);
        if (!fend || *fend != '\0') {
            fprintf(stderr, "roster: %s:%u invalid flags '%s'\n", tsv_path, lineno, cols[6]);
            fclose(fp);
            return 0;
        }

        snprintf(f->id, sizeof f->id, "%s", cols[0]);
        snprintf(f->name, sizeof f->name, "%s", cols[1]);
        snprintf(f->group, sizeof f->group, "%s", cols[2]);

        /* Verify required files and cache small UI TIMs. */
        char fdir[MAX_PATH_LEN], pbuf[MAX_PATH_LEN];
        int n = snprintf(fdir, sizeof fdir, "%s/fighters/%s", dir, f->id);
        if (n <= 0 || (size_t)n >= sizeof fdir) { fclose(fp); return 0; }

        size_t sz = 0;
        if (!join_path(pbuf, sizeof pbuf, fdir, "model.bmd") ||
            !file_exists_and_size(pbuf, &sz) || sz == 0u || sz > PLR_BMD_MAX) {
            fprintf(stderr, "roster: %s missing or oversized model.bmd (max %u B)\n",
                    f->id, (unsigned)PLR_BMD_MAX);
            fclose(fp);
            return 0;
        }
        if (!join_path(pbuf, sizeof pbuf, fdir, "shadow.bmd") ||
            !file_exists_and_size(pbuf, &sz) || sz == 0u || sz > PLR_SHADOW_MAX) {
            fprintf(stderr, "roster: %s missing or oversized shadow.bmd (max %u B)\n",
                    f->id, (unsigned)PLR_SHADOW_MAX);
            fclose(fp);
            return 0;
        }
        if (!join_path(pbuf, sizeof pbuf, fdir, "strip.tim") ||
            !read_exact_file(pbuf, f->strip, TIM_STRIP_BYTES) ||
            !validate_tim(f->strip, TIM_STRIP_BYTES, 1u, 256u, 16u, 32u)) {
            fprintf(stderr, "roster: %s invalid strip.tim (expected 1568 B 32x32 8bpp TIM)\n", f->id);
            fclose(fp);
            return 0;
        }
        if (!join_path(pbuf, sizeof pbuf, fdir, "portrait.tim") ||
            !read_exact_file(pbuf, f->portrait, TIM_PORTRAIT_BYTES) ||
            !validate_tim(f->portrait, TIM_PORTRAIT_BYTES, 1u, 256u, 40u, 128u)) {
            fprintf(stderr, "roster: %s invalid portrait.tim (expected 10784 B 80x128 8bpp TIM)\n", f->id);
            fclose(fp);
            return 0;
        }
        if (!join_path(pbuf, sizeof pbuf, fdir, "holo.tim") ||
            !read_exact_file(pbuf, f->holo, TIM_HOLO_BYTES)) {
            fprintf(stderr, "roster: %s missing or wrong-sized holo.tim (expected 20640 B)\n", f->id);
            fclose(fp);
            return 0;
        }
        for (uint32_t fr = 0; fr < TIM_HOLO_FRAMES; fr++) {
            if (!validate_tim(f->holo + fr * TIM_HOLO_FRAME_BYTES, TIM_HOLO_FRAME_BYTES, 0u, 16u, 10u, 100u)) {
                fprintf(stderr, "roster: %s invalid holo.tim frame %u (expected 40x100 4bpp TIM)\n", f->id, fr);
                fclose(fp);
                return 0;
            }
        }

        /* Optional Costume 2 & voice assets (graceful fallback if absent). */
        if (join_path(pbuf, sizeof pbuf, fdir, "strip2.tim") &&
            read_exact_file(pbuf, f->strip2, TIM_STRIP_BYTES) &&
            validate_tim(f->strip2, TIM_STRIP_BYTES, 1u, 256u, 16u, 32u)) {
            f->has_strip2 = 1u;
        } else {
            make_tinted_strip_tim(f->strip, f->strip2);
            f->has_strip2 = 0u;
        }
        if (join_path(pbuf, sizeof pbuf, fdir, "portrait2.tim") &&
            read_exact_file(pbuf, f->portrait2, TIM_PORTRAIT_BYTES) &&
            validate_tim(f->portrait2, TIM_PORTRAIT_BYTES, 1u, 256u, 40u, 128u)) {
            f->has_portrait2 = 1u;
        }
        if (join_path(pbuf, sizeof pbuf, fdir, "model2.bmd") &&
            file_exists_and_size(pbuf, &sz) && sz > 0u && sz <= PLR_BMD_MAX) {
            f->has_model2 = 1u;
        }
        /* The manifest controls opt-in even if a prior import left the bank here. */
        if ((f->flags & 0x02u) && join_path(pbuf, sizeof pbuf, fdir, "voice.bin") &&
            file_exists_and_size(pbuf, &sz) && sz >= 20u && sz <= PLR_WSF_MAX + 1024u) {
            f->has_voice = 1u;
        }

        r->count++;
    }
    fclose(fp);

    if (r->count == 0u) {
        fprintf(stderr, "roster: %s defines 0 fighters\n", tsv_path);
        return 0;
    }
    build_pages(r);
    return 1;
}

/* ---- Character Select helpers ------------------------------------------------------------------ */
static int16_t hovered_custom_for_player(uint32_t player, uint8_t *out_c2) {
    if (!roster) return -1;
    uint32_t cursor = guest_u32(ADDR_CURSOR_SLOT + player * 4u);
    uint32_t slot = cursor & 0x0Fu;
    if (out_c2) *out_c2 = (cursor & 0x10u) ? 1u : 0u;
    if (roster->cur_page == 0u || slot >= 9u) return -1;
    return roster->pages[roster->cur_page].slot_fighter[slot];
}

static int16_t team_custom_at(uint32_t player, uint32_t idx) {
    if (!roster || player >= 2u || idx >= 4u) return -1;
    return roster->team_custom[player][idx];
}

static int is_already_picked_in_team(uint32_t player, int16_t cid) {
    if (!roster || cid < 0 || player >= 2u) return 0;
    uint32_t cnt = guest_u8((player == 0u ? ADDR_TEAM_IDX_P1 : ADDR_TEAM_IDX_P2));
    if (cnt > 4u) cnt = 4u;
    for (uint32_t i = 0; i < cnt; i++)
        if (roster->team_custom[player][i] == cid) return 1;
    return 0;
}

static void set_strip_sprite_hidden(uint32_t slot, int hidden) {
    uint32_t spr = guest_u32(ADDR_STRIP_SPRITES + slot * 4u);
    if (!spr) return;
    uint32_t flags = guest_u32(spr + 148u);
    if (hidden) flags |= 0x40u;
    else flags &= ~0x40u;
    put_u32(spr + 148u, flags);
}

static void sync_page_slots_and_vram(psx_cpu *c) {
    if (!roster) return;
    const roster_page *pg = &roster->pages[roster->cur_page];

    if (roster->cur_page == 0u) {
        restore_retail_front_vram();
        for (uint32_t s = 0; s < 9u; s++) set_strip_sprite_hidden(s, 0);
        call_guest(c, FN_INIT_SLOTS, 0u, 0u, 0u, 0u, NULL, 0u);
        call_guest(c, FN_INIT_SLOTS, 1u, 0u, 0u, 0u, NULL, 0u);
        /* Re-mark any already-picked retail fighters in Team mode. */
        uint32_t cf = guest_u32(ADDR_CHAR_FLAGS);
        if (cf & 0x40u) {
            for (uint32_t p = 0; p < 2u; p++) {
                uint32_t cnt = guest_u8(p == 0u ? ADDR_TEAM_IDX_P1 : ADDR_TEAM_IDX_P2);
                if (cnt > 4u) cnt = 4u;
                for (uint32_t i = 0; i < cnt; i++) {
                    if (roster->team_custom[p][i] >= 0) continue;
                    uint8_t code = guest_u8((p == 0u ? ADDR_TEAM_P1 : ADDR_TEAM_P2) + i);
                    if (code == 0xFFu || (code & 0x0Fu) == 0x09u) continue;
                    uint8_t sl = guest_u8(0x8001A088u + (code & 0x3Fu)) & 0x0Fu;
                    if (sl < 14u) {
                        put_u32(ADDR_SLOT_AVAIL + p * 56u + sl * 4u, 1u + (code & 0x10u));
                        int32_t rem = (int32_t)guest_u32(ADDR_SLOT_AVAIL_CNT + p * 4u);
                        if (rem > 0) put_u32(ADDR_SLOT_AVAIL_CNT + p * 4u, (uint32_t)(rem - 1));
                    }
                }
            }
        }
        return;
    }

    /* Upload custom page's <=8 strip icons (c1 -> idx 0..7, c2 -> idx 14..21). */
    for (unsigned k = 0; k < 8u; k++) {
        uint32_t slot = VISIBLE_FIGHTER_SLOTS[k];
        uint32_t idx = SLOT_TO_NAME_IDX[slot];
        int16_t cid = pg->slot_fighter[slot];
        if (cid >= 0 && (uint32_t)cid < roster->count) {
            const custom_fighter *f = &roster->fighters[cid];
            uint16_t cx, cy, px, py;
            front_icon_coords(idx, &cx, &cy, &px, &py);
            vram_upload_tim(f->strip, TIM_STRIP_BYTES, cx, cy, px, py);
            front_icon_coords(idx + 14u, &cx, &cy, &px, &py);
            vram_upload_tim(f->strip2, TIM_STRIP_BYTES, cx, cy, px, py);
            set_strip_sprite_hidden(slot, 0);
        } else {
            set_strip_sprite_hidden(slot, 1);
        }
    }
    /* Slot 4 (RANDOM) stays visible with its retail icon at idx 13. */
    set_strip_sprite_hidden(4u, 0);

    /* Update per-player slot availability array (0x800C30E8) for this custom page. */
    uint32_t is_team = guest_u32(ADDR_CHAR_FLAGS) & 0x40u;
    for (uint32_t p = 0; p < 2u; p++) {
        uint32_t avail = 0u;
        for (uint32_t s = 0; s < 14u; s++) {
            int32_t val = -1;
            if (s == 4u) {
                val = 1; /* matches retail f_80055c58: RANDOM is always selectable via s==4 check */
            } else if (s < 9u && pg->slot_fighter[s] >= 0) {
                if (is_team && is_already_picked_in_team(p, pg->slot_fighter[s])) {
                    val = 1;
                } else {
                    val = 0;
                    avail++;
                }
            }
            put_u32(ADDR_SLOT_AVAIL + p * 56u + s * 4u, (uint32_t)val);
        }
        put_u32(ADDR_SLOT_AVAIL_CNT + p * 4u, avail);
    }
}

static void refresh_active_cursors_after_page_change(psx_cpu *c) {
    uint32_t cflags = guest_u32(ADDR_CHAR_FLAGS);
    uint32_t locked = guest_u32(ADDR_LOCKED_MASK);
    for (uint32_t p = 0; p < 2u; p++) {
        uint32_t bit = 1u << p;
        if (!(cflags & bit) || (locked & bit)) continue;
        uint32_t slot = guest_u32(ADDR_CURSOR_SLOT + p * 4u) & 0x0Fu;
        int32_t av = (int32_t)guest_u32(ADDR_SLOT_AVAIL + p * 56u + slot * 4u);
        if (av == -1) {
            /* Snap to first selectable slot on this page (fallback to slot 0 or RANDOM 4). */
            slot = 4u;
            for (uint32_t s = 0; s < 9u; s++) {
                if ((int32_t)guest_u32(ADDR_SLOT_AVAIL + p * 56u + s * 4u) == 0) {
                    slot = s;
                    break;
                }
            }
        }
        put_u32(ADDR_CURSOR_SLOT + p * 4u, slot);
        call_guest(c, FN_RESET_HOLO, p, 0u, 0u, 0u, NULL, 0u);
        if (!(cflags & 0x40u))
            call_guest(c, FN_UPDATE_PORTRAIT, p, 0u, 0u, 0u, NULL, 0u);
    }
}

static int is_retail_fighter_name_ptr(uint32_t ptr) {
    /* Indices 0..12 are the 13 retail fighters; 13 is "RANDOM" (never replaced). */
    for (uint32_t i = 0; i < 13u; i++) {
        if (guest_u32(ADDR_NAME_TABLE + i * 4u) == ptr) return 1;
    }
    return 0;
}

int motk_roster_is_name(uint32_t text) {
    return is_retail_fighter_name_ptr(text) || (roster && (text == SCRATCH_P1_NAME || text == SCRATCH_P2_NAME));
}

static void write_match_names_to_scratch(void) {
    if (!roster) return;
    if (roster->active_custom[0] >= 0 && (uint32_t)roster->active_custom[0] < roster->count)
        put_cstr(SCRATCH_P1_NAME, roster->fighters[roster->active_custom[0]].name, 64u);
    if (roster->active_custom[1] >= 0 && (uint32_t)roster->active_custom[1] < roster->count)
        put_cstr(SCRATCH_P2_NAME, roster->fighters[roster->active_custom[1]].name, 64u);
}

/* ---- OWSF v1 SPU vocal bank compactor ---------------------------------------------------------- */
static void apply_custom_voice_bank(uint32_t side, uint32_t bank_base, uint32_t template_code,
                                    const custom_fighter *f, uint32_t scratch_tbl_addr,
                                    int *out_applied) {
    *out_applied = 0;
    if (!f->has_voice) return;

    char path[MAX_PATH_LEN + 64u];
    if (!fighter_file_path(path, sizeof path, roster->dir, f->id, "voice.bin")) return;

    uint8_t raw[PLR_WSF_MAX + 1024u];
    size_t raw_len = 0;
    if (!read_bounded_file(path, raw, sizeof raw, &raw_len) || raw_len < 20u) return;

    uint32_t magic       = rd_le32(raw + 0u);
    uint32_t version     = rd_le32(raw + 4u);
    uint32_t mode        = rd_le32(raw + 8u);
    uint32_t entry_count = rd_le32(raw + 12u);
    uint32_t adpcm_bytes = rd_le32(raw + 16u);
    size_t   payload_off = 20u + (size_t)entry_count * 20u;

    if (magic != OWSF_MAGIC || version != OWSF_VERSION || (mode != 0u && mode != 1u) ||
        entry_count == 0u || entry_count > OWSF_MAX_ENTRIES ||
        adpcm_bytes > PLR_WSF_MAX || (adpcm_bytes & 15u) != 0u ||
        payload_off + adpcm_bytes > raw_len) {
        fprintf(stderr, "roster: ignoring malformed voice.bin for %s\n", f->id);
        return;
    }

    /* Read template's retail descriptor table from SLUS_005.62. */
    uint32_t retail_tbl   = guest_u32(ADDR_WSF_FIGHTERS + (template_code & 0x3Fu) * 8u);
    uint32_t retail_count = guest_u32(ADDR_WSF_FIGHTERS + (template_code & 0x3Fu) * 8u + 4u);
    if (!retail_tbl || retail_count == 0u || retail_count > OWSF_MAX_ENTRIES) return;

    typedef struct sfx_desc { uint32_t off, sz, vol, rate; } sfx_desc;
    sfx_desc out_tbl[OWSF_MAX_ENTRIES];
    uint8_t  overridden[OWSF_MAX_ENTRIES];
    memset(out_tbl, 0, sizeof out_tbl);
    memset(overridden, 0, sizeof overridden);

    uint32_t out_count = (mode == 0u) ? entry_count : retail_count;
    if (out_count > OWSF_MAX_ENTRIES) return;

    for (uint32_t i = 0; i < retail_count && mode == 1u; i++) {
        uint32_t ea = retail_tbl + i * 16u;
        out_tbl[i].off  = guest_u32(ea + 0u);
        out_tbl[i].sz   = guest_u32(ea + 4u);
        out_tbl[i].vol  = guest_u32(ea + 8u);
        out_tbl[i].rate = guest_u32(ea + 12u);
    }

    /* Index custom entries by slot_id. */
    typedef struct custom_clip { uint32_t off, sz, vol, rate; } custom_clip;
    custom_clip clips[OWSF_MAX_ENTRIES];
    memset(clips, 0, sizeof clips);
    for (uint32_t i = 0; i < entry_count; i++) {
        const uint8_t *e = raw + 20u + i * 20u;
        uint32_t sid  = rd_le32(e + 0u);
        uint32_t off  = rd_le32(e + 4u);
        uint32_t sz   = rd_le32(e + 8u);
        uint32_t vol  = rd_le32(e + 12u);
        uint32_t rate = rd_le32(e + 16u);
        if (sid >= out_count || (off & 15u) || (sz & 15u) || off + sz > adpcm_bytes) return;
        /* Defensive Hz normalization: f_80051C74 expects Hz (11025 = 0x2B11), not SPU pitch 0x0400. */
        if (rate == 0u || rate == 0x0400u) rate = 11025u;
        if (vol > 128u) vol = 128u;
        overridden[sid] = 1u;
        clips[sid] = (custom_clip){off, sz, vol, rate};
    }

    uint8_t staged[PLR_WSF_MAX];
    memset(staged, 0, sizeof staged);
    uint32_t cursor = 0u;
    const uint8_t *payload = raw + payload_off;

    for (uint32_t i = 0; i < out_count; i++) {
        if (overridden[i]) {
            if (cursor + clips[i].sz > PLR_WSF_MAX) {
                fprintf(stderr, "roster: voice.bin for %s (side %u) exceeds %u B SPU bank; keeping retail\n",
                        f->id, side, (unsigned)PLR_WSF_MAX);
                return;
            }
            memcpy(staged + cursor, payload + clips[i].off, clips[i].sz);
            out_tbl[i].off  = cursor;
            out_tbl[i].sz   = clips[i].sz;
            out_tbl[i].vol  = clips[i].vol;
            out_tbl[i].rate = clips[i].rate;
            cursor += clips[i].sz;
        } else if (mode == 1u) {
            uint32_t roff = out_tbl[i].off, rsz = out_tbl[i].sz;
            if (roff + rsz > PLR_WSF_MAX || cursor + rsz > PLR_WSF_MAX) {
                fprintf(stderr, "roster: compacted voice bank for %s overflows SPU bank; keeping retail\n", f->id);
                return;
            }
            psx_guest_read(bank_base + roff, staged + cursor, rsz);
            out_tbl[i].off = cursor;
            cursor += rsz;
        }
    }

    /* Commit compacted ADPCM bank to guest .plr buffer and table to reserved scratch RAM. */
    psx_guest_write(bank_base, staged, PLR_WSF_MAX);
    for (uint32_t i = 0; i < out_count; i++) {
        uint32_t ea = scratch_tbl_addr + i * 16u;
        put_u32(ea + 0u, out_tbl[i].off);
        put_u32(ea + 4u, out_tbl[i].sz);
        put_u32(ea + 8u, out_tbl[i].vol);
        put_u32(ea + 12u, out_tbl[i].rate);
    }
    *out_applied = 1;
}

/* ---- Public initialization & call-outs --------------------------------------------------------- */
int motk_roster_active(void) {
    return roster != NULL;
}

int motk_roster_fights(unsigned side) {
    return roster && side < 2u && roster->active_custom[side] >= 0;
}

void motk_roster_init(psx_cpu *c) {
    (void)c;
    const char *trace = psx_game_option("roster_audio_trace");
    motk_sounds_trace(trace && strcmp(trace, "1") == 0);
    trace = psx_game_option("roster_select_trace");
    trace_selection = trace && strcmp(trace, "1") == 0;
    const char *dir = psx_game_option("roster");
    const char *solo = psx_game_option("roster_audio_solo");
    psx_sound_solo(dir && *dir && solo && strcmp(solo, "1") == 0);
    (void)psx_game_option("roster_fight");              /* known, or the player would refuse it */
    if (!dir || !dir[0]) return;

    roster_state *r = calloc(1, sizeof *r);
    if (!r) {
        psx_game_option_reject("roster");
        return;
    }
    snprintf(r->dir, sizeof r->dir, "%s", dir);
    for (int p = 0; p < 2; p++) {
        r->active_custom[p] = -1;
        for (int s = 0; s < 4; s++) r->team_custom[p][s] = -1;
    }
    r->ambient_side = -1;

    if (!load_roster_pack(r, dir)) {
        free(r->fighters);
        free(r);
        psx_game_option_reject("roster");
        return;
    }
    roster = r;
    motk_moves_init();
    motk_arenas_load(dir);
    fprintf(stderr, "roster: loaded %u enhanced fighters across %u pages from %s\n",
            r->count, r->num_pages, r->dir);
}

/* Called at the start of motk_print (0x8004fd14) in src/picture.c. */
void motk_roster_before_print(psx_cpu *c) {
    uint32_t sp = c->r[29];
    uint32_t fmt = guest_u32(sp + 28u);
    uint32_t name = motk_roster_print_name((int32_t)guest_u32(sp + 16u), (int32_t)guest_u32(sp + 20u), fmt);
    if (name != fmt) put_u32(sp + 28u, name);
}

uint32_t motk_roster_print_name(int32_t x, int32_t y, uint32_t fmt) {
    if (!roster || roster->in_internal_print) return fmt;
    if (!roster->in_char_text && !roster->in_vs_screen && !roster->in_fight_banner) return fmt;
    if (!is_retail_fighter_name_ptr(fmt)) return fmt;

    if (roster->in_char_text && y == 150) {
        uint32_t p = (x < 256) ? 0u : 1u;
        int16_t cid = hovered_custom_for_player(p, NULL);
        if (cid >= 0 && (uint32_t)cid < roster->count) {
            uint32_t dst = (p == 0u) ? SCRATCH_P1_NAME : SCRATCH_P2_NAME;
            put_cstr(dst, roster->fighters[cid].name, 64u);
            return dst;
        }
    } else if (roster->in_vs_screen) {
        if (y == 44 && roster->active_custom[0] >= 0) {
            return SCRATCH_P1_NAME;
        } else if (y == 124 && roster->active_custom[1] >= 0) {
            return SCRATCH_P2_NAME;
        }
    } else if (roster->in_fight_banner && y == 120) {
        uint32_t state = guest_u32(ADDR_BANNER_STATE) & 0x7Fu;
        if (state == 7u && roster->active_custom[0] >= 0) {
            return SCRATCH_P1_NAME;
        } else if (state == 8u && roster->active_custom[1] >= 0) {
            return SCRATCH_P2_NAME;
        }
    }
    return fmt;
}

uint32_t motk_roster_blade(unsigned side) {
    int16_t cid = roster ? roster->active_custom[side & 1u] : -1;
    if (cid < 0 || (uint32_t)cid >= roster->count || !roster->fighters[cid].has_saber) return 0xFFFFFFu;
    const uint8_t *rgb = roster->fighters[cid].saber_rgb[roster->active_costume2[side & 1u] & 1u];
    return rgb[0] | (uint32_t)rgb[1] << 8 | (uint32_t)rgb[2] << 16;
}

/* Called at the end of motk_trail (0x80020738) in src/picture.c with saved a0 (`it`). */
void motk_roster_after_trail(uint32_t it) {
    if (!roster) return;
    int side = -1;
    if (it == ADDR_TRAIL_BASE) side = 0;
    else if (it == ADDR_TRAIL_BASE + TRAIL_STRIDE) side = 1;
    else return;

    int16_t cid = roster->active_custom[side];
    if (cid < 0 || (uint32_t)cid >= roster->count) return;
    const custom_fighter *f = &roster->fighters[cid];
    if (!f->has_saber) return;
    const uint8_t *blade = f->saber_rgb[roster->active_costume2[side] & 1u];

    int16_t start = (int16_t)guest_u16(it + 144u);
    int16_t end   = (int16_t)guest_u16(it + 146u);
    if (end <= start + 1) return;

    uint32_t drawn = guest_u32(ADDR_DRAWN_BUFFER) & 1u;
    uint32_t pkts = guest_u32(it + 136u + 4u * drawn);
    if (!pkts) return;

    /* Tint every emitted 52-byte POLY_GT4 packet's 4 vertex RGB triples (+4,+16,+28,+40). */
    uint32_t max_pkts = (uint32_t)(end - start) * 2u;
    if (max_pkts > 64u) max_pkts = 64u;
    static const uint32_t rgb_off[4] = {4u, 16u, 28u, 40u};
    for (uint32_t i = 0; i < max_pkts; i++) {
        uint32_t p = pkts + i * 52u;
        for (int k = 0; k < 4; k++) {
            uint32_t a = p + rgb_off[k];
            uint8_t r0 = guest_u8(a + 0u), g0 = guest_u8(a + 1u), b0 = guest_u8(a + 2u);
            if (r0 != g0 || g0 != b0 || r0 == 0u) continue; /* untouched or already tinted */
            uint32_t inten = r0;
            uint32_t nr = (inten * blade[0]) / 255u;
            uint32_t ng = (inten * blade[1]) / 255u;
            uint32_t nb = (inten * blade[2]) / 255u;
            put_u8(a + 0u, (uint8_t)(nr > 255u ? 255u : nr));
            put_u8(a + 1u, (uint8_t)(ng > 255u ? 255u : ng));
            put_u8(a + 2u, (uint8_t)(nb > 255u ? 255u : nb));
        }
    }
}

/* ---- Direct wrappers registered in config/slus_00562.json -------------------------------------- */

/* 0x80053140: front.spr loader (runs once at boot). Snapshot retail VRAM icons 0..27. */
void motk_roster_load_front_spr(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    original(c);
    motk_front_loaded();
}

void motk_front_loaded(void) {
    if (roster) snapshot_retail_front_vram();
}

/* 0x80056764: Character Select main loop. */
void motk_roster_char_select(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_select_begin(c->r[4]);
    original(c);
    motk_select_end();
}

void motk_select_begin(uint32_t flags) {
    if (trace_selection)
        fprintf(stderr, "roster-bout select %u frame=%u\n", flags, (unsigned)psx_frames);
    if (!roster) return;
    roster->cur_page = 0u;
    roster->prev_pad[0] = 0u;
    roster->prev_pad[1] = 0u;

    if (flags & 0x0200u) {
        /* Demo/Attract mode: stay 100% vanilla retail. */
        for (int p = 0; p < 2; p++)
            for (int s = 0; s < 4; s++) {
                roster->team_custom[p][s] = -1;
                roster->team_costume2[p][s] = 0u;
            }
    } else if (flags & 0x0400u) {
        /* Rematch / Continue / Winner-Stays: flags & 0x03u marks the player(s) actively
         * re-selecting (0x0403 = both in 2P VS rematch; 0x0409/0x0406 = continuing player). */
        for (uint32_t p = 0; p < 2u; p++) {
            if (!(flags & (1u << p))) continue;
            for (int s = 0; s < 4; s++) {
                roster->team_custom[p][s] = -1;
                roster->team_costume2[p][s] = 0u;
            }
        }
    } else {
        for (int p = 0; p < 2; p++)
            for (int s = 0; s < 4; s++) {
                roster->team_custom[p][s] = -1;
                roster->team_costume2[p][s] = 0u;
            }
    }

    roster->in_char_select = 1;
    if (!(flags & 0x0200u)) motk_arenas_select_begins(!(flags & 0x0400u));
}

void motk_select_end(void) {
    if (!roster) return;
    motk_arenas_select_ends();
    roster->in_char_select = 0;
    roster->cur_page = 0u;
    restore_retail_front_vram();
}

/* 0x80057f9c: Character Select per-frame input handler. */
void motk_roster_char_input(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    int arenas = motk_input_begin();
    original(c);
    motk_input_end(c, arenas);
}

int motk_input_begin(void) {
    int arenas = roster && roster->in_char_select && !(guest_u32(ADDR_CHAR_FLAGS) & 0x0200u);
    if (arenas) motk_arenas_before_buttons();
    return arenas;
}

void motk_input_end(psx_cpu *c, int arenas) {
    if (arenas) motk_arenas_after_buttons();
    if (!roster || !roster->in_char_select || roster->num_pages <= 1u) return;

    uint32_t cflags = guest_u32(ADDR_CHAR_FLAGS);
    if (cflags & 0x0200u) return; /* ignore in Demo/Attract */
    uint32_t locked = guest_u32(ADDR_LOCKED_MASK);

    int delta = 0;
    for (uint32_t p = 0; p < 2u; p++) {
        uint16_t cur = guest_u16(ADDR_CHAR_PAD + p * 2u);
        uint16_t edge = (uint16_t)(cur & ~roster->prev_pad[p]);
        roster->prev_pad[p] = cur;

        uint32_t bit = 1u << p;
        if (!(cflags & bit) || (locked & bit)) continue;
        if (edge & PAD_UP) delta = -1;
        else if (edge & PAD_DOWN) delta = +1;
    }

    if (delta != 0) {
        if (delta < 0)
            roster->cur_page = (roster->cur_page == 0u) ? (roster->num_pages - 1u) : (roster->cur_page - 1u);
        else
            roster->cur_page = (roster->cur_page + 1u) % roster->num_pages;

        sync_page_slots_and_vram(c);
        refresh_active_cursors_after_page_change(c);
        if (trace_selection)
            fprintf(stderr, "roster-select page %u cursors %u %u\n", roster->cur_page,
                    guest_u32(ADDR_CURSOR_SLOT), guest_u32(ADDR_CURSOR_SLOT + 4u));
        call_guest(c, FN_PLAY_SFX, 0u, 21u, 0u, 32u, NULL, 0u);
    }
}

/* 0x800558f8: Deferred VRAM TIM upload queue (0x8008F8D8[0..3]: portraits & holograms). */
void motk_roster_vram_queue(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_selected_images();
    original(c);
}

void motk_selected_images(void) {
    if (!roster || !roster->in_char_select) return;

    uint32_t cflags = guest_u32(ADDR_CHAR_FLAGS);
    uint32_t locked = guest_u32(ADDR_LOCKED_MASK);

    /* Slots 0..1: P1 / P2 80x128 8bpp portraits. */
    for (uint32_t p = 0; p < 2u; p++) {
        uint32_t qa = ADDR_VRAM_QUEUE + p * 10u;
        int16_t idx = (int16_t)guest_u16(qa + 0u);
        if (idx < 0) continue;

        uint8_t c2 = (idx >= 14) ? 1u : 0u;
        int16_t cid = -1;
        if ((locked & (1u << p)) && !(cflags & 0x40u)) {
            cid = team_custom_at(p, 0u);
            if (cid >= 0) c2 = roster->team_costume2[p][0];
        } else {
            cid = hovered_custom_for_player(p, NULL);
            if (cid < 0 && (cflags & 0x40u) && roster->cur_page > 0u) {
                /* Team mode RANDOM portrait queued during confirm_pick after retail f_80057814
                 * already incremented ADDR_TEAM_IDX (0..3 -> 1..4). Guard cur_page > 0 so hovering
                 * a retail fighter on Page 0 never pulls a prior custom team pick's portrait. */
                uint32_t tslot = guest_u8(p == 0u ? ADDR_TEAM_IDX_P1 : ADDR_TEAM_IDX_P2);
                if (tslot >= 1u && tslot <= 4u) {
                    cid = team_custom_at(p, tslot - 1u);
                    if (cid >= 0) c2 = roster->team_costume2[p][tslot - 1u];
                }
            }
        }

        if (cid >= 0 && (uint32_t)cid < roster->count) {
            const custom_fighter *f = &roster->fighters[cid];
            uint16_t cx = guest_u16(qa + 2u), cy = guest_u16(qa + 4u);
            uint16_t px = guest_u16(qa + 6u), py = guest_u16(qa + 8u);
            const uint8_t *ptim = (c2 && f->has_portrait2) ? f->portrait2 : f->portrait;
            vram_upload_tim(ptim, TIM_PORTRAIT_BYTES, cx, cy, px, py);
            put_u16(qa + 0u, 0xFFFFu); /* consumed */
        }
    }

    /* Slots 2..3: P1 / P2 40x100 4bpp 10-frame spinning holograms. */
    for (uint32_t p = 0; p < 2u; p++) {
        uint32_t qa = ADDR_VRAM_QUEUE + (2u + p) * 10u;
        int16_t idx = (int16_t)guest_u16(qa + 0u);
        if (idx < 0) continue;

        /* Respect the exact transition timer gate checked by retail f_800558f8. */
        uint32_t timer = guest_u32(ADDR_HOLO_STATE_BASE + p * HOLO_STATE_STRIDE + 8u);
        if (timer != 19u && timer != 0u) continue;

        int16_t cid = -1;
        if ((locked & (1u << p)) && !(cflags & 0x40u))
            cid = team_custom_at(p, 0u);
        else
            cid = hovered_custom_for_player(p, NULL);

        if (cid >= 0 && (uint32_t)cid < roster->count) {
            uint32_t frame = guest_u32(ADDR_HOLO_STATE_BASE + p * HOLO_STATE_STRIDE + 0u) % TIM_HOLO_FRAMES;
            uint16_t cx = guest_u16(qa + 2u), cy = guest_u16(qa + 4u);
            uint16_t px = guest_u16(qa + 6u), py = guest_u16(qa + 8u);
            vram_upload_tim(roster->fighters[cid].holo + frame * TIM_HOLO_FRAME_BYTES,
                            TIM_HOLO_FRAME_BYTES, cx, cy, px, py);
            put_u16(qa + 0u, 0xFFFFu); /* consumed */
        }
    }
}

/* 0x80057814: Confirm fighter selection (a0 = player 0|1). */
void motk_roster_confirm_pick(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    uint32_t player = c->r[4] & 1u;
    uint32_t slot = guest_u8(player ? ADDR_TEAM_IDX_P2 : ADDR_TEAM_IDX_P1);
    int32_t code = motk_pick_code(player);
    original(c);
    if (code >= 0) put_u8((player ? ADDR_TEAM_P2 : ADDR_TEAM_P1) + slot, (uint8_t)code);
}

int32_t motk_pick_code(uint32_t player) {
    if (!roster || !roster->in_char_select) return -1;

    uint32_t tslot = guest_u8(player == 0u ? ADDR_TEAM_IDX_P1 : ADDR_TEAM_IDX_P2);
    uint32_t cursor = guest_u32(ADDR_CURSOR_SLOT + player * 4u);
    uint32_t slot = cursor & 0x0Fu;
    uint8_t  c2 = (cursor & 0x10u) ? 1u : 0u;
    int16_t  chosen = -1;

    if (roster->cur_page > 0u) {
        if (slot == 4u) {
            /* Deterministic RANDOM across all custom fighters (avoiding team duplicates). */
            uint32_t seed = (uint32_t)(psx_frames ^ (uint64_t)(player * 0x9E3779B9u) ^ (++roster->rng_step * 0x45D9F3Bu));
            for (uint32_t tries = 0; tries < roster->count; tries++) {
                int16_t cand = (int16_t)((seed + tries) % roster->count);
                if (!is_already_picked_in_team(player, cand)) { chosen = cand; break; }
            }
            if (chosen < 0) chosen = (int16_t)(seed % roster->count);
        } else if (slot < 9u) {
            chosen = roster->pages[roster->cur_page].slot_fighter[slot];
        }
    }

    if (trace_selection)
        fprintf(stderr, "roster-select confirm %u %u %u %s\n", player, tslot, slot,
                chosen >= 0 && (uint32_t)chosen < roster->count ? roster->fighters[chosen].id : "-");
    if (tslot < 4u) {
        roster->team_custom[player][tslot] = chosen;
        roster->team_costume2[player][tslot] = c2;
    }
    if (chosen < 0 || (uint32_t)chosen >= roster->count || tslot >= 4u) return -1;
    return roster->fighters[chosen].template_code | (c2 ? 16 : 0);
}

/* 0x80057568: Cancel / undo a locked fighter pick (a0 = player 0|1). */
void motk_roster_cancel_pick(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    uint32_t player = c->r[4] & 1u, flags = guest_u32(ADDR_CHAR_FLAGS);
    original(c);
    motk_pick_undo(c, player, flags);
}

void motk_pick_undo(psx_cpu *c, uint32_t player, uint32_t cflags) {
    if (!roster || !roster->in_char_select) return;
    uint32_t undo_player = (cflags & 0x0100u) ? 1u - player : player;

    uint32_t tslot = guest_u8(undo_player == 0u ? ADDR_TEAM_IDX_P1 : ADDR_TEAM_IDX_P2);
    if (trace_selection) fprintf(stderr, "roster-select undo %u %u\n", undo_player, tslot);
    if (tslot < 4u) {
        roster->team_custom[undo_player][tslot] = -1;
        roster->team_costume2[undo_player][tslot] = 0u;
    }
    if (cflags & 0x0100u) {
        /* Also cleared dummy pick on `player`. */
        roster->team_custom[player][0] = -1;
        roster->team_costume2[player][0] = 0u;
    }
    /* Sync unconditionally (including Page 0) so cancelling a custom pick never leaves its
     * retail template_code slot (e.g. locked secret Vader slot 9) erroneously unlocked/re-enabled. */
    sync_page_slots_and_vram(c);
}

/* 0x80057180: Back out of 2P / char select (a0 = player 0|1). */
void motk_roster_back_out(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    uint32_t player = c->r[4] & 1u;
    original(c);
    motk_pick_exit(c, player);
}

void motk_pick_exit(psx_cpu *c, uint32_t player) {
    if (!roster || !roster->in_char_select) return;
    for (int s = 0; s < 4; s++) {
        roster->team_custom[player][s] = -1;
        roster->team_costume2[player][s] = 0u;
    }
    sync_page_slots_and_vram(c);
}

/* 0x80058b54: Character Select names & mode/arena text + our centered Roster Page banner. */
void motk_roster_char_text(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    int arenas = motk_names_begin();
    original(c);
    motk_names_end(c, arenas);
}

int motk_names_begin(void) {
    if (!roster || !roster->in_char_select) return -1;

    int arenas = !(guest_u32(ADDR_CHAR_FLAGS) & 0x0200u);
    roster->in_char_text = 1;
    if (arenas) motk_arenas_before_text();
    return arenas;
}

void motk_names_end(psx_cpu *c, int arenas) {
    if (arenas < 0) return;
    if (arenas) motk_arenas_after_text();
    roster->in_char_text = 0;

    if ((guest_u32(ADDR_CHAR_FLAGS) & 0x0200u) || roster->num_pages <= 1u) return;

    /* Draw concise centered page banner in the clear band at y=176 between names (y=150) & strip (y=194). */
    char banner[96];
    snprintf(banner, sizeof banner, "%%ty< UP/DN >  %%tw%s  %%ty[%u/%u]",
             roster->pages[roster->cur_page].label,
             roster->cur_page + 1u, roster->num_pages);
    put_cstr(SCRATCH_PAGE_BANNER, banner, 128u);

    uint32_t sargs[4] = {256u, 176u, ADDR_FONT_SMALL, SCRATCH_PAGE_BANNER};
    roster->in_internal_print = 1;
    call_guest(c, FN_PRINT, 4096u, 128u, 2u, 2u, sargs, 4u);
    roster->in_internal_print = 0;
}

/* For trying things: --option roster_fight=bossk,kyle_katarn sends these two into any match, whatever was picked.
 * One of the game's own goes by the name of his file, `dv`. "-" or nothing leaves a side as it is, and a third word
 * is the arena: 0 to 8 or the name of one of the roster's. @FILE looks them up in a file at each match. */
static void test_fight_word(unsigned number, char *word, size_t size) {
    const char *at = psx_game_option("roster_fight");
    char line[128] = "";
    word[0] = '\0';
    if (at && *at == '@') {
        FILE *list = fopen(at + 1, "r");
        if (list) {
            if (!fgets(line, sizeof line, list)) line[0] = '\0';
            fclose(list);
        }
        line[strcspn(line, "\r\n")] = '\0';
        at = line;
    }
    for (; at && *at && number; number--) {
        at += strcspn(at, ",");
        at += *at == ',';
    }
    size_t n = at ? strcspn(at, ",") : 0u;
    if (n >= size) return;
    if (n) memcpy(word, at, n);
    word[n] = '\0';
}

static void put_up_a_test_fight(uint32_t choices[3]) {
    for (uint32_t side = 0; side < 2u; side++) {
        uint32_t idx = guest_u8(side == 0u ? ADDR_TEAM_IDX_P1 : ADDR_TEAM_IDX_P2);
        char who[32];
        test_fight_word(side, who, sizeof who);
        int custom = -1;
        uint8_t code = 0u;
        for (uint32_t i = 0; custom < 0 && i < roster->count; i++)
            if (strcmp(roster->fighters[i].id, who) == 0) custom = (int)i;
        if (custom >= 0) code = roster->fighters[custom].template_code;
        if (idx >= 4u || (custom < 0 && !parse_template_code(who, &code))) continue;
        roster->team_custom[side][idx] = (int16_t)custom;
        roster->team_costume2[side][idx] = 0u;
        put_u8((side == 0u ? ADDR_TEAM_P1 : ADDR_TEAM_P2) + idx, code);
        choices[side] = code;
    }
}

static int one_is_of_the_roster(void) {
    return team_custom_at(0u, guest_u8(ADDR_TEAM_IDX_P1)) >= 0 || team_custom_at(1u, guest_u8(ADDR_TEAM_IDX_P2)) >= 0;
}

/* 0x80053d7c: asks the disc for an arena's file (a0 = its number), before the match is loaded. */
void motk_roster_load_arena(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    c->r[4] = motk_requested_arena(c->r[4]);
    original(c);
}

uint32_t motk_requested_arena(uint32_t number) {
    if (roster && (int8_t)guest_u8(ADDR_GAME_MODE) != 7) {
        char arena[32];
        test_fight_word(2u, arena, sizeof arena);
        return motk_arenas_ask_for_file(number, one_is_of_the_roster(), arena);
    }
    return number;
}

/* A roster fighter's moves, weapons and sounds; id NULL for one of the game's own. */
static void load_own_files(int side, const char *id) {
    char moves[MAX_PATH_LEN + 64u], shots[MAX_PATH_LEN + 64u], sounds[MAX_PATH_LEN + 64u];
    int own = id && fighter_file_path(moves, sizeof moves, roster->dir, id, "moves.bin") &&
              fighter_file_path(shots, sizeof shots, roster->dir, id, "arms.bin") &&
              fighter_file_path(sounds, sizeof sounds, roster->dir, id, "sounds.bin");
    motk_moves_load(side, own ? moves : NULL);
    motk_shots_load(side, own ? shots : NULL);
    motk_sounds_load(side, own ? sounds : NULL);
}

/* 0x80053e78: Match loader (a0 = p1_code, a1 = p2_code, a2 = arena_id). */
void motk_roster_load_match(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_match_begin(&c->r[4]);
    original(c);
    motk_match_end();
}

void motk_match_begin(uint32_t choices[3]) {
    previous_message = 0;
    if (!roster) return;

    int8_t mode = (int8_t)guest_u8(ADDR_GAME_MODE);
    if (mode == 7) {
        /* Demo/Attract fight: always retail. */
        roster->active_custom[0] = -1;
        roster->active_custom[1] = -1;
        roster->active_costume2[0] = 0u;
        roster->active_costume2[1] = 0u;
        load_own_files(0, NULL);
        load_own_files(1, NULL);
        return;
    }

    char arena[32];
    test_fight_word(2u, arena, sizeof arena);
    put_up_a_test_fight(choices);
    choices[2] = motk_arenas_match_begins(choices[2], one_is_of_the_roster(), arena);

    for (uint32_t side = 0; side < 2u; side++) {
        uint32_t idx = guest_u8(side == 0u ? ADDR_TEAM_IDX_P1 : ADDR_TEAM_IDX_P2);
        uint32_t arg_code = choices[side];
        uint8_t base_code = (uint8_t)(arg_code & 0x2Fu);
        int16_t cid = (idx < 4u) ? roster->team_custom[side][idx] : -1;

        /* Verify the incoming .plr template matches the custom fighter's template_code so a stale
         * team_custom entry (e.g. after 2P Arcade Join-In returns to 1P CPU ladder without calling
         * f_80056764) can never overlay a mismatched .bmd onto another fighter's .plr. */
        if (cid >= 0 && (uint32_t)cid < roster->count &&
            roster->fighters[cid].template_code == base_code) {
            roster->active_custom[side] = cid;
            roster->active_costume2[side] = roster->team_costume2[side][idx];
        } else {
            if (cid >= 0 && idx < 4u) {
                roster->team_custom[side][idx] = -1;
                roster->team_costume2[side][idx] = 0u;
            }
            roster->active_custom[side] = -1;
            roster->active_costume2[side] = (arg_code & 0x10u) ? 1u : 0u;
        }
    }

    /* True mirror match of the same custom fighter: ensure P2 gets Costume 2 visual distinction. */
    if (roster->active_custom[0] >= 0 && roster->active_custom[0] == roster->active_custom[1] &&
        roster->active_costume2[0] == roster->active_costume2[1]) {
        roster->active_costume2[1] ^= 1u;
        choices[1] ^= 0x10u;
    }

    write_match_names_to_scratch();
    for (int side = 0; side < 2; side++) {
        int16_t cid = roster->active_custom[side];
        if (trace_selection)
            fprintf(stderr, "roster-select fight %d %s\n", side, cid >= 0 ? roster->fighters[cid].id : "-");
        load_own_files(side, cid >= 0 ? roster->fighters[cid].id : NULL);
    }

    roster->in_match_load = 1;
    roster->ambient_side = -1;
    roster->saber_clut_src[0] = 0u;
    roster->saber_clut_src[1] = 0u;
}

void motk_match_end(void) {
    if (!roster) return;
    motk_arenas_match_loaded();
    roster->in_match_load = 0;
    roster->ambient_side = -1;
}

/* 0x80051fd4: SPU WSF upload — EXACT post-CdReadSync barrier for virtual .plr patching!
 * bank == 2 -> P1 at 0x8011C800; bank == 3 -> P2 at 0x80173000. */
uint32_t motk_roster_bank(uint32_t bank, uint32_t addr, uint32_t code) {
    if (roster && bank == 1u && addr == ARENA_BASE) motk_arenas_loaded((int8_t)guest_u8(ADDR_GAME_MODE) == 7);
    if (!roster || !roster->in_match_load) return 0;

    int side = -1;
    uint32_t expected_base = 0u, scratch_tbl = 0u;
    if (bank == 2u && addr == PLR_BASE_P1) {
        side = 0;
        expected_base = PLR_BASE_P1;
        scratch_tbl = SCRATCH_WSF_TBL_P1;
    } else if (bank == 3u && addr == PLR_BASE_P2) {
        side = 1;
        expected_base = PLR_BASE_P2;
        scratch_tbl = SCRATCH_WSF_TBL_P2;
    }

    if (side < 0 || roster->active_custom[side] < 0) {
        roster->ambient_side = -1;
        return 0;
    }

    const custom_fighter *f = &roster->fighters[roster->active_custom[side]];
    uint8_t c2 = roster->active_costume2[side];
    roster->ambient_side = side;

    /* 1. Overlay model.bmd (or model2.bmd) into +0x1A000 (<= 92,160 B). */
    uint8_t bmd_buf[PLR_BMD_MAX];
    size_t bmd_len = 0;
    char path[MAX_PATH_LEN + 64u];
    int used_model2 = 0;
    if (c2 && f->has_model2 && fighter_file_path(path, sizeof path, roster->dir, f->id, "model2.bmd")) {
        used_model2 = read_bounded_file(path, bmd_buf, PLR_BMD_MAX, &bmd_len);
    }
    if (!used_model2) {
        if (fighter_file_path(path, sizeof path, roster->dir, f->id, "model.bmd") &&
            read_bounded_file(path, bmd_buf, PLR_BMD_MAX, &bmd_len)) {
            psx_guest_write(expected_base + PLR_BMD_OFFSET, bmd_buf, (uint32_t)bmd_len);
            if (c2) tint_bmd_costume2_cluts(expected_base + PLR_BMD_OFFSET, (uint32_t)bmd_len);
        }
    } else {
        psx_guest_write(expected_base + PLR_BMD_OFFSET, bmd_buf, (uint32_t)bmd_len);
    }

    /* 2. Overlay shadow.bmd into +0x30800 (<= 16,384 B). Slot A/B overlay + .cad at +0x34800 untouched! */
    uint8_t shd_buf[PLR_SHADOW_MAX];
    size_t shd_len = 0;
    if (fighter_file_path(path, sizeof path, roster->dir, f->id, "shadow.bmd") &&
        read_bounded_file(path, shd_buf, PLR_SHADOW_MAX, &shd_len)) {
        psx_guest_write(expected_base + PLR_SHADOW_OFFSET, shd_buf, (uint32_t)shd_len);
    }

    /* 3. Optionally compact/patch custom OWSF v1 voice bank into +0x00000 (<= 105,472 B). */
    int voice_applied = 0;
    apply_custom_voice_bank((uint32_t)side, expected_base, code, f, scratch_tbl, &voice_applied);

    return voice_applied ? scratch_tbl : 0u;
}

void motk_roster_upload_wsf(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    uint32_t bank = c->r[4];
    uint32_t directory = motk_roster_bank(bank, c->r[5], c->r[6]);
    original(c);
    if (directory) put_u32(ADDR_SPU_BANKS + 8u * bank + 4u, directory);
}

/* 0x80022370: Set fighter ambient RGB (gp+140..142). */
void motk_roster_set_ambient(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    original(c);
    motk_roster_ambient();
}

void motk_roster_ambient(void) {
    if (!roster || !roster->in_match_load || roster->ambient_side < 0) return;

    int side = roster->ambient_side;
    roster->ambient_side = -1;
    int16_t cid = roster->active_custom[side];
    if (cid < 0 || (uint32_t)cid >= roster->count) return;
    const custom_fighter *f = &roster->fighters[cid];
    if (!f->has_ambient) return;

    put_u8(ADDR_AMBIENT_RGB + 0u, f->ambient_rgb[0]);
    put_u8(ADDR_AMBIENT_RGB + 1u, f->ambient_rgb[1]);
    put_u8(ADDR_AMBIENT_RGB + 2u, f->ambient_rgb[2]);
}

/* 0x8003a3fc: Lightsaber swing trail VFX update (a0 = VFX object).
 * Recolors the 16-entry 4bpp swing ribbon CLUT from the template's retail saber palette
 * (effects2.tim[10..13] / effects.tim[10]) into a dedicated per-side free combat VRAM CLUT slot
 * at (224,511) / (240,511) and patches both double-buffered POLY_FT4 packets (s0+18, s0+58). */
void motk_saber_colour(uint32_t obj) {
    if (!roster) return;
    if (obj >= 0x80010000u && obj < 0x801FF000u) {
        uint32_t s0 = guest_u32(obj + 4u);    /* double-buffered POLY_FT4 quad container */
        uint32_t s1 = guest_u32(obj + 180u);  /* pointer into owning fighter overlay data */
        int side = -1;
        if (s1 >= PLR_BASE_P1 && s1 < PLR_BASE_P2) side = 0;
        else if (s1 >= PLR_BASE_P2 && s1 < 0x801FE000u) side = 1;

        if (side >= 0 && s0 >= 0x80010000u && s0 < 0x801FF000u) {
            int16_t cid = roster->active_custom[side];
            if (cid >= 0 && (uint32_t)cid < roster->count && roster->fighters[cid].has_saber) {
                uint16_t dst_cx = (side == 0) ? (uint16_t)SABER_CLUT_CX_P1 : (uint16_t)SABER_CLUT_CX_P2;
                uint16_t dst_cy = (uint16_t)SABER_CLUT_CY;
                uint16_t dst_clut = (uint16_t)(((dst_cy & 0x1FFu) << 6) | ((dst_cx >> 4) & 0x3Fu));
                uint16_t cur_clut = guest_u16(s0 + 18u);

                if (cur_clut != dst_clut) {
                    if (roster->saber_clut_src[side] != cur_clut) {
                        uint16_t orig_cx = (uint16_t)((cur_clut & 0x3Fu) * 16u);
                        uint16_t orig_cy = (uint16_t)((cur_clut >> 6) & 0x1FFu);
                        uint16_t pal[16];
                        psx_gpu_finish_list();
                        for (uint32_t i = 0; i < 16u; i++) {
                            uint16_t src = psx_gpu_peek_vram(orig_cx + i, orig_cy);
                            pal[i] = recolor_saber_clut_entry(src, roster->fighters[cid].saber_rgb[roster->active_costume2[side] & 1u]);
                        }
                        vram_upload_rect(dst_cx, dst_cy, 16u, 1u, pal);
                        roster->saber_clut_src[side] = cur_clut;
                    }
                    put_u16(s0 + 18u, dst_clut);
                    put_u16(s0 + 58u, dst_clut);
                }
            }
        }
    }
}

void motk_roster_saber_trail(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_saber_colour(c->r[4]);
    original(c);
}

/* 0x800627a0: VS loading screen (initializes P1, P2, and Team/Ladder sprites + renders intro). */
void motk_vs_begin(void) {
    if (!roster) return;

    /* Reserve free front.spr VRAM slots (NEVER touch idx 27 = red X overlay!). */
    uint8_t used[FRONT_ICON_COUNT];
    memset(used, 0, sizeof used);
    used[27] = 1u; /* defeated fighter X icon */

    /* Mark retail fighters participating in this match so we never overwrite their icons. */
    uint32_t active_idx[2] = {guest_u8(ADDR_TEAM_IDX_P1), guest_u8(ADDR_TEAM_IDX_P2)};
    for (uint32_t p = 0; p < 2u; p++) {
        for (uint32_t s = 0; s < 4u; s++) {
            uint8_t code = guest_u8((p == 0u ? ADDR_TEAM_P1 : ADDR_TEAM_P2) + s);
            if (code == 0xFFu || roster->team_custom[p][s] >= 0) continue;
            uint32_t vidx = guest_u8(ADDR_CODE_TO_NAME + (code & 0x3Fu));
            if (code & 0x10u) vidx += 14u;
            if (vidx < FRONT_ICON_COUNT) used[vidx] = 1u;
        }
    }

    /* Prepare custom sprite slot mapping in exact f_800551c4 call order of f_800627a0. */
    for (int i = 0; i < 12; i++) roster->vs_slot_for_call[i] = -1;
    static const uint8_t pref_slots[] = {13, 26, 25, 24, 23, 22, 21, 20, 19, 18, 17, 16, 15, 14, 12, 11};
    unsigned pref_pos = 0;

    int16_t call_cids[12];
    uint8_t call_c2s[12];
    int n_calls = 0;
    /* Calls 0 & 1: P1 active, P2 active. */
    call_cids[0] = roster->active_custom[0]; call_c2s[0] = roster->active_costume2[0];
    call_cids[1] = roster->active_custom[1]; call_c2s[1] = roster->active_costume2[1];
    n_calls = 2;

    /* Team mode bench calls (s1=0..3, s3=0..1, matching 0x80062b84..0x80062dbc). */
    int8_t mode = (int8_t)guest_u8(ADDR_GAME_MODE);
    if (mode == 3 || mode == 8) {
        for (uint32_t s1 = 0; s1 < 4u && n_calls < 12; s1++) {
            for (uint32_t p = 0; p < 2u && n_calls < 12; p++) {
                uint8_t code = guest_u8((p == 0u ? ADDR_TEAM_P1 : ADDR_TEAM_P2) + s1);
                if (code == 0xFFu || s1 == active_idx[p]) continue;
                call_cids[n_calls] = roster->team_custom[p][s1];
                call_c2s[n_calls]  = roster->team_costume2[p][s1];
                n_calls++;
            }
        }
    }

    restore_retail_front_vram();
    for (int i = 0; i < n_calls; i++) {
        int16_t cid = call_cids[i];
        if (cid < 0 || (uint32_t)cid >= roster->count) continue;
        int chosen_vidx = -1;
        while (pref_pos < sizeof pref_slots) {
            uint8_t cand = pref_slots[pref_pos++];
            if (!used[cand]) { used[cand] = 1u; chosen_vidx = cand; break; }
        }
        if (chosen_vidx < 0) continue;
        const custom_fighter *f = &roster->fighters[cid];
        uint16_t cx, cy, px, py;
        front_icon_coords((uint32_t)chosen_vidx, &cx, &cy, &px, &py);
        vram_upload_tim(call_c2s[i] ? f->strip2 : f->strip, TIM_STRIP_BYTES, cx, cy, px, py);
        roster->vs_slot_for_call[i] = (int16_t)chosen_vidx;
        roster->vs_vram_dirty = 1;
    }

    roster->vs_call_idx = 0;
    roster->vs_announce_step = 0;
    roster->in_vs_screen = 1;
}

void motk_vs_end(void) {
    if (roster) roster->in_vs_screen = 0;
}

void motk_roster_vs_screen(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_vs_begin();
    original(c);
    motk_vs_end();
}

/* 0x80063148: VS loading wait loop while P1 .plr finishes async CD read. */
void motk_vs_wait(int begins) {
    if (!roster) return;
    roster->in_vs_screen = begins;
    if (!begins && roster->vs_vram_dirty) restore_retail_front_vram();
}

void motk_roster_vs_wait(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_vs_wait(1);
    original(c);
    motk_vs_wait(0);
}

/* 0x800551c4: Sprite creator (a0=cx, a1=cy, a2=px, a3=py). Redirects custom VS icons. */
void motk_roster_create_sprite(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_icon_position(&c->r[4]);
    original(c);
}

void motk_icon_position(uint32_t xy[4]) {
    if (roster && roster->in_vs_screen) {
        /* Skip defeated-fighter red X overlay at clut=(256,509), pix=(688,480). */
        int is_red_x = (xy[0] == 256u && xy[1] == 509u && xy[2] == 688u && xy[3] == 480u);
        if (!is_red_x && roster->vs_call_idx < 12) {
            int16_t vidx = roster->vs_slot_for_call[roster->vs_call_idx++];
            if (vidx >= 0) {
                uint16_t cx, cy, px, py;
                front_icon_coords((uint32_t)vidx, &cx, &cy, &px, &py);
                xy[0] = cx;
                xy[1] = cy;
                xy[2] = px;
                xy[3] = py;
            }
        }
    }
}

/* 0x8005a8b4: In-fight HUD (reads gp+2692 P1 name and gp+2696 P2 name). */
void motk_fight_ui(int begins) {
    if (!begins) {
        motk_hud_fight(0, 0, 0);
        return;
    }
    if (roster) {
        if (roster->active_custom[0] >= 0) put_u32(ADDR_HUD_NAME_P1, SCRATCH_P1_NAME);
        if (roster->active_custom[1] >= 0) put_u32(ADDR_HUD_NAME_P2, SCRATCH_P2_NAME);
    }
    motk_hud_fight(1, guest_u32(ADDR_HUD_NAME_P1), guest_u32(ADDR_HUD_NAME_P2));
}

void motk_roster_fight_hud(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_fight_ui(1);
    original(c);
    motk_fight_ui(0);
}

/* 0x80059fac: In-fight round/victory banner (<NAME> WINS!). */
void motk_bout_message(int begins) {
    if (roster) roster->in_fight_banner = begins;
    if (trace_selection && begins) {
        uint32_t state = guest_u32(ADDR_BANNER_STATE);
        if (state != previous_message)
            fprintf(stderr, "roster-bout message %u frame=%u mode=%u\n",
                    state & 127u, (unsigned)psx_frames, guest_u8(ADDR_GAME_MODE));
        previous_message = state;
    }
}

void motk_roster_fight_banner(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    motk_bout_message(1);
    original(c);
    motk_bout_message(0);
}

/* 0x80052258: Play SFX (a0=bank, a1=sfx_id, a2=pan, a3=atten). Suppress wrong retail announcer names. */
static int32_t idle_channel(void) {
    for (int32_t i = 0; i < 12; ++i)
        if (!guest_u32(0x800BAAE8u + 36u * (uint32_t)i)) return i;
    return 11;
}

int32_t motk_roster_sound(uint32_t bank, uint32_t index, int32_t pan, int32_t reduction) {
    if (!roster) return MOTK_PLAY_ORIGINAL;
    if (!bank && index >= 52 && index <= 63) {
        if (roster->in_vs_screen) {
            /* P1, VERSUS (48), P2. Skip just the template's name. */
            unsigned side = roster->vs_announce_step++ ? 1u : 0u;
            if (roster->active_custom[side] >= 0) return idle_channel();
        } else if (roster->in_fight_banner) {
            uint32_t state = guest_u32(ADDR_BANNER_STATE) & 0x7Fu;
            if ((state == 7 || state == 8) && roster->active_custom[state - 7] >= 0) {
                if (trace_selection)
                    fprintf(stderr, "roster-bout wins %s frame=%u\n",
                            roster->fighters[roster->active_custom[state - 7]].id, (unsigned)psx_frames);
                return MOTK_PLAY_WINS;
            }
        }
    }
    if ((bank == 2 || bank == 3) && motk_sounds_instead(bank - 2, index, pan, reduction))
        return idle_channel();
    return MOTK_PLAY_ORIGINAL;
}

void motk_roster_play_sfx(psx_cpu *c, psx_func original, uint32_t pc) {
    (void)pc;
    int32_t route = motk_roster_sound(c->r[4], c->r[5], (int32_t)c->r[6], (int32_t)c->r[7]);
    if (route >= 0) {
        c->r[2] = (uint32_t)route;
        return;
    }
    if (route == MOTK_PLAY_WINS) c->r[5] = 49;
    original(c);
    if (route == MOTK_PLAY_WINS) c->r[2] = UINT32_MAX;  /* do not say WINS twice */
}
