"""Phase 7 second-frontier quest preview, deliberately separate from live use.

Adds only three independently reviewed quests to the original 166-entry
read-only staging preview. Historical approvals remain review-only, and
unresolved prerequisite activation findings remain visible. Not for player
eligibility decisions or activation.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from scripts.osrs_phase7_staging_preview import build_phase7_staging_preview
from utils.osrs_quest_requirements import (
    QuestRequirement,
    resolve_quest_skill_requirements,
)

ROOT = Path(__file__).resolve().parents[1]

PINS = {
    "scripts/osrs_phase7_staging_preview.py":
        "183473f4912a7b852793940fe93ab45c2026a4203398fe13edde8ae769cab8af",
    "utils/osrs_phase5_quest_resolver.py":
        "f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c",
    "data/osrs_phase6_review_approval_batch12_v1.json":
        "f3c87ce584d4619e6e799782a154329264780b13115a27b39e4e2b88c94942e1",
    "data/osrs_requirement_proposals_v1.json":
        "b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416",
    "data/osrs_requirement_reviews_v1.json":
        "bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb",
}

CANDIDATES = (
    "song_of_the_elves",
    "the_fremennik_exiles",
    "temple_of_the_eye",
)

EXPECTED_FINDINGS = {
    "song_of_the_elves": "APPROVED_PREREQUISITE_NOT_ACTIVATED",
    "the_fremennik_exiles": "APPROVED_PREREQUISITE_NOT_ACTIVATED",
    "temple_of_the_eye": "UNCURATED_DIRECT_PREREQUISITE_NOT_ACTIVATED",
}


def require(condition, detail):
    if not condition:
        raise ValueError("Phase 7 second frontier refused: " + detail)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


@dataclass(frozen=True)
class Phase7SecondFrontierPreview:
    """Non-operational preview; must never authorize live eligibility."""

    first_frontier: object
    preview_catalogue: tuple[QuestRequirement, ...]
    added_quest_ids: tuple[str, ...]
    required_to_start: dict[str, dict[str, str]]
    quest_point_requirements: dict[str, tuple[int, ...]]
    unresolved_findings: dict[str, tuple[str, ...]]
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


def build_phase7_second_frontier_preview() -> Phase7SecondFrontierPreview:
    """Construct exactly 151 live + 15 original + 3 new shadow definitions."""
    for name, expected in PINS.items():
        require(digest((ROOT / name).read_bytes()) == expected,
                "Protected source changed: " + name)

    # The first-frontier builder verifies its own 24 protected sources and
    # immutable review approvals; never bypass or duplicate that validation.
    first = build_phase7_staging_preview()
    require(first.activation_authorised is False
            and first.automatic_eligibility_authorised is False,
            "Original staging permission changed")
    existing = tuple(first.preview_catalogue)
    corrected = tuple(first.corrected_catalogue)
    require(len(existing) == 166 and len(corrected) == 151
            and existing[:151] == corrected
            and len({q.quest_id for q in existing}) == 166
            and len(first.staged_quest_ids) == 15,
            "Original preview has changed")

    proposals_doc = read_json("data/osrs_requirement_proposals_v1.json")
    reviews_doc = read_json("data/osrs_requirement_reviews_v1.json")
    proposals = {r["quest_id"]: r for r in proposals_doc["proposals"]}
    reviews = {r["quest_id"]: r for r in reviews_doc["reviews"]}
    require(len(proposals) == len(proposals_doc["proposals"]) == 214,
            "Proposal inventory has changed")
    require(len(reviews) == len(reviews_doc["reviews"]) == 212,
            "Historical review inventory has changed")

    # The original staging builder already fingerprints all twelve batches.
    approved = set()
    for number in range(1, 13):
        record = read_json(
            f"data/osrs_phase6_review_approval_batch{number:02d}_v1.json"
        )
        require(record.get("activation_authorised") is False
                and record.get("activation_status") == "NOT_ACTIVATED"
                and record.get("approval_status") == "APPROVED",
                "Historical approval scope changed")
        for qid in record["approved_quest_ids"]:
            require(qid not in approved, "Duplicate approved review: " + qid)
            approved.add(qid)
    require(len(approved) == 74, "Expected 74 approved reviews")

    existing_ids = {q.quest_id for q in existing}
    remaining = approved - existing_ids
    require(len(remaining) == 46, "Expected 46 reviewed but unstaged quests")
    frontier = {
        qid for qid in remaining
        if set(reviews[qid].get("proposed_direct_prerequisite_quest_ids") or [])
        .issubset(existing_ids)
    }
    require(len(frontier) == 25 and len(remaining - frontier) == 21,
            "Second dependency frontier changed")
    require(len(CANDIDATES) == len(set(CANDIDATES)) == 3
            and set(CANDIDATES).issubset(frontier)
            and set(CANDIDATES) == set(EXPECTED_FINDINGS),
            "Candidate identities or dependencies changed")

    added = []
    start_flags = {}
    points = {}
    findings = {}
    for qid in CANDIDATES:
        proposal = proposals[qid]
        review = reviews[qid]
        require(
            proposal.get("requirements_status") == "FIELD_PRESENT"
            and proposal.get("wiki_revision") == review.get("wiki_revision")
            and proposal.get("record_type") in ("QUEST", "MINIQUEST")
            and isinstance(proposal.get("wiki_page_title"), str)
            and bool(proposal["wiki_page_title"])
            and review.get("review_status") == "PENDING"
            and review.get("activation_status") == "NOT_ACTIVATED"
            and bool(review.get("reviewer_evidence_refs"))
            and any(row.get("code") == "INDEPENDENT_SOURCE_VERIFICATION"
                    and row.get("status") == "RESOLVED"
                    for row in review["review_findings"]),
            "Candidate review evidence changed: " + qid,
        )
        unresolved = sorted({
            row["code"] for row in review["review_findings"]
            if row.get("status") != "RESOLVED"
        })
        require(unresolved == [EXPECTED_FINDINGS[qid]],
                "Unresolved findings exceed preview-only scope: " + qid)

        observations = proposal.get("observations")
        require(isinstance(observations, dict),
                "Missing source observations: " + qid)
        skills_doc = observations.get("skills")
        prereq_doc = observations.get("prerequisites")
        require(isinstance(skills_doc, dict)
                and isinstance(prereq_doc, dict),
                "Missing direct requirement sections: " + qid)
        skills = skills_doc.get("skills")
        prerequisites = prereq_doc.get("direct_candidates")
        require(isinstance(skills, list)
                and isinstance(prerequisites, list),
                "Missing frozen requirements: " + qid)
        require(
            not any(skills_doc.get(key) for key in (
                "review_items", "conditional_skill_lines",
            ))
            and not any(prereq_doc.get(key) for key in (
                "other_nested_review", "direct_review",
                "mixed_completion_review", "top_level_completion_review",
            )),
            "Unsupported source exception: " + qid,
        )
        require(
            all(type(row) is dict
                and type(row.get("level")) is int
                and row.get("boostable") in ("yes", "no")
                and row.get("required_to_start") in ("yes", "no")
                and row.get("condition_kind") == "NONE_DETECTED"
                and row.get("needs_condition_review") is False
                for row in skills),
            "Unknown or conditional skill metadata: " + qid,
        )
        skill_ids = [row["skill"] for row in skills]
        dependency_ids = [row["target_quest_id"] for row in prerequisites]
        require(len(skill_ids) == len(set(skill_ids))
                and len(dependency_ids) == len(set(dependency_ids)),
                "Duplicate direct requirements: " + qid)
        levels = {row["skill"]: row["level"] for row in skills}
        boosts = {row["skill"]: row["boostable"] for row in skills}
        require(
            levels == review.get("proposed_direct_skill_requirements")
            and set(dependency_ids) == set(
                review.get("proposed_direct_prerequisite_quest_ids") or []
            )
            and set(dependency_ids).issubset(existing_ids),
            "Frozen requirements or preview dependencies changed: " + qid,
        )
        qp = skills_doc.get("quest_points") or []
        require(isinstance(qp, list)
                and all(isinstance(row, dict)
                        and type(row.get("level")) is int for row in qp),
                "Invalid separate Quest Points evidence: " + qid)

        start_flags[qid] = {
            row["skill"]: row["required_to_start"] for row in skills
        }
        points[qid] = tuple(row["level"] for row in qp)
        findings[qid] = tuple(unresolved)
        added.append(QuestRequirement(
            quest_id=qid,
            display_name=proposal["wiki_page_title"],
            direct_skill_requirements=levels,
            direct_skill_boostability=boosts,
            prerequisite_quest_ids=tuple(dependency_ids),
        ))

    second = existing + tuple(added)
    require(len(second) == len({entry.quest_id for entry in second}) == 169
            and second[:166] == existing
            and second[:151] == corrected
            and tuple(entry.quest_id for entry in second[166:]) == CANDIDATES,
            "Second preview identity or original catalogue changed")
    for entry in added:
        resolved = resolve_quest_skill_requirements(
            (entry.quest_id,), second,
        )
        require(entry.quest_id in resolved.quest_ids
                and set(entry.prerequisite_quest_ids).issubset(
                    resolved.quest_ids)
                and all(
                    resolved.effective_skill_requirements.get(skill, 0)
                    >= level
                    and resolved.skill_boostability_thresholds.get(
                        skill, {}
                    ).get(entry.direct_skill_boostability[skill], 0) >= level
                    for skill, level in entry.direct_skill_requirements.items()
                ),
                "Second preview lost requirements: " + entry.quest_id)

    return Phase7SecondFrontierPreview(
        first_frontier=first,
        preview_catalogue=second,
        added_quest_ids=CANDIDATES,
        required_to_start=start_flags,
        quest_point_requirements=points,
        unresolved_findings=findings,
        activation_authorised=False,
        automatic_eligibility_authorised=False,
    )
