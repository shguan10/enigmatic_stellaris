#!/usr/bin/env python3
"""Watch how one side's ships move against the others: positions, facing and main target, per day.

    tools/battle_lab/kite/probe.py <scenario.json> --side NAME --range R [--at D,D,...] [--out DIR]
    tools/battle_lab/kite/probe.py --analyse DIR --side NAME --range R

Runs the scenario like tools/battle_lab.py (same generated mod) once per sample day, each time in a
new game, and dumps the gamestate on that day (only one dump per game comes out; see run()). Each
game is a new galaxy, so days are separate samples, not one battle followed. Then for every
ship of side NAME, the nearest live enemy ship, its distance, whether the ship's main target is
that nearest ship, and whether the ship faces it (forward vector against the direction to it).
R is the range the behaviour should use (the longest weapon's, for `preferred_attack_range = max`).

Per day it prints, over the side's ships: the mean distance to the nearest enemy and to the main
target, the share whose main target is the nearest enemy, and for ships with an enemy within R
the share facing away from it (fleeing), for ships with none within R the share facing it
(closing in). Ships move the way they face, so facing is the direction of travel.
"""
import argparse
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)))
import battle_lab as bl  # noqa: E402

DUMPDIR = os.path.dirname(bl.DUMP)


def run(args):
    scn = json.load(open(args.scenario))
    base = os.path.dirname(os.path.abspath(args.scenario))
    out = os.path.abspath(args.out or os.path.splitext(args.scenario)[0] + '.probe')
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    mod = os.path.join(out, 'mod')
    files, instances = bl.build(scn, base)
    for rel, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(mod, rel)), exist_ok=True)
        open(os.path.join(mod, rel), 'w').write(text)
    json.dump(instances, open(os.path.join(out, 'instances.json'), 'w'))
    for f in glob.glob(os.path.join(DUMPDIR, 'dump_probe*.sav.txt')):
        os.remove(f)
    # One game per sample day: debug_dumpgamestate writes in the background, and of several dumps
    # asked for in one command sequence only the last comes out (tried 1 and 5 days apart).
    for day in args.at:
        cmds = ['event battle_lab.1', 'fast_forward %d' % day, 'debug_dumpgamestate probe%03d' % day,
                'fast_forward 5']    # the dump finishes writing after later commands: give it time
        env = dict(os.environ, STELLARIS_EXTRA_MODS=mod)
        r = subprocess.run([os.path.join(bl.HERE, 'ingame.sh'), '--new', '--timeout', str(300 + day * 3)]
                           + cmds, env=env, capture_output=True, text=True)
        open(os.path.join(out, 'harness%03d.txt' % day), 'w').write(r.stdout + r.stderr)
        f = os.path.join(DUMPDIR, 'dump_probe%03d.sav.txt' % day)
        if r.returncode != 0 or not os.path.exists(f):
            sys.exit('probe: the game run for day %d failed (log in %s/harness%03d.txt)' % (day, out, day))
        shutil.move(f, os.path.join(out, os.path.basename(f)))
        print('probe: day %d dumped' % day, flush=True)
    return out


def ships_of(t):
    i = t.index('\nships=\n{')
    sec = t[i:t.index('\n}\n', i)]
    parts = re.split(r'\n\t(\d+)=', sec)
    out = {}
    for sid, b in zip(parts[1::2], parts[2::2]):
        c = re.search(r'\n\t\tcoordinate=\n\t\t\{\n\t\t\tx=([-\d.]+)\n\t\t\ty=([-\d.]+)', b)
        fx = re.search(r'\n\t\tforward_x=([-\d.]+)\n\t\tforward_y=([-\d.]+)', b)
        if not (c and fx):
            continue
        tm = re.search(r'\n\t\ttargeting_module=\n\t\t\{(.*?)\n\t\t\}', b, re.S)
        tid = re.search(r'\bid=(\d+)', tm.group(1)) if tm else None
        out[sid] = {'x': float(c.group(1)), 'y': float(c.group(2)),
                    'fx': float(fx.group(1)), 'fy': float(fx.group(2)),
                    'target': tid.group(1) if tid else None,
                    'action': (re.search(r'\n\t\tcombat_action=(\d+)', b) or [None, None])[1]}
    return out


def fleet_ships(t):
    out = {}
    for i, b in bl.blocks(t, 'fleet').items():
        m = re.search(r'\n\t\tname=\n\t\t\{\n\t\t\tkey="(bl\d+_\w+_f\d+)"', b)
        s = re.search(r'\n\t\tships=\n\t\t\{\n\t\t\t([\d ]*)', b)
        if m:
            out[m.group(1)] = s.group(1).split() if s else []
    return out


def analyse(out, side, R):
    instances = json.load(open(os.path.join(out, 'instances.json')))
    rows = []
    for f in sorted(glob.glob(os.path.join(out, 'dump_probe*.sav.txt'))):
        day = int(re.search(r'probe(\d+)', f).group(1))
        t = open(f, encoding='utf-8', errors='replace').read()
        ships, fleets = ships_of(t), fleet_ships(t)
        acc = {'n': 0, 'near': 0.0, 'tgt': 0.0, 'is_near': 0, 'inR': 0, 'flee': 0, 'outR': 0, 'close': 0,
               'tgt_n': 0}
        for inst in instances:
            mine, theirs = [], []
            for s in inst['sides']:
                ids = [sid for fk in s['fleets'] for sid in fleets.get(fk, []) if sid in ships]
                (mine if s['name'] == side else theirs).extend(ids)
            for sid in mine:
                me = ships[sid]
                if not theirs:
                    continue
                d = {e: math.hypot(ships[e]['x'] - me['x'], ships[e]['y'] - me['y']) for e in theirs}
                near = min(d, key=d.get)
                acc['n'] += 1
                acc['near'] += d[near]
                if me['target'] in d:
                    acc['tgt'] += d[me['target']]
                    acc['tgt_n'] += 1
                acc['is_near'] += me['target'] == near
                dx, dy = ships[near]['x'] - me['x'], ships[near]['y'] - me['y']
                facing = (me['fx'] * dx + me['fy'] * dy) / (d[near] or 1)
                if d[near] < R:
                    acc['inR'] += 1
                    acc['flee'] += facing < -0.5
                else:
                    acc['outR'] += 1
                    acc['close'] += facing > 0.5
        n = acc['n'] or 1
        rows.append((day, acc['n'], acc['near'] / n, acc['tgt'] / (acc['tgt_n'] or 1),
                     acc['is_near'] / n, acc['inR'], acc['flee'] / (acc['inR'] or 1),
                     acc['outR'], acc['close'] / (acc['outR'] or 1)))
    print('day ships  nearest  target  tgt=nearest | in R: n  fleeing | out of R: n  closing')
    for r in rows:
        print('%3d %5d %8.1f %7.1f %11.0f%% | %8d %7.0f%% | %12d %7.0f%%' % (
            r[0], r[1], r[2], r[3], 100 * r[4], r[5], 100 * r[6], r[7], 100 * r[8]))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('scenario', nargs='?')
    ap.add_argument('--analyse', metavar='DIR', help='only read the dumps of an earlier run')
    ap.add_argument('--side', required=True)
    ap.add_argument('--range', type=float, required=True)
    ap.add_argument('--at', type=lambda v: [int(x) for x in v.split(',')], default=[3, 6, 9, 12, 15, 20, 30],
                    help='sample days, comma-separated (default 3,6,9,12,15,20,30); one game each')
    ap.add_argument('--out')
    a = ap.parse_args()
    out = a.analyse or run(a)
    analyse(out, a.side, a.range)


if __name__ == '__main__':
    main()
