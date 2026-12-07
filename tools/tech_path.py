# /// script
# requires-python = ">=3.9"
# dependencies = ["pulp"]
# ///
"""Find the cheapest set of technologies that reaches some target techs.

Usage: uv run tools/tech_path.py <Stellaris install dir> <tech key>... [options]
   or: python3 tools/tech_path.py ...   (with PuLP installed)

Reads vanilla common/technology/*.txt and solves an exact integer program: choose techs so that
every target is researched, every chosen tech has its prerequisites (OR blocks included), and
every chosen tech of tier N >= 2 has 6 chosen techs of tier N-1 (previously_unlocked in
common/technology/tier/00_tier.txt). Minimise the total base research cost. Prints the result
by area and tier, in an order you can research it, and lists the weight-0 conditions of every
chosen tech, because those act as hidden prerequisites.

Assumptions: a regular (not gestalt) empire without bio-ships and with the normal starting techs;
the random card draw is ignored, so any tech that can be offered is assumed to be pickable.
Fillers come only from the core tech files (CORE below) and are never rare, dangerous,
repeatable or limited by a `potential` a regular empire can fail; a target may be anything.

Options:
  --global              count the tier gate across all areas instead of per area
  --exclude=a,b         never pick these techs (e.g. a civic-only tech the empire lacks)
  --needs=tech:prereq   treat prereq as an extra prerequisite of tech (repeatable). Use it for a
                        weight-0 gate the listing below reports, such as
                        tech_global_production_strategy:tech_luxuries_1, which is applied by
                        default.

The mod is not read: the result is for vanilla techs.
"""
import collections
import glob
import os
import re
import sys

import pulp

CORE = {'00_eng_tech.txt', '00_eng_weapon_tech.txt', '00_phys_tech.txt', '00_phys_weapon_tech.txt',
        '00_soc_tech.txt', '00_soc_weapon_tech.txt', '00_megastructures.txt',
        '00_strategic_resources_tech.txt'}
# Starting techs that have a `potential` but which a regular non-bio-ship empire still starts with.
START_WITH_POTENTIAL = {'tech_corvettes', 'tech_missiles_1'}
# Weight-0 gates that act as prerequisites for a consumer-goods empire.
DEFAULT_NEEDS = ['tech_global_production_strategy:tech_luxuries_1']
# `potential` blocks a regular empire without bio-ships always passes.
REGULAR_POTENTIALS = [
    [('country_uses_bio_ships', '=', 'no')],
    [('NOT', '=', [('has_ethic', '=', 'ethic_gestalt_consciousness')])],
    [('is_gestalt', '=', 'no')],
]
TIER_GATE = 6
AREAS = ('physics', 'society', 'engineering')

TOKEN = re.compile(r'"[^"]*"|[{}=]|[<>]=?|[^\s{}=<>"]+')


def tokenize(text):
    text = re.sub(r'#[^\n]*', '', text)
    return [t.strip('"') if t.startswith('"') else t for t in TOKEN.findall(text)]


def parse(tokens, i=0):
    """Parse Paradox script into a list of (key, op, value); value is a str or a nested list."""
    out = []
    while i < len(tokens):
        t = tokens[i]
        if t == '}':
            return out, i + 1
        if t == '{':
            v, i = parse(tokens, i + 1)
            out.append((None, None, v))
        elif i + 1 < len(tokens) and tokens[i + 1] in ('=', '<', '>', '<=', '>='):
            op = tokens[i + 1]
            if tokens[i + 2] == '{':
                v, i = parse(tokens, i + 3)
            else:
                v, i = tokens[i + 2], i + 3
            out.append((t, op, v))
        else:
            out.append((t, None, None))
            i += 1
    return out, i


def get(block, key, default=None):
    for k, _, v in block:
        if k == key:
            return v
    return default


def fmt(block):
    if not isinstance(block, list):
        return str(block)
    return '{' + ' '.join(f"{k}{op or ''}{fmt(v) if v is not None else ''}" if k else fmt(v)
                          for k, op, v in block) + '}'


def load_techs(game):
    files = glob.glob(f'{game}/common/scripted_variables/*.txt') + glob.glob(f'{game}/common/technology/*.txt')
    variables = {}
    for f in files:
        for m in re.finditer(r'^\s*(@\w+)\s*=\s*(\S+)', open(f, encoding='utf-8-sig').read(), re.M):
            variables.setdefault(m.group(1), m.group(2))

    techs = {}
    for f in sorted(glob.glob(f'{game}/common/technology/*.txt')):
        block, _ = parse(tokenize(open(f, encoding='utf-8-sig').read()))
        for key, _, v in block:
            if not key or not key.startswith('tech_') or not isinstance(v, list):
                continue
            num = {}
            for field in ('cost', 'weight', 'tier'):
                raw = get(v, field, '0')
                raw = variables.get(raw, raw) if isinstance(raw, str) else '0'
                try:
                    num[field] = float(raw)
                except ValueError:
                    num[field] = None
            prereqs = []
            for k, op, p in get(v, 'prerequisites') or []:
                if op is None:
                    prereqs.append(k)
                elif k == 'OR':
                    prereqs.append([x for x, _, _ in p])
            wm = get(v, 'weight_modifier') or []
            gates = [fmt([e for e in m if e[0] != 'factor']) for k, _, m in wm
                     if k == 'modifier' and isinstance(m, list) and get(m, 'factor') == '0']
            if get(wm, 'factor') == '0':
                gates.insert(0, 'never offered (weight factor 0)')
            potential = get(v, 'potential')
            techs[key] = dict(
                file=os.path.basename(f), area=get(v, 'area'), cost=num['cost'], weight=num['weight'],
                tier=int(num['tier']) if num['tier'] is not None else None, prereqs=prereqs,
                rare=get(v, 'is_rare') == 'yes', dangerous=get(v, 'is_dangerous') == 'yes',
                start=get(v, 'start_tech') == 'yes', repeatable=get(v, 'levels') is not None,
                potential=potential, potential_ok=potential is None or potential in REGULAR_POTENTIALS,
                gates=gates)
    return techs


def load_names(game):
    names = {}
    for f in glob.glob(f'{game}/localisation/english/*.yml'):
        for m in re.finditer(r'^ (tech_\w+):\d* "(.*)"', open(f, encoding='utf-8-sig').read(), re.M):
            names.setdefault(m.group(1), m.group(2))
    return names


def main(argv):
    flags = [a for a in argv if a.startswith('--')]
    args = [a for a in argv if not a.startswith('--')]
    if len(args) < 2:
        sys.exit(__doc__)
    game, targets = args[0], args[1:]
    per_area = '--global' not in flags
    exclude = {x for f in flags if f.startswith('--exclude=') for x in f[10:].split(',') if x}
    needs = DEFAULT_NEEDS + [f[8:] for f in flags if f.startswith('--needs=')]

    techs = load_techs(game)
    names = load_names(game)
    unknown = [k for k in targets if k not in techs]
    if unknown:
        sys.exit(f'unknown tech keys: {unknown}')
    for n in needs:
        tech, prereq = n.split(':')
        if tech in techs:
            techs[tech]['prereqs'].append(prereq)

    start = {k for k, v in techs.items() if v['start'] and v['tier'] == 0
             and (v['potential'] is None or k in START_WITH_POTENTIAL)}

    def eligible(k, v):
        if k in targets:
            return True
        return (v['file'] in CORE and not v['rare'] and not v['dangerous'] and not v['repeatable']
                and v['cost'] and v['tier'] is not None and v['area'] and v['potential_ok']
                and (v['weight'] or 0) > 0 and k not in exclude)

    pool = {k: v for k, v in techs.items() if k not in start and eligible(k, v)}

    prob = pulp.LpProblem('tech_path', pulp.LpMinimize)
    x = {k: pulp.LpVariable(k, cat='Binary') for k in pool}
    prob += pulp.lpSum(pool[k]['cost'] * x[k] for k in pool)
    for k in targets:
        prob += x[k] == 1

    def have(p):
        return 1 if p in start else (x[p] if p in x else 0)

    def same_gate(a, b):
        return pool[b]['tier'] == pool[a]['tier'] - 1 and (not per_area or pool[b]['area'] == pool[a]['area'])

    for k, v in pool.items():
        for item in v['prereqs']:
            prob += x[k] <= (pulp.lpSum(have(p) for p in item) if isinstance(item, list) else have(item))
        if v['tier'] >= 2:
            prob += TIER_GATE * x[k] <= pulp.lpSum(x[s] for s in pool if same_gate(k, s))

    prob.solve(pulp.PULP_CBC_CMD(msg=False))
    if pulp.LpStatus[prob.status] != 'Optimal':
        sys.exit(f'no solution: {pulp.LpStatus[prob.status]}')
    chosen = [k for k in pool if x[k].value() > 0.5]

    # A research order: cheapest-first among techs whose prerequisites and tier gate are met.
    order, done, pending = [], set(start), sorted(chosen, key=lambda k: (pool[k]['tier'], pool[k]['cost'], k))
    while pending:
        for k in pending:
            ok = all(any(p in done for p in it) if isinstance(it, list) else it in done
                     for it in pool[k]['prereqs'])
            gate = pool[k]['tier'] < 2 or sum(1 for d in done if d in pool and same_gate(k, d)) >= TIER_GATE
            if ok and gate:
                order.append(k)
                done.add(k)
                pending.remove(k)
                break
        else:
            sys.exit(f'no valid research order for {pending}')

    def label(k):
        return f"{names.get(k, k)} ({k})"

    totals = collections.Counter()
    print(f"tier gate counted {'per area' if per_area else 'across all areas'}; * = target")
    for area in AREAS:
        rows = [k for k in order if pool[k]['area'] == area]
        if not rows:
            continue
        print(f'\n== {area}')
        for k in rows:
            v = pool[k]
            totals[area] += v['cost']
            pr = ', '.join('/'.join(p) if isinstance(p, list) else p for p in v['prereqs'])
            print(f"  T{v['tier']} {int(v['cost']):>6} {'*' if k in targets else ' '} {label(k)}"
                  + (f'  <- {pr}' if pr else ''))
        print(f'  total {int(totals[area])}')
    print(f'\ngrand total {int(sum(totals.values()))}')

    gated = [k for k in order if pool[k]['gates']]
    if gated:
        print('\nNever offered while any of these holds (weight factor 0):')
        for k in gated:
            print(f'  {label(k)}')
            for g in pool[k]['gates']:
                print(f'    {g}')


if __name__ == '__main__':
    main(sys.argv[1:])
