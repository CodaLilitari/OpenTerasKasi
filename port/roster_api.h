/* Game services shared by the C port and translated-game callbacks. */
#ifndef MOTK_ROSTER_API_H
#define MOTK_ROSTER_API_H
#include <stdint.h>

/* A nonzero result replaces the bank directory once the samples are uploaded. */
uint32_t motk_roster_bank(uint32_t bank, uint32_t address, uint32_t code);

/* A nonnegative result is the idle channel returned for a substituted sound. */
enum { MOTK_PLAY_ORIGINAL = -2, MOTK_PLAY_WINS = -1 };
int32_t motk_roster_sound(uint32_t bank, uint32_t index, int32_t pan, int32_t reduction);

void motk_roster_ambient(void);
void motk_saber_colour(uint32_t obj);
uint32_t motk_moves_entry(uint32_t owner, uint32_t entry);
uint32_t motk_moves_partner(unsigned side, uint32_t joint);
struct psx_cpu;
int motk_arenas_ambience(struct psx_cpu *c);
void motk_moves_prepare_computer(uint32_t player);
void motk_moves_after_pressed(struct psx_cpu *c, uint32_t pad, uint32_t player);
void motk_moves_begin_strike(unsigned side, uint32_t player);
uint32_t motk_moves_finish_strike(struct psx_cpu *c, unsigned side, uint32_t player, uint32_t other, uint32_t hits);
void motk_moves_end_strike(unsigned side);

/* The high-resolution renderer pairs projected corners with the packets
 * produced by each geometry pass, for both front ends. */
void motk_picture_model_begin(void);
void motk_picture_model_end(void);
void motk_picture_faces(uint32_t list, uint32_t packets, uint32_t count, uint32_t flags, unsigned vertices);
void motk_picture_shadow(uint32_t group, uint32_t packets);
int motk_scenery_faces(uint32_t flags);

void motk_billboard_begin(void);
void motk_billboard_end(uint32_t item);

void motk_sky_begin(uint32_t packets);
void motk_sky_end(void);
void motk_picture_panorama(uint32_t it);
uint32_t motk_roster_print_name(int32_t x, int32_t y, uint32_t format);
void motk_picture_print(uint32_t light, uint32_t color, uint32_t flags, int32_t x, int32_t y,
                        uint32_t font, uint32_t format, uint32_t before, uint32_t text);
uint32_t motk_ribbon_begin(uint32_t it);
void motk_ribbon_end(uint32_t it, uint32_t size);

#endif
