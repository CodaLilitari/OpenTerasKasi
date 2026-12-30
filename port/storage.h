/* The game's four work areas, binary reader and intrusive lists. */
#ifndef OTK_PORT_STORAGE_H
#define OTK_PORT_STORAGE_H
#include "port.h"

struct pool {
    ref start;
    uint32_t size, left, allocated, reserved;
};
struct chain { ref first, last; };
DATA(80076060, struct pool g_pools[4])
DATA(800aae0c, uint32_t g_workspace_left)
DATA(800aae10, uint32_t g_reserved)
DATA(800aae14, uint32_t g_extra_bytes)
DATA(800aae18, int32_t g_pool)          // 0 to 3
DATA(800ab778, uint32_t g_bytes_left)
DATA(800ab834, uint32_t g_heap_bytes)
DATA(800ab854, ref g_cursor)

/* 8001cf94 */ void pool_open(ref start, uint32_t kib, int32_t area);  // area: 0 to 3
/* 8001d008 */ void pool_clear(int32_t area);  // area: 0 to 3
/* 8001d048 */ ref pool_allocate(uint32_t count, uint32_t bytes, int32_t area);  // area: 0 to 3
/* 8001d144 */ ref pool_take_rest(uint32_t *size, int32_t area);  // area: 0 to 3
/* 8001d23c */ void pool_select(int32_t area);  // area: 0 to 3
/* 8001d248 */ ref allocate(uint32_t count, uint32_t bytes);
/* 8001d348 */ uint32_t pool_available(void);
/* 8001d37c */ ref workspace_allocate(uint32_t count, uint32_t bytes);
/* 8001d468 */ void workspace_reset(void);
/* 8001d4e4 */ void heap_probe(void);
/* 8001d654 */ void heap_release(ref block);
/* 8001d824 */ void game_abort(void);

/* 8001d554 */ void reader_start(ref cursor, uint32_t length);
/* 8001d564 */ ref reader_position(void);
/* 8001d570 */ void reader_skip(int32_t bytes);
/* 8001d590 */ int32_t reader_byte(void);
/* 8001d5c4 */ int32_t reader_short(void);
/* 8001d600 */ int32_t reader_word(void);
/* 8001d634 */ void reader_back(void);

/* 8001d890 */ void chain_empty(struct chain *list);
/* 8001d89c */ int32_t chain_is_empty(const struct chain *list);
/* 8001d8a8 */ void chain_append(struct chain *list, ref item);
/* 8001d8e8 */ void chain_prepend(struct chain *list, ref item);
/* 8001d924 */ ref chain_pop_back(struct chain *list);
/* 8001d9a4 */ ref chain_pop(struct chain *list);
/* 8001d9e8 */ ref chain_detach(struct chain *list, ref item);

#endif
