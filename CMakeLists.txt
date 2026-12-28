cmake_minimum_required(VERSION 3.25)
project(EvilIslands VERSION 1.0 LANGUAGES C CXX)  # the one place the project version lives

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Use the presets (CMakePresets.json): `cmake --preset release` configures
# build/release (RelWithDebInfo, for gameplay), `--preset debug` build/debug.
# A bare configure defaults to Debug.
if(NOT CMAKE_CONFIGURATION_TYPES AND NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Debug CACHE STRING "Build type" FORCE)
endif()

set(SwARc_DIR "${CMAKE_CURRENT_SOURCE_DIR}/SwARc" CACHE PATH "")
set(CMAKE_LINK_DEPENDS_NO_SHARED ON)
enable_testing()

# FFmpeg: the minimal LGPL build of the ffmpeg/ submodule that
# tools/build_ffmpeg.sh installs, never a system or Homebrew one. SwARc
# finds it with pkg-config (cmake/host.cmake), so its .pc files go first.
set(EI_FFMPEG_PREFIX "${CMAKE_CURRENT_SOURCE_DIR}/build/ffmpeg/install" CACHE PATH
    "Install prefix of the FFmpeg built by tools/build_ffmpeg.sh")
if(NOT EXISTS "${EI_FFMPEG_PREFIX}/lib/pkgconfig/libavcodec.pc")
  message(FATAL_ERROR "No FFmpeg in ${EI_FFMPEG_PREFIX}. Build it first:\n"
          "  git submodule update --init ffmpeg && tools/build_ffmpeg.sh")
endif()
set(ENV{PKG_CONFIG_PATH} "${EI_FFMPEG_PREFIX}/lib/pkgconfig:$ENV{PKG_CONFIG_PATH}")
# pkg-config results are cached: forget an FFmpeg found anywhere else.
foreach(_l avformat avcodec avutil swscale)
  string(FIND "${pkgcfg_lib_FFMPEG_${_l}}" "${EI_FFMPEG_PREFIX}/" _pos)
  if(DEFINED CACHE{pkgcfg_lib_FFMPEG_${_l}} AND NOT _pos EQUAL 0)
    get_cmake_property(_cached CACHE_VARIABLES)
    foreach(_v IN LISTS _cached)
      if(_v MATCHES "^(pkgcfg_lib_FFMPEG_|FFMPEG_|__pkg_config_(checked|arguments)_FFMPEG)")
        unset(${_v} CACHE)
      endif()
    endforeach()
    break()
  endif()
endforeach()

add_subdirectory("${SwARc_DIR}" swarc)

foreach(_l avformat avcodec avutil swscale)
  string(FIND "${pkgcfg_lib_FFMPEG_${_l}}" "${EI_FFMPEG_PREFIX}/" _pos)
  if(NOT _pos EQUAL 0)
    message(FATAL_ERROR "lib${_l} resolved to '${pkgcfg_lib_FFMPEG_${_l}}', "
            "not the FFmpeg in ${EI_FFMPEG_PREFIX}")
  endif()
endforeach()

recomp_add_lifted(ei_lifted "${CMAKE_CURRENT_SOURCE_DIR}/generated")

add_library(recomp_dmusic SHARED runtime/dmusic.cpp)
target_include_directories(recomp_dmusic PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/SwARc/platforms/win32/src ${CMAKE_CURRENT_SOURCE_DIR}/SwARc/src)
target_link_libraries(recomp_dmusic PRIVATE recomp_win32)

# Native replacements of the software T&L (src/tl/tl.h): exact only without
# FMA contraction or fast-math.
set(EI_TL_SOURCES src/terrain_shadow.cpp src/fp/fp_frustum.cpp src/fp/fp_matrix.cpp src/fp/fp_object_cells.cpp src/tl/tl_run.cpp src/tl/tl_transform.cpp src/tl/tl_slot18.cpp src/tl/tl_slot34.cpp src/tl/tl_slot35.cpp src/tl/tl_slot38.cpp src/tl/tl_slot40.cpp src/tl/tl_slot9.cpp)
set_source_files_properties(${EI_TL_SOURCES} PROPERTIES COMPILE_OPTIONS "${RECOMP_X87_FP_FLAGS}")

# The commit the build was configured from (crash reports print it; "-dirty"
# when the tree had uncommitted changes, "unknown" outside a git checkout).
set(EI_GIT_HASH "unknown")
find_package(Git QUIET)
if(GIT_FOUND)
  execute_process(COMMAND "${GIT_EXECUTABLE}" rev-parse --short=12 HEAD
                  WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
                  OUTPUT_VARIABLE _ei_hash OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET
                  RESULT_VARIABLE _ei_rc)
  if(_ei_rc EQUAL 0 AND _ei_hash)
    set(EI_GIT_HASH "${_ei_hash}")
    execute_process(COMMAND "${GIT_EXECUTABLE}" status --porcelain --untracked-files=no
                    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
                    OUTPUT_VARIABLE _ei_dirty OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
    if(_ei_dirty)
      set(EI_GIT_HASH "${EI_GIT_HASH}-dirty")
    endif()
  endif()
endif()

# The version reaches code through a generated header (build dir only).
configure_file(src/ei_version.h.in "${CMAKE_CURRENT_BINARY_DIR}/ei_gen/ei_version.h" @ONLY)

add_executable(evilislands src/main.cpp src/game_dir.cpp src/version_patch.cpp src/hd_textures.cpp src/skill_reset.cpp src/movies.cpp src/widescreen.cpp src/shadow_cache.cpp src/draw_depth.cpp src/spell_slot_item.cpp src/ei_cursor.cpp ${EI_TL_SOURCES} $<TARGET_OBJECTS:ei_lifted>)
target_include_directories(evilislands PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/src "${CMAKE_CURRENT_BINARY_DIR}/ei_gen")
target_compile_definitions(evilislands PRIVATE EI_GAME_DIR="${CMAKE_CURRENT_SOURCE_DIR}/original"
                           EI_ANALYSIS_DIR="${CMAKE_CURRENT_SOURCE_DIR}/analysis/symbols")
target_link_libraries(evilislands PRIVATE recomp_win32 recomp_mss32 recomp_bink recomp_dsound recomp_d3d7 recomp_dinput recomp_dmusic)

# `cmake --build --preset app` (build/release) builds "Evil Islands.app" in the build
# dir: self-contained (dylibs in Contents/Frameworks), ad-hoc signed, the
# icon resources/icon.png, else the one in the
# user's own game.exe (see docs/app_bundle.md).
if(APPLE)
  set(EI_ICON "" CACHE FILEPATH
      "Another icon for the bundle: a 1024x1024 PNG, or a game.exe to extract it from")
  if(EI_ICON)
    set(EI_ICON_SOURCE "${EI_ICON}")
  elseif(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/resources/icon.png")
    set(EI_ICON_SOURCE "${CMAKE_CURRENT_SOURCE_DIR}/resources/icon.png")
  else()
    set(EI_ICON_SOURCE "${CMAKE_CURRENT_SOURCE_DIR}/original/game.exe")
  endif()
  if(CMAKE_OSX_DEPLOYMENT_TARGET)
    set(EI_MIN_MACOS "${CMAKE_OSX_DEPLOYMENT_TARGET}")
  else()
    execute_process(COMMAND sw_vers -productVersion OUTPUT_VARIABLE EI_HOST_MACOS
                    OUTPUT_STRIP_TRAILING_WHITESPACE)
    string(REGEX MATCH "^[0-9]+(\\.[0-9]+)?" EI_MIN_MACOS "${EI_HOST_MACOS}")
  endif()
  find_package(Python3 REQUIRED COMPONENTS Interpreter)
  add_custom_target(app
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/cmake/make_app_bundle.py"
            --exe "$<TARGET_FILE:evilislands>" --out "${CMAKE_BINARY_DIR}/Evil Islands.app"
            --version "${PROJECT_VERSION}" --min-macos "${EI_MIN_MACOS}"
            --icon-source "${EI_ICON_SOURCE}"
            --extract-icon "${CMAKE_CURRENT_SOURCE_DIR}/cmake/extract_icon.py"
    DEPENDS evilislands
    COMMENT "Building Evil Islands.app"
    VERBATIM)
  # `cmake --build --preset dmg`: "Evil Islands <version>.dmg" (the app and
  # an Applications link) in the build dir, for installing on your own Macs.
  add_custom_target(dmg
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/cmake/make_dmg.py"
            --app "${CMAKE_BINARY_DIR}/Evil Islands.app"
            --out "${CMAKE_BINARY_DIR}/Evil Islands ${PROJECT_VERSION}.dmg"
            --version "${PROJECT_VERSION}"
    DEPENDS app
    COMMENT "Building Evil Islands ${PROJECT_VERSION}.dmg"
    VERBATIM)
endif()
