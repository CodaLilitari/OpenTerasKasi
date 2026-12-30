/* Two fixed-point matrix conventions. The animation code also installs
 * the high precision operators in a table of physical addresses. */
#ifndef OTK_ANGLES_H
#define OTK_ANGLES_H
#include "render.h"
struct matrix15 { int32_t m[3][3], t[3]; };
DATA(80013a08, int16_t g_quadrant[8192])
DATA(800ab714, ref g_axis_x)
DATA(800ab71c, ref g_axis_y)
DATA(800ab720, ref g_axis_z)
DATA(800ab724, ref g_long_axes[3])
DATA(800ab734, ref g_turn_op)
DATA(800ab7b0, ref g_copy_op)
DATA(800ab7e8, ref g_expand_op)
DATA(800ab7ec, ref g_shrink_op)
DATA(800ab89c, ref g_multiply_op)
DATA(800ab8a0, ref g_cos_op)
DATA(800ab8a4, ref g_long_turn_op)
DATA(800ab8a8, ref g_sin_op)

/* 8003e56c */ int32_t sine13(int32_t angle);
/* 8003e684 */ int32_t cosine13(int32_t angle);
/* 8003e784 */ int32_t copy15(const struct matrix15 *source, struct matrix15 *out);
/* 8003e838 */ ref rotate15_x(int32_t angle, ref matrix);
/* 8003e900 */ ref rotate15_y(int32_t angle, ref matrix);
/* 8003e9c8 */ ref rotate15_z(int32_t angle, ref matrix);
/* 8003ea90 */ ref rotate12_x(int32_t angle, ref matrix);
/* 8003eb50 */ ref rotate12_y(int32_t angle, ref matrix);
/* 8003ec10 */ ref rotate12_z(int32_t angle, ref matrix);
/* 8003ecd0 */ void matrix_subtract(struct psyq_matrix *a, const struct psyq_matrix *b);
/* 8003ed60 */ void matrix_add(struct psyq_matrix *a, const struct psyq_matrix *b);
/* 8003edf0 */ ref angles15(const int16_t turn[3], ref matrix);
/* 8003f040 */ ref angles12(const int16_t turn[3], ref matrix);
/* 8003f294 */ ref angles_custom(const int16_t turn[3], ref matrix);
/* 8003f338 */ ref angles_short(const int16_t turn[3], ref matrix);
/* 8003f39c */ ref angles_standard(const int16_t turn[3], ref matrix);
GONE(8003f53c, "Empty return after recovering matrix angles")
/* 8003f544 */ void matrix_local(const struct psyq_matrix *m, const int32_t v[3], int32_t out[3]);
/* 8003f668 */ int32_t compose15(struct matrix15 *a, const struct matrix15 *b);
/* 8003f7b8 */ int32_t shorten15(const struct matrix15 *a, struct psyq_matrix *b);
/* 8003f824 */ int32_t expand15(const struct psyq_matrix *a, struct matrix15 *b);
/* 8003f890 */ void angle_operators(void);
/* 8003fa0c */ void rotate_point(const int16_t turn[3], const struct psyq_vector *v, struct psyq_vector *out);
/* 8003fbe4 */ int32_t short_distance(const int16_t a[3], const int16_t b[3]);
/* 8003fc6c */ int32_t mixed_distance(const int16_t a[3], const int32_t b[3]);
/* 8003fdc4 */ int32_t unit_short(const int32_t in[3], int16_t out[3]);
/* 8003fe94 */ void along(int16_t out[3], const int32_t start[3], const int16_t step[3], int32_t n);
/* 8003feec */ int32_t half_products(const int32_t a[3], const int32_t b[3], const int32_t c[3]);
/* 8003ffb8 */ int32_t three_radius(const int32_t a[3], const int32_t b[3], const int32_t c[3]);
/* 800401fc */ int32_t cast_plane(int16_t out[3], const int32_t start[3], const int32_t ray[3], const struct ground_plane *plane);
/* 80040378 */ void plane_through(const int32_t a[3], const int32_t b[3], const int32_t c[3], struct ground_plane *plane);
#endif
