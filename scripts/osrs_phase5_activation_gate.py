"""Fail-closed, read-only Phase 5 quest activation preview.

This module cannot authorise or activate quests.
"""

import hashlib
import json
from pathlib import Path

from utils.osrs_quest_data import get_curated_quest_requirements
from utils.osrs_quest_requirements import (
    QuestRequirement,
    resolve_quest_skill_requirements,
)

_ROOT = Path(__file__).resolve().parents[1]

_PINS = {
    "data/osrs_phase5_activation_candidates_v1.json": "eb146f8e3b8c546bc82014158ee52847686b6628d0c8b5a9f747b536d63cd5c1",
    "data/osrs_requirement_proposals_v1.json": "b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416",
    "data/osrs_requirement_reviews_v1.json": "bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb",
    "data/osrs_requirement_review_batches_v1.json": "f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc",
    "utils/osrs_quest_data.py": "238362f39d12381d84e54411f3b923cb9f0a229337932e8fc1e155d8a331d851",
}

_EXPECTED = {
    "elemental_workshop_ii": (
        15271178,
        "ef27bbfbde2f3ae58a005e1b94566"
        "f0787b28c811f76abf4f59f80119391c1d4",
    ),
    "mournings_end_part_ii": (
        15351344,
        "fbeb515bc204bffe92d4b72c2c50"
        "aa362c83e2130258e3cc2197fd8b7418a47e",
    ),
    "the_fremennik_isles": (
        15380442,
        "e61de2a8086f14ca77e9026b60c"
        "708935718fcc59781630d1be609c8578326b6",
    ),
}


class Phase5GateError(ValueError):
    """Inactive Phase 5 preview verification failed."""


def _require(condition, message):
    if not condition:
        raise Phase5GateError(message)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _verify_pinned(filename):
    """Verify file bytes without assuming a file format."""
    raw = (_ROOT / filename).read_bytes()

    _require(
        _sha(raw) == _PINS[filename],
        "Protected fingerprint mismatch: " + filename,
    )

    return raw


def _read_json(filename):
    """Verify then parse a JSON document only."""
    _require(
        filename.endswith(".json"),
        "Attempted JSON parsing of non-JSON file",
    )

    return json.loads(
        _verify_pinned(filename).decode("utf-8-sig")
    )


def _canonical_review_sha(review):
    payload = json.dumps(
        review,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    return _sha(payload)


def build_inactive_phase5_preview():
    """Build three approved candidates in memory only."""

    snapshot = _read_json(
        "data/osrs_phase5_activation_candidates_v1.json"
    )
    reviews_doc = _read_json(
        "data/osrs_requirement_reviews_v1.json"
    )
    proposals_doc = _read_json(
        "data/osrs_requirement_proposals_v1.json"
    )

    _read_json(
        "data/osrs_requirement_review_batches_v1.json"
    )

    # Python source must be fingerprinted, not JSON-decoded.
    _verify_pinned("utils/osrs_quest_data.py")

    _require(
        type(snapshot) is dict
        and set(snapshot) == {
            "schema_version",
            "purpose",
            "historical_review_ledger_sha256",
            "historical_review_batches_sha256",
            "baseline_curated_count",
            "candidate_count",
            "activation_authorisation",
            "activated_quest_ids",
            "candidates",
        },
        "Unexpected Phase 5 snapshot schema",
    )

    _require(
        snapshot["schema_version"] == 1
        and snapshot["purpose"]
            == "INACTIVE_CURATED_ACTIVATION_CANDIDATES"
        and snapshot["historical_review_ledger_sha256"]
            == _PINS["data/osrs_requirement_reviews_v1.json"]
        and snapshot["historical_review_batches_sha256"]
            == _PINS["data/osrs_requirement_review_batches_v1.json"]
        and snapshot["baseline_curated_count"] == 148
        and snapshot["candidate_count"] == 3
        and snapshot["activation_authorisation"] == "NOT_GRANTED"
        and snapshot["activated_quest_ids"] == [],
        "Phase 5 is not in its inactive preview state",
    )

    entries = snapshot["candidates"]

    _require(
        isinstance(entries, list)
        and len(entries) == 3
        and all(isinstance(e, dict) for e in entries)
        and [e.get("quest_id") for e in entries]
            == list(_EXPECTED),
        "Unexpected Phase 5 candidate inventory",
    )

    review_records = reviews_doc["reviews"]
    proposal_records = proposals_doc["proposals"]

    _require(
        len(review_records) == 212
        and len(proposal_records) == 214,
        "Historical source inventory mismatch",
    )

    reviews = {
        row["quest_id"]: row for row in review_records
    }
    proposals = {
        row["quest_id"]: row for row in proposal_records
    }

    _require(
        len(reviews) == 212
        and len(proposals) == 214,
        "Duplicate source identifiers",
    )

    live = tuple(get_curated_quest_requirements())
    live_ids = {quest.quest_id for quest in live}

    _require(
        len(live) == len(live_ids) == 148,
        "Unexpected live catalogue inventory",
    )

    candidates = []

    for entry in entries:
        _require(
            set(entry) == {
                "quest_id",
                "wiki_revision",
                "approved_review_sha256",
            },
            "Unexpected candidate fields",
        )

        qid = entry["quest_id"]
        revision, expected_hash = _EXPECTED[qid]

        _require(
            entry["wiki_revision"] == revision
            and entry["approved_review_sha256"]
                == expected_hash,
            "Candidate evidence mismatch: " + qid,
        )

        review = reviews[qid]
        proposal = proposals[qid]

        _require(
            _canonical_review_sha(review) == expected_hash,
            "Approved review fingerprint mismatch: " + qid,
        )

        _require(
            review["review_status"] == "APPROVED"
            and review["activation_status"] == "NOT_ACTIVATED"
            and review["existing_curated_record"] is False
            and "activation" not in review
            and qid not in live_ids
            and review["approval"]["scope"]
                == "REQUIREMENTS_REVIEW_ONLY"
            and review["approval"]["wiki_revision"] == revision
            and review["wiki_revision"] == revision
            and proposal["wiki_revision"] == revision
            and all(
                finding["status"] == "RESOLVED"
                for finding in review["review_findings"]
            ),
            "Candidate is not approved and inactive: " + qid,
        )

        skills = dict(
            review["proposed_direct_skill_requirements"]
        )
        prerequisites = tuple(
            review["proposed_direct_prerequisite_quest_ids"]
        )

        _require(
            set(prerequisites) <= live_ids,
            "Candidate has inactive prerequisites: " + qid,
        )

        observed = proposal["observations"]["skills"]
        rows = [] if observed is None else observed["skills"]

        boostability = {}

        for skill, level in skills.items():
            matching = [
                row for row in rows
                if row["skill"] == skill
                and row["level"] == level
            ]

            _require(
                len(matching) == 1
                and matching[0]["boostable"]
                    in ("yes", "no", "unknown"),
                "Ambiguous boostability: " + qid + "/" + skill,
            )

            boostability[skill] = matching[0]["boostable"]

        candidates.append(
            QuestRequirement(
                quest_id=qid,
                display_name=proposal["wiki_page_title"],
                direct_skill_requirements=skills,
                direct_skill_boostability=boostability,
                prerequisite_quest_ids=prerequisites,
            )
        )

    return live, tuple(candidates)


def main():
    live, candidates = build_inactive_phase5_preview()
    catalogue = live + candidates

    expected_skills = {
        "elemental_workshop_ii": {
            "crafting": 20,
            "magic": 20,
            "smithing": 30,
        },
        "mournings_end_part_ii": {
            "agility": 56,
            "cooking": 30,
            "crafting": 10,
            "fletching": 5,
            "ranged": 60,
            "thieving": 50,
        },
        "the_fremennik_isles": {
            "construction": 20,
        },
    }

    print("PHASE 5 - INACTIVE PREVIEW GATE")
    print("Historical evidence: VERIFIED")
    print("Activation authorisation: NOT GRANTED")
    print("Live catalogue:", len(live))
    print("In-memory candidates:", len(candidates))

    for quest in candidates:
        result = resolve_quest_skill_requirements(
            (quest.quest_id,), catalogue
        )

        _require(
            result.effective_skill_requirements
                == expected_skills[quest.quest_id],
            "Unexpected inherited skills: " + quest.quest_id,
        )

        print(
            quest.quest_id,
            "| skills:",
            len(result.effective_skill_requirements),
            "| chain:",
            len(result.quest_ids),
            "| PASS",
        )

    print("Persistent activation changes: NONE")
    print("PHASE 5 PREVIEW GATE: PASS")


if __name__ == "__main__":
    main()
