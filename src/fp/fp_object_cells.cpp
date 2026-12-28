// The map cells an object stands on (0x5B6A80), the costliest single
// function of a map load.
//
// thiscall on the path-finding grid (object, remove), ret 8. An object's
// parts are boxes. Each box is put in place (the object's rotation, position
// and the ground's height there) and its six faces are sampled about every
// third of a unit; every sample falls into a half-unit cell of the grid, which
// keeps the lowest height a downward face has there and the highest an
// upward one has. The cells go to one of two lists of the grid (+0x14C, and
// +0x1A0 for parts with flag 0x400), which the rest of the function hands to
// the grid's own code (0x5B6740, 0x5B65B0, 0x5B8FA0: lifted, as before).
//
// A list is {entries, count, capacity, growth, int buckets[16] at +0x10, bool
// used at +0x50}; an entry {x, y, low, high, i8 a, i8 b, u8 rim, pad, next}.
// The guest looks every sample up in the chain of its bucket, (x + y) & 15,
// and grows the array a little at a time. Here a table with an entry number
// per grid cell finds it, and the finished list is written once: the same
// entries in the same order with the same chains (only the unused capacity
// and the padding byte differ).
//
// Exactness: a map load runs this with the x87 at 0x027F (PC=53, to nearest),
// the game's own code elsewhere at 0x0E7F (PC=53, towards zero). The
// arithmetic below runs with the host rounding the same way as the guest, so
// each double operation is the guest's, each float() its FST m32 and each
// Int() its FISTP; the order of operations is the guest's. Values out of
// the ranges of a map (NaNs too) go to the lifted body, which then does the
// whole call: nothing but what it writes again itself is written before. So
// do objects of type 0x50, which take another path.
//
// The guest's exception frame is left out: its handler only frees a
// temporary string.
//
// EVILISLANDS_TL_CHECK=1 works the lists out here, runs the lifted function,
// and compares them with those it leaves.
#pragma STDC FENV_ACCESS ON

#include <algorithm>
#include <cfenv>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <initializer_list>
#include <vector>

#include "tl/tl.h"
#include "x86/runtime.h"

namespace recomp::gen {
void f_005B6A80_lifted(::recomp::Ctx& c);
void f_004698A0(::recomp::Ctx& c);  // the i-th string of a list
void f_00480080(::recomp::Ctx& c);  // log a message
void f_004D9AA0(::recomp::Ctx& c);  // quaternion to matrix
void f_00517990(::recomp::Ctx& c);  // number of the part of that name, or -1
void f_005B65B0(::recomp::Ctx& c);
void f_005B6740(::recomp::Ctx& c);
void f_005B8FA0(::recomp::Ctx& c);
void f_005BD350(::recomp::Ctx& c);  // resize a list
void f_00700970(::recomp::Ctx& c);  // ~CString
}  // namespace recomp::gen

namespace recomp::tl {
namespace {

constexpr uint32_t kListA = 0x14C, kListB = 0x1A0;

struct Entry {
  int32_t x, y, low, high;
  int8_t a, b;
  uint8_t rim, pad;
  int32_t next;
};
static_assert(sizeof(Entry) == 24);

struct List {
  std::vector<Entry> entries;
  std::vector<int32_t> at;  // per grid cell: its entry + 1, 0 for none
  int32_t width = 0;  // of the grid `at` is for
  int32_t buckets[16];

  void Reset(int32_t w, int32_t h) {
    const size_t cells = size_t(w) * size_t(h);
    if (at.size() != cells || width != w) {
      at.assign(cells, 0);
      width = w;
    } else {
      for (const Entry& e : entries) at[size_t(e.y) * size_t(w) + size_t(e.x)] = 0;
    }
    entries.clear();
    for (int32_t& b : buckets) b = -1;
  }
};

struct Grid {
  uint32_t self;
  int32_t w, h;
  float zscale;  // height units per world unit
};

bool InRange(uint32_t p, int n, float limit) {
  for (int i = 0; i < n; i++)
    if (!(std::fabs(Ld<float>(p + 4u * uint32_t(i))) <= limit)) return false;
  return true;
}

// The host rounds as x87 control word `cw` says, while this lives.
class Rounding {
 public:
  explicit Rounding(uint32_t cw) : old_(std::fegetround()) {
    std::fesetround((cw & 0x0C00) ? FE_TOWARDZERO : FE_TONEAREST);
  }
  ~Rounding() { std::fesetround(old_); }

 private:
  int old_;
};

// FISTP m32 of an in-range value. Under Rounding, as everything below.
inline int32_t Int(float v) { return int32_t(std::rint(v)); }

// World coordinate to cell.
inline int32_t Cell(float v) { return Int(float(2.0 * double(v) - 0.5)); }

// The ground's height at (x, y); false for a table the guest would trap on.
bool Ground(const Grid& g, float x, float y, double* out) {
  const int32_t ix = Cell(x), iy = Cell(y);
  *out = 0;
  if (ix < 0 || iy < 0 || ix >= g.w || iy >= g.h) return true;
  const uint32_t cell =
      Ld<uint32_t>(Ld<uint32_t>(g.self + 0x269C) + 4u * uint32_t(iy)) + 9u * uint32_t(ix);
  uint32_t v = 0;
  if (Ld<uint8_t>(cell + 6) & 0x40) {  // 0x5B3160: the height kept before an object covered it
    const uint32_t first = Ld<uint32_t>(g.self + 0x110);
    const uint32_t n = uint32_t(int32_t(Ld<uint32_t>(g.self + 0x114) - first) >> 2);
    if (!n) return false;
    const uint32_t key = (uint32_t(int32_t(int16_t(ix))) << 16) + uint32_t(int32_t(int16_t(iy)));
    uint32_t node = Ld<uint32_t>(first + 4u * (key % n));
    while (node && Ld<uint32_t>(node + 4) != key) node = Ld<uint32_t>(node);
    if (node) v = Ld<uint16_t>(node + 8);
  } else {
    v = Ld<uint16_t>(cell + 4);
  }
  *out = double(int32_t(v)) / double(g.zscale);
  return true;
}

// 0x560E10: v = m v (three rows, four floats apart).
inline void Rotate(const float* m, float* v) {
  const double x = v[0], y = v[1], z = v[2];
  const double z2 = (z * m[10] + x * m[8]) + y * m[9];
  const double y2 = (z * m[6] + x * m[4]) + y * m[5];
  const double x2 = (z * m[2] + y * m[1]) + x * m[0];
  v[0] = float(x2), v[1] = float(y2), v[2] = float(z2);
}

// Samples the six faces of one part's box into `list`; false: not for us.
bool AddPart(const Grid& g, uint32_t cw, uint32_t object, uint32_t part, List* list) {
  if (!InRange(part + 4, 3, 1e6f) || !InRange(part + 0x14, 9, 1e6f)) return false;
  const uint32_t flags = Ld<uint32_t>(part);
  const int8_t kind_a = int8_t((flags >> 3) & 7), kind_b = int8_t((flags >> 6) & 0xF);
  float A[3], B[3], off1[3], off2[3], pos[3], m[11];
  std::memcpy(off1, g_guest_base + part + 4, 12);
  std::memcpy(A, g_guest_base + part + 0x14, 12);
  std::memcpy(B, g_guest_base + part + 0x20, 12);
  std::memcpy(off2, g_guest_base + part + 0x2C, 12);
  std::memcpy(pos, g_guest_base + object + 0x1C, 12);
  std::memcpy(m, g_guest_base + object + 0x54, sizeof m);

  const Rounding rounding(cw);
  double ground;
  if (!Ground(g, pos[0], pos[1], &ground)) return false;
  pos[2] = float(ground + pos[2]);

  float c[8][3] = {{B[0], A[1], A[2]}, {A[0], A[1], A[2]}, {A[0], B[1], A[2]}, {A[0], B[1], B[2]},
                   {B[0], B[1], B[2]}, {B[0], A[1], B[2]}, {B[0], A[1], A[2]}, {A[0], A[1], A[2]}};
  for (auto& p : c) {
    // The guest keeps the first sum on the x87 stack and stores the others.
    const double x = double(p[0]) + off2[0];
    const float y = float(double(off2[1]) + p[1]), z = float(double(off2[2]) + p[2]);
    p[0] = float(x + off1[0]), p[1] = float(double(y) + off1[1]), p[2] = float(double(z) + off1[2]);
    Rotate(m, p);
    for (int k = 0; k < 3; k++) p[k] = float(double(pos[k]) + p[k]);
  }
  float normal[6][3] = {{0, 0, -1}, {-1, 0, 0}, {0, 1, 0}, {0, 0, 1}, {1, 0, 0}, {0, -1, 0}};
  for (auto& n : normal) Rotate(m, n);

  for (int f = 0; f < 6; f++) {
    const float* o = c[f + 1];  // the face's corner; its edges go to c[f] and c[f + 2]
    float e1[3], e2[3];
    for (int k = 0; k < 3; k++) {
      e1[k] = float(double(c[f][k]) - o[k]);
      e2[k] = float(double(c[f + 2][k]) - o[k]);
    }
    const double l1 = std::sqrt(double(e1[1]) * e1[1] + double(e1[0]) * e1[0]);
    const double l2 = std::sqrt(double(e2[1]) * e2[1] + double(e2[0]) * e2[0]);
    const int32_t n1 = Int(float((l1 + l1) * 1.5)) + 2;
    const int32_t n2 = Int(float((l2 + l2) * 1.5)) + 2;
    for (int k = 0; k < 3; k++) {
      e1[k] = float(double(e1[k]) / double(n1));
      e2[k] = float(double(e2[k]) / double(n2));
    }
    const bool upward = normal[f][2] > 0;
    for (int32_t i = 0; i < n1; i++) {
      const double s = double(i) + 0.5;
      const double x0 = double(float(s * e1[0])) + o[0];
      const float y0 = float(double(float(s * e1[1])) + o[1]);
      const float z0 = float(double(float(s * e1[2])) + o[2]);
      for (int32_t j = 0; j < n2; j++) {
        const double t = double(j) + 0.5;
        const float px = float(x0 + float(t * e2[0]));
        const float py = float(double(y0) + float(t * e2[1]));
        const float pz = float(double(z0) + t * e2[2]);
        const int32_t x = Cell(px), y = Cell(py);
        if (x >= g.w || y >= g.h || x < 0 || y < 0) continue;
        const float zf = float(double(pz) * g.zscale);
        if (!(std::fabs(zf) < 0x1p30f)) return false;
        int32_t z = Int(zf);
        z = z > 0x3FC ? 0x3FC : z < 0 ? 0 : z;

        int32_t& at = list->at[size_t(y) * size_t(g.w) + size_t(x)];
        if (!at) {
          int32_t& bucket = list->buckets[(x + y) & 15];
          const int32_t n = int32_t(list->entries.size());
          list->entries.push_back(upward ? Entry{x, y, 0x7FFFFFFF, z, kind_a, kind_b, 0, 0, bucket}
                                         : Entry{x, y, z, 0, kind_a, kind_b, 0, 0, bucket});
          bucket = n;
          at = n + 1;
        }
        Entry& e = list->entries[size_t(at - 1)];
        if (upward) {
          if (z > e.high) e.high = z;
          if (kind_a < e.a) e.a = kind_a;
          if (kind_b < e.b) e.b = kind_b;
        } else if (z < e.low) {
          e.low = z;
        }
        if (i == 0 || j == 0 || i == n1 - 1 || j == n2 - 1) e.rim = 1;
      }
    }
  }
  return true;
}

// A guest call: stack arguments, `this` in ecx; the callee may pop or not.
void Call(Ctx& c, Fn f, uint32_t ret, uint32_t ecx, std::initializer_list<uint32_t> args) {
  const uint32_t esp = c.esp;
  c.esp -= 4u * uint32_t(args.size()) + 4;
  uint32_t p = c.esp;
  St<uint32_t>(p, ret);
  for (uint32_t a : args) St<uint32_t>(p += 4, a);
  c.ecx = ecx;
  f(c);
  c.esp = esp;
}

uint32_t CallVirtual(Ctx& c, uint32_t object, uint32_t slot, uint32_t from, uint32_t ret) {
  const uint32_t esp = c.esp;
  c.esp -= 4;
  St<uint32_t>(c.esp, ret);
  c.ecx = object;
  ::recomp::Dispatch(c, Ld<uint32_t>(Ld<uint32_t>(object) + slot), from);
  c.esp = esp;
  return c.eax;
}

// Works out both lists. False: the lifted body has to do this call.
bool Collect(Ctx& c, uint32_t self, uint32_t object, List lists[2], bool* any_b) {
  const Grid g{self, Ld<int32_t>(self + 0x26A0), Ld<int32_t>(self + 0x26A4), Ld<float>(self + 0x120)};
  if (g.w <= 0 || g.h <= 0 || g.w > 4096 || g.h > 4096) return false;
  if (!(g.zscale > 0x1p-20f && g.zscale < 0x1p20f)) return false;
  if (CallVirtual(c, object, 0x30, 0x5B6B4B, 0x5B6B4E) == 0x50) return false;
  if (!InRange(object + 0x1C, 3, 1e6f) || !InRange(object + 0x34, 4, 2.0f)) return false;
  lists[0].Reset(g.w, g.h);
  lists[1].Reset(g.w, g.h);
  *any_b = false;

  // The object's matrix: its rotation, its position, the last row.
  Call(c, gen::f_004D9AA0, 0x5B6C98, object + 0x34, {object + 0x54});
  St<uint32_t>(object + 0x60, Ld<uint32_t>(object + 0x1C));
  St<uint32_t>(object + 0x70, Ld<uint32_t>(object + 0x20));
  St<uint32_t>(object + 0x80, Ld<uint32_t>(object + 0x24));
  St<uint32_t>(object + 0x84, 0);
  St<uint32_t>(object + 0x88, 0);
  St<uint32_t>(object + 0x8C, 0);
  St<uint32_t>(object + 0x90, 0x3F800000);
  if (!InRange(object + 0x54, 11, 1e6f)) return false;
  for (uint32_t row = 0; row < 3; row++)
    if (!InRange(object + 0x54 + 16 * row, 3, 16.0f)) return false;

  uint32_t names = Ld<uint32_t>(object + 0x170) + 0x80;
  if (!Ld<uint32_t>(names + 8)) names = object + 0x110;
  for (int32_t i = 0; i < Ld<int32_t>(names + 8); i++) {
    c.esp -= 4;  // the CString
    const uint32_t name = c.esp;
    Call(c, gen::f_004698A0, 0x5B6D09, names, {name, uint32_t(i)});
    Call(c, gen::f_00517990, 0x5B6D1B, object, {Ld<uint32_t>(c.eax)});
    const int32_t part = int32_t(c.eax);
    if (part < 0)
      Call(c, gen::f_00480080, 0x5B6D60, 0,
           {0x79189C, Ld<uint32_t>(name), Ld<uint32_t>(object + 0xA4)});
    Call(c, gen::f_00700970, 0x5B6D2F, name, {});
    c.esp += 4;
    if (part < 0) continue;
    const uint32_t p = Ld<uint32_t>(object + 0x160) + 56u * uint32_t(part);
    const uint32_t flags = Ld<uint32_t>(p);
    if (flags & 0x800) continue;
    const bool b = flags & 0x400;
    *any_b |= b;
    if (!AddPart(g, c.fpu.cw, object, p, &lists[b])) return false;
  }
  return true;
}

void WriteList(Ctx& c, uint32_t at, const List& list) {
  constexpr uint32_t kKeep = 0xFFFFFFFFu;
  Call(c, gen::f_005BD350, 0x5B6B0E, at, {0, kKeep});
  if (Ld<uint8_t>(at + 0x50)) std::memset(g_guest_base + at + 0x10, 0xFF, 64);
  const uint32_t n = uint32_t(list.entries.size());
  if (!n) return;
  Call(c, gen::f_005BD350, 0x5B2E8D, at, {n, kKeep});
  std::memcpy(g_guest_base + Ld<uint32_t>(at), list.entries.data(), n * sizeof(Entry));
  std::memcpy(g_guest_base + at + 0x10, list.buckets, 64);
  St<uint8_t>(at + 0x50, 1);
}

void Finish(Ctx& c, uint32_t self, uint32_t object, uint32_t remove, const List lists[2], bool any_b) {
  if (any_b) Call(c, gen::f_005B6740, 0x5B76B8, self, {self + kListB, remove});
  Call(c, gen::f_005B65B0, 0x5B76CD, self, {self + kListA, remove});
  const uint32_t result = c.eax & 0xFF;

  // The cells' bounds, three wider on each side (0x5B2F40 for each list).
  int32_t x0 = 100000, x1 = 0, y0 = 100000, y1 = 0;
  for (int l = 0; l < 2; l++)
    for (const Entry& e : lists[l].entries) {
      x0 = std::min(x0, e.x), x1 = std::max(x1, e.x);
      y0 = std::min(y0, e.y), y1 = std::max(y1, e.y);
    }
  x0 -= 3, x1 += 3, y0 -= 3, y1 += 3;

  const uint8_t was = Ld<uint8_t>(self + 2);
  const bool now = was && (CallVirtual(c, object, 0xAC, 0x5B7760, 0x5B7766) & 0xFF);
  St<uint8_t>(self + 2, now);
  if (Ld<uint8_t>(self + 1)) {  // only note the bounds
    St(self + 4, std::min(Ld<int32_t>(self + 4), x0));
    St(self + 8, std::max(Ld<int32_t>(self + 8), x1));
    St(self + 0xC, std::min(Ld<int32_t>(self + 0xC), y0));
    St(self + 0x10, std::max(Ld<int32_t>(self + 0x10), y1));
  } else {
    Call(c, gen::f_005B8FA0, 0x5B77D2, self,
         {uint32_t(x0), uint32_t(x1), uint32_t(y0), uint32_t(y1)});
  }
  St<uint8_t>(self + 2, was);
  Return(c, result, 8);
}

constexpr char kName[] = "object cells 5B6A80";

// Compares the list the lifted body left at `at` with ours.
bool SameList(uint32_t at, const List& list, bool b) {
  const uint32_t n = uint32_t(list.entries.size());
  if (Ld<uint32_t>(at + 4) != n)
    return CheckedDiffers(kName, "count", at + 4, n, Ld<uint32_t>(at + 4)), false;
  if (!n) return true;
  for (uint32_t i = 0; i < 16; i++)
    if (Ld<int32_t>(at + 0x10 + 4 * i) != list.buckets[i])
      return CheckedDiffers(kName, "bucket", at + 0x10 + 4 * i, uint32_t(list.buckets[i]),
                            Ld<uint32_t>(at + 0x10 + 4 * i)), false;
  for (uint32_t i = 0; i < n; i++) {
    const uint32_t p = Ld<uint32_t>(at) + 24 * i;
    Entry want = list.entries[i], got = Ld<Entry>(p);
    got.pad = want.pad;                       // never set by the guest
    if (b && got.a == 4) want.a = 4;          // 0x5B6740 writes it later
    for (uint32_t k = 0; k < sizeof(Entry); k += 4) {
      uint32_t x, y;
      std::memcpy(&x, reinterpret_cast<const char*>(&want) + k, 4);
      std::memcpy(&y, reinterpret_cast<const char*>(&got) + k, 4);
      if (x != y) return CheckedDiffers(kName, "entry", p + k, x, y), false;
    }
  }
  return true;
}

void ObjectCells(Ctx& c) {
  static thread_local List lists[2];
  const Ctx entry = c;
  const uint32_t self = c.ecx, object = Arg(c, 0), remove = Arg(c, 1);
  bool any_b;
  const bool ours = Collect(c, self, object, lists, &any_b);
  if (!ours || Checking()) {
    c = entry;
    gen::f_005B6A80_lifted(c);
    if (ours) {
      CheckedCall(kName);
      if (SameList(self + kListA, lists[0], false)) SameList(self + kListB, lists[1], true);
    }
    return;
  }
  WriteList(c, self + kListA, lists[0]);
  WriteList(c, self + kListB, lists[1]);
  Finish(c, self, object, remove, lists, any_b);
}

}  // namespace
}  // namespace recomp::tl

namespace recomp::gen {
void f_005B6A80(::recomp::Ctx& c) {
  using namespace ::recomp::tl;
  if (!Native(c, 0x027F) && !Native(c, 0x0E7F)) return f_005B6A80_lifted(c);
  ObjectCells(c);
}
}  // namespace recomp::gen
