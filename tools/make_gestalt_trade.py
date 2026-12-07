"""Regenerate the gestalt trade overrides (pacts, Trade League, trade policy) from vanilla.

Usage: python3 tools/make_gestalt_trade.py <Stellaris install dir> <mod dir>

Writes same-named copies of four vanilla files (a same-named file replaces vanilla's
outright, so no key-override question arises). All of it applies to AI empires too.

- common/diplomatic_actions/00_actions.txt: action_form_commercial_pact loses its two
  "not a gestalt consciousness" checks.
- common/federation_types/00_federation_types.txt: finishing the Logistics traditions
  meets the trade federation's founding requirement. Vanilla asks for a megacorp,
  Merchant Guilds or the finished Mercantile traditions, none of which a gestalt can
  have; Logistics is the gestalts' copy of Mercantile (same tree, agenda and finish
  bonus). Mercantile's check reads the Federations-DLC swap of its finish bonus, which
  Logistics lacks, so this one reads tr_logistics_finish. The federation's on_create
  also puts eligible gestalt members on the Logistics Policy's Trade League option, as
  vanilla does for everyone else's Trade Policy. Joining needs nothing from the
  federation type.
- common/policies/00_policies.txt: gestalts keep logistics_policy instead of
  trade_policy (both set trade conversions, so an empire must have only one). It gains
  counterparts of three trade_policy options, under vanilla's names: unity, unlocked by
  Logistics tradition 3 (the place Mercantile's Adaptive Economic Policies holds in its
  tree); consumer goods, the same but only for gestalts that use consumer goods; and
  Trade League, for such gestalts in a Trade League. "Uses consumer goods" is the
  scripted trigger enigmatic_consumer_goods_gestalt: Rogue Servitor, or vanilla's
  country_uses_consumer_goods (Obsessional Directive, or consumer-goods expenses).
- common/traditions/00_logistics.txt: tradition 3 and the finish bonus get custom
  tooltips naming what they now unlock (the policies, the Trade League). A custom tooltip
  replaces the generated modifier lines, so each one restates its tradition's modifiers,
  as vanilla's Mercantile finish does.

Each edit is marked ENIGMATIC and asserts the vanilla text it replaces, so a game update
that changes it stops the script instead of producing a silently wrong copy; rerun it
after any update that touches these files.
"""
import os
import sys

vanilla, mod = sys.argv[1], sys.argv[2]

PACT_VANILLA = (
    "\t\tcustom_tooltip = {\n"
    "\t\t\tfail_text = \"requires_actor_not_gestalt_consciousness\"\n"
    "\t\t\tis_gestalt = no\n"
    "\t\t}\n"
    "\t\tcustom_tooltip = {\n"
    "\t\t\tfail_text = \"requires_recipient_not_gestalt_consciousness\"\n"
    "\t\t\tfrom = { is_gestalt = no }\n"
    "\t\t}\n"
)
PACT_MOD = "\t\t# ENIGMATIC: vanilla's two not-a-gestalt-consciousness checks removed\n"

# The trade federation's founding OR, once in the Megacorp branch and once without it;
# both end with the finished-Mercantile alternative.
FED_VANILLA = (
    "\t\t\t\tcustom_tooltip = {\n"
    "\t\t\t\t\tfail_text = mercantile_traditions_completed\n"
    "\t\t\t\t\thas_active_tradition = tr_mercantile_federations_finish\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
)
FED_MOD = (
    "\t\t\t\tcustom_tooltip = {\n"
    "\t\t\t\t\tfail_text = mercantile_traditions_completed\n"
    "\t\t\t\t\thas_active_tradition = tr_mercantile_federations_finish\n"
    "\t\t\t\t}\n"
    "\t\t\t\tcustom_tooltip = {\t# ENIGMATIC: Logistics is the gestalts' copy of Mercantile\n"
    "\t\t\t\t\tfail_text = enigmatic_logistics_traditions_completed\n"
    "\t\t\t\t\thas_tradition = tr_logistics_finish\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
)
FED_CREATE_VANILLA = (
    "\t\tevery_member = {\n"
    "\t\t\tlimit = { NOT = { has_ethic = ethic_gestalt_consciousness } }\n"
    "\t\t\tset_policy = {\n"
    "\t\t\t\tpolicy = trade_policy\n"
    "\t\t\t\toption = trade_policy_trade_league\n"
    "\t\t\t\tcooldown = no\n"
    "\t\t\t}\n"
    "\t\t}\n"
)
FED_CREATE_MOD = FED_CREATE_VANILLA + (
    "\t\tevery_member = {\t# ENIGMATIC: the gestalts' counterpart, in their Logistics Policy\n"
    "\t\t\tlimit = { enigmatic_consumer_goods_gestalt = yes }\n"
    "\t\t\tset_policy = {\n"
    "\t\t\t\tpolicy = logistics_policy\n"
    "\t\t\t\toption = logistics_policy_trade_league\n"
    "\t\t\t\tcooldown = no\n"
    "\t\t\t}\n"
    "\t\t}\n"
)

# The end of logistics_policy: its one option's AI weight, then the policy's closing brace.
LOGISTICS_VANILLA = "\t\tAI_weight = {\n\t\t\tfactor = 0\n\t\t}\n\t}\n}\n"
LOGISTICS_MOD = "\t\tAI_weight = {\n\t\t\tfactor = 0\n\t\t}\n\t}\n" + """
	# ENIGMATIC: counterparts of trade_policy's unity, consumer-goods and Trade League options,
	# with the same conversions, flags and AI weights. Logistics tradition 3 stands in for
	# Mercantile's Adaptive Economic Policies.
	option = {
		name = "logistics_policy_unity"
		potential = {
			OR = {
				has_federation = no
				AND = {
					has_federation = yes
					federation = {
						NOR = {
							has_federation_perk = trade_federation_passive
							has_federation_perk = unity_trade_1
						}
					}
				}
			}
			has_tradition = tr_logistics_3
		}

		on_enabled = {
			set_trade_conversions = {
				trade = 0.50
				unity = 0.25
			}
		}

		policy_flags = {
			trade_conversion_unity
		}

		AI_weight = {
			factor = 0
		}
	}

	option = {
		name = "logistics_policy_consumer_goods"
		potential = {
			OR = {
				has_federation = no
				AND = {
					has_federation = yes
					federation = { NOT = { has_federation_perk = trade_federation_passive } }
				}
			}
			has_tradition = tr_logistics_3
			enigmatic_consumer_goods_gestalt = yes
		}

		on_enabled = {
			set_trade_conversions = {
				trade = 0.5
				consumer_goods = 0.25
			}
		}

		policy_flags = {
			trade_conversion_consumer_goods
		}

		AI_weight = {
			factor = 1
		}
	}

	option = {
		name = "logistics_policy_trade_league"
		potential = {
			has_federation = yes
			federation = { has_federation_perk = trade_federation_passive }
			enigmatic_consumer_goods_gestalt = yes
		}

		on_enabled = {
			set_trade_conversions = {
				trade = 0.50
				energy = 0.15
				consumer_goods = 0.15
				unity = 0.15
			}
		}

		policy_flags = {
			trade_conversion_trade_league
		}

		AI_weight = {
			factor = 1000
		}
	}
}
"""

LOGISTICS_3_VANILLA = "tr_logistics_3 = {\n\n\tmodifier = {\n"
LOGISTICS_3_MOD = (
    "tr_logistics_3 = {\n"
    "\tcustom_tooltip = tr_logistics_3_enigmatic_tt\t# ENIGMATIC: names the Logistics Policy options it unlocks\n\n"
    "\tmodifier = {\n"
)
LOGISTICS_FINISH_VANILLA = "tr_logistics_finish = {\n\tmodifier = {\n"
LOGISTICS_FINISH_MOD = (
    "tr_logistics_finish = {\n"
    "\tcustom_tooltip = tr_logistics_finish_enigmatic_tt\t# ENIGMATIC: names the Trade League it unlocks\n"
    "\tmodifier = {\n"
)


def edit_section(text, start, end, old, new, count, what):
    """Replace exactly `count` copies of `old` between the `start` and `end` markers."""
    i = text.find(start)
    j = text.find(end, i + 1)
    if i < 0 or j < 0:
        sys.exit(f"{what}: block {start.strip()!r} not found; update this script")
    section = text[i:j]
    if section.count(old) != count:
        sys.exit(f"{what}: expected {count} copies of the vanilla text, found {section.count(old)}; update this script")
    return text[:i] + section.replace(old, new) + text[j:]


def regenerate(path, edits):
    with open(os.path.join(vanilla, path), encoding="utf-8", newline="") as f:
        text = f.read()
    crlf = "\r\n" in text
    text = text.replace("\r\n", "\n")
    for args in edits:
        text = edit_section(text, *args, what=path)
    text = (
        f"# Generated by tools/make_gestalt_trade.py from vanilla {path}; edits are marked ENIGMATIC.\n"
        "# This file replaces vanilla's file of the same name. Rerun the script after a game update.\n"
        + text
    )
    if crlf:
        text = text.replace("\n", "\r\n")
    out = os.path.join(mod, path)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print(f"wrote {out}")


regenerate("common/diplomatic_actions/00_actions.txt", [
    ("\naction_form_commercial_pact = {", "\naction_break_commercial_pact = {", PACT_VANILLA, PACT_MOD, 1),
])
regenerate("common/federation_types/00_federation_types.txt", [
    ("\ntrade_federation = {", "\nresearch_federation = {", FED_VANILLA, FED_MOD, 2),
    ("\ntrade_federation = {", "\nresearch_federation = {", FED_CREATE_VANILLA, FED_CREATE_MOD, 1),
])
regenerate("common/policies/00_policies.txt", [
    ("\nlogistics_policy = {", "\ndrone_policy = {", LOGISTICS_VANILLA, LOGISTICS_MOD, 1),
])
regenerate("common/traditions/00_logistics.txt", [
    ("tr_logistics_finish = {", "\ntr_logistics_1 = {", LOGISTICS_FINISH_VANILLA, LOGISTICS_FINISH_MOD, 1),
    ("tr_logistics_3 = {", "\ntr_logistics_4 = {", LOGISTICS_3_VANILLA, LOGISTICS_3_MOD, 1),
])
