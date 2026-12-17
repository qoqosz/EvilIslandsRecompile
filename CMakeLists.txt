cmake_minimum_required(VERSION 3.25)
project(EvilIslands LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Default to Debug for quick prototyping; configure a separate release build
# (build-rel/, -DCMAKE_BUILD_TYPE=RelWithDebInfo) for actual gameplay.
if(NOT CMAKE_CONFIGURATION_TYPES AND NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Debug CACHE STRING "Build type" FORCE)
endif()

set(SwARc_DIR "${CMAKE_CURRENT_SOURCE_DIR}/SwARc" CACHE PATH "")
set(CMAKE_LINK_DEPENDS_NO_SHARED ON)
enable_testing()
add_subdirectory("${SwARc_DIR}" swarc)

recomp_add_lifted(ei_lifted "${CMAKE_CURRENT_SOURCE_DIR}/generated")

add_library(recomp_dmusic SHARED runtime/dmusic.cpp)
target_include_directories(recomp_dmusic PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/SwARc/platforms/win32/src ${CMAKE_CURRENT_SOURCE_DIR}/SwARc/src)
target_link_libraries(recomp_dmusic PRIVATE recomp_win32)

# Native replacements of the software T&L (src/tl/tl.h): exact only without
# FMA contraction or fast-math.
set(EI_TL_SOURCES src/tl/tl_run.cpp src/tl/tl_transform.cpp src/tl/tl_slot18.cpp src/tl/tl_slot34.cpp src/tl/tl_slot35.cpp src/tl/tl_slot38.cpp src/tl/tl_slot40.cpp src/tl/tl_slot9.cpp)
set_source_files_properties(${EI_TL_SOURCES} PROPERTIES COMPILE_OPTIONS "${RECOMP_X87_FP_FLAGS}")

add_executable(evilislands src/main.cpp ${EI_TL_SOURCES} $<TARGET_OBJECTS:ei_lifted>)
target_include_directories(evilislands PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src)
target_compile_definitions(evilislands PRIVATE EI_GAME_DIR="${CMAKE_CURRENT_SOURCE_DIR}/original")
target_link_libraries(evilislands PRIVATE recomp_win32 recomp_mss32 recomp_bink recomp_dsound recomp_d3d7 recomp_dinput recomp_dmusic)
