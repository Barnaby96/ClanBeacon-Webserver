"""Phase 8 Step 280.534: source-pinned, non-operational direct-skill comparisons.

Only hypothetical base/effective levels are accepted. Source boostability,
start-timing flags, optional routes and disputed multi-stage requirements are
preserved as independent blockers. There is no player data, eligibility,
activation, database connection, live resolver or graph modification.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path

from scripts.osrs_phase7_boostability_evidence import build_phase7_boostability_report
from scripts.osrs_phase7_conditional_routes_evidence import build_phase7_conditional_route_report
from scripts.osrs_phase8_condition_simulator import MET, UNMET, UNKNOWN, all_states

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    'scripts/osrs_phase7_boostability_evidence.py': '99fa63169bec38599fea5172d4ad1999aae16524146c64f1226d32506dc57a9a',
    'scripts/osrs_phase7_conditional_routes_evidence.py': 'a9f4ffce2646a0c0993fcd0450a7bf1206e38b44167fca0f3dae063a4d99cefa',
    'scripts/osrs_phase8_condition_simulator.py': 'e2a8697a4e7333b580ccc6fb5cb90ef3db0f721b82d78313f84b2611192a707c',
    'scripts/osrs_phase8_prerequisite_simulator.py': '2600d992981bda12603da3a533b97cf92d6600e863b2f27b8b924a02d446e43b',
}
SCOPE = 'SYNTHETIC_DIRECT_SKILLS_NEVER_PLAYER_EVIDENCE_OR_ELIGIBILITY'
STATUS = 'SYNTHETIC_ONLY_NOT_ELIGIBILITY_AUTHORISED'
BOOST_UNKNOWN = 'UNKNOWN_SOURCE_BOOSTABILITY_NOT_INFERRED'
OPTIONAL = 'DOCUMENTED_NONMANDATORY_ROUTE_NOT_A_COMPULSORY_SKILL'
MULTI_STAGE = 'SEPARATE_STAGE_MODEL_REQUIRED'


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError('Step 280.534 rejected synthetic skill input: ' + reason)


def validate_level(value: int | None) -> None:
    require(value is None or (type(value) is int and 0 <= value <= 1_000_000),
            'A hypothetical level must be a bounded non-negative integer or unknown, not boolean')


def compare_skill_synthetically(required: int, boostability: str,
                                *, base: int | None = None,
                                effective: int | None = None) -> str:
    """Raw mathematical test only; boostability='unknown' always stays UNKNOWN.

    An unboostable check NEVER reads effective. A boostable check may use a
    hypothetical effective level; base at threshold also suffices numerically.
    An absent effective level when base is low does NOT imply the boost failed.
    """
    require(type(required) is int and required > 0, 'Positive source threshold required')
    require(boostability in ('yes', 'no', 'unknown'), 'Original boostability token required')
    validate_level(base)
    validate_level(effective)
    if boostability == 'unknown':
        return UNKNOWN
    if boostability == 'no':
        return UNKNOWN if base is None else MET if base >= required else UNMET
    if base is not None and base >= required:
        return MET
    return UNKNOWN if effective is None else MET if effective >= required else UNMET


@dataclass(frozen=True, slots=True)
class SyntheticSkillRow:
    skill: str
    required_level: int
    original_boostability: str
    original_required_to_start: str
    source_line: int
    exact_source_text: str
    supplied_base: int | None
    supplied_effective: int | None
    synthetic_numeric_state: str
    treatment: str
    timing_state: str
    player_evidence_verified: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class SyntheticSkillPlan:
    quest_id: str
    source_scope: str
    rows: tuple[SyntheticSkillRow, ...]
    original_source_disputes: tuple[str, ...]
    original_start_flag_disputes: tuple[str, ...]
    required_separate_stage_skills: tuple[str, ...]
    live_metadata_missing: bool
    hypothetical_compulsory_skill_state: str
    overall_state: str
    authorisation_gate_state: str = UNKNOWN
    status: str = STATUS
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class SyntheticSkillInventory:
    reviewed_quests: int
    reviewed_live_quests: int
    preview_only_quests: int
    optional_skill_quests: int
    source_boostability_dispute_quests: int
    source_unknown_boostability_quests: int
    live_metadata_gap_quests: int
    source_multi_stage_quests: int
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


def verify_source() -> tuple[dict, dict, SyntheticSkillInventory]:
    """Read all exact, pinned evidence on every call; never cache past tampering."""
    for name, expected in PINS.items():
        p = ROOT / name
        require(p.is_file() and sha256(p.read_bytes()).hexdigest() == expected,
                'Protected evidence fingerprint changed: ' + name)
    report = build_phase7_boostability_report()
    alternatives = build_phase7_conditional_route_report()
    by_id = {r.quest_id: r for r in report.records}
    alternative_by_id = {r.quest_id: r for r in alternatives.records if r.alternatives}
    require(len(report.records) == len(by_id) == 74 and
            len(alternative_by_id) == 5 and
            len(alternatives.records) == 61 and
            all(not r.activation_authorised and not r.automatic_eligibility_authorised
                    and not r.player_evidence_verified for r in report.records) and
            not alternatives.activation_authorised and
            not alternatives.automatic_eligibility_authorised and
            not report.activation_authorised and
            not report.automatic_eligibility_authorised,
            'Frozen review scope or authorisation boundary changed')
    for qid, record in alternative_by_id.items():
        original = by_id[qid]
        require(len(record.alternatives) == 1 and not original.source_conflicts,
                'Optional-route source no longer unambiguous: ' + qid)
        alt = record.alternatives[0]
        match = [x for x in original.source_rows if x.skill == alt.skill]
        require(len(match) == 1 and match[0].level == alt.listed_level and
                match[0].source_boostable == alt.listed_boostability and
                match[0].source_required_to_start == alt.listed_start_flag and
                not alt.is_compulsory_direct_skill and
                not alt.activation_authorised and
                not alt.automatic_eligibility_authorised,
                'Alternative-skill source changed: ' + qid)
    summary = SyntheticSkillInventory(
        reviewed_quests=len(by_id),
        reviewed_live_quests=sum(x.scope == 'EXISTING_LIVE_REVIEW_ONLY' for x in report.records),
        preview_only_quests=sum(x.scope == 'STAGED_REVIEW_ONLY' for x in report.records),
        optional_skill_quests=len(alternative_by_id),
        source_boostability_dispute_quests=sum(bool(x.source_conflicts) for x in report.records),
        source_unknown_boostability_quests=sum(any(s.source_boostable == 'unknown'
                                              for s in x.source_rows) for x in report.records),
        live_metadata_gap_quests=sum(x.live_boostability_metadata_missing for x in report.records),
        source_multi_stage_quests=sum(bool(x.conditional_stage_checks) for x in report.records),
    )
    require((summary.reviewed_quests, summary.reviewed_live_quests,
             summary.preview_only_quests, summary.optional_skill_quests,
             summary.source_boostability_dispute_quests,
             summary.source_unknown_boostability_quests,
             summary.live_metadata_gap_quests,
             summary.source_multi_stage_quests) == (74, 13, 61, 5, 4, 6, 5, 1),
            'Frozen source skill inventory changed')
    return by_id, alternative_by_id, summary


def simulate_direct_skills(quest_id: str, *,
                           synthetic_base_levels: dict[str, int] | None = None,
                           synthetic_effective_levels: dict[str, int] | None = None,
                           ) -> SyntheticSkillPlan:
    """No verified levels and no real-world boost/route inference, ever."""
    require(type(quest_id) is str and bool(quest_id), 'A reviewed quest ID is required')
    base = {} if synthetic_base_levels is None else synthetic_base_levels
    effective = {} if synthetic_effective_levels is None else synthetic_effective_levels
    require(type(base) is dict and type(effective) is dict,
            'Synthetic levels must be explicit dictionaries')
    for data in (base, effective):
        for k, value in data.items():
            require(type(k) is str and bool(k), 'Synthetic skill name must be nonempty')
            validate_level(value)
            require(value is not None, 'Unknown levels must be omitted instead of assigned null')
    source, options, _ = verify_source()
    require(quest_id in source, 'Quest is not in the 74 reviewed records')
    record = source[quest_id]
    by_skill = {r.skill: r for r in record.source_rows}
    require(set(base) <= set(by_skill) and set(effective) <= set(by_skill),
            'A hypothetical skill cannot be supplied unless present in frozen source')
    optional_skill = options[quest_id].alternatives[0].skill if quest_id in options else None
    special = {x.skill for x in record.conditional_stage_checks}
    rows = []
    states = []
    for skill in record.source_rows:
        optional = skill.skill == optional_skill
        separate = skill.skill in special
        numeric = compare_skill_synthetically(skill.level, skill.source_boostable,
                    base=base.get(skill.skill), effective=effective.get(skill.skill))
        treatment = OPTIONAL if optional else MULTI_STAGE if separate else 'FROZEN_DIRECT_SKILL_NOT_PLAYER_EVIDENCE'
        timing = UNKNOWN if skill.source_required_to_start == 'unknown' else (
            'FROZEN_START_FLAG_YES_NOT_PLAYER_EVIDENCE' if skill.source_required_to_start == 'yes'
            else 'FROZEN_START_FLAG_NO_NOT_PLAYER_EVIDENCE')
        rows.append(SyntheticSkillRow(
            skill.skill, skill.level, skill.source_boostable,
            skill.source_required_to_start, skill.source_line,
            skill.exact_source_text, base.get(skill.skill), effective.get(skill.skill),
            numeric, treatment, timing))
        if not optional and not separate:
            states.append(numeric)
    # No supplied levels / no compulsory skills is UNKNOWN, never vacuous MET.
    mandatory = all_states(tuple(states)) if states else UNKNOWN
    # Even hypothetically met levels cannot resolve start timing, alternate routes,
    # source conflicts, stage gates, player observations or activation authority.
    overall = all_states((mandatory, UNKNOWN))
    require(overall != MET and record.status == 'NOT_AUTHORISED_FOR_PLAYER_ELIGIBILITY',
            'Simulation bypassed the independent authorisation gate')
    return SyntheticSkillPlan(
        quest_id=quest_id, source_scope=record.scope, rows=tuple(rows),
        original_source_disputes=tuple(x.code for x in record.source_conflicts),
        original_start_flag_disputes=tuple(x.code for x in record.start_flag_discrepancies),
        required_separate_stage_skills=tuple(sorted(special)),
        live_metadata_missing=record.live_boostability_metadata_missing,
        hypothetical_compulsory_skill_state=mandatory, overall_state=overall)


def parse_levels(entries: list[str]) -> dict[str, int]:
    """Reject malformed, duplicate or Boolean-like synthetic CLI input."""
    out = {}
    for raw in entries:
        require(raw.count('=') == 1, 'Expected skill=integer')
        k, value = raw.split('=')
        require(bool(k) and k not in out and value.isascii() and value.isdecimal(),
                'Duplicate, empty or nondecimal hypothetical skill')
        out[k] = int(value)
        validate_level(out[k])
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description='Non-operational synthetic direct-skill source comparisons')
    ap.add_argument('--quest', type=str)
    ap.add_argument('--base', action='append', default=[], metavar='skill=integer')
    ap.add_argument('--effective', action='append', default=[], metavar='skill=integer')
    ns = ap.parse_args()
    require(ns.quest or not (ns.base or ns.effective),
            'Synthetic level inputs require --quest')
    print('STEP 280.534 - SOURCE-PINNED SYNTHETIC DIRECT SKILLS')
    if ns.quest:
        result = simulate_direct_skills(ns.quest,
            synthetic_base_levels=parse_levels(ns.base),
            synthetic_effective_levels=parse_levels(ns.effective))
        print(json.dumps(asdict(result), indent=2, sort_keys=True))
    else:
        _, _, summary = verify_source()
        print(json.dumps(asdict(summary), indent=2, sort_keys=True))
    print('Boostability and start timing retained exactly; optional/stage skills not universal gates')
    print('Player evidence: NOT VERIFIED; independent authorisation: NOT GRANTED')
    print('STEP 280.534: PASS - SYNTHETIC ONLY')


if __name__ == '__main__':
    main()
