"""Batch 10: frozen-source review approval ONLY, uncertain start timing retained.

This is not an approval of quest activation or unconditional player eligibility.
"""
import hashlib
import json
from datetime import datetime,timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE_PINS={'data/osrs_phase5_activation_record_v1.json': 'a263f6955021ef561ce8f3d194b74bf6f68014e5c81e2c7bd828a1201315796e', 'data/osrs_phase6_curated_corrections_authorisation_batch02_v1.json': 'e5d4e74f45b8fb9ab8b985262e8d412e97cf45aa5a961c1a48db1503e1fb94c2', 'data/osrs_phase6_curated_corrections_authorisation_v1.json': '00b84624d198147da50653400753c421d3e6ee963e903b59e30746ba3d25e8ce', 'data/osrs_phase6_review_approval_batch01_v1.json': '8704cca96f58efa8bf994c5b9c16bc405019c2a63c707b4f6de3e7419571d59e', 'data/osrs_phase6_review_approval_batch02_v1.json': 'b149a86c66ddaff2debe9ba33e045fc7220e3c82f20db08b85276cbfe70506a5', 'data/osrs_phase6_review_approval_batch03_v1.json': 'da2dc2a76fbc4f677ca2de5ef9fd23b90a9f99dc92bf5f8e2d3ec576579b0fae', 'data/osrs_phase6_review_approval_batch04_v1.json': '3fff93b5ea97cc0a4bac1ee2a32b9bcec447eaffa5afbdc2ba614613a3572598', 'data/osrs_phase6_review_approval_batch05_v1.json': '5b4304e222df8888fcec33b973a7323b6d015779f9b6698c3b63c02eb61602b9', 'data/osrs_phase6_review_approval_batch06_v1.json': '64537cc1475f49333fabcc7429ef54048e6dc579141a666724df5dcc8ca18f2f', 'data/osrs_phase6_review_approval_batch07_v1.json': 'b82501fe5b619cce90c510a6ff263baceaeb34ffe6a05f73dac920f156f42505', 'data/osrs_phase6_review_approval_batch08_v1.json': '865c2a214aa2db2187cfa5f7d8a8301d690e1903827cad23d1a24bad803ddc24', 'data/osrs_phase6_review_approval_batch09_v1.json': 'e4e6258fab341c70a47ef0dc04fec35abbf5aafb8b5993fc44226c88b563e87a', 'data/osrs_requirement_proposals_v1.json': 'b6ade6c79881550bb6ea58aab7d78833736f3c60395f53640429e04c1141b416', 'data/osrs_requirement_review_batches_v1.json': 'f8901147e7c35a66fd625799d5ae2c61ed61c08217ccba9f85e34abf192863fc', 'data/osrs_requirement_reviews_v1.json': 'bbe8df620bd96afc00c719bbb32a18dc3ed925c66b38efe3f1b639784b2944eb', 'scripts/osrs_phase5_authorised_catalogue.py': '3400bcd07b023ee44181461ca280ec5a6b7d79d45cf9e26795db4ed1b4f69b42', 'scripts/run_clanbeacon_regression.py': '6a016a6498144e2a9b8abf5455ac254c443fc2262e0b483f2658f76e658e5515', 'scripts/validate_osrs_phase6_review_batch07.py': '9473f20b87a2ebc049532e573d6d44165477471bc525e1a907cbd15f2d5f094c', 'scripts/validate_osrs_phase6_review_batch08.py': 'e2f48d8d2657d3511865b06217c533d318b97fdff9b6d9cda22d2c600f082728', 'scripts/validate_osrs_phase6_review_batch09.py': 'a5f98f3430d3a467bdb0787bcaa996144403429b9584a08d8544e418ba5ecaa1', 'scripts/validate_osrs_phase6_review_batches_05_06.py': '2461d88ac8e624b26c1d072eb9fc7b2ad41d445ffa63936100d50af33fb576e5', 'tests/test_osrs_content_access.py': '270c462d4fea0b90075636e9f3c56699bc06991c69657a2e0606a34354dee7d7', 'utils/osrs_phase5_quest_resolver.py': 'f583674cca51608aa475b8bf47a1bab2f4ff6630a6c92dace10158c48281f99c', 'utils/osrs_phase6_curated_corrections.py': '68f448b4a14862e5a3ea90ad4e3446552ff9361c94af1c94ba04021375fbd4ba', 'utils/osrs_phase6_curated_corrections_batch02.py': '184ba126ea28cac699cbc03090d21f086fb5d0b93c0d6026a2880178a5803e07', 'utils/osrs_quest_data.py': '238362f39d12381d84e54411f3b923cb9f0a229337932e8fc1e155d8a331d851'}
PREVIOUS_RECORDS={'data/osrs_phase6_review_approval_batch01_v1.json': '8704cca96f58efa8bf994c5b9c16bc405019c2a63c707b4f6de3e7419571d59e', 'data/osrs_phase6_review_approval_batch02_v1.json': 'b149a86c66ddaff2debe9ba33e045fc7220e3c82f20db08b85276cbfe70506a5', 'data/osrs_phase6_review_approval_batch03_v1.json': 'da2dc2a76fbc4f677ca2de5ef9fd23b90a9f99dc92bf5f8e2d3ec576579b0fae', 'data/osrs_phase6_review_approval_batch04_v1.json': '3fff93b5ea97cc0a4bac1ee2a32b9bcec447eaffa5afbdc2ba614613a3572598', 'data/osrs_phase6_review_approval_batch05_v1.json': '5b4304e222df8888fcec33b973a7323b6d015779f9b6698c3b63c02eb61602b9', 'data/osrs_phase6_review_approval_batch06_v1.json': '64537cc1475f49333fabcc7429ef54048e6dc579141a666724df5dcc8ca18f2f', 'data/osrs_phase6_review_approval_batch07_v1.json': 'b82501fe5b619cce90c510a6ff263baceaeb34ffe6a05f73dac920f156f42505', 'data/osrs_phase6_review_approval_batch08_v1.json': '865c2a214aa2db2187cfa5f7d8a8301d690e1903827cad23d1a24bad803ddc24', 'data/osrs_phase6_review_approval_batch09_v1.json': 'e4e6258fab341c70a47ef0dc04fec35abbf5aafb8b5993fc44226c88b563e87a'}
BATCH10_SHA='2c75ff58cbe716460641c14d70d27a56091b885c9d00dcd0b2160551a2071eb8'
EXPECTED={'a_ruff_situation': {'wiki_revision': 15383246, 'review_sha256': 'cc81ce6c0850ad6c044e76558b48542f6b08ac4aa6abe1c478d40c7d25f63294', 'findings': ['BOOSTABILITY_AND_START_TIMING_UNSPECIFIED'], 'skills': {'crafting': 15}, 'boosts': {'crafting': 'unknown'}, 'starts': {'crafting': 'unknown'}, 'unknown': ['crafting'], 'unknown_boosts': ['crafting'], 'prereqs': [], 'wiki': 'https://oldschool.runescape.wiki/w/A_Ruff_Situation', 'notes': 'The standalone quest page and frozen proposal list exactly 15 Crafting and no completed-quest prerequisites. Neither boostability nor required-to-start status is specified. Two outlaw fights, required materials, and dog-shelter item access are not numeric skills or completed quests.', 'scope': 'Boostability and quest-start timing for Crafting remain UNKNOWN. Source fact approval only; no automatic eligibility, activation or invented yes/no values.', 'exceptions': ['UNKNOWN_CRAFTING_BOOSTABILITY', 'UNKNOWN_CRAFTING_START_FLAG', 'COMBAT_OUTLAWS_AND_REQUIRED_ITEMS'], 'existing_curated_record': False}, 'crab_quest': {'wiki_revision': 15381666, 'review_sha256': 'aaa41dd17552e338bd661ad006c36138743c059cd69562aef5a51568b9a07a82', 'findings': ['BOOSTABILITY_AND_START_TIMING_UNSPECIFIED'], 'skills': {'sailing': 40, 'fishing': 30}, 'boosts': {'sailing': 'unknown', 'fishing': 'unknown'}, 'starts': {'sailing': 'unknown', 'fishing': 'unknown'}, 'unknown': ['fishing', 'sailing'], 'unknown_boosts': ['fishing', 'sailing'], 'prereqs': [], 'wiki': 'https://oldschool.runescape.wiki/w/Crab_Quest', 'notes': 'The main and quick guides confirm 40 Sailing and 30 Fishing, and no direct completed-quest prerequisite. Boostability and start-time flags are absent for both skills. The start point is Dognose Island, reached by Sailing; the big fishing net is obtained in the quest.', 'scope': 'All Sailing and Fishing boostability/start-time flags remain UNKNOWN; island travel and item interactions are separate. Do not infer unconditional player eligibility or activation.', 'exceptions': ['UNKNOWN_SAILING_BOOSTABILITY', 'UNKNOWN_FISHING_BOOSTABILITY', 'UNKNOWN_SAILING_START_FLAG', 'UNKNOWN_FISHING_START_FLAG', 'DOGNOSE_ISLAND_ACCESS'], 'existing_curated_record': False}, 'current_affairs': {'wiki_revision': 15314499, 'review_sha256': '97e8c09960150f76b974fd1c717e45bd883923443df1091be88c6ae1c20c09aa', 'findings': ['FISHING_BOOSTABILITY_UNKNOWN'], 'skills': {'sailing': 22, 'fishing': 10}, 'boosts': {'sailing': 'no', 'fishing': 'unknown'}, 'starts': {'sailing': 'yes', 'fishing': 'yes'}, 'unknown': [], 'unknown_boosts': ['fishing'], 'prereqs': ['pandemonium'], 'wiki': 'https://oldschool.runescape.wiki/w/Current_Affairs', 'notes': 'The main and quick guides agree on 22 Sailing, unboostable and required to start; 10 Fishing, required to start but with UNKNOWN boostability; and direct completion of Pandemonium. The Wiki does not establish a yes/no Fishing boostability value.', 'scope': 'Fishing boostability remains UNKNOWN even though its start flag is YES. Pandemonium completion, travel and items are not waived. No automatic player eligibility or activation.', 'exceptions': ['UNKNOWN_FISHING_BOOSTABILITY', 'PANDEMONIUM_PREREQUISITE', 'BOAT_AND_REQUIRED_ITEMS'], 'existing_curated_record': False}, 'miniquest_vale_totems': {'wiki_revision': 15319442, 'review_sha256': '0c56438b9956f0f60018ec92a2386a4e8aa8f3e35cf541d7bbc1c9ff51215832', 'findings': ['FLETCHING_FLAGS_UNSPECIFIED'], 'skills': {'fletching': 20}, 'boosts': {'fletching': 'unknown'}, 'starts': {'fletching': 'unknown'}, 'unknown': ['fletching'], 'unknown_boosts': ['fletching'], 'prereqs': ['children_of_the_sun'], 'wiki': 'https://oldschool.runescape.wiki/w/Vale_Totems_%28miniquest%29', 'notes': 'The standalone Vale Totems miniquest page lists completion of Children of the Sun and 20 Fletching. It does not give a yes/no boostability value or a required-to-start flag for the quest row. Higher boostable Fletching levels from the separate Vale Totems activity must not be inherited as miniquest requirements.', 'scope': '20 Fletching boostability and quest-start timing remain UNKNOWN. Children of the Sun and access to Auburnvale remain separate requirements. No activity-to-miniquest inference, eligibility or activation.', 'exceptions': ['UNKNOWN_FLETCHING_BOOSTABILITY', 'UNKNOWN_FLETCHING_START_FLAG', 'CHILDREN_OF_THE_SUN_ACCESS', 'VALE_TOTEMS_ACTIVITY_DISTINCT'], 'existing_curated_record': False}, 'the_curse_of_arrav': {'wiki_revision': 15375033, 'review_sha256': '91eb8020060e295c0d1e3fbf10d6d9f386bf93e579639aa431f763d12596c44f', 'findings': ['SKILL_START_FLAGS_UNSPECIFIED', 'SLAYER_BOOSTABILITY_UNSPECIFIED', 'UNCURATED_DIRECT_PREREQUISITE'], 'skills': {'mining': 64, 'ranged': 62, 'thieving': 62, 'agility': 61, 'strength': 58, 'slayer': 37}, 'boosts': {'mining': 'no', 'ranged': 'no', 'thieving': 'no', 'agility': 'no', 'strength': 'no', 'slayer': 'unknown'}, 'starts': {'mining': 'unknown', 'ranged': 'unknown', 'thieving': 'unknown', 'agility': 'unknown', 'strength': 'unknown', 'slayer': 'unknown'}, 'unknown': ['agility', 'mining', 'ranged', 'slayer', 'strength', 'thieving'], 'unknown_boosts': ['slayer'], 'prereqs': ['defender_of_varrock', 'troll_romance'], 'wiki': 'https://oldschool.runescape.wiki/w/The_Curse_of_Arrav', 'notes': 'The quest page and frozen record list unboostable 64 Mining, 62 Ranged, 62 Thieving, 61 Agility, 58 Strength and 37 Slayer with UNKNOWN boostability. Every Questreqstart value is unspecified. Defender of Varrock and Troll Romance are recorded as direct completed quests.', 'scope': 'Slayer boostability and all six required-to-start flags remain UNKNOWN; the direct prerequisites include a review-approved but not activated Defender of Varrock. No unconditional eligibility, activation or inferred Slayer boostability.', 'exceptions': ['UNKNOWN_SLAYER_BOOSTABILITY', 'UNKNOWN_ALL_SIX_START_FLAGS', 'UNACTIVATED_DEFENDER_OF_VARROCK'], 'existing_curated_record': False}, 'while_guthix_sleeps': {'wiki_revision': 15383053, 'review_sha256': 'db4a57dcb26a35f24b086db99a87de7c50b4868eed140cf393093caa6ae5bf5e', 'findings': ['QUEST_POINTS_REQUIREMENT_UNMEASURED', 'FIREMAKING_FLAGS_UNSPECIFIED', 'WARRIORS_GUILD_COMPOUND_ALTERNATIVE_NOT_MODELLED', 'UNCURATED_DIRECT_PREREQUISITES'], 'skills': {'thieving': 72, 'magic': 67, 'agility': 66, 'farming': 65, 'herblore': 65, 'hunter': 62, 'firemaking': 49}, 'boosts': {'thieving': 'no', 'magic': 'no', 'agility': 'no', 'farming': 'no', 'herblore': 'no', 'hunter': 'no', 'firemaking': 'unknown'}, 'starts': {'thieving': 'yes', 'magic': 'yes', 'agility': 'yes', 'farming': 'yes', 'herblore': 'yes', 'hunter': 'yes', 'firemaking': 'unknown'}, 'unknown': ['firemaking'], 'unknown_boosts': ['firemaking'], 'prereqs': ['defender_of_varrock', 'the_path_of_glouphrie', 'fight_arena', 'dream_mentor', 'the_hand_in_the_sand', 'wanted', 'temple_of_the_eye', 'tears_of_guthix', 'nature_spirit', 'a_tail_of_two_cats'], 'wiki': 'https://oldschool.runescape.wiki/w/While_Guthix_Sleeps', 'notes': 'The main and quick quest pages agree on unboostable, required-to-start 72 Thieving, 67 Magic, 66 Agility, 65 Farming, 65 Herblore, and 62 Hunter; 49 Firemaking is for lighting the Sapphire Lantern with boostability/start timing unspecified. The frozen completed-quest prerequisite list is retained exactly; a separate 180 Quest Points minimum and a compound Warriors Guild entrance alternative are real additional restrictions.', 'scope': '49 Firemaking boostability and start timing remain UNKNOWN, 180 Quest Points and Warriors Guild alternatives cannot be inferred from the simple skill/quest model; unactivated direct prerequisites remain a separate activation blocker.', 'exceptions': ['UNKNOWN_FIREMAKING_BOOSTABILITY', 'UNKNOWN_FIREMAKING_START_FLAG', 'MINIMUM_180_QUEST_POINTS', 'WARRIORS_GUILD_130_ATTACK_PLUS_STRENGTH_OR_99_IN_ONE', 'UNCURATED_DIRECT_PREREQUISITES'], 'existing_curated_record': False}}
EXPECTED_IDS=['a_ruff_situation', 'crab_quest', 'current_affairs', 'miniquest_vale_totems', 'the_curse_of_arrav', 'while_guthix_sleeps']
APPROVER='ClanBeacon organiser (standing delegated technical adjudication in ChatGPT)'

def require(ok,message):
    if not ok:
        raise ValueError('Phase 6 Batch 10 refused: '+message)

def digest(raw):return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')

def read_pinned(name,expected):
    path=ROOT/name
    require(path.is_file() and digest(path.read_bytes())==expected,'Protected file modified: '+name)
    if name.endswith('.json'):return json.loads(path.read_text(encoding='utf-8-sig'))
    return None

def validate():
    for name,pin in SOURCE_PINS.items():read_pinned(name,pin)
    previous=[];approved=set()
    for name,expected in PREVIOUS_RECORDS.items():
        record=read_pinned(name,expected)
        require(record.get('activation_authorised') is False and record.get('activation_status')=='NOT_ACTIVATED','Previous activation scope changed: '+name)
        ids=record.get('approved_quest_ids')
        require(type(ids) is list and len(set(ids))==len(ids) and not set(ids)&approved,'Previous duplicate approvals')
        approved.update(ids)
        previous.append({'batch_id':record['batch_id'],'record_sha256':expected,'approved_quest_count':len(ids)})
    require(len(approved)==55,'Expected 55 prior approvals')
    record=read_pinned('data/osrs_phase6_review_approval_batch10_v1.json',BATCH10_SHA)
    require(type(record) is dict and record.get('schema_version')==1 and record.get('purpose')=='PHASE6_INDEPENDENT_REQUIREMENTS_REVIEW_APPROVAL_BATCH' and record.get('batch_id')=='phase6-review-approval-010' and record.get('approval_status')=='APPROVED','Bad Batch 10 identity')
    require(record.get('activation_status')=='NOT_ACTIVATED' and record.get('activation_authorised') is False and record.get('authorised_by')==APPROVER and record.get('approval_mode')=='STANDING_DELEGATION_REQUIREMENTS_REVIEW_ONLY','Invalid review-only authority')
    for flag in ('historical_reviews_modified','historical_batches_modified','curated_catalogue_modified','database_modifications_authorised','git_operations_authorised','deployment_authorised','automatic_eligibility_claim_authorised','source_metadata_complete'):
        require(record.get(flag) is False,'Prohibited scope: '+flag)
    require(record.get('previous_approval_batches')==previous,'Approval chain mismatch')
    require(record.get('protected_source_sha256')==SOURCE_PINS,'Protected source snapshot changed')
    ids=record.get('approved_quest_ids')
    require(ids==EXPECTED_IDS and len(ids)==6 and not set(ids)&approved,'Unexpected Batch 10 quest identities')
    entries=record.get('approvals')
    require(type(entries) is list and len(entries)==6,'Unexpected Batch 10 entry count')
    t=record.get('recorded_at_utc')
    require(type(t) is str and t.endswith('Z') and datetime.fromisoformat(t.replace('Z','+00:00')).utcoffset()==timedelta(0),'Bad approval timestamp')
    pdoc=read_pinned('data/osrs_requirement_proposals_v1.json',SOURCE_PINS['data/osrs_requirement_proposals_v1.json'])['proposals']
    rdoc=read_pinned('data/osrs_requirement_reviews_v1.json',SOURCE_PINS['data/osrs_requirement_reviews_v1.json'])['reviews']
    bdoc=read_pinned('data/osrs_requirement_review_batches_v1.json',SOURCE_PINS['data/osrs_requirement_review_batches_v1.json'])['batches']
    require(len(pdoc)==214 and len(rdoc)==212,'Historical review inventory changed')
    proposals={r['quest_id']:r for r in pdoc};reviews={r['quest_id']:r for r in rdoc}
    registry={r['quest_id']:r['review_sha256'] for batch in bdoc for r in batch['reviews']}
    require(len(registry)==74,'Historical pending review registry changed')
    reconstructed=[]
    for q,entry in zip(ids,entries):
        spec=EXPECTED[q];rv=reviews[q];proposal=proposals[q]
        require(type(entry) is dict and entry.get('quest_id')==q,'Incorrect approval quest: '+q)
        require(digest(canonical(rv))==registry[q]==spec['review_sha256']==entry.get('original_review_sha256'),'Historical review fingerprint mismatch: '+q)
        require(rv.get('review_status')=='PENDING' and rv.get('activation_status')=='NOT_ACTIVATED' and rv.get('approval') is None and rv.get('existing_curated_record') is spec['existing_curated_record'],'Historical review status changed: '+q)
        require(entry.get('historical_review_status')=='PENDING' and entry.get('historical_activation_status')=='NOT_ACTIVATED' and entry.get('source_verification')=='RESOLVED','Historical status claim changed: '+q)
        require(proposal.get('wiki_revision')==rv.get('wiki_revision')==spec['wiki_revision'] and proposal.get('requirements_status')=='FIELD_PRESENT','Frozen wiki source mismatch: '+q)
        fs=rv.get('review_findings')
        require(type(fs) is list and any(f.get('code')=='INDEPENDENT_SOURCE_VERIFICATION' and f.get('status')=='RESOLVED' for f in fs),'Independent source verification missing: '+q)
        unresolved=[f['code'] for f in fs if f['status']!='RESOLVED']
        require(unresolved==spec['findings']==entry.get('historical_unresolved_findings'),'Unresolved finding inventory changed: '+q)
        obs=proposal.get('observations') or {}
        skillobs=(obs.get('skills') or {}).get('skills')
        preobs=(obs.get('prerequisites') or {}).get('direct_candidates')
        require(type(skillobs) is list and type(preobs) is list,'Frozen proposal rows missing: '+q)
        skills={x['skill']:x['level'] for x in skillobs}
        boost={x['skill']:x['boostable'] for x in skillobs}
        starts={x['skill']:x['required_to_start'] for x in skillobs}
        pre=[x['target_quest_id'] for x in preobs]
        require(len(skills)==len(skillobs) and len(pre)==len(set(pre)),'Duplicate source rows: '+q)
        require(skills==spec['skills']==rv['proposed_direct_skill_requirements']==entry.get('reviewed_direct_skill_requirements'),'Changed source skill rows: '+q)
        require(boost==spec['boosts']==entry.get('reviewed_direct_skill_boostability') and all(x in ('yes','no','unknown') for x in boost.values()),'Boostability unknown or altered: '+q)
        require(starts==spec['starts']==entry.get('reviewed_skill_required_to_start') and all(x in ('yes','no','unknown') for x in starts.values()),'Quest start row altered: '+q)
        unknown=sorted(k for k,v in starts.items() if v=='unknown')
        unknown_boosts=sorted(k for k,v in boost.items() if v=='unknown')
        require(unknown==spec['unknown']==entry.get('unspecified_start_skill_ids') and unknown_boosts==spec['unknown_boosts']==entry.get('unspecified_boostability_skill_ids') and bool(unknown or unknown_boosts),'Unspecified skill metadata lost: '+q)
        require(set(pre)==set(spec['prereqs'])==set(rv['proposed_direct_prerequisite_quest_ids'])==set(entry.get('reviewed_direct_prerequisite_quest_ids')),'Changed prerequisite rows: '+q)
        require(spec['wiki'] in rv.get('reviewer_evidence_refs',[]) and entry.get('independent_wiki_reference')==spec['wiki'],'Independent Wiki evidence missing: '+q)
        require(entry.get('start_timing_complete') is (not bool(unknown)) and entry.get('boostability_complete') is (not bool(unknown_boosts)) and entry.get('automatic_player_eligibility_claim_authorised') is False and entry.get('requires_unknown_metadata_resolution_before_activation') is True,'Unsafe eligibility/start-time inference: '+q)
        require(entry.get('unmodelled_condition_ids')==spec['exceptions'] and len(spec['exceptions'])>0 and entry.get('scope_limitation')==spec['scope'],'Unmodelled access limitation lost: '+q)
        approval=entry.get('approval')
        require(type(approval) is dict and set(approval)=={'scope','wiki_revision','approved_by','approved_at_utc','decision_notes'},'Bad approval metadata: '+q)
        require(approval.get('scope')=='REQUIREMENTS_REVIEW_ONLY' and approval.get('wiki_revision')==spec['wiki_revision'] and approval.get('approved_by')==APPROVER and approval.get('approved_at_utc')==t and approval.get('decision_notes')==spec['notes'],'Review-only approval specification differs: '+q)
        reconstructed.append({'quest_id':q,'wiki_revision':spec['wiki_revision'],'original_review_sha256':spec['review_sha256'],'scope':'REQUIREMENTS_REVIEW_ONLY'})
        approved.add(q)
    require(digest(canonical(reconstructed))==record['approval_inventory_sha256'],'Approval inventory hash mismatch')
    require(len(approved)==61,'Expected exactly 61 independent review-only approvals')
    print('PHASE 6 BATCH 10: 6/6 UNCERTAINTY-PRESERVING REQUIREMENTS-REVIEW-ONLY PASS')
    print('Unknown boostability and start-time flags: EXPLICITLY PRESERVED')
    print('Automatic player eligibility inference: PROHIBITED')
    print('Historical pending reviews unchanged: 74; review-only holds: 13')
    print('Cumulative independently reviewed approvals: 61')
    print('Activation, database, Git and deployment changes: NONE')
    return True

if __name__=='__main__':validate()
