"""Validate Phase 6 Batch 7 delegated requirements REVIEW only.

No database, Git, source modifications or quest activation. Original frozen
reviews may remain PENDING with unresolved activation/model limitations.
"""
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE_PINS={'data/osrs_requirement_proposals_v1.json': 'b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416', 'data/osrs_requirement_reviews_v1.json': 'bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb', 'data/osrs_requirement_review_batches_v1.json': 'f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc', 'data/osrs_phase5_activation_record_v1.json': 'a263f6955021ef561ce8f3d194b74bf6f68014e5c81e2c7bd828a1201315796e', 'scripts/osrs_phase5_authorised_catalogue.py': '3400bcd07b023ee44181461ca280ec5a6b7d79d45cf9e26795db4ed1b4f69b42', 'utils/osrs_quest_data.py': '238362f39d12381d84e54411f3b923cb9f0a229337932e8fc1e155d8a331d851', 'utils/osrs_phase5_quest_resolver.py': 'f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c', 'utils/osrs_phase6_curated_corrections.py': '68f448b4a14862e5a3ea90ad4e3446552ff9361c94af1c94ba04021375fbd4ba', 'utils/osrs_phase6_curated_corrections_batch02.py': '184ba126ea28cac699cbc03090d21f086fb5d0b93c0d6026a2880178a5803e07', 'data/osrs_phase6_curated_corrections_authorisation_v1.json': '00b84624d198147da50653400753c421d3e6ee963e903b59e30746ba3d25e8ce', 'data/osrs_phase6_curated_corrections_authorisation_batch02_v1.json': 'e5d4e74f45b8fb9ab8b985262e8d412e97cf45aa5a961c1a48db1503e1fb94c2', 'tests/test_osrs_content_access.py': '270c462d4fea0b90075636e9f3c56699bc06991c69657a2e0606a34354dee7d7', 'scripts/run_clanbeacon_regression.py': '6a016a6498144e2a9b8abf5455ac254c443fc2262e0b483f2658f76e658e5515', 'data/osrs_phase6_review_approval_batch01_v1.json': '8704cca96f58efa8bf994c5b9c16bc405019c2a63c707b4f6de3e7419571d59e', 'data/osrs_phase6_review_approval_batch02_v1.json': 'b149a86c66ddaff2debe9ba33e045fc7220e3c82f20db08b85276cbfe70506a5', 'data/osrs_phase6_review_approval_batch03_v1.json': 'da2dc2a76fbc4f677ca2de5ef9fd23b90a9f99dc92bf5f8e2d3ec576579b0fae', 'data/osrs_phase6_review_approval_batch04_v1.json': '3fff93b5ea97cc0a4bac1ee2a32b9bcec447eaffa5afbdc2ba614613a3572598', 'data/osrs_phase6_review_approval_batch05_v1.json': '5b4304e222df8888fcec33b973a7323b6d015779f9b6698c3b63c02eb61602b9', 'data/osrs_phase6_review_approval_batch06_v1.json': '64537cc1475f49333fabcc7429ef54048e6dc579141a666724df5dcc8ca18f2f', 'scripts/validate_osrs_phase6_review_batches_05_06.py': '2461d88ac8e624b26c1d072eb9fc7b2ad41d445ffa63936100d50af33fb576e5'}
PREVIOUS_RECORDS={'data/osrs_phase6_review_approval_batch01_v1.json': '8704cca96f58efa8bf994c5b9c16bc405019c2a63c707b4f6de3e7419571d59e', 'data/osrs_phase6_review_approval_batch02_v1.json': 'b149a86c66ddaff2debe9ba33e045fc7220e3c82f20db08b85276cbfe70506a5', 'data/osrs_phase6_review_approval_batch03_v1.json': 'da2dc2a76fbc4f677ca2de5ef9fd23b90a9f99dc92bf5f8e2d3ec576579b0fae', 'data/osrs_phase6_review_approval_batch04_v1.json': '3fff93b5ea97cc0a4bac1ee2a32b9bcec447eaffa5afbdc2ba614613a3572598', 'data/osrs_phase6_review_approval_batch05_v1.json': '5b4304e222df8888fcec33b973a7323b6d015779f9b6698c3b63c02eb61602b9', 'data/osrs_phase6_review_approval_batch06_v1.json': '64537cc1475f49333fabcc7429ef54048e6dc579141a666724df5dcc8ca18f2f'}
BATCH07_SHA="b82501fe5b619cce90c510a6ff263baceaeb34ffe6a05f73dac920f156f42505"
EXPECTED_IDS=['a_porcine_of_interest', 'miniquest_barbarian_training', 'miniquest_mage_arena_ii', 'miniquest_the_fractured_archive', 'monkey_madness_ii', 'ratcatchers', 'recipe_for_disaster_defeating_the_culinaromancer', 'wanted']
EXPECTED_FINDINGS={'a_porcine_of_interest': ['MISSING_FIELD_VERIFICATION_NOT_APPROVED'], 'miniquest_barbarian_training': ['MULTI_STAGE_TRAINING_REQUIREMENTS_NOT_MODELLED'], 'miniquest_mage_arena_ii': ['UNCURATED_DIRECT_PREREQUISITE_NOT_ACTIVATED', 'SPELL_CAST_COUNTS_NOT_MODELLED'], 'miniquest_the_fractured_archive': ['IN_BATCH_UNCURATED_DIRECT_PREREQUISITE', 'RAID_ACCESS_AND_UNMEASURED_REQUIREMENTS'], 'monkey_madness_ii': ['UNCURATED_DIRECT_PREREQUISITES', 'BALLOON_ROUTE_UNLOCK_NOT_MODELLED'], 'ratcatchers': ['STARTED_QUEST_PROGRESSION_NOT_MODELLED'], 'recipe_for_disaster_defeating_the_culinaromancer': ['QUEST_POINTS_REQUIREMENT_UNMEASURED', 'EIGHT_UNCURATED_SUBQUEST_PREREQUISITES', 'PRAYER_RESTRICTED_COMBAT_NOT_MODELLED'], 'wanted': ['QUEST_POINTS_REQUIREMENT_UNMEASURED', 'UNCURATED_DIRECT_PREREQUISITE']}
APPROVER="ClanBeacon organiser (standing delegated technical adjudication in ChatGPT)"
SPECIAL_MISSING_FIELD_QUEST="a_porcine_of_interest"


def require(ok,message):
    if not ok:
        raise ValueError('Phase 6 Batch 7 validation refused: '+message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')


def read_pinned(name,sha):
    path=ROOT/name
    require(path.is_file() and digest(path.read_bytes())==sha,'Protected source changed: '+name)
    if name.endswith('.json'):
        return json.loads(path.read_text(encoding='utf-8-sig'))
    return None


def validate():
    for name,expected in SOURCE_PINS.items():
        read_pinned(name,expected)
    records=[]
    all_approved=set()
    for name,expected in PREVIOUS_RECORDS.items():
        row=read_pinned(name,expected)
        require(row.get('activation_authorised') is False and row.get('activation_status')=='NOT_ACTIVATED','Previous approval scope changed: '+name)
        ids=row.get('approved_quest_ids')
        require(type(ids) is list and all(type(q) is str for q in ids),'Malformed previous approval list: '+name)
        require(not (set(ids)&all_approved) and len(set(ids))==len(ids),'Duplicate approval in earlier batch')
        all_approved.update(ids)
        records.append({'batch_id':row['batch_id'],'record_sha256':expected,'approved_quest_count':len(ids)})
    require(len(all_approved)==35,'Expected precisely 35 prior review-only approvals')
    record=read_pinned('data/osrs_phase6_review_approval_batch07_v1.json',BATCH07_SHA)
    require(type(record) is dict and record.get('schema_version')==1 and record.get('purpose')=='PHASE6_INDEPENDENT_REQUIREMENTS_REVIEW_APPROVAL_BATCH' and record.get('batch_id')=='phase6-review-approval-007' and record.get('approval_status')=='APPROVED','Wrong new approval batch identity')
    require(record.get('activation_status')=='NOT_ACTIVATED' and record.get('activation_authorised') is False and record.get('approval_mode')=='STANDING_DELEGATION_REQUIREMENTS_REVIEW_ONLY' and record.get('authorised_by')==APPROVER,'Invalid approval-only authority')
    for flag in ('historical_reviews_modified','historical_batches_modified','curated_catalogue_modified','database_modifications_authorised','git_operations_authorised','deployment_authorised'):
        require(record.get(flag) is False,'Prohibited scope: '+flag)
    require(record.get('previous_approval_batches')==records,'Previous approval chain changed')
    protected=record.get('protected_source_sha256')
    require(type(protected) is dict and protected==SOURCE_PINS,'Protected source evidence differs')
    ids=record.get('approved_quest_ids')
    require(ids==EXPECTED_IDS and len(ids)==8 and not (set(ids)&all_approved),'Unexpected or duplicate Batch 7 quests')
    entries=record.get('approvals')
    require(type(entries) is list and len(entries)==8,'Wrong Batch 7 approval inventory')
    recorded_at=record.get('recorded_at_utc')
    require(type(recorded_at) is str and recorded_at.endswith('Z'),'Timestamp not UTC')
    parsed=datetime.fromisoformat(recorded_at.replace('Z','+00:00'))
    require(parsed.utcoffset()==timedelta(0),'Timestamp UTC offset invalid')

    proposal_rows=read_pinned('data/osrs_requirement_proposals_v1.json',SOURCE_PINS['data/osrs_requirement_proposals_v1.json'])['proposals']
    review_rows=read_pinned('data/osrs_requirement_reviews_v1.json',SOURCE_PINS['data/osrs_requirement_reviews_v1.json'])['reviews']
    registry_batches=read_pinned('data/osrs_requirement_review_batches_v1.json',SOURCE_PINS['data/osrs_requirement_review_batches_v1.json'])['batches']
    proposals={x['quest_id']:x for x in proposal_rows}
    reviews={x['quest_id']:x for x in review_rows}
    registry={x['quest_id']:x['review_sha256'] for batch in registry_batches for x in batch['reviews']}
    require(len(proposal_rows)==len(proposals)==214 and len(review_rows)==len(reviews)==212 and len(registry)==74,'Historical inventory changed')
    reconstructed=[]
    for qid,entry in zip(ids,entries):
        require(type(entry) is dict and entry.get('quest_id')==qid,'Approval quest mismatch')
        review=reviews[qid]
        proposal=proposals[qid]
        review_sha=digest(canonical(review))
        require(review_sha==registry[qid]==entry.get('original_review_sha256'),'Original review hash differs: '+qid)
        require(review.get('review_status')=='PENDING' and review.get('activation_status')=='NOT_ACTIVATED' and review.get('approval') is None and review.get('existing_curated_record') is False,'Historical review or activation state changed: '+qid)
        require(entry.get('historical_review_status')=='PENDING' and entry.get('historical_activation_status')=='NOT_ACTIVATED' and entry.get('requirements_verified_without_activation') is True,'Review-only entry has activation claim: '+qid)
        require(proposal.get('wiki_revision')==review.get('wiki_revision')==entry.get('approval',{}).get('wiki_revision'),'Frozen source revision mismatch: '+qid)
        require(review.get('reviewer_evidence_refs') and type(review['reviewer_evidence_refs']) is list,'Missing independent source references: '+qid)
        findings=review.get('review_findings')
        require(type(findings) is list and any(x.get('code')=='INDEPENDENT_SOURCE_VERIFICATION' and x.get('status')=='RESOLVED' for x in findings),'Independent source not verified: '+qid)
        unresolved=[x['code'] for x in findings if x.get('status')!='RESOLVED']
        require(set(unresolved)==set(EXPECTED_FINDINGS[qid]) and len(unresolved)==len(EXPECTED_FINDINGS[qid]) and entry.get('historical_unresolved_findings')==unresolved,'Historical unresolved findings changed: '+qid)
        require(entry.get('source_verification')=='RESOLVED','Not source verified: '+qid)
        obs=proposal.get('observations') or {}
        if qid==SPECIAL_MISSING_FIELD_QUEST:
            require(proposal.get('requirements_status')=='FIELD_ABSENT' and all(obs.get(key) is None for key in ('skills','prerequisites','progression')) and entry.get('missing_field_verified_exception') is True,'Missing-field exception not verified: '+qid)
            require(review.get('proposed_direct_skill_requirements')=={} and review.get('proposed_direct_prerequisite_quest_ids')==[],'Expected no direct requirements: '+qid)
        else:
            require(proposal.get('requirements_status')=='FIELD_PRESENT' and entry.get('missing_field_verified_exception') is False,'Unexpected missing-field exception: '+qid)
            skills=(obs.get('skills') or {}).get('skills')
            direct=(obs.get('prerequisites') or {}).get('direct_candidates')
            require(type(skills) is list and type(direct) is list,'Frozen source missing: '+qid)
            levels={x['skill']:x['level'] for x in skills}
            boosts={x['skill']:x['boostable'] for x in skills}
            starts={x['skill']:x['required_to_start'] for x in skills}
            prereqs=[x['target_quest_id'] for x in direct]
            require(len(levels)==len(skills) and len(prereqs)==len(set(prereqs)),'Duplicate parsed requirements: '+qid)
            require(levels==review['proposed_direct_skill_requirements']==entry.get('reviewed_direct_skill_requirements'),'Skill levels differ: '+qid)
            require(boosts==entry.get('reviewed_direct_skill_boostability') and starts==entry.get('reviewed_skill_required_to_start'),'Skill metadata differs: '+qid)
            require(all(flag in ('yes','no') for flag in list(boosts.values())+list(starts.values())),'Unknown boostability or start flag: '+qid)
            require(all(type(v) is int and 1<=v<=99 for v in levels.values()),'Invalid skill level: '+qid)
            require(set(prereqs)==set(review['proposed_direct_prerequisite_quest_ids'])==set(entry.get('reviewed_direct_prerequisite_quest_ids',[])),'Direct prerequisites differ: '+qid)
            skill_extra=obs.get('skills') or {}
            require(not skill_extra.get('conditional_skill_lines') and not skill_extra.get('review_items'),'Unresolved conditional skill observations: '+qid)
            prereq_extra=obs.get('prerequisites') or {}
            for key in ('direct_review','mixed_completion_review','top_level_completion_review'):
                require(not prereq_extra.get(key),'Unresolved exceptional direct prerequisite parsing: '+qid)
            if prereq_extra.get('other_nested_review'):
                require(qid=='ratcatchers' and len(prereq_extra['other_nested_review'])==1 and 'The Giant Dwarf' in prereq_extra['other_nested_review'][0]['source_text'] and 'started' in prereq_extra['other_nested_review'][0]['source_text'],'Unreconciled started-quest exception: '+qid)
            if prereq_extra.get('inherited_prerequisite_observations'):
                require(qid=='miniquest_the_fractured_archive' and len(prereq_extra['inherited_prerequisite_observations'])==46 and all(x.get('inherited_via_quest_id')=='while_guthix_sleeps' for x in prereq_extra['inherited_prerequisite_observations']),'Unreviewed nested inherited prerequisites: '+qid)
        if qid==SPECIAL_MISSING_FIELD_QUEST:
            require(entry.get('reviewed_direct_skill_requirements')=={} and entry.get('reviewed_direct_skill_boostability')=={} and entry.get('reviewed_skill_required_to_start')=={} and entry.get('reviewed_direct_prerequisite_quest_ids')==[],'Bad verified missing field entry')
            require(entry.get('independent_wiki_reference')=='https://oldschool.runescape.wiki/w/A_Porcine_of_Interest' and 'Missing-field' not in entry.get('scope_limitation',''),'Missing field exception source mismatch')
        else:
            require(entry.get('independent_wiki_reference') in review['reviewer_evidence_refs'] or entry.get('independent_wiki_reference')=='https://oldschool.runescape.wiki/w/The_Fractured_Archive_(miniquest)','Independent public evidence URL mismatch: '+qid)
        approval=entry.get('approval')
        require(type(approval) is dict and set(approval)=={'scope','wiki_revision','approved_by','approved_at_utc','decision_notes'} and approval.get('scope')=='REQUIREMENTS_REVIEW_ONLY' and approval.get('approved_by')==APPROVER and approval.get('approved_at_utc')==recorded_at and isinstance(approval.get('decision_notes'),str) and len(approval['decision_notes'])>40,'Approval metadata mismatch: '+qid)
        require(isinstance(entry.get('scope_limitation'),str) and len(entry['scope_limitation'])>30,'Missing eligibility limitation: '+qid)
        reconstructed.append({'quest_id':qid,'wiki_revision':review['wiki_revision'],'original_review_sha256':review_sha,'scope':'REQUIREMENTS_REVIEW_ONLY'})
        all_approved.add(qid)
    require(digest(canonical(reconstructed))==record['approval_inventory_sha256'],'Batch 7 inventory fingerprint mismatch')
    require(len(all_approved)==43,'Unexpected cumulative approved count')
    print('PHASE 6 BATCH 7: 8/8 DELEGATED REQUIREMENTS-REVIEW-ONLY PASS')
    print('Historical pending reviews unchanged: 74; review-only holds: 31')
    print('Cumulative independently reviewed approvals: 43')
    print('Activation and database connections: 0')
    return True


if __name__=='__main__':
    validate()
