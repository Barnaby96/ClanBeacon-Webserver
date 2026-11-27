"""Phase 7 cross-evidence review matrix (Step 280.529).

NON-OPERATIONAL. Source-frozen review evidence is not player evidence, quest
activation authorisation, or an eligibility calculation. Import only in
read-only administration/audit tooling; never in the live resolver.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path

from scripts.osrs_phase7_eligibility_blockers import (
    NOT_AUTHORISED, build_phase7_blocker_report,
)
from scripts.osrs_phase7_quest_point_evidence import build_phase7_quest_point_evidence_report
from scripts.osrs_phase7_start_progress_evidence import build_phase7_start_progress_report
from scripts.osrs_phase7_conditional_routes_evidence import build_phase7_conditional_route_report
from scripts.osrs_phase7_source_integrity_evidence import build_phase7_source_integrity_report
from scripts.osrs_phase7_boostability_evidence import build_phase7_boostability_report
from utils.osrs_phase5_quest_resolver import get_phase5_curated_quest_requirements

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PINS = {
    "scripts/osrs_phase7_eligibility_blockers.py": "a2b4901e495cdcb8d67b5d9ae6aef3956637bbce975055f10e5ae14d186efb6c",
    "scripts/osrs_phase7_quest_point_evidence.py": "27469ded650ca0406e325b6858604b558e58b8ee89783827fb002e6832bd6129",
    "scripts/osrs_phase7_start_progress_evidence.py": "bffbff2fc62b2950463148f05c326b9745718cae19fa6b2ef52f2eabdf910c0a",
    "scripts/osrs_phase7_conditional_routes_evidence.py": "a9f4ffce2646a0c0993fcd0450a7bf1206e38b44167fca0f3dae063a4d99cefa",
    "scripts/osrs_phase7_source_integrity_evidence.py": "56a76fb7dfd499304a7abe296fc2b2867e7d0f34855322676258a7589e875f1e",
    "scripts/osrs_phase7_boostability_evidence.py": "99fa63169bec38599fea5172d4ad1999aae16524146c64f1226d32506dc57a9a",
    "utils/osrs_phase5_quest_resolver.py": "f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c",
}
LIVE_REVIEW_ONLY = "EXISTING_LIVE_REVIEW_NOT_ELIGIBILITY_AUTHORITY"
PREVIEW_ONLY = "PREVIEW_ONLY_NOT_AUTHORISED"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError("Step 280.529 refused: " + message)


@dataclass(frozen=True, slots=True)
class ReviewReadinessRecord:
    quest_id: str
    location: str
    status: str
    original_blocker_codes: tuple[str, ...]
    unresolved_finding_codes: tuple[str, ...]
    source_skill_count: int
    unknown_boostability_skills: tuple[str, ...]
    unknown_skill_start_flags: tuple[str, ...]
    unknown_prerequisite_start_flags: tuple[str, ...]
    required_quest_points_unverified: int | None
    optional_skill_routes_unverified: tuple[str, ...]
    unmeasured_access_count: int
    parsed_preview_only_prerequisites: tuple[str, ...]
    parser_omission_codes: tuple[str, ...]
    started_or_inherited_finding_codes: tuple[str, ...]
    source_dispute_codes: tuple[str, ...]
    multi_stage_skill_pairs: tuple[str, ...]
    live_boostability_metadata_missing: bool
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class ReviewReadinessMatrix:
    records: tuple[ReviewReadinessRecord, ...]
    live_catalogue_size: int = 151
    preview_catalogue_size: int = 212
    approval_count: int = 74
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False

    def for_quest(self, quest_id: str) -> ReviewReadinessRecord:
        for record in self.records:
            if record.quest_id == quest_id:
                return record
        raise KeyError("Quest is not in the 74-review evidence matrix: " + str(quest_id))

    def counts(self) -> dict[str, int]:
        preview = tuple(x for x in self.records if x.location == "PREVIEW_ONLY")
        return {
            "reviews": len(self.records),
            "live_review_only": sum(r.location == "EXISTING_LIVE" for r in self.records),
            "preview_only": len(preview),
            "live_metadata_gaps": sum(r.live_boostability_metadata_missing for r in self.records),
            "source_boostability_conflict_quests": sum(any(c != "PRAYER_START_FLAG_SOURCE_DISCREPANCY" for c in r.source_dispute_codes) for r in self.records),
            "source_prayer_start_flag_discrepancy_quests": sum("PRAYER_START_FLAG_SOURCE_DISCREPANCY" in r.source_dispute_codes for r in self.records),
            "multi_stage_quests": sum(bool(r.multi_stage_skill_pairs) for r in self.records),
            "unknown_boostability_quests": sum(bool(r.unknown_boostability_skills) for r in preview),
            "unknown_skill_start_quests": sum(bool(r.unknown_skill_start_flags) for r in preview),
            "unknown_prerequisite_start_quests": sum(bool(r.unknown_prerequisite_start_flags) for r in preview),
            "quest_points_unverified": sum(r.required_quest_points_unverified is not None for r in preview),
            "optional_route_quests": sum(bool(r.optional_skill_routes_unverified) for r in preview),
            "access_or_scope_note_quests": sum(r.unmeasured_access_count > 0 for r in preview),
            "parser_omission_quests": sum(bool(r.parser_omission_codes) for r in preview),
            "started_inherited_finding_quests": sum(bool(r.started_or_inherited_finding_codes) for r in preview),
            "preview_dependency_quests": sum(bool(r.parsed_preview_only_prerequisites) for r in preview),
            "records_authorised_for_new_eligibility": sum(r.activation_authorised or r.automatic_eligibility_authorised for r in self.records),
        }


def _index(records, expected: set[str], label: str) -> dict[str, object]:
    result = {row.quest_id: row for row in records}
    require(len(result) == len(records) and set(result) == expected,
            "Cross-report quest mismatch: " + label)
    return result


def build_phase7_review_readiness_matrix() -> ReviewReadinessMatrix:
    """Build a source-verified, 74-review *not-authorised* evidence matrix.

    There is deliberately no player input and no `eligible` method/field.
    This is not a ranking of quests ready to activate.
    """
    for relative, expected in SOURCE_PINS.items():
        path = ROOT / relative
        require(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected,
                "Upstream SHA-256 mismatch: " + relative)

    blockers = build_phase7_blocker_report()
    points = build_phase7_quest_point_evidence_report()  # no supplied player count
    progress = build_phase7_start_progress_report()
    routes = build_phase7_conditional_route_report()
    source = build_phase7_source_integrity_report()
    boosts = build_phase7_boostability_report()
    for name, report in (("blockers", blockers), ("points", points), ("progress", progress),
                         ("routes", routes), ("source", source), ("boosts", boosts)):
        require(report.activation_authorised is False and
                report.automatic_eligibility_authorised is False,
                "Upstream report grants authorisation: " + name)

    live = tuple(get_phase5_curated_quest_requirements())
    live_ids = {q.quest_id for q in live}
    require(len(live) == len(live_ids) == 151, "Live catalogue changed")
    preview_ids = {r.quest_id for r in blockers.records}
    require(len(blockers.records) == len(preview_ids) == 61 and
            not preview_ids & live_ids and blockers.live_catalogue_size == 151,
            "Preview/live boundary changed")
    boost_map = _index(boosts.records, {r.quest_id for r in boosts.records}, "boosts")
    require(len(boosts.records) == 74, "Expected 74 approved review records")
    require(set(boost_map) >= preview_ids and len(set(boost_map) & live_ids) == 13,
            "Approved 74 review membership changed")
    prereq_map = _index(progress.records, preview_ids, "progress")
    routes_map = _index(routes.records, preview_ids, "routes")
    source_map = _index(source.records, preview_ids, "source")
    blocker_map = _index(blockers.records, preview_ids, "blockers")
    point_map = {p.quest_id: p for p in points.comparisons}
    require(len(point_map) == len(points.comparisons) == 6 and set(point_map) <= preview_ids and
            all(p.supplied_unverified_points is None and not p.player_evidence_verified for p in points.comparisons),
            "Quest Points report unexpectedly contains player observations")

    records = []
    for quest_id in sorted(boost_map):
        boost = boost_map[quest_id]
        is_preview = quest_id in preview_ids
        scope = "PREVIEW_ONLY" if is_preview else "EXISTING_LIVE"
        status = PREVIEW_ONLY if is_preview else LIVE_REVIEW_ONLY
        require(boost.activation_authorised is False and
                boost.automatic_eligibility_authorised is False and
                boost.player_evidence_verified is False,
                "Boostability evidence grants eligibility or contains player data: " + quest_id)
        original_codes: tuple[str, ...] = ()
        unresolved_codes: tuple[str, ...] = ()
        unknown_boosts: tuple[str, ...] = ()
        unknown_skills: tuple[str, ...] = ()
        unknown_prereqs: tuple[str, ...] = ()
        quest_points: int | None = None
        alternatives: tuple[str, ...] = ()
        access_count = 0
        preview_links: tuple[str, ...] = ()
        parser_codes: tuple[str, ...] = ()
        milestone_codes: tuple[str, ...] = ()
        if is_preview:
            block = blocker_map[quest_id]
            start = prereq_map[quest_id]
            route = routes_map[quest_id]
            integrity = source_map[quest_id]
            require(block.status == start.status == route.status == integrity.status == PREVIEW_ONLY,
                    "Preview status disagreement: " + quest_id)
            require(all(not getattr(rec, "activation_authorised") and
                        not getattr(rec, "automatic_eligibility_authorised")
                        for rec in (block, start, route, integrity)),
                    "Source report grants eligibility: " + quest_id)
            require(block.has(NOT_AUTHORISED) and
                    route.original_blocker_record == integrity.original_blockers ==
                    start.original_blocker_record == block,
                    "Upstream blocker record mismatch: " + quest_id)
            original_codes = tuple(sorted({x.code for x in block.blockers}))
            unresolved_codes = tuple(sorted({x.detail for x in block.blockers
                                             if x.code == "HISTORICAL_UNRESOLVED_FINDING"}))
            unknown_boosts = tuple(sorted({s.skill for s in boost.source_rows
                                            if s.source_boostable == "unknown"}))
            # Optional rows may appear in historical skill evidence and should not be
            # converted into compulsory level checks.
            unknown_skills = tuple(sorted({f.source_key for f in start.flags
                                           if f.kind == "required_to_start" and f.is_unknown}))
            unknown_prereqs = tuple(sorted({f.source_key for f in start.flags
                                            if f.kind == "prerequisite_start_flags" and f.is_unknown}))
            qprec = point_map.get(quest_id)
            quest_points = qprec.required_points if qprec else None
            alternatives = tuple(sorted({f"{r.skill}:{r.listed_level}"
                                          for r in route.alternatives}))
            access_count = len(route.access_notes)
            preview_links = tuple(integrity.preview_only_parsed_prerequisites)
            parser_codes = tuple(sorted(x.code for x in integrity.parser_omissions))
            milestone_codes = tuple(sorted(x.code for x in integrity.inherited_or_started_milestones))
        disputes = tuple(sorted(x.code for x in boost.source_conflicts))
        if boost.start_flag_discrepancies:
            disputes += tuple(sorted(x.code for x in boost.start_flag_discrepancies))
        stages = tuple(sorted({x.skill for x in boost.conditional_stage_checks}))
        records.append(ReviewReadinessRecord(
            quest_id=quest_id, location=scope, status=status,
            original_blocker_codes=original_codes,
            unresolved_finding_codes=unresolved_codes,
            source_skill_count=len(boost.source_rows),
            unknown_boostability_skills=unknown_boosts,
            unknown_skill_start_flags=unknown_skills,
            unknown_prerequisite_start_flags=unknown_prereqs,
            required_quest_points_unverified=quest_points,
            optional_skill_routes_unverified=alternatives,
            unmeasured_access_count=access_count,
            parsed_preview_only_prerequisites=preview_links,
            parser_omission_codes=parser_codes,
            started_or_inherited_finding_codes=milestone_codes,
            source_dispute_codes=tuple(sorted(disputes)),
            multi_stage_skill_pairs=stages,
            live_boostability_metadata_missing=boost.live_boostability_metadata_missing,
        ))
    result = ReviewReadinessMatrix(tuple(records))
    require(len(result.records) == 74 and sum(r.location == "PREVIEW_ONLY" for r in result.records) == 61 and
            sum(r.location == "EXISTING_LIVE" for r in result.records) == 13 and
            not any(r.player_evidence_verified or r.activation_authorised or
                    r.automatic_eligibility_authorised for r in result.records),
            "Cross-report fail-closed invariant violated")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Source-only, non-operational review readiness matrix")
    parser.add_argument("--quest", type=str)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    matrix = build_phase7_review_readiness_matrix()
    record = matrix.for_quest(args.quest) if args.quest else None
    if args.json:
        result = {
            "status": "REPORT_ONLY_NO_ELIGIBILITY_AUTHORITY",
            "summary": matrix.counts(),
            "records": [asdict(record)] if record else [asdict(r) for r in matrix.records],
        }
        print(json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2))
        return
    print("STEP 280.529 - INTEGRATED FAIL-CLOSED REVIEW READINESS MATRIX")
    print("Source-only; reviewed: 74; existing live reviewed: 13; preview-only: 61")
    for category, count in matrix.counts().items():
        print(f"  {category}: {count}")
    if record:
        print("\nQUEST SOURCE REPORT:", record.quest_id)
        for key, value in asdict(record).items():
            print(f"  {key}: {value}")
    print("STEP 280.529: PASS - REVIEW EVIDENCE ONLY")
    print("No verified player data, activation, eligibility, DB, Git or deployment")


if __name__ == "__main__":
    main()
