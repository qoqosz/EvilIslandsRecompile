// Transform-and-outcode loop of the T&L pipeline (tl.h).
#include <vector>

#include "tl/tl.h"

namespace recomp::gen {
void f_110072C0_lifted(::recomp::Ctx& c);
}

namespace recomp::tl {
namespace {

// Vtable slot 18 (0x100072C0), stdcall (matrix, src, dst, codes, count):
// for each of `count` points (x, y, z floats at src + 16 i) computes
//   X = ((x m0 + m3) + y m1) + z m2        Y = ((x m4 + m7) + y m5) + z m6
//   Z = ((x m8 + m11) + y m9) + z m10      W = ((x m12 + m15) + y m13) + z m14
// (m = the 16 floats at `matrix`, products and sums in doubles) and writes
// the floats (X, Y, Z, W) at dst + 16 i, plus a clip outcode byte at
// codes[i], built from the *float-rounded* X+W, Y+W, Z, W, 2W:
//   bit0 sign(X+W)  bit1 2W < X+W  bit2 sign(Y+W)  bit3 2W < Y+W
//   bit4 sign(Z)    bit5 W < Z
// (sign = the float's sign bit, so -0 counts). Returns 2 if the AND of all
// codes is non-zero (every point outside one plane; also for count <= 0),
// else 1 if the OR is non-zero, else 0.
//
// Quirks kept: the constant term is added to the x product first, then the
// y and z products; X+W, Y+W and 2W are formed from the doubles, then
// rounded to float (as are X, Y, Z, W for storing).
//
// The guest processes points one by one (groups of four, then a tail,
// all alike). Native computes every point into a buffer first and writes
// only if all are exact, so a fallback hands the untouched call to the
// lifted body (the AND/OR accumulators live inside it). Overlapping,
// non-identical src/dst/codes ranges also go to the lifted body.
struct Out {
  float p[4];
  uint8_t code;
};

bool Overlap(uint32_t a, uint64_t alen, uint32_t b, uint64_t blen) {
  return uint64_t(a) < uint64_t(b) + blen && uint64_t(b) < uint64_t(a) + alen;
}

void Slot18(Ctx& c) {
  const uint32_t mat = Arg(c, 0), src = Arg(c, 1), dst = Arg(c, 2), codes = Arg(c, 3);
  const int32_t count = int32_t(Arg(c, 4));
  float mf[16];
  std::memcpy(mf, g_guest_base + mat, sizeof mf);
  double m[16];
  for (int i = 0; i < 16; i++) {
    if (!Finite(mf[i])) return gen::f_110072C0_lifted(c);
    m[i] = mf[i];
  }
  if (count <= 0) return Return(c, 2, 20);
  const uint64_t n = uint64_t(count);
  if ((dst != src && Overlap(dst, 16 * n, src, 16 * n)) || Overlap(codes, n, src, 16 * n) ||
      Overlap(codes, n, dst, 16 * n))
    return gen::f_110072C0_lifted(c);
  thread_local std::vector<Out> out;
  out.resize(size_t(n));
  uint8_t all_and = 0x3f, all_or = 0;
  for (uint32_t i = 0; i < uint32_t(count); i++) {
    float in[3];
    std::memcpy(in, g_guest_base + src + 16 * i, 12);
    if (!Finite(in[0]) || !Finite(in[1]) || !Finite(in[2])) return gen::f_110072C0_lifted(c);
    const double x = in[0], y = in[1], z = in[2];
    const double X = ((x * m[0] + m[3]) + y * m[1]) + z * m[2];
    const double Y = ((x * m[4] + m[7]) + y * m[5]) + z * m[6];
    const double Z = ((x * m[8] + m[11]) + y * m[9]) + z * m[10];
    const double W = ((x * m[12] + m[15]) + y * m[13]) + z * m[14];
    const double Q = X + W, P = Y + W, D = W + W;
    if (!Fits(X) || !Fits(Y) || !Fits(Z) || !Fits(W) || !Fits(Q) || !Fits(P) || !Fits(D))
      return gen::f_110072C0_lifted(c);
    const float Qf = float(Q), Pf = float(P), Df = float(D), Wf = float(W), Zf = float(Z);
    auto sign = [](float f) {
      uint32_t b;
      std::memcpy(&b, &f, 4);
      return b >> 31;
    };
    const uint8_t code = uint8_t(sign(Qf) | (Df < Qf) << 1 | sign(Pf) << 2 | (Df < Pf) << 3 |
                                 sign(Zf) << 4 | (Wf < Zf) << 5);
    Out& o = out[i];
    o.p[0] = float(X);
    o.p[1] = float(Y);
    o.p[2] = Zf;
    o.p[3] = Wf;
    o.code = code;
    all_and &= code;
    all_or |= code;
  }
  for (uint32_t i = 0; i < uint32_t(count); i++) {
    std::memcpy(g_guest_base + dst + 16 * i, out[i].p, 16);
    g_guest_base[codes + i] = out[i].code;
  }
  // The status word keeps the condition codes of the last compare (W < Z of
  // the last point; every other C bit is clear for finite values).
  const float lw = out[n - 1].p[3], lz = out[n - 1].p[2];
  c.fpu.sw = uint16_t((c.fpu.sw & ~0x4700u) | (lw < lz ? 0x100u : lw == lz ? 0x4000u : 0u));
  Return(c, all_and ? 2 : (all_or ? 1 : 0), 20);
}

}  // namespace
}  // namespace recomp::tl

namespace recomp::gen {
void f_110072C0(::recomp::Ctx& c) {
  using namespace ::recomp::tl;
  const int32_t count = int32_t(Arg(c, 4));
  const Region w[2] = {{Arg(c, 2), count > 0 ? 16u * uint32_t(count) : 0u},
                       {Arg(c, 3), count > 0 ? uint32_t(count) : 0u}};
  Run(c, "slot18 TransformOutcode", Slot18, f_110072C0_lifted, w, 2);
}
}  // namespace recomp::gen
