// Transform, outcode and projection loop of the T&L pipeline (tl.h).
#include <vector>

#include "tl/tl.h"

namespace recomp::gen {
void f_11005AE0_lifted(::recomp::Ctx& c);
}

namespace recomp::tl {
namespace {

// Vtable slot 9 (0x10005AE0), thiscall (this; matrix, src, dst, codes,
// count), ret 0x14: the structure-of-arrays sibling of slot 18. `count`
// records of four points; a record is 64 bytes at src (x[4], y[4], z[4], 16
// unused). Pass 1, per point j of record r (m = the 16 floats at `matrix`):
//   X = ((x m0 + m3) + y m1) + z m2        Y = ((x m4 + m7) + y m5) + z m6
//   Z = ((x m8 + m11) + y m9) + z m10      W = ((x m12 + m15) + y m13) + z m14
// (doubles), floats (X, Y, Z, W) written at dst + 16 (4 r + j), and the
// outcode byte at codes[4 r + j] exactly as slot 18 (bit0 sign(X+W),
// bit1 2W < X+W, bit2 sign(Y+W), bit3 2W < Y+W, bit4 sign(Z), bit5 W < Z,
// from the float-rounded values). Returns 2 if the AND of all codes is
// non-zero (also for count <= 0), 1 if the OR is non-zero. Otherwise (all
// points inside) pass 2 projects every written point in place, with the
// per-lane constants (numerator Kn, offsets Kx, Ky, DLL data at 0x100231C4
// ..0x100231F0; sx = float at this+0x30, sy = this+0x2C, all doubles):
//   lane 0: Kn=C4  Kx=C8  Ky=CC    lane 1: Kn=D0 Kx=D4 Ky=D8
//   lane 2: Kn=DC  Kx=E0  Ky=E4    lane 3: Kn=E8 Kx=EC Ky=F0
//   r = Kn / w (w the float just written; the division result stays double)
//   x' = (x r + Kx) sx    y' = (Ky - y r) sy    z' = z r    w' = r
// stored as floats; returns 0. The status word keeps the condition codes of
// the last FCOMP of pass 1 (W < Z of the last point).
//
// Native computes everything into a buffer and writes only when all is
// exact; any fallback (non-finite value, unrepresentable float, w == 0 in
// pass 2, overlapping src/dst/codes) hands the untouched call to the lifted
// body.
struct Out {
  float p[4];
};

bool Overlap(uint32_t a, uint64_t alen, uint32_t b, uint64_t blen) {
  return uint64_t(a) < uint64_t(b) + blen && uint64_t(b) < uint64_t(a) + alen;
}

void Slot9(Ctx& c) {
  const uint32_t mat = Arg(c, 0), src = Arg(c, 1), dst = Arg(c, 2), codes = Arg(c, 3);
  const int32_t count = int32_t(Arg(c, 4));
  if (count <= 0) return Return(c, 2, 0x14);
  if (count > (1 << 22)) return gen::f_11005AE0_lifted(c);
  const uint64_t nrec = uint64_t(count);
  if (Overlap(src, 64 * nrec, dst, 64 * nrec) || Overlap(src, 64 * nrec, codes, 4 * nrec) ||
      Overlap(dst, 64 * nrec, codes, 4 * nrec))
    return gen::f_11005AE0_lifted(c);
  float mf[16];
  std::memcpy(mf, g_guest_base + mat, sizeof mf);
  double m[16];
  for (int i = 0; i < 16; i++) {
    if (!Finite(mf[i])) return gen::f_11005AE0_lifted(c);
    m[i] = mf[i];
  }
  thread_local std::vector<Out> out;
  thread_local std::vector<uint8_t> code;
  out.resize(size_t(4 * nrec));
  code.resize(size_t(4 * nrec));
  uint8_t all_and = 0x3f, all_or = 0;
  uint32_t last_cc = 0;
  for (uint32_t r = 0; r < uint32_t(count); r++) {
    float xs[4], ys[4], zs[4];
    std::memcpy(xs, g_guest_base + src + 64 * r, 16);
    std::memcpy(ys, g_guest_base + src + 64 * r + 16, 16);
    std::memcpy(zs, g_guest_base + src + 64 * r + 32, 16);
    for (int j = 0; j < 4; j++) {
      if (!Finite(xs[j]) || !Finite(ys[j]) || !Finite(zs[j])) return gen::f_11005AE0_lifted(c);
      const double x = xs[j], y = ys[j], z = zs[j];
      const double X = ((x * m[0] + m[3]) + y * m[1]) + z * m[2];
      const double Y = ((x * m[4] + m[7]) + y * m[5]) + z * m[6];
      const double Z = ((x * m[8] + m[11]) + y * m[9]) + z * m[10];
      const double W = ((x * m[12] + m[15]) + y * m[13]) + z * m[14];
      const double Q = X + W, P = Y + W, D = W + W;
      if (!Fits(X) || !Fits(Y) || !Fits(Z) || !Fits(W) || !Fits(Q) || !Fits(P) || !Fits(D))
        return gen::f_11005AE0_lifted(c);
      const float Qf = float(Q), Pf = float(P), Df = float(D), Wf = float(W), Zf = float(Z);
      auto sign = [](float f) {
        uint32_t b;
        std::memcpy(&b, &f, 4);
        return b >> 31;
      };
      const uint8_t cd = uint8_t(sign(Qf) | (Df < Qf) << 1 | sign(Pf) << 2 | (Df < Pf) << 3 |
                                 sign(Zf) << 4 | (Wf < Zf) << 5);
      Out& o = out[4 * r + j];
      o.p[0] = float(X);
      o.p[1] = float(Y);
      o.p[2] = Zf;
      o.p[3] = Wf;
      code[4 * r + j] = cd;
      all_and &= cd;
      all_or |= cd;
      last_cc = Wf < Zf ? 0x100u : (Wf == Zf ? 0x4000u : 0u);
    }
  }
  uint32_t ret = all_and ? 2 : (all_or ? 1 : 0);
  if (ret == 0) {
    static const uint32_t kK[4][3] = {{0x100231c4, 0x100231c8, 0x100231cc},
                                      {0x100231d0, 0x100231d4, 0x100231d8},
                                      {0x100231dc, 0x100231e0, 0x100231e4},
                                      {0x100231e8, 0x100231ec, 0x100231f0}};
    const float fsx = Ld<float>(c.ecx + 0x30), fsy = Ld<float>(c.ecx + 0x2c);
    if (!Finite(fsx) || !Finite(fsy)) return gen::f_11005AE0_lifted(c);
    const double sx = fsx, sy = fsy;
    double kn[4], kx[4], ky[4];
    for (int j = 0; j < 4; j++) {
      const float a = Ld<float>(Va(kK[j][0])), b = Ld<float>(Va(kK[j][1])), d = Ld<float>(Va(kK[j][2]));
      if (!Finite(a) || !Finite(b) || !Finite(d)) return gen::f_11005AE0_lifted(c);
      kn[j] = a;
      kx[j] = b;
      ky[j] = d;
    }
    for (uint32_t i = 0; i < 4 * uint32_t(count); i++) {
      const int j = int(i & 3);
      Out& o = out[i];
      if (o.p[3] == 0) return gen::f_11005AE0_lifted(c);
      const double w = o.p[3];
      const double r = kn[j] / w;
      const double X = ((double(o.p[0]) * r) + kx[j]) * sx;
      const double Y = (ky[j] - (double(o.p[1]) * r)) * sy;
      const double Z = double(o.p[2]) * r;
      if (!Fits(r) || !Fits(X) || !Fits(Y) || !Fits(Z)) return gen::f_11005AE0_lifted(c);
      o.p[0] = float(X);
      o.p[1] = float(Y);
      o.p[2] = float(Z);
      o.p[3] = float(r);
    }
  }
  std::memcpy(g_guest_base + dst, out.data(), size_t(16 * 4 * nrec));
  std::memcpy(g_guest_base + codes, code.data(), size_t(4 * nrec));
  c.fpu.sw = uint16_t((c.fpu.sw & ~0x4700u) | last_cc);
  Return(c, ret, 0x14);
}

}  // namespace
}  // namespace recomp::tl

namespace recomp::gen {
void f_11005AE0(::recomp::Ctx& c) {
  using namespace ::recomp::tl;
  const int32_t count = int32_t(Arg(c, 4));
  const bool ok = count > 0 && count < (1 << 22);
  const Region w[2] = {{Arg(c, 2), ok ? 64u * uint32_t(count) : 0u}, {Arg(c, 3), ok ? 4u * uint32_t(count) : 0u}};
  Run(c, "slot9 TransformSoaOutcode", Slot9, f_11005AE0_lifted, w, 2);
}
}  // namespace recomp::gen
