"""Step 280.539: opt-in, source-verified direct-skill composite fast path.

Never eligibility or player evidence. Reads and verifies the frozen reviews, proposals
and 74-quest readiness matrix for EACH invocation; no process-wide cache. The
original composite and 280.537 fast path are not modified. Refuses optional,
conditional-stage, disputed, progression, absent-source and live catalogue cases.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from scripts.osrs_phase7_readiness_matrix import build_phase7_review_readiness_matrix
from scripts.osrs_phase8_composite_simulator import (
    Component, CompositePlan, AUTHORITY_CODE, compose_states, valid_level,
)
from scripts.osrs_phase8_condition_simulator import (
    UNKNOWN, MET, UNMET, all_states, compare_synthetic_points,
)
from scripts.osrs_phase8_skill_simulator import compare_skill_synthetically, parse_levels
from scripts.osrs_phase8_prerequisite_simulator import _parse_args as parse_refs

ROOT = Path(__file__).resolve().parents[1]
PINS = {'scripts/osrs_phase8_composite_simulator.py': 'cb65bb0b9e55fc08116dbaea6720388fdfeb3635b0de1d31f423a357de52c9b6', 'scripts/osrs_phase8_skill_simulator.py': 'ad9aff8cdd128d3ec8b1c218d2a2ac147cc7cf610621c1d0f9f3ef0307690d50', 'scripts/osrs_phase8_condition_simulator.py': 'e2a8697a4e7333b580ccc6fb5cb90ef3db0f721b82d78313f84b2611192a707c', 'scripts/osrs_phase8_prerequisite_simulator.py': '2600d992981bda12603da3a533b97cf92d6600e863b2f27b8b924a02d446e43b', 'scripts/osrs_phase7_readiness_matrix.py': '447eddf82ccbd2523028f8316ba4a231b17a3231edef8ff00da7d6d60dcbe494', 'scripts/osrs_phase8_fast_context_280537.py': '0793b0a5ed9a5ff295d975b8c1d6d1410fe04230db6dbdafb9d52735faafcae4', 'data/osrs_requirement_proposals_v1.json': 'b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416', 'data/osrs_requirement_reviews_v1.json': 'bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb'}


def require(ok: bool, why: str) -> None:
    if not ok:
        raise ValueError('Step 280.539 refused: ' + why)


def build_fast_skill_source_verified_plan(
    quest_id: str, *,
    hypothetical_quest_points: int | None = None,
    hypothetical_base_levels: dict[str, int] | None = None,
    hypothetical_effective_levels: dict[str, int] | None = None,
    hypothetical_prerequisite_markers: dict[str, bool | None] | None = None,
) -> CompositePlan:
    """Restricted synthetic-only parity path for source-supported direct skills.

    Not a live API. No skill data, prerequisite, or account state is inferred.
    """
    require(type(quest_id) is str and bool(quest_id), 'Non-empty quest ID required')
    require(valid_level(hypothetical_quest_points), 'Quest Points must be non-negative integer or omitted')
    base = {} if hypothetical_base_levels is None else hypothetical_base_levels
    effective = {} if hypothetical_effective_levels is None else hypothetical_effective_levels
    markers = {} if hypothetical_prerequisite_markers is None else hypothetical_prerequisite_markers
    require(all(type(x) is dict for x in (base, effective, markers)),
            'Skill and prerequisite observations must be explicit dictionaries')
    for levels in (base, effective):
        require(all(type(k) is str and bool(k) and type(v) is int and 0 <= v <= 1_000_000
                    for k, v in levels.items()),
                'Synthetic skill levels must be bounded non-negative integers, not Boolean')
    require(all(type(k) is str and bool(k) and (type(v) is bool or v is None)
                for k,v in markers.items()), 'Prerequisite markers must be Boolean or None')
    for name, expected in PINS.items():
        path = ROOT / name
        require(path.is_file() and sha256(path.read_bytes()).hexdigest() == expected,
                'Protected upstream source changed: ' + name)
    matrix = build_phase7_review_readiness_matrix()
    summary = matrix.counts()
    require(len(matrix.records) == 74 and summary['live_review_only'] == 13 and
            summary['preview_only'] == 61 and
            summary['records_authorised_for_new_eligibility'] == 0 and
            not matrix.player_evidence_verified and not matrix.activation_authorised and
            not matrix.automatic_eligibility_authorised,
            'Frozen review inventory or authorisation boundary changed')
    rec = matrix.for_quest(quest_id)
    require(rec.location == 'PREVIEW_ONLY' and rec.status == 'PREVIEW_ONLY_NOT_AUTHORISED' and
            not rec.player_evidence_verified and not rec.activation_authorised and
            not rec.automatic_eligibility_authorised,
            'This fast path supports blocked preview quests only')
    require(rec.source_skill_count > 0 and
            not rec.optional_skill_routes_unverified and not rec.multi_stage_skill_pairs and
            not rec.source_dispute_codes and not rec.started_or_inherited_finding_codes and
            not rec.live_boostability_metadata_missing and
            'MISSING_FROZEN_REQUIREMENTS_FIELD' not in rec.original_blocker_codes and
            'SOURCE_SKILLS_UNAVAILABLE' not in rec.original_blocker_codes and
            'SKILL_SOURCE_EXCEPTIONS' not in rec.original_blocker_codes and
            'CONDITIONAL_SKILL_REVIEW' not in rec.original_blocker_codes,
            'Needs established full simulator: conditional, disputed, absent or unsupported skills')
    if hypothetical_quest_points is not None:
        require(rec.required_quest_points_unverified is not None,
                'No source-verified Quest Points threshold exists')

    reviews_doc = json.loads((ROOT/'data/osrs_requirement_reviews_v1.json').read_text(encoding='utf-8-sig'))
    proposals_doc = json.loads((ROOT/'data/osrs_requirement_proposals_v1.json').read_text(encoding='utf-8-sig'))
    require(len(reviews_doc['reviews']) == 212 and len(proposals_doc['proposals']) == 214,
            'Frozen review or proposal inventory changed')
    matches = [r for r in reviews_doc['reviews'] if r['quest_id'] == quest_id]
    proposal_matches = [p for p in proposals_doc['proposals'] if p['quest_id'] == quest_id]
    require(len(matches) == len(proposal_matches) == 1,
            'Quest missing or duplicated in frozen source')
    frozen, proposal = matches[0], proposal_matches[0]
    require(frozen['review_status'] == 'PENDING' and frozen['activation_status'] == 'NOT_ACTIVATED'
            and proposal['requirements_status'] == 'FIELD_PRESENT'
            and proposal['approval_status'] == 'UNVERIFIED'
            and proposal['eligibility_status'] == 'NOT_EVALUATED',
            'Frozen review/requirements status changed')
    source_rows = proposal['observations']['skills']['skills']
    frozen_skills = frozen['proposed_direct_skill_requirements']
    require(type(source_rows) is list and len(source_rows) == rec.source_skill_count and
            type(frozen_skills) is dict and len(frozen_skills) == len(source_rows) and
            all(type(s) is dict and type(s.get('skill')) is str and type(s.get('level')) is int
                and s['level'] > 0 and s.get('boostable') in ('yes','no','unknown')
                and s.get('required_to_start') in ('yes','no','unknown')
                and s.get('condition_kind') == 'NONE_DETECTED'
                and s.get('needs_condition_review') is False
                and s.get('verification_status') == 'UNVERIFIED'
                and type(s.get('line_number')) is int and s['line_number'] > 0
                and type(s.get('source_text')) is str
                and frozen_skills.get(s['skill']) == s['level']
                for s in source_rows),
            'Frozen direct skills or conditional provenance changed')
    skills = {s['skill']: s for s in source_rows}
    require(len(skills) == len(source_rows) and set(base) <= set(skills) and
            set(effective) <= set(skills) and
            set(rec.unknown_boostability_skills) == {s['skill'] for s in source_rows if s['boostable'] == 'unknown'} and
            set(rec.unknown_skill_start_flags) == {s['skill'] for s in source_rows if s['required_to_start'] == 'unknown'},
            'Source skill observations disagree with reviewed matrix or synthetic inputs')

    refs = frozen['proposed_direct_prerequisite_quest_ids']
    require(type(refs) is list and len(refs) == len(set(refs)) and
            all(type(r) is str and r for r in refs) and set(markers) <= set(refs) and
            set(rec.parsed_preview_only_prerequisites) <= set(refs) and
            set(rec.unknown_prerequisite_start_flags) <= set(refs),
            'Frozen prerequisite source or supplied marker differs')
    components: list[Component] = []
    def add(code: str, state: str, detail: str) -> None:
        require(not any(c.code == code for c in components), 'Duplicate component')
        components.append(Component(code, state, detail))
    if rec.required_quest_points_unverified is not None:
        add('QUEST_POINTS', compare_synthetic_points(rec.required_quest_points_unverified,
            hypothetical_quest_points),
            'Frozen numerical threshold; supplied value hypothetical and unverified')
    skill_states = tuple(compare_skill_synthetically(s['level'], s['boostable'],
        base=base.get(s['skill']), effective=effective.get(s['skill'])) for s in source_rows)
    add('COMPULSORY_DIRECT_SKILLS', all_states(skill_states),
        'Pure numeric comparisons; documented optional and multi-stage skills excluded')
    if rec.unknown_boostability_skills or rec.unknown_skill_start_flags:
        add('UNKNOWN_SKILL_METADATA', UNKNOWN,
            'Boostability or required-to-start source token unknown')
    if refs:
        states = tuple(UNKNOWN if markers.get(r) is None else
                       MET if markers[r] else UNMET for r in refs)
        add('PARSED_PREREQUISITE_MARKERS', all_states(states),
            'Synthetic markers are not started or completed quest observations')
    if rec.parser_omission_codes:
        add('MISSING_PARSER_LINKS', UNKNOWN,
            'Original unparsed source links are evidence-only; no graph edges added')
    if rec.unknown_prerequisite_start_flags:
        add('UNKNOWN_PREREQUISITE_START_TIME', UNKNOWN,
            'Source start flags are not account observations')
    if (rec.unmeasured_access_count or rec.original_blocker_codes or
        rec.unresolved_finding_codes or rec.parser_omission_codes or
        rec.source_dispute_codes or rec.started_or_inherited_finding_codes or
        rec.parsed_preview_only_prerequisites):
        add('FROZEN_UNRESOLVED_OR_ACCESS_BOUNDARIES', UNKNOWN,
            'Immutable review, access, source and staged-dependency restrictions remain')
    add(AUTHORITY_CODE, UNKNOWN,
        'Independent new eligibility authorisation absent, even for reviewed already-live quests')
    measurable = tuple(c.synthetic_state for c in components if c.code in (
        'QUEST_POINTS', 'COMPULSORY_DIRECT_SKILLS', 'PARSED_PREREQUISITE_MARKERS'))
    measurable_state = all_states(measurable) if measurable else UNKNOWN
    overall = compose_states(tuple(c.synthetic_state for c in components))
    require(overall != MET and components[-1].code == AUTHORITY_CODE and
            components[-1].synthetic_state == UNKNOWN and
            all(not c.player_evidence_verified and not c.activation_authorised and
                    not c.automatic_eligibility_authorised for c in components),
            'Synthetic comparison crossed authorisation boundary')
    return CompositePlan(
        quest_id=quest_id, original_scope=rec.location,
        components=tuple(components), synthetic_measurable_components_state=measurable_state,
        overall_state=overall,
        original_unresolved_finding_codes=rec.unresolved_finding_codes,
        original_source_dispute_codes=rec.source_dispute_codes,
        original_missing_parser_link_codes=rec.parser_omission_codes,
        optional_route_retained=False, multi_stage_checkpoints_retained=(),
        parsed_reference_ids=tuple(refs), typed_partial_milestone_ids=(),
        required_quest_points=rec.required_quest_points_unverified,
        supplied_quest_points_synthetic=hypothetical_quest_points,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description='Opt-in synthetic direct-skill fast path (never eligibility)')
    parser.add_argument('--quest', required=True)
    parser.add_argument('--points', type=int)
    parser.add_argument('--base', action='append', default=[], metavar='skill=N')
    parser.add_argument('--effective', action='append', default=[], metavar='skill=N')
    parser.add_argument('--ref', action='append', default=[], metavar='quest=true|false|unknown')
    args = parser.parse_args()
    start = perf_counter()
    plan = build_fast_skill_source_verified_plan(args.quest,
        hypothetical_quest_points=args.points,
        hypothetical_base_levels=parse_levels(args.base),
        hypothetical_effective_levels=parse_levels(args.effective),
        hypothetical_prerequisite_markers=parse_refs(args.ref))
    print('STEP 280.539 - SOURCE-VERIFIED DIRECT-SKILL FAST PATH')
    print(json.dumps(asdict(plan), indent=2, sort_keys=True))
    print(f'Elapsed seconds: {perf_counter()-start:.3f}')
    print('Player evidence verified: NO; eligibility or activation: NOT AUTHORISED')
    print('STEP 280.539: PASS - SYNTHETIC ONLY')


if __name__ == '__main__':
    main()
