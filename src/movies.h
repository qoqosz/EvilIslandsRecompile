#pragma once
#include <cstdint>

namespace ei {

// GameConfig::place_blit: fits a full-screen movie that is taller than the
// screen when as wide as it (the 4:3 logo on a wide screen) to the screen's
// height, in the middle; the loading screens to 4:3, with black around them;
// and the picture of a wide screen kept with a save to its shape.
bool PlaceMovieBlit(uint32_t caller, int surface_w, int surface_h, int32_t* left, int32_t* top,
                    int32_t* right, int32_t* bottom);

}  // namespace ei
