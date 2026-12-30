/* Game-side reads from FILE.WFF. */
#ifndef OTK_PORT_ARCHIVE_H
#define OTK_PORT_ARCHIVE_H
#include "port.h"

struct file_entry {
    uint8_t position[4];
    int32_t bytes;
    char name[16];
};
DATA(8008f188, struct file_entry g_files[78])
DATA(800ab2c4, ref g_read_buffer)
DATA(800ab2c8, uint32_t g_read_capacity)
DATA(800ab2d8, ref g_load_memory)
DATA(800ab2dc, int32_t g_read_pending)
DATA(800ab790, ref g_picture_end)
DATA(800ab77c, ref g_picture_tail)

/* 8005463c */ void archive_open(int32_t first_sector);
/* 80052a58 */ ref archive_find(const char *path);
/* 80052b78 */ void picture_load(ref file, int32_t clut_x, int32_t clut_y, int32_t x, int32_t y);
/* 80052cd8 */ void archive_seek(const char *path);
/* 80052fe0 */ void picture_fixed(ref file);
/* 80052e10 */ ref archive_read(const char *path, ref destination, int32_t *bytes, int32_t wait);

ref picture_next(ref file, int32_t clut_x, int32_t clut_y, int32_t x, int32_t y);
#endif
