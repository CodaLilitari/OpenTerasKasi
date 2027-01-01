/* OpenTerasKasi: the roster's sounds, played beside the game's own.
 *
 * A console has room for about 100 KB of compressed sound a fighter. The port plays Jedi Knight's recordings as
 * they are, from its own memory (psx_sound_play). tools/jk_roster/sounds.py writes sounds.bin, "OSND" version 1:
 * a table and 16-bit samples. A slot below 128 stands in for that sound of the fighter's own bank (f_80052258's
 * banks 2 and 3); those from 128 on are for src/roster_shots.c. An arena's file has only those, for src/roster_arenas.c.
 */
#include "roster_sounds.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "devices.h"
#include "guest.h"

enum {
    ADDR_LOUDNESS  = 0x80019CA4u,       /* s32[9]: the steps of the effects' volume in the options */
    ADDR_STEP      = 0x800BEF62u,       /* u8: the step that is set */
    ADDR_STEREO    = 0x800BEF5Bu,       /* u8 */

    FILE_MAGIC     = 0x444E534Fu,       /* "OSND" */
    FILE_VERSION   = 1u,
    HEADER_BYTES   = 16u,
    ENTRY_BYTES    = 24u,
    MAX_SOUNDS     = 256u,
    OWN            = 128u,
    VOCALS         = 8u,
    FILE_MAX       = 64u << 20,
};

typedef struct sound { uint32_t slot, rate, frames, volume, at, variants; } sound;
typedef struct side_sounds {
    uint8_t *file;
    uint32_t count;
    uint8_t turn[MAX_SOUNDS];       /* one rotation per group, local to this fighter or arena */
    uint64_t vocal_frame[VOCALS];    /* one-based so that frame zero is audible */
    sound sounds[MAX_SOUNDS];
} side_sounds;
static side_sounds sides[3];
static int trace_audio;

void motk_sounds_trace(int enabled) { trace_audio = enabled; }

/* Record what actually reaches the mixer. Rows count from zero within a
 * slot, including the ambient loops, so no filenames or PCM are logged. */
static int start_sound(const side_sounds *s, const sound *o, uint32_t take, int left, int right, int loop) {
    const int16_t *pcm = (const int16_t *)(const void *)(s->file + o->at);
    int handle = psx_sound_play(pcm, o->frames, 1, o->rate, left, right, loop);
    if (trace_audio)
        fprintf(stderr, "roster-audio play frame=%llu side=%u slot=%u take=%u rate=%u samples=%u left=%d right=%d loop=%d handle=%d\n",
                (unsigned long long)psx_frames, (unsigned)(s - sides), o->slot, take, o->rate, o->frames,
                left, right, loop, handle);
    return handle;
}

enum { ROUNDS = 4 };
static struct { int sound; int32_t loud; } rounds[ROUNDS];

static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static int read_sounds(side_sounds *s, size_t size) {
    const uint8_t *f = s->file;
    if (size < HEADER_BYTES || le32(f) != FILE_MAGIC || le32(f + 4) != FILE_VERSION || le32(f + 8) != size) return 0;
    uint32_t count = le32(f + 12);
    if (count > MAX_SOUNDS || HEADER_BYTES + count * ENTRY_BYTES > size) return 0;
    for (uint32_t i = 0; i < count; i++) {
        const uint8_t *p = f + HEADER_BYTES + i * ENTRY_BYTES;
        sound *o = &s->sounds[i];
        *o = (sound){le32(p), le32(p + 4), le32(p + 8), le32(p + 12), le32(p + 16), le32(p + 20)};
        if (!o->rate || !o->frames || o->volume > 1024u || (o->at & 1u) ||
            o->at < HEADER_BYTES + count * ENTRY_BYTES || o->at > size || o->frames > (size - o->at) / 2u ||
            !o->variants || o->variants > count - i) return 0;
        /* OSND v1 counts remaining takes down to 1. Do not let a damaged
         * bank route a grunt to the next slot or read past the table. */
        if (i && o[-1].variants > 1) {
            if (o[-1].slot != o->slot || o[-1].variants != o->variants + 1u) return 0;
        } else {
            for (uint32_t k = 0; k < i; ++k)
                if (s->sounds[k].slot == o->slot) return 0;
        }
    }
    s->count = count;
    return 1;
}

void motk_sounds_load(int side, const char *path) {
    side_sounds *s = &sides[side];
    psx_sound_silence();                                /* none may outlive its samples */
    memset(rounds, 0, sizeof rounds);
    free(s->file);
    memset(s, 0, sizeof *s);
    if (!path) return;
    FILE *fp = fopen(path, "rb");
    if (!fp) return;
    long size = 0;
    if (fseek(fp, 0, SEEK_END) == 0 && (size = ftell(fp)) > 0 && size <= (long)FILE_MAX && fseek(fp, 0, SEEK_SET) == 0 &&
        (s->file = malloc((size_t)size)) != NULL && fread(s->file, 1, (size_t)size, fp) != (size_t)size) {
        free(s->file);
        s->file = NULL;
    }
    fclose(fp);
    if (!s->file) return;
    if (!read_sounds(s, (size_t)size)) {
        fprintf(stderr, "roster: %s has no sounds that this version can use\n", path);
        free(s->file);
        memset(s, 0, sizeof *s);
    }
}

/* The game's own sum: the sound's volume, less what the caller takes off, by the step in the options. */
static int32_t loudness(const sound *o, int32_t less) {
    uint32_t step = guest_u8(ADDR_STEP);
    int32_t loud = (0x80 - less) * (int32_t)o->volume >> 7;
    return guest_s32(ADDR_LOUDNESS + 4u * (step < 9u ? step : 8u)) * loud >> 7;
}

static int play(side_sounds *s, uint32_t slot, int32_t pan, int32_t less) {
    for (uint32_t i = 0; i < s->count; i++) {
        const sound *o = &s->sounds[i];
        if (o->slot != slot) continue;
        /* A saber swing and its grunt often arrive together. Sharing a
         * counter would skip the same takes on every attack. */
        uint32_t turn = s->turn[i];
        s->turn[i] = (uint8_t)(turn + 1u == o->variants ? 0 : turn + 1u);
        o += turn;
        int32_t loud = loudness(o, less);
        if (loud <= 0) return 1;
        int32_t left = loud, right = loud;
        if (guest_u8(ADDR_STEREO)) {
            if (pan < 0) right += pan;
            else left -= pan;
        }
        (void)start_sound(s, o, turn, left, right, 0);
        return 1;
    }
    return 0;
}

void motk_sounds_play(unsigned side, int32_t number) {
    if (number >= 0) (void)play(&sides[side & 1u], OWN + (uint32_t)number, 0, 0);
}

int motk_sounds_instead(unsigned side, uint32_t slot, int32_t pan, int32_t less) {
    if (slot >= OWN) return 0;
    side_sounds *s = &sides[side & 1u];
    /* A projectile and the hit response can ask for pain 1 and pain 2
     * (or the same one twice) on one tick. Keep the first take, including
     * its pan, and do not advance the other slot's rotation. */
    uint32_t voice = slot == 4 ? 3 : slot;
    if (voice < VOCALS && s->vocal_frame[voice] == psx_frames + 1) return 1;
    if (!play(s, slot, pan, less)) {
        /* Returning zero asks the game for its original sound. The request alone cannot tell us it played. */
        if (trace_audio && s->count)
            fprintf(stderr, "roster-audio fallback frame=%llu side=%u slot=%u\n",
                    (unsigned long long)psx_frames, side & 1u, slot);
        return 0;
    }
    if (voice < VOCALS) s->vocal_frame[voice] = psx_frames + 1;
    return 1;
}

void motk_sounds_around(uint32_t count) {
    const side_sounds *s = &sides[ARENA_SOUNDS];
    for (uint32_t i = 0; i < ROUNDS; i++) {
        const sound *o = NULL;
        for (uint32_t k = 0; i < count && !o && k < s->count; k++)
            if (s->sounds[k].slot == OWN + i) o = &s->sounds[k];
        int32_t loud = o ? loudness(o, 0) : 0;
        if (loud <= 0) {
            if (rounds[i].sound) psx_sound_stop(rounds[i].sound);
            rounds[i].sound = 0;
        } else if (!rounds[i].sound || !psx_sound_playing(rounds[i].sound)) {
            rounds[i].sound = start_sound(s, o, 0, loud, loud, 1);
        } else if (loud != rounds[i].loud) {
            psx_sound_volume(rounds[i].sound, loud, loud);
        }
        rounds[i].loud = loud;
    }
}

void motk_sounds_somewhere(int32_t number, int32_t pan, int32_t less) {
    if (number >= 0) (void)play(&sides[ARENA_SOUNDS], OWN + (uint32_t)number, pan, less);
}
