/* Session results, memory-card records and the survival high scores. */
#ifndef OTK_PORT_RECORDS_H
#define OTK_PORT_RECORDS_H
#include "rounds.h"

struct ranking { int32_t key; int16_t who, pad; };
DATA(8008fd30, ref g_ranks[13])
DATA(800ab2e0, int32_t g_new_rank)
DATA(800ab2e4, int32_t g_initial)
DATA(800ab2e8, int32_t g_stats_page)
DATA(800ab710, int32_t g_stats_letters)
DATA(800ab718, int32_t g_old_letters)
DATA(800ab73c, int32_t g_pick_total)
DATA(800ab768, int32_t g_rank_count)
DATA(800ab7b8, int32_t g_slide_stats)
DATA(800ab82c, int32_t g_page_time)
/* One halfword every eight bytes, ending just before the display buffers. */
DATA(800b195c, int16_t g_result_rows[49])
DATA(800b5aa8, struct ranking g_popularity[13])
DATA(800b5b10, struct ranking g_rates[13])

GONE(800547b4, "Returns immediately with no effect")
/* 800547bc */ int32_t compare_rank(const struct ranking *first, const struct ranking *second);
/* 800547cc */ void record_survival(void);
/* 80054994 */ void ranks_collect(void);
/* 80054c90 */ int32_t statistics(int32_t slide, ref unused, uint32_t a, uint32_t b);
/* 8005d970 */ void show_results(int32_t automatic);
/* 8005e1d0 */ int32_t show_popularity(int32_t automatic);
/* 8005e5fc */ int32_t show_rates(int32_t automatic);
/* 8005ea48 */ int32_t show_survival(int32_t automatic);
/* 80060bb8 */ int32_t stats_view(ref callback, int32_t automatic);
int auto_records(int page);
#endif
