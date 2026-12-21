#!/usr/bin/env python3
"""Validate "Evil Islands.app" (cmake --build <dir> --target app).

  tools/check_app_bundle.py [path/to/Evil Islands.app]   (default: $EI_BUILD_DIR/Evil Islands.app)

Checks the Info.plist keys, that no binary points outside the bundle or the
system (otool -L, recursively), the ad-hoc signature, and smoke-launches the
bundled binary from cwd "/" with EVILISLANDS_GAME_DIR (reaches the main
menu, clicks Exit, clean ExitProcess(0)), then the remembered game folder
(game_dir.txt in a temporary data dir) and the no-game-folder exit.
All runs use a temporary XDG_DATA_HOME.
"""
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build/release"))


def fail(msg):
    raise SystemExit("FAIL: " + msg)


def version():
    m = re.search(r"project\(EvilIslands VERSION ([0-9.]+)", open(os.path.join(ROOT, "CMakeLists.txt")).read())
    return m.group(1)


def macho_files(app):
    for d, _, fs in os.walk(app):
        for f in fs:
            p = os.path.join(d, f)
            if os.path.islink(p):
                continue
            r = subprocess.run(["file", "-b", p], capture_output=True, text=True)
            if "Mach-O" in r.stdout:
                yield p


def check_plist(app):
    with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
        pl = plistlib.load(f)
    want = {"CFBundleExecutable": "evilislands", "CFBundleName": "Evil Islands",
            "CFBundleDisplayName": "Evil Islands", "CFBundlePackageType": "APPL",
            "CFBundleShortVersionString": version(), "CFBundleVersion": version(),
            "LSApplicationCategoryType": "public.app-category.games",
            "NSHighResolutionCapable": True, "NSSupportsAutomaticGraphicsSwitching": True}
    for k, v in want.items():
        if pl.get(k) != v:
            fail("Info.plist %s = %r, expected %r" % (k, pl.get(k), v))
    for k in ("CFBundleIdentifier", "LSMinimumSystemVersion"):
        if not pl.get(k):
            fail("Info.plist lacks " + k)
    icon = pl.get("CFBundleIconFile")
    if icon and not os.path.exists(os.path.join(app, "Contents", "Resources", icon + ".icns")):
        fail("icon file missing")
    if not icon:
        print("note: bundle has no icon")
    exe = os.path.join(app, "Contents", "MacOS", pl["CFBundleExecutable"])
    if not os.access(exe, os.X_OK):
        fail("executable missing")
    return exe


def check_deps(app):
    n = 0
    for p in macho_files(app):
        n += 1
        out = subprocess.run(["otool", "-L", p], capture_output=True, text=True).stdout.splitlines()[1:]
        for l in out:
            d = l.split(" (")[0].strip()
            if d.startswith(("/usr/lib/", "/System/")):
                continue
            if d.startswith("@rpath/"):
                if not os.path.exists(os.path.join(app, "Contents", "Frameworks", d[7:])):
                    fail("%s: %s not in Frameworks" % (p, d))
                continue
            fail("%s depends on %s" % (p, d))
        rp = subprocess.run(["otool", "-l", p], capture_output=True, text=True).stdout
        for m in re.finditer(r"LC_RPATH\n\s+cmdsize \d+\n\s+path (.*) \(offset", rp):
            if not m.group(1).startswith(("@executable_path/../Frameworks", "@loader_path")):
                fail("%s has rpath %s" % (p, m.group(1)))
    print("deps: %d Mach-O files, none outside the bundle/system" % n)


def launch(exe, env_extra, secs, input_script=None):
    # The game rarely dies at startup with a host SIGSEGV (seen in plain
    # builds too, unrelated to the bundle): retry once.
    for attempt in range(2):
        rc, log = launch_once(exe, env_extra, secs, input_script)
        if "FATAL: SIGSEGV" not in log:
            break
        print("note: startup SIGSEGV, retrying")
    return rc, log


def launch_once(exe, env_extra, secs, input_script=None):
    td = tempfile.mkdtemp(prefix="ei_app_")
    try:
        env = {k: v for k, v in os.environ.items() if not k.startswith("EVILISLANDS_")}
        env.update(XDG_DATA_HOME=os.path.join(td, "data"), EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off")
        data = os.path.join(td, "data", "evilislands")
        env.update(env_extra(td, data) if callable(env_extra) else env_extra)
        if input_script:
            p = os.path.join(td, "input.txt")
            open(p, "w").write(input_script)
            env["EVILISLANDS_TEST_INPUT"] = p
        proc = subprocess.Popen([exe], cwd="/", env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, errors="replace")
        try:
            out, _ = proc.communicate(timeout=secs)
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            proc.kill()
            out, _ = proc.communicate()
            rc = None
        log = ""
        lp = os.path.join(data, "evilislands.log")
        if os.path.exists(lp):
            log = open(lp, errors="replace").read()
        return rc, out + log
    finally:
        shutil.rmtree(td, ignore_errors=True)


def main():
    app = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(BUILD, "Evil Islands.app"))
    if not os.path.isdir(app):
        fail("%s not built (cmake --build %s --target app)" % (app, BUILD))
    exe = check_plist(app)
    check_deps(app)
    r = subprocess.run(["codesign", "--verify", "--deep", "--strict", app], capture_output=True, text=True)
    if r.returncode:
        fail("codesign: " + r.stderr)
    print("codesign: valid")
    game = os.path.join(ROOT, "original")

    # 1. EVILISLANDS_GAME_DIR, menu, Exit -> ExitProcess(0); log in the data dir.
    rc, log = launch(exe, {"EVILISLANDS_GAME_DIR": game}, 40,
                     "10.0 pointer 205 211\n10.3 click left 0.2\n")
    if "starting Evil Islands %s from" % version() not in log:
        fail("no startup line in the log:\n" + log[-500:])
    if rc != 0 or "ExitProcess(0)" not in log:
        fail("no clean exit from the menu (rc=%s)" % rc)
    print("smoke: main menu reached, clean exit, log in the data dir")

    # 2. A remembered folder, no env, cwd "/".
    def remembered(td, data):
        os.makedirs(data)
        open(os.path.join(data, "game_dir.txt"), "w").write(game + "\n")
        return {}
    rc, log = launch(exe, remembered, 40, "10.0 pointer 205 211\n10.3 click left 0.2\n")
    if "from " + os.path.realpath(game) not in log or rc != 0:
        fail("remembered game folder not used (rc=%s)\n%s" % (rc, log[-500:]))
    print("remembered game_dir.txt: used")

    # 3. Nothing known (non-interactive): exits cleanly with a message.
    rc, log = launch(exe, {"EVILISLANDS_GAME_DIR": "/nonexistent"}, 20)
    if rc != 1 or "does not contain game.exe" not in log:
        fail("bad game folder not reported (rc=%s)" % rc)
    print("bad game folder: reported, exit 1")
    print("OK")


if __name__ == "__main__":
    main()
