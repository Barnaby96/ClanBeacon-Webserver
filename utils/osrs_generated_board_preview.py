"""Helpers for previewing a generated OSRS Bingo board."""

from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json

from utils.board_generation import BoardAssemblyError, assemble_board_candidates
from utils.osrs_tile_capability_assessment import (
    CAPABILITY_BALANCE_BALANCED,
    CAPABILITY_BALANCE_HIGH_GAP,
    CAPABILITY_BALANCE_MODERATE_GAP,
    CAPABILITY_BALANCE_NO_PROFILE_DATA,
    CAPABILITY_BALANCE_NO_SIGNAL,
    CAPABILITY_BALANCE_UNMAPPED,
    CAPABILITY_BALANCE_ZERO_SCORE_GAP,
    assess_candidate_capability,
)
from utils.osrs_tile_catalogue import get_curated_tile_generation_candidates


CAPABILITY_GENERATION_BALANCE_BAND_ORDER = {
    CAPABILITY_BALANCE_BALANCED: 0,
    CAPABILITY_BALANCE_NO_SIGNAL: 1,
    CAPABILITY_BALANCE_NO_PROFILE_DATA: 2,
    CAPABILITY_BALANCE_UNMAPPED: 3,
    CAPABILITY_BALANCE_MODERATE_GAP: 4,
    CAPABILITY_BALANCE_HIGH_GAP: 5,
    CAPABILITY_BALANCE_ZERO_SCORE_GAP: 6,
}


def build_capability_candidate_order_key(capability_profiles):
    def candidate_order_key(candidate):
        assessment = assess_candidate_capability(
            candidate,
            capability_profiles,
        )

        return (
            CAPABILITY_GENERATION_BALANCE_BAND_ORDER.get(
                assessment.balance_band,
                99,
            ),
            assessment.zero_score_profile_count,
            assessment.score_gap or 0,
            -(
                assessment.minimum_score
                or 0
            ),
        )

    return candidate_order_key

def build_generated_board_candidate_key(candidate):
    payload = {
        "point_value": candidate.point_value,
        "primary_category": (
            candidate.primary_category.value
            if candidate.primary_category is not None
            else None
        ),
        "title": candidate.title,
        "routes": [
            {
                "route_type": route.route_type.value,
                "display_text": route.display_text,
                "target": route.target,
                "source_id": route.source_id,
                "metric_id": route.metric_id,
                "skill_id": route.skill_id,
                "boss_id": route.boss_id,
                "drop_id": route.drop_id,
                "drop_group_id": route.drop_group_id,
                "pet_id": route.pet_id,
            }
            for route in candidate.routes
        ],
        "hard_unique_tags": sorted(
            candidate.all_hard_unique_tags
        ),
    }

    return hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            default=str,
        ).encode("utf-8")
    ).hexdigest()

@dataclass(frozen=True)
class GeneratedBoardPreviewRow:
    tile_key: str
    point_value: int
    category: str
    title: str
    hard_unique_tags: tuple
    route_descriptions: tuple
    capability_score_field: str | None = None
    capability_score_field_label: str | None = None
    capability_balance_band: str | None = None
    capability_warning_level: str | None = None
    capability_summary_text: str | None = None


@dataclass(frozen=True)
class GeneratedBoardPreviewSummary:
    candidate_count: int
    counts_by_point_value: dict
    counts_by_primary_category: dict
    rows_by_point_value: dict
    capability_ordering_applied: bool = False
    capability_ordering_fell_back: bool = False
    capability_ordering_fallback_reason: str | None = None


def build_generated_board_preview_row(
    candidate,
    capability_profiles=None,
):
    capability_assessment = None

    if capability_profiles is not None:
        capability_assessment = assess_candidate_capability(
            candidate,
            capability_profiles,
        )

    return GeneratedBoardPreviewRow(
        tile_key=build_generated_board_candidate_key(candidate),
        point_value=candidate.point_value,
        category=candidate.primary_category.value,
        title=candidate.title,
        hard_unique_tags=tuple(
            sorted(
                candidate.all_hard_unique_tags
            )
        ),
        route_descriptions=tuple(
            route.display_text
            for route in candidate.routes
        ),
        capability_score_field=(
            capability_assessment.capability_score_field
            if capability_assessment is not None
            else None
        ),
        capability_score_field_label=(
            capability_assessment.score_field_label
            if capability_assessment is not None
            else None
        ),
        capability_balance_band=(
            capability_assessment.balance_band
            if capability_assessment is not None
            else None
        ),
        capability_warning_level=(
            capability_assessment.warning_level
            if capability_assessment is not None
            else None
        ),
        capability_summary_text=(
            capability_assessment.summary_text
            if capability_assessment is not None
            else None
        ),
    )


def build_generated_board_preview_summary(
    board,
    capability_profiles=None,
    capability_ordering_applied=False,
    capability_ordering_fell_back=False,
    capability_ordering_fallback_reason=None,
):
    rows = [
        build_generated_board_preview_row(
            candidate,
            capability_profiles=capability_profiles,
        )
        for candidate in board.candidates
    ]

    rows_by_point_value = defaultdict(
        list
    )

    for row in rows:
        rows_by_point_value[row.point_value].append(
            row
        )

    return GeneratedBoardPreviewSummary(
        candidate_count=len(rows),
        counts_by_point_value=dict(
            sorted(
                Counter(
                    row.point_value
                    for row in rows
                ).items()
            )
        ),
        counts_by_primary_category=dict(
            sorted(
                Counter(
                    row.category
                    for row in rows
                ).items()
            )
        ),
        rows_by_point_value={
            point_value: tuple(point_rows)
            for point_value, point_rows in sorted(
                rows_by_point_value.items()
            )
        },
        capability_ordering_applied=capability_ordering_applied,
        capability_ordering_fell_back=capability_ordering_fell_back,
        capability_ordering_fallback_reason=capability_ordering_fallback_reason,
    )


def get_candidate_by_generated_board_key(candidates):
    return {
        build_generated_board_candidate_key(candidate): candidate
        for candidate in candidates
    }


def build_verified_killcount_route_access_profiles(candidates):
    """Build verified KC route metadata for the EXISTING team evaluator.

    This is an opt-in metadata helper, not an access approval. It only
    supplies reviewed registry profiles for single-route WOM KC tiles.
    Unknown/unverified sources receive no metadata and consequently
    remain unknown in build_candidate_access_by_team(). The team
    evaluator still checks each player's full mandatory skill gates.
    Other tile types and the default organiser workflow are untouched.
    """
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_content_access import (
        ContentAccessError,
        build_access_profile_for_content,
        get_content_access_requirement,
    )

    if not isinstance(candidates, (tuple, list)):
        raise ValueError("KC route metadata requires a candidate sequence.")

    profiles = {}
    for candidate in candidates:
        if not isinstance(candidate, TileCandidate):
            raise ValueError("Invalid KC metadata candidate.")
        if candidate.primary_category != TileCategory.KILLCOUNT:
            continue
        if len(candidate.routes) != 1:
            continue

        route = candidate.routes[0]
        if (
            route.route_type != TileCategory.KILLCOUNT
            or route.tracking_source != TrackingSource.WOM
            or not isinstance(route.source_id, str)
            or not route.source_id
            or route.source_id != route.source_id.strip()
            or not isinstance(route.boss_id, str)
            or not route.boss_id
        ):
            continue

        try:
            requirement = get_content_access_requirement(route.source_id)
        except ContentAccessError:
            # Unreviewed sources remain unknown; do not infer permission.
            continue
        if requirement.requirements_verified is not True:
            continue

        key = build_generated_board_candidate_key(candidate)
        if key in profiles:
            raise ValueError("Ambiguous duplicate KC candidate identity.")
        profiles[key] = ({
            "access_profile": build_access_profile_for_content(route.source_id),
            "requirements_verified": True,
        },)

    return profiles


def build_reviewed_barrows_drop_route_access_profiles(candidates):
    """Supply opt-in, source-reviewed metadata for the 53 known Barrows drops.

    The static item/group review below is independent of the catalogue's
    group declarations. Any catalogue drift invalidates ALL Barrows metadata,
    rather than automatically approving unfamiliar items or group routes.
    Source access is separately checked by the reviewed registry and the
    existing team assessor; no quest logs or extra WOM requests are used.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)):
        return {}

    # Independent, explicitly reviewed Barrows reward equipment list.
    # https://oldschool.runescape.wiki/w/Barrows
    # https://oldschool.runescape.wiki/w/Chest_(Barrows)
    sets = {
        "ahrim's_set": frozenset((
            "ahrim’s_hood", "ahrim’s_robeskirt", "ahrim’s_robetop", "ahrim’s_staff",
        )),
        "dharok's_set": frozenset((
            "dharok’s_greataxe", "dharok’s_helm", "dharok’s_platebody", "dharok’s_platelegs",
        )),
        "guthan's_set": frozenset((
            "guthan’s_chainskirt", "guthan’s_helm", "guthan’s_platebody", "guthan’s_warspear",
        )),
        "karil's_set": frozenset((
            "karil’s_coif", "karil’s_crossbow", "karil’s_leatherskirt", "karil’s_leathertop",
        )),
        "torag's_set": frozenset((
            "torag’s_hammers", "torag’s_helm", "torag’s_platebody", "torag’s_platelegs",
        )),
        "verac's_set": frozenset((
            "verac’s_brassard", "verac’s_flail", "verac’s_helm", "verac’s_plateskirt",
        )),
    }
    all_items = frozenset().union(*sets.values())
    if len(all_items) != 24:
        return {}
    expected_groups = dict(sets)
    expected_groups['barrows_brothers_unique'] = all_items
    expected_counts = {group_id: 4 for group_id in sets}
    expected_counts['barrows_brothers_unique'] = 29

    # Fail closed on changed content, duplications, unknown items, or even a
    # wrong but otherwise syntactically valid catalogue group definition.
    if len(candidates) != 53 or any(
        not isinstance(candidate, TileCandidate)
        or candidate.primary_category != TileCategory.DROP
        or len(candidate.routes) != 1
        for candidate in candidates
    ):
        return {}
    counts = Counter()
    generic_count = 0
    reviewed_keys = set()
    for candidate in candidates:
        route = candidate.routes[0]
        group_id = route.drop_group_id
        if (
            route.route_type != TileCategory.DROP
            or route.source_id != 'barrows_brothers'
            or route.tracking_source != TrackingSource.DINK
            or group_id not in expected_groups
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or (
                route.drop_id is not None
                and route.drop_id not in expected_groups[group_id]
            )
        ):
            return {}
        definition = get_drop_group_definition(group_id)
        if (
            definition is None
            or tuple(definition.source_ids) != ('barrows_brothers',)
            or len(definition.drop_ids) != len(expected_groups[group_id])
            or frozenset(definition.drop_ids) != expected_groups[group_id]
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in reviewed_keys:
            return {}
        reviewed_keys.add(key)
        if route.drop_id is None:
            if group_id != 'barrows_brothers_unique' or route.target not in (1, 2, 3, 4, 5):
                return {}
            generic_count += 1
        counts[group_id] += 1
    if counts != expected_counts or generic_count != 5:
        return {}

    # Explicitly reviewed access facts: Priest in Peril unlocks Morytania;
    # starting His Faithful Servants enables entering Barrows crypts.
    # Completion of that miniquest is NOT a requirement to obtain equipment.
    # Under the agreed policy, quest access is presumed on skill eligibility.
    review = {
        'source_id': 'barrows_brothers',
        'content_id': 'barrows_brothers',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Barrows',
            'https://oldschool.runescape.wiki/w/Priest_in_Peril',
            'https://oldschool.runescape.wiki/w/His_Faithful_Servants',
        ),
    }
    source_profiles = build_reviewed_drop_source_access_profiles(
        ('barrows_brothers',), access_review_records=(review,),
    )
    if 'barrows_brothers' not in source_profiles:
        return {}

    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
    }


def build_reviewed_zulrah_drop_route_access_profiles(candidates):
    """Opt-in DROP metadata for precisely the 19 independently reviewed Zulrah tiles.

    The fixed item lists are independent of the curated DROP group definitions;
    altered definitions, sources, counting rules, items, or target variants
    invalidate the entire reviewed Zulrah source, rather than expanding scope.
    Actual team access still goes through the existing reviewed-source registry
    and WOM-backed team evaluator. No extra data retrieval or quest-log checks.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 19:
        return {}

    # Independent OSRS Wiki source: Zulrah drop table and collection log.
    # https://oldschool.runescape.wiki/w/Zulrah
    # https://oldschool.runescape.wiki/w/Collection_log
    expected_groups = {
        'mutagen': frozenset(('tanzanite_mutagen', 'magma_mutagen')),
        'zulrah_fang': frozenset(('tanzanite_fang', 'magic_fang')),
        'zulrah_uniques': frozenset((
            'tanzanite_fang', 'magic_fang', 'serpentine_visage',
            'tanzanite_mutagen', 'magma_mutagen', 'jar_of_swamp',
        )),
    }
    expected_counts = {'mutagen': 4, 'zulrah_fang': 4, 'zulrah_uniques': 11}
    expected_generic_targets = {
        'mutagen': frozenset((1, 2)),
        'zulrah_fang': frozenset((1, 2)),
        'zulrah_uniques': frozenset((1, 2, 3, 4, 5)),
    }
    counts = Counter()
    generic_targets = {group: set() for group in expected_groups}
    specific_items = {group: set() for group in expected_groups}
    seen_keys = set()

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}
        route = candidate.routes[0]
        group_id = route.drop_group_id
        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != 'zulrah'
            or group_id not in expected_groups
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (route.drop_id is not None and route.drop_id not in expected_groups[group_id])
        ):
            return {}
        definition = get_drop_group_definition(group_id)
        if (
            definition is None
            or tuple(definition.source_ids) != ('zulrah',)
            or len(definition.drop_ids) != len(expected_groups[group_id])
            or frozenset(definition.drop_ids) != expected_groups[group_id]
            or tuple(definition.drop_counting_modes)
                != ('distinct_drops',) * len(expected_groups[group_id])
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in seen_keys:
            return {}
        seen_keys.add(key)
        counts[group_id] += 1
        if route.drop_id is None:
            if route.target not in expected_generic_targets[group_id]:
                return {}
            if route.target in generic_targets[group_id]:
                return {}
            generic_targets[group_id].add(route.target)
        else:
            if route.target != 1 or route.drop_id in specific_items[group_id]:
                return {}
            specific_items[group_id].add(route.drop_id)

    if (
        counts != expected_counts
        or any(generic_targets[group] != expected_generic_targets[group]
               or specific_items[group] != expected_groups[group]
               for group in expected_groups)
    ):
        return {}

    # Zulrah is accessible after Regicide. Use existing reviewed quest chain,
    # including the verified 25 Ranged, 10 Crafting and 56 Agility skill gates.
    # https://oldschool.runescape.wiki/w/Zulrah/Strategies
    # https://oldschool.runescape.wiki/w/Regicide
    review = {
        'source_id': 'zulrah',
        'content_id': 'zulrah',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Zulrah',
            'https://oldschool.runescape.wiki/w/Zulrah/Strategies',
            'https://oldschool.runescape.wiki/w/Regicide',
        ),
    }
    profiles = build_reviewed_drop_source_access_profiles(
        ('zulrah',), access_review_records=(review,),
    )
    if 'zulrah' not in profiles:
        return {}

    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
    }


def build_reviewed_rex_drop_route_access_profiles(candidates):
    """Opt-in access metadata for exactly eight reviewed Dagannoth Rex DROP tiles.

    Independent fixed item/source definitions prevent catalogue drift from
    automatically widening approval. Source access and all team evidence
    are still assessed by the existing reviewed-source registry/evaluator.
    This does not imply that DINK's acquisition-source attribution has been
    verified end-to-end against live drop events.
    """
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 8:
        return {}

    # Independently checked against the Dagannoth Rex drop table.
    # Rock-shell armour has alternative acquisition methods; a qualifying
    # event must attribute a DROP to Rex, not merely inventory possession.
    # https://oldschool.runescape.wiki/w/Dagannoth_Rex
    # https://oldschool.runescape.wiki/w/Rock-shell_plate
    # https://oldschool.runescape.wiki/w/Rock-shell_legs
    group_id = 'dagannoth_rex_uniques'
    items = frozenset((
        'warrior_ring', 'berserker_ring',
        'rock_shell_legs', 'rock_shell_plate',
    ))
    expected_targets = frozenset((1, 2, 3, 4))
    observed_generic_targets = set()
    observed_items = set()
    seen_keys = set()

    definition = get_drop_group_definition(group_id)
    if (
        definition is None
        or tuple(definition.source_ids) != ('dagannoth_rex',)
        or len(definition.drop_ids) != len(items)
        or frozenset(definition.drop_ids) != items
        or tuple(definition.drop_counting_modes) != ('distinct_drops',) * 4
    ):
        return {}

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}
        route = candidate.routes[0]
        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != 'dagannoth_rex'
            or route.drop_group_id != group_id
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (route.drop_id is not None and route.drop_id not in items)
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in seen_keys:
            return {}
        seen_keys.add(key)
        if route.drop_id is None:
            if (
                route.target not in expected_targets
                or route.target in observed_generic_targets
            ):
                return {}
            observed_generic_targets.add(route.target)
        else:
            if route.target != 1 or route.drop_id in observed_items:
                return {}
            observed_items.add(route.drop_id)

    if observed_generic_targets != expected_targets or observed_items != items:
        return {}

    # No mandatory numeric gate is recorded by the currently verified Rex
    # profile. Waterbirth Island's pet-rock/second-player and thrownaxe
    # route (or 85 Agility shortcut) are practical alternatives, not a
    # universal mandatory 85 Agility gate.
    # https://oldschool.runescape.wiki/w/Waterbirth_Island_Dungeon
    # https://oldschool.runescape.wiki/w/Dagannoth_Kings
    review = {
        'source_id': 'dagannoth_rex',
        'content_id': 'dagannoth_rex',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Dagannoth_Rex',
            'https://oldschool.runescape.wiki/w/Waterbirth_Island_Dungeon',
            'https://oldschool.runescape.wiki/w/Dagannoth_Kings',
        ),
    }
    profiles = build_reviewed_drop_source_access_profiles(
        ('dagannoth_rex',), access_review_records=(review,),
    )
    if 'dagannoth_rex' not in profiles:
        return {}

    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
    }


def _build_reviewed_other_dagannoth_drop_route_access_profiles(
    candidates, source_id,
):
    """Validate an exact Prime or Supreme DROP set before reviewing access.

    Source/item mappings are fixed independently of the mutable catalogue.
    This verifies source requirements, not live Dink drop-origin attribution.
    """
    from utils.board_generation import (
        TileCandidate, TileCategory, TrackingSource,
    )
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    reviewed = {
        'dagannoth_prime': (
            'dagannoth_prime_uniques',
            frozenset((
                'seers_ring', 'skeletal_bottoms',
                'skeletal_top', 'mud_battlestaff',
            )),
            'https://oldschool.runescape.wiki/w/Dagannoth_Prime',
        ),
        'dagannoth_supreme': (
            'dagannoth_supreme_uniques',
            frozenset((
                'archers_ring', 'spined_chaps',
                'spined_body', 'seercull',
            )),
            'https://oldschool.runescape.wiki/w/Dagannoth_Supreme',
        ),
    }

    if source_id not in reviewed:
        return {}

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 8:
        return {}

    group_id, items, boss_reference = reviewed[source_id]
    expected_targets = frozenset((1, 2, 3, 4))

    definition = get_drop_group_definition(group_id)

    if (
        definition is None
        or tuple(definition.source_ids) != (source_id,)
        or len(definition.drop_ids) != len(items)
        or frozenset(definition.drop_ids) != items
        or tuple(definition.drop_counting_modes)
        != ('distinct_drops',) * 4
    ):
        return {}

    observed_generic_targets = set()
    observed_items = set()
    seen_keys = set()

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}

        route = candidate.routes[0]

        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != source_id
            or route.drop_group_id != group_id
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (
                route.drop_id is not None
                and route.drop_id not in items
            )
        ):
            return {}

        key = build_generated_board_candidate_key(candidate)

        if key in seen_keys:
            return {}

        seen_keys.add(key)

        if route.drop_id is None:
            if (
                route.target not in expected_targets
                or route.target in observed_generic_targets
            ):
                return {}

            observed_generic_targets.add(route.target)
        else:
            if (
                route.target != 1
                or route.drop_id in observed_items
            ):
                return {}

            observed_items.add(route.drop_id)

    if (
        observed_generic_targets != expected_targets
        or observed_items != items
    ):
        return {}

    # The normal Waterbirth Island Dungeon route has alternatives.
    # The 85 Agility shortcut and Slayer-only lair are not mandatory.
    # These requirements do not establish individual combat readiness.
    review = {
        'source_id': source_id,
        'content_id': source_id,
        'requirements_reviewed': True,
        'evidence_refs': (
            boss_reference,
            'https://oldschool.runescape.wiki/w/Waterbirth_Island_Dungeon',
            'https://oldschool.runescape.wiki/w/Dagannoth_Kings',
        ),
    }

    profiles = build_reviewed_drop_source_access_profiles(
        (source_id,),
        access_review_records=(review,),
    )

    if source_id not in profiles:
        return {}

    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }

    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
    }


def build_reviewed_prime_drop_route_access_profiles(candidates):
    """Return reviewed metadata for exactly eight Prime DROP tiles."""
    return _build_reviewed_other_dagannoth_drop_route_access_profiles(
        candidates, 'dagannoth_prime',
    )


def build_reviewed_supreme_drop_route_access_profiles(candidates):
    """Return reviewed metadata for exactly eight Supreme DROP tiles."""
    return _build_reviewed_other_dagannoth_drop_route_access_profiles(
        candidates, 'dagannoth_supreme',
    )


def build_reviewed_five_boss_drop_route_access_profiles(candidates):
    """Supply opt-in reviewed DROP-group metadata for five curated bosses.

    Exact source, item, counting-mode and target lists are independent of
    the mutable DROP catalogue. Each entire source fails closed if its
    catalogue changes; unaffected reviewed sources can remain available.
    This is not verification of the live DINK drop-origin pipeline.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)):
        return {}

    # Independently checked acquisition sources:
    # https://oldschool.runescape.wiki/w/Vorkath
    # https://oldschool.runescape.wiki/w/Kraken
    # https://oldschool.runescape.wiki/w/Sarachnis
    # https://oldschool.runescape.wiki/w/Giant_Mole
    # https://oldschool.runescape.wiki/w/Scurrius
    # Giant Mole's ordinary mole skin uses item_quantity and is deliberately
    # NOT a distinct unique. A full trident is the Kraken boss variant.
    specs = {
        'vorkath': {
            'group': 'vorkath_uniques', 'count': 6,
            'items': ('skeletal_visage', 'dragonbone_necklace', 'jar_of_decay'),
            'modes': ('distinct_drops',) * 3, 'targets': (1, 2, 3),
            'specific': ('skeletal_visage', 'dragonbone_necklace', 'jar_of_decay'),
            'refs': ('https://oldschool.runescape.wiki/w/Vorkath',
                     'https://oldschool.runescape.wiki/w/Dragon_Slayer_II'),
        },
        'kraken': {
            'group': 'kraken_unique', 'count': 4,
            'items': ('trident_of_the_seas_(full)', 'jar_of_dirt'),
            'modes': ('distinct_drops',) * 2, 'targets': (1, 2),
            'specific': ('trident_of_the_seas_(full)', 'jar_of_dirt'),
            'refs': ('https://oldschool.runescape.wiki/w/Kraken',
                     'https://oldschool.runescape.wiki/w/Trident_of_the_seas_(full)'),
        },
        'sarachnis': {
            'group': 'sarachnis_unique', 'count': 4,
            'items': ('sarachnis_cudgel', 'jar_of_eyes'),
            'modes': ('distinct_drops',) * 2, 'targets': (1, 2),
            'specific': ('sarachnis_cudgel', 'jar_of_eyes'),
            'refs': ('https://oldschool.runescape.wiki/w/Sarachnis',),
        },
        'giant_mole': {
            'group': 'giant_mole_unique', 'count': 2,
            'items': ('immaculate_mole_skin', 'mole_skin'),
            'modes': ('distinct_drops', 'item_quantity'), 'targets': (1,),
            'specific': ('immaculate_mole_skin',),
            'refs': ('https://oldschool.runescape.wiki/w/Giant_Mole',
                     'https://oldschool.runescape.wiki/w/Immaculate_mole_skin'),
        },
        'scurrius': {
            'group': 'scurrius_unique', 'count': 2,
            'items': ("scurrius'_spine",),
            'modes': ('distinct_drops',), 'targets': (1,),
            'specific': ("scurrius'_spine",),
            'refs': ('https://oldschool.runescape.wiki/w/Scurrius',),
        },
    }

    # Bucket by group ID OR source ID so a single altered source or group
    # identifier is still recognised as a review failure, not approved.
    by_source = {source: [] for source in specs}
    for candidate in candidates:
        if not isinstance(candidate, TileCandidate) or len(candidate.routes) != 1:
            return {}
        route = candidate.routes[0]
        matches = [source for source, spec in specs.items()
                   if route.source_id == source
                   or route.drop_group_id == spec['group']]
        if len(matches) != 1:
            return {}
        by_source[matches[0]].append(candidate)

    metadata_by_key = {}
    for source, spec in specs.items():
        subset = by_source[source]
        if len(subset) != spec['count']:
            continue
        definition = get_drop_group_definition(spec['group'])
        items = spec['items']
        if (
            definition is None
            or tuple(definition.source_ids) != (source,)
            or tuple(definition.drop_ids) != items
            or tuple(definition.drop_counting_modes) != spec['modes']
            or tuple(definition.distinct_drop_ids) != spec['specific']
        ):
            continue
        seen_keys = set()
        generic = set()
        specific = set()
        valid = True
        for candidate in subset:
            route = candidate.routes[0]
            if (
                candidate.primary_category != TileCategory.DROP
                or route.route_type != TileCategory.DROP
                or route.tracking_source != TrackingSource.DINK
                or route.source_id != source
                or route.drop_group_id != spec['group']
                or route.boss_id is not None
                or route.pet_id is not None
                or route.pet_group_id is not None
                or route.metric_id is not None
                or route.skill_id is not None
            ):
                valid = False
                break
            key = build_generated_board_candidate_key(candidate)
            if key in seen_keys:
                valid = False
                break
            seen_keys.add(key)
            if route.drop_id is None:
                if route.target not in spec['targets'] or route.target in generic:
                    valid = False
                    break
                generic.add(route.target)
            elif (
                route.drop_id not in spec['specific']
                or route.target != 1
                or route.drop_id in specific
            ):
                valid = False
                break
            else:
                specific.add(route.drop_id)
        if (
            not valid
            or generic != set(spec['targets'])
            or specific != set(spec['specific'])
        ):
            continue
        review = {
            'source_id': source,
            'content_id': source,
            'requirements_reviewed': True,
            'evidence_refs': spec['refs'],
        }
        reviewed = build_reviewed_drop_source_access_profiles(
            (source,), access_review_records=(review,),
        )
        if source not in reviewed:
            continue
        metadata = {
            'group_source_mapping_verified': True,
            'source_access_review_records': (review,),
        }
        for candidate in subset:
            metadata_by_key[build_generated_board_candidate_key(candidate)] = (
                metadata,
            )
    return metadata_by_key


def build_reviewed_lunar_chest_drop_route_access_profiles(candidates):
    """Opt-in metadata for exactly 29 reviewed Lunar Chest DROP candidates.

    Review scope: 12 Moon equipment pieces, three four-piece sets, and five
    unique-count targets. A changed source, item, group, target or counting
    rule fails closed. Quest completion is presumed on skill eligibility.
    This does NOT prove live DINK source attribution or combat readiness.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 29:
        return {}

    # Independently reviewed against published Lunar Chest, Moon equipment,
    # and Perilous Moons pages. Darts are not part of the 12 equipment items.
    # https://oldschool.runescape.wiki/w/Lunar_Chest
    # https://oldschool.runescape.wiki/w/Moon_equipment
    # https://oldschool.runescape.wiki/w/Perilous_Moons
    blood = (
        'blood_moon_helm', 'blood_moon_chestplate',
        'blood_moon_tassets', 'dual_macuahuitl',
    )
    blue = (
        'blue_moon_helm', 'blue_moon_chestplate',
        'blue_moon_tassets', 'blue_moon_spear',
    )
    eclipse = (
        'eclipse_moon_helm', 'eclipse_moon_chestplate',
        'eclipse_moon_tassets', 'eclipse_atlatl',
    )
    all_items = eclipse + blue + blood
    expected_groups = {
        'blood_moon_set': blood,
        'blue_moon_set': blue,
        'eclipse_moon_set': eclipse,
        'lunar_chest_uniques': all_items,
    }
    expected_counts = {
        'blood_moon_set': 4,
        'blue_moon_set': 4,
        'eclipse_moon_set': 4,
        'lunar_chest_uniques': 17,
    }
    expected_generic_targets = {
        'blood_moon_set': frozenset(),
        'blue_moon_set': frozenset(),
        'eclipse_moon_set': frozenset(),
        'lunar_chest_uniques': frozenset((1, 2, 3, 4, 5)),
    }
    counts = Counter()
    generic_targets = {group: set() for group in expected_groups}
    specific_items = {group: set() for group in expected_groups}
    seen_keys = set()

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}
        route = candidate.routes[0]
        group_id = route.drop_group_id
        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != 'lunar_chest'
            or group_id not in expected_groups
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (route.drop_id is not None
                and route.drop_id not in expected_groups[group_id])
        ):
            return {}
        definition = get_drop_group_definition(group_id)
        if (
            definition is None
            or tuple(definition.source_ids) != ('lunar_chest',)
            or tuple(definition.drop_ids) != expected_groups[group_id]
            or tuple(definition.drop_counting_modes)
                != ('distinct_drops',) * len(expected_groups[group_id])
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in seen_keys:
            return {}
        seen_keys.add(key)
        counts[group_id] += 1
        if route.drop_id is None:
            if (
                route.target not in expected_generic_targets[group_id]
                or route.target in generic_targets[group_id]
            ):
                return {}
            generic_targets[group_id].add(route.target)
        else:
            if route.target != 1 or route.drop_id in specific_items[group_id]:
                return {}
            specific_items[group_id].add(route.drop_id)

    if (
        counts != expected_counts
        or any(
            generic_targets[group] != expected_generic_targets[group]
            or specific_items[group] != set(items)
            for group, items in expected_groups.items()
        )
    ):
        return {}

    # Perilous Moons unlocks the chest, with Twilight's Promise inherited.
    # The chest's first opening follows defeating all three Moons once.
    # Combat capability and live DINK provenance are outside this access gate.
    review = {
        'source_id': 'lunar_chest',
        'content_id': 'lunar_chest',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Lunar_Chest',
            'https://oldschool.runescape.wiki/w/Perilous_Moons',
            'https://oldschool.runescape.wiki/w/Moon_equipment',
        ),
    }
    profiles = build_reviewed_drop_source_access_profiles(
        ('lunar_chest',), access_review_records=(review,),
    )
    if 'lunar_chest' not in profiles:
        return {}
    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
    }


def build_reviewed_chambers_drop_route_access_profiles(candidates):
    """Verify all 24 Chambers DROP routes, approve only 20 standard rewards.

    All three group definitions and every candidate must exactly match the
    frozen review. Timed Challenge Mode-only tertiary rewards (four routes)
    are deliberately unapproved; including them in the assessed candidate
    set prevents legacy fallback in the opt-in procedural generator.
    This does not establish live DINK source attribution or raid preparedness.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 24:
        return {}

    # Source review: OSRS Wiki Chambers of Xeric rewards and Challenge Mode.
    # The maintained catalogue spells Dinh's bulwark with a curly apostrophe.
    # https://oldschool.runescape.wiki/w/Chambers_of_Xeric
    # https://oldschool.runescape.wiki/w/Chambers_of_Xeric/Challenge_Mode
    ancestral = (
        'ancestral_hat', 'ancestral_robe_top', 'ancestral_robe_bottom',
    )
    uniques = (
        'arcane_prayer_scroll', 'dexterous_prayer_scroll',
        'twisted_buckler', 'dragon_hunter_crossbow', 'dinh’s_bulwark',
        'ancestral_hat', 'ancestral_robe_top', 'ancestral_robe_bottom',
        'dragon_claws', 'elder_maul', 'kodai_insignia', 'twisted_bow',
    )
    challenge_only = ('metamorphic_dust', 'twisted_ancestral_colour_kit')
    expected_groups = {
        'ancestral_set': ancestral,
        'chambers_of_xeric_uniques': uniques,
        'chambers_of_xeric_tertiary': challenge_only,
    }
    expected_counts = {
        'ancestral_set': 3,
        'chambers_of_xeric_uniques': 17,
        'chambers_of_xeric_tertiary': 4,
    }
    expected_generic_targets = {
        'ancestral_set': frozenset(),
        'chambers_of_xeric_uniques': frozenset((1, 2, 3, 4, 5)),
        'chambers_of_xeric_tertiary': frozenset((1, 2)),
    }
    counts = Counter()
    generic_targets = {group: set() for group in expected_groups}
    specific_items = {group: set() for group in expected_groups}
    seen_keys = set()

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}
        route = candidate.routes[0]
        group_id = route.drop_group_id
        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != 'chambers_of_xeric'
            or group_id not in expected_groups
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (route.drop_id is not None
                and route.drop_id not in expected_groups[group_id])
        ):
            return {}
        definition = get_drop_group_definition(group_id)
        if (
            definition is None
            or tuple(definition.source_ids) != ('chambers_of_xeric',)
            or tuple(definition.drop_ids) != expected_groups[group_id]
            or tuple(definition.drop_counting_modes)
               != ('distinct_drops',) * len(expected_groups[group_id])
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in seen_keys:
            return {}
        seen_keys.add(key)
        counts[group_id] += 1
        if route.drop_id is None:
            if (
                route.target not in expected_generic_targets[group_id]
                or route.target in generic_targets[group_id]
            ):
                return {}
            generic_targets[group_id].add(route.target)
        else:
            if route.target != 1 or route.drop_id in specific_items[group_id]:
                return {}
            specific_items[group_id].add(route.drop_id)

    if (
        counts != expected_counts
        or any(
            generic_targets[group] != expected_generic_targets[group]
            or specific_items[group] != set(items)
            for group, items in expected_groups.items()
        )
    ):
        return {}

    # No mandatory numeric entrance requirements; combat proficiency and
    # special room skills remain practical considerations, not invented gates.
    # Challenge Mode kit/dust require a timed CM completion, and stay excluded.
    review = {
        'source_id': 'chambers_of_xeric',
        'content_id': 'chambers_of_xeric',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Chambers_of_Xeric',
            'https://oldschool.runescape.wiki/w/Chambers_of_Xeric/Challenge_Mode',
        ),
    }
    profiles = build_reviewed_drop_source_access_profiles(
        ('chambers_of_xeric',), access_review_records=(review,),
    )
    if 'chambers_of_xeric' not in profiles:
        return {}
    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
        if candidate.routes[0].drop_group_id != 'chambers_of_xeric_tertiary'
    }


def build_reviewed_theatre_of_blood_drop_route_access_profiles(candidates):
    """Verify all 21 Theatre DROP routes, approve only 15 standard rewards.

    All three group definitions and every candidate must exactly match the
    frozen review. Timed Hard Mode tertiary rewards (six routes) are excluded;
    reviewing them prevents legacy fallback in the opt-in generator.
    This does not establish live DINK attribution or raid combat readiness.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 21:
        return {}

    # Independent reward and access review: normal and Hard Mode ToB.
    # https://oldschool.runescape.wiki/w/Theatre_of_Blood
    # https://oldschool.runescape.wiki/w/Theatre_of_Blood/Hard_Mode
    # https://oldschool.runescape.wiki/w/Priest_in_Peril
    justiciar = (
        'justiciar_faceguard', 'justiciar_chestguard', 'justiciar_legguards',
    )
    uniques = (
        'avernic_defender_hilt', 'ghrazi_rapier',
        'sanguinesti_staff_(uncharged)', 'justiciar_faceguard',
        'justiciar_chestguard', 'justiciar_legguards',
        'scythe_of_vitur_(uncharged)',
    )
    hard_mode_only = (
        'sanguine_dust', 'holy_ornament_kit', 'sanguine_ornament_kit',
    )
    expected_groups = {
        'justiciar_set': justiciar,
        'theatre_of_blood_uniques': uniques,
        'theatre_of_blood_tertiary': hard_mode_only,
    }
    expected_counts = {
        'justiciar_set': 3,
        'theatre_of_blood_uniques': 12,
        'theatre_of_blood_tertiary': 6,
    }
    expected_generic_targets = {
        'justiciar_set': frozenset(),
        'theatre_of_blood_uniques': frozenset((1, 2, 3, 4, 5)),
        'theatre_of_blood_tertiary': frozenset((1, 2, 3)),
    }
    counts = Counter()
    generic_targets = {group: set() for group in expected_groups}
    specific_items = {group: set() for group in expected_groups}
    seen_keys = set()

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}
        route = candidate.routes[0]
        group_id = route.drop_group_id
        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != 'theatre_of_blood'
            or group_id not in expected_groups
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (route.drop_id is not None
                and route.drop_id not in expected_groups[group_id])
        ):
            return {}
        definition = get_drop_group_definition(group_id)
        if (
            definition is None
            or tuple(definition.source_ids) != ('theatre_of_blood',)
            or tuple(definition.drop_ids) != expected_groups[group_id]
            or tuple(definition.drop_counting_modes)
               != ('distinct_drops',) * len(expected_groups[group_id])
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in seen_keys:
            return {}
        seen_keys.add(key)
        counts[group_id] += 1
        if route.drop_id is None:
            if (
                route.target not in expected_generic_targets[group_id]
                or route.target in generic_targets[group_id]
            ):
                return {}
            generic_targets[group_id].add(route.target)
        else:
            if route.target != 1 or route.drop_id in specific_items[group_id]:
                return {}
            specific_items[group_id].add(route.drop_id)

    if (
        counts != expected_counts
        or any(
            generic_targets[group] != expected_generic_targets[group]
            or specific_items[group] != set(items)
            for group, items in expected_groups.items()
        )
    ):
        return {}

    # Priest in Peril is the mandatory entry quest. No numerical skill
    # entry threshold is invented. Practical combat proficiency is separate.
    # Hard Mode dust/kits need timed HM completions and remain unapproved.
    review = {
        'source_id': 'theatre_of_blood',
        'content_id': 'theatre_of_blood',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Theatre_of_Blood',
            'https://oldschool.runescape.wiki/w/Theatre_of_Blood/Hard_Mode',
            'https://oldschool.runescape.wiki/w/Priest_in_Peril',
        ),
    }
    profiles = build_reviewed_drop_source_access_profiles(
        ('theatre_of_blood',), access_review_records=(review,),
    )
    if 'theatre_of_blood' not in profiles:
        return {}
    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
        if candidate.routes[0].drop_group_id != 'theatre_of_blood_tertiary'
    }


def build_reviewed_tombs_of_amascut_drop_route_access_profiles(candidates):
    """Approve only the exact 15 source-reviewed Tombs of Amascut DROP routes.

    Freeze the reward lists, targets, group membership and source id, failing
    closed on unexpected or duplicate route definitions. All seven uniques
    can technically drop at all invocation levels, though low raid levels
    may impose an extra 1/50 roll; this is NOT a difficulty assessment.
    No independent evidence of DINK source attribution is established here.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 15:
        return {}

    # Source review: Tombs of Amascut item rewards and quest access.
    # https://oldschool.runescape.wiki/w/Tombs_of_Amascut
    # https://oldschool.runescape.wiki/w/Chest_(Tombs_of_Amascut)
    # https://oldschool.runescape.wiki/w/Beneath_Cursed_Sands
    masori = (
        'masori_mask', 'masori_body', 'masori_chaps',
    )
    uniques = (
        'osmumten’s_fang', 'lightbearer', 'elidinis’_ward',
        'masori_mask', 'masori_body', 'masori_chaps',
        'tumeken’s_shadow',
    )
    expected_groups = {
        'masori_set': masori,
        'tombs_of_amascut_uniques': uniques,
    }
    expected_counts = {
        'masori_set': 3,
        'tombs_of_amascut_uniques': 12,
    }
    expected_generic_targets = {
        'masori_set': frozenset(),
        'tombs_of_amascut_uniques': frozenset((1, 2, 3, 4, 5)),
    }
    counts = Counter()
    generic_targets = {group: set() for group in expected_groups}
    specific_items = {group: set() for group in expected_groups}
    seen_keys = set()

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}
        route = candidate.routes[0]
        group_id = route.drop_group_id
        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != 'tombs_of_amascut'
            or group_id not in expected_groups
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (route.drop_id is not None
                and route.drop_id not in expected_groups[group_id])
        ):
            return {}
        definition = get_drop_group_definition(group_id)
        if (
            definition is None
            or tuple(definition.source_ids) != ('tombs_of_amascut',)
            or tuple(definition.drop_ids) != expected_groups[group_id]
            or tuple(definition.drop_counting_modes)
               != ('distinct_drops',) * len(expected_groups[group_id])
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in seen_keys:
            return {}
        seen_keys.add(key)
        counts[group_id] += 1
        if route.drop_id is None:
            if (
                route.target not in expected_generic_targets[group_id]
                or route.target in generic_targets[group_id]
            ):
                return {}
            generic_targets[group_id].add(route.target)
        else:
            if route.target != 1 or route.drop_id in specific_items[group_id]:
                return {}
            specific_items[group_id].add(route.drop_id)

    if (
        counts != expected_counts
        or any(
            generic_targets[group] != expected_generic_targets[group]
            or specific_items[group] != set(items)
            for group, items in expected_groups.items()
        )
    ):
        return {}

    # Mandatory Beneath Cursed Sands quest and inherited skill requirements
    # are handled by the approved source-access/quest registry. Reward chance
    # varies by invocation; task viability is a later tile-balancing concern.
    review = {
        'source_id': 'tombs_of_amascut',
        'content_id': 'tombs_of_amascut',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Tombs_of_Amascut',
            'https://oldschool.runescape.wiki/w/Chest_(Tombs_of_Amascut)',
            'https://oldschool.runescape.wiki/w/Beneath_Cursed_Sands',
        ),
    }
    profiles = build_reviewed_drop_source_access_profiles(
        ('tombs_of_amascut',), access_review_records=(review,),
    )
    if 'tombs_of_amascut' not in profiles:
        return {}
    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
    }


def build_reviewed_araxxor_drop_route_access_profiles(candidates):
    """Opt-in metadata for precisely 16 independently reviewed Araxxor DROPs.

    Fail closed on altered source, target, item, mode, groups or count. Noxious
    halberd components exist in both groups: existing source:araxxor hard
    uniqueness handles overlaps without new content-family code. The required
    Slayer assignment is presumed obtainable under the agreed Bingo policy.
    This does not independently prove live DINK source attribution.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 16:
        return {}

    # Independently checked against the published Araxxor rewards and access.
    # https://oldschool.runescape.wiki/w/Araxxor
    # https://oldschool.runescape.wiki/w/Araxxor/Strategies
    # https://oldschool.runescape.wiki/w/Collection_log
    parts = ('noxious_blade', 'noxious_point', 'noxious_pommel')
    uniques = parts + ('araxyte_fang', 'jar_of_venom')
    expected_groups = {
        'araxxor_uniques': uniques,
        'noxious_halberd_part': parts,
    }
    expected_counts = {'araxxor_uniques': 10, 'noxious_halberd_part': 6}
    expected_generic_targets = {
        'araxxor_uniques': frozenset((1, 2, 3, 4, 5)),
        'noxious_halberd_part': frozenset((1, 2, 3)),
    }
    counts = Counter()
    generic_targets = {group: set() for group in expected_groups}
    specific_items = {group: set() for group in expected_groups}
    seen_keys = set()

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}
        route = candidate.routes[0]
        group_id = route.drop_group_id
        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != 'araxxor'
            or group_id not in expected_groups
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (route.drop_id is not None
                and route.drop_id not in expected_groups[group_id])
        ):
            return {}
        definition = get_drop_group_definition(group_id)
        if (
            definition is None
            or tuple(definition.source_ids) != ('araxxor',)
            or tuple(definition.drop_ids) != expected_groups[group_id]
            or tuple(definition.drop_counting_modes)
                != ('distinct_drops',) * len(expected_groups[group_id])
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in seen_keys:
            return {}
        seen_keys.add(key)
        counts[group_id] += 1
        if route.drop_id is None:
            if (
                route.target not in expected_generic_targets[group_id]
                or route.target in generic_targets[group_id]
            ):
                return {}
            generic_targets[group_id].add(route.target)
        else:
            if route.target != 1 or route.drop_id in specific_items[group_id]:
                return {}
            specific_items[group_id].add(route.drop_id)

    if (
        counts != expected_counts
        or any(
            generic_targets[group] != expected_generic_targets[group]
            or specific_items[group] != set(items)
            for group, items in expected_groups.items()
        )
    ):
        return {}

    # Mandatory 92 Slayer and approved Priest in Peril quest are inherited.
    # An obtainable spider/Araxyte Slayer task is presumed under Bingo policy;
    # no active-task observation or source-specific DINK telemetry is claimed.
    review = {
        'source_id': 'araxxor',
        'content_id': 'araxxor',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Araxxor',
            'https://oldschool.runescape.wiki/w/Araxxor/Strategies',
            'https://oldschool.runescape.wiki/w/Collection_log',
        ),
    }
    profiles = build_reviewed_drop_source_access_profiles(
        ('araxxor',), access_review_records=(review,),
    )
    if 'araxxor' not in profiles:
        return {}
    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
    }


def build_reviewed_grotesque_guardians_drop_route_access_profiles(candidates):
    """Opt-in DROP metadata for precisely 16 reviewed Grotesque Guardians tiles.

    Fail closed on altered source, group, item, counting mode, target, or
    candidate total. Source conflict tags already prevent two objectives from
    the same boss being assembled together. No independent DINK verification.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 16:
        return {}

    # Independently reviewed item lists and access:
    # https://oldschool.runescape.wiki/w/Grotesque_Guardians
    # https://oldschool.runescape.wiki/w/Grotesque_Guardians/Strategies
    # https://oldschool.runescape.wiki/w/Collection_log
    granite = ('granite_gloves', 'granite_ring', 'granite_hammer')
    uniques = granite + ('black_tourmaline_core', 'jar_of_stone')
    expected_groups = {
        'granite_item': granite,
        'grotesque_guardians_unique': uniques,
    }
    expected_counts = {'granite_item': 6, 'grotesque_guardians_unique': 10}
    expected_generic_targets = {
        'granite_item': frozenset((1, 2, 3)),
        'grotesque_guardians_unique': frozenset((1, 2, 3, 4, 5)),
    }
    counts = Counter()
    generic_targets = {group: set() for group in expected_groups}
    specific_items = {group: set() for group in expected_groups}
    seen_keys = set()

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}
        route = candidate.routes[0]
        group_id = route.drop_group_id
        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != 'grotesque_guardians'
            or group_id not in expected_groups
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (route.drop_id is not None
                and route.drop_id not in expected_groups[group_id])
        ):
            return {}
        definition = get_drop_group_definition(group_id)
        if (
            definition is None
            or tuple(definition.source_ids) != ('grotesque_guardians',)
            or tuple(definition.drop_ids) != expected_groups[group_id]
            or tuple(definition.drop_counting_modes)
                != ('distinct_drops',) * len(expected_groups[group_id])
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in seen_keys:
            return {}
        seen_keys.add(key)
        counts[group_id] += 1
        if route.drop_id is None:
            if (
                route.target not in expected_generic_targets[group_id]
                or route.target in generic_targets[group_id]
            ):
                return {}
            generic_targets[group_id].add(route.target)
        else:
            if route.target != 1 or route.drop_id in specific_items[group_id]:
                return {}
            specific_items[group_id].add(route.drop_id)

    if (
        counts != expected_counts
        or any(
            generic_targets[group] != expected_generic_targets[group]
            or specific_items[group] != set(items)
            for group, items in expected_groups.items()
        )
    ):
        return {}

    # 75 Slayer and Priest in Peril access are inherited from source registry;
    # obtainable tasks and the one-off brittle key are practical conditions.
    review = {
        'source_id': 'grotesque_guardians',
        'content_id': 'grotesque_guardians',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Grotesque_Guardians',
            'https://oldschool.runescape.wiki/w/Grotesque_Guardians/Strategies',
            'https://oldschool.runescape.wiki/w/Collection_log',
        ),
    }
    profiles = build_reviewed_drop_source_access_profiles(
        ('grotesque_guardians',), access_review_records=(review,),
    )
    if 'grotesque_guardians' not in profiles:
        return {}
    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
    }


def build_reviewed_corporeal_beast_drop_route_access_profiles(candidates):
    """Opt-in DROP metadata for precisely 16 reviewed Corporeal Beast tiles.

    Fail closed on changed source, group, item, counting mode, target, or
    candidate total. One Corp objective per board follows existing hard source
    uniqueness tags; this does not independently establish DINK provenance.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 16:
        return {}

    # Source and frozen drop-item review:
    # https://oldschool.runescape.wiki/w/Corporeal_Beast
    # https://oldschool.runescape.wiki/w/Collection_log
    # https://oldschool.runescape.wiki/w/Spirit_shields
    sigils = ('spectral_sigil', 'arcane_sigil', 'elysian_sigil')
    uniques = ('holy_elixir', *sigils, 'spirit_shield')
    expected_groups = {
        'corporeal_beast_uniques': uniques,
        'sigil': sigils,
    }
    expected_counts = {'corporeal_beast_uniques': 10, 'sigil': 6}
    expected_generic_targets = {
        'corporeal_beast_uniques': frozenset((1, 2, 3, 4, 5)),
        'sigil': frozenset((1, 2, 3)),
    }
    counts = Counter()
    generic_targets = {group: set() for group in expected_groups}
    specific_items = {group: set() for group in expected_groups}
    seen_keys = set()

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}
        route = candidate.routes[0]
        group_id = route.drop_group_id
        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != 'corporeal_beast'
            or group_id not in expected_groups
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (route.drop_id is not None
                and route.drop_id not in expected_groups[group_id])
        ):
            return {}
        definition = get_drop_group_definition(group_id)
        if (
            definition is None
            or tuple(definition.source_ids) != ('corporeal_beast',)
            or tuple(definition.drop_ids) != expected_groups[group_id]
            or tuple(definition.drop_counting_modes)
                != ('distinct_drops',) * len(expected_groups[group_id])
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in seen_keys:
            return {}
        seen_keys.add(key)
        counts[group_id] += 1
        if route.drop_id is None:
            if (
                route.target not in expected_generic_targets[group_id]
                or route.target in generic_targets[group_id]
            ):
                return {}
            generic_targets[group_id].add(route.target)
        else:
            if route.target != 1 or route.drop_id in specific_items[group_id]:
                return {}
            specific_items[group_id].add(route.drop_id)

    if (
        counts != expected_counts
        or any(
            generic_targets[group] != expected_generic_targets[group]
            or specific_items[group] != set(items)
            for group, items in expected_groups.items()
        )
    ):
        return {}

    # No mandatory quest/skill entry requirements; the loot owner's recorded
    # DINK drop and team difficulty are separate from source accessibility.
    review = {
        'source_id': 'corporeal_beast',
        'content_id': 'corporeal_beast',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Corporeal_Beast',
            'https://oldschool.runescape.wiki/w/Collection_log',
            'https://oldschool.runescape.wiki/w/Spirit_shields',
        ),
    }
    profiles = build_reviewed_drop_source_access_profiles(
        ('corporeal_beast',), access_review_records=(review,),
    )
    if 'corporeal_beast' not in profiles:
        return {}
    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
    }


def build_reviewed_fortis_colosseum_drop_route_access_profiles(candidates):
    """Opt-in source-access metadata for exactly 16 Fortis Colosseum DROP tiles.

    Source entry requires Children of the Sun. Rewards have *different*
    acquisition thresholds: Echo crystal / Sunfire armour from wave 4,
    Tonalztics from wave 7, and Dizana's quiver on wave-12 completion.
    Those wave milestones, combat ability and live DINK attribution are NOT
    verified by the quest/skill access assessment; difficulty balancing
    must account for them separately. All source/group/item counts are frozen.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 16:
        return {}

    # https://oldschool.runescape.wiki/w/Fortis_Colosseum
    # https://oldschool.runescape.wiki/w/Rewards_Chest_(Fortis_Colosseum)
    # https://oldschool.runescape.wiki/w/Children_of_the_Sun
    fanatic = (
        'sunfire_fanatic_helm', 'sunfire_fanatic_cuirass',
        'sunfire_fanatic_chausses',
    )
    uniques = (
        'dizana’s_quiver', 'tonalztics_of_ralos', 'echo_crystal',
        *fanatic,
    )
    expected_groups = {
        'fortis_colosseum_uniques': uniques,
        'fortis_colosseum_wave_12': ('dizana’s_quiver',),
        'sunfire_fanatic_set': fanatic,
    }
    expected_counts = {
        'fortis_colosseum_uniques': 11,
        'fortis_colosseum_wave_12': 2,
        'sunfire_fanatic_set': 3,
    }
    expected_generic_targets = {
        'fortis_colosseum_uniques': frozenset((1, 2, 3, 4, 5)),
        'fortis_colosseum_wave_12': frozenset((1,)),
        'sunfire_fanatic_set': frozenset(),
    }
    counts = Counter()
    generic_targets = {group: set() for group in expected_groups}
    specific_items = {group: set() for group in expected_groups}
    seen_keys = set()

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}
        route = candidate.routes[0]
        group_id = route.drop_group_id
        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != 'fortis_colosseum'
            or group_id not in expected_groups
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (route.drop_id is not None
                and route.drop_id not in expected_groups[group_id])
        ):
            return {}
        definition = get_drop_group_definition(group_id)
        if (
            definition is None
            or tuple(definition.source_ids) != ('fortis_colosseum',)
            or tuple(definition.drop_ids) != expected_groups[group_id]
            or tuple(definition.drop_counting_modes)
                != ('distinct_drops',) * len(expected_groups[group_id])
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in seen_keys:
            return {}
        seen_keys.add(key)
        counts[group_id] += 1
        if route.drop_id is None:
            if (
                route.target not in expected_generic_targets[group_id]
                or route.target in generic_targets[group_id]
            ):
                return {}
            generic_targets[group_id].add(route.target)
        else:
            if route.target != 1 or route.drop_id in specific_items[group_id]:
                return {}
            specific_items[group_id].add(route.drop_id)

    if (
        counts != expected_counts
        or any(
            generic_targets[group] != expected_generic_targets[group]
            or specific_items[group] != set(items)
            for group, items in expected_groups.items()
        )
    ):
        return {}

    review = {
        'source_id': 'fortis_colosseum',
        'content_id': 'fortis_colosseum',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Fortis_Colosseum',
            'https://oldschool.runescape.wiki/w/Rewards_Chest_(Fortis_Colosseum)',
            'https://oldschool.runescape.wiki/w/Children_of_the_Sun',
        ),
    }
    profiles = build_reviewed_drop_source_access_profiles(
        ('fortis_colosseum',), access_review_records=(review,),
    )
    if 'fortis_colosseum' not in profiles:
        return {}
    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
    }


def build_reviewed_nex_drop_route_access_profiles(candidates):
    """Opt-in source-access metadata for precisely 15 Nex DROP tiles.

    Numerical gate: 70 Agility, Hitpoints, Ranged and Strength plus the
    activated Desert Treasure I quest's inherited skill requirements.
    The Frozen Door miniquest remains PENDING and NOT_ACTIVATED. Its actual
    completion, frozen-key/GWD access, combat readiness and live DINK
    attribution are unmeasured and assumed only for Bingo planning.
    This does NOT certify full practical Nex access or drop feasibility.
    Exact source, group, item, counting mode and targets are fail-closed.
    """
    from collections import Counter
    from utils.board_generation import TileCandidate, TileCategory, TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils.osrs_drop_source_access_registry import (
        build_reviewed_drop_source_access_profiles,
    )

    if not isinstance(candidates, (tuple, list)) or len(candidates) != 15:
        return {}

    # https://oldschool.runescape.wiki/w/Nex
    # https://oldschool.runescape.wiki/w/The_Frozen_Door
    # https://oldschool.runescape.wiki/w/Desert_Treasure_I
    torva = (
        'torva_full_helm_(damaged)', 'torva_platebody_(damaged)',
        'torva_platelegs_(damaged)',
    )
    uniques = (*torva, 'zaryte_vambraces', 'nihil_horn')
    expected_groups = {
        'nex_uniques': uniques,
        'nex_uniques:_godsword_item': ('ancient_hilt',),
        'torva_set': torva,
    }
    expected_counts = {
        'nex_uniques': 10,
        'nex_uniques:_godsword_item': 2,
        'torva_set': 3,
    }
    expected_generic_targets = {
        'nex_uniques': frozenset((1, 2, 3, 4, 5)),
        'nex_uniques:_godsword_item': frozenset((1,)),
        'torva_set': frozenset(),
    }
    counts = Counter()
    generic_targets = {group: set() for group in expected_groups}
    specific_items = {group: set() for group in expected_groups}
    seen_keys = set()

    for candidate in candidates:
        if (
            not isinstance(candidate, TileCandidate)
            or candidate.primary_category != TileCategory.DROP
            or len(candidate.routes) != 1
        ):
            return {}
        route = candidate.routes[0]
        group_id = route.drop_group_id
        if (
            route.route_type != TileCategory.DROP
            or route.tracking_source != TrackingSource.DINK
            or route.source_id != 'nex'
            or group_id not in expected_groups
            or route.boss_id is not None
            or route.pet_id is not None
            or route.pet_group_id is not None
            or route.metric_id is not None
            or route.skill_id is not None
            or (route.drop_id is not None
                and route.drop_id not in expected_groups[group_id])
        ):
            return {}
        definition = get_drop_group_definition(group_id)
        if (
            definition is None
            or tuple(definition.source_ids) != ('nex',)
            or tuple(definition.drop_ids) != expected_groups[group_id]
            or tuple(definition.drop_counting_modes)
                != ('distinct_drops',) * len(expected_groups[group_id])
        ):
            return {}
        key = build_generated_board_candidate_key(candidate)
        if key in seen_keys:
            return {}
        seen_keys.add(key)
        counts[group_id] += 1
        if route.drop_id is None:
            if (
                route.target not in expected_generic_targets[group_id]
                or route.target in generic_targets[group_id]
            ):
                return {}
            generic_targets[group_id].add(route.target)
        else:
            if route.target != 1 or route.drop_id in specific_items[group_id]:
                return {}
            specific_items[group_id].add(route.drop_id)

    if (
        counts != expected_counts
        or any(
            generic_targets[group] != expected_generic_targets[group]
            or specific_items[group] != set(items)
            for group, items in expected_groups.items()
        )
    ):
        return {}

    review = {
        'source_id': 'nex',
        'content_id': 'nex',
        'requirements_reviewed': True,
        'evidence_refs': (
            'https://oldschool.runescape.wiki/w/Nex',
            'https://oldschool.runescape.wiki/w/The_Frozen_Door',
            'https://oldschool.runescape.wiki/w/Desert_Treasure_I',
        ),
    }
    profiles = build_reviewed_drop_source_access_profiles(
        ('nex',), access_review_records=(review,),
    )
    if 'nex' not in profiles:
        return {}
    metadata = {
        'group_source_mapping_verified': True,
        'source_access_review_records': (review,),
    }
    return {
        build_generated_board_candidate_key(candidate): (metadata,)
        for candidate in candidates
    }


def build_candidate_access_by_team(
    candidates,
    *,
    capability_result,
    participating_team_names,
    route_access_profiles_by_candidate,
):
    """Build per-team access assessments for candidate filtering.

    Reuses rostered WOM evidence and the existing team-level
    route evaluator. Does not fetch additional player data.

    Missing route metadata stays unknown. DROP routes remain
    unapproved until verified acquisition-source assessment
    is connected separately.
    """
    from collections.abc import Mapping

    from utils.osrs_player_access import (
        assess_team_candidate_route_access,
    )

    if not isinstance(
        participating_team_names,
        (tuple, list),
    ):
        return {}

    team_names = tuple(participating_team_names)

    # An empty or invalid participating-team list cannot
    # establish access for the board.
    if not team_names:
        return {}

    if any(
        not isinstance(name, str)
        or not name
        or name != name.strip()
        for name in team_names
    ):
        return {}

    if len(set(team_names)) != len(team_names):
        return {}

    if not isinstance(
        route_access_profiles_by_candidate,
        Mapping,
    ):
        route_access_profiles_by_candidate = {}

    candidate_entries = []
    seen_candidate_keys = set()

    for candidate in candidates:
        candidate_key = build_generated_board_candidate_key(
            candidate
        )

        # Refuse ambiguous duplicate candidate identities.
        if candidate_key in seen_candidate_keys:
            return {}

        seen_candidate_keys.add(candidate_key)

        candidate_entries.append(
            (candidate_key, candidate)
        )

    assessments_by_team = {}

    for team_name in team_names:
        team_assessments = {}

        for candidate_key, candidate in candidate_entries:
            route_profiles = (
                route_access_profiles_by_candidate.get(
                    candidate_key
                )
            )

            status = assess_team_candidate_route_access(
                candidate,
                team_name=team_name,
                capability_result=capability_result,
                route_access_profiles=route_profiles,
            )

            team_assessments[candidate_key] = status

        assessments_by_team[team_name] = team_assessments

    return assessments_by_team


def build_access_filtered_generation_candidates(
    candidates,
    *,
    candidate_access_by_team,
):
    """Retain candidates accessible to every supplied team.

    This function consumes completed candidate-level access
    assessments. It does not infer route eligibility from a
    TileCandidate's single access profile.

    Missing, unknown, invalid and inaccessible assessments
    all prevent a candidate from entering the board pool.
    """
    from collections.abc import Mapping

    if (
        not isinstance(candidate_access_by_team, Mapping)
        or not candidate_access_by_team
    ):
        return ()

    team_assessments = []

    for team_name, assessments in (
        candidate_access_by_team.items()
    ):
        if (
            not isinstance(team_name, str)
            or not team_name.strip()
            or not isinstance(assessments, Mapping)
        ):
            return ()

        team_assessments.append(assessments)

    eligible_candidates = []

    for candidate in candidates:
        candidate_key = build_generated_board_candidate_key(
            candidate
        )

        if all(
            assessments.get(candidate_key) == "accessible"
            for assessments in team_assessments
        ):
            eligible_candidates.append(candidate)

    return tuple(eligible_candidates)


def build_filtered_generation_candidates(
    candidates,
    kept_tile_keys=(),
    banned_tile_keys=(),
):
    kept_tile_keys = frozenset(kept_tile_keys or ())
    banned_tile_keys = frozenset(banned_tile_keys or ()) - kept_tile_keys

    return tuple(
        candidate
        for candidate in candidates
        if build_generated_board_candidate_key(candidate) not in banned_tile_keys
    )


def get_preselected_generation_candidates(
    candidates,
    kept_tile_keys=(),
):
    candidate_by_key = get_candidate_by_generated_board_key(
        candidates
    )

    kept_tile_keys = tuple(kept_tile_keys or ())
    missing = [key for key in kept_tile_keys if key not in candidate_by_key]
    if missing:
        raise BoardAssemblyError("Kept tile not found: " + ", ".join(map(str, missing)))

    return tuple(
        candidate_by_key[tile_key]
        for tile_key in kept_tile_keys or ()
        if tile_key in candidate_by_key
    )


def assemble_preview_board(
    generation_candidates,
    candidate_order_key=None,
    preselected_candidates=(),
):
    kwargs = {
        "candidate_order_key": candidate_order_key,
    }

    if preselected_candidates:
        kwargs["preselected_candidates"] = preselected_candidates

    return assemble_board_candidates(
        generation_candidates,
        **kwargs,
    )


def get_opt_in_procedural_killcount_board_preview_summary(
    *,
    killcount_candidates,
    capability_result,
    participating_team_names,
    capability_profiles=None,
    kept_tile_keys=(),
    banned_tile_keys=(),
    random_seed=None,
):
    """Preview procedural KC with real team checks and the existing assembler.

    Only explicitly supplied procedural KC candidates receive the new
    verified-access filter. Other tiles retain the legacy preview handling;
    their access is NOT implicitly verified. An unknown/inaccessible KC
    route is excluded for every team, never silently approved.

    This is opt-in only; the organiser's default preview remains unchanged.
    """
    from utils.board_generation import TileCategory
    from utils.osrs_tile_catalogue import (
        get_procedural_tile_generation_candidates,
    )

    if not isinstance(killcount_candidates, (tuple, list)) or not killcount_candidates:
        raise ValueError("Supply a nonempty procedural KC candidate sequence.")
    if (
        not isinstance(participating_team_names, (tuple, list))
        or not participating_team_names
        or any(
            not isinstance(name, str)
            or not name
            or name != name.strip()
            for name in participating_team_names
        )
        or len(set(participating_team_names)) != len(participating_team_names)
    ):
        raise ValueError("Specify distinct, valid participating team names.")

    # The existing catalogue replaces only the opted-in bosses and applies
    # indirect-source family tags before handing candidates to the assembler.
    candidate_pool = get_procedural_tile_generation_candidates(
        killcount_candidates=tuple(killcount_candidates),
    )
    selected_keys = {
        build_generated_board_candidate_key(candidate)
        for candidate in killcount_candidates
    }
    if len(selected_keys) != len(killcount_candidates):
        raise ValueError("Duplicate procedural KC candidate identities.")

    selected_kc = tuple(
        candidate for candidate in candidate_pool
        if build_generated_board_candidate_key(candidate) in selected_keys
    )
    if len(selected_kc) != len(selected_keys) or any(
        candidate.primary_category != TileCategory.KILLCOUNT
        for candidate in selected_kc
    ):
        raise ValueError("Procedural KC candidates not retained unambiguously.")

    # Opt in reviewed DROP sources: Barrows, Zulrah, Rex and five more bosses.
    # Other DROP/PET/SKILL/HYBRID tiles continue through the legacy path;
    # they are not automatically granted verified team eligibility.
    selected_barrows_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and len(candidate.routes) == 1
        and candidate.routes[0].source_id == "barrows_brothers"
    )
    selected_zulrah_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and len(candidate.routes) == 1
        and (
            candidate.routes[0].source_id == 'zulrah'
            or candidate.routes[0].drop_group_id in (
                'mutagen', 'zulrah_fang', 'zulrah_uniques',
            )
        )
    )
    selected_rex_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and len(candidate.routes) == 1
        and (
            candidate.routes[0].source_id == 'dagannoth_rex'
            or candidate.routes[0].drop_group_id == 'dagannoth_rex_uniques'
        )
    )
    # Review all eight Prime and eight Supreme DROP objectives separately.
    # Match source OR group across every route so altered mappings and
    # unexpected multi-route tiles cannot fall back to legacy handling.
    # PET tiles remain outside this DROP-source review.
    selected_prime_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and any(
            route.source_id == 'dagannoth_prime'
            or route.drop_group_id == 'dagannoth_prime_uniques'
            for route in candidate.routes
        )
    )
    selected_supreme_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and any(
            route.source_id == 'dagannoth_supreme'
            or route.drop_group_id == 'dagannoth_supreme_uniques'
            for route in candidate.routes
        )
    )
    five_boss_sources = (
        'vorkath', 'kraken', 'sarachnis', 'giant_mole', 'scurrius',
    )
    five_boss_groups = (
        'vorkath_uniques', 'kraken_unique', 'sarachnis_unique',
        'giant_mole_unique', 'scurrius_unique',
    )
    selected_five_boss_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and len(candidate.routes) == 1
        and (
            candidate.routes[0].source_id in five_boss_sources
            or candidate.routes[0].drop_group_id in five_boss_groups
        )
    )
    # Include the 29 independently reviewed Moons of Peril chest objectives.
    # Match source OR group to fail closed on altered source identifiers.
    selected_lunar_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and len(candidate.routes) == 1
        and (
            candidate.routes[0].source_id == 'lunar_chest'
            or candidate.routes[0].drop_group_id in (
                'blood_moon_set', 'blue_moon_set',
                'eclipse_moon_set', 'lunar_chest_uniques',
            )
        )
    )
    # Review all 24 Chambers routes together. Tertiary objectives require
    # timed Challenge Mode and must not fall through to legacy handling.
    # Match source OR group so altered source labels cannot bypass review.
    chambers_groups = (
        'ancestral_set', 'chambers_of_xeric_uniques',
        'chambers_of_xeric_tertiary',
    )
    selected_chambers_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and any(
            route.source_id == 'chambers_of_xeric'
            or route.drop_group_id in chambers_groups
            for route in candidate.routes
        )
    )
    # Review all 21 Theatre of Blood routes, blocking the six timed Hard Mode
    # tertiary objectives from legacy fallback in the opt-in generator.
    # Match source OR group, including multi-route candidates, so altered
    # source identifiers cannot silently become legacy candidate routes.
    theatre_groups = (
        'justiciar_set', 'theatre_of_blood_uniques',
        'theatre_of_blood_tertiary',
    )
    selected_theatre_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and any(
            route.source_id == 'theatre_of_blood'
            or route.drop_group_id in theatre_groups
            for route in candidate.routes
        )
    )
    # Review all 15 Tombs of Amascut rewards. Capture source OR reviewed
    # group, including altered/multi-route candidates, to prevent fallback
    # through the unverified legacy DROP path.
    tombs_groups = ('masori_set', 'tombs_of_amascut_uniques')
    selected_tombs_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and any(
            route.source_id == 'tombs_of_amascut'
            or route.drop_group_id in tombs_groups
            for route in candidate.routes
        )
    )
    # Review the full 16-objective Araxxor source. Match by source OR group
    # across all routes so altered route counts/source labels fail closed
    # rather than silently falling back to legacy DROP candidate handling.
    araxxor_groups = ('araxxor_uniques', 'noxious_halberd_part')
    selected_araxxor_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and any(
            route.source_id == 'araxxor'
            or route.drop_group_id in araxxor_groups
            for route in candidate.routes
        )
    )
    # Include all 16 reviewed Grotesque Guardians candidates, matching by
    # source OR group across all routes. Unexpected mappings cannot silently
    # bypass the review and fall back to legacy candidate handling.
    guardians_groups = ('granite_item', 'grotesque_guardians_unique')
    selected_guardians_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and any(
            route.source_id == 'grotesque_guardians'
            or route.drop_group_id in guardians_groups
            for route in candidate.routes
        )
    )
    # Assess every Corporeal Beast DROP candidate. Match source OR group
    # across routes: source substitutions cannot fall back to legacy handling.
    corporeal_groups = ('corporeal_beast_uniques', 'sigil')
    selected_corporeal_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and any(
            route.source_id == 'corporeal_beast'
            or route.drop_group_id in corporeal_groups
            for route in candidate.routes
        )
    )
    # All 16 Colosseum objectives are considered for source-access review.
    # The wave-12-only group is included but its milestone is NOT assessed
    # by team quest/skill eligibility; organisers must balance difficulty.
    # Match source OR group so changed source IDs cannot fall back to legacy.
    fortis_groups = (
        'fortis_colosseum_uniques', 'fortis_colosseum_wave_12',
        'sunfire_fanatic_set',
    )
    selected_fortis_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and any(
            route.source_id == 'fortis_colosseum'
            or route.drop_group_id in fortis_groups
            for route in candidate.routes
        )
    )
    # Nex's 15 reviewed DROP objectives share a single source. Catch by
    # source OR any of the three groups, so altered sources fail closed.
    # The Frozen Door is not an activated quest: completing it is presumed
    # for planning only, never verified by WOM skill-level measurements.
    nex_groups = (
        'nex_uniques', 'nex_uniques:_godsword_item', 'torva_set',
    )
    selected_nex_drop = tuple(
        candidate for candidate in candidate_pool
        if candidate.primary_category == TileCategory.DROP
        and any(
            route.source_id == 'nex'
            or route.drop_group_id in nex_groups
            for route in candidate.routes
        )
    )
    reviewed_candidates = (
        selected_kc + selected_barrows_drop + selected_zulrah_drop
        + selected_rex_drop + selected_prime_drop + selected_supreme_drop
        + selected_five_boss_drop + selected_lunar_drop
        + selected_chambers_drop + selected_theatre_drop + selected_tombs_drop
        + selected_araxxor_drop + selected_guardians_drop + selected_corporeal_drop
        + selected_fortis_drop + selected_nex_drop
    )
    route_profiles = build_verified_killcount_route_access_profiles(selected_kc)
    route_profiles.update(
        build_reviewed_barrows_drop_route_access_profiles(selected_barrows_drop)
    )
    route_profiles.update(
        build_reviewed_zulrah_drop_route_access_profiles(selected_zulrah_drop)
    )
    route_profiles.update(
        build_reviewed_rex_drop_route_access_profiles(selected_rex_drop)
    )
    route_profiles.update(
        build_reviewed_prime_drop_route_access_profiles(selected_prime_drop)
    )
    route_profiles.update(
        build_reviewed_supreme_drop_route_access_profiles(selected_supreme_drop)
    )
    route_profiles.update(
        build_reviewed_five_boss_drop_route_access_profiles(selected_five_boss_drop)
    )
    route_profiles.update(
        build_reviewed_lunar_chest_drop_route_access_profiles(selected_lunar_drop)
    )
    route_profiles.update(
        build_reviewed_chambers_drop_route_access_profiles(selected_chambers_drop)
    )
    route_profiles.update(
        build_reviewed_theatre_of_blood_drop_route_access_profiles(selected_theatre_drop)
    )
    route_profiles.update(
        build_reviewed_tombs_of_amascut_drop_route_access_profiles(selected_tombs_drop)
    )
    route_profiles.update(
        build_reviewed_araxxor_drop_route_access_profiles(selected_araxxor_drop)
    )
    route_profiles.update(
        build_reviewed_grotesque_guardians_drop_route_access_profiles(selected_guardians_drop)
    )
    route_profiles.update(
        build_reviewed_corporeal_beast_drop_route_access_profiles(selected_corporeal_drop)
    )
    route_profiles.update(
        build_reviewed_fortis_colosseum_drop_route_access_profiles(selected_fortis_drop)
    )
    route_profiles.update(
        build_reviewed_nex_drop_route_access_profiles(selected_nex_drop)
    )
    assessments = build_candidate_access_by_team(
        reviewed_candidates,
        capability_result=capability_result,
        participating_team_names=participating_team_names,
        route_access_profiles_by_candidate=route_profiles,
    )
    if set(assessments) != set(participating_team_names):
        raise ValueError("Unable to assess every participating team.")

    eligible_reviewed = build_access_filtered_generation_candidates(
        reviewed_candidates,
        candidate_access_by_team=assessments,
    )
    eligible_keys = {
        build_generated_board_candidate_key(candidate)
        for candidate in eligible_reviewed
    }
    if not (eligible_keys & selected_keys):
        raise ValueError("No verified procedural KC routes accessible to every team.")
    assessed_keys = selected_keys | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_barrows_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_zulrah_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_rex_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_prime_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_supreme_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_five_boss_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_lunar_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_chambers_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_theatre_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_tombs_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_araxxor_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_guardians_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_corporeal_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_fortis_drop
    } | {
        build_generated_board_candidate_key(candidate)
        for candidate in selected_nex_drop
    }
    filtered_pool = tuple(
        candidate for candidate in candidate_pool
        if build_generated_board_candidate_key(candidate) not in assessed_keys
        or build_generated_board_candidate_key(candidate) in eligible_keys
    )
    return get_curated_generated_board_preview_summary(
        capability_profiles=capability_profiles,
        kept_tile_keys=kept_tile_keys,
        banned_tile_keys=banned_tile_keys,
        generation_candidates=filtered_pool,
        random_seed=random_seed,
    )


def get_curated_generated_board_preview_summary(
    capability_profiles=None,
    kept_tile_keys=(),
    banned_tile_keys=(),
    generation_candidates=None,
    random_seed=None,
    candidate_access_by_team=None,
):
    candidate_order_key = None
    capability_ordering_applied = False
    capability_ordering_fell_back = False
    capability_ordering_fallback_reason = None

    if capability_profiles is not None:
        candidate_order_key = build_capability_candidate_order_key(
            capability_profiles
        )
        capability_ordering_applied = True

    if generation_candidates is None:
        generation_candidates = get_curated_tile_generation_candidates()

    # Access checks precede both kept-tile selection and bans.
    # No assessments supplied means legacy preview behaviour.
    if candidate_access_by_team is not None:
        generation_candidates = (
            build_access_filtered_generation_candidates(
                generation_candidates,
                candidate_access_by_team=candidate_access_by_team,
            )
        )

    preselected_candidates = get_preselected_generation_candidates(
        generation_candidates,
        kept_tile_keys=kept_tile_keys,
    )
    generation_candidates = build_filtered_generation_candidates(
        generation_candidates,
        kept_tile_keys=kept_tile_keys,
        banned_tile_keys=banned_tile_keys,
    )

    try:
        if random_seed is not None:
            board = assemble_randomised_preview_board(
                generation_candidates,
                seed=random_seed,
                preselected_candidates=preselected_candidates,
                balance_band_order_key=(None if candidate_order_key is None else lambda tile: candidate_order_key(tile)[0]),
            )
        else:
            board = assemble_preview_board(
                generation_candidates,
                candidate_order_key=candidate_order_key,
                preselected_candidates=preselected_candidates,
            )
    except BoardAssemblyError as error:
        if candidate_order_key is None:
            raise

        capability_ordering_fell_back = True
        capability_ordering_fallback_reason = str(error)

        if random_seed is not None:
            board = assemble_randomised_preview_board(
                generation_candidates,
                seed=random_seed,
                preselected_candidates=preselected_candidates,
            )
        else:
            board = assemble_preview_board(
                generation_candidates,
                preselected_candidates=preselected_candidates,
            )

    return build_generated_board_preview_summary(
        board,
        capability_profiles=capability_profiles,
        capability_ordering_applied=capability_ordering_applied,
        capability_ordering_fell_back=capability_ordering_fell_back,
        capability_ordering_fallback_reason=capability_ordering_fallback_reason,
    )


def assemble_randomised_preview_board(generation_candidates, seed=None, max_attempts=50, preselected_candidates=(), balance_band_order_key=None):
    """Assemble a valid board using reproducibly shuffled candidate orders."""
    from random import Random
    from utils.board_generation import BoardAssemblyError

    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
        raise ValueError("max_attempts must be a positive integer")

    rng = Random(seed)
    candidates = tuple(generation_candidates)
    last_error = None
    for _ in range(max_attempts):
        shuffled = list(candidates)
        rng.shuffle(shuffled)
        if balance_band_order_key is not None:
            shuffled.sort(key=balance_band_order_key)
        try:
            return assemble_preview_board(shuffled, preselected_candidates=preselected_candidates)
        except BoardAssemblyError as exc:
            last_error = exc

    raise BoardAssemblyError(f"Could not assemble a valid randomised board after {max_attempts} attempts.") from last_error
