"""Phase 7 third-frontier reviewed quest preview (never live eligibility).

Adds four separately verified, review-only quest records to the 169-entry
second-frontier catalogue. Unresolved access, progression and Quest Point
requirements remain explicit and are NOT implemented as eligibility gates.
Never import this module into a live quest resolver, activation gate or player
eligibility path. The underlying source review approvals authorise none of those.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from scripts.osrs_phase7_staging_frontier02 import build_phase7_second_frontier_preview
from utils.osrs_quest_requirements import QuestRequirement, resolve_quest_skill_requirements

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PINS = {
    "scripts/osrs_phase7_staging_frontier02.py": "35de3ad83ff0a2b5d1ba8bbfb0ad8ff5de6c7b55717a09adc48520fbf295f2b1",
    "scripts/osrs_phase7_staging_preview.py": "183473f4912a7b852793940fe93ab45c2026a4203398fe13edde8ae769cab8af",
    "utils/osrs_phase5_quest_resolver.py": "f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c",
    "data/osrs_requirement_proposals_v1.json": "b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416",
    "data/osrs_requirement_reviews_v1.json": "bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb",
    "data/osrs_requirement_review_batches_v1.json": "f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc",
    "data/osrs_phase6_review_approval_batch12_v1.json": "f3c87ce584d4619e6e799782a154329264780b13115a27b39e4e2b88c94942e1",
}

CANDIDATES = (
    "miniquest_barbarian_training",
    "miniquest_his_faithful_servants",
    "miniquest_mage_arena_ii",
    "wanted",
)

# Exact independently reviewed, HISTORICALLY UNRESOLVED finding codes.
# These all block activation or automatic player eligibility decisions.
EXPECTED_UNRESOLVED = {
    "miniquest_barbarian_training": (
        "MULTI_STAGE_TRAINING_REQUIREMENTS_NOT_MODELLED",
    ),
    "miniquest_his_faithful_servants": (
        "PRIEST_IN_PERIL_LINK_NOT_PARSED_AS_PREREQUISITE",
    ),
    "miniquest_mage_arena_ii": (
        "SPELL_CAST_COUNTS_NOT_MODELLED",
        "UNCURATED_DIRECT_PREREQUISITE_NOT_ACTIVATED",
    ),
    "wanted": (
        "QUEST_POINTS_REQUIREMENT_UNMEASURED",
        "UNCURATED_DIRECT_PREREQUISITE",
    ),
}

# Known unmodelled conditions are never silently converted into skills or
# assumed satisfied merely because parsed prerequisite closure succeeds.
UNMODELLED_ACCESS = {
    "miniquest_barbarian_training": ("training stages not modelled",),
    "miniquest_his_faithful_servants": (
        "Priest in Peril prerequisite omitted by source parser",
    ),
    "miniquest_mage_arena_ii": (
        "spell-casting counts not modelled",
        "preview-only Mage Arena I dependency",
        "Wilderness location/access restrictions",
    ),
    "wanted": (
        "32 Quest Points not enforced by skill resolver",
        "preview-only Enter the Abyss dependency",
    ),
}


def require(condition, detail):
    if not condition:
        raise ValueError("Phase 7 third frontier refused: " + detail)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def read_json(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


@dataclass(frozen=True)
class Phase7ThirdFrontierPreview:
    """Non-operational data: never authorises activation or player eligibility."""

    previous_frontier: object
    preview_catalogue: tuple[QuestRequirement, ...]
    added_quest_ids: tuple[str, ...]
    required_to_start: dict[str, dict[str, str]]
    prerequisite_start_flags: dict[str, dict[str, str]]
    quest_point_requirements: dict[str, tuple[int, ...]]
    unresolved_findings: dict[str, tuple[str, ...]]
    unmodelled_access: dict[str, tuple[str, ...]]
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


def build_phase7_third_frontier_preview() -> Phase7ThirdFrontierPreview:
    """Build exactly 151 live + 15 + 3 + 4 opt-in *shadow* definitions."""
    for name, expected in SOURCE_PINS.items():
        require(digest((ROOT / name).read_bytes()) == expected,
                "Protected input changed: " + name)

    prev = build_phase7_second_frontier_preview()
    require(prev.activation_authorised is False and
            prev.automatic_eligibility_authorised is False,
            "Second-frontier permissions changed")
    catalogue = tuple(prev.preview_catalogue)
    require(len(catalogue) == 169 and
            len({q.quest_id for q in catalogue}) == 169 and
            len(prev.first_frontier.corrected_catalogue) == 151 and
            catalogue[:151] == prev.first_frontier.corrected_catalogue and
            catalogue[:166] == prev.first_frontier.preview_catalogue and
            len(prev.added_quest_ids) == 3,
            "Second-frontier catalogue changed")

    proposals_doc = read_json("data/osrs_requirement_proposals_v1.json")
    reviews_doc = read_json("data/osrs_requirement_reviews_v1.json")
    proposals = {r["quest_id"]: r for r in proposals_doc["proposals"]}
    reviews = {r["quest_id"]: r for r in reviews_doc["reviews"]}
    require(len(proposals) == len(proposals_doc["proposals"]) == 214 and
            len(reviews) == len(reviews_doc["reviews"]) == 212,
            "Frozen review and proposal inventory changed")

    registered = {
        entry["quest_id"]: entry["review_sha256"]
        for batch in read_json("data/osrs_requirement_review_batches_v1.json")["batches"]
        for entry in batch["reviews"]
    }
    approved = {}
    for number in range(1, 13):
        doc = read_json(f"data/osrs_phase6_review_approval_batch{number:02d}_v1.json")
        require(doc.get("activation_authorised") is False and
                doc.get("activation_status") == "NOT_ACTIVATED" and
                doc.get("approval_status") == "APPROVED" and
                len(doc["approvals"]) == len(doc["approved_quest_ids"]),
                "Independent review approval scope changed")
        for entry in doc["approvals"]:
            qid = entry["quest_id"]
            require(qid not in approved and qid in reviews and qid in registered and
                    entry["original_review_sha256"] == registered[qid] ==
                    digest(canonical(reviews[qid])) and
                    entry["approval"]["scope"] == "REQUIREMENTS_REVIEW_ONLY",
                    "Independent review registry mismatch: " + qid)
            approved[qid] = number
    require(len(approved) == len(registered) == 74,
            "Expected 74 review-only approvals")

    existing_ids = {q.quest_id for q in catalogue}
    remaining = set(approved) - existing_ids
    frontier = {
        qid for qid in remaining
        if set(reviews[qid].get("proposed_direct_prerequisite_quest_ids") or [])
        .issubset(existing_ids)
    }
    require(len(remaining) == 43 and len(frontier) == 22 and
            set(CANDIDATES).issubset(frontier) and
            len(CANDIDATES) == len(set(CANDIDATES)) == len(EXPECTED_UNRESOLVED) == 4 and
            set(CANDIDATES) == set(UNMODELLED_ACCESS),
            "Third-frontier candidate and dependency classification changed")

    new_entries = []
    start_flags = {}
    prereq_flags = {}
    points = {}
    unresolved_findings = {}
    for qid in CANDIDATES:
        proposal = proposals[qid]
        review = reviews[qid]
        require(
            proposal.get("requirements_status") == "FIELD_PRESENT" and
            proposal.get("record_type") in ("QUEST", "MINIQUEST") and
            isinstance(proposal.get("wiki_page_title"), str) and
            bool(proposal["wiki_page_title"]) and
            proposal.get("wiki_revision") == review.get("wiki_revision") and
            review.get("review_status") == "PENDING" and
            review.get("activation_status") == "NOT_ACTIVATED" and
            bool(review.get("reviewer_evidence_refs")) and
            any(f.get("code") == "INDEPENDENT_SOURCE_VERIFICATION" and
                f.get("status") == "RESOLVED" for f in review["review_findings"]),
            "Frozen source or independent verification changed: " + qid,
        )
        unresolved = tuple(sorted({
            f["code"] for f in review["review_findings"]
            if f.get("status") != "RESOLVED"
        }))
        require(unresolved == EXPECTED_UNRESOLVED[qid],
                "Unresolved findings not fully modelled as blockers: " + qid)

        observations = proposal.get("observations")
        require(isinstance(observations, dict),
                "Missing frozen observations: " + qid)
        sd = observations.get("skills")
        pd = observations.get("prerequisites")
        require(isinstance(sd, dict) and isinstance(pd, dict),
                "Missing frozen skill/prerequisite sections: " + qid)
        skills = sd.get("skills")
        prereqs = pd.get("direct_candidates")
        require(isinstance(skills, list) and isinstance(prereqs, list) and
                not any(sd.get(key) for key in ("review_items", "conditional_skill_lines"))
                and not any(pd.get(key) for key in (
                    "other_nested_review", "direct_review",
                    "mixed_completion_review", "top_level_completion_review")),
                "Unsupported direct-requirement exception: " + qid)
        require(all(type(row) is dict and type(row.get("level")) is int and
                    row.get("boostable") in ("yes", "no") and
                    row.get("required_to_start") in ("yes", "no") and
                    row.get("condition_kind") == "NONE_DETECTED" and
                    row.get("needs_condition_review") is False
                    for row in skills),
                "Unknown or conditional skill flags must not be guessed: " + qid)
        skill_ids = [row["skill"] for row in skills]
        prerequisite_ids = [row["target_quest_id"] for row in prereqs]
        require(len(skill_ids) == len(set(skill_ids)) and
                len(prerequisite_ids) == len(set(prerequisite_ids)) and
                set(prerequisite_ids).issubset(existing_ids) and
                {row["skill"]: row["level"] for row in skills} ==
                review.get("proposed_direct_skill_requirements") and
                set(prerequisite_ids) == set(
                    review.get("proposed_direct_prerequisite_quest_ids") or []),
                "Frozen direct requirements differ: " + qid)
        qp = sd.get("quest_points") or []
        require(isinstance(qp, list) and all(type(q.get("level")) is int
                for q in qp), "Quest Points evidence changed: " + qid)
        if qid == "wanted":
            require(tuple(q["level"] for q in qp) == (32,),
                    "Wanted Quest Points requirement changed")
        else:
            require(not qp, "Unexpected Quest Points requirement: " + qid)

        start_flags[qid] = {row["skill"]: row["required_to_start"]
                            for row in skills}
        prereq_flags[qid] = {row["target_quest_id"]:
                            row.get("required_to_start", "UNKNOWN")
                            for row in prereqs}
        points[qid] = tuple(q["level"] for q in qp)
        unresolved_findings[qid] = unresolved
        new_entries.append(QuestRequirement(
            quest_id=qid,
            display_name=proposal["wiki_page_title"],
            direct_skill_requirements={row["skill"]: row["level"] for row in skills},
            direct_skill_boostability={row["skill"]: row["boostable"] for row in skills},
            prerequisite_quest_ids=tuple(prerequisite_ids),
        ))

    preview = catalogue + tuple(new_entries)
    require(len(preview) == len({q.quest_id for q in preview}) == 173 and
            preview[:169] == catalogue and
            preview[:151] == prev.first_frontier.corrected_catalogue and
            tuple(row.quest_id for row in preview[169:]) == CANDIDATES,
            "Third-frontier preview identity changed")
    for quest in new_entries:
        resolved = resolve_quest_skill_requirements((quest.quest_id,), preview)
        require(quest.quest_id in resolved.quest_ids and
                set(quest.prerequisite_quest_ids).issubset(resolved.quest_ids),
                "Parsed prerequisite closure failed: " + quest.quest_id)
        for skill, level in quest.direct_skill_requirements.items():
            require(resolved.effective_skill_requirements.get(skill, 0) >= level
                    and resolved.skill_boostability_thresholds.get(skill, {}).get(
                        quest.direct_skill_boostability[skill], 0) >= level,
                    "Direct requirement lost: " + quest.quest_id)

    return Phase7ThirdFrontierPreview(
        previous_frontier=prev,
        preview_catalogue=preview,
        added_quest_ids=CANDIDATES,
        required_to_start=start_flags,
        prerequisite_start_flags=prereq_flags,
        quest_point_requirements=points,
        unresolved_findings=unresolved_findings,
        unmodelled_access=dict(UNMODELLED_ACCESS),
        activation_authorised=False,
        automatic_eligibility_authorised=False,
    )
