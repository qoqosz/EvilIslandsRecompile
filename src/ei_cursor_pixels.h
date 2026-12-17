#pragma once
// The pure part of the game's cursor: how Evil Islands' software cursor
// combines its two images. The game composes each 32x32 frame of the
// cursor into the frame buffer as (background AND mask) OR colour, in the
// display's 16-bit pixels: where the mask is all ones and the colour
// black the background shows, everywhere else the colour does.

#include <cstdint>

namespace ei {

// One cursor pixel as straight ARGB: `colour` is 0xFFRRGGBB (the strip's
// pixel converted), `mask_raw` and `colour_raw_zero` the raw 16-bit values.
inline uint32_t CursorPixel(uint32_t colour, uint16_t mask_raw) {
  const bool transparent = mask_raw == 0xFFFF && (colour & 0x00FFFFFFu) == 0;
  return transparent ? 0u : (colour | 0xFF000000u);
}

}  // namespace ei
