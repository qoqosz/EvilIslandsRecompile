#!/usr/bin/env python3
"""Regression check: the optional HD texture pack (src/hd_textures.cpp).

Makes its own small pack, so HD Lands need not be installed: the menu's
landscape in magenta, 2048x2048 DXT1 without fallback pixel masks like
HD Lands (which the game refuses unless DXT formats are enumerated right),
and one object texture. With a game folder of links to original/:
- on: the menu's ground is magenta (the one step that opens the game); the
  merged archive holds the pack's textures and every other one byte for
  byte, the Esc menu's labels (a picture, Russian in HD Lands) included;
- terrain: the object texture is the game's own again;
- off, and unset: the game's own textures, link gone;
- a changed pack is merged again, an unchanged one is not;
- a bad setting, a truncated pack and a non-archive stop the start with a
  message, leave no partial file, and the game folder is never written.
All but the drawing uses a game.exe that is no program: the start ends
after the textures are set up, before a window opens. --no-window leaves
the drawing out.
"""
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import BUILD, ROOT, scan  # noqa: E402

ORIGINAL = os.path.join(ROOT, "original")
GROUND = ["zonemainmenunew000.mmp", "zonemainmenunew001.mmp", "zonemainmenunew002.mmp"]
OBJECT = "tree02.mmp"
LABELS = "escmenu00labels.mmp"


def read_res(path):
    d = open(path, "rb").read()
    magic, n, at, _ = struct.unpack_from("<4I", d, 0)
    assert magic == 0x19CE23C, path
    out = {}
    for i in range(n):
        _, length, off, _, ln, no = struct.unpack_from("<iIIIHI", d, at + i * 22)
        p = at + n * 22 + no
        out[d[p:p + ln].decode("cp1251").lower()] = d[off:off + length]
    return out


def write_res(path, files):
    data, table, names = b"", b"", b""
    for name, blob in files.items():
        table += struct.pack("<iIIIHI", -1, len(blob), 16 + len(data), 0, len(name), len(names))
        data += blob
        names += name.encode("cp1251")
    with open(path, "wb") as f:
        f.write(struct.pack("<4I", 0x19CE23C, len(files), 16 + len(data), len(names)))
        f.write(data + table + names)


def magenta(size):
    data, levels, s = b"", 0, size
    while True:
        data += struct.pack("<HHI", 0xF81F, 0xF81F, 0) * max(1, s // 4) ** 2
        levels += 1
        if s == 1:
            break
        s //= 2
    return struct.pack("<4I4sI", 0x504D4D, size, size, levels, b"DXT1", 4) + bytes(52) + data


def game_folder(path, playable=False):
    os.makedirs(os.path.join(path, "hd"))
    for n in os.listdir(ORIGINAL):
        if n.lower() == "game.exe" and not playable:
            with open(os.path.join(path, n), "wb") as f:
                f.write(b"not a program")
        elif n != "hd":
            os.symlink(os.path.join(ORIGINAL, n), os.path.join(path, n))
    return path


def start(game, data, mode, shot=None, seconds=30):
    """Runs the game until it ends or has saved `shot`; returns (exit code,
    None if it was still running, and its output)."""
    env = dict(os.environ, XDG_DATA_HOME=data, EVILISLANDS_SETTINGS_FILE="none",
               EVILISLANDS_BACKGROUND="1", EVILISLANDS_STARTUP_LOGOS="off")
    env.pop("EVILISLANDS_HD_TEXTURES", None)
    if mode is not None:
        env["EVILISLANDS_HD_TEXTURES"] = mode
    if shot:
        inp = shot + ".txt"
        with open(inp, "w") as f:
            f.write(f"3.0 shot {os.path.basename(shot)}\n")
        env.update(EVILISLANDS_TEST_INPUT=inp, EVILISLANDS_SHOT_DIR=os.path.dirname(shot))
    with open(os.path.join(os.path.dirname(data), "log.txt"), "w+") as log:
        p = subprocess.Popen([os.path.join(BUILD, "evilislands"), game], cwd=BUILD, env=env,
                             stdout=log, stderr=subprocess.STDOUT)
        end = time.time() + seconds
        while p.poll() is None and time.time() < end:
            if shot and os.path.exists(shot + ".bmp"):
                time.sleep(0.5)  # written whole
                break
            time.sleep(0.1)
        code = p.poll()
        if code is None:
            p.kill()
            p.wait()
        log.seek(0)
        return code, log.read()


def is_magenta(r, g, b):
    return r > 40 and b > 40 and r > 2 * g and b > 2 * g


def expect(ok, what, detail=""):
    if not ok:
        raise SystemExit(f"FAIL: {what}\n{detail[-1500:]}")


def check_bad(td, name, mode, pack, message):
    top = os.path.join(td, name)
    game = game_folder(os.path.join(top, "game"))
    data = os.path.join(top, "data")
    if pack is not None:
        with open(os.path.join(game, "hd", "textures.res"), "wb") as f:
            f.write(pack)
    code, log = start(game, data, mode)
    expect(code == 4 and message in log, f"{name}: expected exit 4 and '{message}', got {code}", log)
    merged = os.path.join(data, "evilislands", "hd")
    expect(not os.path.isdir(merged) or not os.listdir(merged), f"{name}: left files in {merged}")


def write_pack(game, ground, tree):
    write_res(os.path.join(game, "hd", "textures.res"), dict.fromkeys(GROUND, ground))
    write_res(os.path.join(game, "hd", "objtextures.res"),
              {OBJECT: tree, LABELS: tree, "not in the game.mmp": tree})


def check_modes(td):
    top = os.path.join(td, "modes")
    game, data = game_folder(os.path.join(top, "game")), os.path.join(top, "data")
    own = read_res(os.path.join(ORIGINAL, "res", "textures.res"))
    ground, tree = magenta(2048), magenta(512)
    write_pack(game, ground, tree)
    app = os.path.join(data, "evilislands")
    link = os.path.join(app, "install", "res", "textures.res")
    merged = os.path.join(app, "hd", "textures.res")

    def run(mode):
        code, log = start(game, data, mode)
        expect(code not in (None, 4) and "starting Evil Islands" in log,
               f"{mode}: the textures were not set up (exit {code})", log)

    run("on")
    expect(os.path.islink(link) and os.path.samefile(link, merged), "on: not linked")
    want = dict(own, **dict.fromkeys(GROUND, ground), **{OBJECT: tree})
    got = read_res(merged)
    expect(got[LABELS] == own[LABELS], "on: the Esc menu's labels were replaced")
    expect(got == want, "on: the merged archive differs from the game's plus the pack")
    made = os.stat(merged).st_ino
    run("on")
    expect(os.stat(merged).st_ino == made, "an unchanged pack was merged again")
    # A data folder that moved (or was cloned) keeps its merged file.
    moved = data + "_moved"
    os.rename(data, moved)
    code, log = start(game, moved, "on")
    expect(code not in (None, 4) and "replaced" not in log,
           f"a moved data folder was merged again (exit {code})", log)
    expect(os.stat(os.path.join(moved, "evilislands", "hd", "textures.res")).st_ino == made,
           "a moved data folder was merged again")
    os.rename(moved, data)

    for mode in ("off", "on", None):  # None: unset
        run(mode)
        expect(os.path.lexists(link) == (mode == "on"), f"{mode}: link {os.path.lexists(link)}")
    expect(os.stat(merged).st_ino == made, "switching off and on merged again")

    run("terrain")
    expect(read_res(merged) == dict(own, **dict.fromkeys(GROUND, ground)),
           "terrain: more or less than the landscape was replaced")
    write_res(os.path.join(game, "hd", "textures.res"), {GROUND[0]: own[GROUND[0]]})
    run("terrain")
    expect(read_res(merged) == own, "a changed pack was not merged again")


def check_drawn(td):
    top = os.path.join(td, "drawn")
    game, shot = game_folder(os.path.join(top, "game"), playable=True), os.path.join(top, "menu")
    write_pack(game, magenta(2048), magenta(512))
    code, log = start(game, os.path.join(top, "data"), "on", shot)
    expect(code is None, f"on: the game ended with {code}", log)
    expect("Can't" not in log, "on: the game reported an error", log)
    expect(os.path.exists(shot + ".bmp"), "on: no screenshot", log)
    n = scan(shot + ".bmp", (0, 0, 800, 600), 2, is_magenta)
    expect(n > 10000, f"on: the HD ground is not drawn ({n} magenta samples)", log)


def main():
    before = {f: os.stat(os.path.join(ORIGINAL, "res", f)).st_mtime_ns
              for f in os.listdir(os.path.join(ORIGINAL, "res"))}
    td = tempfile.mkdtemp(prefix="ei_hd_")
    try:
        pack = os.path.join(td, "pack.res")
        write_res(pack, {GROUND[0]: magenta(64)})
        good = open(pack, "rb").read()
        not_texture = os.path.join(td, "nt.res")
        write_res(not_texture, {GROUND[0]: bytes(200)})
        with ThreadPoolExecutor() as ex:
            jobs = [
                ex.submit(check_modes, td),
                ex.submit(check_bad, td, "setting", "maybe", None, "expected on, terrain or off"),
                ex.submit(check_bad, td, "truncated", "on", good[:-40], "incomplete"),
                ex.submit(check_bad, td, "garbage", "on", b"x" * 500, "not a .res archive"),
                ex.submit(check_bad, td, "no texture", "on", open(not_texture, "rb").read(),
                          "is not a texture"),
            ]
            if "--no-window" not in sys.argv[1:]:
                jobs.append(ex.submit(check_drawn, td))
            for j in jobs:
                j.result()
        for f, t in before.items():
            expect(os.stat(os.path.join(ORIGINAL, "res", f)).st_mtime_ns == t, f"{f} was written")
        drawn = "" if "--no-window" not in sys.argv[1:] else " (drawing not checked)"
        print(f"OK: HD textures on, terrain and off; bad packs are refused{drawn}")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
