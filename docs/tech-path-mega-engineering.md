# Research path: Mega-Engineering, Jump Drive, Galactic Campaigns, Antimatter Missiles, Military Academies

The cheapest set of technologies that reaches all five goals. It was computed from the vanilla
Stellaris **v4.0.23** tech files as an exact integer program (minimum total research cost). The mod
changes are not included.

**Total: 570,000 research at base cost** (before difficulty and galaxy-size scaling).

| Area | Cost |
|---|---|
| Physics | 225,000 |
| Society | 109,500 |
| Engineering | 235,500 |

Each area has its own research output, so engineering and physics set how long this takes.

## Rules assumed

- **Tier gate:** a tier-*N* tech (N ≥ 2) needs 6 tier-*N−1* techs **in the same research area**
  (`previously_unlocked = 6` in `common/technology/tier/00_tier.txt`). The file does not say
  whether the count is per area; this path assumes it is. If the count were shared across areas,
  the minimum would be about 280k.
- **You can pick any tech that is offered.** The random card draw is ignored.
- **The empire is regular, not gestalt, and does not use bio-ships.** It starts with the normal
  starting techs.
- **Military Academies** are a building, not a tech. They need **Centralized Command**, and the
  planet must have a tier-3 capital building (`has_major_upgraded_capital`). For a normal empire
  that is the Major Capital, which needs **Colonial Centralization** and 2,500 pops, so in practice
  you build them on the capital world. Machine empires with Tactical Algorithms skip the capital
  requirement.

## The path

**Bold** techs are on a required chain. ★ marks a goal. The other techs in each row are fillers that
only meet the 6-per-tier gate. Fillers of equal cost can be swapped, as long as every tier-4 filler
has its tier-3 parent.

### Physics (225,000)

Chain: Fusion Power → Cold Fusion Power → Antimatter Power → Zero Point Power → Jump Drive

| Tier | Techs |
|---|---|
| T1 | **Fusion Power**, Blue Lasers, Administrative AI, Field Modulation, Zero-G Laboratories, Exotic Materials Labs |
| T2 | **Cold Fusion Power**, UV Lasers, Plasma Throwers, Disruptors, Gravitic Sensors, Interlinked Support Systems |
| T3 | **Antimatter Power**, X-Ray Lasers, Plasma Accelerators, Ion Disruptors, Subspace Sensors, Multi-Dimensional Studies (needs Colonial Centralization) |
| T4 | **Zero Point Power**, Gamma Lasers, Plasma Cannons, Phase Disruptors, Tachyon Sensors, Predictive Algorithms |
| T5 | ★ **Jump Drive** |

If you can't get Exotic Materials Labs (see the next section), this set works for 1,000 more:
Automated Colony Ships (T1), Self-Evolving Logic (T2), Self-Aware Colony Ships (T3) and Arc Emitters
(T4, needs Battleships). It replaces Exotic Materials Labs, Interlinked Support Systems,
Multi-Dimensional Studies and Predictive Algorithms.

### Society (109,500)

Chains: Stellar Expansion → Interstellar Campaigns → Galactic Campaigns; Planetary Unification →
Colonial Centralization; Centralized Command

| Tier | Techs |
|---|---|
| T1 | **Planetary Unification**, Adaptive Bureaucracy, Eco Simulation, Food Processing, Doctrine: Space Combat, Doctrine: Fleet Support |
| T2 | **Stellar Expansion**, **Interstellar Campaigns**, ★ **Colonial Centralization**, Colonial Bureaucracy, Doctrine: Support Vessels, Interstellar Fleet Traditions |
| T3 | ★ **Centralized Command** (unlocks Military Academy), Combat Training, Advanced Food Processing, Galactic Bureaucracy, Doctrine: Interstellar Logistics, Refit Standards |
| T4 | ★ **Galactic Campaigns** |

### Engineering (235,500)

Chains: Fusion Missiles → Antimatter Missiles; Starhold → Star Fortress → Citadel; Destroyers →
Cruisers → Battleships

| Tier | Techs |
|---|---|
| T1 | **Fusion Missiles** (needs Fusion Power), Coilguns, Geothermal Fracking, Powered Exoskeletons, Zero-G Refineries, Standardized Corvette Patterns |
| T2 | ★ **Antimatter Missiles**, **Destroyers**, **Starhold**, Ion Thrusters, Railguns, Autocannons |
| T3 | **Cruisers**, **Star Fortress**, Plasma Thrusters, Advanced Railguns, Ripper Cannons, Flak Cannons |
| T4 | **Battleships**, **Citadel**, Impulse Thrusters, Gauss Cannons, Stormfire Cannons, Flak Artillery |
| T5 | ★ **Mega-Engineering** (also needs Zero Point Power) |

## Requirements the tech tree doesn't show

These techs are never offered until a condition is met (a weight factor of 0 in their
`weight_modifier`):

| Tech | Offered only when |
|---|---|
| Stellar Expansion, Interstellar Campaigns, Galactic Campaigns | you have contact with at least one other empire. The Campaigns techs are also never offered to Fanatic Purifiers, Devouring Swarm or Terminators. |
| Exotic Materials Labs | you have market access, or know an exotic gases tech |
| Advanced Food Processing | you have market access, or know a volatile motes tech |
| Colonial Bureaucracy, Galactic Bureaucracy | you own at least 2 planets |

The Agrarian Idyll housing tech would be a cheaper society filler, but only that civic gets it.

## The two rare goals

Both tier-5 goals are rare, so they show up rarely even once their tier is unlocked.

- **Jump Drive** (also dangerous): its offer weight is ×0.1, and ×0.1 again unless a council
  leader has Particles expertise, Curator, Spark of Genius or Maniacal. The Grasp the Void perk,
  eager-explorer empires and the Discovery tradition raise it.
- **Mega-Engineering**: its offer weight is ×0.25. Owning any megastructure (or the Shattered Ring
  origin) multiplies it by 20, owning a habitat by 2, and each Starhold or Citadel by 1.5.
