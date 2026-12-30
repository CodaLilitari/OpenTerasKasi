/* US geometry routines and the critical section around their initialization. */
#include "geometry.h"
#include "port_names.h"

int32_t critical_enter(void) { return psyq_enter_critical_section(); }
void critical_leave(void) { psyq_exit_critical_section(); }

int32_t rsin(int32_t angle) { return psyq_rsin(angle); }
int32_t rcos(int32_t angle) { return psyq_rcos(angle); }
int32_t ratan2(int32_t y, int32_t x) { return psyq_ratan2(y, x); }
void InitGeom(void) { g_geometry_stack.bytes = 0; psyq_init_geom(); }
void PushMatrix(void) { psyq_push_matrix(&g_geometry_stack); }
void PopMatrix(void) { psyq_pop_matrix(&g_geometry_stack); }
void SetFogFar(int32_t depth, int32_t distance) { psyq_set_fog_far(depth, distance); }
void SetFogNear(int32_t depth, int32_t distance) { psyq_set_fog_near(depth, distance); }
int32_t SquareRoot0(int32_t number) { return psyq_square_root0(number); }
int32_t SquareRoot12(int32_t number) { return psyq_square_root12(number); }
int32_t VectorNormalS(const psyq_vector *v, int16_t out[3]) { return psyq_vector_normal_s(v, out); }
int32_t VectorNormal(const psyq_vector *v, psyq_vector *out) { return psyq_vector_normal(v, out); }

psyq_matrix *MulMatrix0(const psyq_matrix *a, const psyq_matrix *b, psyq_matrix *out) {
    psyq_mul_matrix0(a, b, out);
    return out;
}

psyq_vector *ApplyMatrixLV(const psyq_matrix *m, const psyq_vector *v, psyq_vector *out) {
    psyq_apply_matrix_lv(m, v, out);
    return out;
}

psyq_matrix *MulMatrix(psyq_matrix *a, const psyq_matrix *b) {
    psyq_mul_matrix(a, b);
    return a;
}

psyq_vector *ApplyMatrix(const psyq_matrix *m, const int16_t v[3], psyq_vector *out) {
    psyq_apply_matrix(m, v, out);
    return out;
}

int16_t *ApplyMatrixSV(const psyq_matrix *m, const int16_t v[3], int16_t out[3]) {
    psyq_apply_matrix_sv(m, v, out);
    return out;
}

psyq_matrix *TransMatrix(psyq_matrix *m, const psyq_vector *v) {
    psyq_trans_matrix(m, v);
    return m;
}

void SetRotMatrix(const psyq_matrix *m) { psyq_set_rot_matrix(m); }
void SetLightMatrix(const psyq_matrix *m) { psyq_set_light_matrix(m); }
void SetColorMatrix(const psyq_matrix *m) { psyq_set_color_matrix(m); }
void SetTransMatrix(const psyq_matrix *m) { psyq_set_trans_matrix(m); }
void ReadGeomOffset(int32_t *x, int32_t *y) { psyq_get_geom_offset(x, y); }
void SetBackColor(int32_t red, int32_t green, int32_t blue) { psyq_set_back_color(red, green, blue); }
void SetFarColor(int32_t red, int32_t green, int32_t blue) { psyq_set_far_color(red, green, blue); }
void SetGeomOffset(int32_t x, int32_t y) { psyq_set_geom_offset(x, y); }
void SetGeomScreen(int32_t distance) { psyq_set_geom_screen(distance); }

int32_t RotTransPers(const int16_t v[3], uint32_t *xy, int32_t *depth, int32_t *flags) {
    return psyq_rot_trans_pers(v, xy, depth, flags);
}

void RotTrans(const int16_t v[3], psyq_vector *out, int32_t *flags) { psyq_rot_trans(v, out, flags); }

psyq_matrix *TransposeMatrix(const psyq_matrix *m, psyq_matrix *out) {
    psyq_transpose_matrix(m, out);
    return out;
}

psyq_matrix *RotMatrix(const int16_t angles[3], psyq_matrix *out) {
    psyq_rot_matrix_1023(angles, out);
    return out;
}

psyq_matrix *RotMatrixZYX(const int16_t angles[3], psyq_matrix *out) {
    psyq_rot_matrix_zyx_1023(angles, out);
    return out;
}

psyq_matrix *RotMatrixX(int32_t angle, psyq_matrix *m) { psyq_rot_axis_1023(0, angle, m); return m; }
psyq_matrix *RotMatrixY(int32_t angle, psyq_matrix *m) { psyq_rot_axis_1023(1, angle, m); return m; }
psyq_matrix *RotMatrixZ(int32_t angle, psyq_matrix *m) { psyq_rot_axis_1023(2, angle, m); return m; }

psyq_matrix *ScaleMatrix(psyq_matrix *m, const psyq_vector *scale) { psyq_scale_matrix(m, scale); return m; }
psyq_matrix *ScaleMatrixL(psyq_matrix *m, const psyq_vector *scale) { psyq_scale_matrix_local(m, scale); return m; }

/* Recover the rotation for an inter-move blend in the same order in
 * which the game constructs a joint. The last rotation is around Z. */
void matrix_angles(const struct psyq_matrix *in, int16_t out[3]) {
    struct psyq_matrix m = *in;
    int16_t z[3] = {0, 0, 4096}, y[3] = {0, 4096, 0}, axis[3];
    m.t[0] = m.t[1] = m.t[2] = 0;
    ApplyMatrixSV(&m, z, axis);
    out[0] = (int16_t)-ratan2(axis[1], axis[2]);
    int32_t radius2 = (int32_t)((uint32_t)(axis[1] * axis[1]) + axis[2] * axis[2]);
    out[1] = (int16_t)ratan2(axis[0], (int16_t)SquareRoot12(radius2 >> 12));
    ApplyMatrixSV(&m, y, axis);
    int16_t inverse[3] = {(int16_t)-out[0], (int16_t)-out[1], 0};
    RotMatrixZYX(inverse, &m);
    ApplyMatrixSV(&m, axis, inverse);
    out[2] = (int16_t)-ratan2(inverse[0], inverse[1]);
}
