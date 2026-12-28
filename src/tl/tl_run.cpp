// Dispatch and the checked mode of the native T&L replacements (tl.h).
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <string>
#include <vector>

#include "runtime/env.h"
#include "tl/tl.h"
#include "runtime/settings.h"

// Settings read here (runtime/settings.h).
namespace {
const recomp::DeclareSettings kSettings{
    {"TL_NATIVE", "performance", "0 | 1",
     "0: the game's own (lifted) code instead of the native replacements of the 3D transform "
     "and lighting (src/tl) and of the frustum test and matrix helpers (src/fp) (slower; for "
     "comparison)."},
    {"TL_CHECK", "debug", "0 | 1",
     "1: runs both the native code (src/tl, src/fp) and the lifted code it replaces, and "
     "reports where they differ."},
};
}  // namespace

namespace recomp::tl {
namespace {

bool EnvFlag(const char* name, bool def) {
  const char* v = recomp::Env(name);
  return v && *v ? *v != '0' : def;
}

struct Stats {
  uint64_t calls = 0, mismatches = 0;
};

std::map<std::string, Stats>& AllStats() {
  static std::map<std::string, Stats> s;
  return s;
}

void PrintStats() {
  for (const auto& [name, s] : AllStats())
    std::fprintf(stderr, "tl check: %s: %" PRIu64 " calls, %" PRIu64 " mismatches\n",
                 name.c_str(), s.calls, s.mismatches);
}

// What a caller can see of the CPU after the call (tl.h).
struct Visible {
  uint32_t regs[6];  // eax, ebx, esp, ebp, esi, edi
  uint16_t sw, tw;
  uint32_t top;
};

Visible See(const Ctx& c) {
  return {{c.eax, c.ebx, c.esp, c.ebp, c.esi, c.edi},
          uint16_t(x87::StatusWord(c.fpu) & ~0x0222u),  // but C1, PE, DE
          x87::TagWord(c.fpu),
          c.fpu.top};
}

void Report(const char* name, uint64_t call, const char* what, uint32_t at, uint32_t native,
            uint32_t lifted) {
  float fn, fl;
  std::memcpy(&fn, &native, 4);
  std::memcpy(&fl, &lifted, 4);
  std::fprintf(stderr,
               "tl check: %s call %" PRIu64 ": %s at %08X: native %08X (%g), lifted %08X (%g)\n",
               name, call, what, at, native, double(fn), lifted, double(fl));
}

// Counts a compared call.
Stats& NewCall(const char* name) {
  Stats& st = AllStats()[name];  // made before PrintStats is registered: destroyed after it runs
  static bool registered = (std::atexit(PrintStats), true);
  (void)registered;
  const uint64_t call = st.calls++;
  if ((call & (call - 1)) == 0 && call >= 64)  // progress: at 64, 128, 256, ...
    std::fprintf(stderr, "tl check: %s: %" PRIu64 " calls, %" PRIu64 " mismatches so far\n", name,
                 call, st.mismatches);
  return st;
}

void Checked(Ctx& c, const char* name, Fn native, Fn lifted, const Region* writes,
             int nwrites) {
  Stats& st = NewCall(name);
  const uint64_t call = st.calls - 1;
  std::vector<std::vector<uint8_t>> before(static_cast<size_t>(nwrites)), after(static_cast<size_t>(nwrites));
  for (int i = 0; i < nwrites; i++)
    before[i].assign(g_guest_base + writes[i].addr,
                     g_guest_base + writes[i].addr + writes[i].len);
  const Ctx entry = c;
  // The return address and arguments: a native body that hands work to
  // the lifted one rewrites its arguments in place.
  uint8_t args[64];
  std::memcpy(args, g_guest_base + entry.esp, sizeof args);
  native(c);
  const Visible vn = See(c);
  for (int i = 0; i < nwrites; i++) {
    after[i].assign(g_guest_base + writes[i].addr,
                    g_guest_base + writes[i].addr + writes[i].len);
    std::memcpy(g_guest_base + writes[i].addr, before[i].data(), writes[i].len);
  }
  c = entry;
  std::memcpy(g_guest_base + entry.esp, args, sizeof args);
  lifted(c);
  const Visible vl = See(c);
  int reported = 0;
  auto report = [&](const char* what, uint32_t at, uint32_t n, uint32_t l) {
    if (st.mismatches < 20 && reported < 4) Report(name, call, what, at, n, l);
    ++reported;
  };
  for (int i = 0; i < nwrites; i++)
    for (uint32_t off = 0; off < writes[i].len; off += 4) {
      uint32_t n = 0, l = 0;
      const uint32_t k = std::min(4u, writes[i].len - off);
      std::memcpy(&n, after[i].data() + off, k);
      std::memcpy(&l, g_guest_base + writes[i].addr + off, k);
      if (n != l) report("memory", writes[i].addr + off, n, l);
    }
  static const char* kRegs[] = {"eax", "ebx", "esp", "ebp", "esi", "edi"};
  for (int i = 0; i < 6; i++)
    if (vn.regs[i] != vl.regs[i]) report(kRegs[i], 0, vn.regs[i], vl.regs[i]);
  if (vn.sw != vl.sw) report("x87 status", 0, vn.sw, vl.sw);
  if (vn.tw != vl.tw || vn.top != vl.top) report("x87 tags/top", 0, vn.tw, vl.tw);
  if (reported) ++st.mismatches;
}

}  // namespace

bool Native(const Ctx& c, uint16_t cw) {
  static const bool on = EnvFlag("TL_NATIVE", true);
  // The guest's own mode (tl.h); anything else is the lifted body's.
  return on && c.fpu.cw == cw;
}

bool Checking() {
  static const bool check = EnvFlag("TL_CHECK", false);
  return check;
}

void CheckedCall(const char* name) { NewCall(name); }

void CheckedDiffers(const char* name, const char* what, uint32_t at, uint32_t native,
                    uint32_t lifted) {
  Stats& st = AllStats()[name];
  if (st.mismatches++ < 20) Report(name, st.calls - 1, what, at, native, lifted);
}

void Run(Ctx& c, const char* name, Fn native, Fn lifted, const Region* writes, int nwrites,
         uint16_t cw) {
  if (!Native(c, cw)) return lifted(c);
  if (Checking()) return Checked(c, name, native, lifted, writes, nwrites);
  native(c);
}

}  // namespace recomp::tl
