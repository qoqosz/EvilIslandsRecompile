#include <sys/stat.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <utility>

#include "ei_cursor.h"
#include "ei_version.h"
#include "game_dir.h"
#include "runtime/log.h"
#include "x86/hle.h"
#include "version_patch.h"
#include "win32/process.h"

namespace {

void MakeDirs(const std::string& path) {
  for (size_t i = 1; i <= path.size(); i++)
    if (i == path.size() || path[i] == '/') mkdir(path.substr(0, i).c_str(), 0755);
}

// The game's RNG seed scans C:\ for files at least 2 KB and divides by the
// count, so a fresh data dir needs standard dirs and at least two such files.
void ProvisionWindowsDrive() {
  std::string drive = ei::DataDir() + "/drive_c";
  for (const char* d : {"Windows", "Program Files", "Program Files (x86)", "Users",
                        "ProgramData"})
    MakeDirs(drive + "/" + d);
  for (const char* f : {"Windows/win.ini", "ProgramData/setup.dat"}) {
    std::string path = drive + "/" + f;
    FILE* fp = std::fopen(path.c_str(), "rb");
    if (fp) {
      std::fseek(fp, 0, SEEK_END);
      long n = std::ftell(fp);
      std::fclose(fp);
      if (n >= 2048) continue;
    }
    fp = std::fopen(path.c_str(), "wb");
    if (!fp) continue;
    for (int i = 0; i < 4096; i++) std::fputc((i * 37 + path.size()) & 0xFF, fp);
    std::fclose(fp);
  }
}

}  // namespace

int main(int argc, char** argv) {
  if (argc > 1 && (std::string(argv[1]) == "--version" || std::string(argv[1]) == "-v")) {
    std::printf("evilislands %s\n", EI_VERSION);
    return 0;
  }
  if (argc > 1 && std::string(argv[1]) == "--dump-hle") {  // for tools/check_hle_abi.py
    recomp::hle::DumpRegistry(stdout);
    return 0;
  }
  ei::RedirectLogIfBundled();
  // Finder passes -psn_* in old macOS versions; any other flag is an error.
  const char* arg = argc > 1 && std::strncmp(argv[1], "-psn", 4) != 0 ? argv[1] : nullptr;
  if (arg && arg[0] == '-') {
    std::fprintf(stderr, "usage: evilislands [--version] [--dump-hle] [game folder]\n");
    return 2;
  }
  std::string game_dir = ei::ResolveGameDir(arg);
  if (game_dir.empty()) return 1;

  recomp::win32::GameConfig game;
  game.id = "evilislands";
  // Crash reports: our version and commit, and names for the addresses they
  // show (the lifter's function lists, found where this build was made).
  game.version = EI_VERSION;
  game.build_id = EI_GIT_HASH;
#ifdef EI_ANALYSIS_DIR
  for (const char* t : {"game.functions.tsv", "2dintmmx.dll.functions.tsv",
                        "3dfpfpu.dll.functions.tsv"})
    game.symbol_files.push_back(std::string(EI_ANALYSIS_DIR) + "/" + t);
#endif
  if (const char* t = std::getenv("EVILISLANDS_TRACE")) recomp::g_trace = *t && *t != '0';
  game.guest_dir = "C:\\Program Files (x86)\\Evil Islands";
  game.exe_name = "game.exe";
  // The game runs borderless fullscreen on the desktop, its frame
  // letterboxed (aspect kept); Cmd+F / Alt+Enter toggles a window.
  // EVILISLANDS_FULLSCREEN=window|desktop|exclusive overrides this;
  // automated runs (EVILISLANDS_BACKGROUND) stay windowed.
  game.fullscreen = recomp::win32::GameConfig::Fullscreen::Desktop;
  // A window is the game's size in points on any display (800x600 points
  // is a 1600x1200-pixel window on Retina), shrunk to fit the screen.
  game.window_scale = 1.0f;
  // The resolutions offered to the game (DirectDraw EnumDisplayModes):
  // checked in the menu and in play. Widescreen sizes render with a wider
  // view; the HUD stretches to the screen's edges.
  for (auto [w, h] : {std::pair{800, 600}, {1024, 768}, {1280, 960}, {1600, 1200}, {1920, 1440},
                      {1280, 720}, {1280, 800}, {1440, 900}, {1600, 900}, {1680, 1050},
                      {1920, 1080}, {1920, 1200}, {2560, 1440}})
    game.display_modes.push_back({w, h});
  // EVILISLANDS_RESOLUTION=WxH sets the game's VideoResolution (saved in the
  // registry file like any in-game change); unset, the registry's value wins.
  if (const char* r = std::getenv("EVILISLANDS_RESOLUTION"); r && *r) {
    int w = 0, h = 0;
    char tail = 0;
    if (std::sscanf(r, "%dx%d%c", &w, &h, &tail) != 2 || w < 640 || h < 480 || w > 7680 ||
        h > 4320) {
      std::fprintf(stderr, "EVILISLANDS_RESOLUTION=%s: expected WxH, 640x480 up to 7680x4320\n", r);
      return 2;
    }
    game.registry_override.push_back(
        {"HKCU\\Software\\Nival Interactive\\EvilIslands\\General Settings", "VideoResolution",
         std::to_string(w) + "x" + std::to_string(h)});
  }
  game.window_title = "Evil Islands";  // the game leaves its window untitled
  game.max_fps = 60;
  // The game draws its pointer in its own 25 Hz routine; the OS cursor
  // follows the mouse at display rate and keeps moving while a level loads.
  game.host_cursor = ei::HostCursor;
  game.skip_blit = ei::SkipCursorBlit;

  for (const char* key : {"CD-ROM PATH", "RESOURCES PATH", "WORK PATH", "SUPPORT PATH"}) {
    std::string value = game.guest_dir + "\\";
    if (std::string(key) == "RESOURCES PATH") value += "Res\\";
    if (std::string(key) == "SUPPORT PATH")
      value = "C:\\Program Files (x86)\\InstallShield Installation Information\\"
              "{88C68165-3C92-11D5-B95D-00E07D97B508}\\";
    game.registry.push_back({"HKLM\\Software\\Nival Interactive\\EvilIslands\\Path Settings", key, value});
  }

  game.lifted_dlls.push_back({"2dintmmx.dll", 0});
  game.lifted_dlls.push_back({"3dfpfpu.dll", 0x11000000});

  ProvisionWindowsDrive();
  std::string err;
  if (!ei::PatchMenuVersion(game_dir, &err)) {
    std::fprintf(stderr, "version patch failed: %s\n", err.c_str());
    return 3;
  }
  std::printf("starting Evil Islands %s from %s\n", EI_VERSION, game_dir.c_str());
  std::fflush(stdout);
  return recomp::RunProcess(game, game_dir + "/game.exe", game_dir);
}
