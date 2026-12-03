"""Phase 7 fourth-frontier preview: five source-verified quests, never live.

The direct skill and parsed prerequisite rows are preserved exactly from the
frozen independently reviewed proposals. Unknown quest-start timing and
unmodelled content/access conditions remain visible. This is **not** a player
eligibility calculator, quest activation, or a source-correction mechanism.
Do not import into any live resolver or activation path.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from scripts.osrs_phase7_staging_frontier03 import build_phase7_third_frontier_preview
from utils.osrs_quest_requirements import QuestRequirement, resolve_quest_skill_requirements

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PINS = {
    "scripts/osrs_phase7_staging_frontier03.py": "ac68948bc2b2ec11b786a6b20c7ea32bc80bc73617c42d69add6b66970a11eb8",
    "scripts/osrs_phase7_staging_frontier02.py": "35de3ad83ff0a2b5d1ba8bbfb0ad8ff5de6c7b55717a09adc48520fbf295f2b1",
    "scripts/osrs_phase7_staging_preview.py": "183473f4912a7b852793940fe93ab45c2026a4203398fe13edde8ae769cab8af",
    "utils/osrs_phase5_quest_resolver.py": "f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c",
    "data/osrs_requirement_proposals_v1.json": "b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416",
    "data/osrs_requirement_reviews_v1.json": "bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb",
    "data/osrs_requirement_review_batches_v1.json": "f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc",
    "data/osrs_phase6_review_approval_batch12_v1.json": "f3c87ce584d4619e6e799782a154329264780b13115a27b39e4e2b88c94942e1",
}

CANDIDATES = (
    "another_slice_of_h_a_m",
    "devious_minds",
    "kings_ransom",
    "miniquest_lair_of_tarn_razorlor",
    "the_slug_menace",
)

# EXACT unresolved codes from immutable historical reviews; no finding is dismissed.
EXPECTED_UNRESOLVED = {
    "another_slice_of_h_a_m": (
        "SKILL_START_FLAGS_UNSPECIFIED",
        "UNCURATED_DIRECT_PREREQUISITE_NOT_ACTIVATED",
    ),
    "devious_minds": (
        "SKILL_START_FLAGS_UNSPECIFIED",
        "UNCURATED_DIRECT_PREREQUISITE",
    ),
    "kings_ransom": ("MAGIC_START_FLAG_UNSPECIFIED",),
    "miniquest_lair_of_tarn_razorlor": (
        "HAUNTED_MINE_ACCESS_PREREQUISITE_NOT_PARSED",
        "SLAYER_START_FLAG_UNSPECIFIED",
    ),
    "the_slug_menace": (
        "REQUIRED_COMMORB_NOT_MODELLED",
        "SKILL_START_FLAGS_UNSPECIFIED",
        "UNCURATED_DIRECT_PREREQUISITE",
    ),
}

# Human-readable blockers are descriptive, not assertions of eligibility.
UNMODELLED_ACCESS = {
    "another_slice_of_h_a_m": (
        "preview-only Death to the Dorgeshuun prerequisite",
        "Attack and Prayer required-to-start timings unspecified",
    ),
    "devious_minds": (
        "preview-only Wanted! prerequisite",
        "Runecraft and Fletching required-to-start timings unspecified",
    ),
    "kings_ransom": (
        "Magic required-to-start timing unspecified",
    ),
    "miniquest_lair_of_tarn_razorlor": (
        "Haunted Mine access prerequisite absent from parsed dependencies",
        "Slayer required-to-start timing unspecified",
    ),
    "the_slug_menace": (
        "preview-only Wanted! prerequisite",
        "mandatory Commorb requirement not modelled",
        "Crafting and Thieving required-to-start timings unspecified",
    ),
}


def require(condition, detail):
    if not condition:
        raise ValueError("Phase 7 fourth frontier refused: " + detail)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def read_json(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


@dataclass(frozen=True)
class Phase7FourthFrontierPreview:
    """Non-operational metadata preview, never used in live eligibility."""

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


def build_phase7_fourth_frontier_preview() -> Phase7FourthFrontierPreview:
    """Construct exactly 151 live + 15 + 3 + 4 + 5 = 178 preview entries."""
    for filename, expected in SOURCE_PINS.items():
        require(digest((ROOT / filename).read_bytes()) == expected,
                "Protected input changed: " + filename)

    prev = build_phase7_third_frontier_preview()
    require(prev.activation_authorised is False and
            prev.automatic_eligibility_authorised is False,
            "Previous-frontier permissions changed")
    catalogue = tuple(prev.preview_catalogue)
    require(len(catalogue) == 173 and
            len({q.quest_id for q in catalogue}) == 173 and
            len(prev.previous_frontier.first_frontier.corrected_catalogue) == 151 and
            catalogue[:169] == prev.previous_frontier.preview_catalogue and
            catalogue[:151] == prev.previous_frontier.first_frontier.corrected_catalogue and
            prev.added_quest_ids == (
                "miniquest_barbarian_training", "miniquest_his_faithful_servants",
                "miniquest_mage_arena_ii", "wanted",
            ),
            "Previously installed preview changed")

    proposal_doc = read_json("data/osrs_requirement_proposals_v1.json")
    review_doc = read_json("data/osrs_requirement_reviews_v1.json")
    proposals = {row["quest_id"]: row for row in proposal_doc["proposals"]}
    reviews = {row["quest_id"]: row for row in review_doc["reviews"]}
    require(len(proposals) == len(proposal_doc["proposals"]) == 214 and
            len(reviews) == len(review_doc["reviews"]) == 212,
            "Frozen proposal/review inventory changed")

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
                "Independent approval scope changed")
        for entry in doc["approvals"]:
            qid = entry["quest_id"]
            require(qid not in approved and qid in reviews and qid in registered and
                    entry["original_review_sha256"] == registered[qid] ==
                    digest(canonical(reviews[qid])) and
                    entry["approval"]["scope"] == "REQUIREMENTS_REVIEW_ONLY",
                    "Review approval fingerprint/scope mismatch: " + qid)
            approved[qid] = number
    require(len(approved) == len(registered) == 74,
            "Review-only approval count changed")

    existing_ids = {q.quest_id for q in catalogue}
    remaining = set(approved) - existing_ids
    frontier = {
        qid for qid in remaining
        if set(reviews[qid].get("proposed_direct_prerequisite_quest_ids") or [])
        .issubset(existing_ids)
    }
    require(len(remaining) == 39 and len(frontier) == 21 and
            len(remaining - frontier) == 18 and
            set(CANDIDATES).issubset(frontier) and
            len(CANDIDATES) == len(set(CANDIDATES)) == len(EXPECTED_UNRESOLVED)
            == len(UNMODELLED_ACCESS) == 5,
            "Fourth-frontier candidate/dependency inventory changed")

    added = []
    start_flags = {}
    prereq_flags = {}
    points = {}
    findings = {}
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
            "Original independently verified evidence changed: " + qid,
        )
        unresolved = tuple(sorted({
            row["code"] for row in review["review_findings"]
            if row.get("status") != "RESOLVED"
        }))
        require(unresolved == EXPECTED_UNRESOLVED[qid],
                "Unresolved findings changed: " + qid)

        observations = proposal.get("observations")
        require(isinstance(observations, dict),
                "Missing frozen observations: " + qid)
        sd = observations.get("skills")
        pd = observations.get("prerequisites")
        require(isinstance(sd, dict) and isinstance(pd, dict),
                "Missing skill/prerequisite observations: " + qid)
        skills = sd.get("skills")
        prereqs = pd.get("direct_candidates")
        require(isinstance(skills, list) and isinstance(prereqs, list) and
                not any(sd.get(key) for key in ("review_items", "conditional_skill_lines")) and
                not any(pd.get(key) for key in (
                    "other_nested_review", "direct_review",
                    "mixed_completion_review", "top_level_completion_review")),
                "Unsupported parsed/conditional source exception: " + qid)
        require(all(type(row) is dict and type(row.get("level")) is int and
                    row.get("boostable") in ("yes", "no") and
                    row.get("required_to_start") in ("yes", "no", "unknown") and
                    row.get("condition_kind") == "NONE_DETECTED" and
                    row.get("needs_condition_review") is False
                    for row in skills),
                "Unknown boostability or conditional skills must not be guessed: " + qid)
        skill_ids = [row["skill"] for row in skills]
        prerequisite_ids = [row["target_quest_id"] for row in prereqs]
        require(len(skill_ids) == len(set(skill_ids)) and
                len(prerequisite_ids) == len(set(prerequisite_ids)) and
                set(prerequisite_ids).issubset(existing_ids) and
                {row["skill"]: row["level"] for row in skills} ==
                review.get("proposed_direct_skill_requirements") and
                set(prerequisite_ids) == set(
                    review.get("proposed_direct_prerequisite_quest_ids") or []),
                "Frozen direct requirements or parsed dependencies changed: " + qid)
        qp = sd.get("quest_points") or []
        require(isinstance(qp, list) and not qp,
                "Unexpected/unmodelled Quest Points requirement: " + qid)
        flags = {row["skill"]: row["required_to_start"] for row in skills}
        require("unknown" in flags.values() and
                all(flag in ("yes", "no", "unknown") for flag in flags.values()),
                "Expected unknown start-time metadata was silently resolved: " + qid)
        start_flags[qid] = flags
        prereq_flags[qid] = {
            row["target_quest_id"]: (
                "unknown" if row.get("required_to_start") is None
                else row["required_to_start"]
            ) for row in prereqs
        }
        require(all(flag in ("yes", "no", "unknown")
                    for flag in prereq_flags[qid].values()),
                "Unexpected prerequisite start metadata: " + qid)
        points[qid] = ()
        findings[qid] = unresolved
        added.append(QuestRequirement(
            quest_id=qid,
            display_name=proposal["wiki_page_title"],
            direct_skill_requirements={row["skill"]: row["level"] for row in skills},
            direct_skill_boostability={row["skill"]: row["boostable"] for row in skills},
            prerequisite_quest_ids=tuple(prerequisite_ids),
        ))

    preview = catalogue + tuple(added)
    require(len(preview) == len({q.quest_id for q in preview}) == 178 and
            preview[:173] == catalogue and
            preview[:151] == prev.previous_frontier.first_frontier.corrected_catalogue and
            tuple(row.quest_id for row in preview[173:]) == CANDIDATES,
            "Fourth-frontier preview identity changed")
    for quest in added:
        result = resolve_quest_skill_requirements((quest.quest_id,), preview)
        require(quest.quest_id in result.quest_ids and
                set(quest.prerequisite_quest_ids).issubset(result.quest_ids),
                "Parsed prerequisite closure failed: " + quest.quest_id)
        for skill, level in quest.direct_skill_requirements.items():
            require(result.effective_skill_requirements.get(skill, 0) >= level and
                    result.skill_boostability_thresholds.get(skill, {}).get(
                        quest.direct_skill_boostability[skill], 0) >= level,
                    "Direct requirement lost: " + quest.quest_id)

    return Phase7FourthFrontierPreview(
        previous_frontier=prev,
        preview_catalogue=preview,
        added_quest_ids=CANDIDATES,
        required_to_start=start_flags,
        prerequisite_start_flags=prereq_flags,
        quest_point_requirements=points,
        unresolved_findings=findings,
        unmodelled_access=dict(UNMODELLED_ACCESS),
        activation_authorised=False,
        automatic_eligibility_authorised=False,
    )
