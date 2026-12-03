"""Authorised Phase 6 corrections for local quest eligibility only.

The historical curated catalogue and review records are never modified.
"""
import hashlib
import json
from dataclasses import replace
from pathlib import Path

from scripts.osrs_phase5_authorised_catalogue import (
    build_authorised_phase5_catalogue,
)

ROOT = Path(__file__).resolve().parents[1]
AUTHORISATION = "data/osrs_phase6_curated_corrections_authorisation_v1.json"
AUTHORISATION_SHA = "00b84624d198147da50653400753c421d3e6ee963e903b59e30746ba3d25e8ce"

IMMUTABLE_PINS = {
    "data/osrs_requirement_proposals_v1.json": "b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416",
    "data/osrs_requirement_reviews_v1.json": "bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb",
    "data/osrs_requirement_review_batches_v1.json": "f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc",
    "utils/osrs_quest_data.py": "238362f39d12381d84e54411f3b923cb9f0a229337932e8fc1e155d8a331d851",
    "scripts/osrs_phase5_authorised_catalogue.py": "3400bcd07b023ee44181461ca280ec5a6b7d79d45cf9e26795db4ed1b4f69b42",
}

EXPECTED = {
    "shilo_village": {
        "old_skills": {},
        "old_boosts": {},
        "old_prereqs": ["jungle_potion"],
        "new_skills": {"crafting": 20, "agility": 32},
        "new_boosts": {"crafting": "yes", "agility": "yes"},
        "new_prereqs": ["jungle_potion"],
        "revision": 15350305,
        "approved": False,
        "unresolved": ["CURATED_SKILL_REQUIREMENTS_OMITTED"],
    },
    "client_of_kourend": {
        "old_skills": {},
        "old_boosts": {},
        "old_prereqs": [],
        "new_skills": {},
        "new_boosts": {},
        "new_prereqs": ["x_marks_the_spot"],
        "revision": 15315592,
        "approved": False,
        "unresolved": ["CURATED_DIRECT_PREREQUISITE_OMISSION"],
    },
    "animal_magnetism": {
        "old_skills": {
            "slayer": 18, "crafting": 19,
            "ranged": 30, "woodcutting": 35,
        },
        "old_boosts": {},
        "old_prereqs": [
            "ernest_the_chicken",
            "priest_in_peril",
            "the_restless_ghost",
        ],
        "new_skills": {
            "slayer": 18, "crafting": 19,
            "ranged": 30, "woodcutting": 35,
        },
        "new_boosts": {
            "slayer": "no", "crafting": "no",
            "ranged": "no", "woodcutting": "no",
        },
        "new_prereqs": [
            "ernest_the_chicken",
            "priest_in_peril",
            "the_restless_ghost",
        ],
        "revision": 15365722,
        "approved": True,
        "unresolved": [],
    },
}

def require(condition, message):
    if not condition:
        raise ValueError("Phase 6 correction refused: " + message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False
    ).encode("utf-8")

def verified_corrections():
    for name, expected in IMMUTABLE_PINS.items():
        require(
            digest((ROOT / name).read_bytes()) == expected,
            "Historical source changed: " + name,
        )

    raw = (ROOT / AUTHORISATION).read_bytes()
    require(
        digest(raw) == AUTHORISATION_SHA,
        "Authorisation fingerprint mismatch",
    )
    document = json.loads(raw.decode("utf-8-sig"))

    require(
        type(document) is dict
        and document.get("schema_version") == 1
        and document.get("purpose")
            == "PHASE6_LOCAL_CURATED_CORRECTIONS_AUTHORISATION"
        and document.get("authorisation_status") == "GRANTED"
        and document.get("implementation_status")
            == "AUTHORISED_NOT_APPLIED"
        and document.get("scope")
            == "LOCAL_QUEST_ACCESS_RESOLVER_ONLY",
        "Invalid authorisation scope or status",
    )

    for name in (
        "historical_curated_source_modifications_authorised",
        "historical_review_modifications_authorised",
        "new_quest_activations_authorised",
        "database_modifications_authorised",
        "git_operations_authorised",
        "deployment_authorised",
    ):
        require(document.get(name) is False, "Prohibited scope: " + name)

    require(
        document.get("authorised_correction_ids") == list(EXPECTED),
        "Unexpected correction identities",
    )
    corrections = document.get("corrections")
    require(
        type(corrections) is list and len(corrections) == 3,
        "Unexpected correction inventory",
    )
    require(
        digest(canonical(corrections))
            == document.get("correction_inventory_sha256")
            == "3ffc48433c287caffb49fb64a3d5d5f650b5fe9f233a98a553d756f72f21d32f",
        "Correction inventory mismatch",
    )

    for entry, (qid, spec) in zip(corrections, EXPECTED.items()):
        require(type(entry) is dict, "Invalid correction entry")
        require(
            entry.get("quest_id") == qid
            and entry.get("wiki_revision") == spec["revision"]
            and entry.get("historical_review_status") == "PENDING"
            and entry.get("independent_review_approved") is spec["approved"]
            and entry.get("unresolved_finding_codes") == spec["unresolved"]
            and entry.get("original_direct_skill_requirements")
                == spec["old_skills"]
            and entry.get("original_direct_skill_boostability")
                == spec["old_boosts"]
            and entry.get("original_direct_prerequisite_quest_ids")
                == spec["old_prereqs"]
            and entry.get("corrected_direct_skill_requirements")
                == spec["new_skills"]
            and entry.get("corrected_direct_skill_boostability")
                == spec["new_boosts"]
            and entry.get("corrected_direct_prerequisite_quest_ids")
                == spec["new_prereqs"],
            "Correction differs from authorised evidence: " + qid,
        )
        require(
            isinstance(entry.get("original_review_sha256"), str)
            and len(entry["original_review_sha256"]) == 64,
            "Missing original review fingerprint: " + qid,
        )

    return EXPECTED

def build_phase6_corrected_catalogue():
    """Return 151 definitions with only three authorised local corrections."""
    specifications = verified_corrections()
    original = tuple(build_authorised_phase5_catalogue())

    require(
        len(original) == 151
        and len({item.quest_id for item in original}) == 151,
        "Unexpected Phase 5 catalogue",
    )

    lookup = {item.quest_id: item for item in original}
    replacements = {}

    for qid, spec in specifications.items():
        require(qid in lookup, "Missing existing quest: " + qid)
        current = lookup[qid]

        require(
            dict(current.direct_skill_requirements) == spec["old_skills"]
            and dict(current.direct_skill_boostability) == spec["old_boosts"]
            and list(current.prerequisite_quest_ids) == spec["old_prereqs"],
            "Original quest definition changed: " + qid,
        )
        require(
            all(dependency in lookup for dependency in spec["new_prereqs"]),
            "Missing corrected prerequisite: " + qid,
        )

        replacements[qid] = replace(
            current,
            direct_skill_requirements=dict(spec["new_skills"]),
            direct_skill_boostability=dict(spec["new_boosts"]),
            prerequisite_quest_ids=tuple(spec["new_prereqs"]),
        )

    result = tuple(
        replacements.get(item.quest_id, item)
        for item in original
    )

    require(
        len(result) == 151
        and tuple(item.quest_id for item in result)
            == tuple(item.quest_id for item in original),
        "Corrected catalogue identity changed",
    )
    return result
