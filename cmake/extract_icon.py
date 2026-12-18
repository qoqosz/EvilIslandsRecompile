#!/usr/bin/env python3
"""Make a macOS .icns from a PNG, or from the largest icon of a Windows PE file.

  extract_icon.py <icon.png | game.exe> <out.icns>

A PNG (resources/icon.png, 1024x1024) is scaled to every iconset size. A PE
file's RT_GROUP_ICON / RT_ICON resources are rebuilt into an .ico that sips
converts first. The iconset is packed with iconutil. Exit status 1 on any
failure (the caller then builds the bundle without an icon).
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile


def rva_to_off(secs, rva):
    for va, vsz, raw, rsz in secs:
        if va <= rva < va + max(vsz, rsz):
            return rva - va + raw
    raise ValueError("bad RVA")


def read_resources(b):
    pe = struct.unpack_from("<I", b, 0x3C)[0]
    nsec, = struct.unpack_from("<H", b, pe + 6)
    optsz, = struct.unpack_from("<H", b, pe + 20)
    opt = pe + 24
    magic, = struct.unpack_from("<H", b, opt)
    ddir = opt + (96 if magic == 0x10B else 112)
    rsrc_rva, _ = struct.unpack_from("<II", b, ddir + 2 * 8)
    if not rsrc_rva:
        raise ValueError("no resources")
    sec = opt + optsz
    secs = []
    for i in range(nsec):
        vsz, va, rsz, raw = struct.unpack_from("<IIII", b, sec + 40 * i + 8)
        secs.append((va, vsz, raw, rsz))
    base = rva_to_off(secs, rsrc_rva)

    def entries(off):
        nn, ni = struct.unpack_from("<HH", b, off + 12)
        out = []
        for i in range(nn + ni):
            name, val = struct.unpack_from("<II", b, off + 16 + 8 * i)
            out.append((name, val))
        return out

    res = {}
    for tname, tval in entries(base):
        if tname not in (3, 14):
            continue
        for nname, nval in entries(base + (tval & 0x7FFFFFFF)):
            for lname, lval in entries(base + (nval & 0x7FFFFFFF)):
                d = base + lval
                drva, dsz = struct.unpack_from("<II", b, d)
                o = rva_to_off(secs, drva)
                res.setdefault(tname, {}).setdefault(nname, b[o:o + dsz])
    return res


def build_ico(res):
    groups = res.get(14, {})
    icons = res.get(3, {})
    if not groups:
        raise ValueError("no RT_GROUP_ICON")
    grp = groups[sorted(groups)[0]]
    _, _, count = struct.unpack_from("<HHH", grp, 0)
    ents = []
    for i in range(count):
        w, h, cc, _, planes, bpp, size, iid = struct.unpack_from("<BBBBHHIH", grp, 6 + 14 * i)
        ents.append((w, h, cc, planes, bpp, icons[iid]))
    ico = struct.pack("<HHH", 0, 1, len(ents))
    off = 6 + 16 * len(ents)
    data = b""
    for w, h, cc, planes, bpp, img in ents:
        ico += struct.pack("<BBBBHHII", w, h, cc, 0, planes, bpp, len(img), off + len(data))
        data += img
    return ico + data


def main():
    src, out = sys.argv[1:3]
    td = tempfile.mkdtemp(prefix="ei_icon_")
    try:
        if src.lower().endswith(".png"):
            base = src
        else:
            icop = os.path.join(td, "a.ico")
            open(icop, "wb").write(build_ico(read_resources(open(src, "rb").read())))
            # sips reads the .ico's best image.
            base = os.path.join(td, "base.png")
            subprocess.run(["sips", "-s", "format", "png", icop, "--out", base], check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        iconset = os.path.join(td, "a.iconset")
        os.mkdir(iconset)
        # Every iconset size from the one base image.
        for n in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                px = n * scale
                name = "icon_%dx%d%s.png" % (n, n, "@2x" if scale == 2 else "")
                subprocess.run(["sips", "-z", str(px), str(px), base, "--out",
                                os.path.join(iconset, name)], check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["iconutil", "-c", "icns", iconset, "-o", out], check=True)
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa
        print("icon extraction failed: %s" % e, file=sys.stderr)
        sys.exit(1)
