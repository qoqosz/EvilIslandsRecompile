// Object shadows: redrawn only when they would look different.
//
// 0x51CE60 (a method of an object's renderer) draws an object's shadow: it
// rasterises the object's silhouette into a 64x64 texture, clips the ground
// under it into a mesh, and draws that mesh. The first two are slow and the
// game means to keep them between frames: it draws a static object's shadow
// anew only when the renderer is marked dirty (kDirty), every 10 s
// (0x79BD24). In practice an object with one part that is not static, or in
// reach of a flickering light, is redrawn every frame - in a village some 60
// of them, half of the frame's time - though neither it nor its shadow
// changes.
//
// So here a redraw the game asks for is skipped, and the kept texture and
// mesh drawn (the game's own path for a static object), while what they are
// made of is the same: the object, its parts, and the direction of the light
// to within kAngle, well under a texel of the shadow. The sun moves all the
// time, so the shadows follow it in steps too small to see. What falls in a
// shadow (the ground, static objects) is not looked at; as in the original,
// a kept shadow is at most 10 s old. Moving units change every frame and
// are always redrawn.
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <unordered_map>

#include "runtime/env.h"
#include "runtime/settings.h"
#include "x86/lifted.h"
#include "x86/runtime.h"

// Settings read here (runtime/settings.h).
namespace {
const recomp::DeclareSettings kSettings{
    {"SHADOW_CACHE", "performance", "0 | 1",
     "0: redraws the shadows of still objects whenever the game asks for it, as the original "
     "does, not only when they change (slower; for comparison)."},
};
}  // namespace

namespace recomp::gen {
void f_0051CE60_lifted(::recomp::Ctx& c);
}  // namespace recomp::gen

namespace {

using namespace recomp;

// The renderer: +0x08 flags, +0x1C its object, +0x20 its first mesh group,
// +0x7C the shadow's texture (0 until first drawn).
constexpr uint32_t kDirty = 8;
// An object: +0x08 flags, +0x1C position, +0x34 rotation (a quaternion),
// +0xD0 its parts and +0xD4 their number, +0xF0 the figure its parts' shapes
// come from, +0x128 its bounds. Parts have the same layout; +0x80 in their
// flags: hidden. With both kStatic bits the game may keep the shadow.
constexpr uint32_t kStatic = 0x600;
constexpr uint32_t kLights = 0x7AF748, kAmbientDir = 0x7AF230;
constexpr uint32_t kQuality = 0x79BD0C, kMaxAge = 0x79BD24;  // the latter in ms

constexpr float kAngle = 0.2f * 3.14159265f / 180;

float RdF(uint32_t a) {
  float f;
  std::memcpy(&f, GPtr(a), 4);
  return f;
}

struct Vec3 {
  float v[3];
};

Vec3 RdV(uint32_t a) { return {RdF(a), RdF(a + 4), RdF(a + 8)}; }

// The direction the shadow falls in, as 0x51CFC0 adds it up from the lights.
// Not finite where the game takes a special case: never equal to another.
Vec3 LightDirection(uint32_t obj) {
  Vec3 sum = RdV(kAmbientDir);
  const Vec3 at = RdV(obj + 0x1C);
  for (uint32_t n = Rd32(Rd32(kLights) + 0x38); n; n = Rd32(n)) {
    const uint32_t light = Rd32(n + 8), flags = Rd32(light + 8);
    if (flags & 0x480) continue;
    const Vec3 rgb = RdV(light + 0x98);
    float power = rgb.v[0] * 0.3f + rgb.v[1] * 0.6f + rgb.v[2] * 0.1f;
    Vec3 dir = RdV(light + 0xD4);
    if (Rd32(light + 0x10) == 0x31) {  // a point light
      const Vec3 from = RdV(light + 0x1C);
      float d2 = 0;
      for (int i = 0; i < 3; i++) {
        dir.v[i] = at.v[i] - from.v[i];
        d2 += dir.v[i] * dir.v[i];
      }
      if (!(d2 < RdF(light + 0x100))) continue;
      power *= 1 - d2 * RdF(light + 0x104);
      if (flags & 0x800) power *= 10;
      power /= std::sqrt(d2);
    }
    for (int i = 0; i < 3; i++) sum.v[i] += dir.v[i] * power;
  }
  const float len = std::sqrt(sum.v[0] * sum.v[0] + sum.v[1] * sum.v[1] + sum.v[2] * sum.v[2]);
  for (float& x : sum.v) x /= len;
  return sum;
}

uint64_t Hash(uint64_t h, uint32_t v) { return (h ^ v) * 0x100000001B3ull; }
uint64_t Hash(uint64_t h, uint32_t a, uint32_t size) {
  for (uint32_t i = 0; i < size; i += 4) h = Hash(h, Rd32(a + i));
  return h;
}

using Clock = std::chrono::steady_clock;

// What a shadow was drawn from.
struct Drawn {
  uint64_t shape = 0;  // a hash of the object and its parts
  float rotation[4]{};
  Vec3 light{};
  Clock::time_point when{};
};

Drawn Inputs(uint32_t renderer, uint32_t obj) {
  Drawn d;
  uint64_t h = Hash(0xCBF29CE484222325ull, obj);
  h = Hash(h, Rd32(kQuality));
  h = Hash(h, Rd32(renderer + 0x20));
  h = Hash(h, Rd32(obj + 0xF0));
  h = Hash(h, obj + 0x1C, 12);
  h = Hash(h, obj + 0x128, 16);
  const uint32_t parts = Rd32(obj + 0xD0), count = Rd32(obj + 0xD4);
  h = Hash(h, count);
  for (uint32_t i = 0; i < count; i++) {
    const uint32_t p = Rd32(parts + 4 * i);
    h = Hash(h, p);
    h = Hash(h, Rd32(p + 8) & 0x80);
    h = Hash(h, p + 0x1C, 12);
    h = Hash(h, p + 0x34, 16);
    h = Hash(h, p + 0x128, 20);
    h = Hash(h, Rd32(p + 0x188));
  }
  d.shape = h;
  // Not in the hash: drawing a shadow turns the object and back, which
  // leaves a rounding error.
  for (uint32_t i = 0; i < 4; i++) d.rotation[i] = RdF(obj + 0x34 + 4 * i);
  d.light = LightDirection(obj);
  d.when = Clock::now();
  return d;
}

// Whether a shadow drawn from `was` still does for `now`. `slack` (0.5 to 1)
// differs between objects, so that they are not all redrawn in one frame.
bool Same(const Drawn& was, const Drawn& now, float slack) {
  if (was.shape != now.shape) return false;
  float turn = 0, light = 0;
  for (int i = 0; i < 4; i++) {
    const float d = now.rotation[i] - was.rotation[i];
    turn += d * d;
  }
  for (int i = 0; i < 3; i++) {
    const float d = now.light.v[i] - was.light.v[i];
    light += d * d;
  }
  const float limit = kAngle * slack;
  // A quaternion moves by half the angle. (False for NaN.)
  if (!(4 * turn < limit * limit && light < limit * limit)) return false;
  const std::chrono::duration<float, std::milli> age = now.when - was.when;
  return age.count() < float(Rd32(kMaxAge)) * slack;
}

std::unordered_map<uint32_t, Drawn> g_drawn;  // by renderer

}  // namespace

namespace recomp::gen {

// Draws an object's shadow (thiscall; the scene; ret 4).
void f_0051CE60(Ctx& c) {
  static const bool on = [] {
    const char* v = Env("SHADOW_CACHE");
    return !(v && *v == '0');
  }();
  const uint32_t renderer = c.ecx, obj = Rd32(renderer + 0x1C);
  const uint32_t state = Rd32(renderer + 8), flags = Rd32(obj + 8);
  const bool keeps = (flags & kStatic) == kStatic && !(state & kDirty);
  // Without a figure the parts' shapes may move by themselves.
  if (!on || keeps || !Rd32(kQuality) || !Rd32(obj + 0xF0)) return f_0051CE60_lifted(c);

  const Drawn now = Inputs(renderer, obj);
  const auto it = g_drawn.find(renderer);
  const float slack = 0.5f + float((renderer * 2654435761u) >> 24) / 510;
  if (it != g_drawn.end() && Rd32(renderer + 0x7C) && Same(it->second, now, slack)) {
    Wr32(renderer + 8, state & ~kDirty);
    Wr32(obj + 8, flags | kStatic);
    f_0051CE60_lifted(c);
    Wr32(renderer + 8, Rd32(renderer + 8) | (state & kDirty));
    Wr32(obj + 8, (Rd32(obj + 8) & ~kStatic) | (flags & kStatic));
    return;
  }
  // The game clears kDirty when it has redrawn the shadow; it may not have
  // (shadows off for this kind of object, a hidden one).
  Wr32(renderer + 8, state | kDirty);
  f_0051CE60_lifted(c);
  const uint32_t after = Rd32(renderer + 8);
  if (after & kDirty) {
    Wr32(renderer + 8, (after & ~kDirty) | (state & kDirty));
    g_drawn.erase(renderer);
    return;
  }
  if (g_drawn.size() > 8192) g_drawn.clear();  // of objects long gone
  g_drawn[renderer] = now;
}

}  // namespace recomp::gen
