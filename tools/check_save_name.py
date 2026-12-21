#!/usr/bin/env python3
"""Regression check: a save's name takes Polish letters.

Runs the menu -> difficulty -> tutorial flow, opens the save dialog
(Esc, ZAPISZ) and types a name mixing keys (through TranslateMessage's
US layout) and host text (the scripted "text" command, as the host's
text input delivers it: Option+A on a Polish keyboard is "ą"), then
Enter saves. The name must reach info.sav in Windows-1250, the code
page the game's text is in.
"""
import glob
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_scene_render import run_game  # noqa: E402

NAME = "zażółć ĘŚĄ Łńx"


def main():
    td = tempfile.mkdtemp(prefix="ei_savename_")
    try:
        run_game(td, [
            "2.0 pointer 205 97", "2.2 click left 0.6",     # NOWA GRA
            "3.5 pointer 150 215", "3.7 click left 0.6",    # difficulty OK
            "4.8 key Escape 0.1",     # skip the intro movie
            "9.5 pointer 199 238", "9.7 click left 0.8",    # close tutorial page
            "12.0 key Escape 0.15",                         # in-game menu
            "13.5 pointer 200 62", "13.7 click left 0.3",   # ZAPISZ
            "16.0 key Z 0.08", "16.3 text ażółć", "16.6 key Space 0.08",
            "16.9 text ĘŚĄ_Łń", "17.2 key X 0.08",
            "18.5 key Return 0.1",
        ], timeout=24, shot_every=600)
        want = NAME.encode("cp1250")
        infos = glob.glob(os.path.join(td, "data", "evilislands", "install", "saves", "*", "info.sav"))
        named = [p for p in infos if want in open(p, "rb").read()]
        if not named:
            raise SystemExit(f"FAIL: no save named {NAME!r} (in Windows-1250) among {len(infos)} saves")
        print(f"OK: typed save name {NAME!r} saved in Windows-1250 "
              f"({os.path.basename(os.path.dirname(named[0]))})")
    finally:
        shutil.rmtree(td, ignore_errors=True)


if __name__ == "__main__":
    main()
