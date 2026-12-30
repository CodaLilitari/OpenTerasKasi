/* Slot I/O through the BIOS of the runtime. A card job may finish after
 * the call returns. Keep the sector it targets on the game's stack until
 * the completion event, even for a function written entirely in C. */
#include "card.h"
#include "library.h"
#include "port_names.h"

enum { FILE_EVENT = 0, SECTOR_EVENT = 4, SLOT_CHANGE = 3, TIMEOUT = 2 };

void cards_start(void) {
    const int32_t kinds[] = {4, 0x8000, 256, 0x2000};
    card_init(1);
    for (int i = 0; i < 8; ++i) {
        uint32_t source = i < 4 ? 0xf4000001u : 0xf0000011u;
        g_card_events[i] = bios_event_open(source, kinds[i % 4], 0x2000, 0);
    }
    for (int i = 0; i < 8; ++i) bios_event_enable(g_card_events[i]);
    card_start();
    bios_card_install();
}

void cards_stop(void) {
    card_stop();
    for (int i = 0; i < 8; ++i) bios_event_disable(g_card_events[i]);
    for (int i = 0; i < 8; ++i) bios_event_close(g_card_events[i]);
}

static void drain(int type) {
    for (int i = 0; i < 4; ++i) bios_event_poll(g_card_events[type + i]);
}

static int wait_event(int type) {
    for (int poll = 0; poll < 3000000; ++poll) {
        for (int i = 0; i < 4; ++i) {
            if (bios_event_poll(g_card_events[type + i])) return i;
        }
    }
    return TIMEOUT;
}

void drain_files(void) { drain(FILE_EVENT); }
void drain_sectors(void) { drain(SECTOR_EVENT); }
int32_t wait_file(void) { return wait_event(FILE_EVENT); }
int32_t wait_sector(void) { return wait_event(SECTOR_EVENT); }

static int refresh(int32_t channel) {
    drain_sectors();
    card_clear(channel);
    if (wait_sector()) return -1;
    drain_files();
    bios_card_load(channel);
    return wait_file();
}

static int has_header(int32_t channel) {
    struct port_room room = port_room_begin();
    uint8_t *sector = port_room_for(&room, 128);
    memset(sector, 0, 128);
    drain_sectors();
    bios_card_allow();
    bios_sector(channel, 0, sector);
    int valid = !wait_sector() && sector[0] == 'M' && sector[1] == 'C';
    port_room_end(&room);
    return valid;
}

int32_t card_probe(int32_t slot) {
    int channel = slot * 16;
    for (int retry = 0; retry < 10; ++retry) {
        drain_files();
        bios_card_info(channel);
        int event = wait_file();
        if (!event) return -2;     /* present, unchanged */
        if (event != SLOT_CHANGE) return -1;
        event = refresh(channel);
        if (!event) return !has_header(channel);
        if (event == SLOT_CHANGE) return 1;
    }
    return -1;
}

int32_t card_format(int32_t slot) {
    if (bios_format(ADDRESS(g_device_paths[slot])) != 1) return -1;
    return refresh(slot * 16) ? -1 : 0;
}

int32_t card_exists(ref name) {
    int fd = bios_open(name, 0x8001);
    if (fd == -1) return 0;
    bios_close(fd);
    return 1;
}

uint32_t card_space(int32_t slot) {
    struct directory_entry file = {0};
    uint32_t remaining = 15 * 8192;
    for (ref entry = bios_first(ADDRESS(g_card_pattern[slot]), &file); entry; entry = bios_next(&file))
        remaining -= file.size;
    return remaining;
}

int32_t card_slot(ref name) {
    return strncmp(AT(const char, name), g_device_paths[0], 5) != 0;
}

static int prepare_transfer(ref name) {
    int slot = card_slot(name);
    drain_files();
    bios_card_wait(slot);
    return slot;
}

static uint16_t byte_sum(ref address, int bytes) {
    const uint8_t *p = AT(const uint8_t, address);
    uint16_t total = 0;
    for (int i = 0; i < bytes; ++i) total += p[i];
    return total;
}

int32_t card_read(ref name, ref data, int32_t bytes) {
    int fd = bios_open(name, 0x8001);
    if (fd == -1) return -1;
    int result = -1;
    int slot = prepare_transfer(name);
    struct port_room room = port_room_begin();
    uint8_t *sector = port_room_for(&room, 128);
    ref buffer = 0;
    uint32_t length = ((uint32_t)bytes + 127) & 0xff80;
    if (bios_read(fd, ADDRESS(sector), 128) < 0) goto finish;
    bios_card_wait(slot);
    if (sector[0] != 'S' || sector[1] != 'C' || (uint32_t)bytes > length) goto finish;
    buffer = bios_malloc(length);
    if (!buffer || bios_seek(fd, 512, 0) < 0) goto finish;
    bios_card_wait(slot);
    if (bios_read(fd, buffer, length) < 0) goto finish;
    bios_card_wait(slot);
    memcpy(AT(void, data), AT(const void, buffer), bytes);
    bios_free(buffer);
    buffer = 0;
    if (bios_seek(fd, 512 + length, 0) < 0) goto finish;
    bios_card_wait(slot);
    if (bios_read(fd, ADDRESS(sector), 128) < 0) goto finish;
    bios_card_wait(slot);
    if (byte_sum(data, bytes) == (sector[0] | sector[1] << 8)) result = 0;
finish:
    if (buffer) bios_free(buffer);
    bios_close(fd);
    port_room_end(&room);
    return result;
}

int32_t card_write(ref name, struct icon *icon, ref data, int32_t bytes) {
    if (bytes < 0 || bytes > 0x1ff80) return -1;
    uint32_t length = (bytes + 127u) & ~127u;
    icon->magic[0] = 'S';
    icon->magic[1] = 'C';
    icon->blocks = (uint8_t)((length + 512 + 128 + 8191) / 8192);
    if (icon->type == 17) memcpy(icon->frames + 128, icon->frames, 128);
    if (icon->type == 17 || icon->type == 18) memcpy(icon->frames + 256, icon->frames + 128, 128);
    uint16_t sum = byte_sum(data, bytes);

    bios_remove(name);
    int fd = bios_open(name, (uint32_t)icon->blocks << 16 | 0x200);
    if (fd < 0) return -1;
    bios_close(fd);
    fd = bios_open(name, 0x8002);
    if (fd < 0) return -1;
    int result = -1;
    int slot = prepare_transfer(name);
    struct port_room room = port_room_begin();
    uint8_t *trailer = port_room_for(&room, 128);
    if (bios_write(fd, ADDRESS(icon), 512) < 0) goto finish;
    bios_card_wait(slot);
    if (bios_seek(fd, 512, 0) < 0) goto finish;
    bios_card_wait(slot);
    if (bios_write(fd, data, length) < 0) goto finish;
    bios_card_wait(slot);
    if (bios_seek(fd, 512 + length, 0) < 0) goto finish;
    bios_card_wait(slot);
    memset(trailer, 0, 128);
    trailer[0] = (uint8_t)sum;
    trailer[1] = (uint8_t)(sum >> 8);
    if (bios_write(fd, ADDRESS(trailer), 128) < 0) goto finish;
    bios_card_wait(slot);
    result = 0;
finish:
    bios_close(fd);
    port_room_end(&room);
    return result;
}
