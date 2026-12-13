#!/usr/bin/env python3
"""Patch the Stellaris 4.0.23 Linux binary so a sector capital may sit any distance from another.

Create Sector refuses a planet within 4 jumps of another sector capital ("Sector Capitals need to be
at least 5 jumps apart."). The 4 is not script, a define or a modifier: CCreateSectorCommand::IsValid
(0x1f24080) passes it as a literal to NSectorManager::IsWithinDistanceOfAnotherSectorCapital, which
hands it to FindSectorCapital; FindSectorCapital returns false at once for 0. Patching the literal
to 0 therefore removes that one check and nothing else. The core sector's own size is handled by the
mod (common/sector_types/00_core.txt); together they let a planet near the capital be released.

The patch is in the game binary, so it applies to every empire, AI included, and to multiplayer
(every player needs it, or their games disagree about which commands are valid). A Steam update or
"Verify integrity of game files" restores the original binary: rerun this script afterwards.

Usage: patch_sector_spacing.py [--revert | --check] [path/to/stellaris]
"""
import argparse
import os
import subprocess
import sys

DEFAULT = os.path.expanduser("~/.local/share/Steam/steamapps/common/Stellaris/stellaris")

# mov %rbx,%rdi ; mov $IMM,%esi ; call IsWithinDistanceOfAnotherSectorCapital  (vaddr 0x1f2413c)
OFFSET = 0x1B2413C  # file offset = vaddr - 0x400000 for .text in 4.0.23
VANILLA, PATCHED = 4, 0


def expected(imm):
    return bytes.fromhex("4889dfbe%02x000000e8875294ff" % imm)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--revert", action="store_true", help="restore the vanilla 4-jump spacing")
    g.add_argument("--check", action="store_true", help="report the binary's state, change nothing")
    ap.add_argument("binary", nargs="?", default=DEFAULT)
    a = ap.parse_args()

    with open(a.binary, "rb") as f:
        f.seek(OFFSET)
        cur = f.read(len(expected(VANILLA)))
    state = {expected(VANILLA): "vanilla", expected(PATCHED): "patched"}.get(cur)
    if state is None:
        sys.exit(f"{a.binary}: unexpected bytes {cur.hex()} at {OFFSET:#x}; not the 4.0.23 binary "
                 "this script knows. Nothing changed. Find the new site in a fresh disassembly "
                 "(README, 'Disassembly'): the mov $0x4,%esi before the call to "
                 "IsWithinDistanceOfAnotherSectorCapital in CCreateSectorCommand::IsValid.")
    want = "vanilla" if a.revert else "patched"
    if a.check or state == want:
        print(f"{a.binary}: {state}")
        return
    if subprocess.run(["pgrep", "-x", "stellaris"], capture_output=True).returncode == 0:
        sys.exit("stellaris is running; quit the game first. Nothing changed.")
    with open(a.binary, "r+b") as f:
        f.seek(OFFSET)
        f.write(expected(VANILLA if a.revert else PATCHED))
    print(f"{a.binary}: {state} -> {want}")


if __name__ == "__main__":
    main()
