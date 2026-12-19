#!/usr/bin/env python3
"""Patch the Stellaris 4.0.23 Linux binary so a human player may release vassals while at war.

Release Vassal is refused with "Must be at peace to release vassals." (CREATE_VASSAL_AT_WAR). That
check is not script: the game rule can_release_vassal has no war test, and no script file uses the
key. It is engine code in CCountry::CanCreateVassal(CSector const&, CString*) (0x1bfef90), which every
path goes through: the Release Vassal screen (via the species overload, 0x1bff4b0) and
CCreateVassalCommand::IsValid (0x1b46c30), which also guards the executed command. There:

    1bff165  cmpl $0x0,0x27b4(%r15)     ; the country's war count (CCountry::IsInAnyWar reads it)
    1bff16d  je   1bff249               ; no wars: go on to the remaining checks
    1bff173  ...                        ; else: append CREATE_VASSAL_AT_WAR and return false

The block at 0x1bff173 is reached only from that je. Its first 63 bytes (a newline before the
message when the reason string already holds text) are rewritten more compactly, freeing room to
test the country first: if it is human-controlled, jump to 0x1bff249 as if it were at peace.
"Human-controlled" is 0x2c1c(country) != 0, the field the is_ai trigger (CAiTrigger::ActualEvaluate,
0x2f2b870) and CMessageSystem::IsHumanRecipient read. The message code from 0x1bff1b2 on is untouched
and stays at its original addresses, so the function's exception tables still describe it. AI
empires keep the vanilla rule; nothing else about releasing (core sector, subject overlords,
species rules) changes.

The new block's source is BLOCK_ASM below; PATCHED is its assembly at 0x1bff173
(`as --64` + `ld -Ttext=0x1bff173` with the symbols in the comments), checked byte for byte.

Multiplayer: every player needs the same binary, or their games disagree about which commands are
valid. A Steam update or "Verify integrity of game files" restores the original binary: rerun this
script afterwards.

Usage: patch_release_at_war.py [--revert | --check] [path/to/stellaris]
"""
import argparse
import os
import subprocess
import sys

DEFAULT = os.path.expanduser("~/.local/share/Steam/steamapps/common/Stellaris/stellaris")

OFFSET = 0x17FF173  # vaddr 0x1bff173; file offset = vaddr - 0x400000 for .text in 4.0.23

# The war test just before the block; never written, only checked, to be sure of the site.
GATE = bytes.fromhex("4183bfb427000000" "0f84d6000000")

VANILLA = bytes.fromhex(
    "4885ed0f84d10200004889efe8bc49a70185c0742a488b4d00489831db807c08ff0a0f95c0741888c30f1f4000"
    "beeed9ea034889efe85344a70183c3ff75ee")

BLOCK_ASM = """
    cmpl   $0x0,0x2c1c(%r15)      # human-controlled country?
    jne    0x1bff249              # yes: on to the remaining checks, as if at peace
    test   %rbp,%rbp              # vanilla from here: no reason string -> return false
    je     0x1bff44d
    mov    %rbp,%rdi
    call   0x3673b40              # CString::GetSize
    test   %eax,%eax
    je     1f
    mov    0x0(%rbp),%rcx
    cltq
    cmpb   $0xa,-0x1(%rax,%rcx,1) # already ends in a newline?
    je     1f
    mov    $0x3ead9ee,%esi        # "\\n"
    mov    %rbp,%rdi
    call   0x3673600              # CString::operator+=(char const*)
    xchg   %ax,%ax                # 2-byte nop, pads to the original 63 bytes
1:                                # 0x1bff1b2: vanilla localises and appends CREATE_VASSAL_AT_WAR
"""

PATCHED = bytes.fromhex(
    "4183bf1c2c0000000f85c80000004885ed0f84c30200004889efe8ae49a70185c0741c488b4d004898807c08ff0a"
    "740fbeeed9ea034889efe85044a7016690")

assert len(VANILLA) == len(PATCHED) == 63


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--revert", action="store_true", help="restore the vanilla at-peace rule")
    g.add_argument("--check", action="store_true", help="report the binary's state, change nothing")
    ap.add_argument("binary", nargs="?", default=DEFAULT)
    a = ap.parse_args()

    with open(a.binary, "rb") as f:
        f.seek(OFFSET - len(GATE))
        gate = f.read(len(GATE))
        cur = f.read(len(VANILLA))
    state = {VANILLA: "vanilla", PATCHED: "patched"}.get(cur) if gate == GATE else None
    if state is None:
        sys.exit(f"{a.binary}: unexpected bytes at {OFFSET - len(GATE):#x}; not the 4.0.23 binary "
                 "this script knows. Nothing changed. Find the new site in a fresh disassembly "
                 "(README, 'Disassembly'): the cmpl $0x0,<war count>(%r15) and je just before the "
                 "CREATE_VASSAL_AT_WAR message in CCountry::CanCreateVassal(CSector const&, CString*).")
    want = "vanilla" if a.revert else "patched"
    if a.check or state == want:
        print(f"{a.binary}: {state}")
        return
    if subprocess.run(["pgrep", "-x", "stellaris"], capture_output=True).returncode == 0:
        sys.exit("stellaris is running; quit the game first. Nothing changed.")
    with open(a.binary, "r+b") as f:
        f.seek(OFFSET)
        f.write(VANILLA if a.revert else PATCHED)
    print(f"{a.binary}: {state} -> {want}")


if __name__ == "__main__":
    main()
