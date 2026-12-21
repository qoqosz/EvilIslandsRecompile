#pragma once
#include <string>

namespace ei {

// Optional HD texture pack (HD Lands): textures.res (the landscape) and
// objtextures.res (objects, UI, maps) in <game folder>/hd/. Merges them
// with the game's own res/textures.res into DataDir()/hd/textures.res
// and links that as DataDir()/install/res/textures.res, which the runtime
// reads before the game folder. The HD_TEXTURES setting (on, terrain, off)
// chooses; with off (the default) or without a pack, only the link is
// removed and the game reads its own textures. Returns false with `err` set when the
// setting or a file is bad; the previous merged file is then untouched.
bool SetUpHdTextures(const std::string& game_dir, std::string* err);

}  // namespace ei
