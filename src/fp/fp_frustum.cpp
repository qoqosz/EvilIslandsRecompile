// Native bounding-box test against the view frustum (0x4F16A0).
#include "tl/tl.h"

namespace recomp::gen {
void f_004F16A0_lifted(::recomp::Ctx& c);
}

namespace recomp::tl {
namespace {

// thiscall (this = the view; box), ret 4. `this` holds a stack of 4x4
// float matrices (pointer at +0x24, depth at +0x28): the top one, M, takes
// a model point to clip space. Box (flags byte at +0): bit 0 is a cube
// (centre e4, e8, ec, half size e10), bit 1 a box (bounds e14, e18, e1c
// lower and e20, e24, e28 upper, relative to the centre). Each box's eight
// corners (x, y, z) go to
//   X = (((x m0 + z m2) + y m1) + m3)     Y = (((x m4 + z m6) + y m5) + m7)
//   Z = (((z m10 + y m9) + x m8) + m11)   W = (((x m12 + z m14) + y m13) + m15)
// in binary64, each stored as a float, then to a six-bit outcode:
//   bit 0 sign(float(X + W)), 1 float(W + W) < it, 2 sign(float(Y + W)),
//   3 float(W + W) < it, 4 sign(Z), 5 W < Z.
// Returns 2 when all corners of a box share an outside bit, 0 when the
// first cube's corners are all inside (no later box is looked at), 1 when
// the box (or the boxes) cross the frustum. As in the guest the cube is
// decided first; only a crossing cube goes on to the box. Left behind: the
// condition codes of the last compare.
// Non-finite inputs or results go to the lifted body (NaN compares and
// sign bits differ there); it runs from scratch, nothing is written here.
struct Box {
  double x[2], y[2], z[2];
};

struct Outcodes {
  uint32_t any = 0, all = 0x3F;
  uint32_t last_cc = 0;
};

// False when a value is not finite.
[[gnu::always_inline]] inline bool Corner(const float* m, double x, double y, double z, Outcodes* o) {
  const double xs = (((x * m[0]) + (z * m[2])) + (y * m[1])) + m[3];
  const double ys = (((x * m[4]) + (z * m[6])) + (y * m[5])) + m[7];
  const double zs = (((z * m[10]) + (y * m[9])) + (x * m[8])) + m[11];
  const double ws = (((x * m[12]) + (z * m[14])) + (y * m[13])) + m[15];
  const float X = float(xs), Y = float(ys), Z = float(zs), W = float(ws);
  const float w2 = float(double(W) + double(W));
  const float t14 = float(double(X) + double(W));
  const float t10 = float(double(Y) + double(W));
  if (!(std::isfinite(X) && std::isfinite(Y) && std::isfinite(Z) && std::isfinite(W) &&
        std::isfinite(w2) && std::isfinite(t14) && std::isfinite(t10)))
    return false;
  uint32_t b14, b10, bz;
  std::memcpy(&b14, &t14, 4);
  std::memcpy(&b10, &t10, 4);
  std::memcpy(&bz, &Z, 4);
  const uint32_t code = (b14 >> 31) | ((b10 >> 31) << 2) | ((bz >> 31) << 4) |
                        (w2 < t14 ? 2u : 0u) | (w2 < t10 ? 8u : 0u) | (W < Z ? 0x20u : 0u);
  o->any |= code;
  o->all &= code;
  o->last_cc = W < Z ? 0x100u : W == Z ? 0x4000u : 0u;
  return true;
}

// 0 inside, 1 crossing, 2 outside; -1: non-finite. The guest walks the
// cube's corners with x as the fastest bit and the box's with z.
template <bool kCube>
int TestBox(const float* m, const Box& b, Outcodes* o) {
  *o = Outcodes();
  for (int i = 0; i < 8; i++) {
    const int bx = kCube ? (i & 1) : (i >> 2 & 1), bz = kCube ? (i >> 2 & 1) : (i & 1);
    if (!Corner(m, b.x[bx], b.y[i >> 1 & 1], b.z[bz], o)) return -1;
  }
  return o->all ? 2 : o->any ? 1 : 0;
}

void FrustumBox(Ctx& c) {
  const uint32_t box = Arg(c, 0);
  const uint8_t flags = Ld<uint8_t>(box);
  const uint32_t mat = Ld<uint32_t>(c.ecx + 0x24) + (Ld<uint32_t>(c.ecx + 0x28) << 6) - 0x40u;
  const float* m = reinterpret_cast<const float*>(g_guest_base + mat);
  // Guest memory is little endian and unaligned access is fine on arm64.
  float M[16], e[11];
  std::memcpy(M, m, sizeof M);
  for (float f : M)
    if (!std::isfinite(f)) return gen::f_004F16A0_lifted(c);
  std::memcpy(e, g_guest_base + box + 4, 11 * sizeof(float));
  // e[k] is the float at +4 + 4k: e4 = e[0], e8 = e[1], ec = e[2], e10 = e[3], ..., e28 = e[9].
  // Only the fields the flags use.
  for (int k = 0; k < 10; k++)
    if (!std::isfinite(e[k]) && (k < 3 || ((flags & 1) && k == 3) || ((flags & 2) && k >= 4)))
      return gen::f_004F16A0_lifted(c);
  int ret = 1;
  uint32_t cc = 0;
  bool have_cc = false;
  Outcodes o;
  if (flags & 1) {
    const double cx = e[0], cy = e[1], cz = e[2], r = e[3];
    Box b;
    b.x[0] = cx + r, b.x[1] = cx - r;  // corner 0 of each axis: +r
    b.y[0] = r + cy, b.y[1] = cy - r;
    b.z[0] = r + cz, b.z[1] = cz - r;
    const int t = TestBox<true>(M, b, &o);
    if (t < 0) return gen::f_004F16A0_lifted(c);
    cc = o.last_cc, have_cc = true;
    if (t != 1) {
      ret = t;
      goto done;
    }
  }
  if (flags & 2) {
    const double cx = e[0], cy = e[1], cz = e[2];
    const double lx = e[4], ly = e[5], lz = e[6], hx = e[7], hy = e[8], hz = e[9];
    Box b;
    b.x[0] = hx + cx, b.x[1] = lx + cx;  // index 0: upper
    b.y[0] = hy + cy, b.y[1] = ly + cy;
    b.z[0] = hz + cz, b.z[1] = lz + cz;
    const int t = TestBox<false>(M, b, &o);
    if (t < 0) return gen::f_004F16A0_lifted(c);
    cc = o.last_cc, have_cc = true;
    ret = t;
  }
done:
  if (have_cc) c.fpu.sw = uint16_t((c.fpu.sw & ~0x4700u) | cc);
  Return(c, uint32_t(ret), 4);
}

}  // namespace
}  // namespace recomp::tl

namespace recomp::gen {
void f_004F16A0(::recomp::Ctx& c) {
  using namespace ::recomp::tl;
  Run(c, "frustum box 4F16A0", FrustumBox, f_004F16A0_lifted, nullptr, 0);
}
}  // namespace recomp::gen
