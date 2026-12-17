// Transform loops of the T&L pipeline (tl.h).
#include "tl/tl.h"

namespace recomp::gen {
void f_11003220_lifted(::recomp::Ctx& c);
}

namespace recomp::tl {
namespace {

// Per-lane numerators of the 1/w division (0x10023110.., four floats of
// the DLL's writable data).
constexpr uint32_t kRhwScale = Va(0x10023110);

// Vtable slot 14 (0x10003220), stdcall (matrix, src, dst, count):
// transforms `count` records of four points, each record 64 bytes of
// structure-of-arrays floats (x[4], y[4], z[4], 16 bytes unused), by the
// row-major 4x4 matrix (rows dotted with (x, y, z, 1)), and writes per
// point (x/w, y/w, z/w, 1/w) scaled by the record lane's numerator, as 16
// bytes at dst + 16 * point. Returns 0.
//
// Each row is ((m0 x + m1 y) + m2 z) + m3 in doubles. The guest keeps the
// first three points' x, y, z, w as floats (stores them) before dividing
// and scaling; the fourth point's stay doubles.
struct Point4 {
  float out[4][4];
};

// One record; false if the guest's x87 code would leave binary64
// semantics or raise a flag (a non-finite value, w rounding to 0).
bool Record(const double m[16], const float k[4], uint32_t src, Point4* p) {
  float x[4], y[4], z[4];
  std::memcpy(x, g_guest_base + src, 16);
  std::memcpy(y, g_guest_base + src + 16, 16);
  std::memcpy(z, g_guest_base + src + 32, 16);
  bool ok = true;
  for (int j = 0; j < 4; j++) ok &= Finite(x[j]) && Finite(y[j]) && Finite(z[j]);
  if (!ok) return false;
  double row[4][4];  // [row][point]
  for (int r = 0; r < 4; r++)
    for (int j = 0; j < 4; j++)
      row[r][j] = ((m[4 * r] * double(x[j]) + m[4 * r + 1] * double(y[j])) +
                   m[4 * r + 2] * double(z[j])) +
                  m[4 * r + 3];
  for (int j = 0; j < 3; j++) {
    for (int r = 0; r < 4; r++)
      if (!Fits(row[r][j])) return false;
    const float xf = float(row[0][j]), yf = float(row[1][j]), zf = float(row[2][j]),
                wf = float(row[3][j]);
    if (wf == 0) return false;
    const double rd = double(k[j]) / double(wf);
    if (!Fits(rd)) return false;
    const float rf = float(rd);
    const double ox = double(xf) * double(rf), oy = double(yf) * double(rf),
                 oz = double(zf) * double(rf);
    if (!Fits(ox) || !Fits(oy) || !Fits(oz)) return false;
    p->out[j][0] = float(ox);
    p->out[j][1] = float(oy);
    p->out[j][2] = float(oz);
    p->out[j][3] = rf;
  }
  // The fourth point: x, y, z, w also stored as floats (unused), the
  // rest from the doubles.
  for (int r = 0; r < 4; r++)
    if (!Fits(row[r][3])) return false;
  const double w3 = row[3][3];
  if (w3 == 0) return false;
  const double r3 = double(k[3]) / w3;
  const double ox = row[0][3] * r3, oy = row[1][3] * r3, oz = row[2][3] * r3;
  if (!Fits(r3) || !Fits(ox) || !Fits(oy) || !Fits(oz)) return false;
  p->out[3][0] = float(ox);
  p->out[3][1] = float(oy);
  p->out[3][2] = float(oz);
  p->out[3][3] = float(r3);
  return true;
}

void TransformSoa4(Ctx& c) {
  const uint32_t mat = Arg(c, 0), src = Arg(c, 1), dst = Arg(c, 2);
  const int32_t count = int32_t(Arg(c, 3));
  float mf[16], k[4];
  std::memcpy(mf, g_guest_base + mat, sizeof mf);
  std::memcpy(k, g_guest_base + kRhwScale, sizeof k);
  bool ok = true;
  double m[16];
  for (int i = 0; i < 16; i++) {
    ok &= Finite(mf[i]);
    m[i] = mf[i];
  }
  for (float v : k) ok &= Finite(v);
  for (int32_t i = 0; ok && i < count; i++) {
    Point4 p;
    if (!Record(m, k, src + 64u * uint32_t(i), &p)) {
      // The rest to the guest's code (records are independent): its
      // arguments rewritten in place, it returns for us.
      St<uint32_t>(c.esp + 8, src + 64u * uint32_t(i));
      St<uint32_t>(c.esp + 12, dst + 64u * uint32_t(i));
      St<uint32_t>(c.esp + 16, uint32_t(count - i));
      return gen::f_11003220_lifted(c);
    }
    std::memcpy(g_guest_base + dst + 64u * uint32_t(i), &p, sizeof p);
  }
  if (!ok) return gen::f_11003220_lifted(c);
  Return(c, 0, 16);
}

}  // namespace
}  // namespace recomp::tl

namespace recomp::gen {
void f_11003220(::recomp::Ctx& c) {
  using namespace ::recomp::tl;
  const int32_t count = int32_t(Arg(c, 3));
  const Region w{Arg(c, 2), count > 0 ? 64u * uint32_t(count) : 0u};
  Run(c, "slot14 TransformSoa4", TransformSoa4, f_11003220_lifted, &w, 1);
}
}  // namespace recomp::gen
