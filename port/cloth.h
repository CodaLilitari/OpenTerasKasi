#ifndef OTK_CLOTH_H
#define OTK_CLOTH_H
#include "overlay.h"

void leia_init(ref fighter, int slot);
void leia_swing(ref fighter, int slot);
void vader_init(ref fighter, int slot);
void cape_update(ref fighter, enum template_id id, int slot);
#endif
