"""Regenerate the technology-tier display.

Usage: python3 tools/make_tech_tiers.py <Stellaris install dir> <mod dir>

Writes two files:
- localisation/english/replace/enigmatic_tech_tiers_l_english.yml: every technology name
  prefixed with its tier ("T3 Wormhole Stabilization"), and the name and description of the
  Research Record modifier (enigmatic_tech_tiers), whose description lists the player's
  researched techs per area and tier. The engine matches "/replace/" anywhere in a localisation
  path, and keys there override every other definition.
- common/scripted_effects/enigmatic_tech_tier_effects.txt: enigmatic_count_tech_tiers, which
  sets those counts as country variables enigmatic_tt_<area>_<tier> and enigmatic_tt_total_<tier>.

Why the name (4.0.23 disassembly): the tech cards have no element the engine fills with the
tier, and GUI text cannot show script data at all. Every instantTextBox, static text or set by
code, is localised through the GUI's callback PdxLocalize(CString) -> PdxLocalizeAndReplace,
which substitutes $KEY$ and nothing else; [Scope.variable] is evaluated only where code calls
CGameText::ProcessWithScope/ProcessWithoutScope, which the technology view never does. So
counts of researched techs per tier cannot be drawn in the Researched Technologies panel.

Where they can be: the Government screen's modifier tooltip (CGovernmentViewModifiersEntry::
GetToolTip) shows CGraphicalModifier::GetDesc(), which localises "<modifier>_desc" and runs it
through CGameText::ProcessWithoutScope. With no scope, CGameText::Promote still finds an
event_target: among the global saved event targets (CGameState::GetSavedEventTarget), so the
description reads [event_target:enigmatic_tech_tier_counter.enigmatic_tt_physics_3]; event
enigmatic.13 saves the player's country as that target, recounts and adds the modifier.

The keys a tech's name is shown from (CTechnology::GetName) are its own key or the name of its
technology_swap that applies to the player, then that with "_<localization_postfix>" of the
player's authority appended when such a key exists (Alpha Hub is
tech_autocurating_vault_machine_intelligence). All of them get the tech's tier.

Techs are read from vanilla's common/technology with the mod's same-named files replacing
vanilla's and its other files added, later definitions winning; names from vanilla's English
localisation, then the mod's. A name that embeds another prefixed name ($tech_…$) gets that
name's text inlined, so it carries one tier prefix, not two.
"""
import glob
import os
import re
import sys

from pdx_script import get, parse, tokenize

vanilla, mod = sys.argv[1], sys.argv[2]
LOC_OUT = 'localisation/english/replace/enigmatic_tech_tiers_l_english.yml'
EFFECT_OUT = 'common/scripted_effects/enigmatic_tech_tier_effects.txt'
TARGET = 'enigmatic_tech_tier_counter'
AREAS = ('physics', 'society', 'engineering')


def scripted_variables(root):
    out = {}
    for f in sorted(glob.glob(f'{root}/common/scripted_variables/*.txt')):
        for m in re.finditer(r'^\s*(@\w+)\s*=\s*(\S+)', open(f, encoding='utf-8-sig').read(), re.M):
            out[m.group(1)] = m.group(2)
    return out


def load_techs():
    """tech key -> (area, tier), in load order; and tech key -> its technology_swap names."""
    files = {os.path.basename(f): f for f in glob.glob(f'{vanilla}/common/technology/*.txt')}
    files.update({os.path.basename(f): f for f in glob.glob(f'{mod}/common/technology/*.txt')})
    global_vars = {**scripted_variables(vanilla), **scripted_variables(mod)}
    techs, swaps = {}, {}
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
            swaps[key] = [get(sw, 'name') for k, _, sw in v if k == 'technology_swap' and isinstance(sw, list)]
    return techs, swaps


def postfixes(root):
    """Authorities' localization_postfix values (hive_mind, machine_intelligence, corporate)."""
    return {m for f in glob.glob(f'{root}/common/governments/authorities/*.txt')
            for m in re.findall(r'^\s*localization_postfix\s*=\s*(\w+)', open(f, encoding='utf-8-sig').read(), re.M)}


def load_loc(root, exclude=None):
    out = {}
    for f in sorted(glob.glob(f'{root}/localisation/english/**/*.yml', recursive=True)):
        if exclude and os.path.abspath(f) == os.path.abspath(exclude):
            continue
        for m in re.finditer(r'^ ([\w.\-]+):\d* "(.*)"\s*$', open(f, encoding='utf-8-sig').read(), re.M):
            out[m.group(1)] = m.group(2)
    return out


techs, swaps = load_techs()
loc = {**load_loc(vanilla), **load_loc(mod, exclude=os.path.join(mod, LOC_OUT))}
missing = [k for k in techs if k not in loc]
if missing:
    sys.exit(f'no English name for {missing}; update this script')
# Every key a tech's name can be shown from (see above); a tech's own key keeps its own tier.
POSTFIXES = sorted(postfixes(vanilla) | postfixes(mod))
named = {k: t for k, (_, t) in techs.items()}
for k, (_, t) in techs.items():
    for base in [k] + [n for n in swaps[k] if n]:
        for key in [base] + [f'{base}_{p}' for p in POSTFIXES]:
            if key in loc:
                named.setdefault(key, t)


def plain_name(key, depth=0):
    """key's name with the other tech names it embeds inlined."""
    if depth > 10:
        sys.exit(f'{key}: name references loop; update this script')
    return re.sub(r'\$(\w+)\$',
                  lambda m: plain_name(m.group(1), depth + 1) if m.group(1) in named else m.group(0),
                  loc[key])


tiers = sorted({t for _, t in techs.values()})


def row(label, var):
    return f'§H{label}§!\\n' + '   '.join(f'T{t} §Y[event_target:{TARGET}.enigmatic_tt_{var}_{t}]§!' for t in tiers)


rows = [row(f'${a.upper()}$', a) for a in AREAS] + [row('Total', 'total')]
lines = ['l_english:', ' # Generated by tools/make_tech_tiers.py; rerun it instead of editing.',
         ' enigmatic_tech_tiers:0 "Research Record"',
         ' enigmatic_tech_tiers_desc:0 "Technologies researched, by tier. Updated whenever a research '
         'finishes.\\n\\n' + '\\n\\n'.join(rows) + '"']
lines += [f' {k}:0 "§HT{tier}§! {plain_name(k)}"' for k, tier in sorted(named.items())]
os.makedirs(os.path.dirname(os.path.join(mod, LOC_OUT)), exist_ok=True)
with open(os.path.join(mod, LOC_OUT), 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('\n'.join(lines) + '\n')

out = ['# Generated by tools/make_tech_tiers.py; rerun it instead of editing.',
       '# Sets enigmatic_tt_<area>_<tier> and enigmatic_tt_total_<tier> on the country to its number of',
       '# researched techs of that area and tier, read by the Research Record modifier\'s description.',
       '# This = country',
       'enigmatic_count_tech_tiers = {']
for var in list(AREAS) + ['total']:
    for t in tiers:
        out.append(f'\tset_variable = {{ which = enigmatic_tt_{var}_{t} value = 0 }}')
for k, (a, t) in sorted(techs.items(), key=lambda kv: (AREAS.index(kv[1][0]), kv[1][1], kv[0])):
    out += ['\tif = {',
            f'\t\tlimit = {{ has_technology = {k} }}',
            f'\t\tchange_variable = {{ which = enigmatic_tt_{a}_{t} value = 1 }}',
            f'\t\tchange_variable = {{ which = enigmatic_tt_total_{t} value = 1 }}',
            '\t}']
out.append('}')
with open(os.path.join(mod, EFFECT_OUT), 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(out) + '\n')

print(f'{len(techs)} techs, {len(named)} names, tiers {tiers}')
