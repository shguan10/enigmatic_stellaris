"""Regenerate the sticky-repeatable research files.

Usage: python3 tools/make_sticky_repeatables.py <Stellaris install dir> <mod dir> [<Giga dir>]

Auto-research keeps researching the repeatable technology a human empire last researched in
each area (physics, society, engineering), in preference to everything else on offer there.

How auto-research picks (4.0.23 disassembly): CCountry::DailyUpdateSerial calls
CTechnologyStatus::GetTechToResearch for every idle area whose auto-research is on, and that
draws one of the area's current options at random, weighted by GetAIWeight: the tech's
ai_weight block, times AI_TECHNOLOGY_INFINITELY_REPEATABLE_WEIGHT_MULT (0.01) for a levels = -1
tech, times 1.5 if rare, times (dearest option's cost / this tech's cost)^2, raised to 1.0 if
below. A manual pick is never replaced: only an idle area is filled.

So every repeatable here gets modifiers that apply only for a human country holding the flag
enigmatic_sticky_<tech>: weight_modifier x1000, so it is always among the area's options, and
ai_weight raised to about 1e8 (1e6 after the 0.01), so auto-research takes it over anything else
offered. The cost term is what makes that size necessary: the sticky tech is usually the dearest
option, so a cheap one offered beside it gets (cost ratio)^2, 1e4 and more (tried: x100000 lost
to cheap society techs every time). The 1e8 is reached as add 2000000 then factor 50, because a
script literal is capped near 2.1M, and MTTHModifyNumber multiplies two raw 64-bit values at
1e5 scale, so a product over ~9.2e8 overflows (the megastructure techs already start at x100,
so a plain factor cannot reach it). After the 0.01 and GetAIWeight's own multiplications it
still fits: 1e6 x (cost ratio)^2 overflows only past a ratio of ~90. Event enigmatic.15
(on_tech_increased; the Giga fork has its own) sets the flag for the repeatable just researched
and clears it from the area's other repeatables. Researching a different repeatable switches;
nothing clears the area's choice otherwise.

Writes:
- <mod>/common/technology/00_{phys,soc,eng}_tech_repeatable.txt: same-named copies of vanilla's.
- <mod>/common/technology/00_megastructures.txt: edited in place (the wonder techs this mod made
  repeatable). Rerun after tools/make_megastructure_caps.py, which rewrites it.
- <mod>/common/scripted_effects/enigmatic_sticky_repeatable_effects.txt.
- With <Giga dir>: Giga's ordinary repeatables edited in place, and the Giga side's own
  effect, event and on_action files (Giga loads after this mod, so it cannot be edited from here).

Capped repeatables (levels = 5 and the like) are included: once maxed they are no longer offered,
so auto-research goes back to its normal picks in that area. Event-driven repeatables are left out, so auto-research treats them as vanilla does: the
L-Cluster clue, Cosmogenesis Thesis, and Giga's Blokkat and EAWAF techs.

A tech's whole file is replaced rather than the tech redefined elsewhere, because a redefined
technology is merged into the earlier one, not replaced. Rerunning is safe: earlier insertions
(marked STICKY_MARK) are removed first.
"""
import os
import re
import sys

STICKY_MARK = "# ENIGMATIC: sticky repeatable (tools/make_sticky_repeatables.py)"
DRAW = ["factor = 1000"]
AI = ["add = 2000000", "factor = 50"]

VANILLA_FILES = ["00_phys_tech_repeatable.txt", "00_soc_tech_repeatable.txt",
                 "00_eng_tech_repeatable.txt"]
MOD_FILES = ["00_megastructures.txt"]
GIGA_FILES = ["giga_04_repeatables.txt", "giga_10_katzen.txt", "giga_12_asteroid_artillery.txt",
              "giga_14_defense_nexus_repeatables.txt", "giga_16_frameworld.txt"]
EXCLUDED = {"tech_repeatable_lcluster_clue", "tech_cosmogenesis_thesis",
            "giga_tech_blokkat_scrap_research", "giga_tech_blokkat_scrap_damage",
            "giga_tech_eawaf_weapons_repeatable", "giga_tech_blokkat_society_repeatable",
            "giga_tech_blokkat_physics_repeatable", "giga_tech_blokkat_engineering_repeatable"}
# Giga's ordinary repeatables, so this mod's flag clearing covers them without Giga present.
# Checked against the Giga files whenever a Giga dir is given.
GIGA_TECHS = {"giga_tech_repeatable_dimensional_storage": "physics",
              "giga_tech_repeatable_reduced_mega_building_time": "engineering",
              "giga_tech_repeatable_increased_katzen_damage": "engineering",
              "giga_tech_repeatable_asteroid_artillery_upgrade": "engineering",
              "giga_tech_repeatable_defense_nexus_capacity_upgrade": "engineering",
              "tech_frameworld_repeatable_outpost_output": "society"}

TOP = re.compile(r"^(\w+) = \{", re.M)


def block_end(text, start):
    """Index just past the brace that closes the one opened at text[start - 1]."""
    depth, i = 1, start
    while depth:
        c = text[i]
        if c == "#":
            i = text.index("\n", i)
            continue
        if c == '"':
            i = text.index('"', i + 1)
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        i += 1
    return i


def strip_old(text):
    """Remove modifiers inserted by an earlier run."""
    return re.sub(r"\t\tmodifier = \{\t" + re.escape(STICKY_MARK) + r"\n.*?\t\t\}\n", "", text,
                  flags=re.S)


def repeatables(text):
    """(key, area, start, end) for every uncommented repeatable (levels -1 or 2+) not excluded."""
    found = []
    for m in TOP.finditer(text):
        end = block_end(text, m.end())
        body = text[m.start():end]
        if not re.search(r"^\tlevels = (-1|[2-9]|\d\d+)\b", body, re.M) or m.group(1) in EXCLUDED:
            continue
        area = re.search(r"^\tarea = (\w+)", body, re.M).group(1)
        found.append((m.group(1), area, m.start(), end))
    return found


def modifiers(tech, ops):
    """One flag-gated modifier per operation, applied in order."""
    return "".join(f"\t\tmodifier = {{\t{STICKY_MARK}\n"
                   f"\t\t\t{op}\n"
                   f"\t\t\tis_ai = no\n"
                   f"\t\t\thas_country_flag = enigmatic_sticky_{tech}\n"
                   f"\t\t}}\n" for op in ops)


def add_to_block(body, name, text):
    """Insert text before the closing brace of the tech's one top-level <name> block."""
    opens = [m for m in re.finditer(r"^\t" + name + r" = \{", body, re.M)]
    if len(opens) != 1:
        raise SystemExit(f"expected one {name} block, found {len(opens)}:\n{body[:200]}")
    end = block_end(body, opens[0].end())
    if "\n" not in body[opens[0].start():end]:  # one-line block: spread it over lines first
        inner = body[opens[0].end():end - 1].strip()
        spread = f"\t{name} = {{\n" + (f"\t\t{inner}\n" if inner else "") + "\t}"
        body = body[:opens[0].start()] + spread + body[end:]
        end = opens[0].start() + len(spread)
    close = body.rindex("\n", 0, end - 1) + 1  # start of the line holding the closing brace
    if body[close:end] != "\t}":
        raise SystemExit(f"{name} block does not close on its own line:\n{body[:200]}")
    return body[:close] + text + body[close:]


def edit(text):
    """Return (edited text, [(tech, area)])."""
    text = strip_old(text)
    techs = repeatables(text)
    for tech, area, start, end in reversed(techs):
        body = text[start:end]
        body = add_to_block(body, "ai_weight", modifiers(tech, AI))
        body = add_to_block(body, "weight_modifier", modifiers(tech, DRAW))
        text = text[:start] + body + text[end:]
    return text, [(t, a) for t, a, _, _ in techs]


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def update_effect(name, own, all_techs, header):
    """Scripted effect: flag the repeatable just researched, clear the rest of its area."""
    lines = [header, f"{name} = {{"]
    for i, (tech, area) in enumerate(own):
        lines.append(f"\t{'if' if i == 0 else 'else_if'} = {{")
        lines.append(f"\t\tlimit = {{ last_increased_tech = {tech} }}")
        for other, other_area in all_techs:
            if other_area == area and other != tech:
                lines.append(f"\t\tremove_country_flag = enigmatic_sticky_{other}")
        lines.append(f"\t\tset_country_flag = enigmatic_sticky_{tech}")
        lines.append("\t}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def main():
    vanilla, mod = sys.argv[1], sys.argv[2]
    giga = sys.argv[3] if len(sys.argv) > 3 else None
    own = []
    for name in VANILLA_FILES:
        text, techs = edit(read(os.path.join(vanilla, "common/technology", name)))
        write(os.path.join(mod, "common/technology", name), text)
        own += techs
    for name in MOD_FILES:
        path = os.path.join(mod, "common/technology", name)
        text, techs = edit(read(path))
        write(path, text)
        own += techs
    giga_own = []
    if giga:
        for name in GIGA_FILES:
            path = os.path.join(giga, "common/technology", name)
            text, techs = edit(read(path))
            write(path, text)
            giga_own += techs
        if dict(giga_own) != GIGA_TECHS:
            raise SystemExit(f"Giga's repeatables changed: {giga_own}; update GIGA_TECHS")
    all_techs = own + list(GIGA_TECHS.items())

    header = ("# Generated by tools/make_sticky_repeatables.py; do not edit by hand.\n"
              "# Called by enigmatic.15 (on_tech_increased, human countries). The repeatable just\n"
              "# researched becomes its area's sticky one (flag enigmatic_sticky_<tech>, read by\n"
              "# the tech's weight_modifier and ai_weight); the area's other flags are cleared,\n"
              "# Giga's included.\n")
    write(os.path.join(mod, "common/scripted_effects/enigmatic_sticky_repeatable_effects.txt"),
          update_effect("enigmatic_sticky_repeatable_update", own, all_techs, header))
    if giga:
        write_giga_side(giga, giga_own, all_techs)
    for tech, area in all_techs:
        print(area, tech)


def write_giga_side(giga, giga_own, all_techs):
    header = ("# Generated by enigmatic_stellaris/tools/make_sticky_repeatables.py; do not edit.\n"
              "# Giga's half of Enigmatic Engineering's sticky repeatables: the Giga repeatable\n"
              "# just researched becomes its area's sticky one, clearing Enigmatic's and vanilla's\n"
              "# flags of that area too (flags are plain names, so Enigmatic need not be loaded).\n")
    write(os.path.join(giga, "common/scripted_effects/giga_enigmatic_sticky_repeatable_effects.txt"),
          update_effect("giga_enigmatic_sticky_repeatable_update", giga_own, all_techs, header))
    write(os.path.join(giga, "events/giga_enigmatic_sticky_events.txt"),
          "# Generated by enigmatic_stellaris/tools/make_sticky_repeatables.py; do not edit.\n"
          "namespace = giga_enigmatic_sticky\n\n"
          "# on_tech_increased: a human country's last researched Giga repeatable becomes sticky.\n"
          "# This = country\n"
          "country_event = {\n"
          "\tid = giga_enigmatic_sticky.1\n"
          "\thide_window = yes\n"
          "\tis_triggered_only = yes\n\n"
          "\ttrigger = { is_ai = no }\n\n"
          "\timmediate = { giga_enigmatic_sticky_repeatable_update = yes }\n"
          "}\n")
    write(os.path.join(giga, "common/on_actions/giga_enigmatic_sticky_on_actions.txt"),
          "# Generated by enigmatic_stellaris/tools/make_sticky_repeatables.py; do not edit.\n"
          "# This = country\n"
          "on_tech_increased = {\n"
          "\tevents = {\n"
          "\t\tgiga_enigmatic_sticky.1\t# sticky Giga repeatable (human players)\n"
          "\t}\n"
          "}\n")


main()
