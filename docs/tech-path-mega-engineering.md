# Research path: Mega-Engineering, Jump Drive, Galactic Campaigns, Antimatter Missiles, Military Academies, strategic-resource synthesis

The cheapest set of technologies that reaches all of these goals. It was computed from the vanilla
Stellaris **v4.0.23** tech files by `tools/tech_path.py`, an exact integer program (minimum total
research cost). The mod changes are not included.

**Total: 579,000 research at base cost** (before difficulty and galaxy-size scaling).

| Area | Cost |
|---|---|
| Physics | 227,000 |
| Society | 109,500 |
| Engineering | 242,500 |

Each area has its own research output, so engineering and physics set how long this takes.

## Goals

| Goal | Tech key | Why |
|---|---|---|
| Mega-Engineering | `tech_mega_engineering` | |
| Jump Drive | `tech_jump_drive_1` | |
| Galactic Campaigns | `tech_galactic_campaigns` | |
| Antimatter Missiles | `tech_missiles_3` | |
| Centralized Command | `tech_centralized_command` | Unlocks the Military Academy |
| Colonial Centralization | `tech_colonial_centralization` | Unlocks the Major Capital, which Military Academies need |
| Exotic Gas Refining | `tech_exotic_gases` | Metallurgists produce Exotic Gases |
| Rare Crystal Manufacturing | `tech_rare_crystals` | Metallurgists produce Rare Crystals |
| Volatile Material Plants | `tech_volatile_motes` | Metallurgists produce Volatile Motes |

## Rules assumed

- **Tier gate:** a tier-*N* tech (N ≥ 2) needs 6 tier-*N−1* techs **in the same research area**
  (`previously_unlocked = 6` in `common/technology/tier/00_tier.txt`). The file does not say
  whether the count is per area; this path assumes it is. If the count were shared across areas,
  the minimum would be 299,000 (`--global`).
- **You can pick any tech that is offered.** The random card draw is ignored.
- **The empire is regular, not gestalt, and does not use bio-ships.** It starts with the normal
  starting techs.

## Buildings the goals are for

**Military Academy.** It needs Centralized Command, and the planet must have a tier-3 capital
building (`has_major_upgraded_capital`). For a normal empire that is the Major Capital, which needs
Colonial Centralization and 2,500 pops, so in practice you build them on the capital world.
Machine empires with Tactical Algorithms skip the capital requirement.

**Strategic-resource output for Metallurgists.** Each synthesis tech unlocks a building, and the
output comes from the building (a `planet_modifier`), not from the tech. Each building also gives
Artisans the same output.

| Tech | Building | Effect on its planet |
|---|---|---|
| Exotic Gas Refining | Exotic Gas Refineries | +0.25 Exotic Gases per Metallurgist and per Artisan |
| Rare Crystal Manufacturing | Synthetic Crystal Plants | +0.25 Rare Crystals per Metallurgist and per Artisan |
| Volatile Material Plants | Chemical Plants | +0.25 Volatile Motes per Metallurgist and per Artisan |

Each building costs 3 energy upkeep and 500 minerals (Exotic Gas Refineries) or 600 minerals (the
other two). Unless your industry is catalytic, it also
adds +1.25 Minerals upkeep per Metallurgist and Artisan. All three techs need only Basic Industry,
which you start with, so they can be taken as early as tier 2 opens.

## The path

**Bold** techs are on a required chain. ★ marks a goal. The other techs in each row are fillers that
only meet the 6-per-tier gate. Fillers of equal cost can be swapped, as long as every tier-4 filler
has its tier-3 parent.

### Physics (227,000)

Chain: Fusion Power → Cold Fusion Power → Antimatter Power → Zero Point Power → Jump Drive

| Tier | Techs |
|---|---|
| T1 | **Fusion Power**, Blue Lasers, Administrative AI, Field Modulation, Zero-G Laboratories, Exotic Materials Labs (offered once you have Exotic Gas Refining) |
| T2 | ★ **Volatile Material Plants**, **Cold Fusion Power**, UV Lasers, Plasma Throwers, Disruptors, Gravitic Sensors |
| T3 | **Antimatter Power**, X-Ray Lasers, Plasma Accelerators, Ion Disruptors, Subspace Sensors, Multi-Dimensional Studies (needs Colonial Centralization) |
| T4 | **Zero Point Power**, Gamma Lasers, Plasma Cannons, Phase Disruptors, Tachyon Sensors, Particle Lances (needs X-Ray Lasers and Battleships) |
| T5 | ★ **Jump Drive** |

Exotic Materials Labs is a tier-1 filler, but it is only offered once you know Exotic Gas Refining
(a tier-2 engineering tech) or have market access. Until then, research another tier-1 physics tech
or reach the gate later.

### Society (109,500)

Chains: Stellar Expansion → Interstellar Campaigns → Galactic Campaigns; Planetary Unification →
Colonial Centralization; Centralized Command

| Tier | Techs |
|---|---|
| T1 | **Planetary Unification**, Adaptive Bureaucracy, Eco Simulation, Food Processing, Doctrine: Space Combat, Doctrine: Fleet Support |
| T2 | **Stellar Expansion**, **Interstellar Campaigns**, ★ **Colonial Centralization**, Colonial Bureaucracy, Doctrine: Support Vessels, Interstellar Fleet Traditions |
| T3 | ★ **Centralized Command**, Combat Training, Advanced Food Processing (offered once you have Volatile Material Plants), Galactic Bureaucracy, Doctrine: Interstellar Logistics, Refit Standards |
| T4 | ★ **Galactic Campaigns** |

### Engineering (242,500)

Chains: Fusion Missiles → Antimatter Missiles; Starhold → Star Fortress → Citadel; Destroyers →
Cruisers → Battleships

| Tier | Techs |
|---|---|
| T1 | **Fusion Missiles** (needs Fusion Power), Coilguns, Geothermal Fracking, Powered Exoskeletons, Zero-G Refineries, Afterburners |
| T2 | ★ **Exotic Gas Refining**, ★ **Rare Crystal Manufacturing**, ★ **Antimatter Missiles**, **Destroyers**, **Starhold**, Ion Thrusters, Railguns |
| T3 | **Cruisers**, **Star Fortress**, Plasma Thrusters, Advanced Railguns, Quantum Missiles, Flak Cannons |
| T4 | **Battleships**, **Citadel**, Impulse Thrusters, Gauss Cannons, Flak Artillery, Standardized Battleship Patterns |
| T5 | ★ **Mega-Engineering** (also needs Zero Point Power) |

Afterburners can be swapped for Standardized Corvette Patterns or Ceramo-Metal Materials at the same
cost.

## Requirements the tech tree doesn't show

These techs are never offered until a condition is met (a weight factor of 0 in their
`weight_modifier`). The script lists them for whatever it picks.

| Tech | Offered only when |
|---|---|
| Stellar Expansion, Interstellar Campaigns, Galactic Campaigns | you have contact with at least one other empire. The Campaigns techs are also never offered to Fanatic Purifiers, Devouring Swarm or Terminators. |
| Exotic Materials Labs | you know Exotic Gas Refining (or the exotic gas mining tech), or have market access |
| Advanced Food Processing | you know Volatile Material Plants (or the volatile motes mining tech), or have market access |
| Colonial Bureaucracy, Galactic Bureaucracy | you own at least 2 planets |

The Agrarian Idyll housing tech would be a cheaper society filler, but only that civic gets it, so
it is excluded.

## The two rare goals

Both tier-5 goals are rare, so they show up rarely even once their tier is unlocked.

- **Jump Drive** (also dangerous): its offer weight is ×0.1, and ×0.1 again unless a council
  leader has Particles expertise, Curator, Spark of Genius or Maniacal. The Grasp the Void perk,
  eager-explorer empires and the Discovery tradition raise it.
- **Mega-Engineering**: its offer weight is ×0.25. Owning any megastructure (or the Shattered Ring
  origin) multiplies it by 20, owning a habitat by 2, and each Starhold or Citadel by 1.5.

## Recomputing

```
uv run tools/tech_path.py ~/.local/share/Steam/steamapps/common/Stellaris \
  tech_mega_engineering tech_jump_drive_1 tech_galactic_campaigns tech_missiles_3 \
  tech_centralized_command tech_colonial_centralization \
  tech_exotic_gases tech_rare_crystals tech_volatile_motes \
  --exclude=tech_housing_agrarian_idyll
```

`uv run` installs the PuLP solver for the script; with plain `python3`, install `pulp` first. The
script's docstring describes the options. Rerun it after a game update, and when solutions tie it
may pick different fillers of equal cost.
