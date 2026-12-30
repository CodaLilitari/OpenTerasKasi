/* Allocation and binary input for fighter and arena data. */
#include "storage.h"
#include "archive.h"
#include "library.h"
#include "port_names.h"

enum { WORKSPACE = 0x7b800, SENTINEL = 105 };

void game_abort(void) { bios_exit(1); }

void pool_open(ref start, uint32_t kib, int32_t area) {
    struct pool *pool = &g_pools[area];
    if (pool->start) {
        bios_exit(1);
        return;
    }
    pool->start = start;
    pool->size = pool->left = kib << 10;
    pool->allocated = 0;
}

void pool_clear(int32_t area) {
    g_pools[area].left = g_pools[area].size;
    g_pools[area].allocated = 0;
}

void pool_select(int32_t area) { g_pool = area; }

static ref take(struct pool *pool, uint32_t bytes) {
    ref block = pool->start + pool->size - pool->left;
    if (bytes) memset(AT(void, block), 0, bytes);
    pool->left -= bytes;
    return block;
}

/* Reserves one extra word and rounds upwards to a multiple of eight.
 * Taking the very last byte is reserved for pool_take_rest. */
ref pool_allocate(uint32_t count, uint32_t bytes, int32_t area) {
    uint32_t charge = (bytes * count + 11u) & ~7u;
    struct pool *pool = &g_pools[area];
    pool->allocated += charge;
    if (charge >= pool->left) {
        game_abort();
        bios_exit(1);
        return 0;
    }
    return take(pool, charge);
}

ref allocate(uint32_t count, uint32_t bytes) {
    return pool_allocate(count, bytes, g_pool);
}

ref pool_take_rest(uint32_t *size, int32_t area) {
    struct pool *pool = &g_pools[area];
    uint32_t bytes = pool->left;
    if (bytes & 7u) bytes = (int32_t)bytes / 8 * 8u + 8u;
    *size = bytes;
    pool->allocated += bytes;
    return take(pool, bytes);
}

uint32_t pool_available(void) {
    uint32_t sum = 0;
    for (int i = 0; i < 4; ++i) sum += g_pools[i].left;
    return sum;
}

void workspace_reset(void) {
    if (g_reserved) {
        g_workspace_left = WORKSPACE - g_reserved;
        g_heap_bytes = 0;
    } else {
        g_reserved = WORKSPACE - g_workspace_left;
    }
    g_pools[0].start = g_load_memory;
    g_pools[0].size = WORKSPACE - g_reserved;
    pool_clear(0);
}

/* Older, single-workspace allocation path. The last word holds a guard. */
ref workspace_allocate(uint32_t count, uint32_t bytes) {
    uint32_t size = count * bytes + 4u;
    struct pool *pool = &g_pools[0];
    pool->allocated += size;
    ref result;
    if (size < pool->left) {
        result = pool->start + WORKSPACE - pool->left;
        memset(AT(void, result), 0, size);
        pool->left -= size;
    } else {
        result = bios_calloc(1, size);
        if (!result) {
            game_abort();
            bios_exit(1);
            return 0;
        }
        g_extra_bytes += size;
    }
    *AT(uint8_t, result + size - 4u) = SENTINEL;
    return result;
}

void heap_probe(void) {
    for (int i = 1; i < 250; ++i) {
        ref p = bios_calloc(1, i * 16384u);
        if (!p) break;
        bios_free(p);
    }
}

void heap_release(ref block) {
    uint32_t size = *AT(uint32_t, block - 4u);
    g_heap_bytes -= size;
    if (*AT(uint8_t, block + size - 4u) != SENTINEL) game_abort();
    bios_free(block);
}

void reader_start(ref cursor, uint32_t length) {
    g_bytes_left = length;
    g_cursor = cursor;
}

ref reader_position(void) { return g_cursor; }
void reader_skip(int32_t bytes) {
    g_bytes_left -= (uint32_t)bytes;
    g_cursor += (uint32_t)bytes;
}

int32_t reader_byte(void) {
    /* Only the byte reader treats the final byte as an end marker. */
    if ((int32_t)--g_bytes_left <= 0) return 255;
    return *AT(uint8_t, g_cursor++);
}

int32_t reader_short(void) {
    if (g_bytes_left < 2) return -1;
    g_bytes_left -= 2;
    int16_t value;
    memcpy(&value, AT(void, g_cursor), 2);
    g_cursor += 2;
    return value;
}

int32_t reader_word(void) {
    if (g_bytes_left < 4) return -1;
    g_bytes_left -= 4;
    int32_t value;
    memcpy(&value, AT(void, g_cursor), 4);
    g_cursor += 4;
    return value;
}

void reader_back(void) { reader_skip(-4); }

/* The first word of an item is the link. */
void chain_empty(struct chain *list) { list->last = list->first = 0; }
int32_t chain_is_empty(const struct chain *list) { return !list->first; }

void chain_append(struct chain *list, ref item) {
    if (!list->first) list->first = item;
    if (list->last) *AT(ref, list->last) = item;
    *AT(ref, item) = 0;
    list->last = item;
}

void chain_prepend(struct chain *list, ref item) {
    if (!list->last) list->last = item;
    ref first = list->first;
    list->first = item;
    if (first) *AT(ref, item) = first;
}

ref chain_pop(struct chain *list) {
    ref item = list->first;
    if (item) {
        list->first = *AT(ref, item);
        if (!list->first) list->last = 0;
        *AT(ref, item) = 0;
    }
    return item;
}

ref chain_pop_back(struct chain *list) {
    ref item = list->last;
    if (item && list->first) {
        ref prev = list->first;
        while (*AT(ref, prev) && *AT(ref, *AT(ref, prev))) prev = *AT(ref, prev);
        /* The game only adjusts the tail here. A subsequent append
         * overwrites that item's old link. */
        if (prev == item) chain_empty(list);
        else list->last = prev;
        *AT(ref, item) = 0;
    }
    return item;
}

ref chain_detach(struct chain *list, ref item) {
    if (!list->first) return 0;
    if (item == list->first) return chain_pop(list);
    if (item == list->last) return chain_pop_back(list);
    for (ref prev = list->first; prev; prev = *AT(ref, prev)) {
        if (item && *AT(ref, prev) == item) {
            ref next = *AT(ref, item);
            *AT(ref, item) = 0;
            *AT(ref, prev) = next;
            return item;
        }
    }
    return 0;
}
