#include "version_patch.h"

#include <sys/stat.h>
#include <unistd.h>

#include <cstdint>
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
     "1: the main menu shows only the game's own version text, without this build's."},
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
  // The menu label is the entry "string version_name" of the archive, the string
  // "<word> 1.06\r\n" (the Polish release: "Wersja"). Only the known
  // spellings are accepted. .res layout: a header {magic, entry count, table
  // offset, names size}, the data, a table of 22-byte entries, the names.
  auto get32 = [&](size_t at) {
    uint32_t v;
    std::memcpy(&v, &data[at], 4);
    return v;
  };
  constexpr size_t kHeaderSize = 16, kEntrySize = 22;
  const std::string kName = "string version_name";
  size_t entry = 0;  // the table entry's file offset
  if (data.size() >= kHeaderSize && get32(0) == 0x019CE23C) {
    const uint64_t count = get32(4), table = get32(8), names = table + count * kEntrySize;
    if (names <= data.size()) {
      for (uint64_t e = table; e < names && !entry; e += kEntrySize) {
        uint16_t len;
        std::memcpy(&len, &data[e + 16], 2);
        const uint64_t name = names + get32(e + 18);
        if (len == kName.size() && name + len <= data.size() && !data.compare(name, len, kName))
          entry = e;
      }
    }
  }
  std::string text;
  if (entry) {
    const uint64_t len = get32(entry + 4), at = get32(entry + 8);
    if (at + len <= data.size()) text = data.substr(at, len);
  }
  if (text != "Wersja 1.06\r\n" && text != "Version 1.06\r\n" && text != "Versija 1.06\r\n") {
    *err = "res/texts.res: no version string \"Wersja 1.06\"; "
           "the game files are not the release this patch knows";
    return false;
  }
  // The longer text goes to the end of the file, and the entry points there.
  text += "Recomp: " EI_VERSION "\r\n";
  std::string patched = data;
  const uint32_t place[2] = {uint32_t(text.size()), uint32_t(data.size())};
  std::memcpy(&patched[entry + 4], place, sizeof place);
  patched += text;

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
