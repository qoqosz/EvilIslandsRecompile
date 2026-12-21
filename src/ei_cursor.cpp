#include "ei_cursor.h"

#include <vector>

#include "ei_cursor_pixels.h"
#include "win32/user32_window.h"
#include "x86/lifted.h"
#include "x86/runtime.h"

namespace recomp::gen {
void f_005E54A0_lifted(::recomp::Ctx& c);
}  // namespace recomp::gen

// The game's cursor object lives at 0x7C7BD8 (class at 0x5E5200-0x5E6700:
// SetImage 0x5E5200, per-frame draw 0x5E54A0 called from the main loop at
// 0x4580E1, a drawing thread 0x5E5690 while a level loads, the compose
// routine 0x5E5C40). Fields used here, all read-only:
//   +0x0C  nonzero: the cursor is shown          +0x91  enabled
//   +0x10  current image (below)
// Image: +0x00 strip (+0x10 its IDirectDrawSurface, +0x1C bits per pixel),
// +0x04/+0x08 frame width/height, +0x0C frame count, +0x10 current frame,
// +0x14/+0x18 hot spot, +0x1C the AND mask: one entry per strip
// pixel, 16 or 32 bits like the strip's pixels, row stride = strip width (frame width * frame count).
// Its blits into the frame go through the wrapper at 0x5E5640 (return
// address 0x5E5673 after the call) and, on the drawing thread, straight
// from 0x5E5BE4.
namespace ei {
namespace {

constexpr uint32_t kCursor = 0x7C7BD8;

}  // namespace

bool HostCursor(const recomp::win32::HostCursorServices& sv, recomp::win32::HostCursorImage* out) {
  using namespace recomp;
  const uint32_t img = Rd32(kCursor + 0x10);
  if (!img) return false;
  const uint32_t strip = Rd32(img), mask = Rd32(img + 0x1C);
  const uint32_t fw = Rd32(img + 4), fh = Rd32(img + 8), frames = Rd32(img + 0xC),
                 frame = Rd32(img + 0x10);
  if (!strip || !mask || !sv.read_surface || fw == 0 || fh == 0 || fw > 128 || fh > 128 ||
      frames == 0 || frames > 256 || frame >= frames || (Rd32(strip + 0x1C) != 16 && Rd32(strip + 0x1C) != 32))
    return false;
  const uint32_t bpp = Rd32(strip + 0x1C), surface = Rd32(strip + 0x10);
  if (!surface) return false;
  out->visible = Rd8(kCursor + 0x91) && Rd32(kCursor + 0xC);
  out->hot_x = int(Rd32(img + 0x14));
  out->hot_y = int(Rd32(img + 0x18));
  out->w = int(fw);
  out->h = int(fh);
  out->argb.assign(size_t(fw) * fh, 0);
  if (!out->visible) return true;
  std::vector<uint32_t> colour(size_t(fw) * fh);
  if (!sv.read_surface(surface, int(frame * fw), 0, int(fw), int(fh), colour.data())) return false;
  const uint32_t stride = fw * frames;
  for (uint32_t y = 0; y < fh; y++)
    for (uint32_t x = 0; x < fw; x++) {
      // The mask has one entry per strip pixel, as wide as the strip's pixels.
      const uint32_t at = y * stride + frame * fw + x;
      const uint16_t m = bpp == 16 ? Rd16(mask + 2 * at) : Rd32(mask + 4 * at) == 0xFFFFFFFFu ? 0xFFFF : 0;
      out->argb[y * fw + x] = CursorPixel(colour[y * fw + x], m);
    }
  return true;
}

bool SkipCursorBlit(const recomp::win32::BlitInfo& b) {
  return b.dst != recomp::win32::BlitTarget::Other && (b.caller == 0x5E5673 || b.caller == 0x5E5BE4);
}

}  // namespace ei

namespace recomp::gen {

// The per-frame draw (thiscall, no arguments): copies the frame under the
// cursor to a surface in memory, paints the cursor there and copies that
// back. While the host cursor stands in for it the last copy is skipped
// (SkipCursorBlit), and with it the point of the first, which waits for the
// GPU to finish the frame so far. What is left is the cursor's rectangle:
// +0x30, set by 0x5E52E0, and +0x20, the one last drawn.
void f_005E54A0(Ctx& c) {
  const uint32_t cursor = c.ecx;
  if (!HostCursorActive() || !Rd32(cursor + 0xC)) return f_005E54A0_lifted(c);
  const uint32_t app = uint32_t(CallGuest(c, 0x500960, {}));
  if ((Rd8(app + 4) & 1) && Rd8(cursor + 0x91)) {
    c.ecx = cursor;
    CallGuest(c, 0x5E52E0, {});
    const int32_t l = int32_t(Rd32(cursor + 0x30)), t = int32_t(Rd32(cursor + 0x34)),
                  r = int32_t(Rd32(cursor + 0x38)), b = int32_t(Rd32(cursor + 0x3C));
    if (l < r && t < b)
      for (uint32_t i = 0; i < 16; i += 4) Wr32(cursor + 0x20 + i, Rd32(cursor + 0x30 + i));
  }
  c.esp += 4;
}

}  // namespace recomp::gen
