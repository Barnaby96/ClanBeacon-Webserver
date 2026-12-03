"""Phase 8 Step 280.532: synthetic started/partial milestones and parser gaps.

STRICTLY NON-OPERATIONAL. Hypothetical flags are not player observations.
Typed milestones are drawn only from already-frozen preview conditions. An
unparsed link is NEVER fabricated into the prerequisite graph or silently
satisfied by a synthetic flag. No production resolver may import this module.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path

from scripts.osrs_phase7_staging_frontier08 import build_phase7_eighth_frontier_preview
from scripts.osrs_phase7_start_progress_evidence import build_phase7_start_progress_report
from scripts.osrs_phase7_source_integrity_evidence import build_phase7_source_integrity_report
from scripts.osrs_phase8_condition_simulator import MET, UNMET, UNKNOWN, all_states
from scripts.osrs_phase8_route_stage_simulator import synthetic_choice_state

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "scripts/osrs_phase7_staging_frontier08.py": "23480734061cbd379629306eda197a810ef197d2b0e8078cf1fff3ccaf5c7c5b",
    "scripts/osrs_phase7_start_progress_evidence.py": "bffbff2fc62b2950463148f05c326b9745718cae19fa6b2ef52f2eabdf910c0a",
    "scripts/osrs_phase7_source_integrity_evidence.py": "56a76fb7dfd499304a7abe296fc2b2867e7d0f34855322676258a7589e875f1e",
    "scripts/osrs_phase8_condition_simulator.py": "e2a8697a4e7333b580ccc6fb5cb90ef3db0f721b82d78313f84b2611192a707c",
    "scripts/osrs_phase8_route_stage_simulator.py": "d557f9cc8fa8d3b2a6412f92081d8e73f3870b4f610ba93f3e9835bf534c8c6d",
}
EXPECTED_TYPED = {
    "miniquest_curse_of_the_empty_lord": (
        "desert_treasure_i", "the_restless_ghost"),
    "rag_and_bone_man_ii": ("creature_of_fenkenstrain",),
}
NOT_AUTHORISED = "SYNTHETIC_PROGRESSION_NOT_PLAYER_EVIDENCE"


def require(ok: bool, why: str) -> None:
    if not ok:
        raise ValueError("Step 280.532 synthetic progression refused: " + why)


def compare_hypothetical_milestone(observation: bool | None) -> str:
    """Pure three-valued comparison, not evidence the milestone occurred."""
    return synthetic_choice_state(observation)


@dataclass(frozen=True, slots=True)
class MilestoneComparison:
    partial_quest_id: str
    condition_id: str
    exact_source_condition: str
    source_wikitext_sha256: str
    synthetic_state: str
    evidence_state: str = "NOT_INDEPENDENTLY_MEASURED"
    is_completed_quest_prerequisite: bool = False
    player_evidence_verified: bool = False


@dataclass(frozen=True, slots=True)
class UnresolvedSourceCondition:
    code: str
    exact_source_detail: str
    source_line: int | None
    evidence_urls: tuple[str, ...]
    state: str = UNKNOWN
    source_kind: str = "UNMEASURED_REVIEW_FINDING_NOT_PARSED_REQUIREMENT"
    player_evidence_verified: bool = False


@dataclass(frozen=True, slots=True)
class SyntheticProgressPlan:
    quest_id: str
    typed_milestones: tuple[MilestoneComparison, ...]
    historical_progression_findings: tuple[UnresolvedSourceCondition, ...]
    missing_parser_links: tuple[UnresolvedSourceCondition, ...]
    parsed_direct_prerequisites: tuple[str, ...]
    synthetic_milestones_state: str
    overall_state: str
    authorisation_gate_state: str = UNKNOWN
    status: str = NOT_AUTHORISED
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    inferred_missing_links: bool = False


@dataclass(frozen=True, slots=True)
class SyntheticProgressInventory:
    quest_ids: tuple[str, ...]
    explicitly_typed_milestones: tuple[tuple[str, str], ...]
    historical_progression_quest_count: int
    historical_progression_finding_count: int
    parser_omission_quest_count: int
    parser_omission_finding_count: int
    original_live_count: int = 151
    original_preview_count: int = 61
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    prerequisite_graph_modified: bool = False


def verify_source() -> tuple[dict, dict, dict, SyntheticProgressInventory]:
    """Source pin and cross-report checks happen on *every* invocation."""
    for name, expected in PINS.items():
        path = ROOT / name
        require(path.is_file() and sha256(path.read_bytes()).hexdigest() == expected,
                "protected predecessor fingerprint changed: " + name)
    start = build_phase7_start_progress_report()
    integrity = build_phase7_source_integrity_report()
    preview = build_phase7_eighth_frontier_preview()
    live_count = 151
    quest_map = {q.quest_id: q for q in preview.preview_catalogue[live_count:]}
    start_map = {r.quest_id: r for r in start.records}
    source_map = {r.quest_id: r for r in integrity.records}
    require(len(preview.preview_catalogue) == 212 and
            len(quest_map) == len(start_map) == len(source_map) == 61 and
            set(quest_map) == set(start_map) == set(source_map) and
            not preview.activation_authorised and
            not preview.automatic_eligibility_authorised and
            not start.player_progress_verified and
            not integrity.player_evidence_verified and
            not integrity.prerequisite_graph_modified and
            not start.activation_authorised and
            not integrity.activation_authorised,
            "source views are no longer 151 live plus 61 blocked previews")
    typed = {}
    for quest_id, q in quest_map.items():
        conditions = tuple(c for c in q.non_skill_conditions
                           if c.condition_kind == "PARTIAL_QUEST_PROGRESSION")
        require(all(c.quest_id == quest_id and
                    c.evidence_status == "NOT_INDEPENDENTLY_MEASURED" and
                    c.planning_policy == "ASSUMED_FOR_PLANNING_ONLY" and
                    c.partial_quest_id and
                    c.condition_id == "unmeasured_started_" + c.partial_quest_id and
                    len(c.source_wikitext_sha256) == 64
                    for c in conditions),
                "typed progression condition became operational or malformed")
        if conditions:
            typed[quest_id] = tuple(sorted(conditions, key=lambda c: c.partial_quest_id))
        require(q.quest_id == quest_id, "review/preview quest ID mismatch")
        require(source_map[quest_id].parsed_direct_prerequisites == q.prerequisite_quest_ids,
                "reviewed prerequisites diverged from preview")
    require(set(typed) == set(EXPECTED_TYPED) and
            {k: tuple(c.partial_quest_id for c in values) for k, values in typed.items()} == EXPECTED_TYPED,
            "frozen three explicitly typed milestone IDs changed")
    require(all(len([p for p in start_map[k].progress
                     if p.source_kind == "TYPED_PARTIAL_PROGRESSION_UNMEASURED"]) == len(v)
                for k, v in typed.items()) and
            sum(sum(p.source_kind == "TYPED_PARTIAL_PROGRESSION_UNMEASURED"
                    for p in r.progress) for r in start_map.values()) == 3,
            "typed milestones disagree with immutable blocker registry")
    require(sum(bool(r.inherited_or_started_milestones) for r in source_map.values()) == 7 and
            sum(len(r.inherited_or_started_milestones) for r in source_map.values()) == 7 and
            sum(bool(r.parser_omissions) for r in source_map.values()) == 5 and
            sum(len(r.parser_omissions) for r in source_map.values()) == 6,
            "historical started/partial or parser-omission inventory changed")
    for quest_id, row in source_map.items():
        require(not row.activation_authorised and not row.automatic_eligibility_authorised and
                not row.player_evidence_verified and not row.missing_links_inferred_as_prerequisites and
                start_map[quest_id].status == "PREVIEW_ONLY_NOT_AUTHORISED",
                "source record granted authority: " + quest_id)
    inventory = SyntheticProgressInventory(
        tuple(sorted(quest_map)),
        tuple(sorted((qid, c.partial_quest_id)
                     for qid, rows in typed.items() for c in rows)),
        7, 7, 5, 6,
    )
    return typed, start_map, source_map, inventory


def _unresolved(findings: tuple, kind: str) -> tuple[UnresolvedSourceCondition, ...]:
    return tuple(UnresolvedSourceCondition(
        code=f.code, exact_source_detail=f.exact_detail,
        source_line=f.source_line, evidence_urls=f.evidence_refs, source_kind=kind)
        for f in findings)


def simulate_progression(quest_id: str, *,
                         synthetic_milestones: dict[str, bool | None] | None = None,
                         ) -> SyntheticProgressPlan:
    """Synthetic assertions ONLY for the exact three typed milestone IDs.

    Missing links and seven historical findings are ALWAYS unverified, even
    if every supplied hypothetical milestone is true. No actual player
    start, complete, item, access, or membership status is observed.
    """
    require(type(quest_id) is str and bool(quest_id), "nonempty quest ID required")
    require(synthetic_milestones is None or type(synthetic_milestones) is dict,
            "hypothetical milestones must be a dictionary or omitted")
    typed, starts, sources, inventory = verify_source()
    require(quest_id in inventory.quest_ids, "quest is not preview-only: " + quest_id)
    known = {c.partial_quest_id for c in typed.get(quest_id, ())}
    observations = {} if synthetic_milestones is None else synthetic_milestones
    require(all(type(k) is str and k in known and (v is None or type(v) is bool)
                for k, v in observations.items()),
            "hypothetical observation is unrecognised or not boolean/None")
    report = sources[quest_id]
    comparisons = tuple(MilestoneComparison(
        c.partial_quest_id, c.condition_id, c.detail,
        c.source_wikitext_sha256,
        compare_hypothetical_milestone(observations.get(c.partial_quest_id)),
    ) for c in typed.get(quest_id, ()))
    source_findings = _unresolved(report.inherited_or_started_milestones,
                                  "HISTORICAL_STARTED_OR_PARTIAL_FINDING")
    parser_gaps = _unresolved(report.parser_omissions,
                              "UNPARSED_SOURCE_LINK_NOT_A_GRAPH_EDGE")
    require(all(c.partial_quest_id not in report.parsed_direct_prerequisites
                for c in comparisons),
            "typed started/partial milestone incorrectly became completed-quest edge")
    substate = all_states(tuple(c.synthetic_state for c in comparisons)) if comparisons else UNKNOWN
    overall = all_states((substate, UNKNOWN,
                          *(f.state for f in source_findings),
                          *(g.state for g in parser_gaps)))
    require(overall != MET and not report.missing_links_inferred_as_prerequisites,
            "hypothetical milestone escaped independent authorisation gate")
    return SyntheticProgressPlan(
        quest_id=quest_id, typed_milestones=comparisons,
        historical_progression_findings=source_findings,
        missing_parser_links=parser_gaps,
        parsed_direct_prerequisites=report.parsed_direct_prerequisites,
        synthetic_milestones_state=substate, overall_state=overall,
    )


def _parse_flags(raw: list[str]) -> dict[str, bool | None]:
    observed: dict[str, bool | None] = {}
    for item in raw:
        require(type(item) is str and "=" in item,
                "synthetic flags must be MILESTONE_ID=true|false|unknown")
        key, value = item.split("=", 1)
        require(key and key not in observed and value in ("true", "false", "unknown"),
                "duplicate or invalid synthetic milestone value")
        observed[key] = {"true": True, "false": False, "unknown": None}[value]
    return observed


def main() -> None:
    ap = argparse.ArgumentParser(description="Pure synthetic progression, never player eligibility")
    ap.add_argument("--quest", metavar="PREVIEW_QUEST_ID")
    ap.add_argument("--synthetic-milestone", action="append", default=[],
                    metavar="MILESTONE_ID=true|false|unknown")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.quest:
        result = simulate_progression(
            args.quest, synthetic_milestones=_parse_flags(args.synthetic_milestone))
        value = {"plan": asdict(result), "activation_authorised": False,
                 "automatic_eligibility_authorised": False,
                 "player_evidence_verified": False,
                 "prerequisite_graph_modified": False}
    else:
        require(not args.synthetic_milestone,
                "synthetic milestones require a specific preview quest")
        inv = verify_source()[3]
        value = {"inventory": asdict(inv), "activation_authorised": False,
                 "automatic_eligibility_authorised": False,
                 "player_evidence_verified": False,
                 "prerequisite_graph_modified": False}
    if args.json:
        print(json.dumps(value, indent=2, sort_keys=True))
    else:
        print("STEP 280.532 - SOURCE-PINNED SYNTHETIC PROGRESSION")
        print(json.dumps(value, indent=2, sort_keys=True))
        print("Started/partial progress flags: HYPOTHETICAL ONLY; parser links not inserted")
        print("Independent eligibility authorisation: NOT GRANTED")
        print("STEP 280.532: PASS - SIMULATION ONLY")


if __name__ == "__main__":
    main()
