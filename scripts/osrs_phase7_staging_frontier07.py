"""Phase 7 seventh-frontier: ten reviewed quests in an OFFLINE PREVIEW ONLY.

Neither this module nor its predecessor preview layers are an eligibility gate.
Source-listed bypassable/conditional skills are kept as explicitly unmeasured
alternatives, NOT misrepresented as universally mandatory skills. Started-quest
milestones, external access, nested parser gaps and unknown flags stay blocked.
A Porcine of Interest is deliberately excluded: its requirements source is
missing, and an empty source must never be interpreted as zero requirements.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from scripts.osrs_phase7_staging_frontier06 import build_phase7_sixth_frontier_preview
from utils.osrs_quest_requirements import (
    QuestRequirement, QuestUnmeasuredCondition,
    resolve_quest_skill_requirements,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PINS = {
    "scripts/osrs_phase7_staging_frontier06.py": "47ddcaa64ee2596ae1f3f8565d72c209e1415f16fa36a2dc8799eb75422696ee",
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
    "enakhras_lament", "miniquest_curse_of_the_empty_lord",
    "my_arms_big_adventure", "rum_deal", "rag_and_bone_man_ii",
    "cabin_fever", "making_friends_with_my_arm", "secrets_of_the_north",
    "the_great_brain_robbery", "desert_treasure_ii_the_fallen_empire",
)

EXPECTED_UNRESOLVED = {
    "enakhras_lament": ("VERIFIED_FIREMAKING_BYPASS_NOT_MODELLED",),
    "miniquest_curse_of_the_empty_lord": (
        "CONDITIONAL_PRAYER_ACCESS_NOT_MODELLED", "STARTED_QUEST_MILESTONES_NOT_MODELLED"),
    "my_arms_big_adventure": ("TAI_BWO_FAVOUR_REQUIREMENT_NOT_MODELLED", "WOODCUTTING_ALTERNATIVE_NOT_MODELLED"),
    "rum_deal": ("FISHING_BYPASS_NOT_MODELLED",),
    "rag_and_bone_man_ii": (
        "DEFENCE_REQUIREMENT_BYPASS_UNMODELLED", "PARTIAL_QUEST_PROGRESSION_NOT_MODELLED",
        "UNCURATED_DIRECT_PREREQUISITE"),
    "cabin_fever": ("SKILL_START_FLAGS_UNSPECIFIED", "UNCURATED_DIRECT_PREREQUISITE_NOT_ACTIVATED"),
    "making_friends_with_my_arm": (
        "CONSTRUCTION_START_FLAG_UNSPECIFIED", "UNCURATED_DIRECT_PREREQUISITES"),
    "secrets_of_the_north": (
        "GENERALS_SHADOW_PARSER_OMISSION", "TRANSITIVE_STARTED_QUEST_MILESTONE",
        "UNCURATED_DIRECT_PREREQUISITES"),
    "the_great_brain_robbery": (
        "SKILL_START_FLAGS_UNSPECIFIED", "UNCURATED_AND_IN_BATCH_PREREQUISITES",
        "WORKSHOP_OR_GRAND_EXCHANGE_ACCESS_NOT_MODELLED"),
    "desert_treasure_ii_the_fallen_empire": (
        "UNCURATED_DIRECT_PREREQUISITES", "UNREVIEWED_MINIQUEST_PARSER_OMISSION"),
}

# Optional/bypassable or conditional requirements are still source claims,
# but they must NEVER be inserted into compulsory effective skill thresholds.
# The frozen original rows are preserved in source_skill_rows and explicit
# QuestUnmeasuredCondition entries, so later implementations can review them.
NONMANDATORY = {
    "enakhras_lament": {"firemaking": (45, "yes", "guess and check")},
    "miniquest_curse_of_the_empty_lord": {"prayer": (31, "no", "Some players")},
    "my_arms_big_adventure": {"woodcutting": (10, "no", "otherwise you will have to kill")},
    "rum_deal": {"fishing": (50, "yes", "Fishing requirement can be bypassed")},
    "rag_and_bone_man_ii": {"defence": (20, "no", "though not necessary")},
}

PARTIAL_QUESTS = {
    "miniquest_curse_of_the_empty_lord": (
        "desert_treasure_i", "the_restless_ghost"),
    "rag_and_bone_man_ii": ("creature_of_fenkenstrain",),
}

# These remain NOT INDEPENDENTLY MEASURED: the preview cannot establish them.
UNMODELLED_ACCESS = {
    "enakhras_lament": (
        "Standard spellbook access unmeasured",
        "45 Firemaking is bypassable by guessing braziers; the route is not verified for the player"),
    "miniquest_curse_of_the_empty_lord": (
        "Started Desert Treasure I and The Restless Ghost, not completed-quest prerequisites",
        "31 Prayer applies to some players for Edgeville Monastery access"),
    "my_arms_big_adventure": (
        "At least 60% Tai Bwo Wannai Cleanup favour before quest start, not measured",
        "Woodcutting 10 may be bypassed using combat options not measured"),
    "rum_deal": (
        "50 Fishing may be bypassed using 5 dropped Karamthulhus, not measured",
        "Combat access to level-150 enemy not measured"),
    "rag_and_bone_man_ii": (
        "20 Defence/mirror shield is not always required",
        "Partial Creature of Fenkenstrain progression not measured",
        "Ability to kill high-level monsters not measured"),
    "cabin_fever": (
        "Rum Deal is preview-only; Agility and Crafting start flags unknown",),
    "making_friends_with_my_arm": (
        "My Arm's Big Adventure and Swan Song are preview-only",
        "Construction quest-start flag unknown"),
    "secrets_of_the_north": (
        "The General's Shadow has unparsed Curse of the Empty Lord / Fight Arena links",
        "Started Desert Treasure I and ring of visibility inherited, not measured",
        "Making Friends with My Arm, Devious Minds and The General's Shadow are preview-only"),
    "the_great_brain_robbery": (
        "Player-owned house workshop and crafting table OR Grand Exchange access unmeasured",
        "Three skill start flags unknown; Cabin Fever and Pirate Pete remain preview-only"),
    "desert_treasure_ii_the_fallen_empire": (
        "His Faithful Servants has unparsed Priest in Peril requirement",
        "Secrets of the North, Enakhra's Lament and Temple of the Eye are preview-only",
        "Started quest and conditional access inherited through other preview-only quests"),
}


def require(ok: bool, detail: str) -> None:
    if not ok:
        raise ValueError("Phase 7 seventh frontier refused: " + detail)


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def load(path: str) -> object:
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


@dataclass(frozen=True)
class Phase7SeventhFrontierPreview:
    previous_frontier: object
    preview_catalogue: tuple[QuestRequirement, ...]
    added_quest_ids: tuple[str, ...]
    source_skill_rows: dict[str, dict[str, tuple[int, str, str]]]
    nonmandatory_skill_routes: dict[str, dict[str, tuple[int, str, str]]]
    required_to_start: dict[str, dict[str, str]]
    prerequisite_start_flags: dict[str, dict[str, str]]
    unresolved_findings: dict[str, tuple[str, ...]]
    unmodelled_access: dict[str, tuple[str, ...]]
    excluded_missing_source: tuple[str, ...] = ("a_porcine_of_interest",)
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


def build_phase7_seventh_frontier_preview() -> Phase7SeventhFrontierPreview:
    """Return 151 live + 50 prior + 10 preview-only = 211, never activated."""
    for name, expected in SOURCE_PINS.items():
        require(sha((ROOT / name).read_bytes()) == expected,
                "Protected input changed: " + name)
    prev = build_phase7_sixth_frontier_preview()
    require(prev.activation_authorised is False and
            prev.automatic_eligibility_authorised is False and
            len(prev.preview_catalogue) == 201 and
            len({x.quest_id for x in prev.preview_catalogue}) == 201 and
            prev.added_quest_ids == (
                "a_ruff_situation", "crab_quest", "current_affairs", "grim_tales",
                "miniquest_the_generals_shadow", "miniquest_vale_totems",
                "the_curse_of_arrav", "recipe_for_disaster_freeing_sir_amik_varze",
                "recipe_for_disaster_defeating_the_culinaromancer",
                "while_guthix_sleeps", "miniquest_the_fractured_archive"),
            "Sixth frontier changed or gained eligibility permission")

    proposals_doc = load("data/osrs_requirement_proposals_v1.json")
    reviews_doc = load("data/osrs_requirement_reviews_v1.json")
    proposals = {x["quest_id"]: x for x in proposals_doc["proposals"]}
    reviews = {x["quest_id"]: x for x in reviews_doc["reviews"]}
    require(len(proposals) == len(proposals_doc["proposals"]) == 214 and
            len(reviews) == len(reviews_doc["reviews"]) == 212,
            "Frozen source catalogue changed")

    registered = {entry["quest_id"]: entry["review_sha256"]
                  for b in load("data/osrs_requirement_review_batches_v1.json")["batches"]
                  for entry in b["reviews"]}
    approved = {}
    for n in range(1, 13):
        b = load(f"data/osrs_phase6_review_approval_batch{n:02d}_v1.json")
        require(b.get("approval_status") == "APPROVED" and
                b.get("activation_authorised") is False and
                b.get("activation_status") == "NOT_ACTIVATED" and
                len(b["approvals"]) == len(b["approved_quest_ids"]),
                "Review-only approval boundary changed")
        for a in b["approvals"]:
            q = a["quest_id"]
            require(q not in approved and q in reviews and q in registered and
                    a["approval"]["scope"] == "REQUIREMENTS_REVIEW_ONLY" and
                    a["original_review_sha256"] == registered[q] ==
                    sha(canonical(reviews[q])),
                    "Review fingerprint mismatch: " + q)
            approved[q] = n
    require(len(approved) == len(registered) == 74,
            "74 reviewed approvals not preserved")

    existing = {x.quest_id for x in prev.preview_catalogue}
    remaining = set(approved) - existing
    require(len(remaining) == 11 and len(CANDIDATES) == len(set(CANDIDATES)) == 10 and
            set(CANDIDATES) == remaining - {"a_porcine_of_interest"} and
            proposals["a_porcine_of_interest"].get("requirements_wikitext") is None and
            "MISSING_FIELD_VERIFICATION_NOT_APPROVED" in {
                x["code"] for x in reviews["a_porcine_of_interest"]["review_findings"]
                if x.get("status") != "RESOLVED"},
            "Remaining inventory or missing-source exclusion changed")

    staged = []
    rows, optional, starts, pre_starts, findings = {}, {}, {}, {}, {}
    for q in CANDIDATES:
        p = proposals[q]
        r = reviews[q]
        require(p.get("wiki_revision") == r.get("wiki_revision") and
                isinstance(p.get("requirements_wikitext"), str) and
                p.get("requirements_wikitext") and
                r.get("review_status") == "PENDING" and
                r.get("activation_status") == "NOT_ACTIVATED" and
                r.get("reviewer_evidence_refs") and
                any(f.get("code") == "INDEPENDENT_SOURCE_VERIFICATION" and
                    f.get("status") == "RESOLVED" for f in r["review_findings"]),
                "Frozen independent source evidence changed: " + q)
        unresolved = tuple(sorted({f["code"] for f in r["review_findings"]
                                   if f.get("status") != "RESOLVED"}))
        require(unresolved == EXPECTED_UNRESOLVED[q],
                "Review blocker codes changed: " + q)
        obs = p.get("observations") or {}
        skill_obs = obs.get("skills") or {}
        pre_obs = obs.get("prerequisites") or {}
        skills = skill_obs.get("skills")
        prereqs = pre_obs.get("direct_candidates")
        require(isinstance(skills, list) and isinstance(prereqs, list),
                "Required source metadata unavailable: " + q)
        require(all(isinstance(s, dict) and isinstance(s.get("skill"), str)
                    and type(s.get("level")) is int and s["level"] >= 1 and
                    s.get("boostable") in ("yes", "no", "unknown") and
                    s.get("required_to_start") in ("yes", "no", "unknown")
                    for s in skills),
                "Unexpected skill metadata: " + q)
        source_rows = {s["skill"]: (s["level"], s["boostable"],
                                     s["required_to_start"]) for s in skills}
        require(len(source_rows) == len(skills) and
                {key: row[0] for key, row in source_rows.items()} ==
                r.get("proposed_direct_skill_requirements"),
                "Frozen direct skill levels changed: " + q)
        source_optional = NONMANDATORY.get(q, {})
        for skill_id, (level, boost, evidence) in source_optional.items():
            require(skill_id in source_rows and
                    source_rows[skill_id][:2] == (level, boost) and
                    evidence.lower() in p["requirements_wikitext"].lower(),
                    "Optional skill/bypass evidence changed: " + q)
        conditional_lines = skill_obs.get("conditional_skill_lines") or []
        if q in ("enakhras_lament", "my_arms_big_adventure", "rum_deal"):
            require(len(conditional_lines) == 1 and
                    conditional_lines[0].get("needs_review") is True,
                    "Optional source skill footnote missing: " + q)
        else:
            require(not conditional_lines,
                    "Unexpected new conditional source skill: " + q)
        require(not skill_obs.get("quest_points") and
                not skill_obs.get("review_items") and
                not any(pre_obs.get(field) for field in (
                    "direct_review", "mixed_completion_review", "top_level_completion_review")),
                "Unrepresented source exception: " + q)

        parsed_deps = [item["target_quest_id"] for item in prereqs]
        require(len(parsed_deps) == len(set(parsed_deps)) and
                set(parsed_deps) == set(r.get("proposed_direct_prerequisite_quest_ids") or []) and
                set(parsed_deps).issubset(existing | {s.quest_id for s in staged}),
                "Prerequisite closure missing in preview: " + q)
        # Additional nested started quest requirements are NOT completed edges.
        nested = pre_obs.get("other_nested_review") or []
        if q == "miniquest_curse_of_the_empty_lord":
            require(len(nested) == 1 and
                    "Started [[Desert Treasure I]] and [[The Restless Ghost]]" in
                    p["requirements_wikitext"],
                    "Started quest evidence changed: " + q)
        elif q == "rag_and_bone_man_ii":
            require(not nested and
                    "Partial completion of [[Creature of Fenkenstrain]]" in
                    p["requirements_wikitext"],
                    "Partial quest evidence changed: " + q)
        elif q == "my_arms_big_adventure":
            require(len(nested) == 1 and "60%" in p["requirements_wikitext"],
                    "Tai Bwo access source changed")
        else:
            require(not nested,
                    "New unparsed partial quest condition detected: " + q)

        src_sha = sha(p["requirements_wikitext"].encode("utf-8"))
        conditions = []
        for sid, (level, boost, evidence) in source_optional.items():
            conditions.append(QuestUnmeasuredCondition(
                quest_id=q,
                condition_id="unmeasured_" + sid + "_alternative",
                condition_kind="ALTERNATIVE_SKILL_OR_NON_SKILL",
                detail=f"{level} {sid} ({boost} boostability) listed in frozen source, but conditional/bypassable; non-skill route and player status not measured",
                source_wikitext_sha256=src_sha,
                alternative_skill_route=(sid, level, boost),
            ))
        for milestone in PARTIAL_QUESTS.get(q, ()):
            conditions.append(QuestUnmeasuredCondition(
                quest_id=q,
                condition_id="unmeasured_started_" + milestone,
                condition_kind="PARTIAL_QUEST_PROGRESSION",
                detail=f"Started/partial {milestone} milestone is not independently measured",
                source_wikitext_sha256=src_sha,
                partial_quest_id=milestone,
            ))
        mandatory = {sid: v[0] for sid, v in source_rows.items()
                     if sid not in source_optional}
        boostability = {sid: v[1] for sid, v in source_rows.items()
                        if sid not in source_optional}
        entry = QuestRequirement(
            quest_id=q, display_name=p["wiki_page_title"],
            direct_skill_requirements=mandatory,
            direct_skill_boostability=boostability,
            prerequisite_quest_ids=tuple(parsed_deps),
            non_skill_conditions=tuple(conditions),
        )
        staged.append(entry)
        rows[q] = source_rows
        optional[q] = dict(source_optional)
        starts[q] = {sid: x[2] for sid, x in source_rows.items()}
        pre_starts[q] = {
            x["target_quest_id"]: (
                "unknown" if x.get("required_to_start") is None else
                str(x["required_to_start"]).lower()) for x in prereqs}
        require(all(v in ("yes", "no", "unknown") for v in pre_starts[q].values()),
                "Unexpected prerequisite start flag: " + q)
        findings[q] = unresolved
    catalogue = tuple(prev.preview_catalogue) + tuple(staged)
    require(len(catalogue) == len({q.quest_id for q in catalogue}) == 211 and
            catalogue[:201] == prev.preview_catalogue and
            tuple(q.quest_id for q in catalogue[201:]) == CANDIDATES,
            "211-definition structural preview changed")
    for entry in staged:
        result = resolve_quest_skill_requirements((entry.quest_id,), catalogue)
        require(entry.quest_id in result.quest_ids and
                set(entry.prerequisite_quest_ids).issubset(result.quest_ids),
                "Prerequisite closure failed: " + entry.quest_id)
        for skill_id, level in entry.direct_skill_requirements.items():
            require(result.effective_skill_requirements.get(skill_id, 0) >= level and
                    result.skill_boostability_thresholds.get(skill_id, {}).get(
                        entry.direct_skill_boostability[skill_id], 0) >= level,
                    "Mandatory skill threshold lost: " + entry.quest_id)
        expected_conditions = len(NONMANDATORY.get(entry.quest_id, {})) + len(
            PARTIAL_QUESTS.get(entry.quest_id, ()))
        require(len(entry.non_skill_conditions) == expected_conditions and
                all(c.planning_policy == "ASSUMED_FOR_PLANNING_ONLY" and
                    c.evidence_status == "NOT_INDEPENDENTLY_MEASURED" for c in entry.non_skill_conditions),
                "Alternative or partial requirement promoted to eligibility: " + entry.quest_id)
    return Phase7SeventhFrontierPreview(
        previous_frontier=prev, preview_catalogue=catalogue,
        added_quest_ids=CANDIDATES, source_skill_rows=rows,
        nonmandatory_skill_routes=optional, required_to_start=starts,
        prerequisite_start_flags=pre_starts, unresolved_findings=findings,
        unmodelled_access=dict(UNMODELLED_ACCESS),
        activation_authorised=False, automatic_eligibility_authorised=False,
    )
