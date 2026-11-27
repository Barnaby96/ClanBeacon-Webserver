"""Opt-in, estimate-driven OSRS killcount candidate construction.

No rates are assumed here: callers supply reviewed boss KC/hour estimates and
point-tier effort budgets. The live generation pool is not altered by import.
"""

from collections.abc import Mapping
from dataclasses import replace
from decimal import Decimal, ROUND_CEILING

from utils.osrs_generation_recipes import CalculatedPointTargetModel
from utils.osrs_procedural_effort_budget import estimate_activity_progress
from utils.osrs_tile_component_expansion import expand_single_component
from utils.osrs_tile_template_expansion import (
    KillcountTileTemplate,
    build_killcount_component_from_template,
    format_killcount_title,
)


def build_procedural_killcount_candidates(
    template,
    *,
    kills_per_hour,
    allocated_hours_by_point_value,
    round_to=5,
):
    """Generate five WOM KC candidates from explicit rates and effort budgets.

    All rates and budgets are externally supplied planning estimates, not
    measured player kill times. No quest, diary, source or team access approval
    is inferred by generating a candidate.
    """
    if not isinstance(template, KillcountTileTemplate):
        raise ValueError("A KillcountTileTemplate is required.")

    if type(round_to) is not int or round_to < 1:
        raise ValueError("round_to must be a positive integer.")

    if not isinstance(allocated_hours_by_point_value, Mapping):
        raise ValueError("Point-tier effort budgets must be a mapping.")

    if set(allocated_hours_by_point_value) != set(range(1, 6)):
        raise ValueError("Exactly five point-tier effort budgets are required.")

    if isinstance(kills_per_hour, bool):
        raise ValueError("Invalid kill rate.")

    try:
        rate = Decimal(str(kills_per_hour))
        if not rate.is_finite() or rate <= 0:
            raise ValueError("Kill rate must be finite and positive.")

        budgets = {}
        for tier in range(1, 6):
            raw = allocated_hours_by_point_value[tier]
            if isinstance(raw, bool):
                raise ValueError("Invalid effort budget.")
            hours = Decimal(str(raw))
            if not hours.is_finite() or hours <= 0:
                raise ValueError("Effort budgets must be finite and positive.")
            budgets[tier] = hours
    except (ArithmeticError, TypeError, ValueError) as error:
        raise ValueError("Invalid KC rate or effort budget.") from error

    if any(budgets[tier] <= budgets[tier - 1] for tier in range(2, 6)):
        raise ValueError("Effort budgets must increase with each point tier.")

    increment = Decimal(round_to)

    def calculate_target(tier):
        progress = estimate_activity_progress(rate, budgets[tier])
        return int((progress / increment).to_integral_value(
            rounding=ROUND_CEILING
        ) * increment)

    targets = tuple(calculate_target(tier) for tier in range(1, 6))
    if any(value < 1 for value in targets):
        raise ValueError("KC targets must be positive.")
    if any(targets[i] >= targets[i + 1] for i in range(4)):
        raise ValueError("Rounded KC targets must increase across point tiers.")

    model_id = f"{template.boss_id}_procedural_killcount"
    component = replace(
        build_killcount_component_from_template(template),
        target_model_id=model_id,
    )
    model = CalculatedPointTargetModel(model_id, calculate_target)

    return expand_single_component(
        component=component,
        target_model=model,
        title_formatter=lambda tier, target: format_killcount_title(
            template.source_name, target
        ),
        display_text_formatter=lambda tier, target: format_killcount_title(
            template.source_name, target
        ),
        explanation_formatter=lambda tier, target: (
            "Procedural KC target calculated from supplied rate and effort budget; "
            "not an observed player kill rate.",
        ),
        include_generation_note=False,
    )


def build_procedural_killcount_pool(
    templates,
    *,
    kills_per_hour_by_boss,
    allocated_hours_by_point_value,
    round_to=5,
):
    """Expand a deliberately selected set of bosses into five KC tiers each.

    Missing rate estimates fail closed; no rates, boss permissions or team
    eligibility are inferred. This does not modify the live candidate pool.
    """
    if not isinstance(templates, (tuple, list)) or not templates:
        raise ValueError("Supply a nonempty sequence of KC templates.")

    if any(not isinstance(t, KillcountTileTemplate) for t in templates):
        raise ValueError("All entries must be KillcountTileTemplate instances.")

    boss_ids = tuple(t.boss_id for t in templates)
    if len(set(boss_ids)) != len(boss_ids):
        raise ValueError("Duplicate boss IDs are not allowed.")

    if not isinstance(kills_per_hour_by_boss, Mapping):
        raise ValueError("KC/hour estimates must be a mapping.")

    if set(kills_per_hour_by_boss) != set(boss_ids):
        raise ValueError("Provide exactly one KC/hour estimate per selected boss.")

    return tuple(
        candidate
        for template in templates
        for candidate in build_procedural_killcount_candidates(
            template,
            kills_per_hour=kills_per_hour_by_boss[template.boss_id],
            allocated_hours_by_point_value=allocated_hours_by_point_value,
            round_to=round_to,
        )
    )


def allocate_killcount_hours_by_point_value(
    team_character_hours,
    *,
    tier_weights_by_point_value,
    slots_per_tier=5,
):
    """Divide a reference team's event hours across the full 25-tile board.

    The caller supplies the 1-5 point-tier weights; no difficulty curve is
    assumed or approved by this function. Five slots per tier reflects the
    existing 25-tile Bingo layout. This is an estimate, not a prediction.
    """
    if type(slots_per_tier) is not int or slots_per_tier < 1:
        raise ValueError("slots_per_tier must be a positive integer.")
    if not isinstance(tier_weights_by_point_value, Mapping):
        raise ValueError("Tier weights must be a mapping.")
    if set(tier_weights_by_point_value) != set(range(1, 6)):
        raise ValueError("Exactly five point-tier weights are required.")
    if isinstance(team_character_hours, bool):
        raise ValueError("Invalid reference-team character-hours.")
    try:
        hours = Decimal(str(team_character_hours))
        if not hours.is_finite() or hours <= 0:
            raise ValueError("Reference-team hours must be positive.")
        weights = {}
        for tier in range(1, 6):
            raw = tier_weights_by_point_value[tier]
            if isinstance(raw, bool):
                raise ValueError("Invalid tier weight.")
            value = Decimal(str(raw))
            if not value.is_finite() or value <= 0:
                raise ValueError("Tier weights must be finite and positive.")
            weights[tier] = value
    except (ArithmeticError, TypeError, ValueError) as error:
        raise ValueError("Invalid KC allocation inputs.") from error
    if any(weights[tier] <= weights[tier - 1] for tier in range(2, 6)):
        raise ValueError("Tier weights must strictly increase.")

    denominator = Decimal(slots_per_tier) * sum(weights.values())
    return {tier: hours * weights[tier] / denominator for tier in range(1, 6)}


def build_event_scaled_killcount_pool(
    templates,
    *,
    kills_per_hour_by_boss,
    team_character_hours,
    tier_weights_by_point_value,
    round_to=5,
):
    """Use supplied team capacity and tier weights with existing KC logic.

    The caller chooses the reference team and supplies reviewed boss rates.
    No WOM fetching, source access approval, board application or mutation.
    """
    budgets = allocate_killcount_hours_by_point_value(
        team_character_hours,
        tier_weights_by_point_value=tier_weights_by_point_value,
    )
    return build_procedural_killcount_pool(
        templates,
        kills_per_hour_by_boss=kills_per_hour_by_boss,
        allocated_hours_by_point_value=budgets,
        round_to=round_to,
    )
