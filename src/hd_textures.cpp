#include "hd_textures.h"

#include <fcntl.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>

#include <algorithm>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>
#include <map>
#include <string>
#include <vector>

#include "game_dir.h"
#include "runtime/env.h"
#include "runtime/settings.h"

// Settings read here (runtime/settings.h).
namespace {
const recomp::DeclareSettings kSettings{
    {"HD_TEXTURES", "display", "on | terrain | off",
     "The HD Lands texture pack, when its textures.res and objtextures.res are in the game "
     "folder's hd folder. on: both files; terrain: only the landscape; off: the game's own "
     "textures. Unset: off."},
};
}  // namespace

namespace ei {
namespace {

// A .res archive: a header {magic, entry count, table offset, names size},
// the files' data, the table, the names. The table is a hash table by
// name, so a merge keeps it and only moves the data.
constexpr uint32_t kResMagic = 0x019CE23C;
constexpr uint32_t kMmpMagic = 0x00504D4D;  // "MMP\0", a texture
constexpr uint32_t kMmpHeader = 76;
constexpr size_t kHeaderSize = 16, kEntrySize = 22;
constexpr size_t kEntryLength = 4, kEntryOffset = 8;  // fields of an entry

uint32_t Get32(const uint8_t* p) {
  uint32_t v;
  std::memcpy(&v, p, 4);
  return v;
}
void Put32(uint8_t* p, uint32_t v) { std::memcpy(p, &v, 4); }

struct Fd {
  int fd = -1;
  ~Fd() {
    if (fd >= 0) close(fd);
  }
};

bool ReadAt(int fd, void* out, size_t n, uint64_t off) {
  for (auto* p = static_cast<uint8_t*>(out); n;) {
    ssize_t r = pread(fd, p, n, off_t(off));
    if (r < 0 && errno == EINTR) continue;
    if (r <= 0) return false;
    p += r, off += uint64_t(r), n -= size_t(r);
  }
  return true;
}

bool WriteAll(int fd, const void* data, size_t n) {
  for (auto* p = static_cast<const uint8_t*>(data); n;) {
    ssize_t r = write(fd, p, n);
    if (r < 0 && errno == EINTR) continue;
    if (r <= 0) return false;
    p += r, n -= size_t(r);
  }
  return true;
}

struct Archive {
  struct Entry {
    std::string name;  // lower case (ASCII; texture names the game uses are)
    uint32_t offset, length;
  };
  std::string path;
  Fd file;
  std::vector<uint8_t> header, table;  // table: the entries, then the names
  std::vector<Entry> entries;

  bool Open(const std::string& p, std::string* err) {
    path = p;
    auto bad = [&](const std::string& why) {
      *err = path + ": " + why;
      return false;
    };
    file.fd = open(p.c_str(), O_RDONLY | O_CLOEXEC);
    struct stat st;
    if (file.fd < 0 || fstat(file.fd, &st) != 0) return bad(std::strerror(errno));
    const uint64_t size = uint64_t(st.st_size);
    header.resize(kHeaderSize);
    if (size < kHeaderSize || !ReadAt(file.fd, header.data(), kHeaderSize, 0) ||
        Get32(&header[0]) != kResMagic)
      return bad("not a .res archive");
    const uint64_t count = Get32(&header[4]), at = Get32(&header[8]), names = Get32(&header[12]);
    if (at + count * kEntrySize + names > size) return bad("incomplete (copy it again)");
    table.resize(count * kEntrySize + names);
    if (!ReadAt(file.fd, table.data(), table.size(), at)) return bad("cannot be read");
    for (uint64_t i = 0; i < count; i++) {
      const uint8_t* e = &table[i * kEntrySize];
      uint16_t name_len;
      std::memcpy(&name_len, e + 16, 2);
      const uint64_t name_at = Get32(e + 18);
      Entry n{{}, Get32(e + kEntryOffset), Get32(e + kEntryLength)};
      if (name_at + name_len > names || uint64_t(n.offset) + n.length > size)
        return bad("damaged (an entry points outside the file)");
      n.name.assign(reinterpret_cast<const char*>(&table[count * kEntrySize + name_at]), name_len);
      for (char& c : n.name)
        if (c >= 'A' && c <= 'Z') c = char(c + 32);
      entries.push_back(std::move(n));
    }
    return true;
  }
};

// The Esc menu's labels are a picture, Russian in HD Lands: the game's own
// stays, in the language of the player's copy.
constexpr const char* kKeepOwn = "escmenu00labels.mmp";

// Writes `base` to `dst` with the textures of `packs` (a later pack wins)
// in place of its own. Names the game does not have are left out.
bool Merge(const Archive& base, const std::vector<Archive>& packs, const std::string& dst,
           std::string* err) {
  struct Source {
    const Archive* from;
    Archive::Entry entry;
  };
  std::vector<Source> out;
  std::map<std::string, size_t> index;
  for (const Archive::Entry& e : base.entries) {
    index[e.name] = out.size();
    out.push_back({&base, e});
  }
  size_t replaced = 0, unknown = 0;
  for (const Archive& p : packs) {
    for (const Archive::Entry& e : p.entries) {
      if (e.name == kKeepOwn) continue;
      auto it = index.find(e.name);
      if (it == index.end()) {
        unknown++;
        continue;
      }
      uint32_t magic = 0;
      if (e.length < kMmpHeader || !ReadAt(p.file.fd, &magic, 4, e.offset) || magic != kMmpMagic) {
        *err = p.path + ": " + e.name + " is not a texture";
        return false;
      }
      if (out[it->second].from == &base) replaced++;
      out[it->second] = {&p, e};
    }
  }

  const uint64_t kAlign = 16;
  uint64_t size = kHeaderSize;
  for (const Source& s : out) size = (size + kAlign - 1) / kAlign * kAlign + s.entry.length;
  const uint64_t table_at = (size + kAlign - 1) / kAlign * kAlign;
  size = table_at + base.table.size();
  if (size > 0x7FFFFFFF) {
    *err = "the merged textures would exceed 2 GB, more than the game can read";
    return false;
  }
  const std::string dir = dst.substr(0, dst.find_last_of('/'));
  struct statvfs fs;
  if (statvfs(dir.c_str(), &fs) == 0 && uint64_t(fs.f_bavail) * fs.f_frsize < size) {
    *err = "not enough disk space: " + std::to_string((size >> 20) + 1) + " MB needed in " + dir;
    return false;
  }

  const std::string tmp = dst + ".tmp" + std::to_string(getpid());
  auto fail = [&](const std::string& why) {
    unlink(tmp.c_str());
    *err = why;
    return false;
  };
  Fd f;
  f.fd = open(tmp.c_str(), O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
  if (f.fd < 0) return fail(tmp + ": " + std::strerror(errno));
  std::vector<uint8_t> header = base.header, table = base.table, buf(1 << 20);
  const uint8_t zeros[kAlign] = {};
  Put32(&header[8], uint32_t(table_at));
  uint64_t pos = kHeaderSize;
  bool ok = WriteAll(f.fd, header.data(), header.size());
  auto pad = [&] {
    const size_t n = size_t(-pos % kAlign);
    ok = ok && WriteAll(f.fd, zeros, n);
    pos += n;
  };
  for (size_t i = 0; ok && i < out.size(); i++) {
    const Source& s = out[i];
    pad();
    Put32(&table[i * kEntrySize + kEntryOffset], uint32_t(pos));
    Put32(&table[i * kEntrySize + kEntryLength], s.entry.length);
    for (uint32_t done = 0; ok && done < s.entry.length;) {
      const size_t n = std::min<size_t>(buf.size(), s.entry.length - done);
      if (!ReadAt(s.from->file.fd, buf.data(), n, uint64_t(s.entry.offset) + done))
        return fail(s.from->path + ": cannot be read");
      ok = WriteAll(f.fd, buf.data(), n);
      done += uint32_t(n);
    }
    pos += s.entry.length;
  }
  pad();
  ok = ok && WriteAll(f.fd, table.data(), table.size());
  if (!ok) return fail(tmp + ": " + std::strerror(errno));
  if (rename(tmp.c_str(), dst.c_str()) != 0) return fail(dst + ": " + std::strerror(errno));
  std::printf("hd textures: %zu of the game's %zu textures replaced, %zu unknown names left out\n",
              replaced, base.entries.size(), unknown);
  return true;
}

void MakeDirs(const std::string& path) {
  for (size_t i = 1; i <= path.size(); i++)
    if (i == path.size() || path[i] == '/') mkdir(path.substr(0, i).c_str(), 0755);
}

// Identifies a file's contents without reading them all: size and time.
// `label` replaces the path where that must not matter (the merged file moves
// with the data folder).
std::string Stamp(const std::string& path, const char* label = nullptr) {
  struct stat st;
  const std::string name = label ? label : path;
  if (stat(path.c_str(), &st) != 0) return name + " missing\n";
  return name + " " + std::to_string(st.st_size) + " " + std::to_string(st.st_mtimespec.tv_sec) +
         "." + std::to_string(st.st_mtimespec.tv_nsec) + "\n";
}

std::string ReadText(const std::string& path) {
  std::ifstream f(path, std::ios::binary);
  return std::string(std::istreambuf_iterator<char>(f), {});
}

}  // namespace

bool SetUpHdTextures(const std::string& game_dir, std::string* err) {
  const char* setting = recomp::Env("HD_TEXTURES");
  const std::string mode = setting && *setting ? setting : "off";
  if (mode != "on" && mode != "terrain" && mode != "off") {
    *err = "HD_TEXTURES=" + mode + " (" + recomp::SettingSource("HD_TEXTURES") +
           "): expected on, terrain or off";
    return false;
  }

  std::vector<std::string> files;
  if (mode != "off") {
    for (const char* name : {"textures.res", "objtextures.res"}) {
      if (mode == "terrain" && !std::strcmp(name, "objtextures.res")) continue;
      const std::string p = game_dir + "/hd/" + name;
      if (access(p.c_str(), F_OK) == 0) files.push_back(p);
    }
    if (files.empty())
      std::printf("hd textures: no pack in %s/hd, using the game's own\n", game_dir.c_str());
  }

  const std::string link = DataDir() + "/install/res/textures.res";
  struct stat st;
  const bool present = lstat(link.c_str(), &st) == 0;
  if (present && !S_ISLNK(st.st_mode)) {  // somebody's own file: never replace it
    if (files.empty()) return true;
    *err = link + " is a file of yours that takes the place of the HD textures; move it away";
    return false;
  }
  if (files.empty()) {
    if (present && unlink(link.c_str()) != 0) {
      *err = link + ": " + std::strerror(errno);
      return false;
    }
    return true;
  }

  // The merged file, and what it was made from (which includes its own
  // size and time, so a damaged or replaced one is made again).
  const std::string dir = DataDir() + "/hd", merged = dir + "/textures.res",
                    made_from = dir + "/made_from.txt";
  const std::string original = game_dir + "/res/textures.res";
  std::string sources = "format 2\n" + Stamp(original);
  for (const std::string& p : files) sources += Stamp(p);
  if (ReadText(made_from) != sources + Stamp(merged, "merged")) {
    MakeDirs(dir);
    Archive base;
    std::vector<Archive> packs(files.size());
    if (!base.Open(original, err)) return false;
    for (size_t i = 0; i < files.size(); i++)
      if (!packs[i].Open(files[i], err)) return false;
    if (!Merge(base, packs, merged, err)) return false;
    std::ofstream f(made_from, std::ios::binary | std::ios::trunc);
    f << sources << Stamp(merged, "merged");
    f.close();
    if (!f) {
      *err = "cannot write " + made_from;
      return false;
    }
  }

  // Relative, so the data folder can be moved or copied.
  const char* kTarget = "../../hd/textures.res";
  char cur[64] = {};
  if (!present || readlink(link.c_str(), cur, sizeof cur - 1) < 0 || std::strcmp(cur, kTarget)) {
    MakeDirs(DataDir() + "/install/res");
    if ((present && unlink(link.c_str()) != 0) || symlink(kTarget, link.c_str()) != 0) {
      *err = link + ": " + std::strerror(errno);
      return false;
    }
  }
  std::printf("hd textures: %s\n", mode.c_str());
  return true;
}

}  // namespace ei
