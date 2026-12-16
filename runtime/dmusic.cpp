// Minimal DirectMusic CoClass: the game only probes CLSID_DirectMusic at
// startup; methods beyond IUnknown stop loudly until one is implemented.
#include <memory>

#include "runtime/log.h"
#include "win32/com.h"
#include "win32/hle.h"
#include "win32/kernel32_state.h"

namespace recomp::hle {
namespace {

using namespace recomp;

constexpr guest::GUID kCLSID_DirectMusic = {
    0x636B9F10, 0x0C7D, 0x11D1, {0x95, 0xB2, 0x00, 0x20, 0xAF, 0xDC, 0x74, 0x21}};
constexpr guest::GUID kIID_IDirectMusic = {
    0x6536115A, 0x7B2D, 0x11D2, {0xBA, 0x18, 0x00, 0x00, 0xF8, 0x75, 0xAC, 0x12}};

struct DMusic : com::Object {};

uint32_t Vtable() {
  static const char* kMethods[] = {
      "QueryInterface", "AddRef", "Release",
      "Unknown3", "Unknown4", "Unknown5", "Unknown6", "Unknown7", "Unknown8",
      "Unknown9", "Unknown10", "Unknown11", "Unknown12", "Unknown13",
      "Unknown14", "Unknown15", "Unknown16", "Unknown17", "Unknown18",
      "Unknown19", "Unknown20", "Unknown21", "Unknown22", "Unknown23",
      "Unknown24", "Unknown25", "Unknown26", "Unknown27", "Unknown28",
      "Unknown29", "Unknown30", "Unknown31", "Unknown32", "Unknown33",
      "Unknown34", "Unknown35", "Unknown36", "Unknown37", "Unknown38",
      "Unknown39", "Unknown40"};
  return com::Vtable("ole32.dll", "IDirectMusic", std::vector<const char*>(std::begin(kMethods), std::end(kMethods)));
}

uint32_t Create(uint32_t iid, uint32_t* out) {
  guest::GUID g = com::ReadGuid(iid);
  RECOMP_TRACE("  DirectMusic CoCreateInstance iid {%08X-...}\n", g.Data1);
  if (!com::GuidEq(iid, kIID_IDirectMusic) && g.Data1) {
    // Accept any IDirectMusic* IID; the game asks for one of them.
    RECOMP_TRACE("  DirectMusic: unknown IID, publishing anyway\n");
  }
  *out = com::Publish(std::make_shared<DMusic>(), Vtable());
  return com::kS_OK;
}

com::CoClassRegistrar reg{kCLSID_DirectMusic, &Create};

HLE_NAMED("ole32.dll", "IDirectMusic::QueryInterface", DMusic_QI, 3) {
  guest::GUID g = com::ReadGuid(Arg(c, 1));
  RECOMP_TRACE("  IDirectMusic::QueryInterface {%08X-...}\n", g.Data1);
  com::AddRef(Arg(c, 0));
  Wr32(Arg(c, 2), Arg(c, 0));
  return com::kS_OK;
}
HLE_NAMED("ole32.dll", "IDirectMusic::AddRef", DMusic_AddRef, 1) {
  return com::AddRef(Arg(c, 0));
}
HLE_NAMED("ole32.dll", "IDirectMusic::Release", DMusic_Release, 1) {
  return com::Release(Arg(c, 0));
}

#define DMUS_UNKNOWN(N)                                                        \
  HLE_NAMED("ole32.dll", "IDirectMusic::Unknown" #N, DMusic_Unknown##N, 8) {   \
    FatalF("IDirectMusic method slot %s called (not implemented)", #N);        \
  }
DMUS_UNKNOWN(3) DMUS_UNKNOWN(4) DMUS_UNKNOWN(5) DMUS_UNKNOWN(6) DMUS_UNKNOWN(7)
DMUS_UNKNOWN(8) DMUS_UNKNOWN(9) DMUS_UNKNOWN(10) DMUS_UNKNOWN(11) DMUS_UNKNOWN(12)
DMUS_UNKNOWN(13) DMUS_UNKNOWN(14) DMUS_UNKNOWN(15) DMUS_UNKNOWN(16) DMUS_UNKNOWN(17)
DMUS_UNKNOWN(18) DMUS_UNKNOWN(19) DMUS_UNKNOWN(20) DMUS_UNKNOWN(21) DMUS_UNKNOWN(22)
DMUS_UNKNOWN(23) DMUS_UNKNOWN(24) DMUS_UNKNOWN(25) DMUS_UNKNOWN(26) DMUS_UNKNOWN(27)
DMUS_UNKNOWN(28) DMUS_UNKNOWN(29) DMUS_UNKNOWN(30) DMUS_UNKNOWN(31) DMUS_UNKNOWN(32)
DMUS_UNKNOWN(33) DMUS_UNKNOWN(34) DMUS_UNKNOWN(35) DMUS_UNKNOWN(36) DMUS_UNKNOWN(37)
DMUS_UNKNOWN(38) DMUS_UNKNOWN(39) DMUS_UNKNOWN(40)
#undef DMUS_UNKNOWN

}  // namespace
}  // namespace recomp::hle
