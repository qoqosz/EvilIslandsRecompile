#pragma once
#include <string>

namespace ei {

// The per-user data root, e.g. ~/Library/Application Support (or $XDG_DATA_HOME).
std::string DataRoot();
// <DataRoot>/evilislands, created.
std::string DataDir();

// True if `dir` holds game.exe (any case).
bool IsGameDir(const std::string& dir);

// Finds the game folder: argv path, EVILISLANDS_GAME_DIR, the remembered
// path (DataDir()/game_dir.txt), "Evil Islands"/"original" next to the app
// or executable, the build-time default, else a native folder picker.
// Returns "" after telling the user what is needed (the caller exits).
std::string ResolveGameDir(const char* arg);

// Launched from a .app bundle with no terminal: stdout/stderr go to
// DataDir()/evilislands.log (the previous one kept as .old).
void RedirectLogIfBundled();

// Reports why the game cannot start: on stderr, and in a dialog unless
// the run is automated (BACKGROUND).
void ShowStartError(const std::string& msg);

}  // namespace ei
