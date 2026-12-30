/* There are two kinds of samples. The first root is absolute, all other
 * samples are deltas. Angles wrap at 4096, root translations wrap at 65536. */
#include <stddef.h>
#include "animation.h"
#include "archive.h"
#include "library.h"
#include "port_names.h"

enum { UNCHANGED = 0x5aa5 };

static int16_t signed_field(uint32_t value, unsigned bits) {
    uint32_t sign = 1u << (bits - 1);
    return (int16_t)(((value & (2 * sign - 1)) ^ sign) - sign);
}

static uint8_t anim_byte(void) {
    /* An empty model actually reads its dummy root at RAM byte zero. */
    ref cursor = g_anim_stream++;
    return cursor ? *AT(const uint8_t, cursor) : *(const uint8_t *)port_ram(0);
}

void joint_read(struct pose *out, int32_t root) {
    uint8_t tag = anim_byte();
    unsigned kind = (tag >> 4) & 7;
    uint64_t value = tag & 15;
    if (kind < 4) {
        out->xyz[0] = out->xyz[1] = out->xyz[2] = 0;
        if (kind) out->xyz[kind - 1] = signed_field((uint32_t)value, 4);
    } else {
        /* The high nibble describes the widths. The low nibble starts a
         * big-endian bit stream. The 9-bit form leaves its last bit unused. */
        static const uint8_t width[] = {4, 7, 9, 12};
        unsigned bits = width[kind - 4];
        unsigned middle = kind == 5 ? 6 : bits;
        for (unsigned n = 0; n < kind - 3; ++n) value = (value << 8) | anim_byte();
        if (kind == 6) value >>= 1;
        out->xyz[0] = signed_field((uint32_t)(value >> (bits + middle)), bits);
        out->xyz[1] = signed_field((uint32_t)(value >> bits), middle);
        out->xyz[2] = signed_field((uint32_t)value, bits);
    }
    uint16_t marks = UNCHANGED;
    if (tag & 0x80) {
        marks = anim_byte();
        if (root) marks |= (uint16_t)(anim_byte() << 8);
    }
    out->marks = marks;
}

void pose_root(ref address, struct pose *out) {
    g_anim_stream = address;
    for (unsigned i = 0; i < 4; ++i) {
        uint16_t word = anim_byte();
        word |= (uint16_t)(anim_byte() << 8);
        if (i == 3) out->marks = word;
        else out->xyz[i] = (int16_t)word;
    }
}

ref pose_read(ref stream, struct pose *out, int32_t first, int32_t joints) {
    g_anim_stream = stream;
    if (first) pose_root(stream, out);
    for (int i = first; i <= joints; ++i) joint_read(out + i, i == 0);
    return g_anim_stream;
}

void pose_accumulate(const struct pose *base, struct pose *delta, int32_t joints) {
    for (int i = 0; i <= joints; ++i) {
        for (int axis = 0; axis < 3; ++axis) {
            int sum = base[i].xyz[axis] + delta[i].xyz[axis];
            delta[i].xyz[axis] = i ? signed_field((uint32_t)sum, 12) : (int16_t)sum;
        }
        if (delta[i].marks == UNCHANGED) delta[i].marks = base[i].marks;
    }
}

ref animator_take(int32_t preferred) {
    int i = preferred;
    if ((unsigned)i >= 5 || g_anims[i].part.index != -1) {
        for (i = 0; i < 5 && g_anims[i].part.index != -1; ++i) {}
        if (i == 5) {
            bios_exit(1);
            return 0;
        }
    }
    g_anims[i].part.index = i;
    return ADDRESS(&g_anims[i]);
}

ref animator_add(ref owner, ref file, ref share, ref destination, int32_t present) {
    if (file && !present) {
        int32_t size = 0;
        file = archive_read(AT(const char, file), destination, &size, (int32_t)destination);
        if (!file) bios_exit(1);
    }
    if (!file && !share) return 0;
    ref slot = file ? animator_take(AT(const struct part, owner)->index) : component(share, PART_ANIMATION);
    if (slot) {
        attach(owner, slot, PART_ANIMATION);
        if (!share) AT(struct animator, slot)->control = 0x80000000u;
    }
    return slot;
}

void anim_library(struct animator *anim, ref base) {
    if (!base) return;
    anim->sequences = base + *AT(const uint32_t, base + 4);
    anim->frames = base + *AT(const uint32_t, base);
    anim->joints = *AT(const int16_t, base + 8);
    anim->sequence_count = *AT(const int16_t, base + 12);
}

static struct animator *anim_of(ref item) {
    return AT(struct animator, component(item, PART_ANIMATION));
}

static struct animator *rival_anim(ref item) {
    ref player = component(item, PART_PLAYER);
    return anim_of(*AT(const ref, player + 0x14));
}

ref rival_frames(ref item) { return rival_anim(item)->frames; }
int32_t rival_joints(ref item) { return rival_anim(item)->joints; }

static const struct sequence *current_sequence(const struct animator *a) {
    return a->current ? AT(const struct sequence, a->current) : port_ram(0);
}

static ref pose_at(ref animator, int32_t index) {
    return animator + offsetof(struct animator, ring) + (uint32_t)index * 33 * sizeof(struct pose);
}

ref anim_decode(ref animator) {
    struct animator *a = AT(struct animator, animator);
    const struct sequence *seq = current_sequence(a);
    int frame = a->time >> 12;
    int steps = frame - (a->decoded >> 12);
    ref cursor = a->stream, previous = a->previous;
    if (frame != seq->first && steps <= 0) {
        a->decoded = a->time;
        return pose_at(animator, a->head);
    }
    const uint32_t *flags = a->command ? AT(const uint32_t, a->command) : port_ram(0);
    int borrowed = (*flags & 2) != 0;
    if (frame == seq->first) {
        cursor = (borrowed ? rival_frames(animator) : a->frames) + seq->offset;
        previous = 0;
        steps = 1;
    }
    a->decoded = a->time;
    ref pose = pose_at(animator, a->head);
    ref prior = pose;
    int joints = borrowed ? rival_joints(animator) : a->joints;
    for (int i = 0; i < steps; ++i) {
        prior = pose;
        a->head = a->head >= 7 ? 0 : a->head + 1;
        pose = pose_at(animator, a->head);
        struct pose *out = AT(struct pose, pose);
        cursor = pose_read(cursor, out, !previous, joints);
        if (previous) pose_accumulate(AT(const struct pose, previous), out, joints);
        previous = pose;
    }
    a->previous = prior;
    a->stream = cursor;
    return pose;
}

void anim_scale_speed(ref item, int32_t rate) {
    struct animator *a = anim_of(item);
    a->speed = (int32_t)((uint32_t)a->speed * (uint32_t)rate) >> 12;
}
void anim_set_speed(ref item, int32_t speed) { anim_of(item)->speed = speed; }
void anim_set_flag(ref item) { anim_of(item)->flags |= 4; }
void anim_clear_flag(ref item) { anim_of(item)->flags &= ~4u; }

int32_t anim_position(ref item) {
    struct animator *a = anim_of(item);
    return (a->time >> 12) - current_sequence(a)->first;
}
int32_t anim_duration(ref item) {
    const struct sequence *seq = current_sequence(anim_of(item));
    return seq->last - seq->first;
}
void anim_seek(ref item, int32_t frame) {
    struct animator *a = anim_of(item);
    a->time = (int32_t)(((uint32_t)frame + current_sequence(a)->first) << 12);
}
int32_t sequence_duration(ref item, int32_t index) {
    const struct sequence *seq = AT(const struct sequence, anim_of(item)->sequences + (uint32_t)index * sizeof(struct sequence));
    return seq->last - seq->first;
}
int32_t anim_state(ref item) { return anim_of(item)->state; }
int32_t anim_type(ref item) { return current_sequence(anim_of(item))->kind; }

void sequence_root(ref item, int32_t index, struct pose *out) {
    struct animator *a = anim_of(item);
    const struct sequence *seq = AT(const struct sequence, a->sequences) + index;
    pose_root(a->frames + seq->offset, out);
}

void anim_reset_queue(ref item) {
    struct animator *a = anim_of(item);
    a->pending = 0;
    a->queued = 1;
    for (int i = 0; i < 32; ++i) a->queue[i] = -1;
}
int32_t anim_elapsed(ref item) {
    int32_t elapsed = anim_position(item);
    return elapsed < 0 ? 0 : elapsed;
}
