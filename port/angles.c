#include "angles.h"
#include "collision.h"
#include "port_names.h"
#include <string.h>

/* The quadrant includes 0 and omits the peak. On a reflected arc the
 * first sample after the peak is two entries from the end. */
int32_t sine13(int32_t angle) {
    int index = angle & 8191;
    int value = (angle & 8192) ? (index ? g_quadrant[8191 - index] : 8192) : g_quadrant[index];
    return (angle & 16384) ? -value : value;
}
int32_t cosine13(int32_t angle) { return sine13((uint32_t)angle + 8192); }

int32_t copy15(const struct matrix15 *source, struct matrix15 *out) {
    *out = *source;
    return out->t[2];
}

static int32_t mul(int32_t a, int32_t b, unsigned bits) {
    return (int32_t)((uint32_t)a * b) >> bits;
}

static ref turn15(int angle, ref matrix, int u, int v) {
    struct matrix15 *m = port_ram(matrix);
    int c = 4 * cosine13(angle), s = 4 * sine13(angle);
    for (int i = 0; i < 3; ++i) {
        int a = m->m[u][i], b = m->m[v][i];
        m->m[u][i] = mul(a, c, 15) - mul(b, s, 15);
        m->m[v][i] = mul(a, s, 15) + mul(b, c, 15);
    }
    return matrix;
}

static ref turn12(int angle, ref matrix, int u, int v) {
    psyq_matrix *m = AT(psyq_matrix, matrix);
    int c = rcos(angle), s = rsin(angle);
    for (int i = 0; i < 3; ++i) {
        int a = m->m[u][i], b = m->m[v][i];
        m->m[u][i] = mul(a, c, 12) - mul(b, s, 12);
        m->m[v][i] = mul(a, s, 12) + mul(b, c, 12);
    }
    return matrix;
}

ref rotate15_x(int32_t angle, ref matrix) { return turn15(angle, matrix, 1, 2); }
ref rotate15_y(int32_t angle, ref matrix) { return turn15(angle, matrix, 2, 0); }
ref rotate15_z(int32_t angle, ref matrix) { return turn15(angle, matrix, 0, 1); }
ref rotate12_x(int32_t angle, ref matrix) { return turn12(angle, matrix, 1, 2); }
ref rotate12_y(int32_t angle, ref matrix) { return turn12(angle, matrix, 2, 0); }
ref rotate12_z(int32_t angle, ref matrix) { return turn12(angle, matrix, 0, 1); }

static void accumulate(psyq_matrix *a, const psyq_matrix *b, int sign) {
    for (int i = 0; i < 3; ++i) {
        for (int k = 0; k < 3; ++k) a->m[i][k] += sign * b->m[i][k];
        a->t[i] += (uint32_t)sign * b->t[i];
    }
}
void matrix_subtract(psyq_matrix *a, const psyq_matrix *b) { accumulate(a, b, -1); }
void matrix_add(psyq_matrix *a, const psyq_matrix *b) { accumulate(a, b, 1); }

ref angles15(const int16_t turn[3], ref matrix) {
    struct matrix15 *m = port_ram(matrix);
    memset(m, 0, sizeof(*m));
    for (int i = 0; i < 3; ++i) m->m[i][i] = 32768;
    if (turn[0]) rotate15_x(turn[0], matrix);
    if (turn[1]) rotate15_y(turn[1], matrix);
    if (turn[2]) rotate15_z(turn[2], matrix);
    return matrix;
}

static void identity(ref matrix) {
    psyq_matrix *m = AT(psyq_matrix, matrix);
    for (int i = 0; i < 3; ++i) {
        for (int k = 0; k < 3; ++k) m->m[i][k] = k == i ? 4096 : 0;
        m->t[i] = 0;
    }
}

ref angles12(const int16_t turn[3], ref matrix) {
    identity(matrix);
    rotate12_x(turn[0] >> 3, matrix);
    rotate12_y(turn[1] >> 3, matrix);
    rotate12_z(turn[2] >> 3, matrix);
    return matrix;
}

ref angles_custom(const int16_t turn[3], ref matrix) {
    identity(matrix);
    CALL(g_axis_x, turn[0], matrix);
    CALL(g_axis_y, turn[1], matrix);
    CALL(g_axis_z, turn[2], matrix);
    return matrix;
}

ref angles_short(const int16_t turn[3], ref matrix) {
    int16_t v[3] = { turn[0] >> 3, turn[1] >> 3, turn[2] >> 3 };
    return angles_standard(v, matrix);
}
ref angles_standard(const int16_t turn[3], ref matrix) {
    RotMatrix(turn, AT(psyq_matrix, matrix));
    return matrix;
}

void matrix_local(const psyq_matrix *m, const int32_t v[3], int32_t out[3]) {
    for (int k = 0; k < 3; ++k) {
        int sum = 0;
        for (int i = 0; i < 3; ++i)
            sum += mul((uint32_t)v[i] << 12, m->m[i][k], 12);
        out[k] = sum;
    }
    for (int k = 0; k < 3; ++k) out[k] >>= 12;
}

int32_t compose15(struct matrix15 *a, const struct matrix15 *b) {
    struct matrix15 out = *a;
    for (int i = 0; i < 3; ++i) {
        for (int k = 0; k < 3; ++k) {
            int n = 0;
            for (int j = 0; j < 3; ++j) n += mul(a->m[i][j], b->m[j][k], 15);
            out.m[i][k] = n;
        }
    }
    return copy15(&out, a);
}

int32_t shorten15(const struct matrix15 *a, psyq_matrix *b) {
    for (int i = 0; i < 3; ++i)
        for (int k = 0; k < 3; ++k) b->m[i][k] = (int16_t)(a->m[i][k] >> 3);
    memcpy(b->t, a->t, 12);
    return b->t[2];
}

int32_t expand15(const psyq_matrix *a, struct matrix15 *b) {
    for (int i = 0; i < 3; ++i)
        for (int k = 0; k < 3; ++k) b->m[i][k] = a->m[i][k] * 8;
    memcpy(b->t, a->t, 12);
    return b->t[2];
}

void angle_operators(void) {
    g_sin_op = FUNCTION(sine13) & 0x7fffffff;
    g_cos_op = FUNCTION(cosine13) & 0x7fffffff;
    g_long_axes[0] = FUNCTION(rotate15_x) & 0x7fffffff;
    g_long_axes[1] = FUNCTION(rotate15_y) & 0x7fffffff;
    g_long_axes[2] = FUNCTION(rotate15_z) & 0x7fffffff;
    g_long_turn_op = FUNCTION(angles15) & 0x7fffffff;
    g_shrink_op = FUNCTION(shorten15) & 0x7fffffff;
    g_expand_op = FUNCTION(expand15) & 0x7fffffff;
    g_copy_op = FUNCTION(copy15) & 0x7fffffff;
    g_multiply_op = FUNCTION(compose15) & 0x7fffffff;
    g_axis_x = FUNCTION(rotate12_x) & 0x7fffffff;
    g_axis_y = FUNCTION(rotate12_y) & 0x7fffffff;
    g_axis_z = FUNCTION(rotate12_z) & 0x7fffffff;
    g_turn_op = FUNCTION(angles_custom) & 0x7fffffff;
}

void rotate_point(const int16_t turn[3], const psyq_vector *v, psyq_vector *out) {
    psyq_matrix m;
    PushMatrix();
    RotMatrix(turn, &m);
    ApplyMatrixLV(&m, v, out);
    PopMatrix();
}

int32_t short_distance(const int16_t a[3], const int16_t b[3]) {
    int32_t p[3] = { b[0], b[1], b[2] };
    return mixed_distance(a, p);
}

int32_t mixed_distance(const int16_t a[3], const int32_t b[3]) {
    int32_t p[3] = { a[0], a[1], a[2] };
    return distance3(p, b);
}

int32_t unit_short(const int32_t in[3], int16_t out[3]) {
    int scale = 1;
    for (int i = 0; i < 3; ++i)
        if (in[i] <= -4096 || in[i] >= 4096) scale = 2;
    psyq_vector v = { in[0] / scale, in[1] / scale, in[2] / scale, 0 };
    return VectorNormalS(&v, out);
}

void along(int16_t out[3], const int32_t start[3], const int16_t step[3], int32_t n) {
    for (int i = 0; i < 3; ++i) out[i] = (int16_t)(start[i] + (uint32_t)n * step[i]);
}

int32_t half_products(const int32_t a[3], const int32_t b[3], const int32_t c[3]) {
    uint32_t total = 0;
    for (int i = 0; i < 3; ++i)
        total += (uint32_t)a[i] * b[i] + (uint32_t)b[i] * c[i] + (uint32_t)c[i] * a[i];
    return (int32_t)total / 2;
}

int32_t three_radius(const int32_t a[3], const int32_t b[3], const int32_t c[3]) {
    int32_t num = (uint32_t)half_products(a, b, c) << 3;
    int32_t den = ((uint32_t)c[1] - b[1] + c[0] - b[0]) << 2;
    return den ? SquareRoot0((int32_t)((int64_t)num / den)) : 0;
}

int32_t cast_plane(int16_t out[3], const int32_t start[3], const int32_t ray[3],
                   const struct ground_plane *plane) {
    int32_t n[3] = { plane->normal.x, plane->normal.y, plane->normal.z };
    uint32_t distance = plane->distance;
    int32_t slope = 0;
    for (int i = 0; i < 3; ++i) {
        distance -= (uint32_t)n[i] * start[i];
        slope += mul((uint32_t)n[i] << 12, ray[i], 12);
    }
    int32_t t = slope ? (int32_t)((int64_t)(int32_t)(distance << 12) / slope) : 0;
    int32_t v = 0;
    for (int i = 0; i < 3; ++i) {
        v = start[i] + mul(t, ray[i], 12);
        out[i] = (int16_t)v;
    }
    return v;
}

void plane_through(const int32_t a[3], const int32_t b[3], const int32_t c[3],
                   struct ground_plane *plane) {
    int32_t u[3], v[3], n[3];
    for (int i = 0; i < 3; ++i) {
        u[i] = b[i] - a[i];
        v[i] = c[i] - a[i];
    }
    for (int i = 0; i < 3; ++i) {
        int j = (i + 1) % 3, k = (i + 2) % 3;
        n[i] = (uint32_t)u[j] * v[k] - (uint32_t)u[k] * v[j];
    }
    memcpy(&plane->normal, n, 12);
    plane->distance = (uint32_t)n[0] * a[0] + (uint32_t)n[1] * a[1] + (uint32_t)n[2] * a[2];
}
