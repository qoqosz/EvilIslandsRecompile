#include <sys/stat.h>

#include <cstdio>
#include <cstdlib>
#include <string>

#include "runtime/log.h"
#include "win32/process.h"

namespace {

void MakeDirs(const std::string& path) {
  for (size_t i = 1; i <= path.size(); i++)
    if (i == path.size() || path[i] == '/') mkdir(path.substr(0, i).c_str(), 0755);
}

// The game's RNG seed scans C:\ for files at least 2 KB and divides by the
// count, so a fresh data dir needs standard dirs and at least two such files.
void ProvisionWindowsDrive() {
  const char* xdg = std::getenv("XDG_DATA_HOME");
  const char* home = std::getenv("HOME");
  std::string root = xdg && *xdg ? std::string(xdg)
                                 : std::string(home ? home : "/tmp") +
                                       "/Library/Application Support";
  std::string drive = root + "/evilislands/drive_c";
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
  std::string game_dir = EI_GAME_DIR;
  if (argc > 1) game_dir = argv[1];

  recomp::win32::GameConfig game;
  game.id = "evilislands";
  if (const char* t = std::getenv("EVILISLANDS_TRACE")) recomp::g_trace = *t && *t != '0';
  game.guest_dir = "C:\\Program Files (x86)\\Evil Islands";
  game.exe_name = "game.exe";
  game.fullscreen = recomp::win32::GameConfig::Fullscreen::Window;
  // 800x600 points on any display (a 1600x1200-pixel window on Retina).
  game.window_scale = 1.0f;
  game.window_title = "Evil Islands";  // the game leaves its window untitled
  game.max_fps = 60;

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
  std::printf("starting Evil Islands from %s\n", game_dir.c_str());
  return recomp::RunProcess(game, game_dir + "/game.exe", game_dir);
}
