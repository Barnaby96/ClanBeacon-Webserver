"""Provisional, editable KC/hour planning rates for procedural OSRS Bingo.

These are deliberately conservative, general-purpose planning estimates,
not actual player speeds, fixed difficulty settings, or guaranteed rates.
They were calibrated against OSRS Wiki boss money-making guide benchmark
rates in November 2026, with allowances for travel, interruptions and
non-maximal gear. Reassess when activities or game mechanics change.

Barrows measures CHESTS per hour (the WOM barrows_chests metric), not kills
of individual Barrows brothers. Calvar'ion and Artio include allowance for
Wilderness interruptions. This catalogue does not grant team/source access.

The 1-5 point-tier weights must still be supplied separately and were not
approved by creating these estimates. No live generator imports this file.
"""

from types import MappingProxyType


# First ten existing static KC bosses, keyed by their actual WOM metric IDs.
# Values intentionally sit below equipment-specific wiki benchmark rates.
PROVISIONAL_BOSS_KC_PER_HOUR = MappingProxyType({
    "zulrah": 16,             # Wiki money-making guide baseline ~20/h.
    "vorkath": 24,            # Wiki guide baseline ~30/h.
    "giant_mole": 35,         # Wiki Dharok method baseline ~50/h.
    "scurrius": 30,           # Wiki guide baseline ~40/h.
    "sarachnis": 24,          # Wiki guide baseline ~30/h.
    "barrows_chests": 10,     # Wiki guide baseline ~12 chests/h.
    "kraken": 50,             # Wiki guide baseline ~60/h.
    "dagannoth_rex": 22,      # Wiki guide baseline ~28/h.
    "calvarion": 35,          # Wiki guide baseline ~55/h; PK interruptions.
    "artio": 35,              # Wiki guide baseline ~52/h; PK interruptions.
})
