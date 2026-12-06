"""Regenerate the gestalt trade overrides (pacts, Trade League, trade policy) from vanilla.

Usage: python3 tools/make_gestalt_trade.py <Stellaris install dir> <mod dir>

Writes same-named copies of three vanilla files (a same-named file replaces vanilla's
outright, so no key-override question arises). All of it applies to AI empires too.

- common/diplomatic_actions/00_actions.txt: action_form_commercial_pact loses its two
  "not a gestalt consciousness" checks.
- common/federation_types/00_federation_types.txt: finishing the Logistics traditions
  meets the trade federation's founding requirement. Vanilla asks for a megacorp,
  Merchant Guilds or the finished Mercantile traditions, none of which a gestalt can
  have; Logistics is the gestalts' copy of Mercantile (same tree, agenda and finish
  bonus). Mercantile's check reads the Federations-DLC swap of its finish bonus, which
  Logistics lacks, so this one reads tr_logistics_finish. The federation's on_create
  also puts gestalt members on the Trade League policy, which vanilla skipped because
  gestalts had no trade policy. Joining needs nothing from the federation type.
- common/policies/00_policies.txt: trade_policy is open to gestalts. Their old
  logistics_policy set the same trade conversions, and two policies doing that
  overwrite each other, so its one option (trade stays trade) moves into trade_policy,
  listed first so a gestalt keeps it until it chooses otherwise, and logistics_policy
  is switched off. The consumer-goods and unity options, unlocked by Mercantile's
  Adaptive Economic Policies, are also unlocked by Logistics tradition 3, which holds
  the same place in its tree.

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
)
FED_CREATE_MOD = (
    "\t\tevery_member = {\t# ENIGMATIC: gestalts too; vanilla limited this to non-gestalts\n"
    "\t\t\tset_policy = {\n"
    "\t\t\t\tpolicy = trade_policy\n"
)

POLICY_VANILLA = (
    "\tpotential = {\n"
    "\t\tNOT = { has_ethic = ethic_gestalt_consciousness }\n"
    "\t}\n"
    "\n"
    "\toption = {\n"
    "\t\tname = \"trade_policy_default\"\n"
)
POLICY_MOD = (
    "\t# ENIGMATIC: open to gestalts; vanilla excluded the gestalt ethic\n"
    "\n"
    "\toption = {\t# ENIGMATIC: vanilla's logistics_policy_gestalt, moved here; first, so it stays a gestalt's default\n"
    "\t\tname = \"trade_policy_logistics\"\n"
    "\n"
    "\t\tpotential = {\n"
    "\t\t\tis_gestalt = yes\n"
    "\t\t}\n"
    "\n"
    "\t\ton_enabled = {\n"
    "\t\t\thidden_effect = {\n"
    "\t\t\t\tset_trade_conversions = {\n"
    "\t\t\t\t\ttrade = 1\n"
    "\t\t\t\t}\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\n"
    "\t\ton_disabled = {\n"
    "\t\t\thidden_effect = {\n"
    "\t\t\t\tset_trade_conversions = { }\n"
    "\t\t\t}\n"
    "\t\t}\n"
    "\n"
    "\t\tAI_weight = {\n"
    "\t\t\tfactor = 2\t# above consumer goods (1), so an AI gestalt keeps vanilla's choice outside a Trade League (1000)\n"
    "\t\t}\n"
    "\t}\n"
    "\n"
    "\toption = {\n"
    "\t\tname = \"trade_policy_default\"\n"
)
ADAPTIVE_VANILLA = "\t\t\thas_tradition = tr_mercantile_adaptive_economic_policies\n"
ADAPTIVE_MOD = (
    "\t\t\tOR = {\t# ENIGMATIC: Logistics tradition 3 unlocks it for gestalts\n"
    "\t\t\t\thas_tradition = tr_mercantile_adaptive_economic_policies\n"
    "\t\t\t\thas_tradition = tr_logistics_3\n"
    "\t\t\t}\n"
)
LOGISTICS_VANILLA = "\n\tpotential = {\n\t\tis_gestalt = yes\n\t}\n"
LOGISTICS_MOD = "\n\tpotential = {\t# ENIGMATIC: off; its option moved into trade_policy\n\t\talways = no\n\t}\n"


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
    ("\ntrade_policy = {", "\nlogistics_policy = {", POLICY_VANILLA, POLICY_MOD, 1),
    ("\ntrade_policy = {", "\nlogistics_policy = {", ADAPTIVE_VANILLA, ADAPTIVE_MOD, 2),
    ("\nlogistics_policy = {", "\ndrone_policy = {", LOGISTICS_VANILLA, LOGISTICS_MOD, 1),
])
