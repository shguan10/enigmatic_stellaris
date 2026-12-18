#!/usr/bin/env python3
"""Patch the Stellaris 4.0.23 Linux binary so the technology screen shows the level being researched.

Each area's card on the technology screen (CTechnologyViewAreaEntry::UpdateEntry, 0x28ec400)
caches the CTechnology it last drew at +0x310 and rebuilds the card's name, level and description
only when the area's current tech differs from it; progress, cost and time left are redrawn every
update either way. An empty area resets the cache. A hand pick always passes through an empty area,
but auto-research refills it in the same daily tick, so when it picks the same repeatable again the
card keeps the previous level's numeral ("Interstellar Assembly V" while VI is researched) until
the save is reloaded. Sticky repeatables make that the normal case.

The patch removes the cache test: the function has two copies of it (one per visibility state of
the card's widget), each a cmp of the current tech against +0x310 followed by a branch past the
rebuild. The first branch is pointed at the rebuild, the second is replaced by a NOP. The card is
then rebuilt on every update, its level read afresh from GetTechnologyLevel.

Display only: nothing it changes reaches the gamestate, so AI empires and multiplayer are
unaffected. A Steam update or "Verify integrity of game files" restores the original binary:
rerun this script afterwards.

Usage: patch_tech_card_refresh.py [--revert | --check] [path/to/stellaris]
"""
import argparse
import os
import subprocess
import sys

DEFAULT = os.path.expanduser("~/.local/share/Steam/steamapps/common/Stellaris/stellaris")
TEXT_DELTA = 0x400000  # file offset = vaddr - 0x400000 for .text in 4.0.23

CMP = "4939be10030000"  # cmp %rdi,0x310(%r14)
# (vaddr, vanilla bytes, patched bytes); each starts at the cmp.
SITES = [
    # jne 28ec673 (rebuild) ; jmp 28ec8e6 (skip)  ->  jmp 28ec673
    (0x28EC4B8, CMP + "0f85ae010000" + "e91c040000", CMP + "0f85ae010000" + "e9a9010000"),
    # je 28ec8e6 (skip)  ->  6-byte NOP, falling through to the rebuild at 28ec673
    (0x28EC666, CMP + "0f8473020000", CMP + "660f1f440000"),
]


def state_of(binary):
    states = set()
    with open(binary, "rb") as f:
        for vaddr, vanilla, patched in SITES:
            f.seek(vaddr - TEXT_DELTA)
            cur = f.read(len(vanilla) // 2).hex()
            states.add({vanilla: "vanilla", patched: "patched"}.get(cur, f"unknown {cur}"))
    return states.pop() if len(states) == 1 else "mixed: " + ", ".join(sorted(states))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--revert", action="store_true", help="restore the vanilla cache test")
    g.add_argument("--check", action="store_true", help="report the binary's state, change nothing")
    ap.add_argument("binary", nargs="?", default=DEFAULT)
    a = ap.parse_args()

    state = state_of(a.binary)
    if state not in ("vanilla", "patched"):
        sys.exit(f"{a.binary}: {state}; not the 4.0.23 binary this script knows. Nothing changed. "
                 "Find the new sites in a fresh disassembly (README, 'Disassembly'): the two "
                 "cmp %rdi,<cache>(%r14) in CTechnologyViewAreaEntry::UpdateEntry and the "
                 "branches after them that skip the CTechEntryWindowUpdate::UpdateEntry call.")
    want = "vanilla" if a.revert else "patched"
    if a.check or state == want:
        print(f"{a.binary}: {state}")
        return
    if subprocess.run(["pgrep", "-x", "stellaris"], capture_output=True).returncode == 0:
        sys.exit("stellaris is running; quit the game first. Nothing changed.")
    with open(a.binary, "r+b") as f:
        for vaddr, vanilla, patched in SITES:
            f.seek(vaddr - TEXT_DELTA)
            f.write(bytes.fromhex(vanilla if a.revert else patched))
    print(f"{a.binary}: {state} -> {want}")


if __name__ == "__main__":
    main()
