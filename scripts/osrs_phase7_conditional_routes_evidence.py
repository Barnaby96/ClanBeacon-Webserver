"""Step 280.526: immutable conditional/bypassable skill and access evidence.

Pure report of *source statements already in the guarded preview*. Never use
this report as an eligibility predicate. It distinguishes actual documented
skill alternatives from broad modelling review flags and unmeasured access.
No player evidence, databases, live-quest additions, or activations.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from scripts.osrs_phase7_eligibility_blockers import (
    build_phase7_blocker_report, NOT_AUTHORISED, QuestBlockerRecord,
)
from scripts.osrs_phase7_staging_frontier08 import build_phase7_eighth_frontier_preview
from scripts.osrs_phase7_start_progress_evidence import build_phase7_start_progress_report

ROOT = Path(__file__).resolve().parents[1]
PREDECESSOR_PINS = {
    "scripts/osrs_phase7_eligibility_blockers.py":
        "a2b4901e495cdcb8d67b5d9ae6aef3956637bbce975055f10e5ae14d186efb6c",
    "scripts/osrs_phase7_start_progress_evidence.py":
        "bffbff2fc62b2950463148f05c326b9745718cae19fa6b2ef52f2eabdf910c0a",
}
SCOPE = "PREVIEW_ONLY_NONMANDATORY_AND_ACCESS_REQUIREMENTS_UNMEASURED"
UNMEASURED = "NOT_OBSERVED_OR_VERIFIED"
CONDITION_KIND = "ALTERNATIVE_SKILL_OR_NON_SKILL"
ALTERNATIVE_QUEST_IDS = frozenset({
    "enakhras_lament", "miniquest_curse_of_the_empty_lord",
    "my_arms_big_adventure", "rag_and_bone_man_ii", "rum_deal",
})


def require(value: bool, message: str) -> None:
    if not value:
        raise ValueError("Phase 7 conditional route report refused: " + message)


@dataclass(frozen=True, slots=True)
class UnmeasuredSkillAlternative:
    quest_id: str
    skill: str
    listed_level: int
    listed_boostability: str
    listed_start_flag: str
    source_bypass_marker: str
    condition_kind: str
    source_condition_detail: str
    player_evidence_status: str = UNMEASURED
    is_compulsory_direct_skill: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class UnmeasuredAccessNote:
    kind: str
    original_text: str
    player_evidence_status: str = UNMEASURED
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class QuestConditionalRouteRecord:
    quest_id: str
    status: str
    alternatives: tuple[UnmeasuredSkillAlternative, ...]
    access_notes: tuple[UnmeasuredAccessNote, ...]
    has_broad_route_review_flag: bool
    original_blocker_record: QuestBlockerRecord
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    player_evidence_verified: bool = False


@dataclass(frozen=True, slots=True)
class ConditionalRouteReport:
    records: tuple[QuestConditionalRouteRecord, ...]
    scope: str = SCOPE
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    player_evidence_verified: bool = False

    def for_quest(self, quest_id: str) -> QuestConditionalRouteRecord:
        if not isinstance(quest_id, str) or not quest_id:
            raise KeyError("A preview quest ID is required")
        for record in self.records:
            if record.quest_id == quest_id:
                return record
        raise KeyError("Quest is not in the guarded preview: " + quest_id)


def build_phase7_conditional_route_report() -> ConditionalRouteReport:
    """Preserve source-supported skill alternatives, never resolve their routes."""
    for filename, expected in PREDECESSOR_PINS.items():
        path = ROOT / filename
        require(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected,
                "Protected predecessor fingerprint changed: " + filename)
    registry = build_phase7_blocker_report()
    start_report = build_phase7_start_progress_report()
    preview = build_phase7_eighth_frontier_preview()
    quest_definitions = {q.quest_id: q for q in preview.preview_catalogue}
    require(len(preview.preview_catalogue) == 212 and
            len(quest_definitions) == 212 and len(registry.records) == 61 and
            len(start_report.records) == 61 and
            not registry.activation_authorised and
            not start_report.activation_authorised and
            not registry.automatic_eligibility_authorised and
            not start_report.automatic_eligibility_authorised,
            "Expected preview-only predecessor scope changed")
    require(tuple(r.quest_id for r in registry.records) ==
            tuple(r.quest_id for r in start_report.records),
            "Blocker/start evidence scopes have diverged")

    records = []
    for blocked in registry.records:
        quest_id = blocked.quest_id
        require(blocked.status == NOT_AUTHORISED and blocked.has(NOT_AUTHORISED)
                and not blocked.activation_authorised
                and not blocked.automatic_eligibility_authorised,
                "Quest has lost its preview-only blocker: " + quest_id)
        metadata = {m.field: json.loads(m.original_json) for m in blocked.metadata}
        require(len(metadata) == len(blocked.metadata),
                "Duplicated original metadata: " + quest_id)
        original_routes = metadata.get("nonmandatory_skill_routes", {})
        source_rows = metadata.get("source_skill_rows", {})
        require(isinstance(original_routes, dict) and isinstance(source_rows, dict),
                "Unexpected source skill-route metadata: " + quest_id)
        quest = quest_definitions[quest_id]
        by_skill = {}
        for cond in quest.non_skill_conditions:
            if cond.condition_kind == CONDITION_KIND:
                require(cond.alternative_skill_route is not None and
                        cond.partial_quest_id is None and
                        cond.evidence_status == "NOT_INDEPENDENTLY_MEASURED" and
                        cond.planning_policy == "ASSUMED_FOR_PLANNING_ONLY",
                        "Typed alternative silently verified: " + quest_id)
                sid, level, boost = cond.alternative_skill_route
                require(sid not in by_skill, "Duplicate alternative skill: " + quest_id)
                by_skill[sid] = (level, boost, cond.detail)
        require(set(by_skill) == set(original_routes),
                "Original optional source rows and typed alternatives diverge: " + quest_id)
        alternatives = []
        for sid, route in sorted(original_routes.items()):
            require(isinstance(route, list) and len(route) == 3 and
                    type(route[0]) is int and route[0] > 0 and
                    route[1] in ("yes", "no", "unknown") and
                    isinstance(route[2], str) and bool(route[2]),
                    "Invalid source optional-skill row: " + quest_id + "/" + sid)
            require(sid in source_rows and
                    isinstance(source_rows[sid], list) and
                    len(source_rows[sid]) == 3 and
                    source_rows[sid][:2] == route[:2] and
                    source_rows[sid][2] in ("yes", "no", "unknown"),
                    "Optional skill no longer matches frozen source row: " + quest_id)
            require(sid not in quest.direct_skill_requirements and
                    sid not in quest.direct_skill_boostability,
                    "Bypassable skill became universally mandatory: " + quest_id + "/" + sid)
            level, boost, source_detail = by_skill[sid]
            require((level, boost) == tuple(route[:2]) and
                    isinstance(source_detail, str) and bool(source_detail),
                    "Typed bypass does not match frozen source: " + quest_id)
            require(blocked.has("NONMANDATORY_SKILL_ROUTE_UNMEASURED") and
                    blocked.has("EXPLICIT_UNMEASURED_CONDITION"),
                    "Alternative lost its independent blockers: " + quest_id)
            alternatives.append(UnmeasuredSkillAlternative(
                quest_id=quest_id, skill=sid, listed_level=level,
                listed_boostability=boost,
                listed_start_flag=source_rows[sid][2],
                source_bypass_marker=route[2],
                condition_kind=CONDITION_KIND,
                source_condition_detail=source_detail))
        broad = blocked.has("ALTERNATIVE_OR_COMPOUND_ROUTE_REVIEW")
        require(not alternatives or broad,
                "Typed alternative lacks its broad review warning: " + quest_id)
        notes = []
        for kind, field in (("UNMODELLED_ACCESS", "unmodelled_access"),
                            ("ACCESS_SCOPE_CAUTION", "access_scope_cautions")):
            raw_notes = metadata.get(field, [])
            require(isinstance(raw_notes, list),
                    "Unrecognised access metadata shape: " + quest_id)
            for detail in raw_notes:
                require(isinstance(detail, str) and bool(detail),
                        "Empty or invalid source access warning: " + quest_id)
                notes.append(UnmeasuredAccessNote(kind, detail))
        notes.sort(key=lambda row: (row.kind, row.original_text))
        records.append(QuestConditionalRouteRecord(
            quest_id=quest_id, status=NOT_AUTHORISED,
            alternatives=tuple(alternatives), access_notes=tuple(notes),
            has_broad_route_review_flag=broad, original_blocker_record=blocked))

    records.sort(key=lambda r: r.quest_id)
    report = ConditionalRouteReport(tuple(records))
    total_alternatives = sum(len(r.alternatives) for r in records)
    identified = {r.quest_id for r in records if r.alternatives}
    with_broad = sum(r.has_broad_route_review_flag for r in records)
    unmodelled = sum(any(n.kind == "UNMODELLED_ACCESS" for n in r.access_notes)
                      for r in records)
    access_count = sum(n.kind == "UNMODELLED_ACCESS"
                       for r in records for n in r.access_notes)
    access_scope_count = sum(n.kind == "ACCESS_SCOPE_CAUTION"
                             for r in records for n in r.access_notes)
    require(len(records) == 61 and identified == ALTERNATIVE_QUEST_IDS and
            total_alternatives == 5 and with_broad == 10 and
            unmodelled == 43 and access_count == 79 and access_scope_count == 13,
            "Frozen conditional/access inventory changed")
    require(all(r.status == NOT_AUTHORISED and
                r.original_blocker_record.has(NOT_AUTHORISED) and
                not r.activation_authorised and
                not r.automatic_eligibility_authorised and
                not r.player_evidence_verified and
                all(not a.is_compulsory_direct_skill and
                    a.player_evidence_status == UNMEASURED and
                    not a.activation_authorised and
                    not a.automatic_eligibility_authorised for a in r.alternatives) and
                all(n.player_evidence_status == UNMEASURED and
                    not n.activation_authorised and
                    not n.automatic_eligibility_authorised for n in r.access_notes)
                for r in records),
            "Conditional-report record grants or implies eligibility")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read-only source skill routes and unmeasured access, never eligibility")
    parser.add_argument("--quest", metavar="QUEST_ID", help="Inspect one preview-only quest")
    parser.add_argument("--json", action="store_true", help="Write immutable report as JSON")
    args = parser.parse_args()
    result = build_phase7_conditional_route_report()
    selected = (result.for_quest(args.quest),) if args.quest else result.records
    if args.json:
        print(json.dumps({
            "scope": result.scope, "preview_count": len(result.records),
            "player_evidence_verified": False,
            "activation_authorised": False,
            "automatic_eligibility_authorised": False,
            "records": [
                {"quest_id": r.quest_id, "status": r.status,
                 "has_broad_route_review_flag": r.has_broad_route_review_flag,
                 "alternatives": [
                     {"skill": a.skill, "listed_level": a.listed_level,
                      "listed_boostability": a.listed_boostability,
                      "listed_start_flag": a.listed_start_flag,
                      "source_bypass_marker": a.source_bypass_marker,
                      "condition_kind": a.condition_kind,
                      "source_condition_detail": a.source_condition_detail,
                      "player_evidence_status": a.player_evidence_status,
                      "is_compulsory_direct_skill": False}
                     for a in r.alternatives],
                 "access_notes": [
                     {"kind": note.kind, "original_text": note.original_text,
                      "player_evidence_status": note.player_evidence_status}
                     for note in r.access_notes],
                 "original_blocker_codes": [b.code for b in r.original_blocker_record.blockers],
                 "activation_authorised": False,
                 "automatic_eligibility_authorised": False,
                 "player_evidence_verified": False}
                for r in selected],
        }, sort_keys=True, indent=2, ensure_ascii=False))
        return
    print("STEP 280.526 - FAIL-CLOSED OPTIONAL SKILL AND ACCESS EVIDENCE REPORT")
    print("Preview-only quests: 61; live catalogue unchanged: 151")
    print("Documented nonmandatory skill routes: 5 across 5 quests")
    print("Broad conditional/access review flags: 10 quests; only 5 have typed skill alternatives")
    print("Unmodelled access: 79 notes across 43 quests; source access cautions: 13 notes")
    if args.quest:
        r = selected[0]
        print(f"  {r.quest_id}: status={r.status} | broad_review={r.has_broad_route_review_flag}")
        for a in r.alternatives:
            print(f"    source-listed {a.listed_level} {a.skill}: "
                  f"boost={a.listed_boostability}; start={a.listed_start_flag}; "
                  f"NOT UNIVERSALLY MANDATORY; {UNMEASURED}")
            print("    original source marker:", a.source_bypass_marker)
        for note in r.access_notes:
            print("    unmeasured", note.kind, "|", note.original_text)
    else:
        for r in selected:
            if r.alternatives:
                for a in r.alternatives:
                    print(f"  {r.quest_id}: {a.listed_level} {a.skill} "
                          f"(boost={a.listed_boostability}, "
                          f"start={a.listed_start_flag}) "
                          "NOT UNIVERSALLY MANDATORY; NOT MEASURED")
    print("No source route evaluated against player evidence; no quest eligibility or activation")
    print("STEP 280.526: PASS - REPORT ONLY")


if __name__ == "__main__":
    main()
