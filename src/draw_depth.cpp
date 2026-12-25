// A crash of the original game: NaN draw depths.
//
// 0x56A990 walks a list of scene objects and puts them on the draw lists,
// which 0x56AFE0 then sorts by texture and depth (+0x30). It computes the
// depth only for objects on screen; one off screen that can still cast a
// shadow into it is listed with whatever its memory held. A NaN there
// compares "less" both ways, and the sort (std::sort, comparator 0x574300)
// runs off the start of its array. So NaNs are cleared first; every other
// value orders consistently and is left alone.
#include <cmath>
#include <cstdint>
#include <cstring>

#include "x86/lifted.h"
#include "x86/runtime.h"

namespace recomp::gen {

void f_0056A990_lifted(::recomp::Ctx& c);

void f_0056A990(::recomp::Ctx& c) {
  // The first argument points to the list's head; a node is {next, prev, object}.
  const uint32_t head = Rd32(Rd32(c.esp + 4));
  for (uint32_t node = Rd32(head); node != head; node = Rd32(node)) {
    const uint32_t object = Rd32(node + 8);
    if (!object) continue;
    float depth;
    std::memcpy(&depth, GPtr(object + 0x30), 4);
    if (std::isnan(depth)) {
      std::memset(GPtr(object + 0x30), 0, 4);
    }
  }
  f_0056A990_lifted(c);
}

}  // namespace recomp::gen
