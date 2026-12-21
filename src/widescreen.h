#pragma once
#include <cstdint>

namespace ei {

// The 4:3 rectangle in the middle of a screen, of its full height; the whole
// screen when it is not wider than 4:3.
struct Frame43 {
  int offset, width;
};
Frame43 Fit43(int w, int h);

// How much of a 4:3 picture of the screen, `h` high, is left empty above and
// below it for the screen to keep its shape.
int PreviewMargin(int h);

// GameConfig::place_clear: moves the UI's rectangles to where it is on the
// screen.
void PlaceUiClear(uint32_t caller, int32_t* left, int32_t* top, int32_t* right, int32_t* bottom);

}  // namespace ei
