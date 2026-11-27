"""Immutable, review-only, non-activation Phase 6 Batch 8 validation.

Approvals verify frozen source facts INCLUDING bypasses and milestones.
They expressly DO NOT authorise unconditional player eligibility or activation.
"""
import hashlib
import json
from datetime import datetime,timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE_PINS={'data/osrs_phase5_activation_record_v1.json': 'a263f6955021ef561ce8f3d194b74bf6f68014e5c81e2c7bd828a1201315796e', 'data/osrs_phase6_curated_corrections_authorisation_batch02_v1.json': 'e5d4e74f45b8fb9ab8b985262e8d412e97cf45aa5a961c1a48db1503e1fb94c2', 'data/osrs_phase6_curated_corrections_authorisation_v1.json': '00b84624d198147da50653400753c421d3e6ee963e903b59e30746ba3d25e8ce', 'data/osrs_phase6_review_approval_batch01_v1.json': '8704cca96f58efa8bf994c5b9c16bc405019c2a63c707b4f6de3e7419571d59e', 'data/osrs_phase6_review_approval_batch02_v1.json': 'b149a86c66ddaff2debe9ba33e045fc7220e3c82f20db08b85276cbfe70506a5', 'data/osrs_phase6_review_approval_batch03_v1.json': 'da2dc2a76fbc4f677ca2de5ef9fd23b90a9f99dc92bf5f8e2d3ec576579b0fae', 'data/osrs_phase6_review_approval_batch04_v1.json': '3fff93b5ea97cc0a4bac1ee2a32b9bcec447eaffa5afbdc2ba614613a3572598', 'data/osrs_phase6_review_approval_batch05_v1.json': '5b4304e222df8888fcec33b973a7323b6d015779f9b6698c3b63c02eb61602b9', 'data/osrs_phase6_review_approval_batch06_v1.json': '64537cc1475f49333fabcc7429ef54048e6dc579141a666724df5dcc8ca18f2f', 'data/osrs_phase6_review_approval_batch07_v1.json': 'b82501fe5b619cce90c510a6ff263baceaeb34ffe6a05f73dac920f156f42505', 'data/osrs_requirement_proposals_v1.json': 'b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416', 'data/osrs_requirement_review_batches_v1.json': 'f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc', 'data/osrs_requirement_reviews_v1.json': 'bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb', 'scripts/osrs_phase5_authorised_catalogue.py': '3400bcd07b023ee44181461ca280ec5a6b7d79d45cf9e26795db4ed1b4f69b42', 'scripts/run_clanbeacon_regression.py': '6a016a6498144e2a9b8abf5455ac254c443fc2262e0b483f2658f76e658e5515', 'scripts/validate_osrs_phase6_review_batch07.py': '9473f20b87a2ebc049532e573d6d44165477471bc525e1a907cbd15f2d5f094c', 'scripts/validate_osrs_phase6_review_batches_05_06.py': '2461d88ac8e624b26c1d072eb9fc7b2ad41d445ffa63936100d50af33fb576e5', 'tests/test_osrs_content_access.py': '270c462d4fea0b90075636e9f3c56699bc06991c69657a2e0606a34354dee7d7', 'utils/osrs_phase5_quest_resolver.py': 'f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c', 'utils/osrs_phase6_curated_corrections.py': '68f448b4a14862e5a3ea90ad4e3446552ff9361c94af1c94ba04021375fbd4ba', 'utils/osrs_phase6_curated_corrections_batch02.py': '184ba126ea28cac699cbc03090d21f086fb5d0b93c0d6026a2880178a5803e07', 'utils/osrs_quest_data.py': '238362f39d12381d84e54411f3b923cb9f0a229337932e8fc1e155d8a331d851'}
PREVIOUS_RECORDS={'data/osrs_phase6_review_approval_batch01_v1.json': '8704cca96f58efa8bf994c5b9c16bc405019c2a63c707b4f6de3e7419571d59e', 'data/osrs_phase6_review_approval_batch02_v1.json': 'b149a86c66ddaff2debe9ba33e045fc7220e3c82f20db08b85276cbfe70506a5', 'data/osrs_phase6_review_approval_batch03_v1.json': 'da2dc2a76fbc4f677ca2de5ef9fd23b90a9f99dc92bf5f8e2d3ec576579b0fae', 'data/osrs_phase6_review_approval_batch04_v1.json': '3fff93b5ea97cc0a4bac1ee2a32b9bcec447eaffa5afbdc2ba614613a3572598', 'data/osrs_phase6_review_approval_batch05_v1.json': '5b4304e222df8888fcec33b973a7323b6d015779f9b6698c3b63c02eb61602b9', 'data/osrs_phase6_review_approval_batch06_v1.json': '64537cc1475f49333fabcc7429ef54048e6dc579141a666724df5dcc8ca18f2f', 'data/osrs_phase6_review_approval_batch07_v1.json': 'b82501fe5b619cce90c510a6ff263baceaeb34ffe6a05f73dac920f156f42505'}
BATCH08_SHA="865c2a214aa2db2187cfa5f7d8a8301d690e1903827cad23d1a24bad803ddc24"
EXPECTED={'enakhras_lament': {'findings': ['VERIFIED_FIREMAKING_BYPASS_NOT_MODELLED'], 'wiki': 'https://oldschool.runescape.wiki/w/Enakhra%27s_Lament', 'scope': '45 Firemaking is listed but not mandatory: examining braziers can be bypassed by trial and error. The current flat model must not treat it as unavoidable.', 'notes': 'The frozen proposal and independently reviewed Wiki agree on 50 Crafting (unboostable), 45 Firemaking (boostable), 43 Prayer (unboostable) and 39 Magic (boostable), all not required at start, and zero direct completed quests. The Wiki documents the optional brazier-investigation method; 45 Firemaking is NOT an unavoidable requirement. Review-only source reconciliation; no automatic player access verdict or activation.', 'conditions': ['OPTIONAL_45_FIREMAKING_BRAZIER_INSPECTION'], 'skills': {'crafting': 50, 'firemaking': 45, 'prayer': 43, 'magic': 39}, 'boosts': {'crafting': 'no', 'firemaking': 'yes', 'prayer': 'no', 'magic': 'yes'}, 'starts': {'crafting': 'no', 'firemaking': 'no', 'prayer': 'no', 'magic': 'no'}, 'prereqs': []}, 'miniquest_curse_of_the_empty_lord': {'findings': ['STARTED_QUEST_MILESTONES_NOT_MODELLED', 'CONDITIONAL_PRAYER_ACCESS_NOT_MODELLED'], 'wiki': 'https://oldschool.runescape.wiki/w/Curse_of_the_Empty_Lord', 'scope': 'Desert Treasure I and The Restless Ghost must be STARTED, not necessarily completed; 31 Prayer is only necessary for some route sequences and must not be unconditional.', 'notes': 'The frozen proposal and independently reviewed Wiki confirm unboostable 53 Thieving required to start for the ring of visibility, and 31 Prayer unboostable but not required to start and conditional on the Edgeville Monastery route. Desert Treasure I and The Restless Ghost must only be STARTED. There are no direct completed-quest prerequisites. This review-only decision expressly blocks promotion of started milestones to completion requirements or unconditional Prayer gating.', 'conditions': ['STARTED_DESERT_TREASURE_I', 'STARTED_THE_RESTLESS_GHOST', 'CONDITIONAL_31_PRAYER_BY_ROUTE'], 'skills': {'thieving': 53, 'prayer': 31}, 'boosts': {'thieving': 'no', 'prayer': 'no'}, 'starts': {'thieving': 'yes', 'prayer': 'no'}, 'prereqs': []}, 'rag_and_bone_man_ii': {'findings': ['DEFENCE_REQUIREMENT_BYPASS_UNMODELLED', 'PARTIAL_QUEST_PROGRESSION_NOT_MODELLED', 'UNCURATED_DIRECT_PREREQUISITE'], 'wiki': 'https://oldschool.runescape.wiki/w/Rag_and_Bone_Man_II', 'scope': '20 Defence is optional if a basilisk shield workaround is used; Creature of Fenkenstrain requires partial progression, not completion; Skippy and the Mogres remains unactivated.', 'notes': 'The published Wiki and frozen reviewed source list 40 boostable Slayer and 20 unboostable Defence, both not required to start. The Wiki expressly documents a way to defeat basilisks without the mirror shield so Defence 20 is NOT compulsory. Rag and Bone Man I and Skippy and the Mogres are completed prerequisites; Creature of Fenkenstrain is only partially completed for access. The separate unactivated predecessor and alternative method block full eligibility and activation.', 'conditions': ['OPTIONAL_20_DEFENCE_MIRROR_SHIELD', 'PARTIAL_CREATURE_OF_FENKENSTRAIN', 'UNACTIVATED_SKIPPY_AND_THE_MOGRES'], 'skills': {'slayer': 40, 'defence': 20}, 'boosts': {'slayer': 'yes', 'defence': 'no'}, 'starts': {'slayer': 'no', 'defence': 'no'}, 'prereqs': ['rag_and_bone_man_i', 'miniquest_skippy_and_the_mogres']}, 'rum_deal': {'findings': ['FISHING_BYPASS_NOT_MODELLED'], 'wiki': 'https://oldschool.runescape.wiki/w/Rum_Deal', 'scope': '50 Fishing is bypassable using five Karamthulhus obtained from Zombie swabs or pirates; source listing must not become an unconditional eligibility threshold.', 'notes': 'The published Wiki and frozen reviewed source agree: 42 Crafting, 40 Farming and 47 Prayer are boostable and not required to start; 42 Slayer is unboostable and required to start; 50 Fishing is boostable and not required to start. Zogre Flesh Eaters and Priest in Peril are the direct completed quests. Obtaining five Karamthulhus from Zombie swabs or pirates bypasses Fishing 50. Review-only approval verifies that alternative, not an unconditional Fishing gate.', 'conditions': ['OPTIONAL_50_FISHING_KARAMTHULHU_ALTERNATIVE'], 'skills': {'crafting': 42, 'farming': 40, 'prayer': 47, 'slayer': 42, 'fishing': 50}, 'boosts': {'crafting': 'yes', 'farming': 'yes', 'prayer': 'yes', 'slayer': 'no', 'fishing': 'yes'}, 'starts': {'crafting': 'no', 'farming': 'no', 'prayer': 'no', 'slayer': 'yes', 'fishing': 'no'}, 'prereqs': ['zogre_flesh_eaters', 'priest_in_peril']}}
EXPECTED_IDS=['enakhras_lament', 'miniquest_curse_of_the_empty_lord', 'rag_and_bone_man_ii', 'rum_deal']
APPROVER="ClanBeacon organiser (standing delegated technical adjudication in ChatGPT)"


def require(ok,message):
    if not ok:raise ValueError('Phase 6 Batch 8 validation refused: '+message)


def digest(raw):return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')


def read_pinned(name,expected):
    path=ROOT/name
    require(path.is_file() and digest(path.read_bytes())==expected,'Protected fingerprint mismatch: '+name)
    if name.endswith('.json'):
        return json.loads(path.read_text(encoding='utf-8-sig'))
    return None


def validate():
    for name,pin in SOURCE_PINS.items():read_pinned(name,pin)
    previous=[];seen=set()
    for name,expected in PREVIOUS_RECORDS.items():
        record=read_pinned(name,expected)
        require(record.get('activation_status')=='NOT_ACTIVATED' and record.get('activation_authorised') is False,'Previous approval scope changed: '+name)
        ids=record.get('approved_quest_ids')
        require(type(ids) is list and len(set(ids))==len(ids) and not set(ids).intersection(seen),'Previous review approval duplicates')
        seen.update(ids)
        previous.append({'batch_id':record['batch_id'],'record_sha256':expected,'approved_quest_count':len(ids)})
    require(len(seen)==43,'Expected exactly 43 previous approvals')
    record=read_pinned('data/osrs_phase6_review_approval_batch08_v1.json',BATCH08_SHA)
    require(type(record) is dict and record.get('schema_version')==1 and record.get('purpose')=='PHASE6_INDEPENDENT_REQUIREMENTS_REVIEW_APPROVAL_BATCH' and record.get('batch_id')=='phase6-review-approval-008' and record.get('approval_status')=='APPROVED','Unexpected Batch 8 identity')
    require(record.get('activation_status')=='NOT_ACTIVATED' and record.get('activation_authorised') is False and record.get('authorised_by')==APPROVER and record.get('approval_mode')=='STANDING_DELEGATION_REQUIREMENTS_REVIEW_ONLY','Unexpected authorisation scope')
    for flag in ('historical_reviews_modified','historical_batches_modified','curated_catalogue_modified','database_modifications_authorised','git_operations_authorised','deployment_authorised','automatic_eligibility_claim_authorised','exceptional_access_modelling_completed'):
        require(record.get(flag) is False,'Prohibited approval scope: '+flag)
    require(record.get('previous_approval_batches')==previous,'Previous batch chain changed')
    require(record.get('protected_source_sha256')==SOURCE_PINS,'Frozen snapshot changed')
    ids=record.get('approved_quest_ids')
    require(ids==EXPECTED_IDS and len(ids)==4 and not (set(ids)&seen),'Unexpected Batch 8 reviewed quest ids')
    entries=record.get('approvals')
    require(type(entries) is list and len(entries)==4,'Wrong batch count')
    recorded=record.get('recorded_at_utc')
    require(type(recorded) is str and recorded.endswith('Z') and datetime.fromisoformat(recorded.replace('Z','+00:00')).utcoffset()==timedelta(0),'Invalid UTC timestamp')
    proposals=read_pinned('data/osrs_requirement_proposals_v1.json',SOURCE_PINS['data/osrs_requirement_proposals_v1.json'])['proposals']
    reviews=read_pinned('data/osrs_requirement_reviews_v1.json',SOURCE_PINS['data/osrs_requirement_reviews_v1.json'])['reviews']
    registry_batches=read_pinned('data/osrs_requirement_review_batches_v1.json',SOURCE_PINS['data/osrs_requirement_review_batches_v1.json'])['batches']
    require(len(proposals)==214 and len(reviews)==212,'Frozen history counts changed')
    proposals={r['quest_id']:r for r in proposals};reviews={r['quest_id']:r for r in reviews}
    registered={r['quest_id']:r['review_sha256'] for batch in registry_batches for r in batch['reviews']}
    require(len(registered)==74,'Frozen pending registry count changed')
    reconstructed=[]
    for q,entry in zip(ids,entries):
        spec=EXPECTED[q];rv=reviews[q];proposal=proposals[q]
        require(type(entry) is dict and entry.get('quest_id')==q,'Wrong approval entry identity: '+q)
        fingerprint=digest(canonical(rv))
        require(fingerprint==registered[q]==entry.get('original_review_sha256'),'Historical review fingerprint differs: '+q)
        require(rv.get('review_status')=='PENDING' and rv.get('activation_status')=='NOT_ACTIVATED' and rv.get('approval') is None and rv.get('existing_curated_record') is False,'Historical review state changed: '+q)
        require(entry.get('historical_review_status')=='PENDING' and entry.get('historical_activation_status')=='NOT_ACTIVATED' and entry.get('source_verification')=='RESOLVED','Approval entry changes historical review status: '+q)
        require(proposal.get('requirements_status')=='FIELD_PRESENT' and proposal.get('wiki_revision')==rv.get('wiki_revision'),'Frozen Wiki revision mismatch: '+q)
        findings=rv['review_findings']
        require(any(f.get('code')=='INDEPENDENT_SOURCE_VERIFICATION' and f.get('status')=='RESOLVED' for f in findings),'Independent verification not resolved: '+q)
        unresolved=[f['code'] for f in findings if f['status']!='RESOLVED']
        require(unresolved==spec['findings']==entry.get('historical_unresolved_findings'),'Unresolved finding inventory changed: '+q)
        observations=proposal.get('observations') or {}
        skillobs=(observations.get('skills') or {}).get('skills')
        prereqobs=(observations.get('prerequisites') or {}).get('direct_candidates')
        require(type(skillobs) is list and type(prereqobs) is list,'Frozen skill/prerequisite observations missing: '+q)
        require(len(skillobs)==len(spec['skills']) and len(prereqobs)==len(spec['prereqs']),'Unexpected source row count: '+q)
        skills={row['skill']:row['level'] for row in skillobs}
        boosts={row['skill']:row['boostable'] for row in skillobs}
        starts={row['skill']:row['required_to_start'] for row in skillobs}
        prereqs=[row['target_quest_id'] for row in prereqobs]
        require(len(skills)==len(skillobs) and len(prereqs)==len(set(prereqs)),'Duplicate frozen requirements: '+q)
        require(skills==spec['skills']==rv['proposed_direct_skill_requirements']==entry.get('reviewed_direct_skill_requirements'),'Frozen skill requirements changed: '+q)
        require(boosts==spec['boosts']==entry.get('reviewed_direct_skill_boostability') and all(v in ('yes','no') for v in boosts.values()),'Unverified boostability: '+q)
        require(starts==spec['starts']==entry.get('reviewed_skill_required_to_start') and all(v in ('yes','no') for v in starts.values()),'Unverified quest start flags: '+q)
        require(set(prereqs)==set(spec['prereqs'])==set(rv['proposed_direct_prerequisite_quest_ids'])==set(entry.get('reviewed_direct_prerequisite_quest_ids')),'Frozen direct prerequisites changed: '+q)
        require(bool(rv.get('reviewer_evidence_refs')) and spec['wiki'] in rv['reviewer_evidence_refs'] and entry.get('independent_wiki_reference')==spec['wiki'],'Missing independent public source: '+q)
        require(entry.get('reviewed_skill_rows_are_unconditional') is False and entry.get('requires_exceptional_access_modelling_before_activation') is True and entry.get('automatic_player_eligibility_claim_authorised') is False,'Unsafe unconditional eligibility claim: '+q)
        require(entry.get('unmodelled_condition_ids')==spec['conditions'] and len(spec['conditions'])>0,'Unmodelled exceptions missing: '+q)
        require(entry.get('scope_limitation')==spec['scope'],'Exceptional access limitation changed: '+q)
        approval=entry.get('approval')
        require(type(approval) is dict and set(approval)=={'scope','wiki_revision','approved_by','approved_at_utc','decision_notes'},'Unexpected approval metadata: '+q)
        require(approval.get('scope')=='REQUIREMENTS_REVIEW_ONLY' and approval.get('wiki_revision')==rv['wiki_revision'] and approval.get('approved_by')==APPROVER and approval.get('approved_at_utc')==recorded and approval.get('decision_notes')==spec['notes'],'Review-only approval evidence changed: '+q)
        if q=='miniquest_curse_of_the_empty_lord':
            nested=(observations.get('prerequisites') or {}).get('other_nested_review')
            require(type(nested) is list and len(nested)==1 and 'Started' in nested[0].get('heading',''),'Started miniquest milestone not independently reconciled')
            require(prereqs==[],'Started milestone converted into completed quest')
        require(entry.get('scope_limitation') and 'activation_status' not in entry,'Misleading activation metadata')
        reconstructed.append({'quest_id':q,'wiki_revision':rv['wiki_revision'],'original_review_sha256':fingerprint,'scope':'REQUIREMENTS_REVIEW_ONLY'})
        seen.add(q)
    require(digest(canonical(reconstructed))==record['approval_inventory_sha256'],'Approval inventory fingerprint changed')
    require(len(seen)==47,'Expected exactly 47 review-only approvals')
    print('PHASE 6 BATCH 8: 4/4 EXCEPTION-AWARE REQUIREMENTS-REVIEW-ONLY PASS')
    print('Unconditional eligibility inference: PROHIBITED')
    print('Exception modelling before activation: REQUIRED')
    print('Historical pending reviews preserved: 74; review-only holds: 27')
    print('Cumulative independently reviewed approvals: 47')
    print('Activation, database, Git and deployment changes: NONE')
    return True

if __name__=='__main__':
    validate()
