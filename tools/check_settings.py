#!/usr/bin/env python3
"""Every setting is declared, so the settings file can set it.

Settings are read by name with recomp::Env("NAME") (environment variable
EVILISLANDS_NAME, else the settings file evilislands.ini; see
docs/settings.md) and declared next to where they are read
(recomp::DeclareSettings). This check fails when:
- the code reads a name (Env, EnvVariable, the T&L EnvFlag) that is not
  declared, or reads an EVILISLANDS_ variable with getenv;
- a check script sets an EVILISLANDS_ variable that is not declared (a
  stale or misspelled name);
- the built game (`evilislands --settings`) lists a name the source does
  not declare. (The source may declare more: SwARc modules this game does
  not build, such as Direct3D 9, declare theirs too.)
No game launch: --settings exits before the game starts.
"""
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, os.environ.get("EI_BUILD_DIR", "build/release"))
# The parts of SwARc this game builds: base, x86 core, Win32 platform.
SOURCES = ["src", "SwARc/src/runtime", "SwARc/src/x86", "SwARc/platforms/win32/src"]
READ = re.compile(r'\b(?:Env|EnvVariable|EnvFlag|SettingSource)\("([A-Z0-9_]+)"\)')
DECLARED = re.compile(r'^\s*\{"([A-Z0-9_]+)",\s*"[a-z]+",', re.M)
GETENV = re.compile(r'getenv\("EVILISLANDS_')
TOOL_VAR = re.compile(r'\bEVILISLANDS_([A-Z0-9_]+)')


def source_files():
    for top in SOURCES:
        for d, _, files in os.walk(os.path.join(ROOT, top)):
            for f in files:
                if f.endswith((".cpp", ".h", ".mm")):
                    yield os.path.join(d, f)


def main():
    read, declared, bad = {}, set(), []
    for path in source_files():
        text = open(path, encoding="utf-8", errors="replace").read()
        rel = os.path.relpath(path, ROOT)
        for line in text.splitlines():
            if line.lstrip().startswith("//"):
                continue
            for m in READ.finditer(line):
                read.setdefault(m.group(1), rel)
        if "DeclareSettings" in text:
            declared |= set(DECLARED.findall(text))
        if GETENV.search(text):
            bad.append(f"{rel}: reads an EVILISLANDS_ variable with getenv (use recomp::Env)")
    for name, where in sorted(read.items()):
        if name not in declared:
            bad.append(f"{where}: reads '{name}', which no DeclareSettings declares")
    tools = os.path.join(ROOT, "tools")
    for f in sorted(os.listdir(tools)):
        if not f.endswith((".py", ".sh")) or f == os.path.basename(__file__):
            continue
        for m in TOOL_VAR.finditer(open(os.path.join(tools, f), encoding="utf-8").read()):
            if m.group(1) not in declared:
                bad.append(f"tools/{f}: sets EVILISLANDS_{m.group(1)}, which is not a setting")

    exe = os.path.join(BUILD, "evilislands")
    with tempfile.TemporaryDirectory() as td:
        env = dict(os.environ, XDG_DATA_HOME=td, EVILISLANDS_SETTINGS_FILE="none")
        r = subprocess.run([exe, "--settings"], env=env, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        bad.append(f"{exe} --settings failed: {r.stderr.strip()[:500]}")
    listed = {l.split()[0] for l in r.stdout.splitlines()[1:] if l.strip()}
    if "MAX_FPS" not in listed or "RESOLUTION" not in listed:
        bad.append("the built game lists no SwARc or no game settings (rebuild?)")
    for name in sorted(listed - declared):
        bad.append(f"listed by the game but not found in the source: {name}")

    for b in bad:
        print("FAIL:", b)
    if bad:
        return 1
    print(f"OK: {len(declared)} settings declared, every read one among them")
    return 0


if __name__ == "__main__":
    sys.exit(main())
