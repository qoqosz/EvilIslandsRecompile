// The game's full-screen movies, and the setting that leaves out the two
// company logos at startup.
//
// The game plays movies only when its saved option "Video" (read at startup
// into 0x79BCBC) is not 0: 1 shows them at their own size, 2 as wide as the
// screen. starter.exe, not run here, is what sets it, and it is 0 without it.
// So 0 becomes 2 here, before the first movie. (The loading screens' Progres
// movies ignore 0, and have always been shown as with 2.)
//
// 0x458270 plays a list of movies from config\movie.ini, one after another:
// ecx = the section, dl and three stack arguments = how. The startup calls it
// first, for [Start], the logos. Esc or Space ends the movie playing (the
// player, 0x5DB3F0, sees to that).
#include "movies.h"

#include <algorithm>
#include <cstring>

#include "runtime/env.h"
#include "widescreen.h"
#include "runtime/settings.h"
#include "x86/lifted.h"
#include "x86/runtime.h"

namespace recomp::gen {
void f_00458270_lifted(::recomp::Ctx& c);
void f_00458270(::recomp::Ctx& c);
}  // namespace recomp::gen

namespace {

const recomp::DeclareSettings kSettings{
    {"STARTUP_LOGOS", "game", "on | off",
     "The two company logo movies when the game starts. off: straight to the main menu. The "
     "game's other movies always play; Esc skips the one playing. Unset: on."},
};

constexpr uint32_t kVideo = 0x79BCBC;
constexpr uint32_t kFitWidth = 2;

bool StartupLogos() {
  const char* v = recomp::Env("STARTUP_LOGOS");
  return !v || (std::strcmp(v, "off") != 0 && std::strcmp(v, "0") != 0);
}

}  // namespace

bool ei::PlaceMovieBlit(uint32_t caller, int surface_w, int surface_h, int32_t* left, int32_t* top,
                        int32_t* right, int32_t* bottom) {
  const int w = *right - *left, h = *bottom - *top;
  // The loading screens, 800x600, stretched to all of the screen by the game:
  // in the middle at 4:3, with black around.
  if (caller == 0x5DA848 || caller == 0x5DAC1B || caller == 0x5DBEFC || caller == 0x5DBF47) {
    if (w != surface_w || h != surface_h) return false;
    const int fit_w = std::min(w, h * 4 / 3), fit_h = std::min(h, w * 3 / 4);
    *left = (w - fit_w) / 2;
    *right = *left + fit_w;
    *top = (h - fit_h) / 2;
    *bottom = *top + fit_h;
    return true;
  }
  // The whole screen's picture for a save, 256x192.
  if (caller == 0x5FD4E2) {
    const int margin = ei::PreviewMargin(h);
    *top += margin;
    *bottom -= margin;
    return margin > 0;
  }
  if (caller != 0x5DB931 || h <= surface_h) return false;  // the player's frame to the screen
  const int fit = int(int64_t(w) * surface_h / h);
  *left = (surface_w - fit) / 2;
  *right = *left + fit;
  *top = 0;
  *bottom = surface_h;
  return false;
}

void recomp::gen::f_00458270(Ctx& c) {
  if (!Rd32(kVideo)) Wr32(kVideo, kFitWidth);
  if (!StartupLogos() && !std::strcmp(reinterpret_cast<const char*>(GPtr(c.ecx)), "Start")) {
    c.esp += 4 + 12;
    return;
  }
  f_00458270_lifted(c);
}
