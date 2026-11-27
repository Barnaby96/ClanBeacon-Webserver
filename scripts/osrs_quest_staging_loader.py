"""Explicit, read-only loader for approved OSRS quest staging data.

This module is intentionally outside the production quest catalogue.
Importing it does not load, expose, approve or activate staged quests.
The manifest is read only when load_staged_quest_requirements() is called.
"""

import hashlib
import json
from dataclasses import fields
from pathlib import Path

from scripts.osrs_review_batch_registry import (
    ReviewBatchRegistryError,
    load_review_batch_registry,
    validate_additional_review_batches,
)

from utils.osrs_quest_data import get_curated_quest_requirements
from utils.osrs_quest_requirements import (
    QuestRequirement,
    QuestUnmeasuredCondition,
)

_ROOT = Path(__file__).resolve().parents[1]

_MANIFEST_PATH = _ROOT / "data/osrs_quest_staging_v1.json"
_REVIEW_PATH = _ROOT / "data/osrs_requirement_reviews_pre_activation_snapshot_v1.json"
_PROPOSAL_PATH = _ROOT / "data/osrs_requirement_proposals_v1.json"

_MANIFEST_SHA256 = (
    "671a9e93aec27c4bf7f6d8211086f5c"
    "913203da97b677afae52a10e4481a8888"
)

_MANIFEST_BYTES = 18642

_EXPECTED_IDS = (
    "between_a_rock",
    "creature_of_fenkenstrain",
    "desert_treasure_i",
    "elemental_workshop_i",
    "garden_of_tranquillity",
    "horror_from_the_deep",
    "mournings_end_part_i",
    "recruitment_drive",
    "roving_elves",
    "tai_bwo_wannai_trio",
    "tears_of_guthix",
    "the_lost_tribe",
)

_MANIFEST_FIELDS = {
    "schema_version",
    "purpose",
    "production_catalogue",
    "activation_authorised",
    "source_files_sha256",
    "quest_definitions",
}

_RECORD_FIELDS = {
    "quest_id",
    "display_name",
    "activation_status",
    "wiki_revision",
    "direct_skill_requirements",
    "direct_skill_boostability",
    "prerequisite_quest_ids",
    "non_skill_conditions",
    "approved_review_metadata",
}

_CONDITION_FIELDS = {
    field.name for field in fields(QuestUnmeasuredCondition)
}


class StagingManifestError(ValueError):
    """The staging manifest cannot safely be reconstructed."""


def _require(condition, message):
    if not condition:
        raise StagingManifestError(message)


def _read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_staged_quest_requirements():
    """Return the twelve reviewed, inactive quest definitions.

    This function does not update the live catalogue, review ledger
    or database. The returned objects exist only in the caller's
    memory, and are not activated by loading them.
    """
    raw = _MANIFEST_PATH.read_bytes()

    _require(
        len(raw) == _MANIFEST_BYTES
        and hashlib.sha256(raw).hexdigest() == _MANIFEST_SHA256,
        "Pinned staging manifest fingerprint mismatch",
    )

    manifest = json.loads(raw.decode("utf-8"))

    _require(
        isinstance(manifest, dict)
        and set(manifest) == _MANIFEST_FIELDS,
        "Unexpected staging manifest schema",
    )

    _require(
        manifest["schema_version"] == 1
        and manifest["purpose"] == "OFFLINE_CURATED_QUEST_STAGING"
        and manifest["production_catalogue"] is False
        and manifest["activation_authorised"] is False,
        "Manifest is not restricted to inactive staging",
    )

    source_hashes = {
        str(Path("data/osrs_requirement_reviews_v1.json")):
            _sha256(_REVIEW_PATH),
        str(Path("data/osrs_requirement_proposals_v1.json")):
            _sha256(_PROPOSAL_PATH),
    }

    _require(
        manifest["source_files_sha256"] == source_hashes,
        "Approved source provenance mismatch",
    )

    reviews_document = _read_json(_REVIEW_PATH)
    proposals_document = _read_json(_PROPOSAL_PATH)

    review_records = reviews_document["reviews"]
    proposal_records = proposals_document["proposals"]

    reviews = {
        record["quest_id"]: record
        for record in review_records
    }

    proposals = {
        record["quest_id"]: record
        for record in proposal_records
    }

    _require(
        len(review_records) == len(reviews) == 135
        and len(proposal_records) == len(proposals) == 214,
        "Source review or proposal inventory mismatch",
    )

    _require(
        sum(
            record["activation_status"] == "ACTIVATED"
            for record in review_records
        ) == 115
        and sum(
            record["activation_status"] == "NOT_ACTIVATED"
            for record in review_records
        ) == 20,
        "Actual review activation inventory mismatch",
    )

    live = tuple(get_curated_quest_requirements())
    live_map = {quest.quest_id: quest for quest in live}
    live_ids = set(live_map)

    _require(
        len(live) == len(live_map)
        and len(live) in (136, 146, 148),
        "Unexpected live catalogue inventory",
    )

    records = manifest["quest_definitions"]

    _require(
        isinstance(records, list) and len(records) == 12,
        "Unexpected number of staged definitions",
    )

    expected_ids = set(_EXPECTED_IDS)
    staged = {}

    for record in records:
        _require(
            isinstance(record, dict)
            and set(record) == _RECORD_FIELDS,
            "Unexpected staged quest record schema",
        )

        quest_id = record["quest_id"]

        _require(
            quest_id in expected_ids
            and quest_id not in staged,
            f"Unexpected, duplicate or live staged quest: {quest_id}",
        )

        review = reviews[quest_id]
        proposal = proposals[quest_id]

        expected_metadata = {
            key: value
            for key, value in review.items()
            if (
                key.startswith("verified_")
                or key == "quest_point_assumption"
            )
        }

        _require(
            record["activation_status"] == "NOT_ACTIVATED"
            and review["review_status"] == "APPROVED"
            and review["activation_status"] == "NOT_ACTIVATED"
            and review["approval"]["scope"]
                == "REQUIREMENTS_REVIEW_ONLY"
            and "activation" not in review
            and record["wiki_revision"]
                == review["wiki_revision"]
                == proposal["wiki_revision"]
            and record["display_name"]
                == proposal["wiki_page_title"]
            and record["approved_review_metadata"]
                == expected_metadata,
            f"Approved review mismatch: {quest_id}",
        )

        skills = record["direct_skill_requirements"]
        boostability = record["direct_skill_boostability"]
        prerequisites = record["prerequisite_quest_ids"]
        saved_conditions = record["non_skill_conditions"]

        _require(
            isinstance(skills, dict)
            and isinstance(boostability, dict)
            and set(skills) == set(boostability)
            and isinstance(prerequisites, list)
            and isinstance(saved_conditions, list),
            f"Malformed requirements: {quest_id}",
        )

        conditions = []

        for saved in saved_conditions:
            _require(
                isinstance(saved, dict)
                and set(saved) == _CONDITION_FIELDS
                and saved["quest_id"] == quest_id,
                f"Malformed exceptional condition: {quest_id}",
            )

            values = dict(saved)
            route = values["alternative_skill_route"]

            if route is not None:
                _require(
                    isinstance(route, list) and len(route) == 3,
                    f"Malformed alternative skill route: {quest_id}",
                )
                values["alternative_skill_route"] = tuple(route)

            conditions.append(
                QuestUnmeasuredCondition(**values)
            )

        staged[quest_id] = QuestRequirement(
            quest_id=quest_id,
            display_name=record["display_name"],
            direct_skill_requirements=dict(skills),
            direct_skill_boostability=dict(boostability),
            prerequisite_quest_ids=tuple(prerequisites),
            non_skill_conditions=tuple(conditions),
        )

    _require(
        set(staged) == expected_ids,
        "Incomplete staged quest inventory",
    )

    available_ids = live_ids | expected_ids

    for quest in staged.values():
        _require(
            set(quest.prerequisite_quest_ids) <= available_ids,
            f"Unresolved prerequisite: {quest.quest_id}",
        )

    # The original staging records remain historical evidence.
    # A later activation may place exact copies in the live
    # catalogue, but only in the explicitly planned phases.
    archived_staged_ids = set(staged)

    first_layer = {
        quest_id
        for quest_id, quest in staged.items()
        if set(quest.prerequisite_quest_ids).issubset(
            live_ids - archived_staged_ids
        )
    }

    _require(
        len(first_layer) == 10
        and archived_staged_ids - first_layer
        == {
            "garden_of_tranquillity",
            "mournings_end_part_i",
        },
        "Unexpected historical staging dependency layers",
    )

    exposed = archived_staged_ids & live_ids

    _require(
        exposed in (
            set(),
            first_layer,
            archived_staged_ids,
        )
        and len(live) == 136 + len(exposed),
        "Unexpected staged quest catalogue transition",
    )

    for quest_id in exposed:
        _require(
            live_map[quest_id] == staged[quest_id],
            f"Activated staged definition differs: {quest_id}",
        )

    # Compare the current ledger with the archived reviews.
    # Historical fields must remain identical. Only explicitly
    # phased activation statuses and records may be added.
    current_path = (
        _ROOT / "data/osrs_requirement_reviews_v1.json"
    )

    current_document = _read_json(current_path)
    current_records = current_document["reviews"]

    current_reviews = {
        record["quest_id"]: record
        for record in current_records
    }

    # Preserve the historical 135-review inventory and
    # independently protected Phase 4 cohort. Further
    # reviews require explicit batch registration.
    phase4_specs = {
        "elemental_workshop_ii": (
            15271178,
            {"magic": 20, "smithing": 30},
            ["elemental_workshop_i"],
        ),
        "mournings_end_part_ii": (
            15351344,
            {},
            ["mournings_end_part_i"],
        ),
        "the_fremennik_isles": (
            15380442,
            {"construction": 20},
            ["the_fremennik_trials"],
        ),
    }

    # Full-record fingerprints for the three approved,
    # inactive Phase 4 reviews. Any evidence amendment
    # requires separate verification and explicit approval.
    phase4_record_sha256 = {
        "elemental_workshop_ii": (
            "ef27bbfbde2f3ae58a005e1b94566"
            "f0787b28c811f76abf4f59f80119391c1d4"
        ),
        "mournings_end_part_ii": (
            "fbeb515bc204bffe92d4b72c2c50"
            "aa362c83e2130258e3cc2197fd8b7418a47e"
        ),
        "the_fremennik_isles": (
            "e61de2a8086f14ca77e9026b60c"
            "708935718fcc59781630d1be609c8578326b6"
        ),
    }

    historical_ids = set(reviews)
    current_ids = set(current_reviews)
    additional_ids = current_ids - historical_ids

    _require(
        len(current_records) == len(current_reviews)
        and historical_ids.issubset(current_ids)
        and (
            not additional_ids
            or set(phase4_specs).issubset(additional_ids)
        ),
        "Current review inventory differs from historical evidence",
    )

    for quest_id in additional_ids & set(phase4_specs):
        current = current_reviews[quest_id]
        revision, skills, prerequisites = phase4_specs[quest_id]
        proposal = proposals[quest_id]
        approval = current.get("approval")

        _require(
            current.get("review_status") == "APPROVED"
            and current.get("activation_status") == "NOT_ACTIVATED"
            and current.get("existing_curated_record") is False
            and "activation" not in current
            and quest_id not in live_ids
            and current.get("wiki_revision") == revision
            and proposal["wiki_revision"] == revision
            and current.get("proposed_direct_skill_requirements")
                == skills
            and current.get(
                "proposed_direct_prerequisite_quest_ids"
            ) == prerequisites
            and isinstance(approval, dict)
            and approval.get("scope")
                == "REQUIREMENTS_REVIEW_ONLY"
            and approval.get("wiki_revision") == revision
            and isinstance(current.get("review_findings"), list)
            and bool(current["review_findings"])
            and all(
                finding.get("status") == "RESOLVED"
                for finding in current["review_findings"]
            ),
            f"Invalid additional Phase 4 review: {quest_id}",
        )


        canonical_review = json.dumps(
            current,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")

        _require(
            hashlib.sha256(canonical_review).hexdigest()
            == phase4_record_sha256[quest_id],
            f"Phase 4 review evidence fingerprint mismatch: {quest_id}",
        )

    # Validate subsequent reviews against the independently
    # pinned register, without granting activation.
    try:
        batch_registry = load_review_batch_registry()

        if additional_ids:
            validate_additional_review_batches(
                batch_registry,
                current_reviews,
                historical_ids | set(phase4_specs),
                proposals,
                live_ids,
            )
        else:
            # Preserve historical-only simulation support.
            _require(
                batch_registry == {
                    'schema_version': 1,
                    'purpose':
                        'PINNED_ADDITIONAL_REQUIREMENTS_REVIEWS',
                    'baseline_review_count': 138,
                    'batches': [],
                },
                'Historical-only inventory has additional batches',
            )
    except ReviewBatchRegistryError as error:
        message = str(error)
        if message.startswith(
            'Additional review inventory differs'
        ):
            raise StagingManifestError(
                'Current review inventory differs from '
                'historical evidence'
            ) from error
        raise StagingManifestError(
            'Review-batch register validation failed: '
            + message
        ) from error

    historical_activated = {
        quest_id
        for quest_id, review in reviews.items()
        if review["activation_status"] == "ACTIVATED"
    }

    original_inactive_live = {
        quest_id
        for quest_id, review in reviews.items()
        if review["activation_status"] == "NOT_ACTIVATED"
        and review["existing_curated_record"] is True
    }

    _require(
        len(historical_activated) == 115
        and len(original_inactive_live) == 8,
        "Historical activation phase baseline mismatch",
    )

    phase_one_active = (
        historical_activated | original_inactive_live
    )

    if not exposed:
        valid_active_sets = (
            historical_activated,
            phase_one_active,
        )
    elif exposed == first_layer:
        valid_active_sets = (
            phase_one_active | first_layer,
        )
    else:
        valid_active_sets = (
            phase_one_active | archived_staged_ids,
        )

    current_activated = {
        quest_id
        for quest_id, review in current_reviews.items()
        if review["activation_status"] == "ACTIVATED"
    }

    _require(
        current_activated in valid_active_sets,
        "Current review activation phase does not match catalogue",
    )

    required_activation_fields = {
        "scope",
        "wiki_revision",
        "activated_by",
        "activated_at_utc",
        "decision_notes",
    }

    for quest_id, historical in reviews.items():
        current = current_reviews[quest_id]

        if quest_id in historical_activated:
            _require(
                current == historical,
                f"Historical activated review changed: {quest_id}",
            )
            continue

        historical_fields = {
            key: value
            for key, value in historical.items()
            if key not in ("activation_status", "activation")
        }

        current_fields = {
            key: value
            for key, value in current.items()
            if key not in ("activation_status", "activation")
        }

        _require(
            current_fields == historical_fields,
            f"Historical review evidence changed: {quest_id}",
        )

        if quest_id in current_activated:
            activation = current.get("activation")

            _require(
                isinstance(activation, dict)
                and set(activation) == required_activation_fields
                and activation["scope"]
                    == "CURATED_QUEST_RESOLVER_ONLY"
                and activation["wiki_revision"]
                    == historical["wiki_revision"]
                and all(
                    isinstance(activation[key], str)
                    and bool(activation[key].strip())
                    for key in (
                        "activated_by",
                        "activated_at_utc",
                        "decision_notes",
                    )
                ),
                f"Invalid current activation record: {quest_id}",
            )
        else:
            _require(
                current["activation_status"] == "NOT_ACTIVATED"
                and "activation" not in current,
                f"Invalid inactive review state: {quest_id}",
            )

    return tuple(staged[quest_id] for quest_id in _EXPECTED_IDS)
