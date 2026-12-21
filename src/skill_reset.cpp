// "Resetuj umiejętności": a button on the camp's skills screen (the shop's
// and the global map's "Umiejętności/Czary", where experience is spent) that
// puts the shown hero's skills and abilities back to what they started with
// and frees the experience spent since. Not in the original game.
//
// It works on the game's own data with the game's own functions:
// - The starting values come from 0x513DA0, which builds a new hero's stats
//   from his prototype; it is run on a scratch copy.
// - The screen keeps a snapshot of each hero (taken when it opens and by the
//   V button) and 0x626FA0 puts one back, hit points in proportion: that is
//   the X button. The reset has it put back the starting values instead,
//   then restores the snapshot and marks the hero as changed. So the reset
//   is pending like any other choice here: V keeps it, X or leaving the
//   screen undoes it.
//
// Experience is never created or lost: free = total - spent (+ debt), and
// the reset only lowers `spent` to its starting value.
#include <cstdint>
#include <cstring>
#include <initializer_list>
#include <optional>

#include "x86/lifted.h"
#include "x86/runtime.h"

namespace recomp::gen {
void f_006261A0_lifted(::recomp::Ctx& c);
void f_00626920_lifted(::recomp::Ctx& c);
}  // namespace recomp::gen

namespace {

using namespace recomp;

// The skills panel (constructor data 0x624F10; `this` of 0x6261A0):
//   +0x098 the UI (+0 and +4: the screen's size in pixels)
//   +0x118 -> its text surface    +0x14C its screen (vtable +0xCC: the hero)
//   +0x150 the hero's index       +0x190 the snapshots, kSnapSize each
// 0x626920 gets `this` + 0x94, a base class.
constexpr uint32_t kPressBase = 0x94;
constexpr uint32_t kSnapSize = 0x3C;
// The single-player camp's vtable. The network character screen (0x74214C)
// shows the same panel with its own rules for points: no button there.
constexpr uint32_t kCampVtable = 0x74091C;

// A hero's record: +0x14 his prototype's name, +0x20 his stats:
constexpr uint32_t kName = 0x14, kStats = 0x20;
constexpr uint32_t kStatsSize = 0x704;
constexpr uint32_t kTotal = 4, kSpent = 8, kDebt = 0x700;  // experience, floats
constexpr uint32_t kUse = 0x6C8;                           // Use/Steal, a byte
constexpr uint32_t kSkills = 0x6CB, kSkillCount = 6;       // the other skills (one unused)
constexpr uint32_t kPerks = 0x6D3, kPerkCount = 0x24;      // each ability's rank

// The button, in the panel's units (the screen as 800x600, less the panel's
// corner at 200,100): the gap under the skills.
constexpr int kLeft = 15, kTop = 150, kRight = 190, kBottom = 165, kCorner[2] = {200, 100};
constexpr char kLabel[] = "Resetuj umiej\xEAtno\x9C" "ci";  // Windows-1250
constexpr uint32_t kBright = 0xA7D7E4, kDim = 0x828282;     // as the prices

float RdF(uint32_t a) {
  float f;
  std::memcpy(&f, GPtr(a), 4);
  return f;
}
uint32_t Bits(float f) {
  uint32_t v;
  std::memcpy(&v, &f, 4);
  return v;
}

uint32_t Call(Ctx& c, uint32_t va, uint32_t self, std::initializer_list<uint64_t> args = {}) {
  c.ecx = self;
  return uint32_t(CallGuest(c, va, args));
}

// The caller's registers but eax, and guest stack for this file's own use.
class Frame {
 public:
  explicit Frame(Ctx& c) : c_(c), ecx_(c.ecx), edx_(c.edx), esp_(c.esp) {}
  ~Frame() {
    c_.ecx = ecx_;
    c_.edx = edx_;
    c_.esp = esp_;
  }
  uint32_t Alloc(uint32_t size) { return c_.esp -= (size + 3) & ~3u; }

 private:
  Ctx& c_;
  uint32_t ecx_, edx_, esp_;
};

bool InCamp(uint32_t panel) { return Rd32(Rd32(panel + 0x14C)) == kCampVtable; }

uint32_t Hero(Ctx& c, uint32_t panel) {
  const uint32_t screen = Rd32(panel + 0x14C);
  return Call(c, Rd32(Rd32(screen) + 0xCC), screen);
}

// What a hero starts with, in the order of a snapshot: Use/Steal, the other
// skills, the ability ranks; and the experience those cost.
struct Start {
  uint8_t levels[1 + kSkillCount + kPerkCount];
  uint32_t spent;
};

void Levels(uint32_t stats, uint8_t* out) {
  out[0] = Rd8(stats + kUse);
  std::memcpy(out + 1, GPtr(stats + kSkills), kSkillCount);
  std::memcpy(out + 1 + kSkillCount, GPtr(stats + kPerks), kPerkCount);
}

// Empty when there is nothing to reset: the hero has his starting skills, or
// no such start is known (no npcs row for his prototype).
std::optional<Start> ToReset(Ctx& c, uint32_t hero) {
  const uint32_t name = Rd32(hero + kName);
  if (!name || !Rd8(name)) return {};
  if (!Call(c, 0x5144D0, 0x7AF358, {name}) || !Call(c, 0x5145D0, 0x7AF378, {name})) return {};
  Frame f(c);
  const uint32_t fresh = f.Alloc(kStatsSize);
  std::memset(GPtr(fresh), 0, kStatsSize);
  Call(c, 0x513DA0, 0, {fresh, name});
  Start s;
  Levels(fresh, s.levels);
  s.spent = Rd32(fresh + kSpent);
  const uint32_t stats = hero + kStats;
  uint8_t now[sizeof s.levels];
  Levels(stats, now);
  if (!std::memcmp(now, s.levels, sizeof now)) return {};
  if (RdF(stats + kSpent) < RdF(fresh + kSpent)) return {};
  return s;
}

void Reset(Ctx& c, uint32_t panel, uint32_t hero, const Start& s) {
  const uint32_t snap = Rd32(panel + 0x190) + Rd32(panel + 0x150) * kSnapSize;
  uint8_t saved[kSnapSize];
  std::memcpy(saved, GPtr(snap), kSnapSize);
  std::memcpy(GPtr(snap), s.levels, sizeof s.levels);
  Wr32(snap + 0x2C, Rd32(hero + kStats + kTotal));
  Wr32(snap + 0x30, s.spent);
  Wr32(snap + 0x34, Rd32(hero + kStats + kDebt));
  Call(c, 0x626FA0, panel);  // put the snapshot back
  std::memcpy(GPtr(snap), saved, kSnapSize);
  Wr8(snap + 0x38, 1);       // changed: V and X apply
  Call(c, 0x625880, panel);  // recompute the hero, refill and redraw the lists
}

// One piece of the prices' plate (a 40x15 cell of the UI texture).
void Plate(Ctx& c, uint32_t panel, int x0, int x1, uint32_t u0, uint32_t u1) {
  const uint32_t fig = Call(c, 0x5FF3C0, panel, {0});
  if (!fig) return;
  Call(c, 0x5E70E0, fig,
       {Bits(6), Bits(100), Bits(float(kCorner[0] + x0)), Bits(float(kCorner[1] + kTop)),
        Bits(float(kCorner[0] + x1)), Bits(float(kCorner[1] + kBottom)), u0, 0x8A, u1, 0x99});
}

void DrawButton(Ctx& c, uint32_t panel) {
  Frame f(c);
  const bool enabled = ToReset(c, Hero(c, panel)).has_value();
  const uint32_t text = f.Alloc(sizeof kLabel), rect = f.Alloc(16);
  std::memcpy(GPtr(text), kLabel, sizeof kLabel);
  const int r[4] = {kLeft, kTop, kRight, kBottom};
  std::memcpy(GPtr(rect), r, sizeof r);
  const uint32_t surface = Rd32(Rd32(panel + 0x118));
  Call(c, 0x5FDC00, surface);  // GetDC
  Call(c, 0x5FDE20, surface, {text, rect, 0, enabled ? kBright : kDim, 1 /* centred */, 1});
  Call(c, 0x5FDC60, surface);  // ReleaseDC
  constexpr int kEnd = 8;      // the ends as they are, the middle stretched
  Plate(c, panel, kLeft, kLeft + kEnd, 0x7C, 0x7C + kEnd);
  Plate(c, panel, kLeft + kEnd, kRight - kEnd, 0x7C + kEnd, 0xA4 - kEnd);
  Plate(c, panel, kRight - kEnd, kRight, 0xA4 - kEnd, 0xA4);
}

}  // namespace

namespace recomp::gen {

// Redraws the panel's text and plates (thiscall, no arguments).
void f_006261A0(Ctx& c) {
  const uint32_t panel = c.ecx;
  f_006261A0_lifted(c);
  if (InCamp(panel)) DrawButton(c, panel);
}

// Left button pressed on the panel (thiscall; ?, x, y in pixels; ret 12).
void f_00626920(Ctx& c) {
  const uint32_t panel = c.ecx - kPressBase;
  if (!InCamp(panel)) return f_00626920_lifted(c);
  const int w = int(Rd32(Rd32(panel + 0x98))), h = int(Rd32(Rd32(panel + 0x98) + 4));
  const int x = int(Rd32(c.esp + 8)) * 800 / w - kCorner[0];
  const int y = int(Rd32(c.esp + 12)) * 600 / h - kCorner[1];
  if (x < kLeft || x >= kRight || y < kTop || y >= kBottom) return f_00626920_lifted(c);
  {
    Frame f(c);
    const uint32_t hero = Hero(c, panel);
    if (const auto start = ToReset(c, hero)) {
      Call(c, 0x5F7E60, Rd32(panel + 0x98), {0x793DF0, 0});  // buttons\camp\perk.wav
      Reset(c, panel, hero, *start);
    }
  }
  c.esp += 4 + 12;
}

}  // namespace recomp::gen
