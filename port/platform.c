/* The US game's startup and library interfaces. No controller buffers,
 * card data or disc addresses come from the host's pointer space. */
#include "library.h"
#include "music.h"
#include "port_names.h"

void runtime_start(void) { g_started = 1; }

void PadInit(int32_t mode) {
    g_pad_mode = mode;
    g_legacy_buttons = UINT32_MAX;
    ResetCallback();
    psyq_pad_init(ADDRESS_g_legacy_buttons);
}

int32_t InitPAD(ref first, int32_t first_size, ref second, int32_t second_size) {
    return psyq_init_pad(first, first_size, second, second_size);
}

int32_t StartPAD(void) { return psyq_start_pad(); }
void card_init(int32_t on) { psyq_init_card(on); }
void card_start(void) { psyq_start_card(); }
void card_stop(void) { psyq_stop_card(); }
void card_clear(int32_t channel) { psyq_card_clear(channel); }

uint32_t DecDCTvlcSize(uint32_t size) {
    uint32_t previous = g_dct_limit;
    g_dct_limit = size ? size : 0xffffff;
    return previous;
}

int32_t DecDCTvlc(ref frame, ref codes) {
    psyq_dec_dct_vlc_block(AT(const uint16_t, frame), AT(uint16_t, codes));
    return 0;
}

/* The game's diagnostic prints the name of an interrupt. Events 0..6
 * have strings in the loaded data. All other values give "none". */
ref CdIntstr(int32_t code) {
    return (uint32_t)code < 7 ? g_cd_events[code] : 0x8001bc9cu;
}

int32_t CdSetDebug(int32_t level) {
    int previous = g_cd_debug;
    g_cd_debug = level;
    return previous;
}

/* Track zero is the lead-out. The drive supplies minutes and seconds
 * in BCD, with a start position for the data track as well as the music. */
int32_t CdGetToc(ref positions) {
    enum { GET_TRACKS = 0x13, GET_START = 0x14 };
    ref saved = CdSyncCallback(0);
    uint8_t result[8] = {0};
    int count = 0;
    if (CdControlB(GET_TRACKS, NULL, result)) {
        count = (result[2] >> 4) * 10 + (result[2] & 15);
        if (count >= 20) count = 0;
        for (int track = 0; count && track <= count; ++track) {
            uint8_t number = (track / 10) * 16 + track % 10;
            if (!CdControlB(GET_START, &number, result)) {
                count = 0;
                break;
            }
            *AT(struct position, positions + 4 * track) =
                (struct position){{result[1], result[2], 0}, 0};
        }
    }
    CdSyncCallback(saved);
    return count;
}
