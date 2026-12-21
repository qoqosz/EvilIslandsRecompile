// Helpers of the native floating-point replacements in src/fp (see tl/tl.h
// for the exactness argument and the checked mode, which they share).
#pragma once
#include "tl/tl.h"

namespace recomp::tl {

// The float at guest address `p` as the guest's FLD m32 loads it; *bad is
// set for a non-finite one (the lifted body then handles the call).
inline double LdFinite(const uint8_t* p, bool* bad) {
  float f;
  std::memcpy(&f, p, 4);
  if (!std::isfinite(f)) *bad = true;
  return f;
}

inline bool Overlap(uint32_t a, uint64_t alen, uint32_t b, uint64_t blen) {
  return uint64_t(a) < uint64_t(b) + blen && uint64_t(b) < uint64_t(a) + alen;
}

}  // namespace recomp::tl
