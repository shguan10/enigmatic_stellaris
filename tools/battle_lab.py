#!/usr/bin/env python3
"""Fight ship designs against each other in a fresh game, with this mod loaded, and report who won.

    tools/battle_lab.py <scenario.json> [--out DIR] [--keep]
    tools/battle_lab.py <scenario.json> --record [BATTLE...] [--play SIDE] [--camera fixed|follow] [--fit ...]
        [--zoom N] [--speed S] [--ship-rows N] [--no-gui]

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
    "system": {                # all optional; with none, any empty system with a yellow star
      "star_class": ["sc_pulsar"],   # one of these classes (default sc_g, else any if none is free)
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
import math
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


# The star of a battle whose scenario names no star class. A star class can carry a combat modifier
# (on 4.0.23 pulsars remove shields, neutron stars halve speed, black holes change disengagement),
# so an unnamed one would be a confound; a yellow star has none, and it films well (dim red stars
# and black holes leave the fight hard to see).
DEFAULT_STAR = ['sc_g']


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
            spec = b.get('system', {})
            pick = ('random_system = { limit = { %%s } set_star_flag = battle_lab_used set_star_flag = %s_sys '
                    'log = "BL sys %s [This.GetName]" random_system_planet = { limit = { is_star = yes } '
                    'save_global_event_target_as = %s } }' % (inst['key'], inst['key'], sysk))
            if spec.get('star_class'):
                setup.append(pick % system_limit(spec))
            else:
                # No star class asked for: a plain yellow star if there is one free (see DEFAULT_STAR).
                setup.append(pick % system_limit(dict(spec, star_class=DEFAULT_STAR)))
                setup.append('if = { limit = { NOT = { exists = event_target:%s } } %s }'
                             % (sysk, pick % system_limit(spec)))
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


# Presses of the game's "+" key from Slowest. The speed a game unpauses at varies (a -quick game came
# up at Fastest), so the script first presses "-" four times, which always ends on Slowest.
SPEED_UP = {'slowest': 0, 'slow': 1, 'normal': 2, 'fast': 3, 'fastest': 4}

# A recording looks straight down on the system (89: at 90 the view direction is the up vector) and
# zooms on a fine ladder instead of vanilla's seven system steps (0.025 to 3.0, each a fraction of
# the system's outer radius), so the harness can pick the step that just fits the fight. The game
# reads PLANET_SCALE_SYSTEM by step index and logs an error when its length differs, and the health
# bar and orbit-line fade steps are step indices too, so all of them are generated to match.
# Entering a system and going to a fleet both start at the widest step.
def zoom_ladder(lo=0.1, hi=3.0, ratio=1.08):
    n = math.ceil(math.log(hi / lo) / math.log(ratio))
    return [0.025, 0.05] + [lo * (hi / lo) ** (i / n) for i in range(n + 1)]


ZOOM_LADDER = zoom_ladder()
VANILLA_PLANET_SCALE = [(0.025, 0.425), (0.1, 0.325), (0.25, 0.35), (0.5, 0.5), (1.0, 0.5),
                        (1.5, 0.5), (3.0, 0.75)]   # vanilla's step fractions and planet scales


def planet_scale(p):
    for (a, sa), (b, sb) in zip(VANILLA_PLANET_SCALE, VANILLA_PLANET_SCALE[1:]):
        if p <= b:
            t = max(0.0, min(1.0, math.log(p / a) / math.log(b / a)))
            return sa + t * (sb - sa)
    return VANILLA_PLANET_SCALE[-1][1]


def record_defines():
    last = len(ZOOM_LADDER) - 1
    tenth = min(range(len(ZOOM_LADDER)), key=lambda i: abs(math.log(ZOOM_LADDER[i] / 0.1)))
    fmt = lambda vs: ' '.join('%.4f' % v for v in vs)
    return (
        'NCamera = {\n\tSYSTEM_MIN_PITCH = 89.0\n\tSYSTEM_MAX_PITCH = 89.0\n'
        '\tZOOM_STEPS_SYSTEM_PERCENTAGES = { %s }\n'
        '\tZOOM_STEPS_SHOW_FLEET_HEALTH_BARS = { %s }\n'
        '\tENTER_SYSTEM_ZOOM_STEP = %d\n\tFOCUS_START_ZOOM_STEP = %d\n}\n'
        'NGraphics = {\n\tSYSTEM_LINE_ALPHA_FADE_STEP = { %d %d }\n\tPLANET_SCALE_SYSTEM = { %s }\n}\n'
        % (fmt(ZOOM_LADDER), ' '.join(str(i) for i, v in enumerate(ZOOM_LADDER) if v >= 0.5),
           last, last, tenth, last, fmt(planet_scale(v) for v in ZOOM_LADDER)))


GAME = os.environ.get('STELLARIS_GAME') or os.path.expanduser('~/.local/share/Steam/steamapps/common/Stellaris')
# Rows of the Fleet Combat window's two lists: a fleet's entry, then its ships' rows.
# Vanilla's lists are 377 px tall: the entry (138 px, mostly the admiral portrait and the Retreat
# button) and about four ships. A film keeps the entry's name line and a couple of ships; the window
# is anchored at its bottom, so the screen it frees is above it, where the fight can be seen.
COMBAT_LIST_H = 377
COMBAT_ENTRY_H = 36            # the entry's name line (it clips the rest)
COMBAT_SHIP_PITCH = 51         # a ship row and the gap after it (measured on screen)


def combat_view_gui(ships):
    """The game's interface/combat_view.gui with each list cut to a fleet's name line and `ships`
    ship rows. Returns (text, pixels cut from the window's height at gui scale 1)."""
    text = open(os.path.join(GAME, 'interface', 'combat_view.gui'), encoding='utf-8-sig').read()
    cut = COMBAT_LIST_H - (COMBAT_ENTRY_H + ships * COMBAT_SHIP_PITCH)

    def sub(pat, new, count=1):
        nonlocal text
        text, n = re.subn(pat, new, text)
        if n != count:
            sys.exit('battle_lab: %r matched %d times in the game\'s combat_view.gui, not %d' % (pat, n, count))

    sub(r'@frame_list_h = (\d+)', lambda m: '@frame_list_h = %d' % (int(m.group(1)) - cut))
    sub(r'@list_h = (\d+)', lambda m: '@list_h = %d' % (int(m.group(1)) - cut))
    sub(r'(name = "combat_view"\s*size = \{ width = \d+ height = )(\d+)',
        lambda m: m.group(1) + str(int(m.group(2)) - cut))
    # A fleet's ships are rows of the entry's own `ships_list` (at y 140, below the portrait), and
    # the game sizes the entry to hold them. So that list moves up under the name line, and the
    # portrait, orders, Retreat button and their background move far outside the entry, which clips.
    for entry in ('combat_view_fleet_entry', 'combat_view_fleet_entry_expanded'):
        start = text.index('name = "%s"' % entry)
        end = text.index('\n\tcontainerWindowType', start)
        block = text[start:end]
        for name in ('bg', 'portrait_container', 'emergency_ftl', 'orders_hero_ship', 'ships_list'):
            y = COMBAT_ENTRY_H if name == 'ships_list' else -2000
            block, n = re.subn(r'(name = "%s"(?:(?!name =).)*?position = \{ x = -?\d+ y = )-?\d+' % name,
                               lambda m: m.group(1) + str(y), block, count=1, flags=re.S)
            if not n:
                sys.exit('battle_lab: no %s position in %s of the game\'s combat_view.gui' % (name, entry))
        text = text[:start] + block + text[end:]
    return text, cut


# The visible half-height, in system units, is VIEW_K * step fraction * the system's outer radius
# (measured on 4.0.23 at 1280x720: orbit rings against the dump's orbit radii; it is the camera
# height times tan of half the 35 degree field of view). System x grows to the screen's left and y
# to its bottom; `goto x y` puts the camera on a point given in render units, ten to a system unit
# (SYSTEM_SPACE_SCALE_MULT).
VIEW_K = 0.3226
FIT_MARGIN = 1.1       # the frame is this much bigger than the fight
FIT_TRIM = 0.01        # the share of ships left out on each side, so a few stragglers do not count
FOLLOW_HIDDEN = 0.02   # following a fleet: the share of ships that may be off screen or under the interface
# The part of the screen the fight goes in (x0, y0, x1, y1): with the interface, right of the Fleet
# Combat window (which ends at x 535) and between the top bar and the bottom-right buttons.
CLEAR_GUI = (545, 45, 1270, 620)
CLEAR_NOGUI = (20, 20, 1260, 700)
# With the interface, what covers the map (x0, y0, x1, y1 at 1280x720, gui scale 0.9): the side
# bar, the situation buttons, the outliner, the system's name, the bottom-right buttons. The Fleet
# Combat window is added by gui_cover(); its top depends on how many ship rows it shows.
GUI_COVER = [(0, 0, 1280, 38), (0, 0, 32, 720), (285, 38, 535, 160), (1045, 135, 1280, 335),
             (440, 665, 865, 720), (1080, 620, 1280, 720)]
GUI_SCALE = 0.9


def gui_cover(cut):
    """GUI_COVER and the Fleet Combat window, `cut` px shorter than vanilla's 568 (at gui scale 1);
    it is anchored 42 px above the screen's bottom-left."""
    bottom = 720 - 42 * GUI_SCALE
    return GUI_COVER + [(0, bottom - (568 - cut) * GUI_SCALE - 4, 540, 720)]


def ppu_at(step, radius):
    """Screen pixels per system unit at a zoom ladder step (720 px tall screen)."""
    return 360.0 / (VIEW_K * ZOOM_LADDER[step] * radius)


def battle_system(text, key):
    """(id, outer radius) of the system flagged `<key>_sys` in a gamestate dump, or None."""
    i = text.find('\t\t\t%s_sys=' % key)
    g = text.rfind('\ngalactic_object=', 0, i)
    if i < 0 or g < 0:
        return None
    head = [m for m in re.finditer(r'\n\t(\d+)=\n\t\{', text[g:i])][-1]
    start = g + head.start()
    body = text[start:text.index('\n\t}\n', start)]
    r = re.findall(r'\n\t\touter_radius=([\d.]+)', body)
    return head.group(1), float(r[-1]) if r else None


def ships_in(text, system):
    """{fleet name: [(x, y), ...]} for the ships in `system` (system space, the star at 0,0) of every
    battle fleet (named bl<k>_<side>_f<n>)."""
    names = {}
    for fid, body in blocks(text, 'fleet').items():
        m = re.search(r'\n\t\tname=\n\t\t\{\n\t\t\tkey="(bl\d+_\w+_f\d+)"', body)
        if m:
            names[fid] = m.group(1)
    out = {}
    for body in blocks(text, 'ships').values():
        c = re.search(r'\n\t\tcoordinate=\n\t\t\{\n\t\t\tx=([-\d.]+)\n\t\t\ty=([-\d.]+)\n\t\t\torigin=(\d+)', body)
        f = re.search(r'\n\t\tfleet=(\d+)', body)
        if c and f and c.group(3) == system and f.group(1) in names:
            out.setdefault(names[f.group(1)], []).append((float(c.group(1)), float(c.group(2))))
    return out


def trimmed_box(pts):
    """(x0, x1, y0, y1) of `pts`, leaving out FIT_TRIM of them on each side."""
    k = int(len(pts) * FIT_TRIM)
    xs, ys = sorted(p[0] for p in pts), sorted(p[1] for p in pts)
    return xs[k], xs[-1 - k], ys[k], ys[-1 - k]


def measure_fit(mod, inst, days, out):
    """Where the battle happens: one sample per day in `days`, each {fleet name: [(x, y), ...]} of
    the ships in the battle's system.

    One headless game per sample day (of several dumps in one command sequence only the last is
    written), each a new galaxy, so the days are separate samples of the same battle. Positions are
    comparable between games because each side spawns at the same distance and angle from the star.
    """
    dumpdir = os.path.dirname(DUMP)
    samples = []
    for day in days:
        f = os.path.join(dumpdir, 'dump_fit.sav.txt')
        if os.path.exists(f):
            os.remove(f)
        cmds = ['event battle_lab.1', 'event battle_lab.3', 'fast_forward %d' % day,
                'debug_dumpgamestate fit', 'fast_forward 5']   # time for the dump to finish writing
        r = subprocess.run([os.path.join(HERE, 'ingame.sh'), '--new', '--timeout', str(300 + day * 3)]
                           + cmds, env=dict(os.environ, STELLARIS_EXTRA_MODS=mod),
                           capture_output=True, text=True)
        open(os.path.join(out, 'fit_harness_%d.txt' % day), 'w').write(r.stdout + r.stderr)
        if not os.path.exists(f):
            sys.exit('battle_lab: the fit run for day %d wrote no dump (log in %s)' % (day, out))
        text = open(f, encoding='utf-8', errors='replace').read()
        sysinfo = battle_system(text, inst['key'])
        ships = ships_in(text, sysinfo[0]) if sysinfo else {}
        pts = [p for v in ships.values() for p in v]
        if not pts:
            print('  fit: day %d, no ships in the battle system' % day, flush=True)
            continue
        b = trimmed_box(pts)
        print('  fit: day %d, %d ships in x %.0f..%.0f, y %.0f..%.0f (system radius %s)'
              % ((day, len(pts)) + b + (sysinfo[1],)), flush=True)
        samples.append(ships)
    return samples


def fixed_box(samples):
    """The union over samples of the box the ships are in, or None."""
    box = None
    for ships in samples:
        b = trimmed_box([p for v in ships.values() for p in v])
        box = b if box is None else (min(box[0], b[0]), max(box[1], b[1]), min(box[2], b[2]), max(box[3], b[3]))
    return box


def follow_offsets(samples, fleet):
    """Per sample, every ship's position relative to the mean of `fleet`'s ships, which is the
    point a followed fleet's camera looks at (measured on 4.0.23 against a planet on screen)."""
    out = []
    for ships in samples:
        own = ships.get(fleet)
        if not own:
            continue
        mx, my = sum(p[0] for p in own) / len(own), sum(p[1] for p in own) / len(own)
        out.append([(x - mx, y - my) for v in ships.values() for x, y in v])
    return out


def follow_frame(offsets, radius, cover, clear=(0, 0, 1280, 720)):
    """(wheel steps in from the widest, step fraction, pixels per unit) for following a fleet: the
    closest step at which, in every sample, at most FOLLOW_HIDDEN of the ships (FIT_MARGIN further
    from the fleet than they were) are off the screen area `clear` or under a `cover` rectangle. The
    followed fleet is at the screen's middle."""
    last = len(ZOOM_LADDER) - 1
    for i in range(len(ZOOM_LADDER)):
        ppu = ppu_at(i, radius) / FIT_MARGIN
        ok = True
        for pts in offsets:
            hidden = 0
            for dx, dy in pts:
                sx, sy = 640 - dx * ppu, 360 + dy * ppu
                if not (clear[0] <= sx <= clear[2] and clear[1] <= sy <= clear[3]) or any(
                        x0 <= sx <= x1 and y0 <= sy <= y1 for x0, y0, x1, y1 in cover):
                    hidden += 1
            if hidden > FOLLOW_HIDDEN * len(pts):
                ok = False
                break
        if ok:
            return last - i, ZOOM_LADDER[i], ppu_at(i, radius)
    return 0, ZOOM_LADDER[last], ppu_at(last, radius)


def frame(box, radius, clear):
    """(wheel steps in from the widest, step fraction, goto x, goto y) that put `box` (x0, x1, y0,
    y1 in system space) in the middle of the screen area `clear` with FIT_MARGIN to spare."""
    last = len(ZOOM_LADDER) - 1
    cx0, cy0, cx1, cy1 = clear
    w, h = max(box[1] - box[0], 1.0) * FIT_MARGIN, max(box[3] - box[2], 1.0) * FIT_MARGIN
    ppu = min((cx1 - cx0) / w, (cy1 - cy0) / h)              # the most pixels per unit that fit
    need = 360.0 / (VIEW_K * radius * ppu)
    i = next((i for i, v in enumerate(ZOOM_LADDER) if v >= need), last)
    ppu = ppu_at(i, radius)
    # The box's middle goes to the clear area's middle; the camera looks at the screen's middle.
    mx, my = (box[0] + box[1]) / 2, (box[2] + box[3]) / 2
    sx, sy = (cx0 + cx1) / 2, (cy0 + cy1) / 2
    gx, gy = mx + (sx - 640) / ppu, my + (360 - sy) / ppu
    return last - i, ZOOM_LADDER[i], round(gx * 10), round(gy * 10)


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
    system (the record mod's camera defines; see record_defines()), framed on the box the fight is
    in (--fit: measured first by measure_fit(), given, or the whole system).
    Nothing in script or the console moves the camera to a chosen system, so the script drives the
    game's own interface: `play <country id>` in the console (the id read from a gamestate dump
    written at setup), a right-click on that side's first fleet in the outliner (go to it), a tap of
    a pan key (going to a fleet follows it, and a followed fleet overrides the next command), wheel
    steps in, then `goto`, which puts the camera on a point of the system. With --camera follow the
    tap and `goto` are left out, so the camera keeps following the fleet. The setup event also clears
    every other fleet of the galaxy (starbases excepted), so nothing else fights. The approach runs
    at the speed the game unpauses at; when the first fleet enters combat the game is set to --speed
    and ffmpeg starts filming the harness display; it stops a few days after no fleet is in combat
    any more. With the interface on, that side's first fleet is selected, so its window and combat
    figures are in the film, the window cut to --ship-rows ships (combat_view_gui()).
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
        files['common/defines/zz_battle_lab_record.txt'] = record_defines()
        cover = []
        if not args.no_gui:
            files['interface/combat_view.gui'], cut = combat_view_gui(args.ship_rows)
            cover = gui_cover(cut)
        for rel, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(mod, rel)), exist_ok=True)
            open(os.path.join(mod, rel), 'w').write(text)
        video = os.path.join(out, '%s.mp4' % (re.sub(r'[^\w.-]+', '_', b['name']).strip('_') or 'battle%d' % bi))
        names = [s['name'] for s in inst['sides']]
        play = args.play or names[0]
        if play not in names:
            sys.exit('battle_lab: battle %s has no side %s (sides: %s)' % (b['name'], play, ', '.join(names)))
        ck = inst['sides'][names.index(play)]['country']
        followed = inst['sides'][names.index(play)]['fleets'][0]
        follow = args.camera == 'follow'
        box = offsets = None
        if args.fit == 'auto':
            days = args.fit_days or [max(1, round(scn.get('days', 120) * f)) for f in (0.25, 0.5, 0.9)]
            samples = measure_fit(mod, inst, days, out)
            box = fixed_box(samples)
            if box:
                print('%s: the fight is in --camera fixed --fit %.0f,%.0f,%.0f,%.0f'
                      % ((b['name'],) + box), flush=True)
            for s in inst['sides']:
                offs = follow_offsets(samples, s['fleets'][0])
                if offs:
                    rel = fixed_box([{'': o} for o in offs])
                    print('%s: following %s, the fight is in --camera follow --fit %.0f,%.0f,%.0f,%.0f'
                          % ((b['name'], s['name']) + rel), flush=True)
                if s['fleets'][0] == followed:
                    offsets = offs or None
        elif args.fit != 'whole':
            box = tuple(float(v) for v in args.fit.split(','))
            if len(box) != 4:
                sys.exit('battle_lab: --fit takes auto, whole or X0,X1,Y0,Y1')
            # With --camera follow the box is relative to the followed fleet: its edges must show.
            offsets = [[(box[i], box[j]) for i in (0, 1) for j in (2, 3)]
                       + [((box[0] + box[1]) / 2, box[j]) for j in (2, 3)]
                       + [(box[i], (box[2] + box[3]) / 2) for i in (0, 1)]]
        if args.fit_only:
            continue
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
            setup = open(DUMP, encoding='utf-8', errors='replace').read()
            radius = (battle_system(setup, inst['key']) or (None, None))[1]
            last = len(ZOOM_LADDER) - 1
            clicks, frac, gx, gy = 0, ZOOM_LADDER[-1], 0, 0
            if follow and offsets and radius:
                clicks, frac, _ = follow_frame(offsets, radius, cover)
            elif not follow and box and radius:
                clicks, frac, gx, gy = frame(box, radius, CLEAR_NOGUI if args.no_gui else CLEAR_GUI)
            if args.zoom:
                clicks = max(0, min(last, clicks + args.zoom))
                frac = ZOOM_LADDER[last - clicks]
            print('%s: system radius %s, %d zoom steps in (fraction %.3f, %.2f px a unit), %s' % (
                b['name'], radius, clicks, frac, ppu_at(last - clicks, radius) if radius else 0,
                'following %s' % followed if follow else 'camera at goto %d %d' % (gx, gy)), flush=True)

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
            # system at the widest zoom (FOCUS_START_ZOOM_STEP) and follows the fleet: the camera
            # keeps the mean of its ships in the screen's middle, through zooming and combat.
            x('mousemove', 1110, 245)
            x('click', 3)
            time.sleep(2)
            if not follow:
                x('keydown', 'Up')                  # a pan ends the follow
                time.sleep(0.3)
                x('keyup', 'Up')
                console('goto 0 0')
            # Zoom in (the camera eases to each step, so wait before going on), then, for a fixed
            # camera, put the fight where the view is clear.
            x('mousemove', 640, 360)
            time.sleep(0.5)
            for _ in range(clicks):
                x('click', 4)                       # wheel steps sent at once are partly lost
                time.sleep(0.3)
            time.sleep(3)
            if not follow:
                console('goto %d %d' % (gx, gy))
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
            x('key', 'space')                       # unpause, at whatever speed the game is at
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
                        for _ in range(4):
                            x('key', 'minus')
                        for _ in range(SPEED_UP[args.speed]):
                            x('key', 'plus')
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
    ap.add_argument('--speed', choices=list(SPEED_UP), default='slowest',
                    help='game speed while filming (default slowest, about 0.7 days a second)')
    ap.add_argument('--camera', choices=['fixed', 'follow'], default='fixed',
                    help='hold the camera on the fight\'s box (default), or follow the played side\'s '
                         'first fleet')
    ap.add_argument('--fit', default='auto', metavar='auto|whole|X0,X1,Y0,Y1',
                    help='zoom so this box of system space shows: relative to the followed fleet\'s '
                         'ships\' mean with --camera follow, else with the star at 0,0; auto (default) '
                         'measures it first from headless runs of the battle; whole shows the whole system')
    ap.add_argument('--ship-rows', type=int, default=2,
                    help='ships the Fleet Combat window lists per side (default 2; vanilla shows about 4)')
    ap.add_argument('--fit-days', type=lambda v: [int(d) for d in v.split(',')], metavar='D,D,...',
                    help='sample days for --fit auto (default 25%%, 50%% and 90%% of the scenario days)')
    ap.add_argument('--fit-only', action='store_true',
                    help='with --fit auto: measure and print the box, no film')
    ap.add_argument('--zoom', type=int, default=0,
                    help='wheel steps further in (negative: out) than --fit chose; one step is 8%%')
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
