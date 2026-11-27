"""Phase 7 reviewed quest staging, strictly separate from live eligibility.

An opt-in, read-only preview of 15 independently reviewed definitions.
No quest activation, WOM eligibility inference or database changes occur here.
Incomplete non-skill access requirements are not silently modelled as skills.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from scripts.osrs_phase5_authorised_catalogue import (
    build_authorised_phase5_catalogue,
)
from utils.osrs_phase5_quest_resolver import (
    get_phase5_curated_quest_requirements,
)
from utils.osrs_phase6_curated_corrections_batch02 import (
    build_phase6_batch02_corrected_catalogue,
)
from utils.osrs_quest_requirements import (
    QuestRequirement,
    resolve_quest_skill_requirements,
)

ROOT = Path(__file__).resolve().parents[1]

PINS = {
    "data/osrs_requirement_proposals_v1.json": "b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416",
    "data/osrs_requirement_reviews_v1.json": "bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb",
    "data/osrs_requirement_review_batches_v1.json": "f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc",
    "utils/osrs_phase5_quest_resolver.py": "f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c",
    "utils/osrs_phase6_curated_corrections_batch02.py": "184ba126ea28cac699cbc03090d21f086fb5d0b93c0d6026a2880178a5803e07",
    "utils/osrs_phase6_curated_corrections.py": "68f448b4a14862e5a3ea90ad4e3446552ff9361c94af1c94ba04021375fbd4ba",
    "utils/osrs_quest_data.py": "238362f39d12381d84e54411f3b923cb9f0a229337932e8fc1e155d8a331d851",
    "utils/osrs_quest_requirements.py": "3b5884ef8ca00fc5dff277c9f5a7b1fea932eca2371572e9efd02d2464eaf2e7",
    "utils/board_generation.py": "d4a138c13b320604237aeca3808ef9f4ce95eacfda6abe88ce23f6a0ea2c5446",
    "scripts/osrs_phase5_authorised_catalogue.py": "3400bcd07b023ee44181461ca280ec5a6b7d79d45cf9e26795db4ed1b4f69b42",
    "data/osrs_phase6_review_approval_batch01_v1.json": "8704cca96f58efa8bf994c5b9c16bc405019c2a63c707b4f6de3e7419571d59e",
    "data/osrs_phase6_review_approval_batch02_v1.json": "b149a86c66ddaff2debe9ba33e045fc7220e3c82f20db08b85276cbfe70506a5",
    "data/osrs_phase6_review_approval_batch03_v1.json": "da2dc2a76fbc4f677ca2de5ef9fd23b90a9f99dc92bf5f8e2d3ec576579b0fae",
    "data/osrs_phase6_review_approval_batch04_v1.json": "3fff93b5ea97cc0a4bac1ee2a32b9bcec447eaffa5afbdc2ba614613a3572598",
    "data/osrs_phase6_review_approval_batch05_v1.json": "5b4304e222df8888fcec33b973a7323b6d015779f9b6698c3b63c02eb61602b9",
    "data/osrs_phase6_review_approval_batch06_v1.json": "64537cc1475f49333fabcc7429ef54048e6dc579141a666724df5dcc8ca18f2f",
    "data/osrs_phase6_review_approval_batch07_v1.json": "b82501fe5b619cce90c510a6ff263baceaeb34ffe6a05f73dac920f156f42505",
    "data/osrs_phase6_review_approval_batch08_v1.json": "865c2a214aa2db2187cfa5f7d8a8301d690e1903827cad23d1a24bad803ddc24",
    "data/osrs_phase6_review_approval_batch09_v1.json": "e4e6258fab341c70a47ef0dc04fec35abbf5aafb8b5993fc44226c88b563e87a",
    "data/osrs_phase6_review_approval_batch10_v1.json": "2c75ff58cbe716460641c14d70d27a56091b885c9d00dcd0b2160551a2071eb8",
    "data/osrs_phase6_review_approval_batch11_v1.json": "c82aba9d75dea4e3646e179258ac1babe91c33d572342a02a629236e93819c1d",
    "data/osrs_phase6_review_approval_batch12_v1.json": "f3c87ce584d4619e6e799782a154329264780b13115a27b39e4e2b88c94942e1",
}

CANDIDATES = (
    "a_kingdom_divided",
    "death_to_the_dorgeshuun",
    "defender_of_varrock",
    "enlightened_journey",
    "miniquest_bear_your_soul",
    "miniquest_daddys_home",
    "miniquest_enter_the_abyss",
    "miniquest_family_pest",
    "miniquest_in_search_of_knowledge",
    "miniquest_into_the_tombs",
    "miniquest_mage_arena_i",
    "miniquest_skippy_and_the_mogres",
    "miniquest_the_enchanted_key",
    "miniquest_the_frozen_door",
    "swan_song",
)


def require(condition, detail):
    if not condition:
        raise ValueError("Phase 7 staging refused: " + detail)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_json(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


@dataclass(frozen=True)
class Phase7StagingPreview:
    """Non-operational data; never use for a live player-eligibility decision."""

    original_catalogue: tuple[QuestRequirement, ...]
    corrected_catalogue: tuple[QuestRequirement, ...]
    preview_catalogue: tuple[QuestRequirement, ...]
    staged_quest_ids: tuple[str, ...]
    required_to_start: dict[str, dict[str, str]]
    quest_point_requirements: dict[str, tuple[int, ...]]
    access_scope_cautions: dict[str, tuple[str, ...]]
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


def build_phase7_staging_preview() -> Phase7StagingPreview:
    """Fail closed on any drift; construct 151 + 15 definitions in memory."""
    for name, expected in PINS.items():
        require(
            sha256((ROOT / name).read_bytes()) == expected,
            "Protected input changed: " + name,
        )

    proposal_rows = read_json(
        "data/osrs_requirement_proposals_v1.json"
    )["proposals"]
    review_rows = read_json(
        "data/osrs_requirement_reviews_v1.json"
    )["reviews"]
    proposals = {item["quest_id"]: item for item in proposal_rows}
    reviews = {item["quest_id"]: item for item in review_rows}
    require(len(proposals) == len(proposal_rows) == 214, "Proposal inventory")
    require(len(reviews) == len(review_rows) == 212, "Review inventory")

    registered = {
        item["quest_id"]: item["review_sha256"]
        for batch in read_json(
            "data/osrs_requirement_review_batches_v1.json"
        )["batches"]
        for item in batch["reviews"]
    }
    require(len(registered) == 74, "Registered review inventory")

    approved = {}
    for number in range(1, 13):
        batch = read_json(
            f"data/osrs_phase6_review_approval_batch{number:02d}_v1.json"
        )
        entries = batch["approvals"]
        require(
            batch.get("activation_authorised") is False
            and batch.get("activation_status") == "NOT_ACTIVATED"
            and batch.get("approval_status") == "APPROVED"
            and len(entries) == len(batch["approved_quest_ids"])
            and set(item["quest_id"] for item in entries)
                == set(batch["approved_quest_ids"]),
            "Review-only approval scope changed: Batch " + str(number),
        )
        for entry in entries:
            qid = entry["quest_id"]
            require(
                qid not in approved and qid in reviews and qid in registered,
                "Duplicate, missing or unregistered review: " + qid,
            )
            require(
                entry["original_review_sha256"]
                == registered[qid]
                == sha256(canonical(reviews[qid])),
                "Historical review changed: " + qid,
            )
            require(
                entry["approval"]["scope"] == "REQUIREMENTS_REVIEW_ONLY"
                and reviews[qid]["review_status"] == "PENDING"
                and reviews[qid]["activation_status"] == "NOT_ACTIVATED",
                "Activation or review state changed: " + qid,
            )
            approved[qid] = number
    require(
        len(approved) == 74 and set(approved) == set(registered),
        "Approval coverage has changed",
    )
    require(
        len(CANDIDATES) == len(set(CANDIDATES)) == 15
        and set(CANDIDATES).issubset(approved),
        "Staging candidate identity or approval changed",
    )

    original = tuple(build_authorised_phase5_catalogue())
    corrected = tuple(build_phase6_batch02_corrected_catalogue())
    require(
        len(original) == len(corrected) == 151
        and tuple(q.quest_id for q in original)
            == tuple(q.quest_id for q in corrected)
        and tuple(get_phase5_curated_quest_requirements()) == original,
        "Original or corrected catalogue changed",
    )
    catalogue_ids = {q.quest_id for q in corrected}
    require(
        len(catalogue_ids) == 151
        and catalogue_ids.isdisjoint(CANDIDATES),
        "Unexpected staged ID already active",
    )

    staged = []
    start_flags = {}
    points = {}
    cautions = {}
    for qid in CANDIDATES:
        proposal = proposals[qid]
        review = reviews[qid]
        require(
            proposal["requirements_status"] == "FIELD_PRESENT"
            and proposal["wiki_revision"] == review["wiki_revision"]
            and bool(review.get("reviewer_evidence_refs"))
            and all(item.get("status") == "RESOLVED"
                    for item in review["review_findings"])
            and any(item.get("code") == "INDEPENDENT_SOURCE_VERIFICATION"
                    and item.get("status") == "RESOLVED"
                    for item in review["review_findings"]),
            "Source verification or findings not fully resolved: " + qid,
        )
        observations = proposal.get("observations")
        require(isinstance(observations, dict), "Missing observations: " + qid)
        skills_doc = observations.get("skills")
        prereqs_doc = observations.get("prerequisites")
        require(
            isinstance(skills_doc, dict)
            and isinstance(prereqs_doc, dict),
            "Missing source sections: " + qid,
        )
        skills = skills_doc.get("skills")
        prereqs = prereqs_doc.get("direct_candidates")
        require(
            isinstance(skills, list) and isinstance(prereqs, list),
            "Missing frozen requirements: " + qid,
        )
        require(
            not any(skills_doc.get(key) for key in (
                "review_items", "conditional_skill_lines",
            ))
            and not any(prereqs_doc.get(key) for key in (
                "other_nested_review", "direct_review",
                "mixed_completion_review", "top_level_completion_review",
            )),
            "Unmodelled source conditions: " + qid,
        )
        require(
            all(
                type(row) is dict
                and type(row.get("level")) is int
                and row.get("boostable") in ("yes", "no")
                and row.get("required_to_start") in ("yes", "no")
                and row.get("needs_condition_review") is False
                and row.get("condition_kind") == "NONE_DETECTED"
                for row in skills
            ),
            "Unverified skill metadata: " + qid,
        )
        skill_ids = [row["skill"] for row in skills]
        direct_ids = [row["target_quest_id"] for row in prereqs]
        require(
            len(skill_ids) == len(set(skill_ids))
            and len(direct_ids) == len(set(direct_ids)),
            "Duplicate skill or prerequisite: " + qid,
        )
        levels = {row["skill"]: row["level"] for row in skills}
        boosts = {row["skill"]: row["boostable"] for row in skills}
        require(
            levels == review["proposed_direct_skill_requirements"]
            and set(direct_ids)
                == set(review["proposed_direct_prerequisite_quest_ids"])
            and set(direct_ids).issubset(catalogue_ids),
            "Frozen requirements disagree or dependency absent: " + qid,
        )
        require(
            proposal["record_type"] in ("QUEST", "MINIQUEST")
            and isinstance(proposal["wiki_page_title"], str)
            and bool(proposal["wiki_page_title"]),
            "Invalid quest identity: " + qid,
        )
        staged.append(QuestRequirement(
            quest_id=qid,
            display_name=proposal["wiki_page_title"],
            direct_skill_requirements=levels,
            direct_skill_boostability=boosts,
            prerequisite_quest_ids=tuple(direct_ids),
        ))
        start_flags[qid] = {
            row["skill"]: row["required_to_start"] for row in skills
        }
        qp = skills_doc.get("quest_points") or []
        require(
            isinstance(qp, list)
            and all(type(row.get("level")) is int for row in qp),
            "Invalid Quest Points metadata: " + qid,
        )
        points[qid] = tuple(row["level"] for row in qp)
        cautions[qid] = tuple(
            item["code"] for item in review["review_findings"]
            if "SCOPE_BOUNDARY" in item["code"]
            or "RECOMMENDED_COMBAT" in item["code"]
        )

    preview = corrected + tuple(staged)
    require(
        len(preview) == len({q.quest_id for q in preview}) == 166
        and preview[:151] == corrected
        and tuple(q.quest_id for q in preview[151:]) == CANDIDATES,
        "Preview identity or original catalogue changed",
    )
    for entry in staged:
        resolved = resolve_quest_skill_requirements(
            (entry.quest_id,), preview,
        )
        require(
            entry.quest_id in resolved.quest_ids
            and set(entry.prerequisite_quest_ids).issubset(resolved.quest_ids)
            and all(
                resolved.effective_skill_requirements.get(skill, 0) >= level
                for skill, level in entry.direct_skill_requirements.items()
            )
            and all(
                resolved.skill_boostability_thresholds.get(skill, {}).get(
                    entry.direct_skill_boostability[skill], 0,
                ) >= level
                for skill, level in entry.direct_skill_requirements.items()
            ),
            "Preview resolver lost prerequisite or skill threshold: "
            + entry.quest_id,
        )

    return Phase7StagingPreview(
        original_catalogue=original,
        corrected_catalogue=corrected,
        preview_catalogue=preview,
        staged_quest_ids=CANDIDATES,
        required_to_start=start_flags,
        quest_point_requirements=points,
        access_scope_cautions=cautions,
        activation_authorised=False,
        automatic_eligibility_authorised=False,
    )
