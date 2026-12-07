# Research path: Mega-Engineering, Jump Drive, the top ship components, and economy goals

The cheapest set of technologies that reaches all the goals below. It was computed from the
vanilla Stellaris **v4.0.23** tech files by `tools/tech_path.py`, an exact integer program
(minimum total research cost). The mod changes are not included.

**Total: 599,000 research at base cost** (before difficulty and galaxy-size scaling).

| Area | Cost |
|---|---|
| Physics | 240,000 |
| Society | 109,500 |
| Engineering | 249,500 |

Each area has its own research output, so engineering and physics set how long this takes.

## Goals

| Goal | Tech key | Why |
|---|---|---|
| Mega-Engineering | `tech_mega_engineering` | |
| Jump Drive | `tech_jump_drive_1` | |
| Galactic Campaigns | `tech_galactic_campaigns` | |
| Antimatter Missiles | `tech_missiles_3` | |
| Sapient Combat Simulations | `tech_combat_computers_3` | Best combat computers for a regular empire |
| Impulse Thrusters | `tech_thrusters_4` | Best thrusters |
| Hyper Shields | `tech_shields_5` | Best shields from ordinary research |
| Neutronium Materials | `tech_ship_armor_5` | Best armor from ordinary research |
| Centralized Command | `tech_centralized_command` | Unlocks the Military Academy |
| Colonial Centralization | `tech_colonial_centralization` | Unlocks the Major Capital, which Military Academies need |
| Exotic Gas Refining | `tech_exotic_gases` | Metallurgists produce Exotic Gases |
| Rare Crystal Manufacturing | `tech_rare_crystals` | Metallurgists produce Rare Crystals |
| Volatile Material Plants | `tech_volatile_motes` | Metallurgists produce Volatile Motes |

"Best" means the top of each ordinary research line. These are better or different, but are not
on that list:

- **Gestalt empires** cannot research Sapient Combat Simulations or Positronic AI. Their best
  combat computers are Autonomous Ship Intellects (`tech_combat_computers_autonomous`, tier 4,
  20,000, rare), which needs only Extended Combat Algorithms.
- **Psionic Shields** come from the psionic ascension path, not from research draws (their offer
  weight is 0).
- **Dragonscale Armor** comes from the Ether Drake.
- **Shield Hardeners and Armor Hardeners** are separate component lines and need Zro and Living
  Metal at their second tier.

## Rules assumed

- **Tier gate:** a tier-*N* tech (N ≥ 2) needs 6 tier-*N−1* techs **in the same research area**
  (`previously_unlocked = 6` in `common/technology/tier/00_tier.txt`). The file does not say
  whether the count is per area; this path assumes it is. If the count were shared across areas,
  the minimum would be 407,500 (`--global`).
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
other two). Unless your industry is catalytic, it also adds +1.25 Minerals upkeep per Metallurgist
and Artisan. All three techs need only Basic Industry, which you start with, so they can be taken
as early as tier 2 opens.

## The path

**Bold** techs are on a required chain. ★ marks a goal. The other techs in each row are fillers that
only meet the 6-per-tier gate. Fillers of equal cost can be swapped, as long as every tier-4 filler
has its tier-3 parent.

### Physics (240,000)

Chains: Fusion Power → Cold Fusion Power → Antimatter Power → Zero Point Power → Jump Drive;
Administrative AI → Specialized Combat Computers, and Administrative AI → Self-Evolving Logic →
Extended Combat Algorithms and Positronic AI → Sapient Combat Simulations; Improved Deflectors →
Shields → Advanced Shields → Hyper Shields

| Tier | Techs |
|---|---|
| T1 | **Fusion Power**, **Administrative AI**, **Specialized Combat Computers**, **Improved Deflectors**, Blue Lasers, Automated Colony Ships |
| T2 | ★ **Volatile Material Plants**, **Cold Fusion Power**, **Self-Evolving Logic**, **Shields**, UV Lasers, Gravitic Sensors |
| T3 | **Antimatter Power**, **Extended Combat Algorithms**, **Advanced Shields**, X-Ray Lasers, Subspace Sensors, Self-Aware Colony Ships |
| T4 | **Zero Point Power**, **Positronic AI**, ★ **Sapient Combat Simulations**, ★ **Hyper Shields**, Gamma Lasers, Tachyon Sensors |
| T5 | ★ **Jump Drive** |

Automated Colony Ships is the parent of Self-Aware Colony Ships, so swapping it out also means
replacing that tier-3 filler.

### Society (109,500)

Chains: Stellar Expansion → Interstellar Campaigns → Galactic Campaigns; Planetary Unification →
Colonial Centralization; Centralized Command

| Tier | Techs |
|---|---|
| T1 | **Planetary Unification**, Adaptive Bureaucracy, Eco Simulation, Food Processing, Doctrine: Space Combat, Doctrine: Fleet Support |
| T2 | **Stellar Expansion**, **Interstellar Campaigns**, ★ **Colonial Centralization**, Colonial Bureaucracy, Doctrine: Support Vessels, Interstellar Fleet Traditions |
| T3 | ★ **Centralized Command**, Combat Training, Advanced Food Processing (offered once you have Volatile Material Plants), Galactic Bureaucracy, Doctrine: Interstellar Logistics, Refit Standards |
| T4 | ★ **Galactic Campaigns** |

### Engineering (249,500)

Chains: Fusion Missiles → Antimatter Missiles; Starhold → Star Fortress → Citadel; Destroyers →
Cruisers → Battleships; Ion Thrusters → Plasma Thrusters → Impulse Thrusters; Ceramo-Metal →
Plasteel → Durasteel → Neutronium Materials

| Tier | Techs |
|---|---|
| T1 | **Fusion Missiles** (needs Fusion Power), **Ceramo-Metal Materials**, Geothermal Fracking, Powered Exoskeletons, Zero-G Refineries, Standardized Corvette Patterns |
| T2 | ★ **Exotic Gas Refining**, ★ **Rare Crystal Manufacturing**, ★ **Antimatter Missiles**, **Destroyers**, **Starhold**, **Ion Thrusters**, **Plasteel Materials** |
| T3 | **Cruisers**, **Star Fortress**, **Plasma Thrusters**, **Durasteel Materials**, Quantum Missiles, Flak Cannons |
| T4 | **Battleships**, **Citadel**, ★ **Impulse Thrusters**, ★ **Neutronium Materials**, Flak Artillery, Standardized Battleship Patterns |
| T5 | ★ **Mega-Engineering** (also needs Zero Point Power) |

Standardized Corvette Patterns can be swapped for Afterburners at the same cost.

## Requirements the tech tree doesn't show

These techs are never offered until a condition is met (a weight factor of 0 in their
`weight_modifier`). The script lists them for whatever it picks.

| Tech | Offered only when |
|---|---|
| Stellar Expansion, Interstellar Campaigns, Galactic Campaigns | you have contact with at least one other empire. The Campaigns techs are also never offered to Fanatic Purifiers, Devouring Swarm or Terminators. |
| Sapient Combat Simulations | your AI policy is not Outlawed |
| Advanced Food Processing | you know Volatile Material Plants (or the volatile motes mining tech), or have market access |
| Colonial Bureaucracy, Galactic Bureaucracy | you own at least 2 planets |

The Agrarian Idyll housing tech would be a cheaper society filler, but only that civic gets it, so
it is excluded.

## The rare goals

These goals are rare, so they show up rarely even once their tier is unlocked.

- **Jump Drive** (also dangerous): its offer weight is ×0.1, and ×0.1 again unless a council
  leader has Particles expertise, Curator, Spark of Genius or Maniacal. The Grasp the Void perk,
  eager-explorer empires and the Discovery tradition raise it.
- **Sapient Combat Simulations** (also dangerous): its offer weight is ×0.5, and ×0.2 again unless
  a council leader has Computing expertise, Curator or Maniacal.
- **Mega-Engineering**: its offer weight is ×0.25. Owning any megastructure (or the Shattered Ring
  origin) multiplies it by 20, owning a habitat by 2, and each Starhold or Citadel by 1.5.

## Recomputing

```
uv run tools/tech_path.py ~/.local/share/Steam/steamapps/common/Stellaris \
  tech_mega_engineering tech_jump_drive_1 tech_galactic_campaigns tech_missiles_3 \
  tech_combat_computers_3 tech_thrusters_4 tech_shields_5 tech_ship_armor_5 \
  tech_centralized_command tech_colonial_centralization \
  tech_exotic_gases tech_rare_crystals tech_volatile_motes \
  --exclude=tech_housing_agrarian_idyll
```

`uv run` installs the PuLP solver for the script; with plain `python3`, install `pulp` first. The
script's docstring describes the options. Rerun it after a game update, and when solutions tie it
may pick different fillers of equal cost.
