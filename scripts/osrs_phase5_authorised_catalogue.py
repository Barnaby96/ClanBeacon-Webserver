"""Authorised Phase 5 catalogue, assembled in memory only.

Authorisation does not itself modify the live quest resolver.
Historical review records and candidate evidence remain immutable.
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path

from scripts.osrs_phase5_activation_gate import (
    build_inactive_phase5_preview,
)

_ROOT = Path(__file__).resolve().parents[1]

_AUTHORISATION_PATH = (
    _ROOT / "data/osrs_phase5_activation_authorisation_v1.json"
)

_AUTHORISATION_SHA256 = (
    "a329b4674f9bd98d558210a8813f049"
    "5f2307471d364c30cee85747d83743066"
)

_CANDIDATE_SHA256 = (
    "eb146f8e3b8c546bc82014158ee52847"
    "686b6628d0c8b5a9f747b536d63cd5c1"
)

_REVIEWS_SHA256 = (
    "bbe8df620bd96afc00c719bbb32a18dc"
    "3ed925c66b38efe3f1b639784b2944eb"
)

_BATCHES_SHA256 = (
    "f8901147e7c35a66fd625799d5ae2c61"
    "ed61c08217ccba9f85e34abf192863fc"
)

_AUTHORISED_QUESTS = (
    "elemental_workshop_ii",
    "mournings_end_part_ii",
    "the_fremennik_isles",
)

_PERMITTED_SCOPE = [
    "Local curated quest-resolver integration",
    "Separate Phase 5 activation record",
    "Necessary activation safeguards and regression tests",
]

_PROHIBITED_SCOPE = [
    "Historical review or review-batch amendments",
    "Database modifications",
    "Git staging, commits or pushes",
    "Deployment",
    "Activation of any additional quests",
]


class Phase5AuthorisationError(ValueError):
    """Phase 5 authorisation is invalid or out of scope."""


def _require(condition, message):
    if not condition:
        raise Phase5AuthorisationError(message)


def verify_phase5_authorisation():
    """Validate the independently pinned approval record."""

    raw = _AUTHORISATION_PATH.read_bytes()

    _require(
        hashlib.sha256(raw).hexdigest()
            == _AUTHORISATION_SHA256,
        "Phase 5 authorisation fingerprint mismatch",
    )

    document = json.loads(raw.decode("utf-8-sig"))

    _require(
        type(document) is dict
        and set(document) == {
            "schema_version",
            "purpose",
            "authorisation_status",
            "authorisation_scope",
            "authorised_by",
            "authorised_at_utc",
            "candidate_snapshot_sha256",
            "historical_reviews_sha256",
            "historical_batches_sha256",
            "authorised_quest_ids",
            "permitted_scope",
            "prohibited_scope",
            "activation_status",
            "activated_quest_ids",
        },
        "Unexpected Phase 5 authorisation schema",
    )

    _require(
        type(document["schema_version"]) is int
        and document["schema_version"] == 1
        and document["purpose"]
            == "PHASE5_LOCAL_ACTIVATION_AUTHORISATION"
        and document["authorisation_status"] == "GRANTED"
        and document["authorisation_scope"]
            == "CURATED_QUEST_RESOLVER_ONLY"
        and document["authorised_by"]
            == "ClanBeacon organiser "
               "(explicit approval in ChatGPT)"
        and document["candidate_snapshot_sha256"]
            == _CANDIDATE_SHA256
        and document["historical_reviews_sha256"]
            == _REVIEWS_SHA256
        and document["historical_batches_sha256"]
            == _BATCHES_SHA256
        and document["authorised_quest_ids"]
            == list(_AUTHORISED_QUESTS)
        and document["permitted_scope"] == _PERMITTED_SCOPE
        and document["prohibited_scope"] == _PROHIBITED_SCOPE
        and document["activation_status"]
            == "AUTHORISED_NOT_ACTIVATED"
        and document["activated_quest_ids"] == [],
        "Phase 5 authorisation is not in its approved state",
    )

    timestamp = document["authorised_at_utc"]

    _require(
        isinstance(timestamp, str)
        and timestamp.endswith("Z"),
        "Invalid authorisation timestamp",
    )

    try:
        datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )
    except ValueError as error:
        raise Phase5AuthorisationError(
            "Invalid authorisation timestamp"
        ) from error

    return document


def build_authorised_phase5_catalogue():
    """Return 151 definitions without changing persistent state."""

    authorisation = verify_phase5_authorisation()

    live, candidates = build_inactive_phase5_preview()

    _require(
        len(live) == 148
        and len(candidates) == 3,
        "Unexpected Phase 5 catalogue inventory",
    )

    candidate_ids = tuple(
        quest.quest_id for quest in candidates
    )

    _require(
        candidate_ids == _AUTHORISED_QUESTS
        and list(candidate_ids)
            == authorisation["authorised_quest_ids"],
        "Phase 5 candidates differ from authorisation",
    )

    combined = live + candidates

    _require(
        len(combined) == 151
        and len({quest.quest_id for quest in combined}) == 151,
        "Duplicate or missing quest definitions",
    )

    return combined


def main():
    catalogue = build_authorised_phase5_catalogue()

    print("PHASE 5 - AUTHORISED CATALOGUE PREVIEW")
    print("Independent authorisation: VERIFIED")
    print("Approved candidate evidence: VERIFIED")
    print("Historical reviews: UNCHANGED")
    print("Historical batches: UNCHANGED")
    print("Existing live definitions: 148")
    print("Authorised candidates: 3")
    print("In-memory catalogue:", len(catalogue))
    print("Live resolver integration: NOT YET APPLIED")
    print("PHASE 5 AUTHORISED PREVIEW: PASS")


if __name__ == "__main__":
    main()
