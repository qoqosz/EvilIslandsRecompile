// Per-vertex point-light accumulation of the T&L pipeline (tl.h).
#include <initializer_list>

#include "tl/tl.h"

namespace recomp::gen {
void f_1100D910_lifted(::recomp::Ctx& c);
}

namespace recomp::tl {
namespace {

// Vtable slot 40 (0x1000D910), thiscall (this; pos, nrm, out, idx, count,
// lights, nlights, ambient), ret 0x20. The guest aligns its stack; its
// arguments are at the entry esp + 4 + 4 i as usual. For each vertex i of
// `count`: wa, wb = the two words at idx + 4 i; the vertex position is
// (x, y, z) = floats at pos + 64 (wa >> 2) + {0, 0x10, 0x20} + 4 (wa & 3)
// and its normal N likewise from nrm and wb (structure-of-arrays groups of
// four). With E = float at this->[4] (an object of the DLL):
//   D  = ((E.108 Nx + E.10C Ny) + E.110 Nz)           (doubles)
//   acc1 = float max(this+0x1C, float(E.114 D))       max(u, v) = u < v ? v : u
//   acc2 = float max(this+0x20, float(D E.118))
//   acc3 = float max(this+0x24, float(D E.11C))
// then for each of the `nlights` light pointers Lp (array `lights`):
//   d = L.{28,2C,30} - pos;  R2 = (dx dx + dy dy) + dz dz;  T = C418 - L.104 R2
//   if !(T < C41C):  inv = C428 / sqrt(R2);  dot = (nx Nx + ny Ny) + nz Nz
//   with n = d inv;  w = dot T;  acc1 = max(acc1, float(L.114 w)),
//   acc2 = max(acc2, float(L.118 w)),  acc3 = max(acc3, float(w L.11C))
// (acc kept as float values). Finally, with amb = float[3] at `ambient`:
//   c_k = min(float(acc_k + amb_k), 1.0f)   (min(a, 1) = a < 1 ? a : 1)
//   R = rint(float(c_1 C420)), G = rint(float(c_2 C42C)), B = rint(float(c_3 C434)),
//   A = rint(float(double(E.120) C438))     (ties to even)
//   out[i] = (A << 24) | (R << 16) | (G << 8) | B   (32-bit, as the guest)
// Returns count (0 if count <= 0). The status word keeps the condition codes
// of the last FCOMP (c_3 vs 1.0f).
//
// Vertices are independent and each writes only out[i], so a fallback
// (non-finite or denormal value, a zero distance (division), an
// unrepresentable float, an integer outside int32) hands vertices i..count-1
// to the lifted body by rewriting its idx/out/count arguments (it returns
// count - i, so eax is then fixed up). The guest's reads happen after the
// previous vertex's store, as here, so overlapping buffers behave alike.
inline bool Norm(float f) { return std::isfinite(f) && (f == 0 || std::fabs(f) >= 0x1p-126f); }
inline float Max(float u, float v) { return u < v ? v : u; }
inline float Min1(float a) { return a < 1.0f ? a : 1.0f; }

// rint of a float into int32; false if out of range.
inline bool Rint(float f, int32_t* out) {
  if (!(std::fabs(double(f)) < 2147483000.0)) return false;
  *out = int32_t(std::nearbyint(double(f)));
  return true;
}

// One vertex; false = hand over to the lifted body.
bool Vertex(const Ctx& c, uint32_t i, uint32_t* result, uint32_t* last_cc) {
  const uint32_t self = c.ecx;
  const uint32_t pos = Arg(c, 0), nrm = Arg(c, 1), idx = Arg(c, 3);
  const uint32_t lights = Arg(c, 5), amb = Arg(c, 7);
  const int32_t nl = int32_t(Arg(c, 6));
  const uint32_t e = Ld<uint32_t>(self + 4);
  const uint32_t wa = Ld<uint16_t>(idx + 4 * i), wb = Ld<uint16_t>(idx + 4 * i + 2);
  const uint32_t pn = nrm + ((wb >> 2) << 6) + 4 * (wb & 3);
  const uint32_t pp = pos + ((wa >> 2) << 6) + 4 * (wa & 3);
  const float e108 = Ld<float>(e + 0x108), e10c = Ld<float>(e + 0x10c), e110 = Ld<float>(e + 0x110),
              e114 = Ld<float>(e + 0x114), e118 = Ld<float>(e + 0x118), e11c = Ld<float>(e + 0x11c),
              e120 = Ld<float>(e + 0x120);
  const float nxf = Ld<float>(pn), nyf = Ld<float>(pn + 0x10), nzf = Ld<float>(pn + 0x20);
  const float px = Ld<float>(pp), py = Ld<float>(pp + 0x10), pz = Ld<float>(pp + 0x20);
  const float u1 = Ld<float>(self + 0x1c), u2 = Ld<float>(self + 0x20), u3 = Ld<float>(self + 0x24);
  const float k418 = Ld<float>(Va(0x10023418)), k41c = Ld<float>(Va(0x1002341c)),
              k428 = Ld<float>(Va(0x10023428)), k420 = Ld<float>(Va(0x10023420)),
              k42c = Ld<float>(Va(0x1002342c)), k434 = Ld<float>(Va(0x10023434)),
              k438 = Ld<float>(Va(0x10023438));
  const float all[] = {e108, e10c, e110, e114, e118, e11c, e120, nxf, nyf, nzf, px, py, pz,
                       u1, u2, u3, k418, k41c, k428, k420, k42c, k434, k438};
  for (float f : all)
    if (!Norm(f)) return false;
  const double Nx = nxf, Ny = nyf, Nz = nzf;
  const double D = ((double(e108) * Nx) + (double(e10c) * Ny)) + (double(e110) * Nz);
  const double E = double(e114) * D, F2 = D * double(e118), F3 = D * double(e11c);
  if (!Fits(E) || !Fits(F2) || !Fits(F3)) return false;
  float acc1 = Max(u1, float(E)), acc2 = Max(u2, float(F2)), acc3 = Max(u3, float(F3));
  for (int32_t j = 0; j < nl; j++) {
    const uint32_t l = Ld<uint32_t>(lights + 4u * uint32_t(j));
    const float lx = Ld<float>(l + 0x28), ly = Ld<float>(l + 0x2c), lz = Ld<float>(l + 0x30),
                k104 = Ld<float>(l + 0x104), cr = Ld<float>(l + 0x114), cg = Ld<float>(l + 0x118),
                cb = Ld<float>(l + 0x11c);
    for (float f : {lx, ly, lz, k104, cr, cg, cb})
      if (!Norm(f)) return false;
    const double dx = double(lx) - double(px), dy = double(ly) - double(py), dz = double(lz) - double(pz);
    const double R2 = ((dx * dx) + (dy * dy)) + (dz * dz);
    const double Q = double(k104) * R2;
    const double T = double(k418) - Q;
    if (!std::isfinite(T)) return false;
    if (T < double(k41c)) continue;
    const double sq = std::sqrt(R2);
    if (!(sq > 0) || !std::isfinite(sq)) return false;
    const double inv = double(k428) / sq;
    const double nx = dx * inv, ny = dy * inv, nz = dz * inv;
    const double dot = ((nx * Nx) + (ny * Ny)) + (nz * Nz);
    const double w = dot * T;
    const double g1 = double(cr) * w, g2 = double(cg) * w, g3 = w * double(cb);
    if (!Fits(g1) || !Fits(g2) || !Fits(g3)) return false;
    acc1 = Max(acc1, float(g1));
    acc2 = Max(acc2, float(g2));
    acc3 = Max(acc3, float(g3));
  }
  const float a0 = Ld<float>(amb), a1 = Ld<float>(amb + 4), a2 = Ld<float>(amb + 8);
  if (!Norm(a0) || !Norm(a1) || !Norm(a2)) return false;
  const double Rr = double(acc1) + double(a0), Gr = double(acc2) + double(a1), Br = double(acc3) + double(a2);
  if (!Fits(Rr) || !Fits(Gr) || !Fits(Br)) return false;
  const float cr_ = Min1(float(Rr)), cg_ = Min1(float(Gr)), cb_ = Min1(float(Br));
  const double Rs = double(cr_) * double(k420), Gs = double(cg_) * double(k42c),
               Bs = double(cb_) * double(k434), As = double(e120) * double(k438);
  if (!Fits(Rs) || !Fits(Gs) || !Fits(Bs) || !Fits(As)) return false;
  int32_t A, R, G, B;
  if (!Rint(float(As), &A) || !Rint(float(Rs), &R) || !Rint(float(Gs), &G) || !Rint(float(Bs), &B))
    return false;
  *result = (uint32_t(A) << 24) | (uint32_t(R) << 16) | (uint32_t(G) << 8) | uint32_t(B);
  // The last FCOMP of the vertex: float(c_3) against 1.0f (C0 if less, C3 if equal).
  *last_cc = float(Br) < 1.0f ? 0x100u : (float(Br) == 1.0f ? 0x4000u : 0u);
  return true;
}

void Slot40(Ctx& c) {
  const int32_t count = int32_t(Arg(c, 4));
  if (count <= 0) return Return(c, 0, 0x20);
  const uint32_t out = Arg(c, 2), idx = Arg(c, 3);
  uint32_t last_cc = 0;
  for (int32_t i = 0; i < count; i++) {
    uint32_t r;
    if (!Vertex(c, uint32_t(i), &r, &last_cc)) {
      const uint32_t esp = c.esp;
      St<uint32_t>(esp + 4 + 4 * 2, out + 4u * uint32_t(i));
      St<uint32_t>(esp + 4 + 4 * 3, idx + 4u * uint32_t(i));
      St<uint32_t>(esp + 4 + 4 * 4, uint32_t(count - i));
      gen::f_1100D910_lifted(c);
      St<uint32_t>(esp + 4 + 4 * 2, out);
      St<uint32_t>(esp + 4 + 4 * 3, idx);
      St<uint32_t>(esp + 4 + 4 * 4, uint32_t(count));
      c.eax = uint32_t(count);
      return;
    }
    St<uint32_t>(out + 4u * uint32_t(i), r);
  }
  c.fpu.sw = uint16_t((c.fpu.sw & ~0x4700u) | last_cc);
  Return(c, uint32_t(count), 0x20);
}

}  // namespace
}  // namespace recomp::tl

namespace recomp::gen {
void f_1100D910(::recomp::Ctx& c) {
  using namespace ::recomp::tl;
  const int32_t count = int32_t(Arg(c, 4));
  const Region w{Arg(c, 2), count > 0 && count < (1 << 26) ? 4u * uint32_t(count) : 0u};
  Run(c, "slot40 LightVertices", Slot40, f_1100D910_lifted, &w, 1);
}
}  // namespace recomp::gen
