"""Validate explicitly registered additional OSRS quest reviews.

The original review snapshot and Phase 4 protections remain
independent. Register entries cannot approve or activate quests.
"""

import hashlib
import json
import re
from pathlib import Path


_ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = (
    _ROOT / "data/osrs_requirement_review_batches_v1.json"
)

# Update only after separately reviewing and authorising
# changes to the complete review-batch register.
REGISTRY_SHA256 = (
    "f8901147e7c35a66fd625799d5ae2c"
    "61ed61c08217ccba9f85e34abf192863fc"
)


class ReviewBatchRegistryError(ValueError):
    """Invalid additional review inventory or evidence."""


def _require(condition, message):
    if not condition:
        raise ReviewBatchRegistryError(message)


def canonical_review_sha256(record):
    """Fingerprint a complete review, including all evidence."""
    payload = json.dumps(
        record,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    return hashlib.sha256(payload).hexdigest()


def load_review_batch_registry():
    """Load the complete, explicitly pinned register."""
    raw = REGISTRY_PATH.read_bytes()

    _require(
        hashlib.sha256(raw).hexdigest() == REGISTRY_SHA256,
        "Pinned review-batch register fingerprint mismatch",
    )

    try:
        document = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeError) as error:
        raise ReviewBatchRegistryError(
            "Invalid review-batch register JSON"
        ) from error

    return document


def validate_additional_review_batches(
    registry,
    current_reviews,
    baseline_ids,
    proposals,
    curated_ids,
):
    """Check registered reviews without authorising activation.

    baseline_ids includes the historical reviews and the
    separately protected three Phase 4 reviews.
    """
    _require(
        type(registry) is dict
        and set(registry) == {
            "schema_version",
            "purpose",
            "baseline_review_count",
            "batches",
        }
        and type(registry["schema_version"]) is int
        and registry["schema_version"] == 1
        and registry["purpose"]
            == "PINNED_ADDITIONAL_REQUIREMENTS_REVIEWS"
        and type(registry["baseline_review_count"]) is int
        and registry["baseline_review_count"] == 138
        and isinstance(registry["batches"], list),
        "Invalid review-batch register schema",
    )

    baseline_ids = set(baseline_ids)
    current_ids = set(current_reviews)
    curated_ids = set(curated_ids)

    _require(
        len(baseline_ids) == 138
        and baseline_ids.issubset(current_ids),
        "Review-batch baseline inventory mismatch",
    )

    registered_ids = set()
    batch_ids = set()

    for batch in registry["batches"]:
        _require(
            type(batch) is dict
            and set(batch) == {"batch_id", "reviews"}
            and isinstance(batch["batch_id"], str)
            and re.fullmatch(
                r"[a-z][a-z0-9_]*",
                batch["batch_id"],
            ) is not None
            and batch["batch_id"] not in batch_ids
            and isinstance(batch["reviews"], list)
            and bool(batch["reviews"]),
            "Invalid or duplicate review batch",
        )

        batch_ids.add(batch["batch_id"])

        for entry in batch["reviews"]:
            _require(
                type(entry) is dict
                and set(entry) == {
                    "quest_id",
                    "review_sha256",
                }
                and isinstance(entry["quest_id"], str)
                and isinstance(entry["review_sha256"], str)
                and re.fullmatch(
                    r"[0-9a-f]{64}",
                    entry["review_sha256"],
                ) is not None,
                "Invalid registered review entry",
            )

            quest_id = entry["quest_id"]

            _require(
                quest_id not in baseline_ids
                and quest_id not in registered_ids
                and quest_id in proposals
                and quest_id in current_reviews,
                f"Unrecognised or duplicate registered review: {quest_id}",
            )

            registered_ids.add(quest_id)

            review = current_reviews[quest_id]
            proposal = proposals[quest_id]

            _require(
                type(review) is dict
                and review.get("quest_id") == quest_id
                and review.get("wiki_revision")
                    == proposal["wiki_revision"]
                and review.get("review_status")
                    in ("PENDING", "APPROVED")
                and review.get("activation_status")
                    == "NOT_ACTIVATED"
                and "activation" not in review
                and type(
                    review.get("existing_curated_record")
                ) is bool
                and review["existing_curated_record"]
                    == (quest_id in curated_ids),
                f"Invalid registered review state: {quest_id}",
            )

            if review["review_status"] == "PENDING":
                _require(
                    "approval" not in review,
                    f"Pending registered review has approval: {quest_id}",
                )
            else:
                approval = review.get("approval")

                _require(
                    type(approval) is dict
                    and approval.get("scope")
                        == "REQUIREMENTS_REVIEW_ONLY"
                    and approval.get("wiki_revision")
                        == review["wiki_revision"],
                    f"Invalid registered review approval: {quest_id}",
                )

            _require(
                canonical_review_sha256(review)
                    == entry["review_sha256"],
                f"Registered review fingerprint mismatch: {quest_id}",
            )

    _require(
        current_ids - baseline_ids == registered_ids,
        "Additional review inventory differs from pinned register",
    )

    return frozenset(registered_ids)
