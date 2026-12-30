/* The joint tree and its two sets of drawing packets are allocated
 * separately. Multiple pieces can use the same body joint transform. */
#ifndef OTK_MODEL_H
#define OTK_MODEL_H
#include "geometry.h"
#include "joints.h"
#include "materials.h"

struct model_tree {
    union {
        SIZE(72)
        FIELD(0x14, uint8_t name[16])
        FIELD(0x28, ref root)
        FIELD(0x30, int32_t scale[3])
        FIELD(0x40, int32_t lift)
    };
};
struct packet_tree {
    ref stream[2], children, next;
};
struct draw_part {
    ref first, packets, tail, end;
    struct psyq_matrix inverse, screen;
    int32_t pad;
    uint32_t material;
    ref colour;
    uint32_t joint;
    int32_t actor;
};
DATA(8007610c, ref g_actor_list)
DATA(80076118, int16_t g_view_shift[3])
DATA(80076130, struct psyq_matrix g_view_matrix)
DATA(800aae83, uint8_t g_actor_count)
DATA(800aaec8, uint8_t g_model_colour[3])
DATA(800ab220, int32_t g_part_count)
DATA(800ac260, int32_t g_profile_count)
DATA(800ad268, struct draw_part g_parts[180])
DATA(800c32d8, uint32_t g_profile_ticks[20])

/* 80025458 */ void model_link(ref joint, ref packets, int32_t actor); // actor: 0 to 4
/* 80025504 */ ref model_read(ref unused, const uint8_t colour[3]);
/* 800255ac */ void read_joint(ref joint);
/* 80025690 */ void model_prepare(ref packets, ref joint);
/* 80025724 */ void model_copy_matrix(ref from, ref to);
/* 8002576c */ void model_frame(void);
/* 80025994 */ void model_pose(ref object, int32_t actor); // actor: 0 to 30
/* 80025d34 */ void model_attach(ref joint, ref packets);
/* 80025e38 */ void model_walk(ref joint, ref packets);
/* 800266c0 */ void model_list(ref unused, ref surface, ref packets, const struct psyq_matrix *pose);
/* 80026958 */ int32_t model_append(ref part, ref surface, ref packets);
/* 800269c0 */ void model_flags(void);
/* 80026b34 */ void model_copy_part(ref surface, ref packets, int32_t index); // index: 0 to 178
/* 800456ec */ void render_parts(void);
/* 80046104 */ void render_light(void);

void profile_mark(void);
#endif
