/* Entry points on the US disc. psyq.h supplies the types and the C for the
 * calculations. Vectors here are in units of 1/4096. */
#ifndef OTK_PORT_GEOMETRY_H
#define OTK_PORT_GEOMETRY_H
#include "port.h"
#include "psyq.h"

/* 8003f3c8 */ void matrix_angles(const struct psyq_matrix *in, int16_t out[3]);
/* 8006c764 */ int32_t critical_enter(void);
/* 8006c774 */ void critical_leave(void);
/* 80072b00 */ int32_t rsin(int32_t angle);
/* 80072bcc */ int32_t rcos(int32_t angle);
/* 8007468c */ int32_t ratan2(int32_t y, int32_t x);
/* Pushing three known transforms writes a byte cursor followed by
 * consecutive 32-byte matrices. Popping only moves the cursor. */
DATA(800a62d8, struct psyq_matrix_stack g_geometry_stack)
/* 800733fc */ void PushMatrix(void);
/* 8007349c */ void PopMatrix(void);
/* 80072c6c */ void SetFogFar(int32_t depth, int32_t distance);
/* 80072cc8 */ void SetFogNear(int32_t depth, int32_t distance);
/* 80072d34 */ void InitGeom(void);
/* 80072dbc */ int32_t SquareRoot0(int32_t number);
/* 800730ec */ int32_t SquareRoot12(int32_t number);
/* 80072ed8 */ int32_t VectorNormalS(const struct psyq_vector *v, int16_t out[3]);
/* 80072eec */ int32_t VectorNormal(const struct psyq_vector *v, struct psyq_vector *out);
/* 8007318c */ struct psyq_matrix *MulMatrix0(const struct psyq_matrix *a, const struct psyq_matrix *b, struct psyq_matrix *out);
/* 8007329c */ struct psyq_vector *ApplyMatrixLV(const struct psyq_matrix *m, const struct psyq_vector *v, struct psyq_vector *out);
/* 8007366c */ struct psyq_matrix *MulMatrix(struct psyq_matrix *a, const struct psyq_matrix *b);
/* 8007377c */ struct psyq_vector *ApplyMatrix(const struct psyq_matrix *m, const int16_t v[3], struct psyq_vector *out);
/* 800737cc */ int16_t *ApplyMatrixSV(const struct psyq_matrix *m, const int16_t v[3], int16_t out[3]);
/* 8007382c */ struct psyq_matrix *TransMatrix(struct psyq_matrix *m, const struct psyq_vector *v);
/* 8007398c */ void SetRotMatrix(const struct psyq_matrix *m);
/* 800739bc */ void SetLightMatrix(const struct psyq_matrix *m);
/* 800739ec */ void SetColorMatrix(const struct psyq_matrix *m);
/* 80073a1c */ void SetTransMatrix(const struct psyq_matrix *m);
/* 80073b4c */ void ReadGeomOffset(int32_t *x, int32_t *y);
/* 80073b6c */ void SetBackColor(int32_t red, int32_t green, int32_t blue);
/* 80073b8c */ void SetFarColor(int32_t red, int32_t green, int32_t blue);
/* 80073bac */ void SetGeomOffset(int32_t x, int32_t y);
/* 80073bcc */ void SetGeomScreen(int32_t distance);
/* 80073bdc */ int32_t RotTransPers(const int16_t v[3], uint32_t *xy, int32_t *depth, int32_t *flags);
/* 80073c0c */ void RotTrans(const int16_t v[3], struct psyq_vector *out, int32_t *flags);
/* 80073c3c */ struct psyq_matrix *TransposeMatrix(const struct psyq_matrix *m, struct psyq_matrix *out);
/* 80073c8c */ struct psyq_matrix *RotMatrix(const int16_t angles[3], struct psyq_matrix *out);

/* 80073f1c */ struct psyq_matrix *RotMatrixZYX(const int16_t angles[3], struct psyq_matrix *out);
/* 800741ac */ struct psyq_matrix *RotMatrixX(int32_t angle, struct psyq_matrix *m);
/* 8007434c */ struct psyq_matrix *RotMatrixY(int32_t angle, struct psyq_matrix *m);
/* 800744ec */ struct psyq_matrix *RotMatrixZ(int32_t angle, struct psyq_matrix *m);
/* 8007353c */ struct psyq_matrix *ScaleMatrix(struct psyq_matrix *m, const struct psyq_vector *scale);
/* 8007385c */ struct psyq_matrix *ScaleMatrixL(struct psyq_matrix *m, const struct psyq_vector *scale);

#endif
