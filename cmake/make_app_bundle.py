#!/usr/bin/env python3
"""Assemble a self-contained, ad-hoc signed "Evil Islands.app".

  make_app_bundle.py --exe evilislands --out "Evil Islands.app" --version 0.1
                     --min-macos 27.2 [--icon-source icon.png|game.exe --extract-icon extract_icon.py]

Every non-system dylib the executable loads (SwARc's librecomp_*, SDL3,
FFmpeg and their dependencies) is copied into Contents/Frameworks, with
install names rewritten to @rpath and the rpaths replaced by
@executable_path/../Frameworks. No game data is copied.
"""
import argparse
import os
import plistlib
import re
import shutil
import subprocess
import sys

NAME = "Evil Islands"
EXE_NAME = "evilislands"
BUNDLE_ID = "io.github.evilislands-recomp"


def run(*a, **kw):
    return subprocess.run(a, check=True, text=True, capture_output=True, **kw).stdout


def deps(path):
    out = run("otool", "-L", path).splitlines()[1:]
    return [l.split(" (")[0].strip() for l in out]


def rpaths(path):
    out = run("otool", "-l", path).splitlines()
    r = []
    for i, l in enumerate(out):
        if "cmd LC_RPATH" in l:
            m = re.search(r"path (.*) \(offset", out[i + 2])
            r.append(m.group(1))
    return r


def is_system(d):
    return d.startswith("/usr/lib/") or d.startswith("/System/")


def resolve(dep, search):
    if dep.startswith("@rpath/"):
        for d in search:
            p = os.path.join(d, dep[7:])
            if os.path.exists(p):
                return os.path.realpath(p)
        sys.exit("cannot resolve %s in %s" % (dep, search))
    if dep.startswith("@loader_path/") or dep.startswith("@executable_path/"):
        sys.exit("unexpected %s" % dep)
    if os.path.exists(dep):
        return os.path.realpath(dep)
    sys.exit("cannot resolve " + dep)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--min-macos", required=True)
    ap.add_argument("--icon-source")
    ap.add_argument("--extract-icon")
    a = ap.parse_args()

    app = a.out
    contents = os.path.join(app, "Contents")
    macos = os.path.join(contents, "MacOS")
    fw = os.path.join(contents, "Frameworks")
    res = os.path.join(contents, "Resources")
    shutil.rmtree(app, ignore_errors=True)
    for d in (macos, fw, res):
        os.makedirs(d)
    exe = os.path.join(macos, EXE_NAME)
    shutil.copy2(a.exe, exe)
    os.chmod(exe, 0o755)

    # Dylibs: breadth-first over the dependency graph.
    search = [p for p in rpaths(a.exe)]
    copied = {}  # real source path -> bundle basename
    queue = [(exe, a.exe)]
    while queue:
        dst, src = queue.pop(0)
        for d in deps(src):
            if is_system(d) or d.startswith("@executable_path") or d == os.path.basename(src):
                continue
            real = resolve(d, search + [os.path.dirname(src)])
            if is_system(real):
                continue
            name = os.path.basename(d)
            if real not in copied:
                copied[real] = name
                target = os.path.join(fw, name)
                shutil.copy2(real, target)
                os.chmod(target, 0o755)
                search.append(os.path.dirname(real))
                queue.append((target, real))

    # Rewrite install names and rpaths.
    for target in [exe] + [os.path.join(fw, n) for n in copied.values()]:
        is_exe = target == exe
        cmds = []
        if not is_exe:
            cmds += ["-id", "@rpath/" + os.path.basename(target)]
        for d in deps(target)[0 if is_exe else 1:]:
            if is_system(d):
                continue
            cmds += ["-change", d, "@rpath/" + os.path.basename(d)]
        for r in rpaths(target):
            cmds += ["-delete_rpath", r]
        cmds += ["-add_rpath", "@executable_path/../Frameworks" if is_exe else "@loader_path"]
        run("install_name_tool", *cmds, target)

    # Icon (optional).
    icon = None
    if a.icon_source and a.extract_icon and os.path.exists(a.icon_source):
        r = subprocess.run([sys.executable, a.extract_icon, a.icon_source,
                            os.path.join(res, EXE_NAME + ".icns")],
                           text=True, capture_output=True)
        if r.returncode == 0:
            icon = EXE_NAME
        else:
            print("warning: no icon: " + r.stderr.strip(), file=sys.stderr)
    else:
        print("warning: no icon: icon source missing", file=sys.stderr)

    info = {
        "CFBundleDevelopmentRegion": "en",
        "CFBundleExecutable": EXE_NAME,
        "CFBundleIdentifier": BUNDLE_ID,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": NAME,
        "CFBundleDisplayName": NAME,
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": a.version,
        "CFBundleVersion": a.version,
        "LSMinimumSystemVersion": a.min_macos,
        "LSApplicationCategoryType": "public.app-category.games",
        "NSHighResolutionCapable": True,
        "NSSupportsAutomaticGraphicsSwitching": True,
        "NSPrincipalClass": "NSApplication",
    }
    if icon:
        info["CFBundleIconFile"] = icon
    with open(os.path.join(contents, "Info.plist"), "wb") as f:
        plistlib.dump(info, f)

    run("codesign", "--force", "--deep", "-s", "-", app)
    run("codesign", "--verify", "--deep", "--strict", app)
    print("built %s (%d bundled libraries)" % (app, len(copied)))


if __name__ == "__main__":
    main()
