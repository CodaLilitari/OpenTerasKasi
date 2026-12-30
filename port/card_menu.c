/* Memory-card pages. The low nibble picks the page for a slot.
 * The upper bits select a prompt or a result within that page. */
#include "card.h"
#include "options.h"
#include "sound.h"
#include "port_names.h"

enum { LOAD = 2, SAVE = 4, FORMAT = 6, AUTOMATIC = 14 };

static int32_t dialog(unsigned action, unsigned message) {
    return options_page((action + g_slot) | message, 0);
}

static void decline(void) {
    sound_play(0, 19, 0, 0);
}

static void show_result(unsigned action, int result) {
    dialog(action, 0x30u - (uint32_t)result * 16u);
}

static int32_t confirm_overwrite(void) {
    g_choice = 0;
    return options_page(13, 0) == -1;
}

int32_t options_card(void) {
    g_want_auto = g_auto_save;
    g_want_slot = (uint8_t)g_slot;
    sound_play(0, 18, 0, 0);
    options_page(97, 1);
    return 0;
}

int32_t options_autosave(void) {
    if (g_want_auto != g_auto_save) {
        if (g_want_auto) {
            int state = card_status(g_slot);
            g_want_auto = g_auto_save = 1;
            if (!state && !card_load(g_slot) && !confirm_overwrite())
                g_want_auto = g_auto_save = 0;
            if (g_want_auto) g_auto_save = (uint8_t)options_save_auto();
        } else {
            g_auto_save = 0;
        }
    }
    if (g_want_slot != g_slot) {
        g_slot = g_want_slot;
        g_auto_save = 0;
    }
    g_want_auto = g_auto_save;
    return (g_menu_keys & 0x810) != 0;
}

int32_t options_load(void) {
    if (dialog(LOAD, 0x10) == 1) dialog(LOAD, 0x20);
    return 0;
}

int32_t options_save(void) {
    while (dialog(SAVE, 0x10) == 1 && dialog(SAVE, 0x20) == -1) {}
    return 0;
}

static int ready(void) {
    if (++g_card_wait < 3) return 0;
    g_card_wait = 3;
    return 1;
}

int32_t options_format_now(void) {
    if (!ready()) return 0;
    if (card_status(g_slot) < 0) {
        decline();
        dialog(FORMAT, 0x60);
    } else {
        int result = card_format(g_slot);
        g_card_state[g_slot] = result;
        if (result) decline();
        show_result(FORMAT, result);
    }
    return 1;
}

int32_t options_load_now(void) {
    if (!ready()) return 0;
    if (card_status(g_slot) < 0) {
        decline();
        dialog(LOAD, 0x60);
    } else {
        int result = card_load(g_slot);
        if (!result) {
            options_restore();
            g_card_result = 1;
        } else {
            g_auto_save = g_want_auto = g_card_result = 0;
            decline();
        }
        show_result(LOAD, result);
    }
    return 1;
}

static int save_dialog(unsigned action) {
    int state = card_status(g_slot);
    int automatic = action == AUTOMATIC;
    if (state < 0) {
        decline();
        dialog(action, 0x60);
        return 0;
    }
    if (state == 1) {
        decline();
        if (dialog(action, 0x70) != 1) return 0;
        dialog(FORMAT, 0x20);
        if (!automatic) return -1;
    } else if (!automatic && !card_load(g_slot) && !confirm_overwrite()) {
        g_want_auto = 0;
        return 0;
    }
    int result = card_save(g_slot);
    if (result) {
        if (!automatic) g_want_auto = g_auto_save = 0;
        g_card_result = 0;
        decline();
    } else {
        g_no_space = 0;
        g_card_result = 1;
    }
    show_result(action, result);
    return result == 0;
}

int32_t options_save_now(void) {
    if (!ready()) return 0;
    return save_dialog(SAVE) == -1 ? -1 : 1;
}

int32_t options_save_auto(void) { return save_dialog(AUTOMATIC); }
