/* PSY-Q routines for the game's ordering tables and drawing commands. */
#ifndef OTK_PORT_PACKETS_H
#define OTK_PORT_PACKETS_H
#include "port.h"
#include "psyq.h"

/* 8006dac4 */ struct psyq_draw_env *SetDefDrawEnv(struct psyq_draw_env *env, int32_t x, int32_t y, int32_t w, int32_t h);
/* 8006db94 */ struct psyq_disp_env *SetDefDispEnv(struct psyq_disp_env *env, int32_t x, int32_t y, int32_t w, int32_t h);
/* 8006dbf8 */ uint32_t GetTPage(int32_t depth, int32_t blend, int32_t x, int32_t y);
/* 8006dcc0 */ uint32_t GetClut(int32_t x, int32_t y);
/* 8006de20 */ void AddPrim(uint32_t *head, ref packet_address);
/* 8006ded4 */ void SetSemiTrans(uint8_t packet[8], int32_t on);
/* 8006defc */ void SetShadeTex(uint8_t packet[8], int32_t raw);
/* 8006df24 */ void SetPolyF3(uint8_t packet[20]);
/* 8006df38 */ void SetPolyFT3(uint8_t packet[32]);
/* 8006df4c */ void SetPolyG3(uint8_t packet[28]);
/* 8006df60 */ void SetPolyGT3(uint8_t packet[40]);
/* 8006df74 */ void SetPolyF4(uint8_t packet[24]);
/* 8006df88 */ void SetPolyFT4(uint8_t packet[40]);
/* 8006df9c */ void SetPolyG4(uint8_t packet[36]);
/* 8006dfb0 */ void SetPolyGT4(uint8_t packet[52]);
/* 8006dfd8 */ void SetSprt16(uint8_t packet[16]);
/* 8006e03c */ void SetTile(uint8_t packet[16]);
/* 8006e050 */ void SetLineF2(uint8_t packet[16]);
/* 8006e0d8 */ void SetLineG4(uint8_t packet[40]);
/* 8006f6f8 */ void SetTexWindow(uint32_t packet[3], const struct psyq_rect *window);
/* 8006f824 */ void SetDrawMode(uint32_t packet[3], int32_t shown, int32_t dither, uint32_t page, const struct psyq_rect *window);
/* 8006e878 */ int32_t GetGraphType(void);
/* 8001e14c */ uint32_t page_blend(uint32_t page, uint32_t blend);
#endif
