"""Step 280.537: opt-in, fail-closed fast path for reviewed quests with zero direct skills.

Makes one source-verified matrix, then compares pure numeric and existing parsed
reference markers directly against the hash-pinned historical review. No global
cache, shared mutable state, verified player observation, graph edit or activation.
Unsupported quests/conditions deliberately reject instead of guessing. The
installed Step 280.535 composite implementation is untouched.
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

ROOT = Path(__file__).resolve().parents[1]
PINS = {'scripts/osrs_phase8_composite_simulator.py': 'cb65bb0b9e55fc08116dbaea6720388fdfeb3635b0de1d31f423a357de52c9b6', 'scripts/osrs_phase7_readiness_matrix.py': '447eddf82ccbd2523028f8316ba4a231b17a3231edef8ff00da7d6d60dcbe494', 'data/osrs_requirement_reviews_v1.json': 'bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb', 'scripts/osrs_phase8_condition_simulator.py': 'e2a8697a4e7333b580ccc6fb5cb90ef3db0f721b82d78313f84b2611192a707c'}


def require(check: bool, why: str) -> None:
    if not check:
        raise ValueError("Step 280.537 refused: " + why)


def build_fast_source_verified_plan(
    quest_id: str, *, hypothetical_quest_points: int | None = None,
    hypothetical_prerequisite_markers: dict[str, bool | None] | None = None,
) -> CompositePlan:
    """Fast path restricted to preview quests with NO direct skill rows/milestones.

    Source is read and validated on EACH invocation. Inputs are synthetic only;
    never use this API for account eligibility or live resolver integration.
    """
    require(type(quest_id) is str and bool(quest_id), "Non-empty quest ID required")
    require(valid_level(hypothetical_quest_points), "Quest Points must be non-negative integer or omitted")
    require(hypothetical_prerequisite_markers is None or type(hypothetical_prerequisite_markers) is dict,
            "Synthetic reference markers must be a dictionary or omitted")
    for name, expected in PINS.items():
        path = ROOT / name
        require(path.is_file() and sha256(path.read_bytes()).hexdigest() == expected,
                "Protected upstream source changed: " + name)
    matrix = build_phase7_review_readiness_matrix()
    require(len(matrix.records) == 74 and matrix.counts()['live_review_only'] == 13
            and matrix.counts()['preview_only'] == 61
            and matrix.counts()['records_authorised_for_new_eligibility'] == 0
            and not matrix.player_evidence_verified
            and not matrix.activation_authorised and not matrix.automatic_eligibility_authorised,
            "Original source-verified review inventory changed")
    rec = matrix.for_quest(quest_id)
    require(rec.location == 'PREVIEW_ONLY' and rec.status == 'PREVIEW_ONLY_NOT_AUTHORISED'
            and not rec.player_evidence_verified and not rec.activation_authorised
            and not rec.automatic_eligibility_authorised,
            "Not a blocked preview-only quest")
    require(rec.source_skill_count == 0 and
            'MISSING_FROZEN_REQUIREMENTS_FIELD' not in rec.original_blocker_codes and
            'SOURCE_SKILLS_UNAVAILABLE' not in rec.original_blocker_codes and
            not rec.unknown_boostability_skills
            and not rec.unknown_skill_start_flags
            and not rec.live_boostability_metadata_missing
            and not rec.optional_skill_routes_unverified
            and not rec.multi_stage_skill_pairs
            and not rec.source_dispute_codes
            and not rec.started_or_inherited_finding_codes,
            "Needs the established full simulator; fast path has no direct skills or milestones")
    if hypothetical_quest_points is not None:
        require(rec.required_quest_points_unverified is not None,
                "Quest has no source-verified Quest Points threshold")
    doc = json.loads((ROOT / 'data/osrs_requirement_reviews_v1.json').read_text(encoding='utf-8-sig'))
    reviews = [r for r in doc['reviews'] if r['quest_id'] == quest_id]
    require(len(reviews) == 1 and len(doc['reviews']) == 212, "Frozen review inventory mismatch")
    frozen = reviews[0]
    refs = frozen['proposed_direct_prerequisite_quest_ids']
    require(type(refs) is list and len(refs) == len(set(refs))
            and all(type(r) is str and r for r in refs)
            and not frozen['proposed_direct_skill_requirements']
            and frozen['review_status'] == 'PENDING'
            and frozen['activation_status'] == 'NOT_ACTIVATED'
            and set(rec.parsed_preview_only_prerequisites) <= set(refs)
            and set(rec.unknown_prerequisite_start_flags) <= set(refs),
            "Frozen direct prerequisites, status or skill requirements changed")
    markers = hypothetical_prerequisite_markers or {}
    require(all(type(k) is str and k in refs and (type(v) is bool or v is None)
                for k, v in markers.items()),
            "Markers must be Boolean/None and refer to a recorded prerequisite")
    components: list[Component] = []
    def add(code, state, detail):
        components.append(Component(code, state, detail))
    if rec.required_quest_points_unverified is not None:
        add('QUEST_POINTS', compare_synthetic_points(rec.required_quest_points_unverified,
              hypothetical_quest_points),
            'Frozen numerical threshold; supplied value hypothetical and unverified')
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
    measured = tuple(c.synthetic_state for c in components if c.code in
                     ('QUEST_POINTS', 'PARSED_PREREQUISITE_MARKERS'))
    measurable_state = all_states(measured) if measured else UNKNOWN
    overall = compose_states(tuple(c.synthetic_state for c in components))
    require(overall != MET and components[-1].code == AUTHORITY_CODE
            and components[-1].synthetic_state == UNKNOWN
            and all(not c.player_evidence_verified and not c.activation_authorised
                    and not c.automatic_eligibility_authorised for c in components),
            "Synthetic comparison would grant eligibility")
    return CompositePlan(
        quest_id=quest_id, original_scope=rec.location,
        components=tuple(components),
        synthetic_measurable_components_state=measurable_state,
        overall_state=overall,
        original_unresolved_finding_codes=rec.unresolved_finding_codes,
        original_source_dispute_codes=rec.source_dispute_codes,
        original_missing_parser_link_codes=rec.parser_omission_codes,
        optional_route_retained=False,
        multi_stage_checkpoints_retained=(),
        parsed_reference_ids=tuple(refs),
        typed_partial_milestone_ids=(),
        required_quest_points=rec.required_quest_points_unverified,
        supplied_quest_points_synthetic=hypothetical_quest_points,
    )


def main():
    ap = argparse.ArgumentParser(description='Opt-in source-verified fast hypothetical comparisons')
    ap.add_argument('--quest', required=True)
    ap.add_argument('--points', type=int)
    ap.add_argument('--ref', action='append', default=[], metavar='QUEST=true|false|unknown')
    a = ap.parse_args()
    from scripts.osrs_phase8_prerequisite_simulator import _parse_args
    begin = perf_counter()
    result = build_fast_source_verified_plan(a.quest,
        hypothetical_quest_points=a.points,
        hypothetical_prerequisite_markers=_parse_args(a.ref))
    print('STEP 280.537 - SOURCE-PINNED SINGLE-EVALUATION FAST PATH')
    print(json.dumps(asdict(result), indent=2, sort_keys=True))
    print(f'Elapsed seconds: {perf_counter()-begin:.3f}')
    print('Result is SYNTHETIC ONLY; no player evidence, eligibility or activation')
    print('STEP 280.537: PASS - SOURCE-VERIFIED, NON-OPERATIONAL')

if __name__ == '__main__':
    main()
