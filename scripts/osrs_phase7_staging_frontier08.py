"""Phase 7 eighth frontier: one *supplemental-evidence-only* quest preview.

A Porcine of Interest had FIELD_ABSENT in the frozen importer, which is
NOT equivalent to a verified empty requirements field. This module consumes
a separate, auditable, source-attributed record of public observations.
It NEVER repairs the frozen data or resolves the historical source finding.
Its QuestRequirement is a structural preview, NOT an eligibility predicate.
Membership, items and Sourhog combat remain explicitly UNMEASURED.
"""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from scripts.osrs_phase7_staging_frontier07 import build_phase7_seventh_frontier_preview
from utils.osrs_quest_requirements import QuestRequirement, resolve_quest_skill_requirements
from utils.osrs_phase5_quest_resolver import get_phase5_curated_quest_requirements

ROOT = Path(__file__).resolve().parents[1]
QUEST_ID = "a_porcine_of_interest"
EVIDENCE_FILE = "data/osrs_phase7_missing_source_evidence_280521.json"
EVIDENCE_SHA256 = "ed7787da522de423c6a4916d3ba2298fc1a572ec8a83212ec6183315af0686d8"
SOURCE_PINS = {
    "data/osrs_phase6_review_approval_batch01_v1.json": "8704cca96f58efa8bf994c5b9c16bc405019c2a63c707b4f6de3e7419571d59e",
    "data/osrs_phase6_review_approval_batch02_v1.json": "b149a86c66ddaff2debe9ba33e045fc7220e3c82f20db08b85276cbfe70506a5",
    "data/osrs_phase6_review_approval_batch03_v1.json": "da2dc2a76fbc4f677ca2de5ef9fd23b90a9f99dc92bf5f8e2d3ec576579b0fae",
    "data/osrs_phase6_review_approval_batch04_v1.json": "3fff93b5ea97cc0a4bac1ee2a32b9bcec447eaffa5afbdc2ba614613a3572598",
    "data/osrs_phase6_review_approval_batch05_v1.json": "5b4304e222df8888fcec33b973a7323b6d015779f9b6698c3b63c02eb61602b9",
    "data/osrs_phase6_review_approval_batch06_v1.json": "64537cc1475f49333fabcc7429ef54048e6dc579141a666724df5dcc8ca18f2f",
    "data/osrs_phase6_review_approval_batch07_v1.json": "b82501fe5b619cce90c510a6ff263baceaeb34ffe6a05f73dac920f156f42505",
    "data/osrs_phase6_review_approval_batch08_v1.json": "865c2a214aa2db2187cfa5f7d8a8301d690e1903827cad23d1a24bad803ddc24",
    "data/osrs_phase6_review_approval_batch09_v1.json": "e4e6258fab341c70a47ef0dc04fec35abbf5aafb8b5993fc44226c88b563e87a",
    "data/osrs_phase6_review_approval_batch10_v1.json": "2c75ff58cbe716460641c14d70d27a56091b885c9d00dcd0b2160551a2071eb8",
    "data/osrs_phase6_review_approval_batch11_v1.json": "c82aba9d75dea4e3646e179258ac1babe91c33d572342a02a629236e93819c1d",
    "data/osrs_phase6_review_approval_batch12_v1.json": "f3c87ce584d4619e6e799782a154329264780b13115a27b39e4e2b88c94942e1",
    "data/osrs_requirement_proposals_v1.json": "b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416",
    "data/osrs_requirement_review_batches_v1.json": "f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc",
    "data/osrs_requirement_reviews_v1.json": "bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb",
    "scripts/osrs_phase5_authorised_catalogue.py": "3400bcd07b023ee44181461ca280ec5a6b7d79d45cf9e26795db4ed1b4f69b42",
    "scripts/osrs_phase7_staging_frontier02.py": "35de3ad83ff0a2b5d1ba8bbfb0ad8ff5de6c7b55717a09adc48520fbf295f2b1",
    "scripts/osrs_phase7_staging_frontier03.py": "ac68948bc2b2ec11b786a6b20c7ea32bc80bc73617c42d69add6b66970a11eb8",
    "scripts/osrs_phase7_staging_frontier04.py": "83530384e1672ea3baa3bd7ffce34c61d2a55e77f8bb3d7b792c51bd49ce927b",
    "scripts/osrs_phase7_staging_frontier05.py": "f876ab9d8c688de5837eba6a38a56dfd2947094863de22ea0ede23116428d019",
    "scripts/osrs_phase7_staging_frontier06.py": "47ddcaa64ee2596ae1f3f8565d72c209e1415f16fa36a2dc8799eb75422696ee",
    "scripts/osrs_phase7_staging_frontier07.py": "14d0f3b545ba9c63024283872467b759167f69cd29ef9985e082a3c8d7903e81",
    "scripts/osrs_phase7_staging_preview.py": "183473f4912a7b852793940fe93ab45c2026a4203398fe13edde8ae769cab8af",
    "scripts/run_clanbeacon_regression.py": "6a016a6498144e2a9b8abf5455ac254c443fc2262e0b483f2658f76e658e5515",
    "scripts/validate_osrs_phase6_review_approvals.py": "90425ea39f1e9583d4b602e4b965cbb16fd7bde92ac1cc506bc7490c1577753b",
    "utils/board_generation.py": "d4a138c13b320604237aeca3808ef9f4ce95eacfda6abe88ce23f6a0ea2c5446",
    "utils/osrs_phase5_quest_resolver.py": "f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c",
    "utils/osrs_phase6_curated_corrections.py": "68f448b4a14862e5a3ea90ad4e3446552ff9361c94af1c94ba04021375fbd4ba",
    "utils/osrs_phase6_curated_corrections_batch02.py": "184ba126ea28cac699cbc03090d21f086fb5d0b93c0d6026a2880178a5803e07",
    "utils/osrs_quest_data.py": "238362f39d12381d84e54411f3b923cb9f0a229337932e8fc1e155d8a331d851",
    "utils/osrs_quest_requirements.py": "3b5884ef8ca00fc5dff277c9f5a7b1fea932eca2371572e9efd02d2464eaf2e7"
}
UNRESOLVED = ("MISSING_FIELD_VERIFICATION_NOT_APPROVED",)
UNMEASURED_ACCESS = (
    "Members-only account access cannot be established from a skill profile",
    "Rope and knife/slash weapon availability not measured",
    "Ability to defeat level-37 Sourhog not measured",
    "Original frozen requirements field is absent; historical review finding is unresolved",
)


def require(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError("Phase 7 eighth frontier refused: " + message)


def digest(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(value,sort_keys=True,separators=(",", ":"),
                      ensure_ascii=False,allow_nan=False).encode("utf-8")


def load(path: str):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


@dataclass(frozen=True)
class Phase7EighthFrontierPreview:
    previous_frontier: object
    preview_catalogue: tuple[QuestRequirement,...]
    added_quest_ids: tuple[str,...]
    evidence_status: str
    frozen_requirements_status: str
    published_direct_requirements: str
    unresolved_findings: dict[str,tuple[str,...]]
    unmodelled_access: dict[str,tuple[str,...]]
    missing_field_exception_is_historical_resolution: bool = False
    source_verified_for_preview_only: bool = True
    activation_authorised: bool = False
    automatic_eligibility_authorised: bool = False


def build_phase7_eighth_frontier_preview() -> Phase7EighthFrontierPreview:
    """Build 151 live + 61 non-operational staged = 212; NOT eligibility."""
    for path,expected in SOURCE_PINS.items():
        require(digest((ROOT / path).read_bytes()) == expected,
                "Protected input changed: " + path)
    evidence_bytes=(ROOT / EVIDENCE_FILE).read_bytes()
    require(digest(evidence_bytes)==EVIDENCE_SHA256,
            "Independent public evidence fingerprint changed")
    e=json.loads(evidence_bytes)
    pdoc=load("data/osrs_requirement_proposals_v1.json")
    rdoc=load("data/osrs_requirement_reviews_v1.json")
    proposals=[x for x in pdoc["proposals"] if x["quest_id"]==QUEST_ID]
    reviews=[x for x in rdoc["reviews"] if x["quest_id"]==QUEST_ID]
    require(len(proposals)==len(reviews)==1 and
            len(pdoc["proposals"])==214 and len(rdoc["reviews"])==212,
            "Frozen proposal/review inventory changed")
    p,r=proposals[0],reviews[0]
    require(e["quest_id"]==QUEST_ID and e["schema_version"]==1 and
            e["frozen_wiki_revision"]==p["wiki_revision"]==r["wiki_revision"]==15367468 and
            e["frozen_proposal_sha256"]==digest(canonical(p)) and
            e["frozen_historical_review_sha256"]==digest(canonical(r)) and
            p["requirements_status"]==e["frozen_requirements_status"]=="FIELD_ABSENT" and
            p["requirements_wikitext"] is None and
            p["observations"]=={"skills":None,"prerequisites":None,"progression":None} and
            r["review_status"]=="PENDING" and
            r["activation_status"]=="NOT_ACTIVATED" and
            r["proposed_direct_skill_requirements"]=={} and
            r["proposed_direct_prerequisite_quest_ids"]==[],
            "Historical FIELD_ABSENT source has been changed or misrepresented")
    unresolved=tuple(sorted(x["code"] for x in r["review_findings"]
                            if x.get("status")!="RESOLVED"))
    require(unresolved==UNRESOLVED and
            e["historical_finding_remains_unresolved"]==UNRESOLVED[0] and
            e["historical_review_resolved"] is False,
            "Missing field historical finding was silently resolved")
    sources=e["published_source_observations"]
    require(sources["wiki_quest_page"]["url"]==
            "https://oldschool.runescape.wiki/w/A_Porcine_of_Interest" and
            sources["wiki_quest_page"]["reported_quest_requirements"]=="None" and
            sources["wiki_quest_page"]["membership"]=="Members only" and
            sources["wiki_quest_page"]["enemy_to_defeat"]=="Sourhog (level 37)" and
            sources["official_2020_update_archived_on_wiki"]["reported_start_skill_requirements"]=="None" and
            sources["wiki_requirements_index"]["reported_required_skill_levels"]=="None",
            "Published independent observations changed")
    interpreted=e["independent_preview_interpretation"]
    require(interpreted["direct_skill_thresholds"]=={} and
            interpreted["completed_quest_prerequisite_ids"]==[] and
            interpreted["missing_frozen_field_remains_present"] is True and
            all(interpreted[k] is True for k in (
               "members_access_unmeasured","required_items_unmeasured",
               "combat_capability_unmeasured","recommended_combat_level_is_not_requirement",
               "recommended_agility_shortcut_is_not_requirement")) and
            e["scope"]=="SUPPLEMENTAL_PUBLIC_EVIDENCE_FOR_NON_OPERATIONAL_STRUCTURAL_PREVIEW_ONLY" and
            e["activation_authorised"] is False and
            e["automatic_eligibility_authorised"] is False and
            e["database_access_authorised"] is False and
            e["git_authorised"] is False and
            e["deployment_authorised"] is False,
            "Unmeasured access or preview-only scope changed")
    previous=build_phase7_seventh_frontier_preview()
    require(previous.activation_authorised is False and
            previous.automatic_eligibility_authorised is False and
            len(previous.preview_catalogue)==211 and
            len({x.quest_id for x in previous.preview_catalogue})==211 and
            previous.excluded_missing_source==(QUEST_ID,) and
            QUEST_ID not in {x.quest_id for x in previous.preview_catalogue},
            "Previous 211-quest preview boundary changed")
    require(len(get_phase5_curated_quest_requirements())==151,
            "Active catalogue size changed")
    # Zero direct requirements are supported by explicit independent public
    # evidence, never inferred from the frozen absent field. Non-skill access
    # remains outside this structural QuestRequirement and always unmeasured.
    entry=QuestRequirement(
        quest_id=QUEST_ID,display_name=p["wiki_page_title"],
        direct_skill_requirements=dict(interpreted["direct_skill_thresholds"]),
        direct_skill_boostability={},
        prerequisite_quest_ids=tuple(interpreted["completed_quest_prerequisite_ids"]),
    )
    catalogue=tuple(previous.preview_catalogue)+(entry,)
    require(len(catalogue)==len({q.quest_id for q in catalogue})==212 and
            catalogue[:211]==previous.preview_catalogue and
            catalogue[-1]==entry and
            not entry.direct_skill_requirements and
            not entry.prerequisite_quest_ids and
            not entry.direct_skill_boostability,
            "Source-evidenced structural preview changed")
    closure=resolve_quest_skill_requirements((QUEST_ID,),catalogue)
    require(closure.quest_ids==(QUEST_ID,) and
            closure.effective_skill_requirements=={},
            "Expected published no-direct-skill structural closure changed")
    return Phase7EighthFrontierPreview(
        previous_frontier=previous,
        preview_catalogue=catalogue,added_quest_ids=(QUEST_ID,),
        evidence_status="SUPPLEMENTAL_VERIFIED_PREVIEW_ONLY",
        frozen_requirements_status="FIELD_ABSENT",
        published_direct_requirements="NONE_PUBLISHED_IN_TWO_INDEPENDENT_OFFICIAL/WIKI_RECORDS",
        unresolved_findings={QUEST_ID:UNRESOLVED},
        unmodelled_access={QUEST_ID:UNMEASURED_ACCESS},
    )
