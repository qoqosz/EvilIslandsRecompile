// The terrain's self-shadowing ray (the game's EnableSelfShadowing).
//
// 0x6C92C0 (thiscall on the landscape; one argument, a vertex's position;
// ret 4) walks a ray from a terrain vertex towards the sun over the vertex
// grid (33x33 per chunk, 12 bytes a vertex: x, y, z), one grid step at a
// time like a Bresenham line, and says whether the ground is in the way:
// eax = 1 for a free ray, 0 where a grid vertex is higher than the ray. The
// landscape's lighting asks it for every vertex it lights, and the lifted
// x87 code of the walk was 13% of a frame at the village gate with the
// option on. The code below is that walk in C++, step for step.
//
// State it reads: this+0x24C the chunk of the vertex asked about, 0x250 and
// 0x254 its column and row in it, 0x244 and 0x248 the steps in the two axes
// (signed counts; the ray's Bresenham deltas), 0x234 and 0x23C the rise of
// the ray per step in each, 0x258 an object whose +0xDC is read when the
// rise is negative. Where the ray leaves a chunk the neighbour comes from
// 0x6C8140 (the lifted one, called as the game does).
//
// Exactness: as in tl/tl.h, but the game's own code runs the x87 with
// 0x0E7F (PC=53, RC=chop): ray height + rise is rounded towards zero, twice,
// which is rounding the exact sum towards zero to a float. A non-finite
// value, or a sum that is not exact in a double (the two differ by more than
// 29 binary orders), hands the call to the lifted body.
// EVILISLANDS_TL_CHECK=1 compares both ways.
#include <cmath>
#include <cstdint>
#include <cstring>

#include "tl/tl.h"

namespace recomp::gen {
void f_006C92C0_lifted(::recomp::Ctx& c);
void f_006C8140(::recomp::Ctx& c);
}  // namespace recomp::gen

namespace recomp::tl {
namespace {

inline uint32_t Bits(float f) {
  uint32_t u;
  std::memcpy(&u, &f, 4);
  return u;
}

// z + r truncated to a float (the exact sum, rounded towards zero); false
// when the double sum is not exact.
inline bool AddChop(float z, float r, float* out) {
  const double a = z, b = r, s = a + b;
  const double bb = s - a;
  if ((a - (s - bb)) + (b - bb) != 0) return false;  // TwoSum's error
  float f = float(s);
  if (std::fabs(double(f)) > std::fabs(s)) f = std::nextafter(f, 0.0f);
  *out = f;
  return true;
}

void Ray(Ctx& c) {
  const uint32_t self = c.ecx, point = Arg(c, 0);
  const uint32_t chunk0 = Ld<uint32_t>(self + 0x24C);
  int32_t col = Ld<int32_t>(self + 0x250), row = Ld<int32_t>(self + 0x254);
  int32_t cx = Ld<int32_t>(chunk0 + 8), cy = Ld<int32_t>(chunk0 + 0xC);
  uint32_t v = Ld<uint32_t>(chunk0 + 0x180) + 12u * uint32_t(col + 33 * row);

  // Each axis: step count made positive, direction, and the rise per step.
  int32_t dx = Ld<int32_t>(self + 0x244), dy = Ld<int32_t>(self + 0x248);
  const uint32_t rx = Ld<uint32_t>(self + 0x234), ry = Ld<uint32_t>(self + 0x23C);
  int32_t sx = 1, sy = 1;
  uint32_t ax = rx, ay = ry;
  if (dx < 0 || (dx == 0 && (rx & 0x80000000u))) {
    ax = rx ^ 0x80000000u;
    sx = -1;
    dx = -dx;
  }
  if (dy < 0 || (dy == 0 && (ry & 0x80000000u))) {
    ay = ry ^ 0x80000000u;
    sy = -1;
    dy = -dy;
  }
  const int32_t limit = 2 * dx - dy;
  if ((ax | ay) & 0x80000000u) {  // a rise the game reads as negative
    const uint32_t o = Ld<uint32_t>(self + 0x258);
    return Return(c, Ld<uint32_t>(o + 0xDC) & 0x80000000u, 4);
  }
  float rise_x, rise_y, z = Ld<float>(point + 8);
  std::memcpy(&rise_x, &ax, 4);
  std::memcpy(&rise_y, &ay, 4);

  int32_t err = 0;
  const int32_t steps = dx > dy ? dx : dy;
  for (int32_t i = 0; i < steps; i++) {
    if (Ld<uint32_t>(v + 8) > Bits(z)) return Return(c, 0, 4);  // the ground is higher
    bool crossed = false;
    if (err <= limit) {
      if (!AddChop(z, rise_x, &z)) return ::recomp::gen::f_006C92C0_lifted(c);
      col += sx;
      err += 2 * dy;
      if (col == -1) {
        col = 31, cx--, crossed = true;
      } else if (col == 33) {
        col = 1, cx++, crossed = true;
      } else {
        v += 12u * uint32_t(sx);
      }
    }
    if (!crossed && (err >= dx || dx <= dy)) {
      if (!AddChop(z, rise_y, &z)) return ::recomp::gen::f_006C92C0_lifted(c);
      row += sy;
      err -= 2 * dx;
      if (row == -1) {
        row = 31, cy--, crossed = true;
      } else if (row == 33) {
        row = 1, cy++, crossed = true;
      } else {
        v += 12u * 33u * uint32_t(sy);
      }
    }
    if (crossed) {
      Ctx g = c;  // the guest call: thiscall 0x6C8140(cx, cy, 1, 1), ret 0x10
      g.esp -= 20;
      St<uint32_t>(g.esp, 0x6C94D6u);
      St<uint32_t>(g.esp + 4, uint32_t(cx));
      St<uint32_t>(g.esp + 8, uint32_t(cy));
      St<uint32_t>(g.esp + 12, 1);
      St<uint32_t>(g.esp + 16, 1);
      g.ecx = self;
      ::recomp::gen::f_006C8140(g);
      if (!g.eax) return Return(c, 1, 4);  // beyond the map: free
      v = Ld<uint32_t>(g.eax + 0x180) + 12u * uint32_t(col + 33 * row);
    }
  }
  Return(c, 1, 4);
}

}  // namespace
}  // namespace recomp::tl

namespace recomp::gen {
// Self-shadowing ray of the landscape (thiscall; the vertex; ret 4).
void f_006C92C0(::recomp::Ctx& c) {
  using namespace ::recomp::tl;
  const uint32_t self = c.ecx;
  const uint32_t rx = Ld<uint32_t>(self + 0x234), ry = Ld<uint32_t>(self + 0x23C);
  const float z = Ld<float>(Arg(c, 0) + 8);
  float fx, fy;
  std::memcpy(&fx, &rx, 4);
  std::memcpy(&fy, &ry, 4);
  if (!Finite(z) || !Finite(fx) || !Finite(fy)) return f_006C92C0_lifted(c);
  Run(c, "terrain self-shadow ray", Ray, f_006C92C0_lifted, nullptr, 0, 0x0E7F);
}
}  // namespace recomp::gen
