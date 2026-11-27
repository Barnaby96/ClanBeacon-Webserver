"""Phase 7 sixth-frontier preview: eleven reviewed quests, never live.

Unknown boostability is exactly 'unknown', not inferred yes/no. Quest-point
requirements, partially started quests, unparsed dependencies, repeated skill
checks and compound alternatives remain explicit blockers outside eligibility.
No live resolver import, activation, source mutation or player inference.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from scripts.osrs_phase7_staging_frontier05 import build_phase7_fifth_frontier_preview
from utils.osrs_quest_requirements import QuestRequirement, resolve_quest_skill_requirements

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PINS = {
    "scripts/osrs_phase7_staging_frontier05.py": "f876ab9d8c688de5837eba6a38a56dfd2947094863de22ea0ede23116428d019",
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
    "a_ruff_situation",
    "crab_quest",
    "current_affairs",
    "grim_tales",
    "miniquest_the_generals_shadow",
    "miniquest_vale_totems",
    "the_curse_of_arrav",
    "recipe_for_disaster_freeing_sir_amik_varze",
    "recipe_for_disaster_defeating_the_culinaromancer",
    "while_guthix_sleeps",
    "miniquest_the_fractured_archive",
)

EXPECTED_UNRESOLVED = {
    "a_ruff_situation": ("BOOSTABILITY_AND_START_TIMING_UNSPECIFIED",),
    "crab_quest": ("BOOSTABILITY_AND_START_TIMING_UNSPECIFIED",),
    "current_affairs": ("FISHING_BOOSTABILITY_UNKNOWN",),
    "grim_tales": (),
    "miniquest_the_generals_shadow": (
        "CONDITIONAL_ANCESTOR_PRAYER_UNRESOLVED", "CURSE_OF_THE_EMPTY_LORD_LINK_NOT_PARSED",
        "FIGHT_ARENA_LINK_NOT_PARSED", "TRANSITIVE_STARTED_DESERT_TREASURE_MILESTONE"),
    "miniquest_vale_totems": ("FLETCHING_FLAGS_UNSPECIFIED",),
    "the_curse_of_arrav": ("SKILL_START_FLAGS_UNSPECIFIED", "SLAYER_BOOSTABILITY_UNSPECIFIED",
                           "UNCURATED_DIRECT_PREREQUISITE"),
    "recipe_for_disaster_freeing_sir_amik_varze": (
        "QUEST_POINTS_UNMEASURED_AND_START_FLAG_UNKNOWN",
        "STARTED_LEGENDS_QUEST_ACCESS_NOT_MODELLED", "UNCURATED_RECIPE_FOR_DISASTER_CHAPTER"),
    "recipe_for_disaster_defeating_the_culinaromancer": (
        "EIGHT_UNCURATED_SUBQUEST_PREREQUISITES", "PRAYER_RESTRICTED_COMBAT_NOT_MODELLED",
        "QUEST_POINTS_REQUIREMENT_UNMEASURED"),
    "while_guthix_sleeps": (
        "FIREMAKING_FLAGS_UNSPECIFIED", "QUEST_POINTS_REQUIREMENT_UNMEASURED",
        "UNCURATED_DIRECT_PREREQUISITES", "WARRIORS_GUILD_COMPOUND_ALTERNATIVE_NOT_MODELLED"),
    "miniquest_the_fractured_archive": (
        "IN_BATCH_UNCURATED_DIRECT_PREREQUISITE", "RAID_ACCESS_AND_UNMEASURED_REQUIREMENTS"),
}

# Each entry is an ineligibility reason, not a resolved prerequisite.
UNMODELLED_ACCESS = {
    "a_ruff_situation": ("Crafting boostability and start timing unknown",),
    "crab_quest": ("Sailing and Fishing boostability and start timing unknown",),
    "current_affairs": ("Fishing boostability unspecified in frozen Wiki source",),
    "grim_tales": ("59 Agility has two distinct boost-sensitive checks",),
    "miniquest_the_generals_shadow": (
        "Curse of the Empty Lord and Fight Arena links absent from parsed prerequisites",
        "Started Desert Treasure I milestone and conditional ancestor prayer unmodelled"),
    "miniquest_vale_totems": ("Fletching boostability and start timing unknown",),
    "the_curse_of_arrav": (
        "Slayer boostability and six skill start-time flags unknown",
        "Defender of Varrock is preview-only"),
    "recipe_for_disaster_freeing_sir_amik_varze": (
        "107 Quest Points unmeasured and quest-start flag unknown",
        "Started Legends' Quest / Kharazi Jungle access unmodelled",
        "Recipe for Disaster chapter remains preview-only"),
    "recipe_for_disaster_defeating_the_culinaromancer": (
        "175 Quest Points unmeasured; eight subquests remain preview-only",
        "Prayer-restricted combat requirements unmodelled"),
    "while_guthix_sleeps": (
        "180 Quest Points unmeasured; Firemaking boostability and start timing unknown",
        "Warriors' Guild access: Attack + Strength at least 130 OR either skill 99, unmodelled",
        "Several direct prerequisites remain preview-only"),
    "miniquest_the_fractured_archive": (
        "While Guthix Sleeps remains preview-only", "Raid access and unmeasured requirements unmodelled"),
}

EXPECTED_QUEST_POINTS = {
    "recipe_for_disaster_freeing_sir_amik_varze": (107, "unknown"),
    "recipe_for_disaster_defeating_the_culinaromancer": (175, "yes"),
    "while_guthix_sleeps": (180, "yes"),
}

# Source observation categories which are known, pinned, but not eligible as a
# simple yes/no skill test. They MUST remain visible in the preview report.
SOURCE_EXCEPTIONS = {
    "current_affairs": "UNUSUAL_BOOSTABLE",
    "grim_tales": "TWO_AGILITY_CHECKS",
    "miniquest_the_generals_shadow": "UNPARSED_NESTED_QUEST_ACCESS",
    "recipe_for_disaster_freeing_sir_amik_varze": "STARTED_LEGENDS_QUEST",
    "while_guthix_sleeps": "COMPOUND_WARRIORS_GUILD_ALTERNATIVE",
}


def require(ok, description):
    if not ok:
        raise ValueError("Phase 7 sixth frontier refused: " + description)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def read_json(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


@dataclass(frozen=True)
class Phase7SixthFrontierPreview:
    previous_frontier: object
    preview_catalogue: tuple[QuestRequirement, ...]
    added_quest_ids: tuple[str, ...]
    required_to_start: dict[str, dict[str, str]]
    prerequisite_start_flags: dict[str, dict[str, str]]
    quest_point_requirements: dict[str, tuple[int, ...]]
    quest_point_start_flags: dict[str, str]
    unresolved_findings: dict[str, tuple[str, ...]]
    unmodelled_access: dict[str, tuple[str, ...]]
    source_exceptions: dict[str, str]
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


def build_phase7_sixth_frontier_preview() -> Phase7SixthFrontierPreview:
    """Construct 151 live + 39 previous + 11 preview-only = 201, never live."""
    for name, expected in SOURCE_PINS.items():
        require(digest((ROOT / name).read_bytes()) == expected,
                "Protected input changed: " + name)
    prev = build_phase7_fifth_frontier_preview()
    require(prev.activation_authorised is False and
            prev.automatic_eligibility_authorised is False,
            "Previous preview permissions changed")
    catalogue = tuple(prev.preview_catalogue)
    require(len(catalogue) == len({x.quest_id for x in catalogue}) == 190 and
            catalogue[:178] == prev.previous_frontier.preview_catalogue and
            catalogue[:151] == prev.previous_frontier.previous_frontier.previous_frontier.first_frontier.corrected_catalogue and
            prev.added_quest_ids == (
                "land_of_the_goblins", "ratcatchers", "recipe_for_disaster_another_cooks_quest",
                "recipe_for_disaster_freeing_evil_dave", "recipe_for_disaster_freeing_king_awowogei",
                "recipe_for_disaster_freeing_pirate_pete", "recipe_for_disaster_freeing_skrach_uglogwee",
                "recipe_for_disaster_freeing_the_goblin_generals",
                "recipe_for_disaster_freeing_the_lumbridge_guide",
                "recipe_for_disaster_freeing_the_mountain_dwarf", "miniquest_hopespears_will",
                "monkey_madness_ii"),
            "Previous 190-definition preview changed")

    pd = read_json("data/osrs_requirement_proposals_v1.json")
    rd = read_json("data/osrs_requirement_reviews_v1.json")
    proposals = {x["quest_id"]: x for x in pd["proposals"]}
    reviews = {x["quest_id"]: x for x in rd["reviews"]}
    require(len(proposals) == len(pd["proposals"]) == 214 and
            len(reviews) == len(rd["reviews"]) == 212,
            "Frozen proposal/review inventory changed")
    registered = {
        x["quest_id"]: x["review_sha256"]
        for b in read_json("data/osrs_requirement_review_batches_v1.json")["batches"]
        for x in b["reviews"]
    }
    approvals = {}
    for number in range(1, 13):
        batch = read_json(f"data/osrs_phase6_review_approval_batch{number:02d}_v1.json")
        require(batch.get("activation_authorised") is False and
                batch.get("activation_status") == "NOT_ACTIVATED" and
                batch.get("approval_status") == "APPROVED" and
                len(batch["approvals"]) == len(batch["approved_quest_ids"]),
                "Independent approval permissions changed")
        for entry in batch["approvals"]:
            qid = entry["quest_id"]
            require(qid not in approvals and qid in reviews and qid in registered and
                    entry["original_review_sha256"] == registered[qid] ==
                    digest(canonical(reviews[qid])) and
                    entry["approval"]["scope"] == "REQUIREMENTS_REVIEW_ONLY",
                    "Review-only approval fingerprint changed: " + qid)
            approvals[qid] = number
    require(len(approvals) == len(registered) == 74,
            "Independent review inventory changed")

    existing = {x.quest_id for x in catalogue}
    remaining = set(approvals) - existing
    frontier = {qid for qid in remaining
                if set(reviews[qid].get("proposed_direct_prerequisite_quest_ids") or [])
                .issubset(existing)}
    require(len(remaining) == 22 and len(frontier) == 15 and
            len(remaining - frontier) == 7 and
            len(CANDIDATES) == len(set(CANDIDATES)) == len(EXPECTED_UNRESOLVED) ==
            len(UNMODELLED_ACCESS) == 11 and
            set(CANDIDATES).issubset(remaining) and
            "recipe_for_disaster_freeing_sir_amik_varze" in frontier and
            "while_guthix_sleeps" in frontier and
            "recipe_for_disaster_defeating_the_culinaromancer" not in frontier and
            "miniquest_the_fractured_archive" not in frontier,
            "Sixth-frontier dependency inventory changed")

    staged = []
    start_flags = {}
    prerequisite_flags = {}
    quest_points = {}
    quest_point_flags = {}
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
                any(x.get("code") == "INDEPENDENT_SOURCE_VERIFICATION" and
                    x.get("status") == "RESOLVED" for x in r["review_findings"]),
                "Independently verified source changed: " + qid)
        unresolved = tuple(sorted({x["code"] for x in r["review_findings"]
                                   if x.get("status") != "RESOLVED"}))
        require(unresolved == EXPECTED_UNRESOLVED[qid],
                "Unresolved review findings changed: " + qid)
        obs = p.get("observations")
        require(isinstance(obs, dict) and
                isinstance(obs.get("skills"), dict) and
                isinstance(obs.get("prerequisites"), dict),
                "Frozen source observation missing: " + qid)
        sd, pre = obs["skills"], obs["prerequisites"]
        skills, deps = sd.get("skills"), pre.get("direct_candidates")
        require(isinstance(skills, list) and isinstance(deps, list),
                "Frozen direct skills or prerequisites missing: " + qid)
        require(all(type(x) is dict and type(x.get("level")) is int and
                    x.get("boostable") in ("yes", "no", "unknown") and
                    x.get("required_to_start") in ("yes", "no", "unknown")
                    for x in skills),
                "Unexpected skill metadata value: " + qid)
        require(all(x.get("condition_kind") == "NONE_DETECTED" and
                    x.get("needs_condition_review") is False for x in skills)
                if qid not in ("grim_tales", "while_guthix_sleeps") else
                all(x.get("condition_kind") in ("NONE_DETECTED", "CONTEXTUAL_REVIEW") and
                    (x.get("condition_kind") == "CONTEXTUAL_REVIEW") ==
                    (x.get("skill") == "agility" and qid == "grim_tales")
                    for x in skills),
                "Unsupported direct conditional skill: " + qid)
        sids = [x["skill"] for x in skills]
        dids = [x["target_quest_id"] for x in deps]
        require(len(sids) == len(set(sids)) and
                len(dids) == len(set(dids)) and
                set(dids).issubset(existing | {x.quest_id for x in staged}) and
                {x["skill"]: x["level"] for x in skills} ==
                r.get("proposed_direct_skill_requirements") and
                set(dids) == set(r.get("proposed_direct_prerequisite_quest_ids") or []),
                "Parsed skill or prerequisite closure changed: " + qid)
        # Preserve missing/conditional source text as *blocking* metadata.
        ri = sd.get("review_items") or []
        conditional = sd.get("conditional_skill_lines") or []
        nested = pre.get("other_nested_review") or []
        require(not any(pre.get(k) for k in (
                    "direct_review", "mixed_completion_review", "top_level_completion_review")),
                "Unexpected unparsed direct candidate: " + qid)
        if qid == "current_affairs":
            require(len(ri) == 1 and ri[0].get("type") == "UNUSUAL_BOOSTABLE" and
                    "Fishing" in ri[0].get("source_text", "") and
                    not conditional and not nested,
                    "Unspecified Fishing source changed")
        elif qid == "grim_tales":
            require(not ri and len(conditional) == 1 and not nested and
                    "two skill checks" in conditional[0].get("source_text", "") and
                    conditional[0].get("condition_kind") == "CONTEXTUAL_REVIEW" and
                    any(x.get("code") == "AGILITY_TWO_SKILL_CHECKS_VERIFIED" and
                        x.get("status") == "RESOLVED" for x in r["review_findings"]),
                    "Two Agility checks source changed")
        elif qid == "miniquest_the_generals_shadow":
            require(not ri and not conditional and len(nested) == 1 and
                    "Desert Treasure I" in nested[0].get("source_text", ""),
                    "Unparsed started Desert Treasure milestone changed")
        elif qid == "recipe_for_disaster_freeing_sir_amik_varze":
            require(not ri and not conditional and len(nested) == 1 and
                    "Legends' Quest" in nested[0].get("source_text", ""),
                    "Started Legends Quest access changed")
        elif qid == "while_guthix_sleeps":
            require(len(ri) == 1 and ri[0].get("type") == "COMPOUND_SCP" and
                    len(conditional) == 1 and not nested and
                    conditional[0].get("condition_kind") == "COMPOUND_ALTERNATIVE" and
                    all(word in ri[0].get("source_text", "")
                        for word in ("130", "99", "Attack", "Strength")),
                    "Warriors Guild compound alternative changed")
        else:
            require(not ri and not conditional and not nested,
                    "Unexpected source exception: " + qid)
        qps = sd.get("quest_points") or []
        if qid in EXPECTED_QUEST_POINTS:
            required, start = EXPECTED_QUEST_POINTS[qid]
            require(len(qps) == 1 and qps[0].get("level") == required and
                    qps[0].get("required_to_start") == start and
                    qps[0].get("condition_kind") == "NONE_DETECTED",
                    "Quest Points evidence changed: " + qid)
            quest_points[qid] = (required,)
            quest_point_flags[qid] = start
        else:
            require(not qps, "Unexpected Quest Points requirement: " + qid)
            quest_points[qid] = ()
            quest_point_flags[qid] = "unknown"
        start_flags[qid] = {x["skill"]: x["required_to_start"] for x in skills}
        prerequisite_flags[qid] = {x["target_quest_id"]:
                                   "unknown" if x.get("required_to_start") is None else
                                   str(x["required_to_start"]).lower() for x in deps}
        require(all(v in ("yes", "no", "unknown") for v in prerequisite_flags[qid].values()),
                "Unexpected prerequisite start value: " + qid)
        findings[qid] = unresolved
        staged.append(QuestRequirement(
            quest_id=qid, display_name=p["wiki_page_title"],
            direct_skill_requirements={x["skill"]: x["level"] for x in skills},
            direct_skill_boostability={x["skill"]: x["boostable"] for x in skills},
            prerequisite_quest_ids=tuple(dids),
        ))
    preview = catalogue + tuple(staged)
    require(len(preview) == len({x.quest_id for x in preview}) == 201 and
            preview[:190] == catalogue and
            tuple(x.quest_id for x in preview[190:]) == CANDIDATES,
            "Expanded 201-definition preview changed")
    for entry in staged:
        result = resolve_quest_skill_requirements((entry.quest_id,), preview)
        require(entry.quest_id in result.quest_ids and
                set(entry.prerequisite_quest_ids).issubset(result.quest_ids),
                "Parsed prerequisite closure failed: " + entry.quest_id)
        for skill, level in entry.direct_skill_requirements.items():
            require(result.effective_skill_requirements.get(skill, 0) >= level and
                    result.skill_boostability_thresholds.get(skill, {}).get(
                        entry.direct_skill_boostability[skill], 0) >= level,
                    "Source skill requirement lost: " + entry.quest_id)
    require({x.direct_skill_boostability["crafting"] for x in staged
             if x.quest_id == "a_ruff_situation"} == {"unknown"} and
            {x.direct_skill_boostability["fishing"] for x in staged
             if x.quest_id == "current_affairs"} == {"unknown"} and
            {x.direct_skill_boostability["slayer"] for x in staged
             if x.quest_id == "the_curse_of_arrav"} == {"unknown"} and
            any(x.quest_id == "while_guthix_sleeps" and
                x.direct_skill_boostability["firemaking"] == "unknown"
                for x in staged),
            "Unknown boostability converted into claimed yes/no")
    return Phase7SixthFrontierPreview(
        previous_frontier=prev,
        preview_catalogue=preview,
        added_quest_ids=CANDIDATES,
        required_to_start=start_flags,
        prerequisite_start_flags=prerequisite_flags,
        quest_point_requirements=quest_points,
        quest_point_start_flags=quest_point_flags,
        unresolved_findings=findings,
        unmodelled_access=dict(UNMODELLED_ACCESS),
        source_exceptions=dict(SOURCE_EXCEPTIONS),
        activation_authorised=False,
        automatic_eligibility_authorised=False,
    )
