/* FILE.WFF's resident directory and the game's TIM uploads. Entries refer
 * to positions on the disc. A read starts at a sector, even for a partial file. */
#include "archive.h"
#include "library.h"
#include "port_names.h"

enum { SETLOC = 2, SEEKL = 21, SECTOR = 2048, READ_MODE = 0x82 };

ref archive_find(const char *path) {
    size_t length = strlen(path);
    const char *name = path + length;
    while (name != path && name[-1] != '\\') --name;
    length -= name - path;
    /* A prefix is sufficient. The empty name selects the sentinel just
     * before the first directory record. */
    if (!length) return ADDRESS_g_files - sizeof(struct file_entry);
    if (length > sizeof g_files[0].name) return 0;
    for (int i = 0; i < 78; ++i)
        if (!strncmp(g_files[i].name, name, length)) return ADDRESS(&g_files[i]);
    return 0;
}

void archive_seek(const char *path) {
    ref entry = archive_find(path);
    if (entry) {
        CdControlF(SETLOC, entry);
        CdControlF(SEEKL, 0);
    }
}

ref archive_read(const char *path, ref destination, int32_t *bytes, int32_t wait) {
    ref entry = archive_find(path);
    if (!entry) return 0;
    if (!destination) destination = g_read_buffer;
    int32_t length = bytes ? *bytes : 0;
    if (length == 0 || length == 4) {
        length = AT(struct file_entry, entry)->bytes;
        if (bytes) *bytes = length;
    }
    CdControlF(SETLOC, entry);
    CdRead((int32_t)((uint32_t)length + SECTOR - 1) / SECTOR, destination, READ_MODE);
    if (wait) {
        uint8_t status[8] = {0};
        CdReadSync(0, status);
    } else g_read_pending = 1;
    return destination;
}

/* Each block contains one or more (x,y,w,h) rectangles and their 16-bit
 * words. A zero pair keeps the location embedded in the image. */
static ref rectangles(ref block, int32_t x, int32_t y) {
    ref end = block + *AT(uint32_t, block);
    ref start = block + 4;
    while (start < end) {
        int16_t *area = AT(int16_t, start);
        if (x || y) {
            area[0] = (int16_t)x;
            area[1] = (int16_t)y;
        }
        LoadImage(start, start + 8);
        DrawSync(0);
        start += 8 + 2u * (area[2] * area[3]);
    }
    return start;
}

ref picture_next(ref file, int32_t clut_x, int32_t clut_y, int32_t x, int32_t y) {
    ref block = file + 8;
    if ((*AT(uint32_t, file + 4) & 7u) != 2) block = rectangles(block, clut_x, clut_y);
    return rectangles(block, x, y);
}

void picture_load(ref file, int32_t clut_x, int32_t clut_y, int32_t x, int32_t y) {
    picture_next(file, clut_x, clut_y, x, y);
}

void picture_fixed(ref file) {
    g_picture_end = picture_next(file, 256, 511, 512, 384);
    g_picture_tail = g_picture_end + 0x47160;
}

static uint8_t bcd(int value) { return (uint8_t)(value / 10 * 16 + value % 10); }

/* On disc the WFF positions are relative, in binary minutes, seconds and
 * frames. Position conversion counts the 150-sector lead-in. */
void archive_open(int32_t first_sector) {
    for (int i = 0; i < 78; ++i) {
        uint8_t *msf = g_files[i].position;
        msf[0] = bcd(msf[0]);
        msf[1] = bcd(msf[1] + 2);
        msf[2] = bcd(msf[2]);
        CdIntToPos(first_sector + CdPosToInt(msf), msf);
    }
    g_read_capacity = 0xad000;
    g_read_buffer = g_load_memory + 0x7b800;
}
