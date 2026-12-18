#!/usr/bin/env python3
"""Patch the Stellaris 4.0.23 Linux binary so artillery ships kite the nearest enemy.

Every ship_behavior whose attack_move_pattern is maintain_distance (vanilla `artillery` and
`carrier`, and any mod behaviour using it) then:

- targets the nearest hostile ship. CShipTargeting::CalcBestTarget (0x1966860) picks the main
  target by a score (ComputePotentialTargetScore, 0x1966c70) built from size, tracking, evasion,
  health and a random factor of up to x4, with distance counted only from the fleet and barely
  (x max(0.1, 1 - 0.002 d)). Both of CalcBestTarget's calls to it go to a cave instead
  (tools/patch_artillery_kite.s), which calls the original and, for these ships, replaces the
  score with one that falls with the square of the ship-to-target distance. Targets the original
  refuses stay refused; the x1.1 bonus for keeping the current target still applies, and a ship
  still re-picks only every 10 ticks while its target is valid.
- runs from that target whenever it is within range R, and closes in at full speed otherwise.
  CMovementPatternMaintainDistance::CalculateTargetRotationAndSpeed (0x2263f50) turns away only
  when d^2 < 0.30 R^2 (d < 0.55 R); between that and R it moves toward the target. The patch points
  that constant at 1.0, so the ship turns away at d < R. R is the behaviour's preferred range
  (`max` = the ship's longest weapon). Combat movement runs the attack pattern only while the
  target is within max(own range, 1.1 x the target's longest weapon), the passive pattern beyond.

Ships move the way they face, so a ship running away has its target behind it: weapons with a
firing arc (energy torpedoes, every XL weapon) fire only while it faces the target.

The cave sits in the zero padding after the executable segment (0x39e7be1..0x39e8000, on the
segment's last page); the program header's sizes are extended to cover it. It is assembled from
the .s file with `as` and `ld` (binutils) when the patch is applied.

The change reaches the gamestate (targets and positions), so AI empires use it too, and in
multiplayer every player needs the same binary. A Steam update or "Verify integrity of game files"
restores the original binary: rerun this script afterwards.

Usage: patch_artillery_kite.py [--revert | --check] [path/to/stellaris]
"""
import argparse
import os
import struct
import subprocess
import sys
import tempfile

DEFAULT = os.path.expanduser("~/.local/share/Steam/steamapps/common/Stellaris/stellaris")
HERE = os.path.dirname(os.path.abspath(__file__))
DELTA = 0x400000            # file offset = vaddr - 0x400000 in 4.0.23 (text and rodata)
CAVE = 0x39E7BF0            # 16-aligned, after the executable segment's last byte (0x39e7be0)
CAVE_LIMIT = 0x39E8000      # next segment
SEG_VADDR = 0x12ED000       # the R E LOAD segment
SEG_SIZE = 0x26FABE1        # its p_filesz = p_memsz in 4.0.23
CPTS = 0x1966C70            # CShipTargeting::ComputePotentialTargetScore
VONE = 0x3EA5D48            # fixed-point 1.0
V30 = 0x3EA5CC8             # fixed-point 0.30


def rel32(at, length, target):
    return struct.pack("<i", target - (at + length)).hex()


# (vaddr, vanilla bytes, patched bytes)
SITES = [
    # MaintainDistance: mov V30(%rip),%rax -> mov VONE(%rip),%rax
    (0x2264022, "488b05" + rel32(0x2264022, 7, V30), "488b05" + rel32(0x2264022, 7, VONE)),
    # CalcBestTarget, both loops: call ComputePotentialTargetScore -> call the cave
    (0x1966984, "e8" + rel32(0x1966984, 5, CPTS), "e8" + rel32(0x1966984, 5, CAVE)),
    (0x1966B00, "e8" + rel32(0x1966B00, 5, CPTS), "e8" + rel32(0x1966B00, 5, CAVE)),
]


def assemble():
    src = os.path.join(HERE, "patch_artillery_kite.s")
    with tempfile.TemporaryDirectory() as d:
        o, elf, out = (os.path.join(d, n) for n in ("cave.o", "cave.elf", "cave.bin"))
        subprocess.run(["as", "--64", "-o", o, src], check=True)
        subprocess.run(["ld", "-Ttext=0x%x" % CAVE, "-e", "_start", "-o", elf, o], check=True)
        subprocess.run(["objcopy", "-O", "binary", "-j", ".text", elf, out], check=True)
        code = open(out, "rb").read()
    if CAVE + len(code) > CAVE_LIMIT:
        sys.exit("cave is %d bytes, %d fit" % (len(code), CAVE_LIMIT - CAVE))
    return code


def phdr_offset(data):
    """File offset of the R E LOAD program header's p_filesz."""
    phoff, = struct.unpack_from("<Q", data, 0x20)
    phentsize, phnum = struct.unpack_from("<HH", data, 0x36)
    for i in range(phnum):
        off = phoff + i * phentsize
        ptype, flags, _, vaddr = struct.unpack_from("<IIQQ", data, off)
        if ptype == 1 and vaddr == SEG_VADDR:
            return off + 32
    sys.exit("no LOAD segment at 0x%x: not the 4.0.23 binary" % SEG_VADDR)


def state_of(data, code):
    states = set()
    for vaddr, vanilla, patched in SITES:
        cur = data[vaddr - DELTA:vaddr - DELTA + len(vanilla) // 2].hex()
        states.add({vanilla: "vanilla", patched: "patched"}.get(cur, "unknown %x %s" % (vaddr, cur)))
    po = phdr_offset(data)
    size = struct.unpack_from("<QQ", data, po)
    cave = data[CAVE - DELTA:CAVE - DELTA + len(code)]
    if size == (SEG_SIZE, SEG_SIZE) and not any(data[SEG_VADDR + SEG_SIZE - DELTA:CAVE_LIMIT - DELTA]):
        states.add("vanilla")
    elif size == ((CAVE + len(code) - SEG_VADDR),) * 2 and cave == code:
        states.add("patched")
    else:
        states.add("unknown cave/segment size %s" % (size,))
    return states.pop() if len(states) == 1 else "mixed: " + ", ".join(sorted(states))


def running(binary):
    """Whether a stellaris process runs this file (another copy, such as a test one, may run)."""
    pids = subprocess.run(["pgrep", "-x", "stellaris"], capture_output=True, text=True).stdout.split()
    for pid in pids:
        try:
            if os.path.samefile("/proc/%s/exe" % pid, binary):
                return True
        except OSError:
            return True     # cannot tell: assume it is
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--revert", action="store_true", help="restore the vanilla code")
    g.add_argument("--check", action="store_true", help="report the binary's state, change nothing")
    ap.add_argument("binary", nargs="?", default=DEFAULT)
    a = ap.parse_args()

    code = assemble()
    data = open(a.binary, "rb").read()
    state = state_of(data, code)
    if state not in ("vanilla", "patched"):
        sys.exit("%s: %s; not a binary this script knows (or patched from a different .s). "
                 "Nothing changed. Revert with the .s it was patched from, or restore the "
                 "original binary from Steam." % (a.binary, state))
    want = "vanilla" if a.revert else "patched"
    if a.check or state == want:
        print("%s: %s" % (a.binary, state))
        return
    if running(a.binary):
        sys.exit("%s is running; quit the game first. Nothing changed." % a.binary)
    po = phdr_offset(data)
    with open(a.binary, "r+b") as f:
        for vaddr, vanilla, patched in SITES:
            f.seek(vaddr - DELTA)
            f.write(bytes.fromhex(vanilla if a.revert else patched))
        f.seek(CAVE - DELTA)
        f.write(bytes(len(code)) if a.revert else code)
        f.seek(po)
        size = SEG_SIZE if a.revert else CAVE + len(code) - SEG_VADDR
        f.write(struct.pack("<QQ", size, size))
    print("%s: %s -> %s (cave %d bytes)" % (a.binary, state, want, len(code)))


if __name__ == "__main__":
    main()
