#pragma once
// Evil Islands' cursor on the host (see SwARc win32/host_cursor.h): the
// game draws its pointer itself, into the frame, in a 25 Hz routine (and
// on its own thread while a level loads). These hooks give the OS the
// image the game would draw and skip the game's drawing of it.

#include "win32/process.h"

namespace ei {

bool HostCursor(const recomp::win32::HostCursorServices& services,
                recomp::win32::HostCursorImage* out);
bool SkipCursorBlit(const recomp::win32::BlitInfo& blit);

}  // namespace ei
