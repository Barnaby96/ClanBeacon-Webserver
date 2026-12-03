"""Validate the independent Phase 6 requirements-review approvals.

This validator never activates quests or modifies historical reviews.
"""
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "data/osrs_requirement_proposals_v1.json": "b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416",
    "data/osrs_requirement_reviews_v1.json": "bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb",
    "data/osrs_requirement_review_batches_v1.json": "f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc",
    "data/osrs_phase5_activation_record_v1.json": "a263f6955021ef561ce8f3d194b74bf6f68014e5c81e2c7bd828a1201315796e",
}
RECORD_PATH = "data/osrs_phase6_review_approval_batch01_v1.json"
RECORD_SHA = "8704cca96f58efa8bf994c5b9c16bc405019c2a63c707b4f6de3e7419571d59e"
INVENTORY_SHA = "b453e61e7971def7a8fdfb0abf48f5f994193d4fa77f2dbd4e59a78980c43b7c"
APPROVER = "ClanBeacon organiser (explicit approval in ChatGPT)"
IDS = (
    "death_to_the_dorgeshuun",
    "defender_of_varrock",
    "enlightened_journey",
    "grim_tales",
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
)

def require(condition, message):
    if not condition:
        raise ValueError("STOP: " + message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False
    ).encode("utf-8")

def read_pinned(path, expected):
    raw = (ROOT / path).read_bytes()
    require(digest(raw) == expected, "SHA-256 mismatch: " + path)
    return json.loads(raw.decode("utf-8-sig"))

def rows(document, key, count):
    items = document if isinstance(document, list) else document[key]
    require(type(items) is list and len(items) == count, "Unexpected " + key + " count")
    return items

def valid_utc(value):
    require(isinstance(value, str) and value.endswith("Z"), "Invalid UTC timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(parsed.utcoffset() == timedelta(0), "Timestamp is not UTC")

def validate():
    proposals_doc = read_pinned(
        "data/osrs_requirement_proposals_v1.json",
        PINS["data/osrs_requirement_proposals_v1.json"]
    )
    reviews_doc = read_pinned(
        "data/osrs_requirement_reviews_v1.json",
        PINS["data/osrs_requirement_reviews_v1.json"]
    )
    batches_doc = read_pinned(
        "data/osrs_requirement_review_batches_v1.json",
        PINS["data/osrs_requirement_review_batches_v1.json"]
    )
    read_pinned(
        "data/osrs_phase5_activation_record_v1.json",
        PINS["data/osrs_phase5_activation_record_v1.json"]
    )
    document = read_pinned(RECORD_PATH, RECORD_SHA)

    require(type(document) is dict, "Invalid approval document")
    require(set(document) == {
        "schema_version", "purpose", "batch_id",
        "approval_status", "activation_status",
        "recorded_at_utc", "authorised_by",
        "approved_quest_ids", "approval_inventory_sha256",
        "protected_source_sha256", "historical_reviews_modified",
        "historical_batches_modified", "activation_authorised",
        "approvals",
    }, "Unexpected approval document fields")

    require(type(document["schema_version"]) is int
            and document["schema_version"] == 1, "Invalid schema version")
    require(document["purpose"] ==
            "PHASE6_INDEPENDENT_REQUIREMENTS_REVIEW_APPROVAL_BATCH",
            "Invalid approval purpose")
    require(document["batch_id"] == "phase6-review-approval-001",
            "Unexpected batch identity")
    require(document["approval_status"] == "APPROVED",
            "Approval status mismatch")
    require(document["activation_status"] == "NOT_ACTIVATED"
            and document["activation_authorised"] is False,
            "Activation boundary violated")
    require(document["historical_reviews_modified"] is False
            and document["historical_batches_modified"] is False,
            "Historical preservation boundary violated")
    require(document["authorised_by"] == APPROVER,
            "Approver identity mismatch")
    require(document["protected_source_sha256"] == PINS,
            "Protected source inventory mismatch")
    require(document["approved_quest_ids"] == list(IDS),
            "Approved quest list mismatch")
    require(document["approval_inventory_sha256"] == INVENTORY_SHA,
            "Approval inventory fingerprint mismatch")
    valid_utc(document["recorded_at_utc"])

    proposals = {
        item["quest_id"]: item
        for item in rows(proposals_doc, "proposals", 214)
    }
    reviews = {
        item["quest_id"]: item
        for item in rows(reviews_doc, "reviews", 212)
    }
    require(len(proposals) == 214 and len(reviews) == 212,
            "Duplicate proposal or review identity")

    registered = {}
    for batch in rows(batches_doc, "batches", 21):
        for entry in batch["reviews"]:
            quest_id = entry["quest_id"]
            require(quest_id not in registered,
                    "Duplicate review registration: " + quest_id)
            registered[quest_id] = entry["review_sha256"]

    approvals = document["approvals"]
    require(type(approvals) is list and len(approvals) == 14,
            "Unexpected approval count")

    inventory = []
    notes = None

    for index, quest_id in enumerate(IDS):
        entry = approvals[index]
        require(type(entry) is dict and set(entry) == {
            "quest_id", "original_review_sha256",
            "historical_review_status", "approval",
        }, "Unexpected approval entry fields")
        require(entry["quest_id"] == quest_id,
                "Approval order or identity mismatch")
        require(quest_id in proposals and quest_id in reviews
                and quest_id in registered,
                "Missing registered candidate: " + quest_id)

        proposal = proposals[quest_id]
        review = reviews[quest_id]
        fingerprint = digest(canonical(review))

        require(fingerprint == registered[quest_id]
                == entry["original_review_sha256"],
                "Historical review fingerprint mismatch: " + quest_id)
        require(review["review_status"] == "PENDING"
                and review["activation_status"] == "NOT_ACTIVATED"
                and review.get("approval") is None
                and review["existing_curated_record"] is False,
                "Historical review status mismatch: " + quest_id)
        require(entry["historical_review_status"] == "PENDING",
                "Historical status declaration mismatch: " + quest_id)
        require(proposal["requirements_status"] == "FIELD_PRESENT"
                and proposal["wiki_revision"] == review["wiki_revision"],
                "Frozen Wiki evidence mismatch: " + quest_id)

        skills = proposal["observations"]["skills"]["skills"]
        levels = {item["skill"]: item["level"] for item in skills}
        require(len(levels) == len(skills)
                and levels == review["proposed_direct_skill_requirements"],
                "Skill requirements mismatch: " + quest_id)
        require(all(item["boostable"] in ("yes", "no")
                    and item["required_to_start"] in ("yes", "no")
                    for item in skills),
                "Ambiguous frozen skill evidence: " + quest_id)
        require(bool(review.get("reviewer_evidence_refs"))
                and bool(review["review_findings"])
                and all(item["status"] == "RESOLVED"
                        for item in review["review_findings"]),
                "Review evidence is incomplete: " + quest_id)

        approval = entry["approval"]
        require(type(approval) is dict and set(approval) == {
            "scope", "wiki_revision", "approved_by",
            "approved_at_utc", "decision_notes",
        }, "Unexpected approval metadata: " + quest_id)
        require(approval["scope"] == "REQUIREMENTS_REVIEW_ONLY"
                and type(approval["wiki_revision"]) is int
                and approval["wiki_revision"] == proposal["wiki_revision"],
                "Approval scope or revision mismatch: " + quest_id)
        require(approval["approved_by"] == APPROVER
                and approval["approved_at_utc"] == document["recorded_at_utc"],
                "Approval identity or timestamp mismatch: " + quest_id)
        valid_utc(approval["approved_at_utc"])
        require(isinstance(approval["decision_notes"], str)
                and bool(approval["decision_notes"].strip()),
                "Missing decision notes: " + quest_id)
        if notes is None:
            notes = approval["decision_notes"]
        require(approval["decision_notes"] == notes,
                "Inconsistent batch decision notes")

        inventory.append({
            "quest_id": quest_id,
            "wiki_revision": review["wiki_revision"],
            "original_review_sha256": fingerprint,
            "scope": "REQUIREMENTS_REVIEW_ONLY",
        })

    require(digest(canonical(inventory)) == INVENTORY_SHA,
            "Reconstructed approval inventory mismatch")

    validate_batch2(proposals, reviews, registered, document)
    validate_batch3(proposals, reviews, registered, document)
    validate_batch4(proposals, reviews, registered, document)
    from scripts.validate_osrs_phase6_review_batches_05_06 import validate as validate_05_06
    require(validate_05_06() is True, "Batch 5/6 approval validation failed")
    from scripts.validate_osrs_phase6_review_batch07 import validate as validate_07
    require(validate_07() is True, "Batch 7 approval validation failed")
    from scripts.validate_osrs_phase6_review_batch08 import validate as validate_08
    require(validate_08() is True, "Batch 8 approval validation failed")
    from scripts.validate_osrs_phase6_review_batch09 import validate as validate_09
    require(validate_09() is True, "Batch 9 approval validation failed")
    from scripts.validate_osrs_phase6_review_batch10 import validate as validate_10
    require(validate_10() is True, "Batch 10 approval validation failed")
    from scripts.validate_osrs_phase6_review_batch11 import validate as validate_11
    require(validate_11() is True, "Batch 11 approval validation failed")
    from scripts.validate_osrs_phase6_review_batch12 import validate as validate_12
    require(validate_12() is True, "Batch 12 approval validation failed")
    print("PHASE 6 APPROVAL VALIDATION: 14/14 PASS")
    print("Approval record and 4 historical sources: SHA-256 PASS")
    print("Historical reviews and registered batches: PRESERVED")
    print("Effective independent review approvals: 74")
    print("Activation: NOT AUTHORISED")
    return True


BATCH2_PATH = "data/osrs_phase6_review_approval_batch02_v1.json"
BATCH2_SHA = "b149a86c66ddaff2debe9ba33e045fc7220e3c82f20db08b85276cbfe70506a5"
BATCH2_INVENTORY_SHA = "9599764692035695534517cc3df4199d0bfc387f316435f169c68b626cab4b1b"
BATCH2_IDS = ("biohazard", "bone_voyage", "animal_magnetism")

BATCH2_CREATION_PINS = {
    "data/osrs_requirement_proposals_v1.json": PINS["data/osrs_requirement_proposals_v1.json"],
    "data/osrs_requirement_reviews_v1.json": PINS["data/osrs_requirement_reviews_v1.json"],
    "data/osrs_requirement_review_batches_v1.json": PINS["data/osrs_requirement_review_batches_v1.json"],
    "data/osrs_phase6_review_approval_batch01_v1.json": RECORD_SHA,
    "scripts/validate_osrs_phase6_review_approvals.py": "9abffd3f1367fb23ea8e617b02bee070c8b363902540d0c141af1f7fb7f34896",
    "tests/test_osrs_review_batch_registry.py": "89281dba381171af67701e9643da61b04c851ace3dc30869344153bfce39aca5",
    "utils/osrs_quest_data.py": "238362f39d12381d84e54411f3b923cb9f0a229337932e8fc1e155d8a331d851",
}

def validate_batch2(proposals, reviews, registered, batch1):
    """Validate Batch 2 without changing historical review states."""
    record = read_pinned(BATCH2_PATH, BATCH2_SHA)

    require(type(record) is dict and set(record) == {
        "schema_version", "purpose", "batch_id",
        "approval_status", "activation_status",
        "recorded_at_utc", "authorised_by",
        "approved_quest_ids", "approval_inventory_sha256",
        "protected_source_sha256", "historical_reviews_modified",
        "historical_batches_modified", "activation_authorised",
        "approvals",
    }, "Unexpected Batch 2 schema")

    require(
        type(record["schema_version"]) is int
        and record["schema_version"] == 1
        and record["purpose"] == "PHASE6_INDEPENDENT_REQUIREMENTS_REVIEW_APPROVAL_BATCH"
        and record["batch_id"] == "phase6-review-approval-002"
        and record["approval_status"] == "APPROVED"
        and record["activation_status"] == "NOT_ACTIVATED"
        and record["activation_authorised"] is False
        and record["historical_reviews_modified"] is False
        and record["historical_batches_modified"] is False,
        "Invalid Batch 2 approval or activation boundary"
    )

    require(record["authorised_by"] == APPROVER, "Batch 2 approver mismatch")
    require(record["approved_quest_ids"] == list(BATCH2_IDS), "Batch 2 quest list mismatch")
    require(record["approval_inventory_sha256"] == BATCH2_INVENTORY_SHA,
            "Batch 2 inventory fingerprint mismatch")
    require(record["protected_source_sha256"] == BATCH2_CREATION_PINS,
            "Batch 2 creation snapshot mismatch")
    valid_utc(record["recorded_at_utc"])

    # The old validator fingerprint is creation-time evidence.
    # The amended validator cannot simultaneously retain its old SHA-256.
    for filename, expected in BATCH2_CREATION_PINS.items():
        if filename == "scripts/validate_osrs_phase6_review_approvals.py":
            continue
        require(
            historical_or_authorised_successor(filename, expected),
            "Batch 2 protected dependency changed: " + filename
        )

    require(
        not set(BATCH2_IDS).intersection(batch1["approved_quest_ids"]),
        "Duplicate approval across Phase 6 batches"
    )

    entries = record["approvals"]
    require(type(entries) is list and len(entries) == 3,
            "Unexpected Batch 2 approval count")

    inventory = []

    for index, quest_id in enumerate(BATCH2_IDS):
        entry = entries[index]
        require(type(entry) is dict and set(entry) == {
            "quest_id", "original_review_sha256",
            "historical_review_status", "approval",
        }, "Invalid Batch 2 entry structure")

        require(entry["quest_id"] == quest_id, "Batch 2 quest order mismatch")
        require(quest_id in proposals and quest_id in reviews
                and quest_id in registered,
                "Missing Batch 2 proposal or review")

        proposal = proposals[quest_id]
        review = reviews[quest_id]
        fingerprint = digest(canonical(review))

        require(
            fingerprint == registered[quest_id] == entry["original_review_sha256"],
            "Batch 2 registered fingerprint mismatch: " + quest_id
        )
        require(
            review["review_status"] == "PENDING"
            and review["activation_status"] == "NOT_ACTIVATED"
            and review["existing_curated_record"] is True
            and review.get("approval") is None
            and entry["historical_review_status"] == "PENDING",
            "Batch 2 historical state mismatch: " + quest_id
        )
        require(
            proposal["requirements_status"] == "FIELD_PRESENT"
            and proposal["wiki_revision"] == review["wiki_revision"],
            "Batch 2 frozen source mismatch: " + quest_id
        )

        observations = proposal["observations"]
        skills = observations["skills"]["skills"]
        prerequisites = observations["prerequisites"]["direct_candidates"]

        levels = {item["skill"]: item["level"] for item in skills}
        proposed_prerequisites = [
            item["target_quest_id"] for item in prerequisites
        ]
        reviewed_prerequisites = review["proposed_direct_prerequisite_quest_ids"]

        require(
            len(levels) == len(skills)
            and levels == review["proposed_direct_skill_requirements"]
            and len(proposed_prerequisites) == len(set(proposed_prerequisites))
            and set(proposed_prerequisites) == set(reviewed_prerequisites)
            and len(reviewed_prerequisites) == len(set(reviewed_prerequisites)),
            "Batch 2 requirements mismatch: " + quest_id
        )
        require(
            all(item["boostable"] in ("yes", "no")
                and item["required_to_start"] in ("yes", "no")
                for item in skills),
            "Batch 2 ambiguous skill metadata: " + quest_id
        )
        require(
            bool(review.get("reviewer_evidence_refs"))
            and bool(review.get("review_findings"))
            and all(item.get("status") == "RESOLVED"
                    for item in review["review_findings"]),
            "Batch 2 incomplete reviewer evidence: " + quest_id
        )

        approval = entry["approval"]
        require(type(approval) is dict and set(approval) == {
            "scope", "wiki_revision", "approved_by",
            "approved_at_utc", "decision_notes",
        }, "Invalid Batch 2 approval metadata")

        require(
            approval["scope"] == "REQUIREMENTS_REVIEW_ONLY"
            and type(approval["wiki_revision"]) is int
            and approval["wiki_revision"] == proposal["wiki_revision"]
            and approval["approved_by"] == APPROVER
            and approval["approved_at_utc"] == record["recorded_at_utc"]
            and isinstance(approval["decision_notes"], str)
            and bool(approval["decision_notes"].strip()),
            "Invalid Batch 2 approval decision: " + quest_id
        )
        valid_utc(approval["approved_at_utc"])

        if quest_id == "animal_magnetism":
            require(
                levels == {
                    "slayer": 18, "crafting": 19,
                    "ranged": 30, "woodcutting": 35,
                }
                and all(item["boostable"] == "no" for item in skills)
                and "OUTSTANDING CURATED RECONCILIATION"
                    in approval["decision_notes"],
                "Animal Magnetism correction boundary not preserved"
            )

        inventory.append({
            "quest_id": quest_id,
            "wiki_revision": review["wiki_revision"],
            "original_review_sha256": fingerprint,
            "scope": "REQUIREMENTS_REVIEW_ONLY",
        })

    require(
        digest(canonical(inventory)) == BATCH2_INVENTORY_SHA,
        "Batch 2 reconstructed inventory mismatch"
    )

    print("PHASE 6 BATCH 2 VALIDATION: 3/3 PASS")
    print("Batch 2 record and historical review fingerprints: PASS")
    print("Animal Magnetism curated correction: OUTSTANDING")
    return True

BATCH3_PATH = "data/osrs_phase6_review_approval_batch03_v1.json"
BATCH3_SHA = "da2dc2a76fbc4f677ca2de5ef9fd23b90a9f99dc92bf5f8e2d3ec576579b0fae"
BATCH3_INVENTORY_SHA = "e8e299dc366f90003c95fac66be6339d03b59c820dd61754342b9c3996b752da"

BATCH3_EXPECTED = {
    "shilo_village": {
        "revision": 15350305,
        "finding": "CURATED_SKILL_REQUIREMENTS_OMITTED",
        "skills": {"crafting": 20, "agility": 32},
        "boosts": {"crafting": "yes", "agility": "yes"},
        "prerequisites": ["jungle_potion"],
    },
    "client_of_kourend": {
        "revision": 15315592,
        "finding": "CURATED_DIRECT_PREREQUISITE_OMISSION",
        "skills": {},
        "boosts": {},
        "prerequisites": ["x_marks_the_spot"],
    },
}

BATCH3_CREATION_PINS = {
    "data/osrs_requirement_proposals_v1.json": PINS["data/osrs_requirement_proposals_v1.json"],
    "data/osrs_requirement_reviews_v1.json": PINS["data/osrs_requirement_reviews_v1.json"],
    "data/osrs_requirement_review_batches_v1.json": PINS["data/osrs_requirement_review_batches_v1.json"],
    "data/osrs_phase6_review_approval_batch01_v1.json": RECORD_SHA,
    "data/osrs_phase6_review_approval_batch02_v1.json": BATCH2_SHA,
    "data/osrs_phase6_curated_corrections_authorisation_v1.json": "00b84624d198147da50653400753c421d3e6ee963e903b59e30746ba3d25e8ce",
    "utils/osrs_phase6_curated_corrections.py": "68f448b4a14862e5a3ea90ad4e3446552ff9361c94af1c94ba04021375fbd4ba",
    "utils/osrs_phase5_quest_resolver.py": "544be08338813e48af3a3d718b7dd0cff590201716c6a379ea639b1e5136777e",
    "tests/test_osrs_content_access.py": "270c462d4fea0b90075636e9f3c56699bc06991c69657a2e0606a34354dee7d7",
    "scripts/validate_osrs_phase6_review_approvals.py": "58ba8d9bb0d9bb976d7ad95382d324b9d8a9704dd55c0fa630b4122d3134a1af",
}


PHASE6_BATCH02_OLD_RESOLVER_SHA = (
    "544be08338813e48af3a3d718b7dd0cff590201716c6a379ea639b1e5136777e"
)
PHASE6_BATCH02_NEW_RESOLVER_SHA = (
    "f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c"
)
PHASE6_BATCH02_MODULE_SHA = (
    "184ba126ea28cac699cbc03090d21f086fb5d0b93c0d6026a2880178a5803e07"
)
PHASE6_BATCH02_AUTHORISATION_SHA = (
    "e5d4e74f45b8fb9ab8b985262e8d412e97cf45aa5a961c1a48db1503e1fb94c2"
)


def historical_or_authorised_successor(filename, expected):
    """Accept the pinned historical snapshot or exact authorised successor."""
    actual = digest((ROOT / filename).read_bytes())

    if actual == expected:
        return True

    if not (
        filename == "utils/osrs_phase5_quest_resolver.py"
        and expected == PHASE6_BATCH02_OLD_RESOLVER_SHA
        and actual == PHASE6_BATCH02_NEW_RESOLVER_SHA
    ):
        return False

    module_path = (
        ROOT / "utils/osrs_phase6_curated_corrections_batch02.py"
    )
    authorisation_path = (
        ROOT /
        "data/osrs_phase6_curated_corrections_authorisation_batch02_v1.json"
    )

    return (
        digest(module_path.read_bytes()) == PHASE6_BATCH02_MODULE_SHA
        and digest(authorisation_path.read_bytes())
            == PHASE6_BATCH02_AUTHORISATION_SHA
    )


def validate_batch3(proposals, reviews, registered, batch1):
    """Validate independent reconciliation and approvals without activation."""
    record = read_pinned(BATCH3_PATH, BATCH3_SHA)

    require(type(record) is dict and set(record) == {
        "schema_version", "purpose", "batch_id",
        "approval_status", "activation_status",
        "recorded_at_utc", "authorised_by",
        "approved_quest_ids", "approval_inventory_sha256",
        "protected_source_sha256", "reconciliation_evidence",
        "historical_reviews_modified", "historical_batches_modified",
        "activation_authorised", "approvals",
    }, "Unexpected Batch 3 schema")

    require(
        type(record["schema_version"]) is int
        and record["schema_version"] == 1
        and record["purpose"] == "PHASE6_INDEPENDENT_REQUIREMENTS_REVIEW_APPROVAL_BATCH"
        and record["batch_id"] == "phase6-review-approval-003"
        and record["approval_status"] == "APPROVED"
        and record["activation_status"] == "NOT_ACTIVATED"
        and record["activation_authorised"] is False
        and record["historical_reviews_modified"] is False
        and record["historical_batches_modified"] is False,
        "Batch 3 scope or activation boundary violated"
    )

    ids = list(BATCH3_EXPECTED)
    require(record["authorised_by"] == APPROVER, "Batch 3 approver mismatch")
    require(record["approved_quest_ids"] == ids, "Batch 3 quest list mismatch")
    require(
        record["approval_inventory_sha256"] == BATCH3_INVENTORY_SHA,
        "Batch 3 inventory fingerprint mismatch"
    )
    require(
        record["protected_source_sha256"] == BATCH3_CREATION_PINS,
        "Batch 3 creation snapshot mismatch"
    )
    valid_utc(record["recorded_at_utc"])

    # The validator's original fingerprint is historical creation evidence.
    # All other protected inputs must still match their recorded snapshots.
    for filename, expected in BATCH3_CREATION_PINS.items():
        if filename == "scripts/validate_osrs_phase6_review_approvals.py":
            continue
        require(
            historical_or_authorised_successor(filename, expected),
            "Batch 3 protected dependency changed: " + filename
        )

    previous = read_pinned(BATCH2_PATH, BATCH2_SHA)
    earlier_ids = (
        batch1["approved_quest_ids"] + previous["approved_quest_ids"]
    )

    require(
        len(earlier_ids) == len(set(earlier_ids)) == 17
        and not set(ids).intersection(earlier_ids),
        "Duplicate or unexpected Phase 6 approval identity"
    )

    authorisation = read_pinned(
        "data/osrs_phase6_curated_corrections_authorisation_v1.json",
        BATCH3_CREATION_PINS[
            "data/osrs_phase6_curated_corrections_authorisation_v1.json"
        ]
    )

    require(
        authorisation["authorisation_status"] == "GRANTED"
        and authorisation["scope"] == "LOCAL_QUEST_ACCESS_RESOLVER_ONLY"
        and authorisation["historical_review_modifications_authorised"] is False
        and authorisation["historical_curated_source_modifications_authorised"] is False
        and authorisation["new_quest_activations_authorised"] is False,
        "Correction authorisation boundary violated"
    )

    correction_list = authorisation["corrections"]
    require(
        type(correction_list) is list
        and len(correction_list) == 3
        and digest(canonical(correction_list))
            == authorisation["correction_inventory_sha256"]
            == "3ffc48433c287caffb49fb64a3d5d5f650b5fe9f233a98a553d756f72f21d32f",
        "Correction inventory integrity failed"
    )

    corrections = {
        item["quest_id"]: item for item in correction_list
    }
    require(len(corrections) == 3, "Duplicate correction identity")

    evidence = record["reconciliation_evidence"]
    require(type(evidence) is dict and evidence == {
        "correction_authorisation_sha256": BATCH3_CREATION_PINS[
            "data/osrs_phase6_curated_corrections_authorisation_v1.json"
        ],
        "correction_inventory_sha256":
            authorisation["correction_inventory_sha256"],
        "corrected_resolver_snapshot_sha256": BATCH3_CREATION_PINS[
            "utils/osrs_phase5_quest_resolver.py"
        ],
        "permanent_regression_snapshot_sha256": BATCH3_CREATION_PINS[
            "tests/test_osrs_content_access.py"
        ],
        "regression_checkpoint": "STEP_280_480_1142_OF_1142_PASS",
    }, "Batch 3 reconciliation evidence mismatch")

    entries = record["approvals"]
    require(
        type(entries) is list and len(entries) == 2,
        "Unexpected Batch 3 approval count"
    )

    inventory = []

    for index, (qid, spec) in enumerate(BATCH3_EXPECTED.items()):
        entry = entries[index]

        require(type(entry) is dict and set(entry) == {
            "quest_id", "original_review_sha256",
            "historical_review_status",
            "historical_unresolved_finding",
            "reconciliation_status",
            "correction_authorisation_sha256",
            "approval",
        }, "Unexpected Batch 3 entry fields")

        require(
            entry["quest_id"] == qid
            and qid in proposals
            and qid in reviews
            and qid in registered
            and qid in corrections,
            "Missing or reordered Batch 3 candidate"
        )

        proposal = proposals[qid]
        review = reviews[qid]
        correction = corrections[qid]
        fingerprint = digest(canonical(review))

        require(
            fingerprint == registered[qid]
            == entry["original_review_sha256"]
            == correction["original_review_sha256"],
            "Original review fingerprint mismatch: " + qid
        )

        require(
            review["review_status"] == "PENDING"
            and review["activation_status"] == "NOT_ACTIVATED"
            and review["existing_curated_record"] is True
            and review.get("approval") is None
            and entry["historical_review_status"] == "PENDING"
            and correction["independent_review_approved"] is False,
            "Historical review state mismatch: " + qid
        )

        require(
            proposal["requirements_status"] == "FIELD_PRESENT"
            and type(proposal["wiki_revision"]) is int
            and proposal["wiki_revision"] == review["wiki_revision"]
            == correction["wiki_revision"] == spec["revision"],
            "Frozen Wiki evidence mismatch: " + qid
        )

        observations = proposal["observations"]
        skills = observations["skills"]["skills"]
        prerequisites = observations["prerequisites"]["direct_candidates"]

        levels = {item["skill"]: item["level"] for item in skills}
        boosts = {item["skill"]: item["boostable"] for item in skills}
        direct = [item["target_quest_id"] for item in prerequisites]
        reviewed = review["proposed_direct_prerequisite_quest_ids"]

        require(
            len(levels) == len(skills)
            and levels == spec["skills"]
            == review["proposed_direct_skill_requirements"]
            and boosts == spec["boosts"]
            and all(item["boostable"] in ("yes", "no")
                    and item["required_to_start"] in ("yes", "no")
                    for item in skills),
            "Batch 3 skill evidence mismatch: " + qid
        )

        require(
            len(direct) == len(set(direct))
            and len(reviewed) == len(set(reviewed))
            and set(direct) == set(reviewed)
            == set(spec["prerequisites"]),
            "Batch 3 prerequisite evidence mismatch: " + qid
        )

        findings = review["review_findings"]
        unresolved = sorted(
            finding["code"] for finding in findings
            if finding["status"] != "RESOLVED"
        )

        require(
            unresolved == [spec["finding"]]
            and bool(review.get("reviewer_evidence_refs"))
            and any(
                finding["code"] == "INDEPENDENT_SOURCE_VERIFICATION"
                and finding["status"] == "RESOLVED"
                for finding in findings
            ),
            "Unreconciled source evidence: " + qid
        )

        require(
            entry["historical_unresolved_finding"] == spec["finding"]
            and entry["reconciliation_status"] == "INDEPENDENTLY_RECONCILED"
            and entry["correction_authorisation_sha256"]
                == evidence["correction_authorisation_sha256"],
            "Reconciliation declaration mismatch: " + qid
        )

        require(
            correction["unresolved_finding_codes"] == unresolved
            and correction["corrected_direct_skill_requirements"]
                == spec["skills"]
            and correction["corrected_direct_skill_boostability"]
                == spec["boosts"]
            and correction["corrected_direct_prerequisite_quest_ids"]
                == spec["prerequisites"],
            "Authorised correction differs from reviewed evidence: " + qid
        )

        approval = entry["approval"]
        require(type(approval) is dict and set(approval) == {
            "scope", "wiki_revision", "approved_by",
            "approved_at_utc", "decision_notes",
        }, "Unexpected Batch 3 approval metadata")

        require(
            approval["scope"] == "REQUIREMENTS_REVIEW_ONLY"
            and type(approval["wiki_revision"]) is int
            and approval["wiki_revision"] == spec["revision"]
            and approval["approved_by"] == APPROVER
            and approval["approved_at_utc"] == record["recorded_at_utc"]
            and isinstance(approval["decision_notes"], str)
            and spec["finding"] in approval["decision_notes"]
            and "Step 280.480" in approval["decision_notes"],
            "Invalid Batch 3 approval decision: " + qid
        )
        valid_utc(approval["approved_at_utc"])

        inventory.append({
            "quest_id": qid,
            "wiki_revision": spec["revision"],
            "original_review_sha256": fingerprint,
            "scope": "REQUIREMENTS_REVIEW_ONLY",
        })

    require(
        digest(canonical(inventory)) == BATCH3_INVENTORY_SHA,
        "Reconstructed Batch 3 inventory mismatch"
    )

    from utils.osrs_phase5_quest_resolver import (
        get_phase5_curated_quest_requirements,
        resolve_phase5_curated_quest_skill_requirements,
    )
    from utils.osrs_phase6_curated_corrections import (
        build_phase6_corrected_catalogue,
    )

    historical = {
        q.quest_id: q
        for q in get_phase5_curated_quest_requirements()
    }
    corrected = {
        q.quest_id: q
        for q in build_phase6_corrected_catalogue()
    }

    require(
        len(historical) == len(corrected) == 151
        and set(historical) == set(corrected),
        "Effective correction catalogue inventory mismatch"
    )

    modified = {
        qid for qid in historical
        if historical[qid] != corrected[qid]
    }
    require(
        modified == {
            "shilo_village", "client_of_kourend", "animal_magnetism"
        },
        "Additional or missing local corrections"
    )

    for qid, spec in BATCH3_EXPECTED.items():
        quest = corrected[qid]
        require(
            dict(quest.direct_skill_requirements) == spec["skills"]
            and dict(quest.direct_skill_boostability) == spec["boosts"]
            and list(quest.prerequisite_quest_ids) == spec["prerequisites"],
            "Effective local correction mismatch: " + qid
        )

    shilo = resolve_phase5_curated_quest_skill_requirements(
        ("shilo_village",)
    )
    require(
        shilo.effective_skill_requirements.get("crafting", 0) >= 20
        and shilo.effective_skill_requirements.get("agility", 0) >= 32
        and shilo.skill_boostability_thresholds.get(
            "crafting", {}
        ).get("yes", 0) >= 20
        and shilo.skill_boostability_thresholds.get(
            "agility", {}
        ).get("yes", 0) >= 32,
        "Shilo Village effective eligibility correction missing"
    )

    kourend = resolve_phase5_curated_quest_skill_requirements(
        ("client_of_kourend",)
    )
    require(
        "x_marks_the_spot" in kourend.quest_ids,
        "Client of Kourend effective prerequisite correction missing"
    )

    print("PHASE 6 BATCH 3 VALIDATION: 2/2 PASS")
    print("Independent reconciliation and historical evidence: PASS")
    print("Effective Shilo Village and Client of Kourend corrections: PASS")
    print("Original historical reviews: PRESERVED")
    return True

BATCH4_PATH = "data/osrs_phase6_review_approval_batch04_v1.json"
BATCH4_SHA = "3fff93b5ea97cc0a4bac1ee2a32b9bcec447eaffa5afbdc2ba614613a3572598"
BATCH4_INVENTORY_SHA = "0100f9158f94ebc6dea7784f80ca272f5dbcabf292b2173a3a4b31cc7ea5beb2"

BATCH4_EXPECTED = {
    "a_kingdom_divided": {
        "wiki_revision": 15380978,
        "closure_count": 8,
        "independent_ancestors": ["client_of_kourend"],
    },
    "swan_song": {
        "wiki_revision": 15377580,
        "closure_count": 9,
        "independent_ancestors": ["shilo_village"],
    },
}

BATCH4_CREATION_PINS = {
    "data/osrs_requirement_proposals_v1.json": "b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416",
    "data/osrs_requirement_reviews_v1.json": "bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb",
    "data/osrs_requirement_review_batches_v1.json": "f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc",
    "data/osrs_phase6_review_approval_batch01_v1.json": "8704cca96f58efa8bf994c5b9c16bc405019c2a63c707b4f6de3e7419571d59e",
    "data/osrs_phase6_review_approval_batch02_v1.json": "b149a86c66ddaff2debe9ba33e045fc7220e3c82f20db08b85276cbfe70506a5",
    "data/osrs_phase6_review_approval_batch03_v1.json": "da2dc2a76fbc4f677ca2de5ef9fd23b90a9f99dc92bf5f8e2d3ec576579b0fae",
    "data/osrs_phase5_activation_record_v1.json": "a263f6955021ef561ce8f3d194b74bf6f68014e5c81e2c7bd828a1201315796e",
    "data/osrs_phase6_curated_corrections_authorisation_v1.json": "00b84624d198147da50653400753c421d3e6ee963e903b59e30746ba3d25e8ce",
    "utils/osrs_quest_data.py": "238362f39d12381d84e54411f3b923cb9f0a229337932e8fc1e155d8a331d851",
    "utils/osrs_phase5_quest_resolver.py": "544be08338813e48af3a3d718b7dd0cff590201716c6a379ea639b1e5136777e",
    "utils/osrs_phase6_curated_corrections.py": "68f448b4a14862e5a3ea90ad4e3446552ff9361c94af1c94ba04021375fbd4ba",
    "scripts/validate_osrs_phase6_review_approvals.py": "db967d77108d0be81fb59733f8fb9fa1b283869839e288c301c3a32fd5501995",
    "tests/test_osrs_content_access.py": "270c462d4fea0b90075636e9f3c56699bc06991c69657a2e0606a34354dee7d7",
}


def validate_batch4(proposals, reviews, registered, batch1):
    """Validate Phase 6 Batch 4 without changing activation state."""
    record = read_pinned(BATCH4_PATH, BATCH4_SHA)

    require(
        type(record) is dict and set(record) == {
            "schema_version", "purpose", "batch_id",
            "approval_status", "activation_status",
            "recorded_at_utc", "authorised_by",
            "approved_quest_ids", "approval_inventory_sha256",
            "previous_approval_batches", "protected_source_sha256",
            "historical_reviews_modified", "historical_batches_modified",
            "activation_authorised", "approvals",
        },
        "Unexpected Batch 4 schema"
    )

    require(
        type(record["schema_version"]) is int
        and record["schema_version"] == 1
        and record["purpose"]
            == "PHASE6_INDEPENDENT_REQUIREMENTS_REVIEW_APPROVAL_BATCH"
        and record["batch_id"] == "phase6-review-approval-004"
        and record["approval_status"] == "APPROVED"
        and record["activation_status"] == "NOT_ACTIVATED"
        and record["activation_authorised"] is False
        and record["historical_reviews_modified"] is False
        and record["historical_batches_modified"] is False,
        "Batch 4 approval or activation boundary violated"
    )

    require(
        record["authorised_by"] == APPROVER
        and record["approved_quest_ids"] == list(BATCH4_EXPECTED)
        and record["approval_inventory_sha256"] == BATCH4_INVENTORY_SHA
        and record["protected_source_sha256"] == BATCH4_CREATION_PINS,
        "Batch 4 identity or evidence snapshot mismatch"
    )

    valid_utc(record["recorded_at_utc"])

    # The validator snapshot refers to its version at approval time.
    # Do not compare that historical snapshot with the updated validator.
    for filename, expected in BATCH4_CREATION_PINS.items():
        if filename == "scripts/validate_osrs_phase6_review_approvals.py":
            continue
        require(
            historical_or_authorised_successor(filename, expected),
            "Protected Batch 4 dependency changed: " + filename
        )

    previous = []
    earlier_approvals = set()

    for number, expected_count, expected_sha in (
        (1, 14, RECORD_SHA),
        (2, 3, BATCH2_SHA),
        (3, 2, BATCH3_SHA),
    ):
        filename = (
            f"data/osrs_phase6_review_approval_batch{number:02d}_v1.json"
        )
        batch = read_pinned(filename, expected_sha)
        ids = batch["approved_quest_ids"]

        require(
            len(ids) == len(set(ids)) == expected_count
            and not earlier_approvals.intersection(ids)
            and batch["approval_status"] == "APPROVED"
            and batch["activation_status"] == "NOT_ACTIVATED"
            and batch["activation_authorised"] is False,
            "Invalid preceding Phase 6 approval batch"
        )

        earlier_approvals.update(ids)

        previous.append({
            "batch_id": batch["batch_id"],
            "record_sha256": expected_sha,
            "approved_quest_count": expected_count,
        })

    require(
        record["previous_approval_batches"] == previous
        and len(earlier_approvals) == 19
        and not earlier_approvals.intersection(BATCH4_EXPECTED),
        "Batch 4 preceding approval chain mismatch"
    )

    require(
        len(reviews) == 212
        and len(proposals) == 214
        and len(registered) == 74,
        "Historical review inventory mismatch"
    )

    historical_approved = {
        qid for qid, review in reviews.items()
        if review["review_status"] == "APPROVED"
    }
    historical_pending = {
        qid for qid, review in reviews.items()
        if review["review_status"] == "PENDING"
    }

    require(
        len(historical_approved) == 138
        and len(historical_pending) == 74
        and set(registered) == historical_pending
        and historical_approved.isdisjoint(historical_pending)
        and historical_approved | historical_pending == set(reviews),
        "Historical approved/pending partition mismatch"
    )

    for qid, expected_sha in registered.items():
        require(
            digest(canonical(reviews[qid])) == expected_sha,
            "Historical pending-review fingerprint mismatch: " + qid
        )

    require(
        earlier_approvals.issubset(historical_pending)
        and set(BATCH4_EXPECTED).issubset(historical_pending),
        "Attempt to independently approve a historically approved review"
    )

    def trace_prerequisites(root):
        visited = set()
        active = set()
        independently_approved = set()

        def visit(qid):
            require(qid not in active, "Prerequisite cycle: " + qid)

            if qid in visited:
                return

            require(
                qid in reviews,
                "Missing prerequisite review: " + qid
            )

            review = reviews[qid]
            status = review["review_status"]

            if status == "PENDING":
                require(
                    qid in registered
                    and digest(canonical(review)) == registered[qid],
                    "Pending prerequisite fingerprint mismatch: " + qid
                )
            else:
                require(
                    status == "APPROVED" and qid in historical_approved,
                    "Invalid historical prerequisite status: " + qid
                )

            if qid != root and status == "PENDING":
                require(
                    qid in earlier_approvals,
                    "Unapproved prerequisite: " + qid
                )
                independently_approved.add(qid)

            parents = review.get(
                "proposed_direct_prerequisite_quest_ids"
            )

            require(
                isinstance(parents, list)
                and len(parents) == len(set(parents)),
                "Invalid prerequisite list: " + qid
            )

            active.add(qid)

            for parent in parents:
                visit(parent)

            active.remove(qid)
            visited.add(qid)

        visit(root)
        return visited, sorted(independently_approved)

    entries = record["approvals"]

    require(
        type(entries) is list and len(entries) == 2,
        "Unexpected Batch 4 approval count"
    )

    inventory = []

    for index, (qid, spec) in enumerate(BATCH4_EXPECTED.items()):
        entry = entries[index]

        require(type(entry) is dict and set(entry) == {
            "quest_id", "original_review_sha256",
            "historical_review_status", "historical_activation_status",
            "prerequisite_closure_count",
            "independently_approved_ancestors",
            "reviewed_direct_prerequisite_quest_ids",
            "reviewed_direct_skill_requirements",
            "reviewed_direct_skill_boostability",
            "reviewed_skill_required_to_start",
            "source_verification", "unresolved_review_findings",
            "approval",
        }, "Unexpected Batch 4 approval entry schema")

        require(
            entry["quest_id"] == qid
            and qid in reviews
            and qid in proposals
            and qid in registered,
            "Missing or reordered Batch 4 quest"
        )

        review = reviews[qid]
        proposal = proposals[qid]
        fingerprint = digest(canonical(review))
        revision = spec["wiki_revision"]

        require(
            fingerprint == registered[qid]
            == entry["original_review_sha256"],
            "Original Batch 4 review fingerprint mismatch: " + qid
        )

        require(
            review["review_status"] == "PENDING"
            and review["activation_status"] == "NOT_ACTIVATED"
            and review["existing_curated_record"] is False
            and review.get("approval") is None
            and entry["historical_review_status"] == "PENDING"
            and entry["historical_activation_status"] == "NOT_ACTIVATED",
            "Historical Batch 4 review state mismatch: " + qid
        )

        require(
            proposal["requirements_status"] == "FIELD_PRESENT"
            and type(proposal["wiki_revision"]) is int
            and proposal["wiki_revision"]
                == review["wiki_revision"] == revision,
            "Frozen Wiki revision mismatch: " + qid
        )

        observations = proposal["observations"]
        observed_skills = observations["skills"]["skills"]
        observed_direct = observations[
            "prerequisites"
        ]["direct_candidates"]

        require(
            type(observed_skills) is list
            and type(observed_direct) is list,
            "Invalid source observations: " + qid
        )

        levels = {
            item["skill"]: item["level"]
            for item in observed_skills
        }
        boosts = {
            item["skill"]: item["boostable"]
            for item in observed_skills
        }
        starts = {
            item["skill"]: item["required_to_start"]
            for item in observed_skills
        }
        direct = [
            item["target_quest_id"]
            for item in observed_direct
        ]
        reviewed_direct = review[
            "proposed_direct_prerequisite_quest_ids"
        ]

        require(
            len(levels) == len(observed_skills)
            and levels == review["proposed_direct_skill_requirements"]
            == entry["reviewed_direct_skill_requirements"]
            and boosts == entry["reviewed_direct_skill_boostability"]
            and starts == entry["reviewed_skill_required_to_start"]
            and all(
                type(level) is int and level >= 1
                for level in levels.values()
            )
            and all(value in ("yes", "no") for value in boosts.values())
            and all(value in ("yes", "no") for value in starts.values()),
            "Batch 4 skill evidence mismatch: " + qid
        )

        require(
            len(direct) == len(set(direct))
            and len(reviewed_direct) == len(set(reviewed_direct))
            and set(direct) == set(reviewed_direct)
            and entry["reviewed_direct_prerequisite_quest_ids"]
                == reviewed_direct,
            "Batch 4 prerequisite evidence mismatch: " + qid
        )

        findings = review["review_findings"]

        require(
            bool(findings)
            and all(
                finding["status"] == "RESOLVED"
                for finding in findings
            )
            and any(
                finding["code"] == "INDEPENDENT_SOURCE_VERIFICATION"
                and finding["status"] == "RESOLVED"
                for finding in findings
            )
            and bool(review.get("reviewer_evidence_refs"))
            and entry["source_verification"] == "RESOLVED"
            and entry["unresolved_review_findings"] == [],
            "Unresolved Batch 4 source-review evidence: " + qid
        )

        closure, independently_approved = trace_prerequisites(qid)

        require(
            len(closure) == spec["closure_count"]
            == entry["prerequisite_closure_count"]
            and independently_approved == spec["independent_ancestors"]
            == entry["independently_approved_ancestors"],
            "Batch 4 prerequisite approval closure mismatch: " + qid
        )

        approval = entry["approval"]

        require(type(approval) is dict and set(approval) == {
            "scope", "wiki_revision", "approved_by",
            "approved_at_utc", "decision_notes",
        }, "Unexpected Batch 4 approval metadata")

        require(
            approval["scope"] == "REQUIREMENTS_REVIEW_ONLY"
            and type(approval["wiki_revision"]) is int
            and approval["wiki_revision"] == revision
            and approval["approved_by"] == APPROVER
            and approval["approved_at_utc"] == record["recorded_at_utc"]
            and isinstance(approval["decision_notes"], str)
            and "Step 280.484" in approval["decision_notes"]
            and "requirements-review" in approval["decision_notes"].lower(),
            "Batch 4 approval decision mismatch: " + qid
        )

        valid_utc(approval["approved_at_utc"])

        inventory.append({
            "quest_id": qid,
            "wiki_revision": revision,
            "original_review_sha256": fingerprint,
            "scope": "REQUIREMENTS_REVIEW_ONLY",
        })

    require(
        digest(canonical(inventory)) == BATCH4_INVENTORY_SHA,
        "Reconstructed Batch 4 approval inventory mismatch"
    )

    print("PHASE 6 BATCH 4 VALIDATION: 2/2 PASS")
    print("A Kingdom Divided and Swan Song source evidence: PASS")
    print("Complete prerequisite approval chains: PASS")
    print("Historical review fingerprints: PRESERVED")
    print("Additional quest activation: NOT AUTHORISED")
    return True
if __name__ == "__main__":
    validate()
