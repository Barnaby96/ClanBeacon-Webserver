import copy
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from scripts import osrs_quest_staging_loader as loader
from scripts import osrs_review_batch_registry as batch_registry
from utils.osrs_quest_data import get_curated_quest_requirements


ROOT = Path(__file__).resolve().parents[1]
PHASE4_IDS = {
    "elemental_workshop_ii",
    "mournings_end_part_ii",
    "the_fremennik_isles",
}


def read(name):
    return json.loads(
        (ROOT / name).read_text(encoding="utf-8-sig")
    )


@pytest.fixture
def scenario():
    proposals = {
        item["quest_id"]: item
        for item in read(
            "data/osrs_requirement_proposals_v1.json"
        )["proposals"]
    }

    document = read("data/osrs_requirement_reviews_v1.json")

    historical = read(
        "data/osrs_requirement_reviews_pre_activation_snapshot_v1.json"
    )

    baseline_ids = {
        item["quest_id"] for item in historical["reviews"]
    } | PHASE4_IDS

    assert len(baseline_ids) == 138

    baseline = [
        copy.deepcopy(item)
        for item in document["reviews"]
        if item["quest_id"] in baseline_ids
    ]

    assert len(baseline) == 138

    curated_ids = {
        quest.quest_id
        for quest in get_curated_quest_requirements()
    }

    assert "biohazard" in curated_ids
    assert "a_kingdom_divided" not in curated_ids

    def draft(quest_id):
        proposal = proposals[quest_id]
        observations = proposal["observations"]

        skills = observations["skills"]["skills"]
        prerequisites = observations[
            "prerequisites"
        ]["direct_candidates"]

        return {
            "quest_id": quest_id,
            "wiki_revision": proposal["wiki_revision"],
            "review_status": "PENDING",
            "activation_status": "NOT_ACTIVATED",
            "existing_curated_record": quest_id in curated_ids,
            "proposed_direct_skill_requirements": {
                item["skill"]: item["level"]
                for item in skills
            },
            "proposed_direct_prerequisite_quest_ids": [
                item["target_quest_id"]
                for item in prerequisites
            ],
            "review_findings": [{
                "code": "INDEPENDENT_SOURCE_VERIFICATION",
                "source_line": None,
                "detail": "Independent verification required.",
                "status": "UNRESOLVED",
            }],
            "reviewer_evidence_refs": [],
            "review_notes": "Test-only pending review.",
        }

    drafts = [
        draft("biohazard"),
        draft("a_kingdom_divided"),
    ]

    document["reviews"] = baseline + drafts

    current = {
        item["quest_id"]: item
        for item in document["reviews"]
    }

    registry = {
        "schema_version": 1,
        "purpose": "PINNED_ADDITIONAL_REQUIREMENTS_REVIEWS",
        "baseline_review_count": 138,
        "batches": [{
            "batch_id": "test_pending_reviews",
            "reviews": [
                {
                    "quest_id": item["quest_id"],
                    "review_sha256":
                        batch_registry.canonical_review_sha256(item),
                }
                for item in drafts
            ],
        }],
    }

    return document, current, registry, baseline_ids, proposals, curated_ids


def validate(scenario, current=None, registry=None):
    document, records, register, baseline, proposals, curated = scenario

    return batch_registry.validate_additional_review_batches(
        register if registry is None else registry,
        records if current is None else current,
        baseline,
        proposals,
        curated,
    )


def load_simulated(document, registry):
    current_path = (
        ROOT / "data/osrs_requirement_reviews_v1.json"
    ).resolve()

    original_read = loader._read_json

    def simulated_read(path):
        if Path(path).resolve() == current_path:
            return copy.deepcopy(document)
        return original_read(path)

    with patch.object(
        loader, "_read_json", side_effect=simulated_read
    ), patch.object(
        loader, "load_review_batch_registry",
        return_value=copy.deepcopy(registry),
    ):
        return loader.load_staged_quest_requirements()


def test_real_registry_fingerprint_is_valid():
    registry = batch_registry.load_review_batch_registry()
    assert registry["schema_version"] == 1
    assert registry["baseline_review_count"] == 138
    from scripts.validate_osrs_phase6_review_approvals import validate as validate_phase6_review_approvals
    assert validate_phase6_review_approvals() is True


def test_registered_pending_reviews_accepted(scenario):
    assert validate(scenario) == frozenset({
        "biohazard",
        "a_kingdom_divided",
    })


@pytest.mark.parametrize("mutation", (
    "altered_evidence",
    "forged_fingerprint",
    "unauthorised_activation",
    "unapproved_status",
    "incorrect_curated_flag",
    "incorrect_revision",
    "duplicate_registration",
    "missing_registration",
    "missing_historical_review",
))
def test_invalid_registered_reviews_rejected(scenario, mutation):
    _, records, registry, _, _, _ = scenario
    records = copy.deepcopy(records)
    registry = copy.deepcopy(registry)

    if mutation == "altered_evidence":
        records["biohazard"]["review_notes"] = "Tampered"

    elif mutation == "forged_fingerprint":
        registry["batches"][0]["reviews"][0][
            "review_sha256"
        ] = "0" * 64

    elif mutation == "unauthorised_activation":
        records["biohazard"]["activation_status"] = "ACTIVATED"

    elif mutation == "unapproved_status":
        records["biohazard"]["review_status"] = "APPROVED"

    elif mutation == "incorrect_curated_flag":
        records["biohazard"]["existing_curated_record"] = False

    elif mutation == "incorrect_revision":
        records["biohazard"]["wiki_revision"] = 0

    elif mutation == "duplicate_registration":
        registry["batches"][0]["reviews"].append(
            copy.deepcopy(registry["batches"][0]["reviews"][0])
        )

    elif mutation == "missing_registration":
        registry["batches"] = []

    elif mutation == "missing_historical_review":
        records.pop("druidic_ritual")

    with pytest.raises(batch_registry.ReviewBatchRegistryError):
        validate(scenario, records, registry)


def test_loader_accepts_registered_pending_reviews(scenario):
    document, _, registry, _, _, _ = scenario

    loaded = load_simulated(document, registry)

    assert tuple(
        quest.quest_id for quest in loaded
    ) == loader._EXPECTED_IDS


def test_loader_rejects_unregistered_review(scenario):
    document, _, registry, _, _, _ = scenario

    document = copy.deepcopy(document)
    document["reviews"].append({
        "quest_id": "a_porcine_of_interest",
    })

    with pytest.raises(
        loader.StagingManifestError,
        match="Current review inventory differs",
    ):
        load_simulated(document, registry)


def test_loader_preserves_phase4_fingerprints(scenario):
    document, _, registry, _, _, _ = scenario

    document = copy.deepcopy(document)

    phase4 = next(
        record for record in document["reviews"]
        if record["quest_id"] == "the_fremennik_isles"
    )

    phase4["review_notes"] += " UNAUTHORISED CHANGE"

    with pytest.raises(
        loader.StagingManifestError,
        match="Phase 4 review evidence fingerprint mismatch",
    ):
        load_simulated(document, registry)


def test_modified_registry_file_rejected(tmp_path):
    original = batch_registry.REGISTRY_PATH.read_bytes()
    altered = tmp_path / "altered_registry.json"
    altered.write_bytes(original + b" ")

    with patch.object(
        batch_registry, "REGISTRY_PATH", altered
    ):
        with pytest.raises(
            batch_registry.ReviewBatchRegistryError,
            match="Pinned review-batch register fingerprint mismatch",
        ):
            batch_registry.load_review_batch_registry()
