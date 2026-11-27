"""Phase 8 Step 280.535: source-pinned, non-operational composite simulation.

Combines the *existing* synthetic modules. Every caller-provided observation is a
hypothetical test value, NEVER player evidence. Never imported by the live resolver.
Historical source differences, missing links and explicit authorisation restrictions
are preserved. No DB, account data, writes, Git, graph updates or deployment.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path

from scripts.osrs_phase7_readiness_matrix import build_phase7_review_readiness_matrix
from scripts.osrs_phase8_condition_simulator import (
    MET, UNMET, UNKNOWN, STATES, all_states, compare_synthetic_points,
)
from scripts.osrs_phase8_skill_simulator import (
    simulate_direct_skills, parse_levels,
)
from scripts.osrs_phase8_prerequisite_simulator import (
    simulate_parsed_prerequisites, _parse_args as parse_refs,
)
from scripts.osrs_phase8_progress_simulator import (
    simulate_progression, _parse_flags as parse_milestones,
)
from scripts.osrs_phase8_route_stage_simulator import (
    simulate_route, simulate_darkness_stages,
)

ROOT = Path(__file__).resolve().parents[1]
PINS = {'scripts/osrs_phase7_readiness_matrix.py': '447eddf82ccbd2523028f8316ba4a231b17a3231edef8ff00da7d6d60dcbe494', 'scripts/osrs_phase8_condition_simulator.py': 'e2a8697a4e7333b580ccc6fb5cb90ef3db0f721b82d78313f84b2611192a707c', 'scripts/osrs_phase8_skill_simulator.py': 'ad9aff8cdd128d3ec8b1c218d2a2ac147cc7cf610621c1d0f9f3ef0307690d50', 'scripts/osrs_phase8_prerequisite_simulator.py': '2600d992981bda12603da3a533b97cf92d6600e863b2f27b8b924a02d446e43b', 'scripts/osrs_phase8_progress_simulator.py': '3430f515c195d828cd07e6f25d7ca27fcfecbf64c547b1899400cf8c8cd80718', 'scripts/osrs_phase8_route_stage_simulator.py': 'd557f9cc8fa8d3b2a6412f92081d8e73f3870b4f610ba93f3e9835bf534c8c6d'}
STATUS = "SYNTHETIC_COMPOSITE_NOT_VERIFIED_NOT_ELIGIBILITY"
AUTHORITY_CODE = "INDEPENDENT_ELIGIBILITY_AUTHORISATION_NOT_GRANTED"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError("Step 280.535 rejected composite simulation: " + message)


def valid_level(value: int | None) -> bool:
    return value is None or (type(value) is int and 0 <= value <= 1_000_000)


def compose_states(states: tuple[str, ...]) -> str:
    """Pure, fail-closed ALL including a non-overridable UNKNOWN authority gate."""
    require(type(states) is tuple and all(type(s) is str and s in STATES for s in states),
            "Recognised synthetic states in a tuple are required")
    return all_states((*states, UNKNOWN))


@dataclass(frozen=True, slots=True)
class Component:
    code: str
    synthetic_state: str
    detail: str
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class CompositePlan:
    quest_id: str
    original_scope: str
    components: tuple[Component, ...]
    synthetic_measurable_components_state: str
    overall_state: str
    original_unresolved_finding_codes: tuple[str, ...]
    original_source_dispute_codes: tuple[str, ...]
    original_missing_parser_link_codes: tuple[str, ...]
    optional_route_retained: bool
    multi_stage_checkpoints_retained: tuple[str, ...]
    parsed_reference_ids: tuple[str, ...]
    typed_partial_milestone_ids: tuple[str, ...]
    required_quest_points: int | None
    supplied_quest_points_synthetic: int | None
    authorisation_gate_state: str = UNKNOWN
    status: str = STATUS
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    live_catalogue_modified: bool = False
    prerequisite_graph_modified: bool = False

    def state(self, code: str) -> str:
        for c in self.components:
            if c.code == code:
                return c.synthetic_state
        raise KeyError("Synthetic component not present: " + str(code))


def build_composite_plan(
    quest_id: str, *,
    hypothetical_quest_points: int | None = None,
    hypothetical_base_levels: dict[str, int] | None = None,
    hypothetical_effective_levels: dict[str, int] | None = None,
    hypothetical_prerequisite_markers: dict[str, bool | None] | None = None,
    hypothetical_partial_milestones: dict[str, bool | None] | None = None,
    hypothetical_route_effective_level: int | None = None,
    hypothetical_route_bypass: bool | None = None,
    hypothetical_stage_levels: dict[str, int] | None = None,
) -> CompositePlan:
    """Compose independent, source-verified simulation traces for ONE reviewed quest.

    No argument is a real player observation. A MET *component* is a mathematical
    example only. An overall MET is impossible because the independent gate stays
    UNKNOWN. Unknown/contradictory source metadata are never guessed or repaired.
    """
    require(type(quest_id) is str and bool(quest_id), "A non-empty reviewed quest ID is required")
    require(valid_level(hypothetical_quest_points), "Quest Points must be an integer or omitted")
    require(valid_level(hypothetical_route_effective_level), "Route level must be an integer or omitted")
    require(hypothetical_route_bypass is None or type(hypothetical_route_bypass) is bool,
            "Route bypass must be an explicit hypothetical Boolean or omitted")
    require(hypothetical_stage_levels is None or type(hypothetical_stage_levels) is dict,
            "Stage levels must be a dictionary or omitted")
    require(hypothetical_prerequisite_markers is None or type(hypothetical_prerequisite_markers) is dict,
            "Prerequisite markers must be a dictionary or omitted")
    require(hypothetical_partial_milestones is None or type(hypothetical_partial_milestones) is dict,
            "Partial milestone markers must be a dictionary or omitted")
    valid_stage_names = {
        'start_agility', 'later_base_agility', 'start_thieving', 'later_base_thieving'
    }
    stage = hypothetical_stage_levels or {}
    require(set(stage) <= valid_stage_names and all(valid_level(v) and v is not None for v in stage.values()),
            "Only four known non-null hypothetical Darkness stage inputs are allowed")
    for filename, digest in PINS.items():
        path = ROOT / filename
        require(path.is_file() and sha256(path.read_bytes()).hexdigest() == digest,
                "Protected upstream source changed: " + filename)
    matrix = build_phase7_review_readiness_matrix()
    require(len(matrix.records) == 74 and matrix.counts()['live_review_only'] == 13 and
            matrix.counts()['preview_only'] == 61 and
            matrix.counts()['records_authorised_for_new_eligibility'] == 0 and
            not matrix.player_evidence_verified and not matrix.activation_authorised and
            not matrix.automatic_eligibility_authorised,
            "Frozen review inventory or authorisation scope changed")
    rec = matrix.for_quest(quest_id)
    require(rec.status in ('EXISTING_LIVE_REVIEW_NOT_ELIGIBILITY_AUTHORITY',
                           'PREVIEW_ONLY_NOT_AUTHORISED') and
            not rec.activation_authorised and not rec.automatic_eligibility_authorised and
            not rec.player_evidence_verified,
            "Reviewed quest record is not fail-closed")
    if hypothetical_quest_points is not None:
        require(rec.required_quest_points_unverified is not None,
                "No source Quest Points threshold exists for this quest")
    if rec.location != 'PREVIEW_ONLY':
        require(not hypothetical_prerequisite_markers and not hypothetical_partial_milestones,
                "Only preview-only prerequisite and partial milestone comparisons are supported")
    if not rec.optional_skill_routes_unverified:
        require(hypothetical_route_effective_level is None and hypothetical_route_bypass is None,
                "No supported optional skill route exists for this quest")
    if quest_id != 'darkness_of_hallowvale':
        require(not stage, "Four separate stage checkpoints belong only to Darkness of Hallowvale")
    components = []
    def add(code: str, state: str, detail: str) -> None:
        require(state in STATES and not any(c.code == code for c in components),
                "Invalid or repeated synthetic component: " + code)
        components.append(Component(code, state, detail))

    if rec.required_quest_points_unverified is not None:
        state = compare_synthetic_points(rec.required_quest_points_unverified,
                                         hypothetical_quest_points)
        add('QUEST_POINTS', state,
            'Frozen numerical threshold; supplied value hypothetical and unverified')

    skills = simulate_direct_skills(
        quest_id, synthetic_base_levels=hypothetical_base_levels,
        synthetic_effective_levels=hypothetical_effective_levels,
    )
    require(skills.quest_id == quest_id and skills.overall_state != MET and
            not skills.activation_authorised and not skills.automatic_eligibility_authorised and
            not skills.player_evidence_verified,
            "Source skill model no longer protected")
    if skills.rows:
        add('COMPULSORY_DIRECT_SKILLS', skills.hypothetical_compulsory_skill_state,
            'Pure numeric comparisons; documented optional and multi-stage skills excluded')
    if rec.unknown_boostability_skills or rec.unknown_skill_start_flags:
        add('UNKNOWN_SKILL_METADATA', UNKNOWN,
            'Boostability or required-to-start source token unknown')
    if skills.original_source_disputes or skills.original_start_flag_disputes:
        add('DISPUTED_SKILL_SOURCE', UNKNOWN,
            'Frozen cross-page or start-flag source discrepancy not resolved')
    if skills.live_metadata_missing:
        add('LIVE_METADATA_GAP', UNKNOWN,
            'Existing-live reviewed quest metadata unmodified')

    references = ()
    milestone_ids = ()
    if rec.location == 'PREVIEW_ONLY':
        parsed = simulate_parsed_prerequisites(
            quest_id, synthetic_references=hypothetical_prerequisite_markers)
        require(parsed.quest_id == quest_id and parsed.overall_state != MET and
                not parsed.original_prerequisite_graph_modified and
                not parsed.activation_authorised and
                not parsed.automatic_eligibility_authorised and
                not parsed.player_evidence_verified,
                "Parsed-reference simulator crossed authorisation boundary")
        references = parsed.original_parsed_direct_quest_ids
        if references:
            add('PARSED_PREREQUISITE_MARKERS', parsed.synthetic_parsed_reference_state,
                'Synthetic markers are not started or completed quest observations')
        if parsed.unparsed_source_links:
            add('MISSING_PARSER_LINKS', UNKNOWN,
                'Original unparsed source links are evidence-only; no graph edges added')
        if rec.started_or_inherited_finding_codes or hypothetical_partial_milestones:
            progress = simulate_progression(
                quest_id, synthetic_milestones=hypothetical_partial_milestones)
            require(progress.quest_id == quest_id and progress.overall_state != MET and
                    not progress.inferred_missing_links and
                    not progress.activation_authorised and
                    not progress.automatic_eligibility_authorised and
                    not progress.player_evidence_verified,
                    "Progression simulator crossed source boundary")
            milestone_ids = tuple(m.partial_quest_id for m in progress.typed_milestones)
            if milestone_ids:
                add('PARTIAL_MILESTONES', progress.synthetic_milestones_state,
                    'Source-typed started/partial milestones; no player progression observed')
            if progress.historical_progression_findings:
                add('OTHER_INHERITED_PROGRESS_FINDINGS', UNKNOWN,
                    'Other historical milestones remain untyped and unverified')
    if rec.unknown_prerequisite_start_flags:
        add('UNKNOWN_PREREQUISITE_START_TIME', UNKNOWN,
            'Source start flags are not account observations')
    if rec.optional_skill_routes_unverified:
        route = simulate_route(quest_id,
            synthetic_effective_level=hypothetical_route_effective_level,
            synthetic_other_route=hypothetical_route_bypass)
        require(route.overall_state != MET and not route.player_evidence_verified and
                not route.activation_authorised and not route.automatic_eligibility_authorised,
                "Optional route model crossed authorisation boundary")
        add('OPTIONAL_SKILL_OR_BYPASS', route.synthetic_any_state,
            'Pure ANY comparison only; real route access not checked')
    if quest_id == 'darkness_of_hallowvale':
        checks = simulate_darkness_stages(
            synthetic_start_agility=stage.get('start_agility'),
            synthetic_later_base_agility=stage.get('later_base_agility'),
            synthetic_start_thieving=stage.get('start_thieving'),
            synthetic_later_base_thieving=stage.get('later_base_thieving'))
        require(checks.overall_state != MET and
                len(checks.checkpoints) == 2 and checks.source_boostability_dispute_unresolved and
                not checks.activation_authorised and not checks.automatic_eligibility_authorised and
                not checks.player_evidence_verified,
                "Two-stage source requirements changed or gained authority")
        add('SEPARATE_MULTI_STAGE_CHECKPOINTS', checks.synthetic_four_checkpoints_state,
            'Start boosted vs later unboosted Agility/Thieving remain distinct')
    if (rec.unmeasured_access_count or rec.original_blocker_codes or
            rec.unresolved_finding_codes or rec.parser_omission_codes or
            rec.source_dispute_codes or rec.started_or_inherited_finding_codes or
            rec.parsed_preview_only_prerequisites):
        add('FROZEN_UNRESOLVED_OR_ACCESS_BOUNDARIES', UNKNOWN,
            'Immutable review, access, source and staged-dependency restrictions remain')
    add(AUTHORITY_CODE, UNKNOWN,
        'Independent new eligibility authorisation absent, even for reviewed already-live quests')
    measurable_codes = {
        'QUEST_POINTS', 'COMPULSORY_DIRECT_SKILLS', 'PARSED_PREREQUISITE_MARKERS',
        'PARTIAL_MILESTONES', 'OPTIONAL_SKILL_OR_BYPASS',
        'SEPARATE_MULTI_STAGE_CHECKPOINTS',
    }
    measurable = tuple(c.synthetic_state for c in components
                       if c.code in measurable_codes)
    measurable_state = all_states(measurable) if measurable else UNKNOWN
    component_states = tuple(x.synthetic_state for x in components)
    overall = compose_states(component_states)
    require(overall != MET and components[-1].code == AUTHORITY_CODE and
            components[-1].synthetic_state == UNKNOWN and
            all(not c.player_evidence_verified and not c.activation_authorised and
                    not c.automatic_eligibility_authorised for c in components),
            "Composite would incorrectly grant eligibility")
    return CompositePlan(
        quest_id=quest_id, original_scope=rec.location,
        components=tuple(components),
        synthetic_measurable_components_state=measurable_state, overall_state=overall,
        original_unresolved_finding_codes=rec.unresolved_finding_codes,
        original_source_dispute_codes=rec.source_dispute_codes,
        original_missing_parser_link_codes=rec.parser_omission_codes,
        optional_route_retained=bool(rec.optional_skill_routes_unverified),
        multi_stage_checkpoints_retained=rec.multi_stage_skill_pairs,
        parsed_reference_ids=references,
        typed_partial_milestone_ids=milestone_ids,
        required_quest_points=rec.required_quest_points_unverified,
        supplied_quest_points_synthetic=hypothetical_quest_points,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description='Synthetic combined quest comparisons; NEVER eligibility')
    parser.add_argument('--quest', required=True)
    parser.add_argument('--points', type=int)
    parser.add_argument('--base', action='append', default=[], metavar='skill=N')
    parser.add_argument('--effective', action='append', default=[], metavar='skill=N')
    parser.add_argument('--ref', action='append', default=[], metavar='quest=true|false|unknown')
    parser.add_argument('--milestone', action='append', default=[], metavar='quest=true|false|unknown')
    parser.add_argument('--route-level', type=int)
    parser.add_argument('--route-bypass', choices=('true','false','unknown'))
    parser.add_argument('--stage-start-agility', type=int)
    parser.add_argument('--stage-later-base-agility', type=int)
    parser.add_argument('--stage-start-thieving', type=int)
    parser.add_argument('--stage-later-base-thieving', type=int)
    args = parser.parse_args()
    stage = {k:v for k,v in (
        ('start_agility',args.stage_start_agility),
        ('later_base_agility',args.stage_later_base_agility),
        ('start_thieving',args.stage_start_thieving),
        ('later_base_thieving',args.stage_later_base_thieving)) if v is not None}
    plan = build_composite_plan(
        args.quest, hypothetical_quest_points=args.points,
        hypothetical_base_levels=parse_levels(args.base),
        hypothetical_effective_levels=parse_levels(args.effective),
        hypothetical_prerequisite_markers=parse_refs(args.ref),
        hypothetical_partial_milestones=parse_milestones(args.milestone),
        hypothetical_route_effective_level=args.route_level,
        hypothetical_route_bypass=(None if args.route_bypass in (None,'unknown')
                                    else args.route_bypass == 'true'),
        hypothetical_stage_levels=stage,
    )
    print('STEP 280.535 - SOURCE-PINNED COMPOSITE SYNTHETIC QUEST SIMULATION')
    print(json.dumps(asdict(plan), indent=2, sort_keys=True))
    print('Hypothetical components are NOT player evidence; live resolver untouched')
    print('Independent eligibility or activation authorisation: NONE')
    print('STEP 280.535: PASS - SIMULATION ONLY')


if __name__ == '__main__':
    main()
