// Where the game's files are, and where the app's own files go.
#include "game_dir.h"

#include <SDL3/SDL.h>
#include <dirent.h>
#include <mach-o/dyld.h>
#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <cctype>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>

#include "runtime/env.h"
#include "runtime/settings.h"

// Settings read here (runtime/settings.h).
namespace {
const recomp::DeclareSettings kSettings{
    {"GAME_DIR", "game", "a folder",
     "The folder with the original game (game.exe). Unset: the one chosen last time, one "
     "next to the app, or a folder picker."},
};
}  // namespace

namespace ei {
namespace {

void MakeDirs(const std::string& path) {
  for (size_t i = 1; i <= path.size(); i++)
    if (i == path.size() || path[i] == '/') mkdir(path.substr(0, i).c_str(), 0755);
}

std::string Lower(std::string s) {
  std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) { return std::tolower(c); });
  return s;
}

std::string Real(const std::string& p) {
  char buf[PATH_MAX];
  return realpath(p.c_str(), buf) ? std::string(buf) : std::string();
}

std::string ExePath() {
  char buf[PATH_MAX];
  uint32_t n = sizeof buf;
  if (_NSGetExecutablePath(buf, &n) != 0) return {};
  return Real(buf);
}

std::string DirName(const std::string& p) {
  size_t i = p.find_last_of('/');
  return i == std::string::npos ? "." : i == 0 ? "/" : p.substr(0, i);
}

bool IsBundled(const std::string& exe) {
  return exe.find(".app/Contents/MacOS/") != std::string::npos;
}

std::string RememberedFile() { return DataDir() + "/game_dir.txt"; }

std::string ReadRemembered() {
  std::ifstream f(RememberedFile());
  std::string line;
  std::getline(f, line);
  while (!line.empty() && (line.back() == '\r' || line.back() == ' ')) line.pop_back();
  return line;
}

void Remember(const std::string& dir) {
  std::ofstream f(RememberedFile(), std::ios::trunc);
  f << dir << "\n";
}

bool Interactive() {
  const char* bg = recomp::Env("BACKGROUND");
  return !(bg && *bg && *bg != '0');
}

void Box(SDL_MessageBoxFlags flags, const char* title, const std::string& msg) {
  std::fprintf(stderr, "%s: %s\n", title, msg.c_str());
  if (!Interactive()) return;
  if (SDL_Init(SDL_INIT_VIDEO)) {
    SDL_ShowSimpleMessageBox(flags, title, msg.c_str(), nullptr);
    SDL_QuitSubSystem(SDL_INIT_VIDEO);
  }
}

struct Pick {
  bool done = false;
  std::string path;
};

void PickCallback(void* ud, const char* const* list, int) {
  auto* p = static_cast<Pick*>(ud);
  if (list && list[0]) p->path = list[0];
  p->done = true;
}

// The native folder picker; "" if cancelled.
std::string PickFolder() {
  if (!SDL_Init(SDL_INIT_VIDEO)) return {};
  Pick pick;
  SDL_ShowOpenFolderDialog(PickCallback, &pick, nullptr, nullptr, false);
  while (!pick.done) {
    SDL_Event e;
    SDL_WaitEventTimeout(&e, 50);
  }
  SDL_QuitSubSystem(SDL_INIT_VIDEO);
  return pick.path;
}

const char* kTitle = "Evil Islands";

}  // namespace

void ShowStartError(const std::string& msg) {
  Box(SDL_MESSAGEBOX_ERROR, "Evil Islands cannot start", msg);
}

std::string DataRoot() {
  const char* xdg = std::getenv("XDG_DATA_HOME");
  const char* home = std::getenv("HOME");
  return xdg && *xdg ? std::string(xdg)
                     : std::string(home ? home : "/tmp") + "/Library/Application Support";
}

std::string DataDir() {
  std::string d = DataRoot() + "/evilislands";
  MakeDirs(d);
  return d;
}

bool IsGameDir(const std::string& dir) {
  DIR* d = opendir(dir.c_str());
  if (!d) return false;
  bool found = false;
  while (dirent* e = readdir(d))
    if (Lower(e->d_name) == "game.exe") found = true;
  closedir(d);
  return found;
}

void RedirectLogIfBundled() {
  if (!IsBundled(ExePath()) || isatty(2)) return;
  std::string log = DataDir() + "/evilislands.log";
  rename(log.c_str(), (log + ".old").c_str());
  FILE* f = std::freopen(log.c_str(), "w", stdout);
  if (f) {
    std::freopen(log.c_str(), "a", stderr);  // both append: they share one file
    setvbuf(stdout, nullptr, _IOLBF, 0);
    setvbuf(stderr, nullptr, _IONBF, 0);
  }
}

std::string ResolveGameDir(const char* arg) {
  if (arg && *arg) {
    std::string d = Real(arg);
    if (d.empty() || !IsGameDir(d)) {
      Box(SDL_MESSAGEBOX_ERROR, kTitle,
          std::string("The game folder \"") + arg + "\" does not contain game.exe.");
      return {};
    }
    return d;
  }
  if (const char* env = recomp::Env("GAME_DIR"); env && *env) {
    std::string d = Real(env);
    if (d.empty() || !IsGameDir(d)) {
      Box(SDL_MESSAGEBOX_ERROR, kTitle,
          std::string("GAME_DIR (") + recomp::SettingSource("GAME_DIR") + ") is \"" + env +
              "\", which does not contain game.exe.");
      return {};
    }
    return d;
  }
  std::string r = ReadRemembered();
  if (!r.empty() && IsGameDir(r)) return Real(r);

  // Next to the .app (or the executable).
  std::string exe = ExePath();
  std::string base = DirName(exe);
  if (IsBundled(exe)) base = DirName(DirName(DirName(DirName(exe))));  // X.app/Contents/MacOS/exe
  for (const char* name : {"Evil Islands", "original", "EvilIslands"}) {
    std::string d = base + "/" + name;
    if (IsGameDir(d)) return Real(d);
  }
#ifdef EI_GAME_DIR
  if (IsGameDir(EI_GAME_DIR)) return Real(EI_GAME_DIR);  // the source tree's original/
#endif

  if (!Interactive()) {
    std::fprintf(stderr, "no game folder: pass it as an argument or set game_dir in the settings file\n");
    return {};
  }
  Box(SDL_MESSAGEBOX_INFORMATION, kTitle,
      "Evil Islands needs your own copy of the game.\n\nNext, choose the folder that contains "
      "game.exe (your Evil Islands installation). It is remembered for next time.");
  for (int attempt = 0; attempt < 3; attempt++) {
    std::string p = PickFolder();
    if (p.empty()) break;
    if (IsGameDir(p)) {
      Remember(p);
      return p;
    }
    Box(SDL_MESSAGEBOX_WARNING, kTitle,
        "That folder does not contain game.exe. Choose the folder of your Evil Islands "
        "installation.");
  }
  Box(SDL_MESSAGEBOX_ERROR, kTitle,
      "No game folder selected. Evil Islands needs the folder with your own copy of the game "
      "(the one containing game.exe). Start the app again to choose it.");
  return {};
}

}  // namespace ei
