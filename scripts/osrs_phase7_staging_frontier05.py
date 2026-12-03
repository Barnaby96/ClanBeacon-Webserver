"""Phase 7 fifth frontier: twelve source-frozen preview-only quests.

The staged catalogue is NOT the live catalogue or a player eligibility engine.
The Recipe for Disaster Cooking boostability disagreement, started-quest
milestones, missing parsed links and route unlocks remain unresolved blockers.
No source corrections, activations or changes to the live resolver are made.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from scripts.osrs_phase7_staging_frontier04 import build_phase7_fourth_frontier_preview
from utils.osrs_quest_requirements import QuestRequirement, resolve_quest_skill_requirements

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PINS = {
    "scripts/osrs_phase7_staging_frontier04.py": "83530384e1672ea3baa3bd7ffce34c61d2a55e77f8bb3d7b792c51bd49ce927b",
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
    "land_of_the_goblins",
    "ratcatchers",
    "recipe_for_disaster_another_cooks_quest",
    "recipe_for_disaster_freeing_evil_dave",
    "recipe_for_disaster_freeing_king_awowogei",
    "recipe_for_disaster_freeing_pirate_pete",
    "recipe_for_disaster_freeing_skrach_uglogwee",
    "recipe_for_disaster_freeing_the_goblin_generals",
    "recipe_for_disaster_freeing_the_lumbridge_guide",
    "recipe_for_disaster_freeing_the_mountain_dwarf",
    "miniquest_hopespears_will",
    "monkey_madness_ii",
)

# Immutable historical finding codes; NONE is dismissed by this preview.
EXPECTED_UNRESOLVED = {
    "land_of_the_goblins": ("IN_BATCH_UNCURATED_DIRECT_PREREQUISITE",),
    "ratcatchers": ("STARTED_QUEST_PROGRESSION_NOT_MODELLED",),
    "recipe_for_disaster_another_cooks_quest": ("PARENT_PAGE_BOOSTABILITY_CONFLICT",),
    "recipe_for_disaster_freeing_evil_dave": ("UNCURATED_RECIPE_FOR_DISASTER_CHAPTER",),
    "recipe_for_disaster_freeing_king_awowogei": ("UNCURATED_RECIPE_FOR_DISASTER_CHAPTER",),
    "recipe_for_disaster_freeing_pirate_pete": (
        "COOKING_START_FLAG_UNSPECIFIED", "UNCURATED_RECIPE_FOR_DISASTER_CHAPTER"),
    "recipe_for_disaster_freeing_skrach_uglogwee": ("UNCURATED_RECIPE_FOR_DISASTER_CHAPTER",),
    "recipe_for_disaster_freeing_the_goblin_generals": ("UNCURATED_RECIPE_FOR_DISASTER_CHAPTER",),
    "recipe_for_disaster_freeing_the_lumbridge_guide": ("UNCURATED_RECIPE_FOR_DISASTER_CHAPTER",),
    "recipe_for_disaster_freeing_the_mountain_dwarf": ("UNCURATED_RECIPE_FOR_DISASTER_CHAPTER",),
    "miniquest_hopespears_will": (
        "PRAYER_START_FLAG_SOURCE_DISCREPANCY", "STARTED_QUEST_MILESTONE_NOT_MODELLED",
        "UNCURATED_DIRECT_PREREQUISITE"),
    "monkey_madness_ii": (
        "BALLOON_ROUTE_UNLOCK_NOT_MODELLED", "UNCURATED_DIRECT_PREREQUISITES"),
}

# Note: this is a list of *blockers* and exceptions, not eligibility evidence.
UNMODELLED_ACCESS = {
    "land_of_the_goblins": ("Another Slice of H.A.M. is preview-only",),
    "ratcatchers": ("The Giant Dwarf started / Keldagrim access milestone not represented",),
    "recipe_for_disaster_another_cooks_quest": (
        "10 Cooking proposed as unboostable, but the Recipe for Disaster parent Wiki page differs",
        "Cooking start timing unknown; parent-page conflict NOT reconciled"),
    "recipe_for_disaster_freeing_evil_dave": ("Recipe for Disaster chapter not live",),
    "recipe_for_disaster_freeing_king_awowogei": ("Recipe for Disaster chapter not live",),
    "recipe_for_disaster_freeing_pirate_pete": (
        "Recipe for Disaster chapter not live", "Cooking quest-start flag unknown"),
    "recipe_for_disaster_freeing_skrach_uglogwee": ("Recipe for Disaster chapter not live",),
    "recipe_for_disaster_freeing_the_goblin_generals": ("Recipe for Disaster chapter not live",),
    "recipe_for_disaster_freeing_the_lumbridge_guide": ("Recipe for Disaster chapter not live",),
    "recipe_for_disaster_freeing_the_mountain_dwarf": ("Recipe for Disaster chapter not live",),
    "miniquest_hopespears_will": (
        "Started quest milestone not represented", "Prayer quest-start flag disputed",
        "Land of the Goblins is preview-only"),
    "monkey_madness_ii": (
        "Balloon route unlock requirement not represented",
        "Freeing King Awowogei and Enlightened Journey are preview-only"),
}

BOOSTABILITY_SOURCE_CONFLICTS = {
    "recipe_for_disaster_another_cooks_quest": ("cooking",),
}
EXPECTED_NESTED_PREREQUISITES = {
    "ratcatchers": ("The Giant Dwarf", "Keldagrim"),
}


def require(ok, detail):
    if not ok:
        raise ValueError("Phase 7 fifth frontier refused: " + detail)


def digest(value):
    return hashlib.sha256(value).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


@dataclass(frozen=True)
class Phase7FifthFrontierPreview:
    previous_frontier: object
    preview_catalogue: tuple[QuestRequirement, ...]
    added_quest_ids: tuple[str, ...]
    required_to_start: dict[str, dict[str, str]]
    prerequisite_start_flags: dict[str, dict[str, str]]
    quest_point_requirements: dict[str, tuple[int, ...]]
    unresolved_findings: dict[str, tuple[str, ...]]
    unmodelled_access: dict[str, tuple[str, ...]]
    boostability_source_conflicts: dict[str, tuple[str, ...]]
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


def build_phase7_fifth_frontier_preview() -> Phase7FifthFrontierPreview:
    """Build 151 live + 27 previous + 12 preview-only = 190, never live."""
    for path, expected in SOURCE_PINS.items():
        require(digest((ROOT / path).read_bytes()) == expected,
                "Protected input changed: " + path)
    prev = build_phase7_fourth_frontier_preview()
    require(prev.activation_authorised is False and
            prev.automatic_eligibility_authorised is False,
            "Previous preview permissions changed")
    catalogue = tuple(prev.preview_catalogue)
    require(len(catalogue) == len({v.quest_id for v in catalogue}) == 178 and
            len(prev.preview_catalogue[:151]) == 151 and
            catalogue[:151] == prev.previous_frontier.previous_frontier.first_frontier.corrected_catalogue and
            prev.added_quest_ids == (
                "another_slice_of_h_a_m", "devious_minds", "kings_ransom",
                "miniquest_lair_of_tarn_razorlor", "the_slug_menace"),
            "Previous 178-definition preview changed")

    proposal_doc = read_json("data/osrs_requirement_proposals_v1.json")
    review_doc = read_json("data/osrs_requirement_reviews_v1.json")
    proposals = {v["quest_id"]: v for v in proposal_doc["proposals"]}
    reviews = {v["quest_id"]: v for v in review_doc["reviews"]}
    require(len(proposals) == len(proposal_doc["proposals"]) == 214 and
            len(reviews) == len(review_doc["reviews"]) == 212,
            "Frozen proposal/review inventory changed")
    registered = {
        x["quest_id"]: x["review_sha256"]
        for b in read_json("data/osrs_requirement_review_batches_v1.json")["batches"]
        for x in b["reviews"]
    }
    approved = {}
    for i in range(1, 13):
        batch = read_json(f"data/osrs_phase6_review_approval_batch{i:02d}_v1.json")
        require(batch.get("activation_authorised") is False and
                batch.get("activation_status") == "NOT_ACTIVATED" and
                batch.get("approval_status") == "APPROVED" and
                len(batch["approvals"]) == len(batch["approved_quest_ids"]),
                "Independent review scope changed")
        for x in batch["approvals"]:
            qid = x["quest_id"]
            require(qid not in approved and qid in reviews and qid in registered and
                    x["original_review_sha256"] == registered[qid] ==
                    digest(canonical(reviews[qid])) and
                    x["approval"]["scope"] == "REQUIREMENTS_REVIEW_ONLY",
                    "Review evidence mismatch: " + qid)
            approved[qid] = i
    require(len(approved) == len(registered) == 74,
            "Registered approval count changed")

    existing_ids = {v.quest_id for v in catalogue}
    remaining = set(approved) - existing_ids
    frontier = {qid for qid in remaining
                if set(reviews[qid].get("proposed_direct_prerequisite_quest_ids") or [])
                .issubset(existing_ids)}
    require(len(remaining) == 34 and len(frontier) == 17 and
            len(remaining - frontier) == 17 and
            len(CANDIDATES) == len(set(CANDIDATES)) ==
            len(EXPECTED_UNRESOLVED) == len(UNMODELLED_ACCESS) == 12 and
            set(CANDIDATES).issubset(remaining) and
            {"land_of_the_goblins", "ratcatchers",
             "recipe_for_disaster_another_cooks_quest"}.issubset(frontier) and
            "recipe_for_disaster_freeing_sir_amik_varze" not in CANDIDATES and
            "recipe_for_disaster_defeating_the_culinaromancer" not in CANDIDATES,
            "Fifth-frontier dependency inventory changed")

    staged = []
    start_flags = {}
    prereq_flags = {}
    qp_values = {}
    findings = {}
    for qid in CANDIDATES:
        p, r = proposals[qid], reviews[qid]
        require(p.get("requirements_status") == "FIELD_PRESENT" and
                p.get("record_type") in ("QUEST", "MINIQUEST", "SUBQUEST") and
                isinstance(p.get("wiki_page_title"), str) and p["wiki_page_title"] and
                p.get("wiki_revision") == r.get("wiki_revision") and
                r.get("review_status") == "PENDING" and
                r.get("activation_status") == "NOT_ACTIVATED" and
                r.get("reviewer_evidence_refs") and
                any(x.get("code") == ("INDEPENDENT_SUBQUEST_SOURCE_VERIFICATION"
                      if qid == "recipe_for_disaster_another_cooks_quest"
                      else "INDEPENDENT_SOURCE_VERIFICATION") and
                    x.get("status") == "RESOLVED" for x in r["review_findings"]),
                "Independent verified source changed: " + qid)
        unresolved = tuple(sorted({x["code"] for x in r["review_findings"]
                                   if x.get("status") != "RESOLVED"}))
        require(unresolved == EXPECTED_UNRESOLVED[qid],
                "Original review findings changed: " + qid)
        obs = p.get("observations")
        require(isinstance(obs, dict) and
                isinstance(obs.get("skills"), dict) and
                isinstance(obs.get("prerequisites"), dict),
                "Frozen observation missing: " + qid)
        sd, pd = obs["skills"], obs["prerequisites"]
        skills, deps = sd.get("skills"), pd.get("direct_candidates")
        require(isinstance(skills, list) and isinstance(deps, list) and
                not any(sd.get(k) for k in ("review_items", "conditional_skill_lines")) and
                not any(pd.get(k) for k in ("direct_review", "mixed_completion_review",
                                              "top_level_completion_review")),
                "Unsupported direct/conditional source observation: " + qid)
        require(all(type(x) is dict and type(x.get("level")) is int and
                    x.get("boostable") in ("yes", "no") and
                    x.get("required_to_start") in ("yes", "no", "unknown") and
                    x.get("condition_kind") == "NONE_DETECTED" and
                    x.get("needs_condition_review") is False for x in skills),
                "Unsupported conditional or unknown boostability: " + qid)
        sids = [x["skill"] for x in skills]
        dids = [x["target_quest_id"] for x in deps]
        require(len(sids) == len(set(sids)) and len(dids) == len(set(dids)) and
                set(dids).issubset(existing_ids | {v.quest_id for v in staged}) and
                {x["skill"]: x["level"] for x in skills} ==
                    r.get("proposed_direct_skill_requirements") and
                set(dids) == set(r.get("proposed_direct_prerequisite_quest_ids") or []),
                "Direct parsed skills/dependency closure changed: " + qid)
        qp = sd.get("quest_points") or []
        require(isinstance(qp, list) and not qp,
                "Unmodelled quest-point threshold: " + qid)
        nested = pd.get("other_nested_review") or []
        if qid in EXPECTED_NESTED_PREREQUISITES:
            require(len(nested) == 1 and all(
                phrase in nested[0].get("source_text", "") or
                phrase in nested[0].get("heading", "")
                for phrase in EXPECTED_NESTED_PREREQUISITES[qid]),
                "Expected started-quest access exception changed: " + qid)
        else:
            require(not nested, "Unexpected unparsed nested source requirement: " + qid)
        if qid in BOOSTABILITY_SOURCE_CONFLICTS:
            require(qid == "recipe_for_disaster_another_cooks_quest" and
                    [(x["skill"], x["level"], x["boostable"],
                      x["required_to_start"]) for x in skills] ==
                    [("cooking", 10, "no", "unknown")],
                    "Disputed Cooking boostability claim unexpectedly changed")
        flags = {x["skill"]: x["required_to_start"] for x in skills}
        pflags = {x["target_quest_id"]: (
            "unknown" if x.get("required_to_start") is None
            else str(x["required_to_start"]).lower()) for x in deps}
        require(all(x in ("yes", "no", "unknown") for x in pflags.values()),
                "Unexpected unparsed prerequisite start metadata: " + qid)
        start_flags[qid] = flags
        prereq_flags[qid] = pflags
        qp_values[qid] = ()
        findings[qid] = unresolved
        staged.append(QuestRequirement(
            quest_id=qid, display_name=p["wiki_page_title"],
            direct_skill_requirements={x["skill"]: x["level"] for x in skills},
            direct_skill_boostability={x["skill"]: x["boostable"] for x in skills},
            prerequisite_quest_ids=tuple(dids),
        ))
    preview = catalogue + tuple(staged)
    require(len(preview) == len({x.quest_id for x in preview}) == 190 and
            preview[:178] == catalogue and
            tuple(x.quest_id for x in preview[178:]) == CANDIDATES,
            "Expanded 190-definition preview changed")
    for entry in staged:
        result = resolve_quest_skill_requirements((entry.quest_id,), preview)
        require(entry.quest_id in result.quest_ids and
                set(entry.prerequisite_quest_ids).issubset(result.quest_ids),
                "Parsed prerequisite closure failed: " + entry.quest_id)
        for skill, level in entry.direct_skill_requirements.items():
            require(result.effective_skill_requirements.get(skill, 0) >= level and
                    result.skill_boostability_thresholds.get(skill, {}).get(
                        entry.direct_skill_boostability[skill], 0) >= level,
                    "Direct requirement lost: " + entry.quest_id)
    return Phase7FifthFrontierPreview(
        previous_frontier=prev, preview_catalogue=preview, added_quest_ids=CANDIDATES,
        required_to_start=start_flags, prerequisite_start_flags=prereq_flags,
        quest_point_requirements=qp_values, unresolved_findings=findings,
        unmodelled_access=dict(UNMODELLED_ACCESS),
        boostability_source_conflicts=dict(BOOSTABILITY_SOURCE_CONFLICTS),
        activation_authorised=False, automatic_eligibility_authorised=False,
    )
