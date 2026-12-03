"""Step 280.525: fail-closed quest-start and partial-progression evidence report.

An immutable, non-operational view of already-approved *source metadata*.
Recorded start flags are not observations of any player's progress or proof
that a requirement has been met. The historical review findings are never
converted into guessed milestones. No imports by live resolver are authorised.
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

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_FILE = ROOT / "scripts/osrs_phase7_eligibility_blockers.py"
REGISTRY_SHA256 = "a2b4901e495cdcb8d67b5d9ae6aef3956637bbce975055f10e5ae14d186efb6c"
QUEST_POINTS_FILE = ROOT / "scripts/osrs_phase7_quest_point_evidence.py"
QUEST_POINTS_SHA256 = "27469ded650ca0406e325b6858604b558e58b8ee89783827fb002e6832bd6129"
REPORT_SCOPE = "PREVIEW_ONLY_START_AND_PROGRESS_METADATA_NOT_PLAYER_EVIDENCE"
NO_PLAYER_PROGRESSION_EVIDENCE = "NOT_OBSERVED_OR_VERIFIED"
START_FIELDS = (
    "required_to_start", "prerequisite_start_flags", "quest_point_start_flags",
)
HISTORICAL_PROGRESS_FINDINGS = {
    "STARTED_QUEST_MILESTONES_NOT_MODELLED",
    "STARTED_QUEST_MILESTONE_NOT_MODELLED",
    "TRANSITIVE_STARTED_DESERT_TREASURE_MILESTONE",
    "PARTIAL_QUEST_PROGRESSION_NOT_MODELLED",
    "STARTED_QUEST_PROGRESSION_NOT_MODELLED",
    "STARTED_LEGENDS_QUEST_ACCESS_NOT_MODELLED",
    "TRANSITIVE_STARTED_QUEST_MILESTONE",
}
EXPLICIT_PROGRESS_PREFIX = "PARTIAL_QUEST_PROGRESSION: "


def require(value: bool, message: str) -> None:
    if not value:
        raise ValueError("Phase 7 start/progression report refused: " + message)


@dataclass(frozen=True, slots=True)
class StartFlag:
    kind: str
    source_key: str
    original_token: str
    is_unknown: bool
    evidence_status: str = NO_PLAYER_PROGRESSION_EVIDENCE
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class UnmeasuredProgress:
    source_kind: str
    exact_source_text: str
    evidence_status: str = NO_PLAYER_PROGRESSION_EVIDENCE
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class QuestStartProgressRecord:
    quest_id: str
    status: str
    flags: tuple[StartFlag, ...]
    progress: tuple[UnmeasuredProgress, ...]
    original_blocker_record: QuestBlockerRecord
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    player_progress_verified: bool = False


@dataclass(frozen=True, slots=True)
class StartProgressReport:
    records: tuple[QuestStartProgressRecord, ...]
    scope: str = REPORT_SCOPE
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    player_progress_verified: bool = False

    def for_quest(self, quest_id: str) -> QuestStartProgressRecord:
        if not isinstance(quest_id, str) or not quest_id:
            raise KeyError("A preview quest ID is required")
        for row in self.records:
            if row.quest_id == quest_id:
                return row
        raise KeyError("Quest is not in the preview-only start/progression registry: " + quest_id)

    def quest_count(self, kind: str, *, unknown_only: bool = False) -> int:
        return sum(any(f.kind == kind and (not unknown_only or f.is_unknown)
                       for f in row.flags) for row in self.records)


def build_phase7_start_progress_report() -> StartProgressReport:
    """Report recorded *requirements*, never a player start/complete state."""
    for path, expected in ((REGISTRY_FILE, REGISTRY_SHA256),
                           (QUEST_POINTS_FILE, QUEST_POINTS_SHA256)):
        require(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected,
                "Protected predecessor fingerprint changed: " + path.name)
    registry = build_phase7_blocker_report()  # verifies frozen source/preview chain
    require(len(registry.records) == 61 and registry.activation_authorised is False
            and registry.automatic_eligibility_authorised is False,
            "Preview-only registry scope or authority changed")
    rows = []
    for blocked in registry.records:
        require(blocked.status == NOT_AUTHORISED and
                blocked.has(NOT_AUTHORISED) and
                not blocked.activation_authorised and
                not blocked.automatic_eligibility_authorised,
                "A staged quest is not blocked: " + blocked.quest_id)
        metadata = {m.field: m.original_json for m in blocked.metadata}
        require(len(metadata) == len(blocked.metadata),
                "Duplicate source metadata field: " + blocked.quest_id)
        flags = []
        for kind in START_FIELDS:
            if kind not in metadata:
                continue
            original = json.loads(metadata[kind])
            if kind == "quest_point_start_flags":
                # A single source token; not the Quest Points threshold or player QP.
                require(original is None or isinstance(original, str),
                        "Unexpected Quest Points start flag: " + blocked.quest_id)
                items = () if original is None else (("quest_points", original),)
            else:
                require(isinstance(original, dict),
                        "Unexpected start-time mapping: " + blocked.quest_id)
                items = tuple(sorted(original.items()))
            for key, token in items:
                require(isinstance(key, str) and bool(key) and
                        isinstance(token, str) and token.lower() in ("yes", "no", "unknown"),
                        "Unexpected frozen start-time token: " + blocked.quest_id)
                flags.append(StartFlag(kind, key, token, token.lower() == "unknown"))
                if token.lower() == "unknown":
                    blocker_kind = {
                        "required_to_start": "UNKNOWN_SKILL_START_TIME",
                        "prerequisite_start_flags": "UNKNOWN_PREREQUISITE_START_TIME",
                        "quest_point_start_flags": "QUEST_POINT_START_TIME_UNVERIFIED",
                    }[kind]
                    require(blocked.has(blocker_kind),
                            "Unknown start flag missing blocker: " + blocked.quest_id)
        progress = []
        for b in blocked.blockers:
            if (b.code == "HISTORICAL_UNRESOLVED_FINDING" and
                    b.detail in HISTORICAL_PROGRESS_FINDINGS):
                progress.append(UnmeasuredProgress("HISTORICAL_FINDING_CODE_ONLY",
                                                  b.detail))
            if (b.code == "EXPLICIT_UNMEASURED_CONDITION" and
                    b.detail.startswith(EXPLICIT_PROGRESS_PREFIX)):
                progress.append(UnmeasuredProgress("TYPED_PARTIAL_PROGRESSION_UNMEASURED",
                                                  b.detail))
        progress.sort(key=lambda p: (p.source_kind, p.exact_source_text))
        flags.sort(key=lambda f: (f.kind, f.source_key, f.original_token))
        rows.append(QuestStartProgressRecord(
            blocked.quest_id, NOT_AUTHORISED, tuple(flags), tuple(progress), blocked))
    rows.sort(key=lambda r: r.quest_id)
    result = StartProgressReport(tuple(rows))
    require(len(result.records) == 61 and
            all(r.status == NOT_AUTHORISED and not r.activation_authorised and
                not r.automatic_eligibility_authorised and not r.player_progress_verified
                for r in result.records),
            "Progress view granted authorisation")
    expected = {
        "required_to_start": (43, 17),
        "prerequisite_start_flags": (35, 33),
        "quest_point_start_flags": (11, 9),
    }
    for kind, (any_flags, unknown_flags) in expected.items():
        require(result.quest_count(kind) == any_flags and
                result.quest_count(kind, unknown_only=True) == unknown_flags,
                "Frozen start-time inventory changed: " + kind)
    require(sum(any(p.source_kind == "HISTORICAL_FINDING_CODE_ONLY" for p in r.progress)
                for r in result.records) == 7 and
            sum(any(p.source_kind == "TYPED_PARTIAL_PROGRESSION_UNMEASURED" for p in r.progress)
                for r in result.records) == 2 and
            sum(p.source_kind == "TYPED_PARTIAL_PROGRESSION_UNMEASURED"
                for r in result.records for p in r.progress) == 3,
            "Frozen started/partial-progress evidence inventory changed")
    require(result.for_quest("wanted").flags and
            any(f.original_token == "UNKNOWN" for f in result.for_quest("wanted").flags)
            and any(f.original_token == "NO" for f in result.for_quest(
                "miniquest_barbarian_training").flags),
            "Frozen source-token case was normalised")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Frozen quest-start and milestone requirements; NOT player eligibility")
    parser.add_argument("--quest", metavar="QUEST_ID", help="Inspect one preview-only quest")
    parser.add_argument("--json", action="store_true", help="Print structured report only")
    args = parser.parse_args()
    result = build_phase7_start_progress_report()
    selected = (result.for_quest(args.quest),) if args.quest else result.records
    if args.json:
        print(json.dumps({
            "scope": result.scope, "preview_count": len(result.records),
            "activation_authorised": False, "automatic_eligibility_authorised": False,
            "player_progress_verified": False,
            "records": [
                {"quest_id": r.quest_id, "status": r.status,
                 "activation_authorised": False, "automatic_eligibility_authorised": False,
                 "player_progress_verified": False,
                 "flags": [{"kind": f.kind, "source_key": f.source_key,
                            "original_token": f.original_token,
                            "is_unknown": f.is_unknown,
                            "evidence_status": f.evidence_status} for f in r.flags],
                 "progress": [{"source_kind": p.source_kind,
                               "exact_source_text": p.exact_source_text,
                               "evidence_status": p.evidence_status} for p in r.progress],
                 "original_blocker_codes": [b.code for b in r.original_blocker_record.blockers]}
                for r in selected],
        }, indent=2, sort_keys=True, ensure_ascii=False))
        return
    print("STEP 280.525 - FAIL-CLOSED QUEST-START AND PROGRESSION METADATA REPORT")
    print("Preview-only quests: 61; live catalogue unchanged: 151")
    print("Source flag tokens retained verbatim; no player start/completion evidence")
    if args.quest:
        for r in selected:
            print(f"  {r.quest_id}: status={r.status}")
            for f in r.flags:
                print(f"    {f.kind} / {f.source_key} = {f.original_token!r} | "
                      f"{f.evidence_status}")
            for p in r.progress:
                print(f"    {p.source_kind}: {p.exact_source_text} | {p.evidence_status}")
    else:
        for kind in START_FIELDS:
            print(f"  {kind}: recorded quests {result.quest_count(kind)}; "
                  f"unknown flags in {result.quest_count(kind, unknown_only=True)} quests")
        print("  historical started/partial-progress findings: 7 quests")
        print("  explicit typed unmeasured progression: 3 conditions across 2 quests")
        print("  uppercase UNKNOWN and NO tokens: ORIGINAL CASE PRESERVED")
    print("Player evidence verified: NO; source yes/no flags are NOT player observations")
    print("STEP 280.525: PASS - REPORT ONLY")
    print("No eligibility, activations, project writes, DB, Git or deployment")


if __name__ == "__main__":
    main()
