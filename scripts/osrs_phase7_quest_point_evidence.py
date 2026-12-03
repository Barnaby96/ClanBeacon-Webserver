"""Step 280.524: offline Quest Points evidence-comparison *report*, NEVER eligibility.

No player identifiers, player data access, persistence, live-resolver import,
activation, or automatic eligibility inference. A caller-supplied integer is
unverified and used only to illustrate a numerical comparison; it cannot
verify that the player holds any points or can start/finish a quest.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from scripts.osrs_phase7_eligibility_blockers import (
    build_phase7_blocker_report,
    NOT_AUTHORISED,
    QuestBlockerRecord,
)

ROOT = Path(__file__).resolve().parents[1]
BLOCKER_MODULE = ROOT / "scripts/osrs_phase7_eligibility_blockers.py"
BLOCKER_MODULE_SHA = "a2b4901e495cdcb8d67b5d9ae6aef3956637bbce975055f10e5ae14d186efb6c"
COMPARISON_SCOPE = "UNVERIFIED_NUMERICAL_COMPARISON_ONLY"
NO_OBSERVATION = "NO_QUEST_POINTS_OBSERVATION"
BELOW = "SUPPLIED_COUNT_BELOW_THRESHOLD_NOT_ELIGIBILITY"
AT_OR_ABOVE = "SUPPLIED_COUNT_AT_OR_ABOVE_THRESHOLD_NOT_ELIGIBILITY"

# Independent cross-check against Step 280.522's frozen six-threshold audit.
EXPECTED_THRESHOLDS = {
    "enlightened_journey": 20,
    "recipe_for_disaster_defeating_the_culinaromancer": 175,
    "recipe_for_disaster_freeing_sir_amik_varze": 107,
    "swan_song": 100,
    "wanted": 32,
    "while_guthix_sleeps": 180,
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError("Phase 7 Quest Points evidence refused: " + message)


@dataclass(frozen=True, slots=True)
class QuestPointComparison:
    quest_id: str
    required_points: int
    supplied_unverified_points: int | None
    comparison_status: str
    source_quest_point_start_flag: str | None
    blocker_record: QuestBlockerRecord
    scope: str = COMPARISON_SCOPE
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    player_evidence_verified: bool = False


@dataclass(frozen=True, slots=True)
class QuestPointEvidenceReport:
    comparisons: tuple[QuestPointComparison, ...]
    supplied_unverified_points: int | None
    scope: str = COMPARISON_SCOPE
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    player_evidence_verified: bool = False

    def for_quest(self, quest_id: str) -> QuestPointComparison:
        for row in self.comparisons:
            if row.quest_id == quest_id:
                return row
        raise KeyError("Not one of the six reviewed Quest Points requirements: " + str(quest_id))


def build_phase7_quest_point_evidence_report(
    supplied_unverified_points: int | None = None,
) -> QuestPointEvidenceReport:
    """Compare six frozen Quest Points thresholds with an OPTIONAL unverified count.

    This is never eligibility, never evidence verification, and never a quest
    start-time decision. For every input, all original blockers are retained.
    """
    require(supplied_unverified_points is None or (
        type(supplied_unverified_points) is int and supplied_unverified_points >= 0
    ), "Points must be a non-negative integer or None; booleans are not valid")
    require(BLOCKER_MODULE.is_file() and
            hashlib.sha256(BLOCKER_MODULE.read_bytes()).hexdigest() == BLOCKER_MODULE_SHA,
            "Consolidated blocker registry fingerprint changed")
    registry = build_phase7_blocker_report()
    require(registry.activation_authorised is False and
            registry.automatic_eligibility_authorised is False and
            len(registry.records) == 61,
            "Blocker registry authorisation or scope changed")
    rows = []
    found = {}
    for record in registry.records:
        qp = tuple(m for m in record.metadata if m.field == "quest_point_requirements")
        blockers = tuple(b.detail for b in record.blockers if b.code == "QUEST_POINTS_UNMEASURED")
        if not qp:
            require(not blockers, "Unmatched Quest Points blocker: " + record.quest_id)
            continue
        require(len(qp) == 1, "Unexpected duplicate Quest Points metadata: " + record.quest_id)
        parsed = json.loads(qp[0].original_json)
        require(isinstance(parsed, list) and len(parsed) in (0, 1),
                "Unexpected Quest Points metadata shape: " + record.quest_id)
        if not parsed:
            require(not blockers, "Quest Points blocker without a threshold: " + record.quest_id)
            continue
        require(type(parsed[0]) is int and parsed[0] > 0,
                "Missing, compound or invalid Quest Points threshold: " + record.quest_id)
        threshold = parsed[0]
        require(blockers == (f"{threshold} Quest Points",),
                "Source metadata and blocker threshold diverge: " + record.quest_id)
        found[record.quest_id] = threshold
        starts = tuple(m for m in record.metadata if m.field == "quest_point_start_flags")
        require(len(starts) <= 1, "Duplicate Quest Points start flags: " + record.quest_id)
        start_token = json.loads(starts[0].original_json) if starts else None
        require(start_token is None or start_token in ("yes", "no", "unknown", "UNKNOWN"),
                "Quest Points start timing token unrecognised: " + record.quest_id)
        if start_token is not None:
            require(record.has("QUEST_POINT_START_TIME_UNVERIFIED"),
                    "Quest Points start timing blocker lost: " + record.quest_id)
        status = (NO_OBSERVATION if supplied_unverified_points is None else
                  BELOW if supplied_unverified_points < threshold else AT_OR_ABOVE)
        require(record.status == NOT_AUTHORISED and
                record.has(NOT_AUTHORISED) and
                not record.activation_authorised and
                not record.automatic_eligibility_authorised,
                "A preview quest is not fail-closed: " + record.quest_id)
        rows.append(QuestPointComparison(
            quest_id=record.quest_id,
            required_points=threshold,
            supplied_unverified_points=supplied_unverified_points,
            comparison_status=status,
            source_quest_point_start_flag=start_token,
            blocker_record=record,
        ))
    require(found == EXPECTED_THRESHOLDS and len(rows) == 6,
            "Six frozen Quest Points requirements changed")
    rows.sort(key=lambda row: row.quest_id)
    result = QuestPointEvidenceReport(tuple(rows), supplied_unverified_points)
    require(all(row.activation_authorised is False and
                row.automatic_eligibility_authorised is False and
                row.player_evidence_verified is False and
                row.blocker_record.has(NOT_AUTHORISED) for row in result.comparisons),
            "Unexpected authorisation in comparison")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read-only comparison of frozen Quest Points requirements; NEVER eligibility")
    parser.add_argument("--unverified-points", type=int,
                        help="OPTIONAL unverified numerical count, not player evidence")
    parser.add_argument("--quest", metavar="QUEST_ID", help="Show one Quest Points requirement")
    parser.add_argument("--json", action="store_true", help="Write machine-readable stdout only")
    args = parser.parse_args()
    report = build_phase7_quest_point_evidence_report(args.unverified_points)
    rows = (report.for_quest(args.quest),) if args.quest else report.comparisons
    if args.json:
        print(json.dumps({
            "scope": report.scope,
            "activation_authorised": False,
            "automatic_eligibility_authorised": False,
            "player_evidence_verified": False,
            "supplied_unverified_points": report.supplied_unverified_points,
            "comparisons": [
                {"quest_id": r.quest_id, "required_points": r.required_points,
                 "supplied_unverified_points": r.supplied_unverified_points,
                 "comparison_status": r.comparison_status,
                 "source_quest_point_start_flag": r.source_quest_point_start_flag,
                 "original_blocker_codes": [b.code for b in r.blocker_record.blockers],
                 "activation_authorised": False,
                 "automatic_eligibility_authorised": False,
                 "player_evidence_verified": False} for r in rows
            ],
        }, sort_keys=True, indent=2))
    else:
        print("STEP 280.524 - FAIL-CLOSED QUEST POINTS OBSERVATION REPORT")
        print("Six frozen thresholds; no player evidence read or verified")
        for row in rows:
            print(f"  {row.quest_id}: threshold {row.required_points} | "
                  f"{row.comparison_status} | quest-point start flag: "
                  f"{row.source_quest_point_start_flag!r}")
        print("All original quest blockers retained; no quest activation or eligibility")
        print("STEP 280.524: PASS - REPORT ONLY")


if __name__ == "__main__":
    main()
