"""Phase 7 blocked-preview reporting (STEP 280.523).

STRICTLY READ-ONLY, IN-MEMORY and NON-OPERATIONAL. Never import this module
into the live resolver or use its data to grant quest/player eligibility.
The latest eighth-frontier builder enforces the SHA-256 chain through the
historical evidence and all previous preview modules. This view *adds* no
requirements or source claims, and explicitly rejects drift and missing data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from scripts.osrs_phase7_staging_frontier08 import build_phase7_eighth_frontier_preview
from utils.osrs_phase5_quest_resolver import get_phase5_curated_quest_requirements

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "scripts/osrs_phase7_staging_frontier08.py": "23480734061cbd379629306eda197a810ef197d2b0e8078cf1fff3ccaf5c7c5b",
    "scripts/osrs_phase7_staging_frontier07.py": "14d0f3b545ba9c63024283872467b759167f69cd29ef9985e082a3c8d7903e81",
    "data/osrs_phase7_missing_source_evidence_280521.json": "ed7787da522de423c6a4916d3ba2298fc1a572ec8a83212ec6183315af0686d8",
    "data/osrs_requirement_reviews_v1.json": "bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb",
    "utils/osrs_phase5_quest_resolver.py": "f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c",
}
LAYER_SIZES = (15, 3, 4, 5, 12, 11, 10, 1)
METADATA_FIELDS = (
    "required_to_start", "prerequisite_start_flags",
    "quest_point_requirements", "quest_point_start_flags",
    "access_scope_cautions", "unmodelled_access",
    "unresolved_findings", "source_exceptions",
    "boostability_source_conflicts", "nonmandatory_skill_routes",
    "source_skill_rows", "skill_source_exceptions",
    "prerequisite_source_exceptions",
)
NOT_AUTHORISED = "PREVIEW_ONLY_NOT_AUTHORISED"


def refuse(message: str) -> None:
    raise ValueError("Phase 7 blocker view refused: " + message)


def require(ok: bool, message: str) -> None:
    if not ok:
        refuse(message)


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False)


@dataclass(frozen=True, slots=True)
class Blocker:
    code: str
    detail: str
    origin: str


@dataclass(frozen=True, slots=True)
class MetadataObservation:
    field: str
    original_json: str


@dataclass(frozen=True, slots=True)
class QuestBlockerRecord:
    quest_id: str
    display_name: str
    status: str
    blockers: tuple[Blocker, ...]
    metadata: tuple[MetadataObservation, ...]
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False

    def has(self, code: str) -> bool:
        return any(b.code == code for b in self.blockers)


@dataclass(frozen=True, slots=True)
class Phase7BlockerReport:
    records: tuple[QuestBlockerRecord, ...]
    live_catalogue_size: int = 151
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False

    def for_quest(self, quest_id: str) -> QuestBlockerRecord:
        if not isinstance(quest_id, str) or not quest_id:
            raise KeyError("A staged quest ID is required")
        for record in self.records:
            if record.quest_id == quest_id:
                return record
        raise KeyError("Quest is not in the preview-only blocker registry: " + quest_id)

    def count(self, code: str) -> int:
        return sum(record.has(code) for record in self.records)


def build_phase7_blocker_report() -> Phase7BlockerReport:
    """Return frozen, independently reviewed reasons for *denying inference*.

    This is NOT an access checker or a source of player eligibility. It has
    no player data and explicitly refuses to report any staged quest as ready.
    """
    for filename, sha in PINS.items():
        path = ROOT / filename
        require(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == sha,
                "Protected source fingerprint mismatch: " + filename)

    last = build_phase7_eighth_frontier_preview()
    nodes = []
    node = last
    while True:
        nodes.append(node)
        require(node.activation_authorised is False and
                node.automatic_eligibility_authorised is False,
                "A staging layer claims activation or eligibility authority")
        prev = getattr(node, "previous_frontier", None)
        if prev is None:
            prev = getattr(node, "first_frontier", None)
        if prev is None:
            break
        node = prev
    nodes.reverse()
    require(len(nodes) == 8 and
            tuple(len(getattr(n, "added_quest_ids", getattr(n, "staged_quest_ids", ())))
                  for n in nodes) == LAYER_SIZES,
            "Eighth-frontier chain structure changed")
    catalogue = tuple(last.preview_catalogue)
    active = tuple(get_phase5_curated_quest_requirements())
    live_ids = {q.quest_id for q in active}
    staged = tuple(catalogue[151:])
    staged_ids = {q.quest_id for q in staged}
    require(len(active) == len(live_ids) == 151 and
            len(catalogue) == len({q.quest_id for q in catalogue}) == 212 and
            len(staged) == len(staged_ids) == 61 and
            not live_ids.intersection(staged_ids) and
            tuple(q.quest_id for q in active) ==
            tuple(q.quest_id for q in nodes[0].original_catalogue) and
            tuple(catalogue[:151]) == tuple(nodes[0].corrected_catalogue),
            "Live/preview catalogue boundary changed")
    for index, n in enumerate(nodes):
        require(tuple(n.preview_catalogue) ==
                catalogue[:151 + sum(LAYER_SIZES[:index+1])],
                "Preview prefix changed in frontier " + str(index+1))

    rows = json.loads((ROOT / "data/osrs_requirement_reviews_v1.json")
                      .read_text(encoding="utf-8-sig"))["reviews"]
    reviews = {r["quest_id"]: r for r in rows}
    require(len(rows) == len(reviews) == 212 and staged_ids <= reviews.keys(),
            "Historical review inventory changed")
    metadata = {name: {} for name in METADATA_FIELDS}
    for n in nodes:
        for name in METADATA_FIELDS:
            entries = getattr(n, name, {})
            require(isinstance(entries, dict), "Unexpected preview metadata: " + name)
            for quest_id, value in entries.items():
                require(quest_id in staged_ids and quest_id not in metadata[name],
                        "Duplicate/out-of-scope metadata: " + name + " / " + quest_id)
                metadata[name][quest_id] = value

    records = []
    for q in staged:
        quest_id = q.quest_id
        review = reviews[quest_id]
        require(review["review_status"] == "PENDING" and
                review["activation_status"] == "NOT_ACTIVATED",
                "Historical review status changed: " + quest_id)
        blockers = [Blocker(NOT_AUTHORISED,
                            "Preview-only definition; no activation or player evidence",
                            "PHASE7_AUTHORITY_BOUNDARY")]
        def add(code: str, detail: str, origin: str) -> None:
            require(bool(detail), "Empty blocker: " + quest_id + "/" + code)
            blockers.append(Blocker(code, detail, origin))
        unresolved = tuple(sorted({f["code"] for f in review["review_findings"]
                                   if f.get("status") != "RESOLVED"}))
        for code in unresolved:
            add("HISTORICAL_UNRESOLVED_FINDING", code, "FROZEN_HISTORICAL_REVIEW")
        recorded = metadata["unresolved_findings"].get(quest_id)
        if recorded is not None:
            require(tuple(sorted(recorded)) == unresolved,
                    "Preview findings diverge from frozen review: " + quest_id)

        for skill, boost in sorted(q.direct_skill_boostability.items()):
            require(boost in ("yes", "no", "unknown"),
                    "Unexpected boostability value: " + quest_id)
            if boost == "unknown":
                add("UNKNOWN_BOOSTABILITY", skill + ": unknown", "STAGED_SKILL_METADATA")
        starts = metadata["required_to_start"].get(quest_id, {})
        for skill, value in sorted(starts.items()):
            require(value in ("yes", "no", "unknown"),
                    "Invalid skill-start metadata: " + quest_id)
            if value == "unknown":
                add("UNKNOWN_SKILL_START_TIME", skill + ": unknown", "STAGED_SKILL_METADATA")
        prereq_starts = metadata["prerequisite_start_flags"].get(quest_id, {})
        for prereq, value in sorted(prereq_starts.items()):
            require(isinstance(value, str) and value.lower() in ("yes", "no", "unknown"),
                    "Invalid prerequisite-start metadata: " + quest_id)
            if value.lower() == "unknown":
                add("UNKNOWN_PREREQUISITE_START_TIME", prereq + ": " + value,
                    "STAGED_PREREQUISITE_METADATA")
                if value != "unknown":
                    add("SOURCE_CASE_VARIANT_UNKNOWN_FLAG",
                        prereq + ": original " + value,
                        "STAGED_PREREQUISITE_METADATA")

        points = metadata["quest_point_requirements"].get(quest_id, ())
        require(isinstance(points, (tuple, list)) and
                all(type(p) is int and p > 0 for p in points),
                "Quest Points requirement changed: " + quest_id)
        for amount in points:
            add("QUEST_POINTS_UNMEASURED", str(amount) + " Quest Points",
                "STAGED_QUEST_POINTS_METADATA")
        for dep in sorted(set(q.prerequisite_quest_ids) & staged_ids):
            add("PREVIEW_ONLY_PREREQUISITE", dep, "STAGED_PREREQUISITE_GRAPH")
        for scope in metadata["access_scope_cautions"].get(quest_id, ()):
            add("ACCESS_SCOPE_UNMEASURED", str(scope), "STAGED_ACCESS_METADATA")
        for scope in metadata["unmodelled_access"].get(quest_id, ()):
            add("ACCESS_UNMEASURED", str(scope), "STAGED_ACCESS_METADATA")
        if quest_id in metadata["nonmandatory_skill_routes"]:
            add("ALTERNATIVE_OR_COMPOUND_ROUTE_REVIEW",
                "Alternative/conditional or related complex access remains unmeasured",
                "STAGED_ALTERNATIVE_ROUTE_METADATA")
        for skill, route in sorted(metadata["nonmandatory_skill_routes"]
                                   .get(quest_id, {}).items()):
            add("NONMANDATORY_SKILL_ROUTE_UNMEASURED",
                skill + " " + canonical(route), "STAGED_ALTERNATIVE_ROUTE_METADATA")
        for condition in q.non_skill_conditions:
            require(condition.quest_id == quest_id and
                    condition.evidence_status == "NOT_INDEPENDENTLY_MEASURED" and
                    condition.planning_policy == "ASSUMED_FOR_PLANNING_ONLY",
                    "Unmeasured condition falsely verified: " + quest_id)
            add("EXPLICIT_UNMEASURED_CONDITION",
                condition.condition_kind + ": " + condition.detail,
                "FROZEN_QUEST_CONDITION")
        if quest_id == "a_porcine_of_interest":
            require(last.frozen_requirements_status == "FIELD_ABSENT" and
                    last.source_verified_for_preview_only is True and
                    last.missing_field_exception_is_historical_resolution is False and
                    "MISSING_FIELD_VERIFICATION_NOT_APPROVED" in unresolved,
                    "Missing requirements field silently resolved")
            add("MISSING_FROZEN_REQUIREMENTS_FIELD",
                "FIELD_ABSENT; independent published facts apply to preview only",
                "FROZEN_AND_SUPPLEMENTAL_SOURCE_EVIDENCE")

        for field in ("source_exceptions", "boostability_source_conflicts",
                      "skill_source_exceptions", "prerequisite_source_exceptions"):
            value = metadata[field].get(quest_id)
            if value is not None:
                add("UNRESOLVED_SOURCE_METADATA",
                    field + ": " + canonical(value), "STAGED_SOURCE_METADATA")
        for field in ("quest_point_start_flags",):
            value = metadata[field].get(quest_id)
            if value is not None:
                add("QUEST_POINT_START_TIME_UNVERIFIED",
                    canonical(value), "STAGED_QUEST_POINTS_METADATA")

        observations = tuple(MetadataObservation(name, canonical(metadata[name][quest_id]))
                             for name in METADATA_FIELDS if quest_id in metadata[name])
        blockers.sort(key=lambda item: (item.code, item.detail, item.origin))
        records.append(QuestBlockerRecord(
            quest_id=quest_id, display_name=q.display_name,
            status=NOT_AUTHORISED, blockers=tuple(blockers), metadata=observations,
        ))

    records.sort(key=lambda r: r.quest_id)
    report = Phase7BlockerReport(records=tuple(records))
    require(len(report.records) == 61 and
            all(record.has(NOT_AUTHORISED) and
                record.activation_authorised is False and
                record.automatic_eligibility_authorised is False
                for record in report.records),
            "Blocked/immutable report scope changed")
    # Match the independent read-only 280.522 audit, not an activation criterion.
    expected = {
        "UNKNOWN_BOOSTABILITY": 6, "UNKNOWN_SKILL_START_TIME": 17,
        "UNKNOWN_PREREQUISITE_START_TIME": 33,
        "SOURCE_CASE_VARIANT_UNKNOWN_FLAG": 2,
        "QUEST_POINTS_UNMEASURED": 6, "ACCESS_UNMEASURED": 43,
        "PREVIEW_ONLY_PREREQUISITE": 27,
        "ALTERNATIVE_OR_COMPOUND_ROUTE_REVIEW": 10,
        "NONMANDATORY_SKILL_ROUTE_UNMEASURED": 5,
        "MISSING_FROZEN_REQUIREMENTS_FIELD": 1,
    }
    for category, count in expected.items():
        require(report.count(category) == count,
                "280.522 blocker count changed: " + category)
    require(report.count("HISTORICAL_UNRESOLVED_FINDING") == 45,
            "Frozen historical review finding count changed")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only Phase 7 eligibility blocker reporting")
    parser.add_argument("--quest", metavar="QUEST_ID", help="Inspect one preview-only quest")
    parser.add_argument("--json", action="store_true", help="Print JSON to stdout only")
    args = parser.parse_args()
    report = build_phase7_blocker_report()
    selected = (report.for_quest(args.quest),) if args.quest else report.records
    if args.json:
        data = {
            "live_catalogue_size": report.live_catalogue_size,
            "preview_quest_count": len(report.records),
            "activation_authorised": False,
            "automatic_eligibility_authorised": False,
            "records": [
                {"quest_id": r.quest_id, "display_name": r.display_name,
                 "status": r.status, "activation_authorised": False,
                 "automatic_eligibility_authorised": False,
                 "blockers": [{"code": b.code, "detail": b.detail,
                               "origin": b.origin} for b in r.blockers],
                 "metadata": [{"field": m.field, "original_json": m.original_json}
                              for m in r.metadata]}
                for r in selected],
        }
        print(json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False))
        return
    print("STEP 280.523 - IMMUTABLE FAIL-CLOSED ELIGIBILITY BLOCKER VIEW")
    print("151 live unchanged / 61 preview-only / 212 structural definitions")
    print("Independent review approvals: 74/74; activation authorisation: NONE")
    if args.quest:
        quest = selected[0]
        print("\n", quest.display_name, "[", quest.quest_id, "]")
        for b in quest.blockers:
            print(" -", b.code, "|", b.detail, "|", b.origin)
        for m in quest.metadata:
            print(" * frozen metadata:", m.field, "=", m.original_json)
    else:
        counts = Counter({category: report.count(category) for category in (
            "HISTORICAL_UNRESOLVED_FINDING", "UNKNOWN_BOOSTABILITY",
            "UNKNOWN_SKILL_START_TIME", "UNKNOWN_PREREQUISITE_START_TIME",
            "SOURCE_CASE_VARIANT_UNKNOWN_FLAG",
            "QUEST_POINTS_UNMEASURED", "ACCESS_UNMEASURED",
            "PREVIEW_ONLY_PREREQUISITE", "ALTERNATIVE_OR_COMPOUND_ROUTE_REVIEW",
            "NONMANDATORY_SKILL_ROUTE_UNMEASURED",
            "EXPLICIT_UNMEASURED_CONDITION", "MISSING_FROZEN_REQUIREMENTS_FIELD",
        )})
        print("\nNON-EXCLUSIVE QUEST COUNTS")
        for category, count in counts.items():
            print(" ", category, count)
        print("\nEach of 61 quests remains PREVIEW_ONLY_NOT_AUTHORISED.")
        print("Inspect one quest with --quest QUEST_ID or request all records with --json.")
    print("\nSTEP 280.523: PASS - REPORT ONLY")
    print("No activation, player eligibility, project writes, DB, Git or deployment")


if __name__ == "__main__":
    main()
