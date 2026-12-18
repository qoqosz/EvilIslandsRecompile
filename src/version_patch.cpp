#include "version_patch.h"

#include <sys/stat.h>
#include <unistd.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

#include "ei_version.h"
#include "game_dir.h"
#include "runtime/env.h"
#include "runtime/settings.h"

// Settings read here (runtime/settings.h).
namespace {
const recomp::DeclareSettings kSettings{
    {"ORIGINAL_VERSION", "test", "0 | 1",
     "1: the main menu shows the game's own version text instead of this build's."},
};
}  // namespace

namespace ei {
namespace {

bool ReadAll(const std::string& path, std::string* out) {
  std::ifstream f(path, std::ios::binary);
  if (!f) return false;
  out->assign(std::istreambuf_iterator<char>(f), {});
  return true;
}

void MakeDirs(const std::string& path) {
  for (size_t i = 1; i <= path.size(); i++)
    if (i == path.size() || path[i] == '/') mkdir(path.substr(0, i).c_str(), 0755);
}

}  // namespace

bool PatchMenuVersion(const std::string& game_dir, std::string* err) {
  // ORIGINAL_VERSION=1 (a check's baseline): the game's own text.
  if (const char* o = recomp::Env("ORIGINAL_VERSION"); o && *o && *o != '0') {
    unlink((DataDir() + "/install/res/texts.res").c_str());
    return true;
  }
  std::string src = game_dir + "/res/texts.res";
  std::string data;
  if (!ReadAll(src, &data)) {
    *err = "cannot read " + src;
    return false;
  }
  // The menu label is the string "<word> 1.06\r\n" of res/texts.res, kept
  // in a NUL-padded slot (the Polish release: "Wersja"). Only the known
  // spellings are accepted.
  static const char* const kWords[] = {"Wersja ", "Version ", "Versija "};
  const std::string kOld = "1.06\r\n";
  size_t at = std::string::npos;
  std::string word;
  int found = 0;
  for (const char* w : kWords) {
    std::string pat = std::string(w) + kOld;
    for (size_t p = data.find(pat); p != std::string::npos; p = data.find(pat, p + 1)) {
      // A whole string: preceded by NUL padding.
      if (p > 0 && data[p - 1] == '\0') {
        at = p;
        word = w;
        found++;
      }
    }
  }
  if (found != 1) {
    *err = "res/texts.res: expected exactly one version string \"Wersja 1.06\" (found " +
           std::to_string(found) + "); the game files are not the release this patch knows";
    return false;
  }
  size_t old_len = word.size() + kOld.size();
  size_t slot = old_len;  // the string plus the NUL padding after it
  while (at + slot < data.size() && data[at + slot] == '\0') slot++;
  std::string text = word + EI_VERSION + "\r\n";
  if (text.size() >= slot) {
    *err = std::string("version text \"") + text + "\" does not fit the " +
           std::to_string(slot) + "-byte slot in res/texts.res";
    return false;
  }
  std::string patched = data;
  std::memset(&patched[at], 0, slot);
  std::memcpy(&patched[at], text.data(), text.size());

  std::string dir = DataDir() + "/install/res";
  MakeDirs(dir);
  std::string dst = dir + "/texts.res";
  std::string cur;
  if (ReadAll(dst, &cur) && cur == patched) return true;
  std::string tmp = dst + ".tmp";
  {
    std::ofstream f(tmp, std::ios::binary | std::ios::trunc);
    f.write(patched.data(), std::streamsize(patched.size()));
    if (!f) {
      *err = "cannot write " + tmp;
      return false;
    }
  }
  if (rename(tmp.c_str(), dst.c_str()) != 0) {
    *err = "cannot rename " + tmp;
    return false;
  }
  return true;
}

}  // namespace ei
