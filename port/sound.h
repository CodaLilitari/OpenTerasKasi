/* Sound banks and the twelve pairs of alternating hardware voices in the US game. */
#ifndef OTK_PORT_SOUND_H
#define OTK_PORT_SOUND_H
#include "port.h"

struct sound_entry {
    uint32_t offset, bytes;
    int32_t volume, rate;
};
struct sound_directory {
    REF(struct sound_entry) entries;
    int32_t count;
};
struct sound_bank {
    uint32_t base;
    REF(struct sound_entry) entries;
};
struct sound_channel {
    int32_t active, pan, level, reserved;
    REF(struct sound_entry) sample;
    int32_t waiting;
    int32_t started;
    uint32_t upper;                   // 0 to 1
    uint32_t base;
};

DATA(80019c80, char g_resident_filename[36])
DATA(80019ca4, int32_t g_effect_levels[9])
DATA(8008ce54, struct sound_entry g_resident[64])
DATA(8008d254, struct sound_directory g_fighter_sounds[64])
DATA(8008d454, struct sound_directory g_arena_sounds[9])
DATA(8008d49c, struct sound_bank g_sound_banks[4])
DATA(800ab2ac, REF(struct sound_entry) g_loaded_sample)
DATA(800ab2b0, REF(struct sound_entry) g_loading_sample)
DATA(800ab2bc, int32_t g_raise_pitch)
DATA(800ab2c0, int32_t g_sound_mode)
DATA(800ab670, uint32_t g_resident_start)
DATA(800ab678, uint32_t g_stream_start)
DATA(800ac2a0, uint32_t g_fight_flags)
DATA(800baae8, struct sound_channel g_channels[12])
DATA(800bef5b, uint8_t g_stereo)              // 0 to 1
DATA(800bef62, uint8_t g_effect_volume)      // 0 to 8

/* 80051c5c */ int32_t fighter_sound_count(int32_t code);  // code: 0 to 63
/* 80051c74 */ void sound_start(int32_t channel);  // channel: 0 to 11
/* 80051e34 */ void sound_mix(int32_t channel, int32_t pan, int32_t level);  // channel: 0 to 11
/* 80051ef0 */ void sound_load(int32_t bank, const char *filename, int32_t code);  // bank: 0 to 3
/* 80051fd4 */ void sound_upload(int32_t bank, ref address, int32_t code, int32_t bytes);  // bank: 0 to 3
/* 800520ac */ void sound_set_mode(int32_t mode);
/* 800520b8 */ void sound_init(void);
/* 80052238 */ void sound_end(void);
/* 80052258 */ int32_t sound_play(int32_t bank, int32_t index, int32_t pan, int32_t reduction);  // bank: 0 to 3
/* 8005246c */ void sound_pan(int32_t channel, int32_t pan);  // channel: 0 to 11
/* 80052538 */ void sound_volume(int32_t channel, int32_t level);  // channel: 0 to 11
/* 80052600 */ void sound_stop(int32_t channel);  // channel: 0 to 11
/* 80052668 */ void sound_stop_all(void);
/* 80052760 */ int32_t sound_playing(int32_t channel);  // channel: 0 to 11
/* 80052788 */ void sound_update(void);

GONE(80052a20, "Unused empty return following the sound driver")
GONE(80052a28, "Unused empty return following the sound driver")
GONE(80052a30, "Unused empty return following the sound driver")
GONE(80052a38, "Unused empty return following the sound driver")
GONE(80052a40, "Unused empty return following the sound driver")
GONE(80052a48, "Unused empty return following the sound driver")
GONE(80052a50, "Unused empty return following the sound driver")
#endif
