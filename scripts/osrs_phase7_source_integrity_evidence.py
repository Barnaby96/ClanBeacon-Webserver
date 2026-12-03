"""Step 280.527: exact frozen prerequisite/parser and source-discrepancy evidence.

Non-operational, purely in-memory. A parsed/direct prerequisite is not proof
of full access, and missing parser links are NEVER silently inserted into
prerequisite closures or inherited skill requirements. Original source text,
source-line provenance and evidence URLs stay attached to reported findings.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path

from scripts.osrs_phase7_eligibility_blockers import (
    build_phase7_blocker_report, NOT_AUTHORISED, QuestBlockerRecord,
)
from scripts.osrs_phase7_staging_frontier08 import build_phase7_eighth_frontier_preview
from scripts.osrs_phase7_start_progress_evidence import build_phase7_start_progress_report
from scripts.osrs_phase7_conditional_routes_evidence import build_phase7_conditional_route_report

ROOT = Path(__file__).resolve().parents[1]
PREDECESSOR_PINS = {'scripts/osrs_phase7_eligibility_blockers.py': 'a2b4901e495cdcb8d67b5d9ae6aef3956637bbce975055f10e5ae14d186efb6c', 'scripts/osrs_phase7_start_progress_evidence.py': 'bffbff2fc62b2950463148f05c326b9745718cae19fa6b2ef52f2eabdf910c0a', 'scripts/osrs_phase7_conditional_routes_evidence.py': 'a9f4ffce2646a0c0993fcd0450a7bf1206e38b44167fca0f3dae063a4d99cefa', 'data/osrs_requirement_reviews_v1.json': 'bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb', 'scripts/osrs_phase7_staging_frontier08.py': '23480734061cbd379629306eda197a810ef197d2b0e8078cf1fff3ccaf5c7c5b'}
SCOPE = "FROZEN_PARSER_AND_SOURCE_DISCREPANCIES_REPORT_ONLY"
NOT_VERIFIED = "NOT_OBSERVED_OR_VERIFIED"
# Exact frozen finding codes; a source-not-curated flag is NOT a parser omission.
PARSER_OMISSION_CODES = frozenset({
    "PRIEST_IN_PERIL_LINK_NOT_PARSED_AS_PREREQUISITE",
    "HAUNTED_MINE_ACCESS_PREREQUISITE_NOT_PARSED",
    "CURSE_OF_THE_EMPTY_LORD_LINK_NOT_PARSED",
    "FIGHT_ARENA_LINK_NOT_PARSED",
    "GENERALS_SHADOW_PARSER_OMISSION",
    "UNREVIEWED_MINIQUEST_PARSER_OMISSION",
})
SOURCE_DISCREPANCY_CODES = frozenset({
    "PARENT_PAGE_BOOSTABILITY_CONFLICT",
    "PRAYER_START_FLAG_SOURCE_DISCREPANCY",
})
# Explicitly not used to invent completed-quest prerequisites.
MILESTONE_CODES = frozenset({
    "STARTED_QUEST_PROGRESSION_NOT_MODELLED",
    "STARTED_QUEST_MILESTONE_NOT_MODELLED",
    "STARTED_QUEST_MILESTONES_NOT_MODELLED",
    "PARTIAL_QUEST_PROGRESSION_NOT_MODELLED",
    "TRANSITIVE_STARTED_DESERT_TREASURE_MILESTONE",
    "TRANSITIVE_STARTED_QUEST_MILESTONE",
    "STARTED_LEGENDS_QUEST_ACCESS_NOT_MODELLED",
})


def require(value: bool, message: str) -> None:
    if not value:
        raise ValueError("Phase 7 source-integrity report refused: " + message)


@dataclass(frozen=True, slots=True)
class OriginalFinding:
    quest_id: str
    code: str
    exact_detail: str
    source_line: int | None
    original_status: str
    evidence_refs: tuple[str, ...]
    requires_separate_review: bool = True
    player_evidence_status: str = NOT_VERIFIED
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class QuestSourceIntegrityRecord:
    quest_id: str
    status: str
    parsed_direct_prerequisites: tuple[str, ...]
    preview_only_parsed_prerequisites: tuple[str, ...]
    parser_omissions: tuple[OriginalFinding, ...]
    published_source_discrepancies: tuple[OriginalFinding, ...]
    inherited_or_started_milestones: tuple[OriginalFinding, ...]
    original_blockers: QuestBlockerRecord
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    player_evidence_verified: bool = False
    missing_links_inferred_as_prerequisites: bool = False


@dataclass(frozen=True, slots=True)
class SourceIntegrityReport:
    records: tuple[QuestSourceIntegrityRecord, ...]
    scope: str = SCOPE
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    player_evidence_verified: bool = False
    prerequisite_graph_modified: bool = False

    def for_quest(self, quest_id: str) -> QuestSourceIntegrityRecord:
        if not isinstance(quest_id, str) or not quest_id:
            raise KeyError("A preview quest ID is required")
        for r in self.records:
            if r.quest_id == quest_id:
                return r
        raise KeyError("Quest is not in the guarded preview: " + quest_id)


def build_phase7_source_integrity_report() -> SourceIntegrityReport:
    for filename, expected in PREDECESSOR_PINS.items():
        path = ROOT / filename
        require(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected,
                "Protected predecessor fingerprint changed: " + filename)
    blocker_report = build_phase7_blocker_report()
    start_report = build_phase7_start_progress_report()
    conditional_report = build_phase7_conditional_route_report()
    preview = build_phase7_eighth_frontier_preview()
    require(len(blocker_report.records) == len(start_report.records) ==
            len(conditional_report.records) == 61 and
            len(preview.preview_catalogue) == 212 and
            not blocker_report.activation_authorised and
            not start_report.activation_authorised and
            not conditional_report.activation_authorised and
            not conditional_report.automatic_eligibility_authorised,
            "Predecessor preview-only reporting scope changed")
    reviews_raw = json.loads((ROOT / "data/osrs_requirement_reviews_v1.json").read_text(encoding="utf-8-sig"))["reviews"]
    reviews = {r["quest_id"]: r for r in reviews_raw}
    require(len(reviews_raw) == len(reviews) == 212, "Frozen review record inventory changed")
    catalogue = {q.quest_id: q for q in preview.preview_catalogue}
    staged = {q.quest_id: q for q in preview.preview_catalogue[151:]}
    require(len(catalogue) == 212 and len(staged) == 61 and
            {r.quest_id for r in blocker_report.records} == set(staged) and
            {r.quest_id for r in start_report.records} == set(staged) and
            {r.quest_id for r in conditional_report.records} == set(staged),
            "Disagreement on preview quest IDs")
    records = []
    all_codes = PARSER_OMISSION_CODES | SOURCE_DISCREPANCY_CODES | MILESTONE_CODES
    for blocked in blocker_report.records:
        qid = blocked.quest_id
        original = reviews[qid]
        q = staged[qid]
        require(blocked.status == NOT_AUTHORISED and blocked.has(NOT_AUTHORISED) and
                not blocked.activation_authorised and
                not blocked.automatic_eligibility_authorised and
                original["review_status"] == "PENDING" and
                original["activation_status"] == "NOT_ACTIVATED",
                "Reviewed quest eligibility boundary changed: " + qid)
        direct = tuple(original["proposed_direct_prerequisite_quest_ids"])
        require(len(direct) == len(set(direct)) and
                tuple(q.prerequisite_quest_ids) == direct and
                all(d in catalogue for d in direct),
                "Frozen parsed prerequisite graph differs from preview: " + qid)
        findings = original["review_findings"]
        unfixed = {f["code"] for f in findings if f.get("status") != "RESOLVED"}
        raw_unfixed = {b.detail for b in blocked.blockers if b.code == "HISTORICAL_UNRESOLVED_FINDING"}
        require(unfixed == raw_unfixed, "Historical unresolved findings were reinterpreted: " + qid)
        matches = {code: [] for code in all_codes}
        for f in findings:
            code = f["code"]
            if code not in all_codes or f.get("status") == "RESOLVED":
                continue
            require(f.get("status") == "UNRESOLVED" and
                    isinstance(f.get("detail"), str) and bool(f["detail"]),
                    "Unrecognised frozen finding status: " + qid + "/" + code)
            source_line = f.get("source_line")
            require(source_line is None or (type(source_line) is int and source_line > 0),
                    "Invalid frozen source line: " + qid + "/" + code)
            urls = tuple(f.get("resolution_evidence_refs") or original.get("reviewer_evidence_refs") or ())
            require(all(isinstance(url, str) and url.startswith("https://") for url in urls),
                    "Invalid frozen source URL: " + qid + "/" + code)
            matches[code].append(OriginalFinding(qid, code, f["detail"], source_line,
                                                 f["status"], urls))
        def rows(codes):
            return tuple(sorted((finding for code in codes for finding in matches[code]),
                                key=lambda f: (f.code, f.source_line or 0, f.exact_detail)))
        preview_only = tuple(sorted(d for d in direct if d in staged))
        require(len(preview_only) == len(set(direct) & staged.keys()),
                "Preview-only parsed dependencies changed: " + qid)
        records.append(QuestSourceIntegrityRecord(
            quest_id=qid, status=NOT_AUTHORISED,
            parsed_direct_prerequisites=direct,
            preview_only_parsed_prerequisites=preview_only,
            parser_omissions=rows(PARSER_OMISSION_CODES),
            published_source_discrepancies=rows(SOURCE_DISCREPANCY_CODES),
            inherited_or_started_milestones=rows(MILESTONE_CODES),
            original_blockers=blocked))
    records.sort(key=lambda x: x.quest_id)
    report = SourceIntegrityReport(tuple(records))
    require(sum(len(r.parser_omissions) for r in records) == 6 and
            sum(bool(r.parser_omissions) for r in records) == 5 and
            sum(len(r.published_source_discrepancies) for r in records) == 2 and
            sum(len(r.inherited_or_started_milestones) for r in records) == 7 and
            sum(len(r.preview_only_parsed_prerequisites) for r in records) == 44 and
            sum(bool(r.preview_only_parsed_prerequisites) for r in records) == 27 and
            all(r.status == NOT_AUTHORISED and
                not r.activation_authorised and
                not r.automatic_eligibility_authorised and
                not r.player_evidence_verified and
                not r.missing_links_inferred_as_prerequisites for r in records),
            "Frozen parser/discrepancy counts or safety boundaries changed")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only frozen parser and source-discrepancy evidence")
    parser.add_argument("--quest", metavar="QUEST_ID", help="Inspect a single staged quest")
    parser.add_argument("--json", action="store_true", help="Output structured evidence only")
    args = parser.parse_args()
    report = build_phase7_source_integrity_report()
    records = (report.for_quest(args.quest),) if args.quest else report.records
    if args.json:
        print(json.dumps({
            "scope": SCOPE, "activation_authorised": False,
            "automatic_eligibility_authorised": False,
            "player_evidence_verified": False,
            "prerequisite_graph_modified": False,
            "records": [{
                "quest_id": r.quest_id, "status": r.status,
                "parsed_direct_prerequisites": r.parsed_direct_prerequisites,
                "preview_only_parsed_prerequisites": r.preview_only_parsed_prerequisites,
                "parser_omissions": [asdict(f) for f in r.parser_omissions],
                "published_source_discrepancies": [asdict(f) for f in r.published_source_discrepancies],
                "inherited_or_started_milestones": [asdict(f) for f in r.inherited_or_started_milestones],
                "activation_authorised": False, "automatic_eligibility_authorised": False,
                "missing_links_inferred_as_prerequisites": False,
            } for r in records]}, ensure_ascii=False, sort_keys=True, indent=2))
        return
    print("STEP 280.527 - FROZEN SOURCE/PARSER INTEGRITY REPORT")
    print("Live: 151 unchanged; preview-only: 61; original approvals: 74/74")
    print("Parser omissions: 6 unresolved findings across 5 staged quests")
    print("Published source discrepancies: 2 findings across 2 staged quests")
    print("Unresolved started/inherited milestone findings: 7")
    print("Parsed staged-to-staged prerequisite links: 44 across 27 quests")
    if args.quest:
        for r in records:
            print(" ", r.quest_id, "status=", r.status)
            print("   parsed direct links:", ", ".join(r.parsed_direct_prerequisites) or "(none)")
            for label, findings in (("PARSER_OMISSION", r.parser_omissions),
                                    ("SOURCE_DISCREPANCY", r.published_source_discrepancies),
                                    ("INHERITED_OR_STARTED", r.inherited_or_started_milestones)):
                for f in findings:
                    print("  ", label, f.code, "line", f.source_line, "|", f.exact_detail)
                    for url in f.evidence_refs:
                        print("     frozen review URL:", url)
    else:
        for r in report.records:
            if r.parser_omissions:
                print("  parser omission:", r.quest_id, ", ".join(f.code for f in r.parser_omissions))
    print("STEP 280.527: PASS - REPORT ONLY")
    print("Missing links were NOT added to the graph; no player evidence or eligibility")
    print("No project writes, DB, Git, activation or deployment")


if __name__ == "__main__":
    main()
