#!/usr/bin/env python3
"""Pack "Evil Islands.app" into a compressed disk image for installing.

  make_dmg.py --app "Evil Islands.app" --out "Evil Islands 0.1.dmg" --version 0.1

The image holds the app and a link to /Applications (drag one onto the
other), compressed (UDZO). Afterwards it is verified, mounted read-only and
the app's signature checked. Like the app, it contains code lifted from
your copy of the game: it is for your own Macs, not for sharing.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile

VOLUME = "Evil Islands"


def run(*a):
    return subprocess.run(a, check=True, text=True, capture_output=True).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--version", required=True)
    a = ap.parse_args()
    if not os.path.isdir(os.path.join(a.app, "Contents", "MacOS")):
        sys.exit("not an app bundle: " + a.app)
    run("codesign", "--verify", "--deep", "--strict", a.app)

    td = tempfile.mkdtemp(prefix="ei_dmg_")
    try:
        stage = os.path.join(td, VOLUME)
        os.mkdir(stage)
        app_name = os.path.basename(os.path.normpath(a.app))
        # ditto keeps the signature's extended attributes and symlinks.
        run("ditto", a.app, os.path.join(stage, app_name))
        os.symlink("/Applications", os.path.join(stage, "Applications"))
        if os.path.exists(a.out):
            os.unlink(a.out)
        run("hdiutil", "create", "-volname", "%s %s" % (VOLUME, a.version), "-srcfolder",
            stage, "-fs", "HFS+", "-format", "UDZO", "-imagekey", "zlib-level=9", "-ov", a.out)

        run("hdiutil", "verify", a.out)
        mnt = os.path.join(td, "mnt")
        os.mkdir(mnt)
        run("hdiutil", "attach", a.out, "-readonly", "-nobrowse", "-noautoopen",
            "-mountpoint", mnt)
        try:
            app = os.path.join(mnt, app_name)
            run("codesign", "--verify", "--deep", "--strict", app)
            if os.readlink(os.path.join(mnt, "Applications")) != "/Applications":
                sys.exit("the image's Applications link is wrong")
        finally:
            run("hdiutil", "detach", mnt, "-quiet")
    finally:
        shutil.rmtree(td, ignore_errors=True)
    print("built %s (%.1f MB)" % (a.out, os.path.getsize(a.out) / 1e6))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit("%s failed: %s" % (" ".join(e.cmd[:2]), (e.stderr or "").strip()))
