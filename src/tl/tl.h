// Native replacements for the game's software T&L (3dfpfpu.dll, lifted at
// 0x11000000; its preferred base is 0x10000000). The DLL exports one object
// (GetTLPipeline) whose vtable (0x1001F220) holds the transform, lighting and
// projection loops the renderer calls; the hot ones are replaced here
// (tl.manifest), their lifted bodies kept as f_<VA>_lifted.
//
// Exactness: the guest runs this code with the x87 at PC=53, RC=nearest
// (control word 0x027F; checked on entry), so each x87 operation is one
// binary64 operation (with an exponent range no value here comes near) and
// each FST m32 one (float) conversion. The C++ keeps the guest's operation
// order, operand by operand, and is built without FMA contraction
// (RECOMP_X87_FP_FLAGS): its results are the guest's bit for bit. Where
// that argument does not hold (a non-finite input or intermediate, a zero
// divisor: NaN signs and x87 exception flags differ there), the work is
// handed to the lifted body. Not modelled: the sticky PE and DE flags and
// C1 in the status word, which nothing in the game reads after these calls
// (its only status-flag reads are the CRT's, which clear the flags first).
//
// EVILISLANDS_TL_CHECK=1 runs every call both ways on the same state, keeps
// the lifted result and reports any difference in the memory a call writes,
// the callee-saved registers, eax, esp and the x87 status (but PE, DE, C1),
// top and tags. EVILISLANDS_TL_NATIVE=0 runs only the lifted bodies.
#pragma once

#include <cmath>
#include <cstdint>
#include <cstring>

#include "x86/lifted.h"

namespace recomp::tl {

using Fn = void (*)(Ctx&);

// The DLL's VAs as lifted (preferred base + 0x01000000).
constexpr uint32_t Va(uint32_t preferred) { return preferred + 0x01000000u; }

template <typename T>
inline T Ld(uint32_t a) {
  T v;
  std::memcpy(&v, g_guest_base + a, sizeof(T));
  return v;
}
template <typename T>
inline void St(uint32_t a, T v) {
  std::memcpy(g_guest_base + a, &v, sizeof(T));
}

// Stack argument i (0-based) of a stdcall/thiscall callee, at entry.
inline uint32_t Arg(const Ctx& c, int i) { return Ld<uint32_t>(c.esp + 4 + 4 * uint32_t(i)); }
// Return from it: eax, and `ret arg_bytes`.
inline void Return(Ctx& c, uint32_t eax, uint32_t arg_bytes) {
  c.eax = eax;
  c.esp += 4 + arg_bytes;
}

inline bool Finite(float f) { return std::isfinite(f); }
inline bool Finite(double d) { return std::isfinite(d); }
// A value the guest's FST m32 stores without raising OE or UE: it rounds
// to a finite float, and is zero or at least the smallest normal float
// before rounding (so neither tininess rule calls it tiny).
[[gnu::always_inline]] inline bool Fits(double d) {
  return std::isfinite(float(d)) && (d == 0 || std::fabs(d) >= 0x1p-126);
}

// Guest memory a call writes, for EVILISLANDS_TL_CHECK.
struct Region {
  uint32_t addr, len;
};

// Runs a replaced function: `native` (which may hand work to `lifted`
// itself), or only `lifted` when the native code is off or the x87 is not
// in the mode the native code assumes; under EVILISLANDS_TL_CHECK both, as
// above. `writes` lists what the call may write (checked mode only). `cw` is
// the x87 control word the native code assumes (the game's own code, not the
// DLL's, runs with 0x0E7F: PC=53, RC=chop).
void Run(Ctx& c, const char* name, Fn native, Fn lifted, const Region* writes, int nwrites,
         uint16_t cw = 0x027F);

// For a replacement Run cannot check (its writes are not a few known
// regions): whether native code may run (switched on, x87 in mode `cw`),
// whether to compare, and the comparison's bookkeeping. CheckedCall counts a
// compared call, CheckedDiffers reports a difference in the last one.
bool Native(const Ctx& c, uint16_t cw);
bool Checking();
void CheckedCall(const char* name);
void CheckedDiffers(const char* name, const char* what, uint32_t at, uint32_t native,
                    uint32_t lifted);

}  // namespace recomp::tl
