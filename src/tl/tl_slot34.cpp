// Per-record rescale loop of the T&L pipeline (tl.h).
#include "tl/tl.h"

namespace recomp::gen {
void f_1100C480_lifted(::recomp::Ctx& c);
}

namespace recomp::tl {
namespace {

// Vtable slot 34 (0x1000C480), thiscall (this; buf, count), ret 8:
// `count` records of 32 bytes at buf (floats x, y, z, w, ...). With
// u = float at this+0x2c, v = float at this+0x30, K* the DLL's constants,
// per record: if w == Kcmp, w = Krepl; r = Kdiv / w; then
//   y = ((-y r) + Ky) u     x = ((x r) + Kx) v     z = z r     w = r
// stored as floats (x, y, z, w at +0, +4, +8, +12). eax is set as the
// guest's last FNSTSW leaves it (see the end of Slot34).
//
// The guest has three copies of the loop (even records of a pair, odd
// records, a tail) with separate constant copies at 0x1002331C..0x10023357;
// native requires the three copies equal (else lifted) so that a fallback
// may restart anywhere. Quirk: x87 fcom of NaN is "equal"; non-finite
// inputs go to the lifted body anyway. A fallback (non-finite value, zero
// divisor, unrepresentable float) rewrites the stack args to the remaining
// records and lets the lifted body finish; the failing record is not written.
struct Consts {
  uint32_t cmp, repl, div, kx, ky;
};
constexpr Consts kSets[3] = {{Va(0x1002331c), Va(0x10023320), Va(0x10023324), Va(0x1002332c), Va(0x10023330)},
                             {Va(0x10023334), Va(0x10023340), Va(0x10023344), Va(0x10023350), Va(0x10023354)},
                             {Va(0x10023328), Va(0x10023338), Va(0x1002333c), Va(0x10023348), Va(0x1002334c)}};

void Slot34(Ctx& c) {
  const uint32_t buf = Arg(c, 0);
  const int32_t count = int32_t(Arg(c, 1));
  float K[5];
  for (int j = 0; j < 5; j++) {
    const uint32_t a0 = (&kSets[0].cmp)[j], a1 = (&kSets[1].cmp)[j], a2 = (&kSets[2].cmp)[j];
    uint32_t b0 = Ld<uint32_t>(a0);
    if (b0 != Ld<uint32_t>(a1) || b0 != Ld<uint32_t>(a2)) return gen::f_1100C480_lifted(c);
    K[j] = Ld<float>(a0);
    if (!Finite(K[j])) return gen::f_1100C480_lifted(c);
  }
  const float uf = Ld<float>(c.ecx + 0x2c), vf = Ld<float>(c.ecx + 0x30);
  if (!Finite(uf) || !Finite(vf)) return gen::f_1100C480_lifted(c);
  const double u = uf, v = vf, kcmp = K[0], krepl = K[1], kdiv = K[2], kx = K[3], ky = K[4];
  uint32_t last_cc = 0;
  for (int32_t i = 0; i < count; i++) {
    const uint32_t p = buf + 32u * uint32_t(i);
    float in[4];
    std::memcpy(in, g_guest_base + p, 16);
    last_cc = in[3] == in[3] ? (double(in[3]) == kcmp ? 0x4000u : (double(in[3]) < kcmp ? 0x100u : 0u)) : 0x4500u;
    bool ok = Finite(in[0]) && Finite(in[1]) && Finite(in[2]) && Finite(in[3]);
    double w = in[3];
    if (ok && w == kcmp) w = krepl;
    if (ok && w != 0) {
      const double r = kdiv / w;
      const double Y = ((-double(in[1]) * r) + ky) * u;
      const double X = ((double(in[0]) * r) + kx) * v;
      const double Z = double(in[2]) * r;
      if (Fits(r) && Fits(X) && Fits(Y) && Fits(Z)) {
        const float o[4] = {float(X), float(Y), float(Z), float(r)};
        std::memcpy(g_guest_base + p, o, 16);
        continue;
      }
    }
    const uint32_t esp = c.esp;
    St<uint32_t>(esp + 4, p);
    St<uint32_t>(esp + 8, uint32_t(count - i));
    gen::f_1100C480_lifted(c);
    // The callee popped its args; put them back so the dead stack slots
    // are as the caller left them (the checked mode reruns the lifted body).
    St<uint32_t>(esp + 4, buf);
    St<uint32_t>(esp + 8, uint32_t(count));
    return;
  }
  // eax is whatever the last FNSTSW AX left (a caller-clobbered scratch,
  // but modelled): for count > 0 the status word at the last record's FCOM
  // (TOP three below the entry's, C3/C0 for w == / < Kcmp, the sticky
  // flags from the entry state plus PE, which the loop's inexact float
  // stores and division all but always set); else n & 1.
  uint32_t eax = uint32_t(count) & 1;
  if (count > 0) {
    eax = ((uint32_t(c.fpu.top) - 3) & 7) << 11 | (c.fpu.sw & 0x3Fu) | 0x20u | last_cc;
    // The last FCOM also leaves its condition codes (C1 cleared) in sw.
    c.fpu.sw = uint16_t((c.fpu.sw & ~0x4700u) | last_cc);
  }
  Return(c, eax, 8);
}

}  // namespace
}  // namespace recomp::tl

namespace recomp::gen {
void f_1100C480(::recomp::Ctx& c) {
  using namespace ::recomp::tl;
  const int32_t count = int32_t(Arg(c, 1));
  const Region w{Arg(c, 0), count > 0 ? 32u * uint32_t(count) : 0u};
  Run(c, "slot34 RescaleRecords", Slot34, f_1100C480_lifted, &w, 1);
}
}  // namespace recomp::gen
