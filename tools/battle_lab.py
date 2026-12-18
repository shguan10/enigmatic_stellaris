#!/usr/bin/env python3
"""Fight ship designs against each other in a fresh game, with this mod loaded, and report who won.

    tools/battle_lab.py <scenario.json> [--out DIR] [--keep]
    tools/battle_lab.py <scenario.json> --record [BATTLE...] [--play SIDE] [--zoom N] [--speed S] [--no-gui]

One game is started (tools/ingame.sh --new), every battle of the scenario is set up in a system of
its own on day one, time passes, and the gamestate dump is read. Each battle side is a country of
its own, so each side's bonuses are exactly what the scenario gives it: a `battle_lab` country has
no AI (nothing retreats or regroups its fleets), no techs, no difficulty bonuses, and is hostile to
the other sides of its battle only. The test content (country types, one static modifier per side,
the designs, the setup event) is a separate mod generated into DIR/mod and loaded after this one,
so none of it is ever part of the mod itself.

Scenario (JSON; paths relative to the scenario file):

{
  "days": 120,                 # how long to let the battles run
  "interval": 10,              # log every side's ship count this often (0 = only start and end)
  "designs": ["designs.txt"],  # files of ship_design = { ... }; copied to common/global_ship_designs
  "battles": [{
    "name": "t2-vs-t1",
    "repeat": 3,               # this many copies, each in its own system and with its own countries
    "system": {                # all optional; with none, any empty system
      "star_class": ["sc_pulsar"],   # one of these classes
      "nebula": true,                # inside a nebula (false: outside)
      "min_planets": 4,
      "trigger": "..."               # raw trigger, system scope
    },
    "sides": [{
      "name": "A",
      "retreat": true,         # ship_disengagement as a normal empire has it; false = fight to the death
      "modifiers": {"ship_weapon_damage": 0.1},   # one static modifier with these keys
      "techs": {"tech_repeatable_weapon_type_kinetic_damage": 3},   # give_technology this many times
      "graphical_culture": "mammalian_01",
      "fleets": [{"design": "KITE_TEST_CORVETTE", "count": 20,
                  "distance": 150, "angle": 0,           # from the star; angle in degrees
                  "stance": "aggressive",
                  "admiral": {"skill": 5, "traits": ["leader_trait_aggressive"]}}]
    }, {"name": "B", ...}]
  }]
}

--record films battles instead (see record()): one copy of each, in real time, into DIR/<battle>.mp4.

Output: a table per battle copy, every side's ships at start / left / lost, hull left, whether a
fleet is MIA (emergency FTL) or still in combat, and the ship-count timeline; also DIR/results.json.
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DUMP = os.path.join(os.environ.get('STELLARIS_HARNESS_DIR') or os.path.expanduser(
    '~/.local/share/Paradox Interactive/Stellaris-harness'), 'save games', 'dump_harness.sav.txt')

COUNTRY_TYPE = '''{name} = {{
	government = no
	observable = no
	uses_origins = no
	playable = no
	needs_survey = no
	ship_disengagement = {disengage}
	has_complete_sensor = yes	# also keeps set_location on day one from crashing (no sensor table yet)
	ai = {{ enabled = no }}
	faction = {{ hostile = no needs_border_access = no generate_borders = no needs_colony = no auto_delete = no }}
	modules = {{
		exclusive_diplomacy_module = {{}}
		standard_technology_module = {{}}
		standard_leader_module = {{}}
		standard_event_module = {{}}
	}}
}}
'''


def ident(s):
    return re.sub(r'\W', '_', s)


def system_limit(spec):
    parts = ['NOT = { has_star_flag = battle_lab_used }', 'NOT = { exists = starbase }',
             'NOT = { any_fleet_in_system = { always = yes } }',
             'NOT = { any_system_planet = { exists = owner } }']
    classes = spec.get('star_class')
    if classes:
        if isinstance(classes, str):
            classes = [classes]
        parts.append('OR = { %s }' % ' '.join('is_star_class = %s' % c for c in classes))
    if 'nebula' in spec:
        parts.append('is_inside_nebula = %s' % ('yes' if spec['nebula'] else 'no'))
    if spec.get('min_planets'):
        parts.append('count_system_planet = { count >= %d }' % spec['min_planets'])
    if spec.get('trigger'):
        parts.append(spec['trigger'])
    return ' '.join(parts)


def build(scn, base):
    """Return (mod files {relpath: text}, instances) for the scenario."""
    files = {}
    files['common/country_types/zz_battle_lab.txt'] = (
        COUNTRY_TYPE.format(name='battle_lab', disengage='yes')
        + COUNTRY_TYPE.format(name='battle_lab_last_stand', disengage='no'))
    for i, d in enumerate(scn.get('designs', [])):
        p = d if os.path.isabs(d) else os.path.join(base, d)
        files['common/global_ship_designs/zz_battle_lab_%d_%s' % (i, os.path.basename(p))] = open(p).read()

    modifiers, setup, status, instances = [], [], [], []
    setup.append('owner_main_species = { save_global_event_target_as = bl_species }')
    k = 0
    for b in scn['battles']:
        for rep in range(b.get('repeat', 1)):
            k += 1
            sides = b['sides']
            inst = {'battle': b['name'], 'copy': rep + 1, 'key': 'bl%d' % k, 'sides': []}
            instances.append(inst)
            sysk = 'bl%d_star' % k
            setup.append(
                'random_system = { limit = { %s } set_star_flag = battle_lab_used set_star_flag = %s_sys '
                'log = "BL sys %s [This.GetName]" random_system_planet = { limit = { is_star = yes } '
                'save_global_event_target_as = %s } }'
                % (system_limit(b.get('system', {})), inst['key'], inst['key'], sysk))
            setup.append('if = { limit = { NOT = { exists = event_target:%s } } log = "BL nosystem %s" }'
                         % (sysk, inst['key']))
            for si, s in enumerate(sides):
                ck = '%s_%s' % (inst['key'], ident(s['name']))
                inst['sides'].append({'name': s['name'], 'country': ck,
                                      'ships': sum(f['count'] for f in s['fleets']), 'fleets': []})
                mod = 'battle_lab_%s' % ck
                body = ''.join('\t%s = %s\n' % (m, v) for m, v in s.get('modifiers', {}).items())
                modifiers.append('%s = {\n%s}\n' % (mod, body))
                techs = ' '.join('while = { count = %d give_technology = { tech = %s message = no } }'
                                 % (n, t) for t, n in s.get('techs', {}).items())
                setup.append(
                    'if = { limit = { exists = event_target:%s } create_country = { name = "%s" '
                    'type = %s species = event_target:bl_species ignore_initial_colony_error = yes '
                    'flag = { icon = { category = "ornate" file = "flag_ornate_1.dds" } '
                    'background = { category = "backgrounds" file = "00_solid.dds" } '
                    'colors = { "%s" "%s" "null" "null" } } '
                    'effect = { save_global_event_target_as = %s set_country_flag = battle_lab '
                    'add_modifier = { modifier = %s days = -1 } %s } } }'
                    % (sysk, ck, 'battle_lab' if s.get('retreat', True) else 'battle_lab_last_stand',
                       ['red', 'blue', 'green', 'orange'][si % 4], ['red', 'blue', 'green', 'orange'][si % 4],
                       ck, mod, techs))
            for si, s in enumerate(sides):
                ck = inst['sides'][si]['country']
                for sj in range(len(sides)):
                    if sj != si:
                        setup.append('event_target:%s = { set_faction_hostility = { target = event_target:%s '
                                     'set_hostile = yes set_neutral = no set_friendly = no } }'
                                     % (ck, inst['sides'][sj]['country']))
                for fi, f in enumerate(s['fleets']):
                    fk = '%s_f%d' % (ck, fi)
                    inst['sides'][si]['fleets'].append(fk)
                    lead = ''
                    a = f.get('admiral')
                    if a is not None:
                        traits = ' '.join('trait = %s' % t for t in a.get('traits', []))
                        setup.append(
                            'event_target:%s = { create_leader = { class = commander species = event_target:bl_species '
                            'name = random skill = %d randomize_traits = no traits = { trait = subclass_commander_admiral %s } '
                            'effect = { save_global_event_target_as = %s_adm } } }'
                            % (ck, a.get('skill', 1), traits, fk))
                        lead = 'assign_leader = event_target:%s_adm' % fk
                    setup.append(
                        'event_target:%s = { create_fleet = { name = "%s" effect = { set_owner = event_target:%s '
                        'while = { count = %d create_ship = { name = random design = "%s" graphical_culture = "%s" } } '
                        'set_location = { target = event_target:%s distance = %s angle = %s } '
                        'set_fleet_stance = %s %s } } }'
                        % (ck, fk, ck, f['count'], f['design'], s.get('graphical_culture', 'mammalian_01'),
                           sysk, f.get('distance', 150), f.get('angle', 180 * si), f.get('stance', 'aggressive'), lead))
                status.append(
                    'if = { limit = { exists = event_target:%s } event_target:%s = { '
                    'set_variable = { which = bl_n value = 0 } '
                    'every_owned_ship = { prev = { change_variable = { which = bl_n value = 1 } } } '
                    'set_variable = { which = bl_c value = 0 } '
                    'every_owned_fleet = { limit = { is_in_combat = yes } '
                    'prev = { change_variable = { which = bl_c value = 1 } } } '
                    'log = "BL t [Root.bl_tick] %s [This.bl_n] [This.bl_c]" } }' % (ck, ck, ck))
    setup.append('log = "BL setup done"')
    files['common/static_modifiers/zz_battle_lab.txt'] = ''.join(modifiers)
    files['events/zz_battle_lab.txt'] = '''namespace = battle_lab
# Generated by tools/battle_lab.py; set up every battle.
country_event = {
	id = battle_lab.1
	hide_window = yes
	is_triggered_only = yes
	immediate = {
		set_variable = { which = bl_tick value = 0 }
		%s
	}
}
# Log every side's ship count; the tick keeps each log line distinct (the game writes a text once).
country_event = {
	id = battle_lab.2
	hide_window = yes
	is_triggered_only = yes
	immediate = {
		change_variable = { which = bl_tick value = 1 }
		%s
	}
}
# For a recording: remove every other fleet but starbases, so the battle is the only combat, then log
# the battle every day.
country_event = {
	id = battle_lab.3
	hide_window = yes
	is_triggered_only = yes
	immediate = {
		every_country = {
			limit = { NOT = { has_country_flag = battle_lab } }
			every_owned_fleet = {
				limit = { NOT = { is_ship_class = shipclass_starbase } }
				delete_fleet = this
			}
		}
		country_event = { id = battle_lab.4 }
	}
}
country_event = {
	id = battle_lab.4
	hide_window = yes
	is_triggered_only = yes
	immediate = {
		country_event = { id = battle_lab.2 }
		country_event = { id = battle_lab.4 days = 1 }
	}
}
''' % ('\n\t\t'.join(setup), '\n\t\t'.join(status))
    files['descriptor.mod'] = 'name="Battle Lab (generated, harness only)"\nversion="1"\nsupported_version="v4.0.*"\n'
    return files, instances


def blocks(text, header):
    """The top-level `header={ id={...} ... }` section as {id: body}."""
    i = text.index('\n%s=\n{' % header)
    sec = text[i:text.index('\n}\n', i)]
    # Split on the record headers: a regex over whole records misreads empty ones and `id=none`.
    parts = re.split(r'\n\t(\d+)=', sec)
    return dict(zip(parts[1::2], parts[2::2]))


def read_dump(path, instances):
    t = open(path, encoding='utf-8', errors='replace').read()
    date = re.search(r'\ndate="([^"]+)"', t).group(1)
    countries = blocks(t, 'country')
    cid = {}
    for i, b in countries.items():
        m = re.search(r'\n\t\tname=\n\t\t\{\n\t\t\tkey="(bl\d+_\w+)"', b)
        if m:
            cid[m.group(1)] = i
    fleets = {}
    for i, b in blocks(t, 'fleet').items():
        m = re.search(r'\n\t\tname=\n\t\t\{\n\t\t\tkey="(bl\d+_\w+_f\d+)"', b)
        if m:
            fleets[m.group(1)] = b
    systems = {}
    for i, b in blocks(t, 'galactic_object').items():
        m = re.search(r'\n\t\t\t(bl\d+)_sys=', b)
        if m:
            systems[m.group(1)] = {'id': i, 'name': re.search(r'key="([^"]+)"', b).group(1),
                                   'star_class': re.search(r'star_class="(\w+)"', b).group(1)}
    for inst in instances:
        inst['system'] = systems.get(inst['key'])
        for s in inst['sides']:
            s.update(left=0, hull=0.0, mia=False, in_combat=False, elsewhere=False, lost_to={})
            for fk in s['fleets']:
                b = fleets.get(fk)
                if b is None:
                    continue
                ships = re.search(r'\n\t\tships=\n\t\t\{\n\t\t\t([\d ]*)', b)
                s['left'] += len(ships.group(1).split()) if ships else 0
                hp = re.search(r'\n\t\thit_points=([\d.]+)', b)
                s['hull'] += float(hp.group(1)) if hp else 0
                s['mia'] |= '\n\t\tmia=yes' in b
                cs = re.search(r'\n\t\tcombat=.*?start_date=\s*"([^"]+)"', b, re.S)
                at = re.search(r'\n\t\tmovement_manager=.*?\n\t\t\tcoordinate=\n\t\t\t\{.*?origin=(\d+)', b, re.S)
                away = bool(inst['system'] and at and at.group(1) != inst['system']['id'])
                s['elsewhere'] |= away
                # A fleet that retreated keeps its combat start date, so count only fleets still there.
                s['in_combat'] |= bool(cs) and cs.group(1) != '0.01.01' and not away and '\n\t\tmia=yes' not in b
            c = countries.get(cid.get(s['country'], ''), '')
            for m in re.finditer(r'relation=\n\t\t\t\{\n(.*?)\n\t\t\t\}', c, re.S):
                k = re.search(r'killed_ships=(\d+)', m.group(1))
                o = re.search(r'\n\t\t\t\tcountry=(\d+)', m.group(1))
                if k and o:
                    s['lost_to'][o.group(1)] = int(k.group(1))
            s['lost'] = sum(s['lost_to'].values())
            # Anything but the side's own modifier here (an on_action of some mod) is a confound.
            s['modifiers_on_country'] = re.findall(r'\n\t\t\t\tmodifier="(\w+)"', c)
    return date


SPEED_DOWN = {'slowest': 4, 'slow': 1, 'normal': 0}   # presses of the game's "-" key from Normal

# A recording looks straight down on the system (89: at 90 the view direction is the up vector),
# enters it at the widest zoom step (the last of ZOOM_STEPS_SYSTEM_PERCENTAGES), and is meant to draw
# ships instead of one icon per fleet at every height (SHOW_FLEETS_ZOOM is that height, 300 in
# vanilla; unconfirmed: at the widest zoom both are a few pixels).
RECORD_DEFINES = """NCamera = {
	SYSTEM_MIN_PITCH = 89.0
	SYSTEM_MAX_PITCH = 89.0
	FOCUS_START_ZOOM_STEP = 6
	SHOW_FLEETS_ZOOM = 100000
}
"""


def country_id(dump, key):
    """The id of the country named `key` in a gamestate dump, or None."""
    text = open(dump, encoding='utf-8', errors='replace').read()
    start = text.find('\ncountry=\n')
    i = text.find('\t\t\tkey="%s"' % key, start)
    if start < 0 or i < 0:
        return None
    ids = re.findall(r'\n\t(\d+)=\n\t\{', text[start:i])
    return int(ids[-1]) if ids else None


def record(args, scn, base, out):
    """Film one copy of each chosen battle, each in a game of its own, into <out>/<battle>.mp4.

    The game runs in real time instead of fast_forward, as one side of the battle (--play, default
    the first), so the other sides show as hostile. The camera looks straight down on the battle's
    system, centred on its star, from the widest zoom (the record mod's NCamera defines: system
    pitch 89 degrees, focusing starts at the widest step).
    Nothing in script or the console moves the camera to a chosen system, so the script drives the
    game's own interface: `play <country id>` in the console (the id read from a gamestate dump
    written at setup), a right-click on that side's first fleet in the outliner (go to it), a tap of
    a pan key (going to a fleet follows it, and a followed fleet overrides the next command), then
    `goto 0 0`, which puts the camera on the system's origin, the star. The setup event also clears
    every other fleet of the galaxy (starbases excepted), so nothing else fights. The approach runs
    at normal speed; when the first fleet enters combat the game is slowed and ffmpeg starts filming
    the harness display; it stops a few days after no fleet is in combat any more. With the interface
    on, that side's first fleet is selected, so its window and combat figures are in the film.
    """
    gl = os.path.join(os.path.dirname(os.path.dirname(DUMP)), 'logs', 'game.log')
    chosen = [b for b in scn['battles'] if not args.record or b['name'] in args.record]
    missing = set(args.record) - {b['name'] for b in scn['battles']}
    if missing:
        sys.exit('battle_lab: no battle named %s' % ', '.join(sorted(missing)))
    for bi, b in enumerate(chosen):
        one = dict(scn, battles=[dict(b, repeat=1)])
        mod = os.path.join(out, 'record_mod')
        shutil.rmtree(mod, ignore_errors=True)
        files, (inst,) = build(one, base)
        files['common/defines/zz_battle_lab_record.txt'] = RECORD_DEFINES
        for rel, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(mod, rel)), exist_ok=True)
            open(os.path.join(mod, rel), 'w').write(text)
        video = os.path.join(out, '%s.mp4' % (re.sub(r'[^\w.-]+', '_', b['name']).strip('_') or 'battle%d' % bi))
        names = [s['name'] for s in inst['sides']]
        play = args.play or names[0]
        if play not in names:
            sys.exit('battle_lab: battle %s has no side %s (sides: %s)' % (b['name'], play, ', '.join(names)))
        ck = inst['sides'][names.index(play)]['country']
        cmds = ['event battle_lab.1', 'event battle_lab.3']
        env = dict(os.environ, STELLARIS_EXTRA_MODS=mod)
        if os.path.exists(DUMP):
            os.remove(DUMP)
        r = subprocess.run([os.path.join(HERE, 'ingame.sh'), '--new', '--keep', '--dump'] + cmds,
                           env=env, capture_output=True, text=True)
        open(os.path.join(out, 'record_harness.txt'), 'w').write(r.stdout + r.stderr)
        m = re.search(r'DISPLAY=(\S+) \(session (\d+);', r.stdout)
        if not m:
            sys.stdout.write(r.stdout + r.stderr)
            sys.exit('battle_lab: the game did not start (log in %s/record_harness.txt)' % out)
        dpy, session = m.group(1), m.group(2)
        xenv = dict(os.environ, DISPLAY=dpy)
        x = lambda *a: subprocess.run(['xdotool'] + [str(v) for v in a], env=xenv)
        ff = None
        try:
            if 'BL nosystem' in r.stdout:
                print('%s: no system matched, nothing filmed' % b['name'])
                continue
            cid = country_id(DUMP, ck)
            if cid is None:
                sys.exit('battle_lab: no country %s in %s' % (ck, DUMP))

            def console(*lines):
                x('mousemove', 640, 300)
                x('key', 'grave')
                time.sleep(0.7)
                for line in lines:
                    x('type', '--delay', 30, line)
                    x('key', 'Return')
                    time.sleep(0.5)
                x('key', 'grave')
                time.sleep(0.5)

            time.sleep(1)                           # input sent right after the start is partly lost
            console('play %d' % cid)
            # The outliner now lists this side's fleets; right-click is "go to", which enters the
            # system at the widest zoom (FOCUS_START_ZOOM_STEP) and follows the fleet.
            x('mousemove', 1110, 245)
            x('click', 3)
            time.sleep(2)
            x('keydown', 'Up')                      # a pan ends the follow
            time.sleep(0.3)
            x('keyup', 'Up')
            console('goto 0 0')
            # Zoom in around the star, then park the pointer on the outliner, away from the edges
            # that scroll the map.
            x('mousemove', 640, 360)
            time.sleep(0.5)
            for _ in range(args.zoom):
                x('click', 4)                       # wheel steps sent at once are partly lost
                time.sleep(0.3)
            if args.no_gui:
                console('nogui')                    # after the outliner is no longer needed
            else:
                # Select the fleet (left-click on its outliner row), so its window, with the live
                # combat figures, is in the film.
                x('mousemove', 1110, 245)
                x('click', 1)
                time.sleep(0.5)
            x('mousemove', 1150, 450)
            time.sleep(0.5)
            x('key', 'space')                       # unpause, at normal speed
            started = time.time()
            ticks, combat_tick, quiet, last = {}, None, 0, 0
            pos = 0
            while True:
                time.sleep(0.2)
                with open(gl, encoding='utf-8', errors='replace') as f:
                    f.seek(pos)
                    new = f.read()
                    pos = f.tell()
                for t, ck, n, c in re.findall(r'BL t (\d+) (bl\d+_\w+) (\d+) (\d+)', new):
                    ticks.setdefault(int(t), {})[ck] = (int(n), int(c))
                done = [t for t in sorted(ticks) if t > last and len(ticks[t]) == len(inst['sides'])]
                for t in done:
                    last = t
                    fighting = any(c for _, c in ticks[t].values())
                    if combat_tick is None and fighting:
                        combat_tick = t
                        for _ in range(SPEED_DOWN[args.speed]):
                            x('key', 'minus')
                        ff = subprocess.Popen(
                            ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'x11grab', '-draw_mouse', '0',
                             '-framerate', '30', '-video_size', '1280x720', '-i', dpy,
                             '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', video],
                            stdin=subprocess.DEVNULL)
                        filming = time.time()
                    elif combat_tick is not None:
                        quiet = 0 if fighting else quiet + 1
                if combat_tick is not None and quiet >= 3:
                    end = 'the fighting stopped'
                    break
                if last >= scn.get('days', 120):
                    end = 'day %d passed%s' % (last, '' if combat_tick else ' without combat')
                    break
                if time.time() - (filming if combat_tick else started) > args.max_seconds:
                    end = '%d s passed' % args.max_seconds
                    break
            if ff:
                time.sleep(1)
                ff.send_signal(signal.SIGINT)        # ffmpeg finishes the file on SIGINT
                ff.wait(30)
            final = ticks.get(last, {})
            print('%s (as %s): %s, day %s; %s' % (b['name'], play, end, last, ', '.join(
                '%s %d ships' % (s['name'], final.get(s['country'], (0, 0))[0]) for s in inst['sides'])))
            if ff:
                print('  video: %s (%.0f s)' % (video, time.time() - filming))
        finally:
            if ff and ff.poll() is None:
                ff.kill()
            subprocess.run(['pkill', '-KILL', '-s', session])
            # The harness refuses to start while any stellaris process exists, a dying one included.
            for _ in range(60):
                if subprocess.run(['pgrep', '-x', 'stellaris'], capture_output=True).returncode:
                    break
                time.sleep(0.5)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('scenario')
    ap.add_argument('--out', help='output directory (default: <scenario>.out next to it)')
    ap.add_argument('--keep', action='store_true', help='leave the game running (ingame.sh --keep)')
    ap.add_argument('--record', nargs='*', metavar='BATTLE',
                    help='film the named battles (all with no name) instead of measuring: one copy '
                         'each, in real time, into <out>/<battle>.mp4')
    ap.add_argument('--speed', choices=sorted(SPEED_DOWN), default='slowest',
                    help='game speed while filming (default slowest, about 0.7 days a second)')
    ap.add_argument('--zoom', type=int, default=0,
                    help='mouse-wheel steps to zoom in from the whole system (default 0)')
    ap.add_argument('--play', metavar='SIDE',
                    help='film as this side, so the others show as hostile (default: the first side)')
    ap.add_argument('--no-gui', action='store_true', help='film without the game interface')
    ap.add_argument('--max-seconds', type=int, default=180,
                    help='longest a film runs, and longest to wait for combat (default 180)')
    args = ap.parse_args()

    scn = json.load(open(args.scenario))
    base = os.path.dirname(os.path.abspath(args.scenario))
    out = os.path.abspath(args.out or os.path.splitext(args.scenario)[0] + '.out')
    os.makedirs(out, exist_ok=True)
    if args.record is not None:
        return record(args, scn, base, out)
    mod = os.path.join(out, 'mod')
    shutil.rmtree(mod, ignore_errors=True)
    files, instances = build(scn, base)
    for rel, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(mod, rel)), exist_ok=True)
        open(os.path.join(mod, rel), 'w').write(text)

    days, interval = scn.get('days', 120), scn.get('interval', 10)
    cmds = ['event battle_lab.1', 'event battle_lab.2']
    t = 0
    while t < days:
        step = min(interval or days, days - t)
        cmds += ['fast_forward %d' % step, 'event battle_lab.2']
        t += step
    env = dict(os.environ, STELLARIS_EXTRA_MODS=mod)
    harness = [os.path.join(HERE, 'ingame.sh'), '--new', '--dump', '--timeout', str(300 + days * 2)]
    if args.keep:
        harness.append('--keep')
    crashes = os.path.join(os.path.dirname(os.path.dirname(DUMP)), 'crashes')
    before = set(os.listdir(crashes)) if os.path.isdir(crashes) else set()
    if os.path.exists(DUMP):
        os.remove(DUMP)
    r = subprocess.run(harness + cmds, env=env, capture_output=True, text=True)
    # The harness reports success even when the game crashed after the commands ran.
    new_crashes = sorted((set(os.listdir(crashes)) if os.path.isdir(crashes) else set()) - before)
    open(os.path.join(out, 'harness.txt'), 'w').write(r.stdout + r.stderr)
    if r.returncode != 0 or not os.path.exists(DUMP):
        sys.stdout.write(r.stdout + r.stderr)
        sys.exit('battle_lab: the game run failed (log in %s/harness.txt)' % out)
    shutil.copy(DUMP, os.path.join(out, 'gamestate.txt'))

    timeline = {}
    for m in re.finditer(r'^\[([\d.]+)\] BL t (\d+) (bl\d+_\w+) (\d+)', r.stdout, re.M):
        timeline.setdefault(m.group(3), []).append((m.group(1), int(m.group(4))))
    nosys = re.findall(r'BL nosystem (bl\d+)', r.stdout)
    date = read_dump(os.path.join(out, 'gamestate.txt'), instances)
    errors = r.stdout[r.stdout.find('== error.log'):].splitlines()[1:]
    errors = [e for e in errors if not e.startswith('==')]

    print('battle_lab: %d battle(s), ended %s; files in %s' % (len(instances), date, out))
    warnings = ['the game CRASHED (%s)' % os.path.join(crashes, c) for c in new_crashes]
    for inst in instances:
        sy = inst['system']
        where = '%s (%s)' % (sy['name'], sy['star_class']) if sy else 'NO SYSTEM FOUND'
        print('\n%s #%d  %s' % (inst['battle'], inst['copy'], where))
        for s in inst['sides']:
            s['timeline'] = [n for _, n in timeline.get(s['country'], [])]
            flags = ' '.join(f for f, on in (('MIA', s['mia']), ('in-combat', s['in_combat']),
                                             ('left-system', s['elsewhere'])) if on)
            print('  %-12s start %4d  left %4d  lost %4d  hull %9.0f  %s' % (
                s['name'], s['ships'], s['left'], s['lost'], s['hull'], flags))
            if s['timeline']:
                print('  %-12s ' % '' + ' '.join(str(n) for n in s['timeline']))
            if sy and (not s['timeline'] or s['timeline'][0] != s['ships']):
                warnings.append('%s #%d %s: %s of %d ships spawned (a design name wrong?)' % (
                    inst['battle'], inst['copy'], s['name'], s['timeline'][:1] or 'none', s['ships']))
            extra = [m for m in s['modifiers_on_country'] if m != 'battle_lab_' + s['country']]
            if extra:
                warnings.append('%s #%d %s: the country also has %s' % (
                    inst['battle'], inst['copy'], s['name'], ' '.join(extra)))
        present = [s for s in inst['sides'] if s['left'] and not s['mia'] and not s['elsewhere']]
        inst['winner'] = present[0]['name'] if len(present) == 1 else None
        print('  -> %s' % ('winner %s' % inst['winner'] if inst['winner'] else
                           'unresolved: %s still in the system' % ' and '.join(s['name'] for s in present)
                           if present else 'no side left in the system'))

    # One line per battle over its copies: wins, and mean ships left / lost per side.
    names = []
    for inst in instances:
        if inst['battle'] not in names:
            names.append(inst['battle'])
    print('\nsummary')
    for name in names:
        group = [x for x in instances if x['battle'] == name and x['system']]
        if not group:
            continue
        cols = []
        for si, side in enumerate(group[0]['sides']):
            wins = sum(x['winner'] == side['name'] for x in group)
            left = sum(x['sides'][si]['left'] for x in group) / len(group)
            lost = sum(x['sides'][si]['lost'] for x in group) / len(group)
            cols.append('%s wins %d/%d, left %.1f lost %.1f of %d' % (
                side['name'], wins, len(group), left, lost, side['ships']))
        print('  %s: %s' % (name, ' | '.join(cols)))
    if nosys:
        warnings.append('no system matched for: %s' % ' '.join(nosys))
    for w in warnings:
        print('WARNING: ' + w)
    if errors:
        print('\nerror.log during the run:\n' + '\n'.join(errors))
    json.dump({'date': date, 'scenario': os.path.abspath(args.scenario), 'battles': instances,
               'warnings': warnings, 'errors': errors},
              open(os.path.join(out, 'results.json'), 'w'), indent=1)
    sys.exit(1 if new_crashes else 0)

if __name__ == '__main__':
    main()
