/* Masters of Teräs Käsi, US. The game has four sound banks and twelve
 * channels. Each channel owns two SPU voices so a new note can begin on one
 * while the other releases. The bank directories stay on the player's disc. */
#include "sound.h"
#include "library.h"
#include "archive.h"
#include "port_names.h"
#include "roster_api.h"

enum { CHANNELS = 12, ALL_VOICES = 0xffffff, VOLUME = 3, SAMPLE = 0x9c, MIX_BIAS = 48 };

int32_t fighter_sound_count(int32_t code) {
    return g_fighter_sounds[code].count;
}

static ref directory(int32_t bank, int32_t code) {
    if (bank == 0) return ADDRESS_g_resident;
    if (bank == 1) return g_arena_sounds[code].entries;
    return g_fighter_sounds[code].entries;
}

static void upload(int32_t bank, ref address, int32_t bytes) {
    SpuSetTransferMode(0);
    SpuSetTransferStartAddr(g_sound_banks[bank].base);
    SpuWrite(address, bytes);
    while (!SpuIsTransferCompleted(0)) {}
}

void sound_upload(int32_t bank, ref address, int32_t code, int32_t bytes) {
    ref replacement = 0;
#ifndef SPY_REPLAY
    replacement = motk_roster_bank(bank, address, code);
#endif
    g_sound_banks[bank].entries = directory(bank, code);
    upload(bank, address, bytes);
    if (replacement) g_sound_banks[bank].entries = replacement;
}

void sound_load(int32_t bank, const char *filename, int32_t code) {
    int32_t bytes = 0;
    g_sound_banks[bank].entries = directory(bank, code);
    ref address = archive_read(filename, 0, &bytes, 1);
    upload(bank, address, bytes);
}

void sound_set_mode(int32_t mode) { g_sound_mode = mode; }

void sound_init(void) {
    SpuSetReverb(0);
    for (int i = 0; i < CHANNELS; ++i) {
        struct sound_channel *c = &g_channels[i];
        c->active = c->pan = c->level = c->reserved = 0;
        c->sample = c->waiting = c->upper = 0;
    }
    const struct spu_common common = {.fields = VOLUME, .left = 0x3fff, .right = 0x3fff};
    const struct spu_voice envelope = {
        .voices = ALL_VOICES, .fields = 0xff0c, .left_mode = 3, .right_mode = 3,
        .attack_mode = 1, .sustain_mode = 1, .release_mode = 3,
        .attack = 15, .release = 7, .level = 15
    };
    SpuSetCommonAttr(&common);
    SpuSetVoiceAttr(&envelope);
    g_resident_start = 0x1020;
    sound_load(0, g_resident_filename, 0);
    SpuSetReverbVoice(0, ALL_VOICES);
}

void sound_end(void) { SpuQuit(); }

static uint32_t voice_bit(int32_t channel) {
    return 1u << ((channel + CHANNELS * g_channels[channel].upper) & 31u);
}

void sound_mix(int32_t channel, int32_t pan, int32_t level) {
    g_channels[channel].pan = pan;
    g_channels[channel].level = level;
    const struct spu_voice volume = {
        .voices = voice_bit(channel), .fields = VOLUME,
        .left  = level - (g_stereo && pan > 0 ? pan : 0),
        .right = level + (g_stereo && pan < 0 ? pan : 0)
    };
    SpuSetVoiceAttr(&volume);
}

void sound_pan(int32_t channel, int32_t pan) { sound_mix(channel, pan, g_channels[channel].level); }
void sound_volume(int32_t channel, int32_t level) { sound_mix(channel, g_channels[channel].pan, level); }

static void key_on(int32_t channel, uint32_t start, int32_t rate) {
    struct sound_channel *c = &g_channels[channel];
    int32_t level = c->level + MIX_BIAS, pan = c->pan;
    SpuSetKey(0, voice_bit(channel));
    c->upper ^= 1;
    /* Pitch is quantised twice. 22050 and 11025 are common in the banks. */
    int32_t step = rate ? 44100 / rate : 0;
    const struct spu_voice voice = {
        .voices = voice_bit(channel), .fields = SAMPLE, .left_mode = 1, .right_mode = 1,
        .pitch = step ? 4096 / step : 0, .start = start
    };
    SpuSetKeyOnWithAttr(&voice);
    sound_mix(channel, pan, level);
    c->started = VSync(-1);
}

CHECK_WITH(sound_start, "g_raise_pitch=1", "channel=0", "g_channels[0].sample=&g_resident[0]", "g_resident[0].rate=22050")
void sound_start(int32_t channel) {
    const struct sound_channel *c = &g_channels[channel];
    const struct sound_entry *entry = AT(struct sound_entry, c->sample);
    int32_t rate = entry->rate;
    if (g_raise_pitch) rate = (rate * 5) >> 2;
    key_on(channel, c->base + entry->offset, rate);
}

static int choose_channel(int32_t now) {
    int32_t oldest = 0;
    int choice = 0;
    for (int i = 0; i < CHANNELS; i++) {
        if (!g_channels[i].active) return i;
        int32_t age = now - g_channels[i].started;
        if (age > oldest) {
            oldest = age;
            choice = i;
        }
    }
    return choice;
}

CHECK_WITH(sound_play, "g_fight_flags=0x100000", "bank=3", "index=0", "g_sound_banks[3].entries=&g_resident[0]",
           "g_resident[0].volume=128", "g_resident[0].rate=22050", "g_effect_volume=8")
int32_t sound_play(int32_t bank, int32_t index, int32_t pan, int32_t reduction) {
    int32_t route = MOTK_PLAY_ORIGINAL;
#ifndef SPY_REPLAY
    route = motk_roster_sound(bank, index, pan, reduction);
    if (route >= 0) return route;
    if (route == MOTK_PLAY_WINS) index = 49;
#endif
    int32_t now = VSync(-1);
    uint32_t flag = bank == 2 ? 0x80000u : bank == 3 ? 0x100000u : 0;
    g_raise_pitch = index < 8 && (g_fight_flags & flag);
    const struct sound_bank *source = &g_sound_banks[bank];
    ref sample = source->entries + index * sizeof(struct sound_entry);
    int32_t volume = AT(struct sound_entry, sample)->volume;
    int32_t level = g_effect_levels[g_effect_volume] * (((128 - reduction) * volume) >> 7) >> 7;
    if (!level) return -1;

    int32_t channel = choose_channel(now);
    struct sound_channel *c = &g_channels[channel];
    c->active = 1;
    c->pan = pan;
    c->level = level;
    c->reserved = c->waiting = 0;
    c->sample = sample;
    c->base = source->base;
    sound_start(channel);
    return route == MOTK_PLAY_WINS ? -1 : channel;
}

void sound_stop(int32_t channel) {
    SpuSetKey(0, voice_bit(channel));
    g_channels[channel].active = 0;
}

int32_t sound_playing(int32_t channel) { return g_channels[channel].active == 1; }

/* A key can be on with a zero envelope for the frame in which it starts. */
static int still_keyed(int32_t channel) {
    uint32_t bit = voice_bit(channel);
    int32_t now = VSync(-1);
    int32_t status = SpuGetKeyStatus(bit);
    return g_channels[channel].started == now ? status & 1 : status == 1;
}

void sound_stop_all(void) {
    int busy;
    do {
        SpuSetKey(0, ALL_VOICES);
        busy = 0;
        for (int i = 0; i < CHANNELS; ++i) {
            if (still_keyed(i)) busy = 1;
            else g_channels[i].active = 0;
        }
    } while (busy);
}

CHECK_WITH(sound_update, "g_channels[0].active=1", "g_channels[0].waiting=1", "g_channels[0].sample=&g_resident[0]",
           "g_resident[0].rate=22050", "g_loaded_sample=&g_resident[0]", "g_loading_sample=0")
CHECK_WITH(sound_update, "g_loading_sample=&g_resident[1]", "g_channels[0].active=1", "g_channels[0].waiting=1",
           "g_channels[0].sample=&g_resident[0]", "g_loaded_sample=0")
void sound_update(void) {
    if (g_loading_sample && SpuIsTransferCompleted(0)) {
        g_loaded_sample = g_loading_sample;
        g_loading_sample = 0;
    }
    for (int i = 0; i < CHANNELS; i++) {
        struct sound_channel *c = &g_channels[i];
        if (!sound_playing(i)) continue;
        if (!c->waiting) {
            if (!still_keyed(i)) c->active = 0;
        } else if (c->sample == g_loaded_sample) {
            key_on(i, g_stream_start, AT(struct sound_entry, c->sample)->rate);
            c->waiting = 0;
        }
    }
}
