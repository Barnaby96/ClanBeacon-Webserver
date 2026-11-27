"""Fail-closed validation of approved Phase 6 review-only batches 05 and 06.

No database, Git, activation, import of game modules or historical write.
It rechecks the frozen original evidence; approved ≠ activated.
"""
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_PINS = {'data/osrs_requirement_proposals_v1.json': 'b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416', 'data/osrs_requirement_reviews_v1.json': 'bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb', 'data/osrs_requirement_review_batches_v1.json': 'f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc', 'data/osrs_phase5_activation_record_v1.json': 'a263f6955021ef561ce8f3d194b74bf6f68014e5c81e2c7bd828a1201315796e', 'scripts/osrs_phase5_authorised_catalogue.py': '3400bcd07b023ee44181461ca280ec5a6b7d79d45cf9e26795db4ed1b4f69b42', 'utils/osrs_quest_data.py': '238362f39d12381d84e54411f3b923cb9f0a229337932e8fc1e155d8a331d851', 'utils/osrs_phase5_quest_resolver.py': 'f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c', 'utils/osrs_phase6_curated_corrections.py': '68f448b4a14862e5a3ea90ad4e3446552ff9361c94af1c94ba04021375fbd4ba', 'utils/osrs_phase6_curated_corrections_batch02.py': '184ba126ea28cac699cbc03090d21f086fb5d0b93c0d6026a2880178a5803e07', 'data/osrs_phase6_curated_corrections_authorisation_v1.json': '00b84624d198147da50653400753c421d3e6ee963e903b59e30746ba3d25e8ce', 'data/osrs_phase6_curated_corrections_authorisation_batch02_v1.json': 'e5d4e74f45b8fb9ab8b985262e8d412e97cf45aa5a961c1a48db1503e1fb94c2', 'tests/test_osrs_content_access.py': '270c462d4fea0b90075636e9f3c56699bc06991c69657a2e0606a34354dee7d7', 'scripts/run_clanbeacon_regression.py': '6a016a6498144e2a9b8abf5455ac254c443fc2262e0b483f2658f76e658e5515'}
APPROVAL_RECORDS = {'data/osrs_phase6_review_approval_batch01_v1.json': '8704cca96f58efa8bf994c5b9c16bc405019c2a63c707b4f6de3e7419571d59e', 'data/osrs_phase6_review_approval_batch02_v1.json': 'b149a86c66ddaff2debe9ba33e045fc7220e3c82f20db08b85276cbfe70506a5', 'data/osrs_phase6_review_approval_batch03_v1.json': 'da2dc2a76fbc4f677ca2de5ef9fd23b90a9f99dc92bf5f8e2d3ec576579b0fae', 'data/osrs_phase6_review_approval_batch04_v1.json': '3fff93b5ea97cc0a4bac1ee2a32b9bcec447eaffa5afbdc2ba614613a3572598', 'data/osrs_phase6_review_approval_batch05_v1.json': '5b4304e222df8888fcec33b973a7323b6d015779f9b6698c3b63c02eb61602b9', 'data/osrs_phase6_review_approval_batch06_v1.json': '64537cc1475f49333fabcc7429ef54048e6dc579141a666724df5dcc8ca18f2f'}
EXPECTED_IDS = {5: ['lunar_diplomacy', 'a_tail_of_two_cats'], 6: ['dragon_slayer_ii', 'dream_mentor', 'song_of_the_elves', 'the_fremennik_exiles', 'temple_of_the_eye', 'land_of_the_goblins', 'recipe_for_disaster_freeing_evil_dave', 'recipe_for_disaster_freeing_king_awowogei', 'recipe_for_disaster_freeing_skrach_uglogwee', 'recipe_for_disaster_freeing_the_goblin_generals', 'recipe_for_disaster_freeing_the_lumbridge_guide', 'recipe_for_disaster_freeing_the_mountain_dwarf']}
EXPECTED_FINDING_CODES = {'lunar_diplomacy': ['CURATED_HERBLORE_REQUIREMENT_OMITTED'], 'a_tail_of_two_cats': ['CURATED_DIRECT_PREREQUISITE_REDUNDANCY'], 'dragon_slayer_ii': [], 'dream_mentor': [], 'song_of_the_elves': ['APPROVED_PREREQUISITE_NOT_ACTIVATED'], 'the_fremennik_exiles': ['APPROVED_PREREQUISITE_NOT_ACTIVATED'], 'temple_of_the_eye': ['UNCURATED_DIRECT_PREREQUISITE_NOT_ACTIVATED'], 'land_of_the_goblins': ['IN_BATCH_UNCURATED_DIRECT_PREREQUISITE'], 'recipe_for_disaster_freeing_evil_dave': ['UNCURATED_RECIPE_FOR_DISASTER_CHAPTER'], 'recipe_for_disaster_freeing_king_awowogei': ['UNCURATED_RECIPE_FOR_DISASTER_CHAPTER'], 'recipe_for_disaster_freeing_skrach_uglogwee': ['UNCURATED_RECIPE_FOR_DISASTER_CHAPTER'], 'recipe_for_disaster_freeing_the_goblin_generals': ['UNCURATED_RECIPE_FOR_DISASTER_CHAPTER'], 'recipe_for_disaster_freeing_the_lumbridge_guide': ['UNCURATED_RECIPE_FOR_DISASTER_CHAPTER'], 'recipe_for_disaster_freeing_the_mountain_dwarf': ['UNCURATED_RECIPE_FOR_DISASTER_CHAPTER']}
ALLOWED_DEPENDENCY_ONLY_CODES = ['APPROVED_PREREQUISITE_NOT_ACTIVATED', 'IN_BATCH_UNCURATED_DIRECT_PREREQUISITE', 'UNCURATED_DIRECT_PREREQUISITE_NOT_ACTIVATED', 'UNCURATED_RECIPE_FOR_DISASTER_CHAPTER']
BASELINE_APPROVALS = 21


def require(condition, message):
    if not condition:
        raise ValueError("Phase 6 review batches 05/06 refused: " + message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def read_pinned(name, expected):
    path = ROOT / name
    require(path.is_file() and digest(path.read_bytes()) == expected, "Protected SHA-256 mismatch: " + name)
    return json.loads(path.read_text(encoding="utf-8-sig")) if path.suffix == ".json" else None


def verify_utc(value):
    require(type(value) is str and value.endswith("Z"), "Approval timestamp is not UTC")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(parsed.utcoffset() == timedelta(0), "Approval timestamp has wrong UTC offset")


def validate_batch(record, number, approved_ids, proposals, reviews, registered, existing_approved):
    ids = EXPECTED_IDS[number]
    require(record.get("schema_version") == 1 and record.get("purpose") == "PHASE6_INDEPENDENT_REQUIREMENTS_REVIEW_APPROVAL_BATCH", "Incorrect approval record type")
    require(record.get("batch_id") == f"phase6-review-approval-{number:03d}" and record.get("approval_status") == "APPROVED", "Unexpected batch identity")
    require(record.get("activation_status") == "NOT_ACTIVATED" and record.get("activation_authorised") is False, "Quest activation not authorised")
    for name in ("historical_reviews_modified", "historical_batches_modified", "curated_catalogue_modified", "database_modifications_authorised", "git_operations_authorised", "deployment_authorised"):
        require(record.get(name) is False, "Prohibited change scope: " + name)
    require(record.get("approved_quest_ids") == ids and isinstance(record.get("approvals"), list) and len(record["approvals"]) == len(ids), "Unexpected approval inventory")
    require(len(set(ids)) == len(ids) and not (set(ids) & existing_approved), "Duplicate or historical approval")
    require(type(record.get("protected_source_sha256")) is dict, "Missing source snapshot")
    for name, expected in SOURCE_PINS.items():
        require(record["protected_source_sha256"].get(name) == expected, "Recorded historical source pin mismatch: " + name)
    for name, expected in APPROVAL_RECORDS.items():
        if name.endswith(f"batch{number:02d}_v1.json") or (number == 5 and "batch06" in name):
            continue
        require(record["protected_source_sha256"].get(name) == expected, "Prior approval SHA snapshot mismatch: " + name)
    verify_utc(record["recorded_at_utc"])
    inventory=[]
    for entry,qid in zip(record["approvals"],ids):
        require(type(entry) is dict and entry.get("quest_id") == qid, "Wrong approval entry identity: " + qid)
        require(qid in proposals and qid in reviews and qid in registered, "Review source missing: " + qid)
        proposal=proposals[qid]
        review=reviews[qid]
        fingerprint=digest(canonical(review))
        require(fingerprint == registered[qid] == entry.get("original_review_sha256"), "Frozen review SHA mismatch: " + qid)
        require(review["review_status"] == "PENDING" and review["activation_status"] == "NOT_ACTIVATED" and review.get("approval") is None, "Frozen review status changed: " + qid)
        require(review["wiki_revision"] == proposal["wiki_revision"] and proposal["requirements_status"] == "FIELD_PRESENT", "Frozen source revision or requirement field changed: " + qid)
        require(entry["historical_review_status"] == "PENDING" and bool(review.get("reviewer_evidence_refs")), "Frozen review evidence missing: " + qid)
        findings=review["review_findings"]
        require(any(x["code"] == "INDEPENDENT_SOURCE_VERIFICATION" and x["status"] == "RESOLVED" for x in findings), "Independent source verification incomplete: " + qid)
        unresolved=[x["code"] for x in findings if x["status"] != "RESOLVED"]
        require(unresolved == EXPECTED_FINDING_CODES[qid], "Unexpected unresolved finding: " + qid)
        meta=entry.get("approval")
        require(type(meta) is dict and meta.get("scope") == "REQUIREMENTS_REVIEW_ONLY" and meta.get("wiki_revision") == review["wiki_revision"] and meta.get("approved_at_utc") == record["recorded_at_utc"] and meta.get("approved_by") == record["authorised_by"] and isinstance(meta.get("decision_notes"),str) and len(meta["decision_notes"]) > 100, "Approval scope or metadata inconsistent: " + qid)
        verify_utc(meta["approved_at_utc"])
        if number == 5:
            require(review["existing_curated_record"] is True and entry.get("reconciliation_status") == "INDEPENDENTLY_RECONCILED_LOCAL_CORRECTION_ACTIVE", "Missing Batch 5 local correction reconciliation: " + qid)
            require(unresolved == [entry.get("historical_unresolved_finding")], "Batch 5 finding differs: " + qid)
            require(entry["corrected_resolver_sha256"] == SOURCE_PINS["utils/osrs_phase5_quest_resolver.py"] and entry["correction_module_sha256"] == SOURCE_PINS["utils/osrs_phase6_curated_corrections_batch02.py"] and entry["correction_authorisation_sha256"] == SOURCE_PINS["data/osrs_phase6_curated_corrections_authorisation_batch02_v1.json"], "Batch 5 correction lineage mismatch: " + qid)
            require(entry["regression_checkpoint"] == "STEP_280_499_1142_OF_1142_PASS", "Missing Batch 5 verified test checkpoint")
            authorisation=read_pinned("data/osrs_phase6_curated_corrections_authorisation_batch02_v1.json", SOURCE_PINS["data/osrs_phase6_curated_corrections_authorisation_batch02_v1.json"])
            correction=next((item for item in authorisation["corrections"] if item["quest_id"] == qid),None)
            require(correction is not None and correction["corrected_direct_skill_requirements"] == review["proposed_direct_skill_requirements"] and set(correction["corrected_direct_prerequisite_quest_ids"]) == set(review["proposed_direct_prerequisite_quest_ids"]), "Batch 5 corrected facts differ: " + qid)
            require(correction["independent_review_approved"] is False, "Immutable original correction authorisation incorrectly claims approval")
        else:
            require(entry.get("historical_activation_status") == "NOT_ACTIVATED" and entry.get("source_verification") == "RESOLVED" and entry.get("requirements_verified_without_activation") is True and isinstance(entry.get("scope_limitation"),str) and len(entry["scope_limitation"]) > 45, "Missing Batch 6 non-activation boundary: " + qid)
            require(entry.get("historical_unresolved_findings") == unresolved and set(unresolved).issubset(ALLOWED_DEPENDENCY_ONLY_CODES), "Unresolved non-dependency issue cannot be review-approved: " + qid)
            observations=proposal.get("observations")
            require(type(observations) is dict, "Missing frozen source observations: " + qid)
            skills=(observations.get("skills") or {}).get("skills")
            prerequisites=(observations.get("prerequisites") or {}).get("direct_candidates")
            require(type(skills) is list and type(prerequisites) is list, "Incomplete frozen source structure: " + qid)
            levels={x["skill"]:x["level"] for x in skills}
            boosts={x["skill"]:x["boostable"] for x in skills}
            starts={x["skill"]:x["required_to_start"] for x in skills}
            direct=[x["target_quest_id"] for x in prerequisites]
            require(len(skills) == len(levels) and len(direct) == len(set(direct)), "Duplicate direct source requirement: " + qid)
            require(levels == review["proposed_direct_skill_requirements"] == entry["reviewed_direct_skill_requirements"], "Source skill threshold differs: " + qid)
            require(boosts == entry["reviewed_direct_skill_boostability"] and starts == entry["reviewed_skill_required_to_start"] and all(x in ("yes","no") for x in boosts.values()) and all(x in ("yes","no") for x in starts.values()) and all(type(x) is int and x >= 1 for x in levels.values()), "Unknown or differing start/boostability flags: " + qid)
            require(set(direct) == set(review["proposed_direct_prerequisite_quest_ids"]) == set(entry["reviewed_direct_prerequisite_quest_ids"]), "Source direct prerequisites differ: " + qid)
            require(entry.get("independent_wiki_reference") in review["reviewer_evidence_refs"] or entry.get("independent_wiki_reference").startswith("https://oldschool.runescape.wiki/w/Recipe_for_Disaster/"), "Source link mismatch: " + qid)
            for key in ("conditional_skill_lines",):
                require(not (observations.get("skills") or {}).get(key), "Unresolved conditional skill model boundary: " + qid)
            for key in ("direct_review", "other_nested_review", "mixed_completion_review", "top_level_completion_review"):
                require(not (observations.get("prerequisites") or {}).get(key), "Unresolved special prerequisite parsing: " + qid)
            if (observations.get("skills") or {}).get("review_items"):
                require(qid == "dream_mentor" and not skills and any(x["code"] == "COMBAT_REQUIREMENT_SCOPE_BOUNDARY" and x["status"] == "RESOLVED" for x in findings), "Unresolved exceptional skill condition: " + qid)
        inventory.append({'quest_id':qid,'wiki_revision':review['wiki_revision'],'original_review_sha256':fingerprint,'scope':'REQUIREMENTS_REVIEW_ONLY'})
        approved_ids.add(qid)
    require(digest(canonical(inventory)) == record["approval_inventory_sha256"], "Batch reconstructed approval inventory hash mismatch")
    return len(ids)


def validate():
    for name,sha in SOURCE_PINS.items():
        read_pinned(name,sha)
    for name,sha in APPROVAL_RECORDS.items():
        read_pinned(name,sha)
    proposals_rows=read_pinned('data/osrs_requirement_proposals_v1.json',SOURCE_PINS['data/osrs_requirement_proposals_v1.json'])['proposals']
    review_rows=read_pinned('data/osrs_requirement_reviews_v1.json',SOURCE_PINS['data/osrs_requirement_reviews_v1.json'])['reviews']
    registry_batches=read_pinned('data/osrs_requirement_review_batches_v1.json',SOURCE_PINS['data/osrs_requirement_review_batches_v1.json'])['batches']
    proposals={x['quest_id']:x for x in proposals_rows}
    reviews={x['quest_id']:x for x in review_rows}
    registered={x['quest_id']:x['review_sha256'] for b in registry_batches for x in b['reviews']}
    require(len(proposals_rows) == len(proposals) == 214 and len(review_rows) == len(reviews) == 212 and len(registered) == 74, "Historical source inventory changed")
    prior=set()
    for i in range(1,5):
        name=f'data/osrs_phase6_review_approval_batch{i:02d}_v1.json'
        old=read_pinned(name, APPROVAL_RECORDS[name])
        require(type(old.get('approved_quest_ids')) is list,"Historical approvals list changed")
        for q in old['approved_quest_ids']:
            require(q not in prior,"Duplicate prior approval")
            prior.add(q)
    require(len(prior) == BASELINE_APPROVALS,"Unexpected historical approval count")
    approved=set(prior)
    n5=validate_batch(read_pinned('data/osrs_phase6_review_approval_batch05_v1.json',APPROVAL_RECORDS['data/osrs_phase6_review_approval_batch05_v1.json']),5,approved,proposals,reviews,registered,approved)
    n6=validate_batch(read_pinned('data/osrs_phase6_review_approval_batch06_v1.json',APPROVAL_RECORDS['data/osrs_phase6_review_approval_batch06_v1.json']),6,approved,proposals,reviews,registered,approved)
    require(n5 == 2 and n6 == 12 and len(approved) == 35,"Unexpected final approval total")
    print("PHASE 6 BATCH 5: 2/2 REQUIREMENTS-REVIEW-ONLY PASS")
    print("PHASE 6 BATCH 6: 12/12 DELEGATED REQUIREMENTS-REVIEW-ONLY PASS")
    print("Cumulative independently reviewed approvals: 35")
    print("Historical pending reviews unchanged: 74; still on review-only hold: 39")
    print("Quest activations, historical modifications and database connects: 0")
    return True


if __name__ == "__main__":
    validate()
