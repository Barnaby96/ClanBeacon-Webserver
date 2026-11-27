"""Regression tests for the inactive Phase 5 preview gate."""

from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts import osrs_phase5_activation_gate as gate


@pytest.fixture(autouse=True)
def forbid_database_connections(monkeypatch):
    import psycopg2

    def reject(*args, **kwargs):
        raise AssertionError(
            "Phase 5 preview attempted a database connection"
        )

    monkeypatch.setattr(psycopg2, "connect", reject)


def injected_json(filename_to_change, modifier):
    """Modify decoded data in memory, never the source file."""

    real_reader = gate._read_json

    def read(filename):
        result = real_reader(filename)

        if filename == filename_to_change:
            result = deepcopy(result)
            modifier(result)

        return result

    return patch.object(
        gate,
        "_read_json",
        side_effect=read,
    )


def test_valid_inactive_preview():
    live, candidates = gate.build_inactive_phase5_preview()

    assert len(live) == 148
    assert len(candidates) == 3

    assert [q.quest_id for q in candidates] == [
        "elemental_workshop_ii",
        "mournings_end_part_ii",
        "the_fremennik_isles",
    ]

    assert all(
        quest.quest_id not in {
            item.quest_id for item in live
        }
        for quest in candidates
    )


@pytest.mark.parametrize(
    "filename",
    [
        "osrs_phase5_activation_candidates_v1.json",
        "osrs_requirement_reviews_v1.json",
    ],
)
def test_modified_protected_file_bytes_rejected(filename):
    real_read_bytes = Path.read_bytes

    def tampered_read_bytes(path):
        data = real_read_bytes(path)

        if path.name == filename:
            return data + b"\\n"

        return data

    with patch.object(
        Path,
        "read_bytes",
        tampered_read_bytes,
    ):
        with pytest.raises(
            gate.Phase5GateError,
            match="Protected fingerprint mismatch",
        ):
            gate.build_inactive_phase5_preview()


@pytest.mark.parametrize(
    "field,value",
    [
        ("activation_authorisation", "GRANTED"),
        ("activated_quest_ids", ["elemental_workshop_ii"]),
    ],
)
def test_unauthorised_activation_state_rejected(field, value):
    def modify(document):
        document[field] = value

    with injected_json(
        "data/osrs_phase5_activation_candidates_v1.json",
        modify,
    ):
        with pytest.raises(
            gate.Phase5GateError,
            match="inactive preview state",
        ):
            gate.build_inactive_phase5_preview()


@pytest.mark.parametrize(
    "mutation",
    ["duplicate", "unexpected_quest"],
)
def test_unexpected_candidate_inventory_rejected(mutation):
    def modify(document):
        if mutation == "duplicate":
            document["candidates"].append(
                deepcopy(document["candidates"][0])
            )
        else:
            document["candidates"][0]["quest_id"] = (
                "unexpected_unapproved_quest"
            )

    with injected_json(
        "data/osrs_phase5_activation_candidates_v1.json",
        modify,
    ):
        with pytest.raises(
            gate.Phase5GateError,
            match="Unexpected Phase 5 candidate inventory",
        ):
            gate.build_inactive_phase5_preview()


def test_modified_review_evidence_rejected():
    def modify(document):
        review = next(
            row for row in document["reviews"]
            if row["quest_id"] == "elemental_workshop_ii"
        )

        review[
            "proposed_direct_skill_requirements"
        ]["magic"] = 21

    with injected_json(
        "data/osrs_requirement_reviews_v1.json",
        modify,
    ):
        with pytest.raises(
            gate.Phase5GateError,
            match="Approved review fingerprint mismatch",
        ):
            gate.build_inactive_phase5_preview()


def test_python_source_cannot_be_parsed_as_json():
    with pytest.raises(
        gate.Phase5GateError,
        match="non-JSON file",
    ):
        gate._read_json("utils/osrs_quest_data.py")
