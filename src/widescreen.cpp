// Screens wider than 4:3 without stretching.
//
// The game computes its projection for a 4:3 screen whatever the screen is,
// and its UI in units of a 800x600 screen: figures placed in front of the
// same camera, and text surfaces and mouse positions scaled by the screen's
// width / 800 and height / 600. On a wide screen all of it came out wide.
//
// Here the camera sees more to the left and right instead. What it showed at
// 4:3 fills the 4:3 rectangle in the middle of the screen, the UI's figures
// with it, so the UI (the object at 0x7C7D50) is told that rectangle's width
// as the screen's (+0; +4 is the height). Its pixels are then relative to the
// rectangle: they are moved where they meet the screen, which is in the blits
// of its text surfaces, the clears and the mouse messages. A mouse position
// left of the rectangle is negative. Looking for what is under it in the
// world is by the screen's own pixels again, as the camera draws there.
//
// The panels of the game screen stand at the screen's edges, not at the
// rectangle's: those of its left and right side have an anchor, how far they
// are moved from their place in the rectangle. It is in effect (g_anchor)
// while such a panel draws, and while it looks for the mouse in itself.
#include "widescreen.h"

#include <cstring>
#include <unordered_map>

#include "x86/lifted.h"
#include "x86/runtime.h"

namespace recomp::gen {
void f_004F0E80_lifted(::recomp::Ctx& c);
void f_005F4990_lifted(::recomp::Ctx& c);
void f_005F76A0_lifted(::recomp::Ctx& c);
void f_005F76E0_lifted(::recomp::Ctx& c);
void f_005F7740_lifted(::recomp::Ctx& c);
void f_005F7780_lifted(::recomp::Ctx& c);
void f_005F77C0_lifted(::recomp::Ctx& c);
void f_005F7800_lifted(::recomp::Ctx& c);
void f_005F7840_lifted(::recomp::Ctx& c);
void f_005F7880_lifted(::recomp::Ctx& c);
void f_00630010_lifted(::recomp::Ctx& c);
void f_005FD3D0_lifted(::recomp::Ctx& c);
void f_005FDA80_lifted(::recomp::Ctx& c);
void f_005F7CA0_lifted(::recomp::Ctx& c);
void f_005F7E00_lifted(::recomp::Ctx& c);
void f_005FCC00_lifted(::recomp::Ctx& c);
void f_005FD3A0_lifted(::recomp::Ctx& c);
void f_005FEB90_lifted(::recomp::Ctx& c);
void f_005FEBF0_lifted(::recomp::Ctx& c);
void f_005FECC0_lifted(::recomp::Ctx& c);
void f_005FED00_lifted(::recomp::Ctx& c);
void f_005FFCC0_lifted(::recomp::Ctx& c);
void f_005FFD30_lifted(::recomp::Ctx& c);
void f_00645210_lifted(::recomp::Ctx& c);
void f_006462A0_lifted(::recomp::Ctx& c);
void f_0065E580_lifted(::recomp::Ctx& c);
void f_005E6D90_lifted(::recomp::Ctx& c);
void f_005EB210_lifted(::recomp::Ctx& c);
void f_0056C350_lifted(::recomp::Ctx& c);
void f_005659D0_lifted(::recomp::Ctx& c);
void f_00565790_lifted(::recomp::Ctx& c);
void f_005656A0_lifted(::recomp::Ctx& c);
void f_005041F0_lifted(::recomp::Ctx& c);
void f_00639D60_lifted(::recomp::Ctx& c);
void f_006159E0_lifted(::recomp::Ctx& c);
void f_00603D00_lifted(::recomp::Ctx& c);
void f_00622860_lifted(::recomp::Ctx& c);
void f_00622D40_lifted(::recomp::Ctx& c);
void f_0060F050_lifted(::recomp::Ctx& c);
void f_0062C9C0_lifted(::recomp::Ctx& c);
void f_0062EE30_lifted(::recomp::Ctx& c);
}  // namespace recomp::gen

namespace {

using namespace recomp;

// The display (null before it exists): +0x18 its back buffer, with its
// width and height at +0x14 and +0x18.
constexpr uint32_t kDisplay = 0x7AF080;
constexpr uint32_t kBackBuffer = 0x18, kWidth = 0x14, kHeight = 0x18;

// The UI's code: its clears have rectangles in its own pixels.
constexpr uint32_t kUiCode = 0x5E0000, kUiCodeEnd = 0x680000;

int g_width = 0;   // the screen's, once the UI exists
int g_offset = 0;  // of the 4:3 rectangle from the screen's left edge
int g_anchor = 0;      // of the panel at work, in pixels
bool g_whole = false;  // a surface for the whole screen is being made or placed
// The camera's stacks of matrices: +0x1C to the screen, for what is all in the
// view; +0x24 to clip space, for what crosses its edges (0x4E9010) and for the
// test which of the two it is (0x4F16A0). Their counts follow them.
constexpr uint32_t kStacks[2] = {0x1C, 0x24};
bool g_moved = false;  // DrawModelsWith changed their tops
uint32_t g_tops[2];    // where these are, and what they were
float g_plain[2][16];
std::unordered_map<uint32_t, int> g_tips;  // the anchors of the tooltips

// A text surface: +0x04 its UI, +0x24 its rectangle.
constexpr uint32_t kSurfaceUi = 0x04, kSurfaceRect = 0x24;

void Shift(uint32_t va, int by) { Wr32(va, Rd32(va) + uint32_t(by)); }

// Runs a mouse handler of the UI with argument `x_arg` relative to the
// rectangle.
void Mouse(Ctx& c, void (*lifted)(Ctx&), int x_arg) {
  Shift(c.esp + 4 + 4 * uint32_t(x_arg), -g_offset);
  lifted(c);
}

// Runs a query of the scene with the UI's x coordinates, the first `n` of
// `at`, `step` apart, moved to the screen's for the time of the call.
void InScene(Ctx& c, void (*lifted)(Ctx&), uint32_t at, int n = 1, uint32_t step = 0) {
  for (int i = 0; i < n; ++i) Shift(at + i * step, g_offset);
  lifted(c);
  for (int i = 0; i < n; ++i) Shift(at + i * step, -g_offset);
}

// The panels of the game screen by their vtables; the others (the party, the
// messages) stay in the middle.
int Anchor(uint32_t panel) {
  switch (Rd32(panel)) {
    case 0x7426F8:  // the hero
    case 0x742980:  // the buttons under it
    case 0x742530:  // the left dial
    case 0x74279C:  // and what is next to it
      return -g_offset;
    case 0x742660:  // the minimap
    case 0x7428E4:  // the buttons under it
    case 0x7425C8:  // the right dial
    case 0x74283C:  // and what is next to it
      return g_offset;
    case 0x742F64: {  // a tooltip
      const auto it = g_tips.find(panel);
      return it == g_tips.end() ? 0 : it->second;
    }
  }
  return g_anchor;
}

// The cursor object (0x7C7BD8) keeps the mouse's x on the screen here, and a
// thread of its own refreshes it. This makes it relative to the rectangle for
// a function that reads it with its first instructions.
constexpr uint32_t kCursorX = 0x7C7C50;
void WithMouse(Ctx& c, void (*lifted)(Ctx&)) {
  static bool within = false;
  if (within || !g_offset) return lifted(c);
  within = true;
  const uint32_t x = Rd32(kCursorX), moved = x - uint32_t(g_offset);
  Wr32(kCursorX, moved);
  lifted(c);
  if (Rd32(kCursorX) == moved) Wr32(kCursorX, x);
  within = false;
}

// The screens of the camp are black around their panels, and the row of items
// runs over the edge of the UI: paints both sides of the rectangle black.
void DrawCampScreen(Ctx& c, void (*lifted)(Ctx&)) {
  lifted(c);
  if (!g_offset) return;
  const uint32_t eax = c.eax, device = Rd32(Rd32(kDisplay) + 0x54);
  const uint32_t height = Rd32(Rd32(Rd32(kDisplay) + kBackBuffer) + kHeight);
  c.esp -= 32;
  const uint32_t rects = c.esp;
  const uint32_t sides[8] = {0, 0, uint32_t(g_offset), height,
                             uint32_t(g_width - g_offset), 0, uint32_t(g_width), height};
  std::memcpy(GPtr(rects), sides, sizeof sides);
  // IDirect3DDevice7::Clear: the target only, to opaque black.
  CallGuest(c, Rd32(Rd32(device) + 0x28), {device, 2, rects, 1, 0xFF000000u, 0x3F800000u, 0});
  c.esp += 32;
  c.eax = eax;
}

void With(Ctx& c, int anchor, void (*lifted)(Ctx&)) {
  const int was = g_anchor;
  g_anchor = anchor;
  lifted(c);
  g_anchor = was;
}

// How far the anchor moves what is at distance 1 from the camera: there the
// rectangle is 4/3 of 2 * tan(angle / 2) wide, as in the game's own placing of
// figures (0x5E6FA0).
float AnchorSlope() {
  return float(g_anchor) / float(g_width - 2 * g_offset) * 2 * 0.48157462f;
}

// Makes x += k z in the camera's matrices (row-major, for column vectors)
// before the rest of them, for the time of the call.
void DrawModelsWith(Ctx& c, int anchor, uint32_t viewer, void (*lifted)(Ctx&)) {
  const uint32_t camera = Rd32(viewer + 8);
  if (!anchor || g_anchor || !Rd32(camera + kStacks[0] + 4) || !Rd32(camera + kStacks[1] + 4))
    return With(c, anchor, lifted);
  const int was = g_anchor;
  g_anchor = anchor;
  const float k = AnchorSlope();
  for (int i = 0; i < 2; ++i) {
    g_tops[i] = Rd32(camera + kStacks[i]) + 64 * (Rd32(camera + kStacks[i] + 4) - 1);
    std::memcpy(g_plain[i], GPtr(g_tops[i]), sizeof g_plain[i]);
    float m[16];
    std::memcpy(m, g_plain[i], sizeof m);
    for (int r = 0; r < 4; ++r) m[4 * r + 2] += k * m[4 * r];
    std::memcpy(GPtr(g_tops[i]), m, sizeof m);
  }
  g_moved = true;
  lifted(c);
  g_moved = false;
  for (int i = 0; i < 2; ++i) std::memcpy(GPtr(g_tops[i]), g_plain[i], sizeof g_plain[i]);
  g_anchor = was;
}

}  // namespace

ei::Frame43 ei::Fit43(int w, int h) {
  const int fit = h * 4 / 3;
  if (w <= fit) return {0, w};
  return {(w - fit) / 2, fit};
}

int ei::PreviewMargin(int h) {
  return g_width ? h * g_offset / g_width : 0;
}

void ei::PlaceUiClear(uint32_t caller, int32_t* left, int32_t*, int32_t* right, int32_t*) {
  if (!g_offset || caller < kUiCode || caller >= kUiCodeEnd) return;
  // A clear of the UI's whole width is one of the whole screen.
  if (*left <= 0 && *right >= g_width - 2 * g_offset) {
    *left = 0;
    *right = g_width;
  } else {
    *left += g_offset + g_anchor;
    *right += g_offset + g_anchor;
  }
}

namespace recomp::gen {

// Builds the projection matrix (stdcall: out, angle, aspect, near, far).
// The caller at 0x500C7B passes 4/3 for the aspect; the angle is that
// width's.
void f_004F0E80(Ctx& c) {
  const uint32_t caller = Rd32(c.esp), out = Rd32(c.esp + 4);
  f_004F0E80_lifted(c);
  if (caller != 0x500C80) return;
  const uint32_t display = Rd32(kDisplay);
  const uint32_t back = display ? Rd32(display + kBackBuffer) : 0;
  if (!back) return;
  const int w = int(Rd32(back + kWidth)), h = int(Rd32(back + kHeight));
  float m0;
  std::memcpy(&m0, GPtr(out), 4);
  m0 = m0 * float(ei::Fit43(w, h).width) / float(w);
  std::memcpy(GPtr(out), &m0, 4);
}

// The UI's constructor (thiscall: display): takes the screen's size from the
// back buffer and makes its fonts for it.
void f_005F4990(Ctx& c) {
  const uint32_t back = Rd32(Rd32(c.esp + 4) + kBackBuffer);
  const int w = int(Rd32(back + kWidth)), h = int(Rd32(back + kHeight));
  const ei::Frame43 f = ei::Fit43(w, h);
  g_width = w;
  g_offset = f.offset;
  Wr32(back + kWidth, uint32_t(f.width));
  f_005F4990_lifted(c);
  Wr32(back + kWidth, uint32_t(w));
}

// The UI's mouse messages (thiscall: keys, x, y).
void f_005F76A0(Ctx& c) { Mouse(c, f_005F76A0_lifted, 1); }
void f_005F76E0(Ctx& c) { Mouse(c, f_005F76E0_lifted, 1); }
void f_005F7740(Ctx& c) { Mouse(c, f_005F7740_lifted, 1); }
void f_005F7780(Ctx& c) { Mouse(c, f_005F7780_lifted, 1); }
void f_005F77C0(Ctx& c) { Mouse(c, f_005F77C0_lifted, 1); }
void f_005F7800(Ctx& c) { Mouse(c, f_005F7800_lifted, 1); }
void f_005F7840(Ctx& c) { Mouse(c, f_005F7840_lifted, 1); }
// The wheel's (thiscall: keys, delta, x, y).
void f_005F7880(Ctx& c) { Mouse(c, f_005F7880_lifted, 2); }

// The global map's mouse move (thiscall: keys, x, y). Its frame routine calls
// it too, with GetCursorPos.
void f_00630010(Ctx& c) {
  if (Rd32(c.esp) == 0x62F09B) return Mouse(c, f_00630010_lifted, 1);
  f_00630010_lifted(c);
}

// Copies the back buffer under a text surface into it (thiscall).
void f_005FD3D0(Ctx& c) {
  const uint32_t rect = c.ecx + kSurfaceRect;
  Shift(rect, g_offset);
  Shift(rect + 8, g_offset);
  f_005FD3D0_lifted(c);
  Shift(rect, -g_offset);
  Shift(rect + 8, -g_offset);
}

// Draws a text surface to the back buffer, clipped to the UI's size
// (thiscall).
void f_005FDA80(Ctx& c) {
  const uint32_t rect = c.ecx + kSurfaceRect, ui = Rd32(c.ecx + kSurfaceUi);
  const uint32_t width = Rd32(ui);
  const int by = g_offset + g_anchor;
  Shift(rect, by);
  Shift(rect + 8, by);
  Wr32(ui, uint32_t(g_width));
  f_005FDA80_lifted(c);
  Wr32(ui, width);
  Shift(rect, -by);
  Shift(rect + 8, -by);
}

// The surfaces that take a copy of the screen, to stand behind a dialog, are
// the whole screen's: at these calls their rectangle, all of the UI's 800x600,
// becomes it.
void f_005FCC00(Ctx& c) {
  const uint32_t caller = Rd32(c.esp);
  g_whole = caller == 0x5F5481 || caller == 0x5F557F || caller == 0x6571A5;
  f_005FCC00_lifted(c);
  g_whole = false;
}
void f_005FD3A0(Ctx& c) {
  const uint32_t caller = Rd32(c.esp);
  g_whole = caller == 0x5F5452 || caller == 0x5F5550 || caller == 0x62E5F9;
  f_005FD3A0_lifted(c);
  g_whole = false;
}
// UI units to pixels (thiscall: rectangle, changed in place).
void f_005F7CA0(Ctx& c) {
  const uint32_t r = Rd32(c.esp + 4);
  const bool whole = g_whole && !Rd32(r) && Rd32(r + 8) == 800;
  f_005F7CA0_lifted(c);
  if (!whole) return;
  Wr32(r, uint32_t(-g_offset));
  Wr32(r + 8, uint32_t(g_width - g_offset));
}

// A point in pixels to UI units (thiscall: point, changed in place).
// Not a position at 0x65E796: the size of the cursor. At the other two, the
// panels' own look at where the mouse is, it is the screen's position.
void f_005F7E00(Ctx& c) {
  const uint32_t caller = Rd32(c.esp);
  if (caller != 0x65E796) Shift(Rd32(c.esp + 4), -g_anchor);
  if (caller == 0x5FEC14 || caller == 0x5FED25) Shift(Rd32(c.esp + 4), -g_offset);
  f_005F7E00_lifted(c);
}

// The panels (thiscall). Drawing: a panel's figures; the hero's panel, which
// has a model too (its argument is the viewer); the texts.
void f_005FEB90(Ctx& c) { With(c, Anchor(c.ecx), f_005FEB90_lifted); }
void f_006462A0(Ctx& c) { DrawModelsWith(c, Anchor(c.ecx), Rd32(c.esp + 4), f_006462A0_lifted); }
void f_005FECC0(Ctx& c) { With(c, Anchor(c.ecx), f_005FECC0_lifted); }
// A figure (thiscall: viewer), at x, y, z = +0x1C, +0x20, +0x24 before the
// camera.
void f_005E6D90(Ctx& c) {
  if (!g_anchor) return f_005E6D90_lifted(c);
  const uint32_t at = c.ecx + 0x1C;
  float moved[2][16];
  for (int i = 0; g_moved && i < 2; ++i) {
    std::memcpy(moved[i], GPtr(g_tops[i]), sizeof moved[i]);
    std::memcpy(GPtr(g_tops[i]), g_plain[i], sizeof g_plain[i]);
  }
  float x, z;
  std::memcpy(&x, GPtr(at), 4);
  std::memcpy(&z, GPtr(at + 8), 4);
  const float to = x + AnchorSlope() * z;
  std::memcpy(GPtr(at), &to, 4);
  f_005E6D90_lifted(c);
  std::memcpy(GPtr(at), &x, 4);
  for (int i = 0; g_moved && i < 2; ++i) std::memcpy(GPtr(g_tops[i]), moved[i], sizeof moved[i]);
}
// The mouse: over which of the panel's parts it is, for their tooltips; the
// part at a point; whether a point is in the panel.
void f_005FEBF0(Ctx& c) { With(c, Anchor(c.ecx), f_005FEBF0_lifted); }
void f_005FED00(Ctx& c) { With(c, Anchor(c.ecx), f_005FED00_lifted); }
void f_005FFCC0(Ctx& c) { With(c, Anchor(c.ecx), f_005FFCC0_lifted); }
void f_005FFD30(Ctx& c) { With(c, Anchor(c.ecx), f_005FFD30_lifted); }
// A press on the minimap; `this` is the panel's part for the mouse, at +0x94.
void f_00645210(Ctx& c) { With(c, Anchor(c.ecx - 0x94), f_00645210_lifted); }

// The screens' frames take the mouse's position from the cursor object, not
// from a message, and hand it on: to the handler of mouse moves of the game
// and of the dialogs (thiscall: keys, x, y), and to the lists of the trade
// screen (thiscall: x, y, out), which tell what is there.
void f_00639D60(Ctx& c) {
  if (Rd32(c.esp) == 0x636084) return Mouse(c, f_00639D60_lifted, 1);
  f_00639D60_lifted(c);
}
void f_00603D00(Ctx& c) {
  if (Rd32(c.esp) == 0x602C1D) return Mouse(c, f_00603D00_lifted, 1);
  f_00603D00_lifted(c);
}
void TradeListAt(Ctx& c, void (*lifted)(Ctx&)) {
  const uint32_t caller = Rd32(c.esp);
  if (caller == 0x615B95 || caller == 0x615BB7) return Mouse(c, lifted, 0);
  lifted(c);
}
void f_006159E0(Ctx& c) { DrawCampScreen(c, f_006159E0_lifted); }
void f_00622860(Ctx& c) { TradeListAt(c, f_00622860_lifted); }
void f_00622D40(Ctx& c) { TradeListAt(c, f_00622D40_lifted); }
// These read it at once. (0x5EAD50, 0x62FF10 and 0x62FFC0 read it too, to give
// it back to SetCursorPos.)
void f_0060F050(Ctx& c) {
  DrawCampScreen(c, [](Ctx& c) { WithMouse(c, f_0060F050_lifted); });
}
void f_0062C9C0(Ctx& c) {
  DrawCampScreen(c, [](Ctx& c) { WithMouse(c, f_0062C9C0_lifted); });
}
void f_0062EE30(Ctx& c) { WithMouse(c, f_0062EE30_lifted); }

// What is under the mouse in the world (thiscall on the scene), all asked by
// the screens with the positions of their mouse messages: the point of the
// ground (out, x, y), the object (a point, at each of the two) and the units
// in a dragged rectangle (rectangle, list).
void f_0056C350(Ctx& c) { InScene(c, f_0056C350_lifted, c.esp + 8); }
void f_005659D0(Ctx& c) { InScene(c, f_005659D0_lifted, Rd32(c.esp + 4)); }
void f_00565790(Ctx& c) { InScene(c, f_00565790_lifted, Rd32(c.esp + 4)); }
void f_005656A0(Ctx& c) { InScene(c, f_005656A0_lifted, Rd32(c.esp + 4), 2, 8); }

// Draws a rectangle (thiscall: x1, y1, x2, y2, alpha, flag). At this call it
// is the one being dragged to select units, in the UI's pixels.
void f_005041F0(Ctx& c) {
  if (Rd32(c.esp) != 0x636066) return f_005041F0_lifted(c);
  InScene(c, f_005041F0_lifted, c.esp + 4, 2, 8);
}

// The camera's mouse move (thiscall: keys, x, y): at the screen's edges it
// scrolls. +0x04 the UI, +0x14 the last x, +0x1C whether the mouse is turning
// the camera, where the edges do not matter.
void f_005EB210(Ctx& c) {
  const uint32_t self = c.ecx, ui = Rd32(self + 4), width = Rd32(ui);
  if (!g_offset || Rd8(self + 0x1C)) return f_005EB210_lifted(c);
  Shift(c.esp + 8, g_offset);
  Wr32(ui, uint32_t(g_width));
  f_005EB210_lifted(c);
  Wr32(ui, width);
  Shift(self + 0x14, -g_offset);
}

// A tooltip's update. Its state (+0x180) 1 is the start, where it is placed
// at the mouse: it belongs to the panel at work.
void f_0065E580(Ctx& c) {
  if (Rd32(c.ecx + 0x180) == 1) g_tips[c.ecx] = g_anchor;
  f_0065E580_lifted(c);
}

}  // namespace recomp::gen
