"""Step 280.528: frozen boostability, live metadata gaps and multi-stage skills.

This is a strictly offline, non-operational, immutable evidence VIEW. It does
not correct a source conflict, update the live catalogue, or authorise a quest
activation. In particular a single boostability flag cannot replace the two
Agility and two Thieving checks in Darkness of Hallowvale.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from scripts.osrs_phase7_staging_frontier08 import build_phase7_eighth_frontier_preview
from scripts.osrs_phase7_eligibility_blockers import build_phase7_blocker_report
from scripts.osrs_phase7_source_integrity_evidence import build_phase7_source_integrity_report

ROOT = Path(__file__).resolve().parents[1]
PREDECESSOR_PINS = {'scripts/osrs_phase7_eligibility_blockers.py': 'a2b4901e495cdcb8d67b5d9ae6aef3956637bbce975055f10e5ae14d186efb6c', 'scripts/osrs_phase7_source_integrity_evidence.py': '56a76fb7dfd499304a7abe296fc2b2867e7d0f34855322676258a7589e875f1e', 'scripts/osrs_phase7_staging_frontier08.py': '23480734061cbd379629306eda197a810ef197d2b0e8078cf1fff3ccaf5c7c5b', 'data/osrs_requirement_proposals_v1.json': 'b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416', 'data/osrs_requirement_reviews_v1.json': 'bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb', 'utils/osrs_phase5_quest_resolver.py': 'f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c'}
SCOPE = "FROZEN_BOOSTABILITY_AND_MULTI_STAGE_EVIDENCE_REPORT_ONLY"
NOT_VERIFIED = "NOT_OBSERVED_OR_VERIFIED"
NOT_AUTHORISED = "NOT_AUTHORISED_FOR_PLAYER_ELIGIBILITY"
BOOST_DISPUTE_CODES = frozenset({
    "CONFLICTING_WIKI_BOOSTABILITY_GUIDANCE",
    "CROSS_PAGE_BOOSTABILITY_DISCREPANCY",
    "CROSS_PAGE_MAGIC_BOOSTABILITY_DIFFERENCE",
    "PARENT_PAGE_BOOSTABILITY_CONFLICT",
})
START_DISPUTE_CODES = frozenset({"PRAYER_START_FLAG_SOURCE_DISCREPANCY"})
LIVE_METADATA_GAP_IDS = frozenset({
    "a_taste_of_hope", "darkness_of_hallowvale", "dragon_slayer_ii",
    "in_aid_of_the_myreque", "sins_of_the_father",
})
DISPUTE_IDS = frozenset({
    "a_taste_of_hope", "darkness_of_hallowvale", "in_aid_of_the_myreque",
    "recipe_for_disaster_another_cooks_quest",
})


def require(value: bool, message: str) -> None:
    if not value:
        raise ValueError("Phase 7 boostability/compound evidence refused: " + message)


@dataclass(frozen=True, slots=True)
class SourceSkillRow:
    skill: str
    level: int
    source_boostable: str
    source_required_to_start: str
    exact_source_text: str
    source_line: int
    live_catalogue_boostable: str | None
    player_observation: str = NOT_VERIFIED
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class SourceDispute:
    code: str
    exact_frozen_detail: str
    source_line: int | None
    frozen_status: str
    independently_resolved_for_eligibility: bool = False


@dataclass(frozen=True, slots=True)
class StageSpecificRequirement:
    skill: str
    start_level: int
    start_boostability: str
    later_level: int
    later_boostability: str
    exact_footnote_source: str
    source_line: int
    both_checkpoints_required_to_be_modelled: bool = True
    player_evidence_verified: bool = False
    activation_authorised: bool = False


@dataclass(frozen=True, slots=True)
class BoostabilityQuestRecord:
    quest_id: str
    scope: str
    source_rows: tuple[SourceSkillRow, ...]
    source_conflicts: tuple[SourceDispute, ...]
    start_flag_discrepancies: tuple[SourceDispute, ...]
    conditional_stage_checks: tuple[StageSpecificRequirement, ...]
    live_boostability_metadata_missing: bool
    status: str = NOT_AUTHORISED
    player_evidence_verified: bool = False
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


@dataclass(frozen=True, slots=True)
class BoostabilityReport:
    records: tuple[BoostabilityQuestRecord, ...]
    scope: str = SCOPE
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False
    player_evidence_verified: bool = False

    def for_quest(self, quest_id: str) -> BoostabilityQuestRecord:
        for record in self.records:
            if record.quest_id == quest_id:
                return record
        raise KeyError("Quest not in independently approved review inventory: " + str(quest_id))


def build_phase7_boostability_report() -> BoostabilityReport:
    for filename, expected in PREDECESSOR_PINS.items():
        path = ROOT / filename
        require(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == expected,
                "Protected predecessor fingerprint changed: " + filename)
    preview = build_phase7_eighth_frontier_preview()
    blocked = build_phase7_blocker_report()
    integrity = build_phase7_source_integrity_report()
    require(len(preview.preview_catalogue) == 212 and
            len(blocked.records) == len(integrity.records) == 61 and
            not blocked.activation_authorised and
            not integrity.activation_authorised and
            not preview.activation_authorised,
            "Existing preview/report authority boundary changed")
    catalogue = {q.quest_id: q for q in preview.preview_catalogue}
    active = {q.quest_id for q in preview.preview_catalogue[:151]}
    staged = {q.quest_id for q in preview.preview_catalogue[151:]}
    require(len(catalogue) == 212 and len(active) == 151 and len(staged) == 61 and
            active.isdisjoint(staged) and
            {r.quest_id for r in blocked.records} == staged,
            "Live/staging identity boundary changed")
    rdoc = json.loads((ROOT / "data/osrs_requirement_reviews_v1.json").read_text(encoding="utf-8-sig"))
    pdoc = json.loads((ROOT / "data/osrs_requirement_proposals_v1.json").read_text(encoding="utf-8-sig"))
    reviews = {r["quest_id"]: r for r in rdoc["reviews"]}
    proposals = {r["quest_id"]: r for r in pdoc["proposals"]}
    require(len(reviews) == 212 and len(proposals) == 214, "Frozen source inventories changed")
    approvals = set()
    for number in range(1, 13):
        batch = json.loads((ROOT / f"data/osrs_phase6_review_approval_batch{number:02}_v1.json")
                           .read_text(encoding="utf-8-sig"))
        require(batch["activation_authorised"] is False, "Review batch now claims activation")
        names = set(batch["approved_quest_ids"])
        require(len(names) == len(batch["approved_quest_ids"]) and
                approvals.isdisjoint(names), "Duplicate approval")
        approvals.update(names)
    require(len(approvals) == 74 and approvals <= reviews.keys() and
            len(approvals & active) == 13 and len(approvals & staged) == 61,
            "Approved review inventory/membership changed")
    records = []
    for qid in sorted(approvals):
        review, proposal = reviews[qid], proposals[qid]
        current = catalogue[qid]
        require(review["review_status"] == "PENDING" and
                review["activation_status"] == "NOT_ACTIVATED" and
                proposal["wiki_revision"] == review["wiki_revision"] and
                (qid in staged or current.direct_skill_requirements == review["proposed_direct_skill_requirements"]),
                "Historical review or direct levels changed: " + qid)
        orig = (proposal.get("observations") or {}).get("skills")
        if qid == "a_porcine_of_interest":
            require(orig is None and not current.direct_skill_requirements and
                    proposal["requirements_status"] == "FIELD_ABSENT",
                    "Frozen absent requirement status was changed")
            orig = {"skills": []}  # No inference: supplemental published evidence is staged elsewhere.
        else:
            require(isinstance(orig, dict) and isinstance(orig.get("skills"), list),
                    "Frozen source skill rows missing: " + qid)
        rows = []
        seen = set()
        for row in orig["skills"]:
            sid, value = row["skill"], row["level"]
            require(sid not in seen and type(value) is int and value > 0 and
                    row["boostable"] in ("yes", "no", "unknown") and
                    row["required_to_start"] in ("yes", "no", "unknown") and
                    type(row["line_number"]) is int and row["line_number"] > 0 and
                    row["source_text"], "Frozen skill row invalid: " + qid)
            seen.add(sid)
            rows.append(SourceSkillRow(
                skill=sid, level=value,
                source_boostable=row["boostable"],
                source_required_to_start=row["required_to_start"],
                exact_source_text=row["source_text"],
                source_line=row["line_number"],
                live_catalogue_boostable=current.direct_skill_boostability.get(sid)
                if qid in active else None,
            ))
        missing = qid in LIVE_METADATA_GAP_IDS
        if missing:
            require(qid in active and current.direct_skill_requirements and
                    not current.direct_skill_boostability and
                    set(current.direct_skill_requirements) == seen,
                    "Missing live boostability metadata no longer matches: " + qid)
        elif qid in active:
            require(qid not in LIVE_METADATA_GAP_IDS,
                    "Unexpected authorised live metadata scope")
        def disputes(codes):
            return tuple(SourceDispute(
                code=x["code"], exact_frozen_detail=x["detail"],
                source_line=x.get("source_line"), frozen_status=x["status"])
                for x in review["review_findings"]
                if x["code"] in codes and x["status"] == "UNRESOLVED")
        conflicts = disputes(BOOST_DISPUTE_CODES)
        start = disputes(START_DISPUTE_CODES)
        stages = ()
        if qid == "darkness_of_hallowvale":
            by_skill = {r.skill: r for r in rows}
            ag, th = by_skill["agility"], by_skill["thieving"]
            require(ag.level == 26 and ag.source_boostable == "yes" and
                    ag.source_required_to_start == "yes" and
                    "unboostable requirement of 25 Agility" in ag.exact_source_text and
                    th.level == 22 and th.source_boostable == "no" and
                    th.source_required_to_start == "yes" and
                    "boostable, but unhooking the latch" in th.exact_source_text and
                    "unboostable requirement of 22 Thieving" in th.exact_source_text and
                    {f.code for f in conflicts} == {"CROSS_PAGE_BOOSTABILITY_DISCREPANCY"} and
                    any(f["code"] == "CONDITIONAL_AGILITY_MODEL_LIMITATION" and
                        f["status"] == "UNRESOLVED" for f in review["review_findings"]),
                    "Darkness two-checkpoint evidence changed")
            stages = (
                StageSpecificRequirement("agility", 26, "boostable", 25, "unboostable",
                                         ag.exact_source_text, ag.source_line),
                StageSpecificRequirement("thieving", 22, "boostable", 22, "unboostable",
                                         th.exact_source_text, th.source_line),
            )
        records.append(BoostabilityQuestRecord(
            quest_id=qid,scope="EXISTING_LIVE_REVIEW_ONLY" if qid in active else "STAGED_REVIEW_ONLY",
            source_rows=tuple(rows),source_conflicts=conflicts,
            start_flag_discrepancies=start,conditional_stage_checks=stages,
            live_boostability_metadata_missing=missing,
        ))
    report = BoostabilityReport(tuple(records))
    require(len(report.records) == 74 and
            sum(r.live_boostability_metadata_missing for r in report.records) == 5 and
            {r.quest_id for r in report.records if r.source_conflicts} == DISPUTE_IDS and
            sum(len(r.source_conflicts) for r in report.records) == 4 and
            {r.quest_id for r in report.records if r.start_flag_discrepancies}
              == {"miniquest_hopespears_will"} and
            sum(len(r.conditional_stage_checks) for r in report.records) == 2 and
            all(not r.activation_authorised and not r.automatic_eligibility_authorised
                    and not r.player_evidence_verified and r.status == NOT_AUTHORISED
                    and all(not s.activation_authorised and
                            not s.automatic_eligibility_authorised and
                            s.player_observation == NOT_VERIFIED for s in r.source_rows)
                    for r in report.records),
            "Frozen source discrepancies or eligibility boundaries changed")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Offline boostability and stage-specific evidence, never eligibility")
    parser.add_argument("--quest", metavar="QUEST_ID")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = build_phase7_boostability_report()
    records = (report.for_quest(args.quest),) if args.quest else report.records
    if args.json:
        print(json.dumps({
            "scope": SCOPE, "player_evidence_verified": False,
            "activation_authorised": False, "automatic_eligibility_authorised": False,
            "records": [asdict(r) for r in records],
        }, sort_keys=True, indent=2))
        return
    print("STEP 280.528 - FROZEN BOOSTABILITY AND MULTI-STAGE EVIDENCE REPORT")
    print("Approved review records: 74; live reviewed: 13; preview-only: 61")
    print("Live reviews with missing boostability metadata: 5")
    print("Unresolved cross-page boostability disputes: 4 quests")
    print("Historical Prayer start-flag discrepancy: 1 quest")
    print("Darkness of Hallowvale: 2 separate stage-specific skill pairs NOT MODELLED")
    if args.quest:
        for r in records:
            print(" ", r.quest_id, "scope=", r.scope, "status=", r.status)
            print("   boostability missing in live model:", r.live_boostability_metadata_missing)
            for s in r.source_rows:
                print("  ",s.skill,s.level,"source boost=",s.source_boostable,
                      "source start=",s.source_required_to_start,
                      "live boost=",s.live_catalogue_boostable)
            for f in r.source_conflicts + r.start_flag_discrepancies:
                print("   UNRESOLVED",f.code,"|",f.exact_frozen_detail)
            for s in r.conditional_stage_checks:
                print("   TWO CHECKPOINTS",s.skill,s.start_level,s.start_boostability,
                      "start;",s.later_level,s.later_boostability,"later - UNMEASURED")
    else:
        for r in records:
            if r.live_boostability_metadata_missing:
                print("  live metadata gap:",r.quest_id)
        for r in records:
            if r.source_conflicts:
                print("  frozen boostability conflict:",r.quest_id,
                      ",".join(f.code for f in r.source_conflicts))
    print("Source tokens retained; no conflict selected or multi-stage eligibility inferred")
    print("STEP 280.528: PASS - REPORT ONLY")
    print("No player evidence, activation, automatic eligibility, database, Git or deployment")


if __name__ == "__main__":
    main()
