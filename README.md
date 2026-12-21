# Enigmatic Engineering

Shane's personal Stellaris mod (supports v4.0.23). Changes apply to human players only unless
marked **AI too**.

## Regenerated files

Some files are same-named copies of vanilla files with edits applied by a script. Rerun the
script after a game update, or the copy keeps the old vanilla text:

| Script | Writes |
|---|---|
| `tools/make_player_empire_modifier.py` | `common/static_modifiers/00_static_modifiers.txt` |
| `tools/make_subjugation_cb.py` | `common/casus_belli/00_casus_belli.txt` |
| `tools/make_emperor_conquest.py` | `common/war_goals/00_war_goals.txt` |
| `tools/make_horror_stabilized.py` | `events/situation_events.txt` |
| `tools/make_divination_fixes.py` | `events/overlord_enclaves_events.txt` |
| `tools/make_commander_traits.py` | `common/traits/00_generic_leader_traits.txt`, `common/traits/00_admiral_traits.txt` |
| `tools/make_megastructure_caps.py` | `common/technology/00_megastructures.txt`, `common/megastructures/*` |
| `tools/make_automation_tiers.py` | `common/buildings/enigmatic_nanite_automation.txt` |
| `tools/make_gestalt_trade.py` | `common/diplomatic_actions/00_actions.txt`, `common/federation_types/00_federation_types.txt`, `common/policies/00_policies.txt`, `common/traditions/00_logistics.txt` |
| `tools/make_civic_copy.py` | `common/scripted_effects/enigmatic_civic_copy_effects.txt` (not a vanilla copy: one check per vanilla civic) |
| `tools/make_node_trait_cleanup.py` | `common/scripted_effects/enigmatic_node_trait_effects.txt` (not a vanilla copy: one removal per non-councilor leader trait) |
| `tools/make_tech_tiers.py` | `localisation/english/replace/enigmatic_tech_tiers_l_english.yml` (not a vanilla copy: every tech name with its tier, and the Research Record text), `common/scripted_effects/enigmatic_tech_tier_effects.txt` (one check per tech) |
| `tools/make_nanite_locator_cdf.py` | `common/scripted_effects/enigmatic_nanite_locator_cdf.txt` (not a vanilla copy: the chance a Nanotech Deposit has finished growing after so many pulses, for the Nanite Harvester site search) |
| `tools/make_nanite_pulse.py` | `events/machine_age_events_2.txt` |
| `tools/make_fe_building_grant.py` | `common/scripted_effects/zz_enigmatic_fe_building_grant.txt` (vanilla's `grant_random_fe_building` only, overriding it by key) |
| `tools/make_fe_building_keep.py` | `common/buildings/zzz_enigmatic_fe_building_keep.txt` (every tech-gated fallen-empire building, from vanilla or from `zz_fallen_empire_buildings.txt` where the mod overrides it, and the unity buildings' conversion between owner types; rerun after editing that file too) |
| `tools/make_system_query.py` | `common/scripted_effects/enigmatic_system_query_sums.txt`, `common/scripted_loc/enigmatic_system_query_resources_loc.txt`, `localisation/english/enigmatic_system_query_resources_l_english.yml` (not vanilla copies: one line per resource for the single-system report) |
| `tools/make_sticky_repeatables.py` | `common/technology/00_phys_tech_repeatable.txt`, `00_soc_tech_repeatable.txt`, `00_eng_tech_repeatable.txt`, `common/scripted_effects/enigmatic_sticky_repeatable_effects.txt`; edits `common/technology/00_megastructures.txt` in place, so run it after `make_megastructure_caps.py`. Given the Giga fork's path as a third argument it also edits Giga's ordinary repeatables there and writes Giga's own event, effect and on_action for them |

`tools/tech_path.py` writes no mod file: it computes the cheapest vanilla research path to a set of
techs, and produced `docs/tech-path-mega-engineering.md`.

The `sba_*` files are the Ideal System Locator 1.09 (Workshop 3243319558, by its own author),
folded in verbatim at its own paths (English only) and then edited where marked ENIGMATIC. Keep
the Workshop item out of the playset: loaded after this mod, its same-named files would replace
the edited ones.

`interface/assign_trait_view.gui` and `common/sector_types/00_core.txt` are hand copies of
vanilla's files (4.0.23) with their edits marked ENIGMATIC; recopy them after an update.

## Binary patch

`tools/patch_sector_spacing.py` edits the game binary itself, not the mod: it removes Create
Sector's 4-jump spacing between sector capitals, a hardcoded literal no script can reach. Steam
restores the original binary on every game update or file verification, so rerun it then
(`--check` reports the state, `--revert` undoes it; the game must be closed). It refuses a binary
whose bytes it does not recognise. The patch applies to AI empires too, and in multiplayer every
player needs the same binary.

`tools/patch_tech_card_refresh.py` (same flags, same caveats) makes the technology screen show
the level actually being researched. The screen rebuilds a card's name and level only when the
area's tech changes, so a repeatable auto-research picks again keeps the previous numeral until
the save is reloaded; the patch rebuilds the card on every update. Display only: AI empires and
multiplayer games are unaffected.

`tools/patch_artillery_kite.py` (same flags, same caveats; needs `as` and `ld` to assemble
`tools/patch_artillery_kite.s`) makes every ship whose behaviour attacks with
`maintain_distance` (artillery and carrier computers) target the
nearest hostile ship, run from it while it is within the ship's preferred range, and close in at
full speed when no hostile is. Vanilla picks the target by size, evasion and a large random factor
and retreats only once the target is inside 55% of the range, advancing between that and the
range. Ships move the way they face, so a ship running away cannot fire weapons with a firing arc
(energy torpedoes, every XL weapon) until it turns back. **AI too.** Measured with `tools/battle_lab/kite/probe.py` (10 energy
torpedo frigates against 20 T1 autocannon corvettes slowed to −30% speed, 6 battles a day sampled):
from day 9 the nearest corvette stayed 90–113 from the frigates (torpedo range 120) against 51–55
unpatched, and no frigate was lost by day 20 against 3–4 unpatched. A frigate's main target was
the nearest corvette or one within 7% of its distance (the engine's ×1.1 bonus for keeping a
target).

`tools/patch_release_at_war.py` (same flags, same caveats) lets a human player release vassals
while at war. "Must be at peace to release vassals." is an engine check in
`CCountry::CanCreateVassal`, which the Release Vassal button and the release command both go
through; the game rule `can_release_vassal` has no war test to edit. The patch skips that one
check for a human-controlled country and leaves every other release rule alone. **Human only:**
AI empires still need peace. In multiplayer every player needs the same binary. Tested under gdb
on a 2259 save at war (calling the check for every sector of a country at war): unpatched, all
four of the player's non-core sectors were refused; patched, all four were allowed, the core
still refused, and the 14 AI sectors' verdicts were unchanged. One was then released mid-war; the
game ran on, and the new vassal was not drawn into the war.

`common/technology/00_fallen_empire_tech.txt` is a hand-edited copy of the 2025 vanilla file
and has no script, so it is out of date with vanilla. For example, current vanilla
`tech_fe_assembly_1` has a robomodding prerequisite that this copy lacks.

## Testing in-game

`tools/ingame.sh <save> [console command]...` loads a save in a private game instance, runs the
commands once it has loaded, prints every `log` effect line (tagged with the game date) and the
`error.log` lines written meanwhile, then kills the game. About a minute a run, with no clicks.
Assertions are console effects that log:

```bash
tools/ingame.sh korinthsupervisors10_-299008119/2290.04.05post2.sav 'event enigmatic.11' \
  'effect every_subject = { if = { limit = { is_gestalt = yes is_machine_empire = no } log = "hybrid [This.GetName]" } }'
```

**The game writes each distinct `log` text once per session** (tried: five `log` calls, three
distinct texts, three lines), so a repeated line such as `log = "councilor"` silently vanishes after
its first use. Put something unique in every line, such as `[This.GetName]`, or read the dump.

`STELLARIS_WITHOUT_MODS="mod/ugc_<id>.mod ..."` leaves those entries of the real playset out of
the run. A console `effect` that reads variables logs "Variable … is not set" for each read even
when the variable is set and the value read is right; the same effect run from an event logs
nothing (tried 2026-12-15; presumably the console evaluates the effect once for its tooltip
first). Fire an event when error.log matters.

`fast_forward <days>` passes time synchronously, so day-delayed events can be tested in the same
run. `--dump` also writes the whole gamestate as text (46 MB for a 2290 save; read it with
`tools/pdx_script.py`), `--shot FILE` screenshots the game, `--keep` leaves it running.

`tools/ingame.sh --new [console command]...` starts a new game instead of loading a save (about
40 s to the first command). It is the game's own `-quick` start: the player gets a random empire
in a galaxy made from the harness profile's `galaxy_config_sp` and the game's defaults (medium,
elliptical, 9 empires, 2 fallen empires, grand admiral, when tried), and the commands run on
2200.01.01, paused. Every run is a different galaxy. `STELLARIS_ARGS` adds to the game's
command line.

It uses its own user directory (`~/.local/share/Paradox Interactive/Stellaris-harness`), so the
real profile's settings, saves and continue button are untouched, and it points that profile's mod
at the checkout the script sits in (or `$STELLARIS_MOD`), so a worktree tests its own branch
without switching the one the real game loads. `STELLARIS_EXTRA_MODS=<dir>[:<dir>...]` loads
more mods after the playset's, in that order, each from its own `descriptor.mod` (used to test
the Gigastructures backport beside this mod). It renders in an invisible Xvfb on the NVIDIA card
through VirtualGL's `vglrun` when both are installed (system.log then shows `OpenGL Version: 4.6.0
NVIDIA`; ~40–50 s a run), otherwise in a Xephyr window with software rendering.

What the script relies on, from the 4.0.23 binary (`RunGame`, `CFrontEndIdler::UpdateInternal`,
`CInGameIdler::RestoreDeviceObjects`) and tried:

- `-igc=<command>` queues a console command; the queue runs once a loaded game starts rendering,
  still paused on the save's date. `-overnight` queues `overnight` and `game_paused false` the same way.
- `-quick` with no argument sets `g_bQuickStart` and no save, and the front end then makes a human
  player and a random empire design and starts a new game; `-igc` commands run in it as in a
  loaded one.
- `--continuelastsave` needs two dashes (one dash leaves the game at the main menu). It loads
  `continue_game.json`'s `title` (relative to the user directory, no `.sav`), which the game
  rewrites to point at every save or dump it writes.
- `-userdir=<dir>` moves everything the game writes; the playset is that directory's
  `dlc_load.json` and `mod/*.mod`; the launcher is not involved.
- The game ignores SIGTERM while a game is loaded; the script follows it with SIGKILL.
- `debug_dumpgamestate <x>` writes `save games/dump_<x>.sav.txt` in the user directory. Only the
  last one of a session survives: `debug_dumpgamestate t0` followed later by `--dump` left only
  `dump_harness`. To compare two moments, run twice.
- Unused so far: `commands_at_date.txt` (read through the VFS when the game state is created;
  statements `<date> = "<command>"`, run on day ticks, not in multiplayer), `-quick=<save>`,
  the `run <file>` and `effect_file` console commands (a bare file name in the user directory
  was not found).
- `-rng_seed=<n>` does not make a run repeatable: two `--new` runs with the same seed made
  different galaxies and different battle results (2026-12-18).

## Battle lab

`tools/battle_lab.py <scenario.json>` fights ship designs against each other in a new game with
this mod loaded and prints who won each battle, every side's ships left and lost, and its ship
count over time. The scenario format is in the script's docstring; `tools/battle_lab/example.json`
runs one with `tools/battle_lab/example_designs.txt`. A scenario lists battles; each has a system
filter (star class, nebula or not, planet count, or any system trigger), two or more sides, and
`repeat` for copies. A side has fleets (design, count, distance and angle from the star, stance,
an admiral with skill and traits), ship bonuses as `modifiers` (any modifier keys) and `techs`
(given that many times, so repeatables stack), and `retreat`.

```bash
tools/battle_lab.py tools/battle_lab/example.json    # results in tools/battle_lab/example.out/
```

All battles of a scenario share one game, so a run takes about a minute however many there are,
and copies of a battle are how to measure its spread: **combat is not repeatable** (20 T2 against
20 T1 autocannon corvettes, to the death, left 15, 14, 13 and 13 T2 ships in four copies).
Battles 300 apart in the examples were decided by day 20. Output: `<scenario>.out/` holds
`results.json`, the gamestate dump and the harness log, and the generated mod.

How a battle is set up, and why:

- **Every side is a country of its own**, of type `battle_lab` (or `battle_lab_last_stand`
  for `"retreat": false`), created on day one. The type has no AI, so nothing orders a fleet
  away or splits it, and no difficulty bonuses. Its only modifier is the side's own (the script
  warns about any other), and its 31 techs are the starting ones made for every new country,
  none with a modifier (checked 2026-12-18), so a side's ships get exactly the scenario's
  bonuses. The setup is one generated event (`battle_lab.1`), not console effects.
- **Hostility is set per pair** with `set_faction_hostility`, so a side fights only the other
  sides of its own battle: its relations show `hostile=yes` to those and to no one else. Three
  sides each fight both others.
- **`retreat: true` is a normal empire's ship disengagement, done by the engine:** a beaten fleet
  either emergency-jumped out (MIA) or hopped by hyperlane to a neighbouring system, with no AI
  running. Both count as leaving the field. `retreat: false` fights to the last ship.
- **A battle's system** is empty: no starbase, no fleet of any kind, no owned planet. Star classes
  bring their system effects (a pulsar's or neutron star's, for instance). A fleet's position is a
  distance and an angle (degrees) from the star; ships form up around it.
- **Losses** come from each country's relations: `killed_ships` there counts its own ships
  destroyed by that country, and survives the fleet's deletion. The dump holds no combat reports.
- **The timeline** is `battle_lab.2` logging each side's ship count every `interval` days. A
  variable in a log text (`[This.bl_n]`) is written out from an event; the tick count in each
  line keeps it distinct, since the game writes a given log text once.

Reading a result: **winner** is the only side with ships left in the system that is not MIA.
**Unresolved** means two sides are still there (frigates with the since-removed cowardly
artillery computer against corvettes, both to the death inside a nebula, were still in combat at day 60). A side whose first count is short of its ships has a
wrong design name; the script warns about it, and error.log shows `invalid design for
create_ship`. The harness exits 0 even when the game crashed, so the script compares the crash
folder before and after and exits 1 on a new crash (untested: no run has crashed yet).

Designs are global ship designs (`ship_design = { ... }`, `is_event_design = yes` in the
examples) using any component template this mod or the game defines. The test content (country
types, modifiers, designs, the event) is a mod generated into the output directory and loaded
after this one through `STELLARIS_EXTRA_MODS`, so it never becomes part of the mod. A new game
uses `galaxy_config_sp` from the harness profile, so a filter that is rare in that galaxy (a
black hole, a nebula) may match no free system; the script then reports it.

`STELLARIS_GAME=<dir>` runs another copy of the game, such as one with a test patch applied. The
game refuses symlinked files ("symlinks are forbidden"), so make the copy with hard links and give
it a binary of its own: `cp -al <steam>/Stellaris <dir> && rm <dir>/stellaris && cp
<steam>/Stellaris/stellaris <dir>/` (removing the link first keeps a patch off Steam's binary).

### Watching ships move

`tools/battle_lab/kite/probe.py <scenario.json> --side NAME --range R [--at D,D,...]` reads ship
positions, facing and main targets from gamestate dumps on the sample days and prints, per day,
how far side NAME's ships keep the nearest enemy, how often their target is the nearest, and
whether they face away from it inside range R and toward it outside. Only the last of several
`debug_dumpgamestate` in one command sequence is written, so it starts one game per sample day
(about a minute each). `tools/battle_lab/kite/` also holds the kiting scenarios and designs.

### Filming a battle

`tools/battle_lab.py <scenario.json> --record [BATTLE...]` films one copy of each named battle
(all of them with no name) into `<scenario>.out/<battle>.mp4`, each in a game of its own, instead
of measuring. A film starts when the first fleet enters combat and stops three days after no fleet
is in combat any more; it then prints each side's ships left. About a minute to start the game,
then 15–35 s of film for the example battles, plus the fit runs below (a minute or more each).

```bash
tools/battle_lab.py tools/battle_lab/example.json --record "T2 vs T1 autocannon corvettes, to the death"
```

The game is played as one side of the battle (`--play SIDE`, default the first), so the other
sides show as hostile, and the camera looks straight down on the battle's system. With the
interface on, that side's first fleet is selected, so its Fleet Combat window (both sides' ships,
damage output) is in the film. The film's own interface mod shortens that window to each fleet's
name and `--ship-rows N` ships (default 2; vanilla shows about four under an empty admiral
portrait), so it covers the bottom-left 540 by 300 pixels instead of 540 by 510.

A battle whose scenario names no `star_class` is fought at a yellow star (`sc_g`), or at any free
star if no yellow one is free; this holds for measuring too. A star class can carry a combat
modifier on 4.0.23 (pulsars `ship_shield_reduction = 1`, neutron stars halve speed, black holes
change disengagement), and dim red stars and black holes film badly.

The film is framed on the fight, not the star. With `--camera fixed` (default) the box of system space the ships are in goes in
the middle of the clear part of the screen (right of the Fleet Combat window, or the whole screen
without the interface), zoomed in as far as it fits with 10% to spare. `--fit auto` (default)
measures the box first: it runs the battle headless, one game per sample day (`--fit-days
D,D,...`, default 25%, 50% and 90% of the scenario's days), and takes the union of the boxes,
each leaving out the outermost 1% of ships on every side so stragglers do not set the frame. It
prints the box as a `--fit X0,X1,Y0,Y1` (system units, the star at 0,0), which can be given
instead; `--fit whole` shows the whole system centred on the star. `--fit-only` measures and
prints without filming, which is how to give two films the same frame: measure both, then film
both with the union. Positions compare between games because each side spawns at the same
distance and angle from the star; each sample day is a new game, so a film's battle can still
spread further than the samples did. `--zoom N` is N steps further in (negative: out) than the
fit chose; a step is 8%.

`--camera follow` follows the played side's first fleet instead: the camera keeps the mean of
its ships in the screen's middle, through zooming and combat, still looking straight down. The
fit then measures every ship's offset from that mean and zooms in as far as leaves at most 2% of
them off screen or under the interface in every sample (also printed per side, as a `--fit`
relative to the fleet). It suits a fight that travels; a fight that stays put frames tighter
fixed, because the fleet's mean sits in the middle of it and the Fleet Combat window covers the
bottom-left quarter around it. In the 400-a-side kite battle (`kite/close400.json`), following
either fleet gave 1.4–2.1 px a system unit and the fixed frame 2.8.
`--speed slowest|slow|normal|fast|fastest` the game speed while filming (default slowest, about
0.7 days a second against 2.3 at normal), `--no-gui` hides the
interface (the console's `nogui`, and then no fleet window), `--max-seconds` caps a film and the
wait for combat (default 180).

How it works, all tried on 4.0.23:

- **The view is the record mod's camera defines**: `NCamera` `SYSTEM_MIN_PITCH` and
  `SYSTEM_MAX_PITCH` both 89 (the system camera's pitch is set to their mean on entering a
  system and clamped between them, so this is top-down at every zoom; 90 would make the view
  direction the up vector).
- **Zoom is a ladder of 48 steps** instead of vanilla's 7. A system zoom step is a fraction of the
  system's outer radius (`CGameCamera::RecalcSystemZoomStepArray` multiplies
  `ZOOM_STEPS_SYSTEM_PERCENTAGES` by it and by `SYSTEM_SPACE_SCALE_MULT`), so the same step frames
  every system differently, and vanilla's steps are 1.5–4 times apart. The record mod's steps are
  0.025, 0.05, then 8% apart from 0.1 to 3.0; `ENTER_SYSTEM_ZOOM_STEP` and `FOCUS_START_ZOOM_STEP`
  are the widest. `PLANET_SCALE_SYSTEM` (read by step index; `CPlanet::CalcCurrentEntityScale`
  logs an error when its length differs), `ZOOM_STEPS_SHOW_FLEET_HEALTH_BARS` and
  `SYSTEM_LINE_ALPHA_FADE_STEP` are generated to match. Measured against the dump's orbit radii,
  the visible half-height is 0.3226 × step × outer radius system units (the camera height times
  tan of half the 35° field of view), so the script, which reads the outer radius from the setup
  dump, counts the wheel steps in from the widest one. Each step is one wheel click, none lost
  when spaced 0.3 s apart, but the camera eases to it over a few seconds.
- **The fit is measured from dumps.** A ship's `coordinate` in the gamestate has `origin=<system>`
  and system-space x/y with the star at 0,0; x grows to the screen's left and y to its bottom. The `distance` trigger is no help: in ship scope it
  is false for any bounds (`min_distance >= 0` included), with nothing in error.log.
- **The camera is moved by driving the game's own interface.** Neither vanilla script nor the
  console can send the camera to a chosen system. So the setup commands also write a gamestate
  dump, from which the script reads the side's country id; it types `play <id>` into the console
  (the backquote key opens it; `play` accepts a `playable = no` country), right-clicks the side's
  first fleet in the outliner ("go to", which enters its system), taps the Up key, and types
  `goto`. `goto x y` is `CGameCamera::ResetPosition(x, 0, y)` in the current view, in render
  units (ten to a system unit; +x is the screen's left, +y its bottom), so in a system `goto 0 0`
  puts the camera on the star, but only once the tap has ended the follow that going to a fleet
  starts; while followed, the fleet wins. A followed fleet's camera point is the mean of its
  ships (checked against a planet on screen); the fleet's own `coordinate` in a dump is no use,
  as in combat it stays where it was (both fleets of a battle showed the same one).
- **The Fleet Combat window is `interface/combat_view.gui`**, copied from the game and edited by
  `combat_view_gui()`. A fleet's ships are rows of the fleet entry's own `ships_list` (51 px
  apart), and the game sizes the entry to hold them, so shortening the entry does nothing; the
  list moves up under the name line instead, and the portrait, orders and Retreat button move out
  of the entry, which clips them. The window is anchored at its bottom, so shortening the lists
  and the window by the same amount frees the screen above it.
- **`overnight` is not used.** Its combat-seeking camera (`g_bCameraSearchForCombat`, the
  `Camera.SearchForCombat` tweakable, which is not a console command) focuses on the fighting
  fleet's own coordinate every frame, which pulls the view off the star. It has no off switch.
  `battle_lab.3` still deletes every fleet of every other country except starbases, so nothing
  else in the galaxy fights.
- **The approach runs at whatever speed the game unpauses at, unfilmed.** That is not always
  Normal: a `-quick` game came up at Fastest. `battle_lab.4` logs every side's ships and fleets in
  combat each day; when the first fleet is in combat the script presses `-` four times, which
  ends on Slowest from any speed, then `+` once per step up to `--speed`, and starts ffmpeg.
- **Frames come from the harness's Xvfb display** (`ffmpeg -f x11grab`, cursor not drawn). The
  game redraws without any input once it is running. The first second or two of the game itself
  is a stale loading-screen frame, which a film never includes.
- Input sent right after the game starts is partly lost, and so are wheel steps sent back to
  back; the script waits a second first and spaces them out. The pointer then rests on the
  outliner, away from the screen edges, which scroll the map.

## Disassembly

`disasm/` (gitignored) holds `stellaris-4.0.23.asm`, the game binary's disassembly, for answering
engine questions no script or log covers. Names in it are mangled; `nm -C` gives the demangled
symbol table. Regenerate it after a game update (takes about a minute, ~450 MB):

```bash
objdump -d --no-show-raw-insn ~/.local/share/Steam/steamapps/common/Stellaris/stellaris > disasm/stellaris-<version>.asm
```

## Changelog

### 2026-12-21

- **Pops stuck as Primitives or in assimilation rejoin the ordinary strata** (all empires, AI
  too; `enigmatic.16` on the monthly country pulse, `enigmatic.17` per pop group). Both categories
  are locked (`can_change_category = no`), and a job can only move a pop out of a locked category
  by demoting it, which no vanilla job does for these two. So Xeno-Wards ("Primitives" from a
  xenophile Fallen Empire's preserve) whose owner is no longer a xenophile with a Xeno Preserve,
  and assimilation pops whose species no longer has Assimilation rights (assimilation finished,
  or the planet changed hands), sat unemployed forever, paying upkeep. Each month they move to the
  category vanilla's neural-chip release uses: civilian in a regular empire (from there slaves
  go on to slave work), bio-trophy under a Rogue Servitor (they fill Organic Sanctuary jobs),
  wilderness heart strata in a wilderness empire. Another gestalt makes a pop a maintenance drone
  only if it could be a drone: a machine empire's machines (and a Driven Assimilator's cyborgs),
  a hive's Hive Mind species. Any other pop in a gestalt is left alone, as vanilla removes it.
  A Fallen Empire's own preserve keeps its Xeno-Wards.

### 2026-12-20

- **A Galactic Emperor may declare a Claims war on a member of the Imperium** (human only).
  Vanilla hides the Conquest war goal whenever the Emperor targets a member, so once the Emperor
  also claims every inhabited system of that member (which rules out Subjugation and Tribute),
  Declare War has no war goal left and stays greyed out. Pax Galactica still forbids the war.

### 2026-12-19

- **Release vassals while at war** (binary patch, `tools/patch_release_at_war.py`; see
  "Binary patch"; human only). The Release Vassal button no longer requires peace for the player.

### 2026-12-18

- **Cowardly artillery computers removed,** with their ship behaviour: the artillery patch below
  supersedes them. **Start a new game:** in a game saved with them, every design that used one
  loads with no combat computer at all (tried on a 2304 save: 139 designs, 836 ships).
- **Artillery kites the nearest enemy** (binary patch, `tools/patch_artillery_kite.py`; see
  "Binary patch"; AI too). Artillery and carrier computers now target the
  nearest hostile, run from it while it is in range and close in when nothing is. In a battle
  lab test, energy torpedo frigates kept slightly slower autocannon corvettes at about twice the
  distance and lost no ships.
- **The technology screen shows the right level of a repeatable picked again** (binary patch,
  `tools/patch_tech_card_refresh.py`; see "Binary patch"). When auto-research picked the same
  repeatable after finishing a level, its card kept the old numeral (Interstellar Assembly V
  while VI was being researched), although the progress, cost and research itself were right.
  A Stellaris display cache, made common by sticky repeatables.

### 2026-12-17

- **Auto-research sticks to a repeatable.** In each area (physics, society, engineering), the
  repeatable technology you researched last is always among the options, and auto-research
  always picks it, ahead of new technologies. Picking a technology by hand still works:
  auto-research only chooses for an idle area, so it goes back to the repeatable afterwards.
  To switch, research a different repeatable of that area once; nothing turns it off
  otherwise. Covers vanilla's repeatables, the capped ones too (a maxed one is simply no
  longer offered, so the area goes back to normal picks), this mod's eight repeatable wonder
  techs, and (in the Giga fork, branch `sticky-repeatables`) Giga's six ordinary repeatables;
  the event-driven ones (L-Cluster clue, Cosmogenesis Thesis, Giga's Blokkat and EAWAF techs)
  are left as they were. Any repeatable auto-research picks
  on its own also becomes the sticky one, a first level included (a wonder's unlock, say):
  Stellaris raises every auto-research weight below 1 up to 1, so no script can keep
  auto-research off repeatables it was not told to take.
- **Gestalts can get the fallen-empire trade building. AI too.** The Galactic Commerce Hub
  (and its Interstellar Commerce Nexus upgrade) was never offered to gestalt empires. Now it can
  come up in their research (`tech_fe_market_1`, same conditions as for everyone else) and as an
  Ancient Relics / Biogenesis building reward. For a gestalt its jobs are logistics drones in
  place of traders, as vanilla's job script already provides.
- **Gestalt trade designations. AI too.** Hive minds and machine intelligences get a
  Logistics Capital, Logistics Station (habitat) and Logistics Ring World, their versions of
  the Trade Capital, Trade Station and Commercial Ring World that vanilla offers only to
  regular empires. Each is the gestalt counterpart of the vanilla one, the way vanilla
  pairs the farming habitat with a gestalt copy: +20% trade output for the habitat and ring
  world (logistics drones count as traders in the automatic choice). The trade capitals
  keep the hive or machine capital's bonuses but swap its +10% to all job output for +15%
  trade, as vanilla's does; the machine one keeps the remaining +5% to all jobs, its stand-in
  for the Adaptability finisher, which vanilla's trade capital also keeps. Like vanilla's, a trade capital is only ever chosen by hand, and an AI
  needs 25 years and 5 planets first.
- **Fallen-empire buildings survive a zone change. AI too.** On a conquered fallen-empire
  planet, replacing a district's zone (Urban Expansion to Research, say) demolished every
  fallen-empire building in it, even one the new zone accepts, such as an FE lab in a
  research zone: the game re-checks each moved building's requirements, and an empire
  without the building's tech or schematic fails them. A planet that already has the
  building now passes. Buildings the new zone does not accept are still removed, and
  building a new copy still needs the tech or a schematic.
- **Conquered fallen-empire unity buildings convert instead of vanishing. AI too.** The
  Fallen Empire's temple, its administration building and their machine and hive versions
  (both tiers) already turn into one another when a planet changes hands, but only into one
  whose tech or schematic the new owner has; otherwise the building was demolished, so a
  machine empire taking the spiritualist capital lost both its temples. Each now becomes
  the version for the new owner's type, keeping its tier: administration for a regular
  empire, temple for a spiritualist one, machine or hive for a gestalt.
- **Ideal System Locator: report on one system. Human players.** Open any star or uncolonized
  body of a system we own and take its **Assess This System** decision for a report on that
  system:
  - Arc Furnace: whether one can go here, and the base output of the mining deposits on the
    bodies it would boost. With Nanotech, also their nanites now and once fully grown.
  - Dyson Swarm: whether one can go here, and the base output of the star's deposits.
  - Nanite Harvester (machine empires, as in the search): nanites once fully grown, and the
    expected and best-case years.
  - Habitat: districts by type.
  - Ice Mining Station (Hydrocentric or aquatic empires): how many sea expansions it supports.
  - Quantum Catapult: only where one could be built, with its distance from the capital.

  Like the searches, figures are base deposit output, before any modifier, the structures' own
  included. Trade deposits are left out, because nothing collects them. The engine offers
  decisions only on planets in systems we own, so systems outside our borders cannot be
  assessed. The locator's menu now mentions the decision.

- **A colony taken over mid-colonization now finishes. All empires, AI included.** Vanilla
  completes a colony only if its new owner allows colonization with the colonists' species, so a
  colony conquered (or ceded or released) while still being colonized, e.g. by a Rogue Servitor
  whose new bio-trophies have Colonization Forbidden, grew past 100 pops and stayed "colonizing"
  forever. The colonist rule (`can_colonize_with_species`, in `zz_enigmatic_rules.txt`) now also
  accepts a species while the empire owns such an inherited colony of it. The species' colonization
  setting is unchanged; until that colony finishes, the empire's colony ships may carry it too.
  Fixes existing saves: the stuck colony completes within about a month.

### 2026-12-16

- **With Nanotech, the System Locator's Arc Furnace search puts nanite systems first.** Once the
  Nanotech tradition is adopted, systems whose furnace-boosted bodies already hold nanite mining
  deposits (Nanite Harvester deposits or Nanite Seas) are listed ahead of all others, by the
  monthly nanites those bodies make once every harvester deposit has grown as far as its body's
  size allows (the Nanite Harvester search's model), which a fully upgraded furnace doubles. Each
  such system shows that figure and today's beside its minable bodies, and the search's text
  says why they come first. The rest are still
  ordered by how many bodies the furnace would boost. Without Nanotech the search is unchanged.

- **No limit on Arc Furnaces and Dyson Swarms, and Master Builders removes the build capacity
  limit. Human players only.** Once a player has the Arc Furnace or Dyson Swarm technology, the
  "Boundless Industry" modifier adds 1000 to both counts, so the per-empire limit never binds
  (one per system still applies). With Master Builders, a second modifier adds 1000 megastructure
  build capacity in place of the perk's +1 alone; the perk's description says so. Both arrive at
  the next technology researched or ascension perk picked. In a game already under way, run
  `event enigmatic.14` in the console once to get them at once. They work with Gigastructures too, whose
  own limits read the same modifiers.
- **Nanite Worlds have a Nanite Sea to mine. AI too.** Every Nanite World (the L-Cluster's,
  Cetana's, the Gray Tempest's) gets a deposit a mining station harvests for as many nanites as a
  fully grown Nanite Harvester deposit makes on a body of that size: 3.2 at size 12, 12.8 at 18–20,
  25.6 at 21–24, 51.2 at 25 and up. Station output modifiers apply to it as to the harvester's.
  It replaces the small research-station nanite deposit some of them had. The worlds keep their
  other deposits and stay terraforming candidates; terraforming one away removes its Nanite Sea. In a game already under way, run `event nanites.14` in the console once
  to give the existing Nanite Worlds theirs.
- **Nanite Harvesters grow every three years instead of five. AI too.** With the Nanotech traditions
  finished, each rocky body's deposit in a Nanite Harvester system now grows one stage every
  three years (it was every five), up to the same size-dependent cap. The finisher's tooltip
  says three years, and the Nanite Harvester site search counts three years per stage.

### 2026-12-15

- **The Ideal System Locator is part of this mod**, so remove the Workshop item from the playset.
  Its Nanite Harvester search now ranks systems by what their Nanotech Deposits make once fully
  grown, instead of by how many rocky bodies they have. With Nanotech finished, each body's
  deposit grows a stage every five years while it has a mining station, up to a cap set by its
  size, so a system of size-25 worlds ends up far ahead of one with more but smaller bodies. Each
  listed system shows that final monthly nanite output and how many years after the harvester
  is finished it takes to get there: the expected time (stages past the fourth succeed only half
  the time) and the time if every roll succeeds. Bodies left at a stage by an earlier harvester
  count from that stage, and systems that already have or are building a harvester are left out.

- **Shroudwalker divinations always end (AI too, a vanilla bug fix).** A Sign of the Visitor or
  Locus divination during which no divination event happened ends with "Opaque Veil" (the
  energy refund), but vanilla never closed the situation then: it stayed in the Situation Log at
  full progress for good. It now closes once you answer "Opaque Veil". Separately, Wayward
  Pilgrims marked a divination event as running and never cleared the mark, so Wayward Pilgrims
  and Rogue Shaman could never start again; the Pilgrims chain now clears it when it ends. A
  situation or mark already stuck in a save stays stuck, since the moment that fixes it has
  passed; clear it once from the console:
  `effect remove_country_flag = active_divination_event every_situation = { limit = { is_situation_type = divination_visitors } destroy_situation = this }`
  (use `divination_locus` for a stuck Locus).

- **The Horrific Inverse Mass always stabilizes on a human planet.** If you kept studying (or
  deifying) it past "Threshold to the Void", vanilla's "An End" turns the planet into a black
  hole two times in three (the colony is destroyed), and otherwise gives it Inverse Mass
  Stabilized (+50% unity and research from jobs). On a human-owned planet it is now always
  stabilized, and the option's tooltip says so. This also applies to saves where the black
  hole was already rolled, since the outcome is only applied when "An End" fires. AI planets
  keep vanilla's odds.

- **Nanite Harvesters can be rebuilt where an old one left its deposits.** A harvester that
  disappears without being dismantled, such as with a starbase that is captured or destroyed,
  leaves its Nanotech Deposits behind on every rocky body. Vanilla then refuses a new harvester
  in that system, because it needs a rocky body *without* such a deposit. For human empires it
  now needs only a rocky body. The leftover deposits keep their growth stage, so the new
  harvester's Nanotech-finish growth (every 5 years) carries on from where the old one stopped,
  and its energy upkeep counts those stages as vanilla's does. Still one harvester per starbase
  (the engine refuses a second, built or queued). AI empires keep vanilla's rule.

### 2026-12-13

- **Release vassals from planets near your capital.** Vanilla forbids it twice over: the core
  sector (every system within 4 jumps of the capital) can never be released, and Create Sector
  refuses any planet within 4 jumps of another sector capital, your capital included ("Sector
  Capitals need to be at least 5 jumps apart"). Your core sector is now your capital system
  alone; systems you gain join an ordinary sector in range or stay outside any sector. AI
  empires' core sectors are unchanged. The spacing rule is engine code: run
  `tools/patch_sector_spacing.py` (see "Binary patch"; **AI too**), after which Create Sector
  works on any planet outside a sector, and that sector can be released. In a game started
  before this, the core keeps the systems it already has: remove a system from it in Edit Sector
  mode, then create a sector there. (Console `rebuild_sectors` is no shortcut: it deletes every
  sector of yours, the core included, and nothing recreates them.)

### 2026-12-09

- **Fix: robot vassals of a machine intelligence become machines too.** **AI too.** A vassal
  released from a robot species (built robots, not a machine race) by a machine intelligence
  came out half-converted: the gestalt ethic and its overlord's civics, but its old regular
  government, because only a machine species can form a machine intelligence. Its robots now
  become a machine species first: a copy of theirs with the same name, portrait and traits,
  Machine Unit in place of Mechanical, which its pops, leaders, recruitment candidates and
  assembly move onto. Other empires' robots of that species are untouched. For a vassal released
  before this, run `event enigmatic.11` from the console.
- **Fix: a converted vassal's council holds real gestalt nodes.** **AI too.** The conversion kept
  the vassal's ordinary leaders in its four gestalt council seats, and vanilla seats nodes only
  when all four are empty. Every seat without a node now gets one, which replaces the ordinary
  leader holding it (that leader stays the vassal's). `event enigmatic.11` does it for vassals converted earlier.

### 2026-12-11

- **Fix: a converted vassal's leaders are all its own species.** **AI too.** A vassal converted
  to a machine intelligence or hive mind could keep leaders of another species from its release,
  such as an organic official and envoys in a machine intelligence. Its leaders, envoys and
  recruitment candidates of another species now become its own species. `event enigmatic.11`
  does it for vassals converted earlier.

### 2026-12-08

- **Subjugate anyone.** A human empire can declare a war of subjugation (or of tribute) on
  any regular empire, however strong it is; vanilla allows it only against empires you outrank
  in power, and takes the claim away once you no longer do. Fallen empires, dormant or awakened,
  still cannot be targeted. Every other condition is vanilla's (no federation partners, neither
  side a subject, the Galactic Community and Inward Perfection limits).

- **Technology tiers on screen.** Every technology's name starts with its tier ("T3 Wormhole
  Stabilization"), including the names gestalt and corporate empires see (Alpha Hub) and the
  alternative names some origins get, so it shows on the research cards, in the Researched
  Technologies list and everywhere else the name appears. English only.

- **Research Record.** Human empires get a modifier with no effect, "Research Record", in the
  Government screen's modifiers. Hovering it lists how many technologies you have researched of
  each tier, per area and in total. It updates whenever a research finishes. In a save started
  before this change it appears after the next research, or at once with the console command
  `event enigmatic.13`. (The Researched Technologies panel itself cannot show numbers from the
  game's scripts, which is why the counts live here.)

- **Nanite Leader commanders give +5 evasion instead of +10%.** **AI too.** Flat evasion is
  multiplied by every evasion bonus, so it is worth more with many of them: a cruiser with
  Impulse Thrusters and Information Security reaches the 90% cap with 11 maxed Tactical
  Algorithms Military Academies instead of 14.

### 2026-12-07

- **Organic Haven on Rogue Servitor vassals.** A Rogue Servitor overlord can build the Organic
  Haven holding on a subject that is itself a Rogue Servitor machine empire (vanilla hides it on
  every machine subject). There it adds 500 Overlord Bio-Trophy jobs that only the subject's
  organic trophies can fill, not its drones, paying like the hive-mind version (1 unity to the
  subject, 2 to the overlord) without the loyalty bonus. Other subjects are unchanged.

- **The nanite ascension renames the species.** **AI too**, like the ascension itself. Finishing
  the Nanotech traditions now makes a renamed subspecies, named the way the game names its own
  modified species (a random prefix or suffix from vanilla's lists: Neo-Korinth, Korinth
  Superior, …), and moves the empire onto it. Pops of the species that
  were in other empires at the time stay on the old one and keep the old name, so ones you
  conquer later are easy to tell apart. For a save that ascended before this change, the console
  command `event nanites.0` does the renaming without adding Nanite Body a second time.

- **Fix: gestalt council nodes no longer get the Nanite Leader trait.** **AI too.** A machine
  vassal released from a Nanite Body species had it on all four of its nodes, because the trait was
  handed out the moment a node was created, before the game seats it. New nodes are now skipped,
  and two days after release any node that has the trait loses it. `event enigmatic.11` removes it
  from every empire's nodes in an existing save.

- **Machine vassals now really copy their overlord** (fixes "Stricter machine-species vassal
  release" below, which never worked for a machine intelligence overlord). **AI too.** A day after
  release the vassal becomes a machine intelligence with exactly its overlord's civics (special
  civics such as Galactic Emperor's excepted); its stray gestalt nodes, which it had been using as
  admirals, scientists and Galactic Community delegates, are removed and a council of four is
  seated. Leaders and recruitment candidates with another background ethic get the gestalt one,
  and the vassal gets a new name for its new government (the release named it as a regular
  empire); leader and species traits are left as the release made them. This runs once, for the
  released vassal only. The general fix is the console command `event enigmatic.11`: it does the
  same, renaming included, for every such vassal in the galaxy (released earlier, or whose
  overlord has changed civics since).

- **Nanite vassals get nanite leaders; trait-less starting leaders get a trait.** **AI too.** A
  machine leader whose own species has Nanite Body gets the Nanite Leader trait, when recruited and
  two days after its country is released, even if its country never did the nanotech ascension (so
  a vassal released from your species after the ascension has nanite leaders, and one released
  before it does not). Gestalt council nodes and envoys do not. A released vassal could also start
  with a level-1 leader that had no trait at all; two days after release, any such leader or
  recruitment candidate, gestalt council nodes included (envoys aside, which never have traits),
  gets a random starting trait. A seated gestalt node that lacks its seat's councilor subclass
  trait (a hybrid vassal's nodes were made before it had gestalt seats) gets it then too. Such a
  node's other traits were rolled without a seat too, and so are not councilor traits as a node's
  should be: they are removed and the node rolls a councilor starting trait. For vassals released
  earlier, `event enigmatic.11` now does all of this for every empire too.

### 2026-12-06

- **Gestalts can trade.** **AI too.**
  - Commercial pacts no longer exclude gestalt consciousnesses.
  - Finishing the Logistics traditions (the gestalts' copy of Mercantile) meets the Trade
    League's founding requirement, which is otherwise a megacorp, Merchant Guilds or the
    finished Mercantile traditions.
  - Gestalts' Logistics Policy gains vanilla's Trade Policy conversions: Marketplace of Ideas
    (unity) after Logistics tradition 3, as Mercantile's Adaptive Economic Policies unlocks it;
    Consumer Benefits, likewise but only for gestalts that use consumer goods (Rogue Servitors,
    Obsessional Directive, or any gestalt with consumer-goods upkeep); and Trade League, for
    those gestalts inside a Trade League (founding one sets it, as vanilla does for everyone
    else).
  - Logistics tradition 3 (Autonomous Maintenance) and the finished-Logistics bonus now say
    what they unlock: the new Logistics Policy options and the Trade League.

- **Stricter machine-species vassal release** (replaces "every empire may release machine and
  mechanical species" from 2026-12-03). **AI too.** A machine or robot species may be released:
  - by anyone, if it has the new species trait **Latent Individuality**;
  - otherwise only by a machine intelligence or an individualist machine empire, and the vassal
    then copies its overlord's ethics, authority and civics a day after release.

  Latent Individuality is given to every machine and robot species of an individualist machine
  empire at game start, and of any empire when it researches a machine-uprising tech (Synthetic
  Workers or the third combat computer). Such an empire also gives it to machine pops it gains
  later by taking a planet (conquest, cession, trade), by raiding, or on the slave market; pops
  that arrive by migration or as refugees are not covered. Species modification can neither add
  nor remove it, so every template made from such a species keeps it, and it stays after the
  empire is gone. For a save started earlier, run `event enigmatic.5` once from the console
  (subspecies the empire no longer has pops of do not get it).

  Determined Exterminators still cannot release vassals. A Driven Assimilator's vassal always
  copies it, so it is another Driven Assimilator.

### 2026-12-05

- **Technocracy's starting scientist has Computing expertise** instead of a random one
  (a Remnants empire's scientist also keeps its origin's Archaeostudies).
- **Fix: level-up offers only valid traits again.** The forced commander traits (Politician,
  Cautious, Skirmisher, Scout, Artillerist, Armorer, Master Gunner) were defined a second time,
  and the game keeps both copies of a redefined trait, so a leader holding Politician could be
  offered it again, and the same trait could appear twice in one offer. They are now edited in
  same-named copies of vanilla's trait files, so each exists once. Offers already rolled in a save
  keep their duplicates until the leader's next level-up.
- **Nanotech automation now builds on vanilla's:** the mod's own tiers 1 and 2 are gone (they
  duplicated vanilla and never worked). Each of vanilla's automation chains (city, generator,
  mining, farming) now continues from its tier 2 into a Nanotech Automation Building (tier 3,
  75%) and a Nanotech Optimization Building (tier 4, 100%) in the same slot. Like vanilla's, each
  automates only its own district. The generator, mining and farming tiers cost nanite and energy
  upkeep per district of their type; the city tiers keep the nanite mod's upkeep, per district and
  per building on the whole planet. **AI too.**
- **Leader-trait selection in three columns,** so the level-up screen grows sideways instead of
  past the bottom of the screen. Its OK button moves to just under the title, since the game
  places the bottom one as if every option were on its own row. Options raised +5 → **+10**.
- **Military academies are capped at one per planet** (still no empire-wide limit). **AI too.**

### 2026-12-04

**Nanite balance patch merged in** (everything from the separate "Shane's Nanite Balance
Patch" mod, which should no longer be enabled alongside this one). **AI too.**
- Nanite Swarmer: also takes the stealth and energy-torpedo roles, gains a Small Gunship section
  (two small guns, two point-defence), and counts as an artillery-role ship.
- Nanite Interdictor: gains the artillery role and titan components, with Heavy Carrier,
  XL Artillery, Titanic Artillery, Defensive Torpedo and Offensive Torpedo sections. Cost
  7500 → 8000 nanites.
- Nanotech automation buildings: a four-tier chain in the government/urban building sets. Tiers 3
  and 4 are unlocked by two new rare techs, Nanotech Automation and Nanotech Optimization, which
  can only be drawn after Nanotech tradition 5. They add up to 100% automated district workforce,
  at a nanite upkeep.
- Finishing the Nanotech traditions gives the main species the Nanite Body trait (−25% pop
  upkeep) and gives machine and mechanical leaders the Nanite Leader trait (immortal, plus
  class bonuses). Leaders recruited later get the trait too.
- New Nanotech Research World designation. Nanotech World can no longer be the capital, and the
  consume-world decision no longer checks for the capital itself, so the capital can be consumed.
  The decision is hidden on any planet that is already a nanotech world, so a consumed capital,
  which keeps its capital designation, cannot be consumed again.
- Fixes over the source mod: vanilla's new-leader events no longer fire twice, the research
  designation's weights resolve, the Interdictor keeps vanilla's collision radius, and the
  missing names and descriptions now have text.

### 2026-12-03

- **Full choice for human players:** +5 leader-trait options on level-up and +100 research
  options per area. This fills vanilla's `player_empire` modifier, which the game itself keeps
  on whichever empire a human controls.
- **Commander traits on level-up:** Politician, then Cautious, then Skirmisher are always
  offered, in that order. Admirals are also offered Scout and Artillerist until they hold the
  tier-2 version. Genius Armorer and Master Gunner are offered wherever vanilla already allows
  them. Vanilla eligibility is unchanged.
- **Military academies are uncapped** (no one-per-empire limit), so each one adds its
  Tactical Algorithms ship bonus. **AI too.**
- **Wider vassal release.** **AI too.**
  - Hive minds may release any non-hive species.
  - Machine intelligences may release any species but hives, including their own machines.
  - Driven Assimilators may release machine species.
  - Every empire may release machine and mechanical species.
- **Hybrid vassal repair:** a vassal released with the gestalt ethic but a regular authority is
  converted a day after release, to a hive mind, a machine intelligence, or by dropping the
  gestalt ethic. Its civics are rerolled, its stray gestalt-node councilors are removed, and a
  fresh set is seated. A vassal released before this change needs `event enigmatic.3 <country id>`
  from the console.
- **Tactical Algorithms commanders tradeable to your own subjects,** including hybrid
  subjects. Vanilla's limits on the recipient (civic held, a Tactical Algorithms leader
  already held, ten years after one died) do not apply.
- **Repeatable wonder techs:** Science Nexus, Sentry Array, Strategic Coordination Center, Mega
  Art Installation, Interstellar Assembly, Mega Shipyard, Matter Decompressor and Dyson Sphere.
  Each level allows one more of that megastructure. **AI too.**
- **No cooldown between subject-agreement changes,** so a taxed or subsidised resource can
  have its term dropped, be traded, and have the term restored. **AI too.**
- Civic overrides (tech alternatives per civic, below) commented out; empty
  `zz_combat_computers.txt` placeholder added.

### 2025-09-03

- Fallen-empire security buildings can be built on slave and penal worlds. **AI too.**

### 2025-08-21

- Civic overrides that add research alternatives for every civic Shane plays, replacing the
  console commands (disabled on 2026-12-03).
- AI weight of the cowardly artillery computers halved.

### 2025-08-16

- Cowardly artillery combat computers: a hidden `_COWARDLY` variant of every artillery computer
  tier, regular and bio, which uses the cowardly artillery behaviour. Sapient variants count as
  sapient combat computers. **AI too.**
- Tactical Algorithms scaling counts commanders of any species, not just the empire's main
  species. **AI too.**

### 2025-07-29

- Cowardly artillery ship behaviour: artillery that holds maximum range and formation distance
  and anchors on its fleet. **AI too.**

### 2025-07-09

- Fallen-empire buildings and techs with the Enigmatic Engineering ascension perk: the tier-2
  fallen-empire techs can be drawn with the perk as well as with Cosmogenesis, at 1.5× weight.
- Fallen-empire domes move to the unity building set and give more amenities (sky dome
  3750 → 5000, dome 7500 → 10000).
- The bio-trophy unity zone joins the automation zone set; unity jobs list their job
  effects in the tooltip.

### 2025-06-30

- Mod created from a copy of vanilla `00_fallen_empire_tech.txt`.
