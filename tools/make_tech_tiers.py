"""Regenerate the technology-tier display.

Usage: python3 tools/make_tech_tiers.py <Stellaris install dir> <mod dir>

Writes three files:
- localisation/english/replace/enigmatic_tech_tiers_l_english.yml: every technology's English
  name prefixed with its tier ("T3 Wormhole Stabilization"), and the Researched Technologies
  panel's header (RESARCHED_TECHNOLOGY, vanilla's spelling) with a second line giving how many
  of the shown area's techs of each tier the player has researched.
- common/scripted_effects/enigmatic_tech_tier_effects.txt: enigmatic_count_tech_tiers, which
  sets those counts as country variables enigmatic_tt_<Area>_<tier> (Area as the English area
  name: enigmatic_tt_Physics_3).
- interface/technology_view.gui: vanilla's file with the header box made wide and tall enough
  for the second line, the edit marked ENIGMATIC.

Why it is done this way (4.0.23 disassembly):
- The tech cards have no element the engine fills with the tier, and the GUI cannot read script
  data, so the tier goes into the name, which every card shows.
- CTechnologyView::UpdateResearched sets the header to PdxLocalize("RESARCHED_TECHNOLOGY",
  AREA = the localised area name) with no scope, so [Root.…] means nothing there. But
  CGameText::Promote looks an event_target: name up among the global saved event targets
  (CGameState::GetSavedEventTarget) when the text has no scope of its own, and $AREA$ is
  substituted before [ ] is evaluated (vanilla relies on that in ['technology:$KEY$', $TECH$]).
  So the header reads [event_target:enigmatic_tech_tier_counter.enigmatic_tt_$AREA$_3], and
  event enigmatic.13 saves the player's country as that target and runs the count.

Techs are read from vanilla's common/technology with the mod's same-named files replacing
vanilla's and its other files added, later definitions winning; names from vanilla's English
localisation, then the mod's. A name that embeds another tech's name ($tech_…$) gets that
name's text inlined, so it carries one tier prefix, not two.

The GUI edit asserts the vanilla text it changes, so a game update that reshapes the header
stops the script instead of producing a silently wrong copy.
"""
import glob
import os
import re
import sys

from pdx_script import get, parse, tokenize

vanilla, mod = sys.argv[1], sys.argv[2]
LOC_OUT = 'localisation/english/replace/enigmatic_tech_tiers_l_english.yml'
EFFECT_OUT = 'common/scripted_effects/enigmatic_tech_tier_effects.txt'
GUI = 'interface/technology_view.gui'
AREAS = {'physics': 'PHYSICS', 'society': 'SOCIETY', 'engineering': 'ENGINEERING'}  # -> loc key
TARGET = 'enigmatic_tech_tier_counter'
HEADER = 'Researched $AREA$ Technologies'


def scripted_variables(root):
    out = {}
    for f in sorted(glob.glob(f'{root}/common/scripted_variables/*.txt')):
        for m in re.finditer(r'^\s*(@\w+)\s*=\s*(\S+)', open(f, encoding='utf-8-sig').read(), re.M):
            out[m.group(1)] = m.group(2)
    return out


def load_techs():
    """tech key -> (area, tier), in load order."""
    files = {os.path.basename(f): f for f in glob.glob(f'{vanilla}/common/technology/*.txt')}
    files.update({os.path.basename(f): f for f in glob.glob(f'{mod}/common/technology/*.txt')})
    global_vars = {**scripted_variables(vanilla), **scripted_variables(mod)}
    techs = {}
    for name in sorted(files):
        text = open(files[name], encoding='utf-8-sig').read()
        local_vars = dict(re.findall(r'^\s*(@\w+)\s*=\s*(\S+)', text, re.M))
        block, _ = parse(tokenize(text))
        for key, _, v in block:
            if not key or not key.startswith('tech_') or not isinstance(v, list):
                continue
            tier = get(v, 'tier')
            tier = local_vars.get(tier, global_vars.get(tier, tier))
            area = get(v, 'area')
            if area not in AREAS or not (tier or '').isdigit():
                sys.exit(f'{key} ({name}): unreadable area {area!r} or tier {tier!r}; update this script')
            techs.pop(key, None)  # a redefinition moves to its new place in load order
            techs[key] = (area, int(tier))
    return techs


def load_loc(root, exclude=None):
    out = {}
    for f in sorted(glob.glob(f'{root}/localisation/english/**/*.yml', recursive=True)):
        if exclude and os.path.abspath(f) == os.path.abspath(exclude):
            continue
        for m in re.finditer(r'^ ([\w.\-]+):\d* "(.*)"\s*$', open(f, encoding='utf-8-sig').read(), re.M):
            out[m.group(1)] = m.group(2)
    return out


techs = load_techs()
loc = {**load_loc(vanilla), **load_loc(mod, exclude=os.path.join(mod, LOC_OUT))}
missing = [k for k in techs if k not in loc]
if missing:
    sys.exit(f'no English name for {missing}; update this script')
area_names = {a: loc[k] for a, k in AREAS.items()}
for a, n in area_names.items():
    if not re.fullmatch(r'\w+', n):
        sys.exit(f'area {a} is named {n!r}, which cannot be part of a variable name; update this script')
if loc.get('RESARCHED_TECHNOLOGY') != HEADER:
    sys.exit(f'vanilla RESARCHED_TECHNOLOGY is now {loc.get("RESARCHED_TECHNOLOGY")!r}; update HEADER')


def plain_name(key, depth=0):
    """key's name with the names of other techs it embeds inlined."""
    if depth > 10:
        sys.exit(f'{key}: name references loop; update this script')
    return re.sub(r'\$(tech_\w+)\$',
                  lambda m: plain_name(m.group(1), depth + 1) if m.group(1) in techs else m.group(0),
                  loc[key])


tiers = sorted({t for _, t in techs.values()})
counts = '   '.join(f'§HT{t}§! [event_target:{TARGET}.enigmatic_tt_$AREA$_{t}]' for t in tiers)
lines = ['l_english:',
         ' # Generated by tools/make_tech_tiers.py; rerun it instead of editing.',
         f' RESARCHED_TECHNOLOGY:0 "{HEADER}\\n{counts}"']
lines += [f' {k}:0 "§HT{tier}§! {plain_name(k)}"' for k, (_, tier) in sorted(techs.items())]
os.makedirs(os.path.dirname(os.path.join(mod, LOC_OUT)), exist_ok=True)
with open(os.path.join(mod, LOC_OUT), 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('\n'.join(lines) + '\n')

out = ['# Generated by tools/make_tech_tiers.py; rerun it instead of editing.',
       '# Sets enigmatic_tt_<Area>_<tier> on the country to its number of researched techs of',
       '# that area and tier, read by RESARCHED_TECHNOLOGY (the Researched Technologies header).',
       '# This = country',
       'enigmatic_count_tech_tiers = {']
for a in AREAS:
    for t in tiers:
        out.append(f'\tset_variable = {{ which = enigmatic_tt_{area_names[a]}_{t} value = 0 }}')
for k, (a, t) in sorted(techs.items(), key=lambda kv: (list(AREAS).index(kv[1][0]), kv[1][1], kv[0])):
    out += [f'\tif = {{',
            f'\t\tlimit = {{ has_technology = {k} }}',
            f'\t\tchange_variable = {{ which = enigmatic_tt_{area_names[a]}_{t} value = 1 }}',
            f'\t}}']
out.append('}')
with open(os.path.join(mod, EFFECT_OUT), 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(out) + '\n')

with open(os.path.join(vanilla, GUI), encoding='utf-8-sig', newline='') as f:
    gui = f.read()
nl = '\r\n' if '\r\n' in gui else '\n'
old = nl.join(['\t\t\tinstantTextBoxType={',
               '\t\t\t\tname = "header"',
               '\t\t\t\tfont = "malgun_goth_24"',
               '\t\t\t\ttext = ""',
               '\t\t\t\tposition = { x = 20 y = 6 }',
               '\t\t\t\tmaxWidth = 300',
               '\t\t\t\tmaxHeight = 20'])
researched = gui.index('name = "researched_window"')
if gui.count(old, researched) != 1 or gui.index(old, researched) > gui.index('name = "list"', researched):
    sys.exit('researched_window header not found as expected; update this script')
new = old.replace('maxWidth = 300', 'maxWidth = 420\t# ENIGMATIC: second line, tier counts') \
         .replace('maxHeight = 20', 'maxHeight = 50\t# ENIGMATIC')
gui = gui[:researched] + gui[researched:].replace(old, new, 1)
with open(os.path.join(mod, GUI), 'w', encoding='utf-8', newline='') as f:
    f.write(gui)

print(f'{len(techs)} techs, tiers {tiers}')
