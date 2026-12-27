// A bug of the original game: a wand among a hero's spells could be copied
// without end.
//
// A hero's record keeps spells and quick items (potions, wands) in separate
// lists. Taking something off (0x60FE40) first puts a copy into the
// inventory, then removes the item from the list its type belongs to, and
// removes nothing if it is not there. Saves exist with a wand (GoGo's goblin
// doll) in the spell list: each press on it on the skills screen added one
// more to the inventory and left it in its slot. How it gets there is not
// known. So a quick item that is not in its own list but is among the
// spells is removed from there.
#include <cstdint>

#include "x86/lifted.h"
#include "x86/runtime.h"

namespace recomp::gen {

void f_00660C30_lifted(::recomp::Ctx& c);
void f_00660FF0(::recomp::Ctx& c);  // the same for the spell list

namespace {
// Lists in the hero's record: a pointer to the items, then their number.
constexpr uint32_t kQuickItems = 0x740, kSpells = 0x760;

bool InList(uint32_t hero, uint32_t list, uint32_t item) {
  const uint32_t items = Rd32(hero + list), count = Rd32(hero + list + 4);
  for (uint32_t i = 0; i < count; ++i) {
    if (Rd32(items + 4 * i) == item) return true;
  }
  return false;
}
}  // namespace

// this = the hero's record, one argument: the item.
void f_00660C30(::recomp::Ctx& c) {
  const uint32_t hero = c.ecx, item = Rd32(c.esp + 4);
  if (!InList(hero, kQuickItems, item) && InList(hero, kSpells, item)) {
    f_00660FF0(c);
  } else {
    f_00660C30_lifted(c);
  }
}

}  // namespace recomp::gen
