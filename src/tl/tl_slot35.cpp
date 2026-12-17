// Per-record depth-to-alpha loop of the T&L pipeline (tl.h).
#include "tl/tl.h"

namespace recomp::gen {
void f_1100C850_lifted(::recomp::Ctx& c);
}

namespace recomp::tl {
namespace {

// Vtable slot 35 (0x1000C850), thiscall (this; buf, count), ret 8: for
// each of `count` 32-byte records at buf, from the LAST record down to the
// first, with a = float at this+0x78, b = this+0x6c, c = this+0x68,
// d = this+0x34, e = this+0x3c (doubles) and z = float at record+8:
//   t = a / (z b - c)                      (z b is exact)
//   if t < d: nothing (record untouched)
//   else: f = float((t - d) e); s = f < 255 ? f : 255 (as float);
//         n = round-to-nearest-even(float(K - s))  with K = float at 0x100233A8
//         alpha byte (bits 24..31 of the dword at record+0x14) =
//             min(old alpha, n << 24 as an unsigned dword) -- only the low
//             byte of n counts, the rest of the dword is kept.
// eax at exit is what the guest's last record left: the new dword at +0x14
// (store path), or the old eax with its low 16 bits replaced by the FNSTSW
// of the FCOM against d (skip path: TOP five below the entry's, C0 set,
// the sticky flags of the entry state plus PE if any operation up to there
// was inexact -- tracked below); entry eax for count == 0. The status word
// afterwards has the condition codes of the last compare (FCOMP against 255
// on the store path).
//
// Records are independent, so a fallback (non-finite or denormal value, a
// zero divisor, an unrepresentable float, an integer outside int32) hands
// the records not yet done (indices 0..i) to the lifted body by rewriting
// the count argument; the failing record is not written.
inline bool Norm(float f) { return std::isfinite(f) && (f == 0 || std::fabs(f) >= 0x1p-126f); }

// a + b was not exact / a * b was not exact / n / q was not exact (binary64).
inline bool InexactAdd(double a, double b) {
  const double s = a + b, bb = s - a;
  return ((a - (s - bb)) + (b - bb)) != 0;
}
inline bool InexactMul(double a, double b) { return std::fma(a, b, -(a * b)) != 0; }
inline bool InexactDiv(double n, double q, double r) { return std::fma(r, q, -n) != 0; }

void Slot35(Ctx& c) {
  const uint32_t buf = Arg(c, 0);
  const uint32_t count = Arg(c, 1);
  const uint32_t self = c.ecx;
  if (count == 0) return Return(c, c.eax, 8);
  if (int32_t(count) < 0) return gen::f_1100C850_lifted(c);
  const float fa = Ld<float>(self + 0x78), fb = Ld<float>(self + 0x6c), fc = Ld<float>(self + 0x68),
              fd = Ld<float>(self + 0x34);
  if (!Norm(fa) || !Norm(fb) || !Norm(fc) || !Norm(fd)) return gen::f_1100C850_lifted(c);
  const double a = fa, b = fb, cc = fc, d = fd;
  bool pe = (c.fpu.sw & 0x20) != 0;
  uint32_t eax = c.eax, last_cc = 0;
  for (uint32_t i = count; i-- > 0;) {
    const uint32_t rec = buf + 32u * i;
    bool ok = false;
    do {
      const float zf = Ld<float>(rec + 8);
      if (!Norm(zf)) break;
      const double p = double(zf) * b;  // 24 x 24 bits: exact
      const double q = p - cc;
      if (q == 0 || !std::isfinite(q)) break;
      const double t = a / q;
      if (!std::isfinite(t)) break;
      bool pe_i = pe || InexactAdd(p, -cc) || InexactDiv(a, q, t);
      if (t < d) {  // the guest's jb: skip the record
        eax = (eax & 0xFFFF0000u) | (((uint32_t(c.fpu.top) - 5) & 7) << 11) | (c.fpu.sw & 0x3Fu) |
              (pe_i ? 0x20u : 0u) | 0x100u;
        last_cc = 0x100;
        pe = pe_i;
        ok = true;
        break;
      }
      const float ke = Ld<float>(self + 0x3c), kk = Ld<float>(Va(0x100233a8));
      if (!Norm(ke) || !Norm(kk)) break;
      const double u = t - d;
      const double v = u * double(ke);
      if (!Fits(v)) break;
      const float f = float(v);
      const float s = f < 255.0f ? f : 255.0f;
      const double k = double(kk) - double(s);
      if (!Fits(k)) break;
      const float r1 = float(k);
      if (!(std::fabs(double(r1)) < 2147483000.0)) break;
      pe_i |= InexactAdd(t, -d) || InexactMul(u, double(ke)) || double(f) != v || double(r1) != k ||
              InexactAdd(double(kk), -double(s)) || std::nearbyint(double(r1)) != double(r1);
      const int32_t n = int32_t(std::nearbyint(double(r1)));
      const uint32_t old = Ld<uint32_t>(rec + 0x14);
      const uint32_t oa = old & 0xFF000000u, na = uint32_t(n) << 24;
      const uint32_t nv = (old & 0xFFFFFFu) | (na < oa ? na : oa);
      St<uint32_t>(rec + 0x14, nv);
      eax = nv;
      last_cc = f < 255.0f ? 0x100u : (f == 255.0f ? 0x4000u : 0u);
      pe = pe_i;
      ok = true;
    } while (false);
    if (ok) continue;
    // Records 0..i to the lifted body (it also returns for us).
    const uint32_t esp = c.esp;
    St<uint32_t>(esp + 8, i + 1);
    gen::f_1100C850_lifted(c);
    St<uint32_t>(esp + 8, count);
    return;
  }
  c.fpu.sw = uint16_t((c.fpu.sw & ~0x4700u) | last_cc | (pe ? 0x20u : 0u));
  Return(c, eax, 8);
}

}  // namespace
}  // namespace recomp::tl

namespace recomp::gen {
void f_1100C850(::recomp::Ctx& c) {
  using namespace ::recomp::tl;
  const uint32_t count = Arg(c, 1);
  const Region w{Arg(c, 0), count < (1u << 26) ? 32u * count : 0u};
  Run(c, "slot35 DepthAlpha", Slot35, f_1100C850_lifted, &w, 1);
}
}  // namespace recomp::gen
