"""Second authorised Phase 6 local quest eligibility correction layer.

Builds on the original, independently protected three-correction layer.
Does not modify historical quest definitions, reviews or activation state.
"""

import hashlib
import json
from dataclasses import replace
from pathlib import Path

from utils.osrs_phase6_curated_corrections import (
    build_phase6_corrected_catalogue,
)

ROOT = Path(__file__).resolve().parents[1]

AUTHORISATION = (
    "data/osrs_phase6_curated_corrections_authorisation_batch02_v1.json"
)
AUTHORISATION_SHA = (
    "e5d4e74f45b8fb9ab8b985262e8d412e97cf45aa5a961c1a48db1503e1fb94c2"
)
INVENTORY_SHA = (
    "eefb6e43c9665236a1b831dab0dc3f38087d66acbbe68a247d6109b78f8abd81"
)
PREVIOUS_AUTHORISATION_SHA = (
    "00b84624d198147da50653400753c421d3e6ee963e903b59e30746ba3d25e8ce"
)

IMMUTABLE_PINS = {
    "data/osrs_requirement_proposals_v1.json":
        "b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416",
    "data/osrs_requirement_reviews_v1.json":
        "bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb",
    "data/osrs_requirement_review_batches_v1.json":
        "f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc",
    "data/osrs_phase6_curated_corrections_authorisation_v1.json":
        PREVIOUS_AUTHORISATION_SHA,
    "utils/osrs_phase6_curated_corrections.py":
        "68f448b4a14862e5a3ea90ad4e3446552ff9361c94af1c94ba04021375fbd4ba",
    "utils/osrs_quest_data.py":
        "238362f39d12381d84e54411f3b923cb9f0a229337932e8fc1e155d8a331d851",
    "scripts/osrs_phase5_authorised_catalogue.py":
        "3400bcd07b023ee44181461ca280ec5a6b7d79d45cf9e26795db4ed1b4f69b42",
}

EXPECTED = {
    "lunar_diplomacy": {
        "revision": 15373056,
        "finding": "CURATED_HERBLORE_REQUIREMENT_OMITTED",
        "old_skills": {
            "defence": 40,
            "firemaking": 49,
            "magic": 65,
            "mining": 60,
            "woodcutting": 55,
            "crafting": 61,
        },
        "old_boosts": {},
        "old_prereqs": [
            "lost_city",
            "rune_mysteries",
            "shilo_village",
            "the_fremennik_trials",
        ],
        "new_skills": {
            "herblore": 5,
            "crafting": 61,
            "defence": 40,
            "firemaking": 49,
            "magic": 65,
            "mining": 60,
            "woodcutting": 55,
        },
        "new_boosts": {
            "herblore": "no",
            "crafting": "no",
            "defence": "no",
            "firemaking": "no",
            "magic": "no",
            "mining": "no",
            "woodcutting": "no",
        },
        "new_prereqs": [
            "lost_city",
            "rune_mysteries",
            "shilo_village",
            "the_fremennik_trials",
        ],
    },
    "a_tail_of_two_cats": {
        "revision": 15364081,
        "finding": "CURATED_DIRECT_PREREQUISITE_REDUNDANCY",
        "old_skills": {},
        "old_boosts": {},
        "old_prereqs": [
            "gertrudes_cat",
            "icthlarins_little_helper",
        ],
        "new_skills": {},
        "new_boosts": {},
        "new_prereqs": ["icthlarins_little_helper"],
    },
}


def require(condition, message):
    if not condition:
        raise ValueError(
            "Phase 6 Batch 2 correction refused: " + message
        )


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def verified_batch02_corrections():
    """Verify independent authorisation against frozen source evidence."""
    for filename, expected_sha in IMMUTABLE_PINS.items():
        require(
            digest((ROOT / filename).read_bytes()) == expected_sha,
            "Protected source changed: " + filename,
        )

    raw = (ROOT / AUTHORISATION).read_bytes()
    require(
        digest(raw) == AUTHORISATION_SHA,
        "Second authorisation fingerprint mismatch",
    )
    record = json.loads(raw.decode("utf-8-sig"))

    require(
        type(record) is dict
        and record.get("schema_version") == 1
        and record.get("purpose")
            == "PHASE6_LOCAL_CURATED_CORRECTION_AUTHORISATION"
        and record.get("authorisation_id")
            == "phase6-curated-corrections-batch02"
        and record.get("authorisation_status") == "GRANTED"
        and record.get("application_status")
            == "AUTHORISED_NOT_APPLIED"
        and record.get("scope")
            == "LOCAL_QUEST_ACCESS_RESOLVER_ONLY"
        and record.get("previous_correction_authorisation_sha256")
            == PREVIOUS_AUTHORISATION_SHA
        and record.get("catalogue_quest_count") == 151
        and record.get("correction_count") == 2,
        "Authorisation identity, status or scope mismatch",
    )

    for flag in (
        "historical_curated_source_modifications_authorised",
        "historical_review_modifications_authorised",
        "independent_requirements_review_approvals_authorised",
        "new_quest_activations_authorised",
        "database_changes_authorised",
        "git_operations_authorised",
        "deployment_authorised",
    ):
        require(
            record.get(flag) is False,
            "Prohibited authorisation scope: " + flag,
        )

    snapshot = record.get("protected_source_sha256")
    require(
        type(snapshot) is dict
        and all(
            snapshot.get(filename) == expected_sha
            for filename, expected_sha in IMMUTABLE_PINS.items()
        ),
        "Original authorisation evidence snapshot mismatch",
    )

    entries = record.get("corrections")
    require(
        type(entries) is list
        and len(entries) == 2
        and digest(canonical(entries))
            == record.get("correction_inventory_sha256")
            == INVENTORY_SHA,
        "Second correction inventory mismatch",
    )

    proposals_raw = json.loads(
        (ROOT / "data/osrs_requirement_proposals_v1.json")
        .read_text(encoding="utf-8-sig")
    )["proposals"]
    reviews_raw = json.loads(
        (ROOT / "data/osrs_requirement_reviews_v1.json")
        .read_text(encoding="utf-8-sig")
    )["reviews"]
    registry_batches = json.loads(
        (ROOT / "data/osrs_requirement_review_batches_v1.json")
        .read_text(encoding="utf-8-sig")
    )["batches"]

    proposals = {item["quest_id"]: item for item in proposals_raw}
    reviews = {item["quest_id"]: item for item in reviews_raw}
    registered = {
        item["quest_id"]: item["review_sha256"]
        for batch in registry_batches
        for item in batch["reviews"]
    }

    require(
        len(proposals_raw) == len(proposals) == 214
        and len(reviews_raw) == len(reviews) == 212
        and len(registered) == 74,
        "Unexpected historical evidence inventory",
    )

    for entry, (qid, spec) in zip(entries, EXPECTED.items()):
        require(
            type(entry) is dict
            and entry.get("quest_id") == qid
            and entry.get("wiki_revision") == spec["revision"]
            and entry.get("historical_review_status") == "PENDING"
            and entry.get("historical_unresolved_finding")
                == spec["finding"]
            and entry.get("independent_review_approved") is False
            and entry.get("scope")
                == "LOCAL_QUEST_ACCESS_RESOLVER_ONLY"
            and entry.get("previous_direct_skill_requirements")
                == spec["old_skills"]
            and entry.get("previous_direct_skill_boostability")
                == spec["old_boosts"]
            and entry.get("previous_direct_prerequisite_quest_ids")
                == spec["old_prereqs"]
            and entry.get("corrected_direct_skill_requirements")
                == spec["new_skills"]
            and entry.get("corrected_direct_skill_boostability")
                == spec["new_boosts"]
            and entry.get("corrected_direct_prerequisite_quest_ids")
                == spec["new_prereqs"],
            "Correction differs from approved specification: " + qid,
        )

        require(
            qid in proposals and qid in reviews and qid in registered,
            "Missing historical review evidence: " + qid,
        )

        review = reviews[qid]
        proposal = proposals[qid]

        require(
            digest(canonical(review))
                == registered[qid]
                == entry.get("original_review_sha256")
            and review["review_status"] == "PENDING"
            and review["activation_status"] == "NOT_ACTIVATED"
            and review["existing_curated_record"] is True
            and review.get("approval") is None,
            "Historical review fingerprint or status changed: " + qid,
        )

        require(
            proposal["requirements_status"] == "FIELD_PRESENT"
            and proposal["wiki_revision"] == review["wiki_revision"]
                == spec["revision"],
            "Frozen Wiki evidence changed: " + qid,
        )

        unresolved = [
            finding["code"]
            for finding in review["review_findings"]
            if finding["status"] != "RESOLVED"
        ]
        require(
            unresolved == [spec["finding"]]
            and bool(review.get("reviewer_evidence_refs"))
            and any(
                finding["code"] == "INDEPENDENT_SOURCE_VERIFICATION"
                and finding["status"] == "RESOLVED"
                for finding in review["review_findings"]
            ),
            "Historical findings or verification changed: " + qid,
        )

        observations = proposal["observations"]
        source_skills = observations["skills"]["skills"]
        source_prereqs = observations[
            "prerequisites"
        ]["direct_candidates"]

        levels = {
            item["skill"]: item["level"]
            for item in source_skills
        }
        boosts = {
            item["skill"]: item["boostable"]
            for item in source_skills
        }
        prereqs = [
            item["target_quest_id"]
            for item in source_prereqs
        ]

        require(
            len(levels) == len(source_skills)
            and levels == spec["new_skills"]
                == review["proposed_direct_skill_requirements"]
            and boosts == spec["new_boosts"]
            and all(
                item["required_to_start"] in ("yes", "no")
                and item["boostable"] in ("yes", "no")
                for item in source_skills
            )
            and len(prereqs) == len(set(prereqs))
            and set(prereqs) == set(spec["new_prereqs"])
                == set(review["proposed_direct_prerequisite_quest_ids"]),
            "Frozen requirements differ from correction: " + qid,
        )

    return EXPECTED


def build_phase6_batch02_corrected_catalogue():
    """Return the 151 quests with exactly five authorised corrections."""
    specifications = verified_batch02_corrections()
    previous = tuple(build_phase6_corrected_catalogue())

    require(
        len(previous) == 151
        and len({quest.quest_id for quest in previous}) == 151,
        "Existing corrected catalogue changed",
    )

    lookup = {quest.quest_id: quest for quest in previous}
    replacements = {}

    for qid, spec in specifications.items():
        require(qid in lookup, "Missing existing quest: " + qid)
        current = lookup[qid]

        require(
            dict(current.direct_skill_requirements)
                == spec["old_skills"]
            and dict(current.direct_skill_boostability)
                == spec["old_boosts"]
            and list(current.prerequisite_quest_ids)
                == spec["old_prereqs"],
            "Existing quest definition differs from authorised baseline: "
            + qid,
        )

        require(
            all(
                prerequisite in lookup
                for prerequisite in spec["new_prereqs"]
            ),
            "Unknown corrected prerequisite: " + qid,
        )

        replacements[qid] = replace(
            current,
            direct_skill_requirements=dict(spec["new_skills"]),
            direct_skill_boostability=dict(spec["new_boosts"]),
            prerequisite_quest_ids=tuple(spec["new_prereqs"]),
        )

    result = tuple(
        replacements.get(quest.quest_id, quest)
        for quest in previous
    )

    require(
        len(result) == 151
        and tuple(quest.quest_id for quest in result)
            == tuple(quest.quest_id for quest in previous)
        and {
            before.quest_id
            for before, after in zip(previous, result)
            if before != after
        } == set(EXPECTED),
        "Unexpected changes to corrected catalogue",
    )

    return result
