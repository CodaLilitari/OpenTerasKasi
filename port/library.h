/* US library entry points used by the C port. Attribute layouts follow the native
 * psyq-recomp routines in runtime/libspu.c. A ref points into the game's RAM. */
#ifndef OTK_PORT_LIBRARY_H
#define OTK_PORT_LIBRARY_H
#include "port.h"
#include "psyq.h"

struct spu_voice {
    uint32_t voices, fields;
    int16_t left, right, left_mode, right_mode, pad_current[2];
    uint16_t pitch, note, root, pad_envelope;
    uint32_t start, loop;
    int32_t attack_mode, sustain_mode, release_mode;
    uint16_t attack, decay, sustain, release, level, adsr1, adsr2, pad_end;
};
struct spu_common {
    uint32_t fields;
    int16_t left, right, left_mode, right_mode, pad_current[2];
    int16_t cd_left, cd_right;
    int32_t cd_reverb, cd_mix;
    int16_t external_left, external_right;
    int32_t external_reverb, external_mix;
};

/* 8006cbe4 */ int32_t VSync(int32_t count);
/* 80066928 */ void SpuQuit(void);
/* 800669a4 */ int32_t SpuSetReverb(int32_t on);
/* 80066b80 */ uint32_t SpuSetReverbVoice(int32_t on, uint32_t mask);
/* 80066dac */ void SpuSetKey(int32_t on, uint32_t mask);
/* 80066fb0 */ void SpuSetKeyOnWithAttr(const struct spu_voice *voice);
/* 80066fe4 */ int32_t SpuGetKeyStatus(uint32_t mask);
/* 80067078 */ uint32_t SpuWrite(ref source, uint32_t bytes);
/* 800670d8 */ uint32_t SpuSetTransferStartAddr(uint32_t address);
/* 8006712c */ int32_t SpuSetTransferMode(int32_t mode);
/* 80067160 */ int32_t SpuIsTransferCompleted(int32_t wait);
/* 80067208 */ void SpuSetCommonAttr(const struct spu_common *attr);
/* 8006759c */ void SpuSetVoiceAttr(const struct spu_voice *voice);

DATA(80091584, int32_t g_started)
DATA(80091fac, int32_t g_cd_debug)
DATA(80092044, ref g_cd_events[7])
DATA(800924f0, uint32_t g_dct_limit)
DATA(800ac0e8, uint32_t g_legacy_buttons)
DATA(800bf2c8, int32_t g_pad_mode)

/* 80065aec */ void runtime_start(void);
/* 80065bc4 */ void audio_start(void);
/* 800680e4 */ int32_t CdInit(void);
/* 80068378 */ ref CdSyncCallback(ref callback);
/* 8006bd20 */ uint32_t DecDCTvlcSize(uint32_t size);
/* 8006bd40 */ int32_t DecDCTvlc(ref frame, ref codes);
/* 8006c9f4 */ int32_t InitPAD(ref first, int32_t first_size, ref second, int32_t second_size);
/* 8006ca5c */ int32_t StartPAD(void);
/* 8006cb24 */ void PadInit(int32_t mode);
/* 8006cdd8 */ int32_t ResetCallback(void);
/* 8006e4f0 */ int32_t ResetGraph(int32_t mode);
/* 8006e760 */ int32_t SetGraphDebug(int32_t level);

/* 800684e0 */ int32_t CdControlF(int32_t command, ref parameter);
/* 8006a42c */ int32_t CdRead(int32_t sectors, ref buffer, int32_t mode);
/* 8006a534 */ int32_t CdReadSync(int32_t mode, uint8_t result[8]);
/* 8006e990 */ int32_t DrawSync(int32_t mode);
/* 8006eb24 */ int32_t ClearImage(const struct psyq_rect *area, uint32_t red, uint32_t green, uint32_t blue);
/* 8006ec54 */ int32_t TransferImage(const struct psyq_rect *area, const uint16_t *pixels);
/* 8006ecb8 */ int32_t StoreImage(const struct psyq_rect *area, uint16_t *pixels);
/* 8006ed1c */ int32_t MoveImage(const struct psyq_rect *area, int32_t x, int32_t y);
/* 8006ee98 */ ref ClearOTagR(ref table, int32_t count);
static inline int32_t LoadImage(ref area, ref pixels) {
    return TransferImage(port_at(area), port_at(pixels));
}

/* 800683a8 */ int32_t CdControl(int32_t command, ref parameter, uint8_t result[8]);
/* 80068750 */ int32_t CdMix(const uint8_t gain[4]);
/* 80067e6c */ void StSetRing(ref ring, uint32_t sectors);
/* 8006a618 */ int32_t CdRead2(int32_t mode);
/* 8006a6cc */ void StClearRing(void);
/* 8006a72c */ void StUnSetRing(void);
/* 8006a874 */ void StSetStream(uint32_t mode, int32_t first, int32_t last, ref started, ref ended);
/* 8006a8fc */ int32_t StFreeRing(ref frame);
/* 8006a9f8 */ int32_t StGetNext(ref *frame, ref *head);
/* 8006aabc */ void StSetMask(int32_t mask, int32_t first, int32_t last);
/* 8006aadc */ void StCdInterrupt(void);
/* 8006b63c */ void DecDCTReset(int32_t mode);
/* 8006b76c */ void DecDCTin(ref codes, int32_t mode);
/* 8006b828 */ int32_t DecDCToutSync(int32_t mode);
/* 8006b848 */ ref DecDCTinCallback(ref callback);
/* 8006b86c */ ref DecDCToutCallback(ref callback);
/* 8006b7e8 */ int32_t DecDCTout(ref strip, int32_t words);
/* 8006ce68 */ ref VSyncCallback(ref callback);
/* 8006e898 */ ref DrawSyncCallback(ref callback);
/* 8006e8f4 */ void SetDispMask(int32_t on);
/* 8006f1dc */ ref PutDispEnv(ref display);

/* 800682b8 */ int32_t CdSetDebug(int32_t level);
/* 80067e9c */ int32_t CdGetToc(ref positions);
/* 80068390 */ ref CdDataCallback(ref callback);
/* 80068304 */ ref CdIntstr(int32_t code);
/* 800687dc */ ref CdIntToPos(int32_t sector, uint8_t position[3]);
/* 800688e0 */ int32_t CdPosToInt(const uint8_t position[3]);
/* 8006860c */ int32_t CdControlB(int32_t command, const uint8_t *parameter, uint8_t result[8]);
/* 800749dc A0:3F */ int32_t bios_print(ref format, ref text);
/* 800748ac B0:38 */ void bios_exit(int32_t status);
/* 8007497c A0:2F */ int32_t bios_rand(void);
/* 8007498c A0:30 */ void bios_seed(uint32_t seed);
/* 800749ac A0:33 */ ref bios_malloc(uint32_t size);
/* 800749bc A0:34 */ void bios_free(ref address);
/* 800749cc A0:37 */ ref bios_calloc(uint32_t count, uint32_t size);
/* 8006c814 */ int32_t SetRCnt(uint32_t id, int32_t target, int32_t mode);
/* 8006c8b4 */ uint32_t GetRCnt(uint32_t id);
/* 8006c8ec */ int32_t StartRCnt(uint32_t id);
HOST(800748ec, strcat)
HOST(800748fc, strncat)
HOST(8007490c, strcmp)
HOST(8007491c, strncmp)
HOST(8007492c, strcpy)
HOST(8007493c, strncpy)
HOST(8007494c, strlen)
HOST(8007495c, memcpy)
HOST(8007496c, memset)
/* Memory card BIOS calls. Files refer only to runtime-supplied virtual cards. */
struct directory_entry {
    char name[20];
    uint32_t attributes, size, next, head;
    uint8_t tag[4];
};
/* 8006c6f4 A0:70 */ void bios_card_install(void);
/* 8006c714 B0:08 */ int32_t bios_event_open(uint32_t kind, int32_t mask, int32_t mode, ref callback);
/* 8006c724 B0:09 */ void bios_event_close(int32_t event);
/* 8006c734 B0:0B */ int32_t bios_event_poll(int32_t event);
/* 8006c744 B0:0C */ void bios_event_enable(int32_t event);
/* 8006c754 B0:0D */ void bios_event_disable(int32_t event);
/* 8006c784 B0:32 */ int32_t bios_open(ref name, uint32_t mode);
/* 8006c794 B0:33 */ int32_t bios_seek(int32_t fd, uint32_t offset, int32_t origin);
/* 8006c7a4 B0:34 */ int32_t bios_read(int32_t fd, ref buffer, uint32_t bytes);
/* 8006c7b4 B0:35 */ int32_t bios_write(int32_t fd, ref buffer, uint32_t bytes);
/* 8006c7c4 B0:36 */ void bios_close(int32_t fd);
/* 8006c7d4 B0:41 */ int32_t bios_format(ref name);
/* 8006c7e4 B0:42 */ ref bios_first(ref pattern, struct directory_entry *entry);
/* 8006c7f4 B0:43 */ ref bios_next(struct directory_entry *entry);
/* 8006c804 B0:45 */ void bios_remove(ref name);
/* 8007499c A0:31 */ void bios_sort(ref base, uint32_t count, uint32_t size, ref compare);
/* 80075cbc A0:AB */ void bios_card_info(int32_t channel);
/* 80075ccc A0:AC */ void bios_card_load(int32_t channel);
/* 80075cdc B0:4F */ void bios_sector(int32_t channel, int32_t index, uint8_t sector[128]);
/* 80075cec B0:50 */ void bios_card_allow(void);
/* 80075cfc B0:5D */ void bios_card_wait(int32_t slot);
/* 80075d0c */ void card_clear(int32_t channel);
/* 80075d54 */ void card_init(int32_t on);
/* 80075da8 */ void card_start(void);
/* 80075de0 */ void card_stop(void);
#endif
