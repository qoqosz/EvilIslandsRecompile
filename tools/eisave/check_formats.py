#!/usr/bin/env python3
"""Self-check of the save reader on the saves present on this machine:
every original save slot decompresses with a matching checksum and
round-trips through a raw container."""
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import codec  # noqa: E402

HOME = os.path.expanduser("~")
ORIG = os.path.join(os.environ.get("XDG_DATA_HOME", HOME + "/Library/Application Support"),
                    "evilislands/install/saves")


def main():
    n = 0
    for path in sorted(glob.glob(ORIG + "/*/*.sav")):
        if os.path.basename(path) not in ("scenario.sav", "mission.sav"):
            continue
        magic, _, data = codec.read_container(open(path, "rb").read())
        m2, _, d2 = codec.read_container(codec.write_container(magic, data))
        assert (m2, d2) == (magic, data), path
        n += 1
    print(f"OK: {n} original save files decode and round-trip")


if __name__ == "__main__":
    main()
