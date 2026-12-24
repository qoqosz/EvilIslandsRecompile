#pragma once
#include <string>

namespace ei {

// Adds the line "Recomp: <EI_VERSION>" under the original "Wersja 1.06" in
// the main menu. The text is a string of res/texts.res; a patched copy of that file is kept
// in the install overlay (DataDir()/install/res/texts.res), which the
// runtime reads before the game folder. Verifies the original bytes and
// returns false with `err` set if they are not as expected.
bool PatchMenuVersion(const std::string& game_dir, std::string* err);

}  // namespace ei
