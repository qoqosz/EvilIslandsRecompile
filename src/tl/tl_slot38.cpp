// Vertex/colour interpolation of the T&L pipeline (tl.h).
#include "tl/tl.h"

namespace recomp::gen {
void f_1100CC80_lifted(::recomp::Ctx& c);
}

namespace recomp::tl {
namespace {

// Vtable slot 38 (0x1000CC80), stdcall (t, a, b, out), ret 0x10: linear
// interpolation of a 32-byte vertex record: with t the float argument (a
// raw float on the stack) and a, b, out pointers to records,
//   out.f[k] = float(((double(b.f[k]) - double(a.f[k])) * t) + a.f[k])
// for the floats at +0, 4, 8, 0xC, 0x18, 0x1C; and for the two packed
// colour dwords at +0x10 and +0x14 (byte channels c0..c3, low to high):
//   n = rint(float(double(b.c - a.c) * t))   (float-rounded, ties to even)
//   out.dword = ((a.c3 + n3) << 24) | ((a.c2 + n2) << 16) | ((a.c1 + n1) << 8) | (a.c0 + n0)
// with plain 32-bit arithmetic: a channel that over/underflows a byte
// bleeds into the next one (not clamped, not masked -- as the guest).
// eax at exit is (a.c1 + n1) << 8 of the second colour (+0x14).
//
// The guest reads then writes channel by channel; native reads everything
// first, so a non-identical overlap of out with a or b goes to the lifted
// body. A non-finite or unrepresentable value, or an integer outside
// int32, does too.
bool Overlap(uint32_t p, uint32_t q) { return uint64_t(p) < uint64_t(q) + 0x20 && uint64_t(q) < uint64_t(p) + 0x20; }

void Slot38(Ctx& c) {
  const uint32_t tbits = Arg(c, 0), pa = Arg(c, 1), pb = Arg(c, 2), po = Arg(c, 3);
  float tf;
  std::memcpy(&tf, &tbits, 4);
  if (!Finite(tf) || (tf != 0 && std::fabs(tf) < 0x1p-126f) || (pa != po && Overlap(pa, po)) ||
      (pb != po && Overlap(pb, po)))
    return gen::f_1100CC80_lifted(c);
  const double t = tf;
  static const uint32_t kOff[6] = {0, 4, 8, 0xC, 0x18, 0x1C};
  float res[6];
  for (int k = 0; k < 6; k++) {
    const float fa = Ld<float>(pa + kOff[k]), fb = Ld<float>(pb + kOff[k]);
    if (!Finite(fa) || !Finite(fb)) return gen::f_1100CC80_lifted(c);
    const double r = ((double(fb) - double(fa)) * t) + double(fa);
    if (!Fits(r)) return gen::f_1100CC80_lifted(c);
    res[k] = float(r);
  }
  uint32_t col[2];
  uint32_t x1_second = 0;
  for (int w = 0; w < 2; w++) {
    uint32_t x[4];
    for (int ch = 0; ch < 4; ch++) {
      const uint32_t ab = Ld<uint8_t>(pa + 0x10 + 4 * w + ch), bb = Ld<uint8_t>(pb + 0x10 + 4 * w + ch);
      const double prod = double(int32_t(bb) - int32_t(ab)) * t;
      if (!Fits(prod)) return gen::f_1100CC80_lifted(c);
      const float f = float(prod);
      if (!(std::fabs(double(f)) < 2147483000.0)) return gen::f_1100CC80_lifted(c);
      x[ch] = ab + uint32_t(int32_t(std::nearbyint(double(f))));
    }
    col[w] = (x[3] << 24) | (x[2] << 16) | (x[1] << 8) | x[0];
    x1_second = x[1];
  }
  for (int k = 0; k < 4; k++) St<float>(po + kOff[k], res[k]);
  St<uint32_t>(po + 0x10, col[0]);
  St<uint32_t>(po + 0x14, col[1]);
  St<float>(po + 0x18, res[4]);
  St<float>(po + 0x1C, res[5]);
  Return(c, x1_second << 8, 0x10);
}

}  // namespace
}  // namespace recomp::tl

namespace recomp::gen {
void f_1100CC80(::recomp::Ctx& c) {
  using namespace ::recomp::tl;
  const Region w{Arg(c, 3), 0x20};
  Run(c, "slot38 LerpVertex", Slot38, f_1100CC80_lifted, &w, 1);
}
}  // namespace recomp::gen
