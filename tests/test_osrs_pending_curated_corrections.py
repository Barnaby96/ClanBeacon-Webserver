"""In-memory regression scenarios for three pending curated corrections.

These tests neither approve reviews nor modify curated quest data.
Both legacy and corrected definitions are explicitly constructed so
the tests remain valid when the production catalogue is corrected.
"""

from dataclasses import replace

import pytest

from utils.osrs_quest_data import get_curated_quest_requirements
from utils.osrs_quest_requirements import (
    resolve_quest_skill_requirements,
)


LEGACY = {
    "icthlarins_little_helper": ({}, (), {}),
    "in_search_of_the_myreque": (
        {}, ("nature_spirit",), {}
    ),
    "troll_stronghold": ({}, (), {}),
}

CORRECTED = {
    "icthlarins_little_helper": (
        {}, ("gertrudes_cat",), {}
    ),
    "in_search_of_the_myreque": (
        {"agility": 25},
        ("nature_spirit",),
        {"agility": "yes"},
    ),
    "troll_stronghold": (
        {"agility": 15},
        ("death_plateau",),
        {"agility": "yes"},
    ),
}

EXPECTED_AFFECTED = {
    "icthlarins_little_helper",
    "in_search_of_the_myreque",
    "troll_stronghold",
    "beneath_cursed_sands",
    "contact",
    "dragon_slayer_ii",
    "a_night_at_the_theatre",
    "a_taste_of_hope",
    "darkness_of_hallowvale",
    "in_aid_of_the_myreque",
    "sins_of_the_father",
    "the_blood_moon_rises",
    "dream_mentor",
    "eadgars_ruse",
    "troll_romance",
}


@pytest.fixture(scope="module")
def scenarios():
    # Reconstruct the original catalogue for historical
    # Step 278 correction comparisons.
    import json as _json
    from pathlib import Path as _Path

    _plan = _json.loads(
        (
            _Path(__file__).resolve().parents[1]
            / "data/osrs_quest_activation_plan_v1.json"
        ).read_text(encoding="utf-8")
    )

    _later_phase_ids = {
        quest_id
        for phase in _plan["ordered_phases"][1:]
        for quest_id in phase["quest_ids"]
    }

    assert len(_later_phase_ids) == 12

    _full_catalogue = tuple(
        get_curated_quest_requirements()
    )

    assert len({
        quest.quest_id for quest in _full_catalogue
    }) == len(_full_catalogue)

    original = tuple(
        quest
        for quest in _full_catalogue
        if quest.quest_id not in _later_phase_ids
    )
    assert len(original) == 136

    ids = [q.quest_id for q in original]
    assert len(set(ids)) == 136
    assert set(LEGACY) == set(CORRECTED)
    assert set(LEGACY).issubset(ids)

    def variant(overrides):
        result = []

        for quest in original:
            if quest.quest_id not in overrides:
                result.append(quest)
                continue

            skills, prerequisites, boostability = (
                overrides[quest.quest_id]
            )

            result.append(replace(
                quest,
                direct_skill_requirements=dict(skills),
                prerequisite_quest_ids=tuple(prerequisites),
                direct_skill_boostability=dict(boostability),
            ))

        return tuple(result)

    return original, variant(LEGACY), variant(CORRECTED)


def lookup(definitions):
    return {q.quest_id: q for q in definitions}


def resolve(quest_id, definitions):
    return resolve_quest_skill_requirements(
        required_quest_ids=(quest_id,),
        quest_requirements=definitions,
    )


def test_only_three_definitions_differ_between_scenarios(scenarios):
    original, legacy, corrected = scenarios
    before = lookup(legacy)
    after = lookup(corrected)

    changed = {
        quest_id for quest_id in before
        if before[quest_id] != after[quest_id]
    }

    assert changed == set(CORRECTED)
    assert len(original) == len(legacy) == len(corrected) == 136

    # Separately verify the active 151-quest Phase 6 correction layers.
    # The historical 136-quest scenario above must remain unchanged.
    from scripts.osrs_phase5_authorised_catalogue import (
        build_authorised_phase5_catalogue,
    )
    from utils.osrs_phase6_curated_corrections import (
        build_phase6_corrected_catalogue,
    )
    from utils.osrs_phase6_curated_corrections_batch02 import (
        build_phase6_batch02_corrected_catalogue,
    )
    from utils.osrs_phase5_quest_resolver import (
        get_phase5_curated_quest_requirements,
        resolve_phase5_curated_quest_skill_requirements,
        build_phase5_access_profile_from_quests,
    )
    from utils.osrs_quest_requirements import (
        build_access_profile_from_quests,
    )

    historical_151 = tuple(build_authorised_phase5_catalogue())
    first_three = tuple(build_phase6_corrected_catalogue())
    all_five = tuple(build_phase6_batch02_corrected_catalogue())

    assert len(historical_151) == len(first_three) == len(all_five) == 151
    assert tuple(get_phase5_curated_quest_requirements()) == historical_151

    def changed_definitions(before, after):
        assert [q.quest_id for q in before] == [
            q.quest_id for q in after
        ]
        return {
            previous.quest_id
            for previous, current in zip(before, after)
            if previous != current
        }

    assert changed_definitions(historical_151, first_three) == {
        "shilo_village",
        "client_of_kourend",
        "animal_magnetism",
    }

    assert changed_definitions(first_three, all_five) == {
        "lunar_diplomacy",
        "a_tail_of_two_cats",
    }

    assert changed_definitions(historical_151, all_five) == {
        "shilo_village",
        "client_of_kourend",
        "animal_magnetism",
        "lunar_diplomacy",
        "a_tail_of_two_cats",
    }

    active = lookup(all_five)

    lunar = active["lunar_diplomacy"]

    assert lunar.direct_skill_requirements == {
        "herblore": 5,
        "crafting": 61,
        "defence": 40,
        "firemaking": 49,
        "magic": 65,
        "mining": 60,
        "woodcutting": 55,
    }

    assert lunar.direct_skill_boostability == {
        "herblore": "no",
        "crafting": "no",
        "defence": "no",
        "firemaking": "no",
        "magic": "no",
        "mining": "no",
        "woodcutting": "no",
    }

    actual_lunar = resolve_phase5_curated_quest_skill_requirements(
        ("lunar_diplomacy",)
    )

    expected_lunar = resolve("lunar_diplomacy", all_five)

    assert actual_lunar == expected_lunar
    assert actual_lunar.effective_skill_requirements["herblore"] == 5
    assert actual_lunar.skill_boostability_thresholds["herblore"]["no"] == 5

    for skill, level in lunar.direct_skill_requirements.items():
        assert (
            actual_lunar.skill_boostability_thresholds[skill]["no"]
            >= level
        )

    previous_lunar = resolve("lunar_diplomacy", first_three)

    assert previous_lunar.effective_skill_requirements["herblore"] == 3
    assert set(previous_lunar.quest_ids) == set(actual_lunar.quest_ids)

    lunar_profile = build_phase5_access_profile_from_quests(
        ("lunar_diplomacy",)
    )

    expected_lunar_profile = build_access_profile_from_quests(
        required_quest_ids=("lunar_diplomacy",),
        quest_requirements=all_five,
    )

    assert lunar_profile == expected_lunar_profile

    cats = active["a_tail_of_two_cats"]

    assert cats.direct_skill_requirements == {}
    assert cats.direct_skill_boostability == {}
    assert cats.prerequisite_quest_ids == (
        "icthlarins_little_helper",
    )

    actual_cats = resolve_phase5_curated_quest_skill_requirements(
        ("a_tail_of_two_cats",)
    )

    expected_cats = resolve("a_tail_of_two_cats", all_five)
    previous_cats = resolve("a_tail_of_two_cats", first_three)

    assert actual_cats == expected_cats
    assert "gertrudes_cat" in actual_cats.quest_ids
    assert set(actual_cats.quest_ids) == set(previous_cats.quest_ids)

    assert (
        actual_cats.effective_skill_requirements
        == previous_cats.effective_skill_requirements
    )

    assert (
        actual_cats.skill_boostability_thresholds
        == previous_cats.skill_boostability_thresholds
    )

    cats_profile = build_phase5_access_profile_from_quests(
        ("a_tail_of_two_cats",)
    )

    expected_cats_profile = build_access_profile_from_quests(
        required_quest_ids=("a_tail_of_two_cats",),
        quest_requirements=all_five,
    )

    assert cats_profile == expected_cats_profile

    # Phase 7 staging is deliberately NOT part of the live resolver.
    from scripts.osrs_phase7_staging_preview import (
        CANDIDATES as PHASE7_STAGED_IDS,
        build_phase7_staging_preview,
    )
    from utils.osrs_quest_requirements import QuestRequirementError

    phase7 = build_phase7_staging_preview()
    assert phase7.activation_authorised is False
    assert phase7.automatic_eligibility_authorised is False
    assert len(phase7.original_catalogue) == 151
    assert len(phase7.corrected_catalogue) == 151
    assert len(phase7.preview_catalogue) == 166
    assert phase7.staged_quest_ids == PHASE7_STAGED_IDS
    assert phase7.preview_catalogue[:151] == phase7.corrected_catalogue
    assert tuple(get_phase5_curated_quest_requirements()) == (
        phase7.original_catalogue
    )
    assert len(set(phase7.staged_quest_ids)) == 15
    assert set(phase7.staged_quest_ids).isdisjoint(
        q.quest_id for q in phase7.corrected_catalogue
    )
    assert phase7.quest_point_requirements["enlightened_journey"] == (20,)
    assert phase7.quest_point_requirements["swan_song"] == (100,)

    staged_lookup = lookup(phase7.preview_catalogue)
    for qid in phase7.staged_quest_ids:
        entry = staged_lookup[qid]
        resolved_preview = resolve(qid, phase7.preview_catalogue)
        assert qid in resolved_preview.quest_ids
        assert set(entry.prerequisite_quest_ids).issubset(
            resolved_preview.quest_ids
        )
        assert set(phase7.required_to_start[qid]) == set(
            entry.direct_skill_requirements
        )
        assert all(
            flag in ("yes", "no")
            for flag in phase7.required_to_start[qid].values()
        )

    for qid in (
        "a_kingdom_divided",
        "miniquest_daddys_home",
        "swan_song",
    ):
        with pytest.raises(
            QuestRequirementError, match="Unknown quest requirement id"
        ):
            resolve_phase5_curated_quest_skill_requirements((qid,))

    # Second frontier remains an opt-in preview, never live eligibility.
    from scripts.osrs_phase7_staging_frontier02 import (
        CANDIDATES as PHASE7_FRONTIER02_IDS,
        EXPECTED_FINDINGS as PHASE7_FRONTIER02_FINDINGS,
        PINS as PHASE7_FRONTIER02_PINS,
        ROOT as PHASE7_FRONTIER02_ROOT,
        build_phase7_second_frontier_preview,
    )
    from pathlib import Path as _FrontierPath
    from unittest.mock import patch as _frontier_patch

    second_frontier = build_phase7_second_frontier_preview()
    assert second_frontier.activation_authorised is False
    assert second_frontier.automatic_eligibility_authorised is False
    assert second_frontier.first_frontier == phase7
    assert len(second_frontier.preview_catalogue) == 169
    assert second_frontier.preview_catalogue[:166] == phase7.preview_catalogue
    assert second_frontier.preview_catalogue[:151] == phase7.corrected_catalogue
    assert second_frontier.added_quest_ids == PHASE7_FRONTIER02_IDS
    assert tuple(q.quest_id for q in second_frontier.preview_catalogue[166:]) == (
        "song_of_the_elves", "the_fremennik_exiles", "temple_of_the_eye",
    )
    assert set(second_frontier.added_quest_ids).isdisjoint(
        q.quest_id for q in phase7.preview_catalogue
    )
    assert second_frontier.unresolved_findings == {
        qid: (finding,) for qid, finding in PHASE7_FRONTIER02_FINDINGS.items()
    }

    second_lookup = lookup(second_frontier.preview_catalogue)
    for qid in PHASE7_FRONTIER02_IDS:
        entry = second_lookup[qid]
        resolved = resolve(qid, second_frontier.preview_catalogue)
        assert qid in resolved.quest_ids
        assert set(entry.prerequisite_quest_ids).issubset(resolved.quest_ids)
        assert set(second_frontier.required_to_start[qid]) == set(
            entry.direct_skill_requirements
        )
        assert all(flag in ("yes", "no")
                   for flag in second_frontier.required_to_start[qid].values())
        assert second_frontier.quest_point_requirements[qid] == ()
        for skill, level in entry.direct_skill_requirements.items():
            assert resolved.effective_skill_requirements.get(skill, 0) >= level
            assert resolved.skill_boostability_thresholds[skill][
                entry.direct_skill_boostability[skill]
            ] >= level
        with pytest.raises(
            QuestRequirementError, match="Unknown quest requirement id"
        ):
            resolve_phase5_curated_quest_skill_requirements((qid,))

    # A modified historical approval must not be accepted by the preview.
    original_reader = _FrontierPath.read_bytes
    protected = (
        PHASE7_FRONTIER02_ROOT
        / "data/osrs_phase6_review_approval_batch12_v1.json"
    )

    def _tampered_frontier_read(self):
        if self.resolve() == protected.resolve():
            return b"UNAUTHORISED APPROVAL CHANGE"
        return original_reader(self)

    assert "data/osrs_phase6_review_approval_batch12_v1.json" in (
        PHASE7_FRONTIER02_PINS
    )
    with _frontier_patch.object(
        _FrontierPath, "read_bytes", _tampered_frontier_read
    ):
        with pytest.raises(ValueError, match="Protected source changed"):
            build_phase7_second_frontier_preview()

    # Third frontier: four *shadow-only* definitions with explicit unresolved blockers.
    from scripts.osrs_phase7_staging_frontier03 import (
        CANDIDATES as PHASE7_FRONTIER03_IDS,
        EXPECTED_UNRESOLVED as PHASE7_FRONTIER03_FINDINGS,
        SOURCE_PINS as PHASE7_FRONTIER03_PINS,
        ROOT as PHASE7_FRONTIER03_ROOT,
        build_phase7_third_frontier_preview,
    )
    from pathlib import Path as _Frontier03Path
    from unittest.mock import patch as _frontier03_patch

    third_frontier = build_phase7_third_frontier_preview()
    assert third_frontier.activation_authorised is False
    assert third_frontier.automatic_eligibility_authorised is False
    assert third_frontier.previous_frontier == second_frontier
    assert len(third_frontier.preview_catalogue) == 173
    assert third_frontier.preview_catalogue[:169] == second_frontier.preview_catalogue
    assert third_frontier.preview_catalogue[:151] == phase7.corrected_catalogue
    assert third_frontier.added_quest_ids == PHASE7_FRONTIER03_IDS
    assert len(third_frontier.unmodelled_access) == 4
    assert all(third_frontier.unmodelled_access[qid]
               for qid in PHASE7_FRONTIER03_IDS)
    assert third_frontier.unresolved_findings == PHASE7_FRONTIER03_FINDINGS
    assert third_frontier.quest_point_requirements["wanted"] == (32,)

    third_lookup = lookup(third_frontier.preview_catalogue)
    for qid in PHASE7_FRONTIER03_IDS:
        entry = third_lookup[qid]
        resolved = resolve(qid, third_frontier.preview_catalogue)
        assert qid in resolved.quest_ids
        assert set(entry.prerequisite_quest_ids).issubset(resolved.quest_ids)
        assert set(third_frontier.required_to_start[qid]) == set(
            entry.direct_skill_requirements
        )
        assert all(flag in ("yes", "no")
                   for flag in third_frontier.required_to_start[qid].values())
        for skill, level in entry.direct_skill_requirements.items():
            assert resolved.effective_skill_requirements.get(skill, 0) >= level
            assert resolved.skill_boostability_thresholds[skill][
                entry.direct_skill_boostability[skill]
            ] >= level
        with pytest.raises(
            QuestRequirementError, match="Unknown quest requirement id"
        ):
            resolve_phase5_curated_quest_skill_requirements((qid,))

    assert "data/osrs_phase6_review_approval_batch12_v1.json" in (
        PHASE7_FRONTIER03_PINS
    )
    _frontier03_original_reader = _Frontier03Path.read_bytes
    _frontier03_protected = (
        PHASE7_FRONTIER03_ROOT
        / "data/osrs_phase6_review_approval_batch12_v1.json"
    )

    def _tampered_frontier03_read(self):
        if self.resolve() == _frontier03_protected.resolve():
            return b"UNAUTHORISED APPROVAL CHANGE"
        return _frontier03_original_reader(self)

    with _frontier03_patch.object(
        _Frontier03Path, "read_bytes", _tampered_frontier03_read
    ):
        with pytest.raises(ValueError, match="Protected input changed"):
            build_phase7_third_frontier_preview()

    # Fourth frontier: unknown skill-start flags remain explicit and non-operational.
    from scripts.osrs_phase7_staging_frontier04 import (
        CANDIDATES as PHASE7_FRONTIER04_IDS,
        EXPECTED_UNRESOLVED as PHASE7_FRONTIER04_FINDINGS,
        SOURCE_PINS as PHASE7_FRONTIER04_PINS,
        ROOT as PHASE7_FRONTIER04_ROOT,
        build_phase7_fourth_frontier_preview,
    )
    from pathlib import Path as _Frontier04Path
    from unittest.mock import patch as _frontier04_patch

    fourth_frontier = build_phase7_fourth_frontier_preview()
    assert fourth_frontier.activation_authorised is False
    assert fourth_frontier.automatic_eligibility_authorised is False
    assert fourth_frontier.previous_frontier == third_frontier
    assert len(fourth_frontier.preview_catalogue) == 178
    assert fourth_frontier.preview_catalogue[:173] == third_frontier.preview_catalogue
    assert fourth_frontier.preview_catalogue[:151] == phase7.corrected_catalogue
    assert fourth_frontier.added_quest_ids == PHASE7_FRONTIER04_IDS
    assert fourth_frontier.unresolved_findings == PHASE7_FRONTIER04_FINDINGS
    assert len(fourth_frontier.unmodelled_access) == 5
    assert all(fourth_frontier.unmodelled_access[qid]
               for qid in PHASE7_FRONTIER04_IDS)
    assert all(fourth_frontier.quest_point_requirements[qid] == ()
               for qid in PHASE7_FRONTIER04_IDS)
    assert fourth_frontier.required_to_start['kings_ransom']['magic'] == 'unknown'
    assert fourth_frontier.required_to_start[
        'another_slice_of_h_a_m']['prayer'] == 'unknown'
    assert fourth_frontier.required_to_start[
        'devious_minds']['runecraft'] == 'unknown'
    assert fourth_frontier.required_to_start[
        'miniquest_lair_of_tarn_razorlor']['slayer'] == 'unknown'
    assert fourth_frontier.required_to_start[
        'the_slug_menace']['crafting'] == 'unknown'

    fourth_lookup = lookup(fourth_frontier.preview_catalogue)
    for qid in PHASE7_FRONTIER04_IDS:
        entry = fourth_lookup[qid]
        resolved = resolve(qid, fourth_frontier.preview_catalogue)
        assert qid in resolved.quest_ids
        assert set(entry.prerequisite_quest_ids).issubset(resolved.quest_ids)
        assert set(fourth_frontier.required_to_start[qid]) == set(
            entry.direct_skill_requirements
        )
        assert 'unknown' in fourth_frontier.required_to_start[qid].values()
        assert all(flag in ('yes', 'no', 'unknown')
                   for flag in fourth_frontier.required_to_start[qid].values())
        for skill, level in entry.direct_skill_requirements.items():
            assert resolved.effective_skill_requirements.get(skill, 0) >= level
            assert resolved.skill_boostability_thresholds[skill][
                entry.direct_skill_boostability[skill]
            ] >= level
        with pytest.raises(
            QuestRequirementError, match='Unknown quest requirement id'
        ):
            resolve_phase5_curated_quest_skill_requirements((qid,))

    assert 'data/osrs_phase6_review_approval_batch12_v1.json' in (
        PHASE7_FRONTIER04_PINS
    )
    _frontier04_reader = _Frontier04Path.read_bytes
    _frontier04_protected = (
        PHASE7_FRONTIER04_ROOT
        / 'data/osrs_phase6_review_approval_batch12_v1.json'
    )

    def _tampered_frontier04_read(self):
        if self.resolve() == _frontier04_protected.resolve():
            return b'UNAUTHORISED REVIEW APPROVAL CHANGE'
        return _frontier04_reader(self)

    with _frontier04_patch.object(
        _Frontier04Path, 'read_bytes', _tampered_frontier04_read
    ):
        with pytest.raises(ValueError, match='Protected input changed'):
            build_phase7_fourth_frontier_preview()

    # Fifth frontier: twelve chained preview-only quests retain every blocker.
    from scripts.osrs_phase7_staging_frontier05 import (
        CANDIDATES as PHASE7_FRONTIER05_IDS,
        EXPECTED_UNRESOLVED as PHASE7_FRONTIER05_FINDINGS,
        SOURCE_PINS as PHASE7_FRONTIER05_PINS,
        ROOT as PHASE7_FRONTIER05_ROOT,
        BOOSTABILITY_SOURCE_CONFLICTS as PHASE7_FRONTIER05_CONFLICTS,
        build_phase7_fifth_frontier_preview,
    )
    from pathlib import Path as _Frontier05Path
    from unittest.mock import patch as _frontier05_patch

    fifth_frontier = build_phase7_fifth_frontier_preview()
    assert fifth_frontier.activation_authorised is False
    assert fifth_frontier.automatic_eligibility_authorised is False
    assert fifth_frontier.previous_frontier == fourth_frontier
    assert len(fifth_frontier.preview_catalogue) == 190
    assert fifth_frontier.preview_catalogue[:178] == fourth_frontier.preview_catalogue
    assert fifth_frontier.preview_catalogue[:151] == phase7.corrected_catalogue
    assert fifth_frontier.added_quest_ids == PHASE7_FRONTIER05_IDS
    assert len(PHASE7_FRONTIER05_IDS) == 12
    assert fifth_frontier.unresolved_findings == PHASE7_FRONTIER05_FINDINGS
    assert fifth_frontier.boostability_source_conflicts == PHASE7_FRONTIER05_CONFLICTS
    assert fifth_frontier.boostability_source_conflicts == {
        'recipe_for_disaster_another_cooks_quest': ('cooking',),
    }
    assert all(fifth_frontier.unmodelled_access[qid]
               for qid in PHASE7_FRONTIER05_IDS)
    assert all(fifth_frontier.quest_point_requirements[qid] == ()
               for qid in PHASE7_FRONTIER05_IDS)
    assert fifth_frontier.required_to_start[
        'recipe_for_disaster_another_cooks_quest']['cooking'] == 'unknown'
    assert fifth_frontier.required_to_start[
        'recipe_for_disaster_freeing_pirate_pete']['cooking'] == 'unknown'
    assert fifth_frontier.required_to_start[
        'miniquest_hopespears_will']['prayer'] == 'unknown'

    fifth_lookup = lookup(fifth_frontier.preview_catalogue)
    for qid in PHASE7_FRONTIER05_IDS:
        entry = fifth_lookup[qid]
        resolved = resolve(qid, fifth_frontier.preview_catalogue)
        assert qid in resolved.quest_ids
        assert set(entry.prerequisite_quest_ids).issubset(resolved.quest_ids)
        assert set(fifth_frontier.required_to_start[qid]) == set(
            entry.direct_skill_requirements
        )
        assert all(flag in ('yes', 'no', 'unknown')
                   for flag in fifth_frontier.required_to_start[qid].values())
        assert all(flag in ('yes', 'no', 'unknown')
                   for flag in fifth_frontier.prerequisite_start_flags[qid].values())
        for skill, level in entry.direct_skill_requirements.items():
            assert resolved.effective_skill_requirements.get(skill, 0) >= level
            assert resolved.skill_boostability_thresholds[skill][
                entry.direct_skill_boostability[skill]
            ] >= level
        with pytest.raises(
            QuestRequirementError, match='Unknown quest requirement id'
        ):
            resolve_phase5_curated_quest_skill_requirements((qid,))
    assert 'land_of_the_goblins' in resolve(
        'miniquest_hopespears_will', fifth_frontier.preview_catalogue
    ).quest_ids
    assert 'recipe_for_disaster_freeing_king_awowogei' in resolve(
        'monkey_madness_ii', fifth_frontier.preview_catalogue
    ).quest_ids
    assert 'recipe_for_disaster_another_cooks_quest' in resolve(
        'recipe_for_disaster_freeing_the_lumbridge_guide',
        fifth_frontier.preview_catalogue
    ).quest_ids
    assert 'data/osrs_phase6_review_approval_batch12_v1.json' in (
        PHASE7_FRONTIER05_PINS
    )
    _frontier05_reader = _Frontier05Path.read_bytes
    _frontier05_protected = (
        PHASE7_FRONTIER05_ROOT
        / 'data/osrs_phase6_review_approval_batch12_v1.json'
    )

    def _tampered_frontier05_read(self):
        if self.resolve() == _frontier05_protected.resolve():
            return b'UNAUTHORISED REVIEW APPROVAL CHANGE'
        return _frontier05_reader(self)

    with _frontier05_patch.object(
        _Frontier05Path, 'read_bytes', _tampered_frontier05_read
    ):
        with pytest.raises(ValueError, match='Protected input changed'):
            build_phase7_fifth_frontier_preview()

    # Sixth frontier: unknown boostability and unmodelled conditions stay blocked.
    from scripts.osrs_phase7_staging_frontier06 import (
        CANDIDATES as PHASE7_FRONTIER06_IDS,
        EXPECTED_UNRESOLVED as PHASE7_FRONTIER06_FINDINGS,
        EXPECTED_QUEST_POINTS as PHASE7_FRONTIER06_QP,
        SOURCE_PINS as PHASE7_FRONTIER06_PINS,
        ROOT as PHASE7_FRONTIER06_ROOT,
        build_phase7_sixth_frontier_preview,
    )
    from pathlib import Path as _Frontier06Path
    from unittest.mock import patch as _frontier06_patch

    sixth_frontier = build_phase7_sixth_frontier_preview()
    assert sixth_frontier.activation_authorised is False
    assert sixth_frontier.automatic_eligibility_authorised is False
    assert sixth_frontier.previous_frontier == fifth_frontier
    assert len(sixth_frontier.preview_catalogue) == 201
    assert sixth_frontier.preview_catalogue[:190] == fifth_frontier.preview_catalogue
    assert sixth_frontier.preview_catalogue[:151] == phase7.corrected_catalogue
    assert sixth_frontier.added_quest_ids == PHASE7_FRONTIER06_IDS
    assert len(PHASE7_FRONTIER06_IDS) == 11
    assert sixth_frontier.unresolved_findings == PHASE7_FRONTIER06_FINDINGS
    assert all(sixth_frontier.unmodelled_access[qid]
               for qid in PHASE7_FRONTIER06_IDS)
    for qid, (level, flag) in PHASE7_FRONTIER06_QP.items():
        assert sixth_frontier.quest_point_requirements[qid] == (level,)
        assert sixth_frontier.quest_point_start_flags[qid] == flag
    assert sixth_frontier.required_to_start['a_ruff_situation']['crafting'] == 'unknown'
    assert sixth_frontier.required_to_start['crab_quest'] == {
        'sailing': 'unknown', 'fishing': 'unknown',
    }
    assert sixth_frontier.required_to_start['miniquest_vale_totems']['fletching'] == 'unknown'
    assert sixth_frontier.required_to_start['the_curse_of_arrav']['slayer'] == 'unknown'
    assert sixth_frontier.required_to_start['while_guthix_sleeps']['firemaking'] == 'unknown'
    assert sixth_frontier.source_exceptions['grim_tales'] == 'TWO_AGILITY_CHECKS'
    assert sixth_frontier.source_exceptions['while_guthix_sleeps'] == (
        'COMPOUND_WARRIORS_GUILD_ALTERNATIVE'
    )
    sixth_lookup = lookup(sixth_frontier.preview_catalogue)
    for qid in PHASE7_FRONTIER06_IDS:
        entry = sixth_lookup[qid]
        resolved = resolve(qid, sixth_frontier.preview_catalogue)
        assert qid in resolved.quest_ids
        assert set(entry.prerequisite_quest_ids).issubset(resolved.quest_ids)
        assert set(sixth_frontier.required_to_start[qid]) == set(
            entry.direct_skill_requirements
        )
        assert all(flag in ('yes', 'no', 'unknown')
                   for flag in sixth_frontier.required_to_start[qid].values())
        assert all(flag in ('yes', 'no', 'unknown')
                   for flag in sixth_frontier.prerequisite_start_flags[qid].values())
        for skill, level in entry.direct_skill_requirements.items():
            assert resolved.effective_skill_requirements.get(skill, 0) >= level
            assert resolved.skill_boostability_thresholds[skill][
                entry.direct_skill_boostability[skill]
            ] >= level
        with pytest.raises(
            QuestRequirementError, match='Unknown quest requirement id'
        ):
            resolve_phase5_curated_quest_skill_requirements((qid,))
    assert sixth_lookup['a_ruff_situation'].direct_skill_boostability['crafting'] == 'unknown'
    assert sixth_lookup['crab_quest'].direct_skill_boostability == {
        'sailing': 'unknown', 'fishing': 'unknown'
    }
    assert sixth_lookup['current_affairs'].direct_skill_boostability['fishing'] == 'unknown'
    assert sixth_lookup['the_curse_of_arrav'].direct_skill_boostability['slayer'] == 'unknown'
    assert sixth_lookup['while_guthix_sleeps'].direct_skill_boostability['firemaking'] == 'unknown'
    assert 'recipe_for_disaster_freeing_sir_amik_varze' in resolve(
        'recipe_for_disaster_defeating_the_culinaromancer',
        sixth_frontier.preview_catalogue
    ).quest_ids
    assert 'while_guthix_sleeps' in resolve(
        'miniquest_the_fractured_archive', sixth_frontier.preview_catalogue
    ).quest_ids
    assert 'data/osrs_phase6_review_approval_batch12_v1.json' in (
        PHASE7_FRONTIER06_PINS
    )
    _frontier06_reader = _Frontier06Path.read_bytes
    _frontier06_protected = (
        PHASE7_FRONTIER06_ROOT
        / 'data/osrs_phase6_review_approval_batch12_v1.json'
    )

    def _tampered_frontier06_read(self):
        if self.resolve() == _frontier06_protected.resolve():
            return b'UNAUTHORISED REVIEW APPROVAL CHANGE'
        return _frontier06_reader(self)

    with _frontier06_patch.object(
        _Frontier06Path, 'read_bytes', _tampered_frontier06_read
    ):
        with pytest.raises(ValueError, match='Protected input changed'):
            build_phase7_sixth_frontier_preview()

    # Seventh frontier: ten non-operational previews, with optional skills
    # represented as unmeasured alternatives, not compulsory thresholds.
    from scripts.osrs_phase7_staging_frontier07 import (
        CANDIDATES as PHASE7_FRONTIER07_IDS,
        EXPECTED_UNRESOLVED as PHASE7_FRONTIER07_FINDINGS,
        NONMANDATORY as PHASE7_FRONTIER07_NONMANDATORY,
        PARTIAL_QUESTS as PHASE7_FRONTIER07_PARTIAL,
        SOURCE_PINS as PHASE7_FRONTIER07_PINS,
        ROOT as PHASE7_FRONTIER07_ROOT,
        build_phase7_seventh_frontier_preview,
    )
    from pathlib import Path as _Frontier07Path
    from unittest.mock import patch as _frontier07_patch

    seventh_frontier = build_phase7_seventh_frontier_preview()
    assert seventh_frontier.activation_authorised is False
    assert seventh_frontier.automatic_eligibility_authorised is False
    assert seventh_frontier.previous_frontier == sixth_frontier
    assert seventh_frontier.preview_catalogue[:201] == sixth_frontier.preview_catalogue
    assert seventh_frontier.preview_catalogue[:151] == phase7.corrected_catalogue
    assert len(seventh_frontier.preview_catalogue) == 211
    assert len({e.quest_id for e in seventh_frontier.preview_catalogue}) == 211
    assert len(PHASE7_FRONTIER07_IDS) == 10
    assert seventh_frontier.added_quest_ids == PHASE7_FRONTIER07_IDS
    assert seventh_frontier.unresolved_findings == PHASE7_FRONTIER07_FINDINGS
    assert seventh_frontier.excluded_missing_source == ('a_porcine_of_interest',)
    assert 'a_porcine_of_interest' not in {
        e.quest_id for e in seventh_frontier.preview_catalogue
    }
    seventh_lookup = lookup(seventh_frontier.preview_catalogue)
    for qid in PHASE7_FRONTIER07_IDS:
        entry = seventh_lookup[qid]
        resolved = resolve(qid, seventh_frontier.preview_catalogue)
        assert qid in resolved.quest_ids
        assert set(entry.prerequisite_quest_ids).issubset(resolved.quest_ids)
        assert seventh_frontier.unmodelled_access[qid]
        assert set(seventh_frontier.required_to_start[qid]) == set(
            seventh_frontier.source_skill_rows[qid]
        )
        assert all(flag in ('yes', 'no', 'unknown')
                   for flag in seventh_frontier.required_to_start[qid].values())
        assert all(flag in ('yes', 'no', 'unknown')
                   for flag in seventh_frontier.prerequisite_start_flags[qid].values())
        for skill, level in entry.direct_skill_requirements.items():
            assert resolved.effective_skill_requirements.get(skill, 0) >= level
            assert resolved.skill_boostability_thresholds[skill][
                entry.direct_skill_boostability[skill]
            ] >= level
        for skill, (level, boostability, evidence) in (
            seventh_frontier.nonmandatory_skill_routes[qid].items()
        ):
            assert skill not in entry.direct_skill_requirements
            assert seventh_frontier.source_skill_rows[qid][skill][:2] == (
                level, boostability
            )
            assert any(
                c.condition_kind == 'ALTERNATIVE_SKILL_OR_NON_SKILL'
                and c.alternative_skill_route == (skill, level, boostability)
                and c.evidence_status == 'NOT_INDEPENDENTLY_MEASURED'
                and c.planning_policy == 'ASSUMED_FOR_PLANNING_ONLY'
                for c in entry.non_skill_conditions
            )
        for partial in PHASE7_FRONTIER07_PARTIAL.get(qid, ()):
            assert any(
                c.condition_kind == 'PARTIAL_QUEST_PROGRESSION'
                and c.partial_quest_id == partial
                and c.evidence_status == 'NOT_INDEPENDENTLY_MEASURED'
                for c in entry.non_skill_conditions
            )
        with pytest.raises(
            QuestRequirementError, match='Unknown quest requirement id'
        ):
            resolve_phase5_curated_quest_skill_requirements((qid,))
    assert len(PHASE7_FRONTIER07_NONMANDATORY) == 5
    assert 'firemaking' not in seventh_lookup['enakhras_lament'].direct_skill_requirements
    assert 'fishing' not in seventh_lookup['rum_deal'].direct_skill_requirements
    assert 'woodcutting' not in seventh_lookup['my_arms_big_adventure'].direct_skill_requirements
    assert 'defence' not in seventh_lookup['rag_and_bone_man_ii'].direct_skill_requirements
    assert 'prayer' not in seventh_lookup['miniquest_curse_of_the_empty_lord'].direct_skill_requirements
    assert seventh_frontier.required_to_start['cabin_fever']['agility'] == 'unknown'
    assert seventh_frontier.required_to_start['making_friends_with_my_arm']['construction'] == 'unknown'
    assert seventh_frontier.required_to_start['the_great_brain_robbery'] == {
        'crafting': 'unknown', 'construction': 'unknown', 'prayer': 'unknown'
    }
    assert 'rum_deal' in resolve(
        'the_great_brain_robbery', seventh_frontier.preview_catalogue
    ).quest_ids
    assert 'my_arms_big_adventure' in resolve(
        'desert_treasure_ii_the_fallen_empire', seventh_frontier.preview_catalogue
    ).quest_ids
    assert 'miniquest_his_faithful_servants' in resolve(
        'desert_treasure_ii_the_fallen_empire', seventh_frontier.preview_catalogue
    ).quest_ids
    assert 'data/osrs_phase6_review_approval_batch12_v1.json' in (
        PHASE7_FRONTIER07_PINS
    )
    _frontier07_reader = _Frontier07Path.read_bytes
    _frontier07_protected = (
        PHASE7_FRONTIER07_ROOT
        / 'data/osrs_phase6_review_approval_batch12_v1.json'
    )

    def _tampered_frontier07_read(self):
        if self.resolve() == _frontier07_protected.resolve():
            return b'UNAUTHORISED REVIEW APPROVAL CHANGE'
        return _frontier07_reader(self)

    with _frontier07_patch.object(
        _Frontier07Path, 'read_bytes', _tampered_frontier07_read
    ):
        with pytest.raises(ValueError, match='Protected input changed'):
            build_phase7_seventh_frontier_preview()

    # Eighth frontier: verified missing-field source remains quarantined to preview.
    from pathlib import Path as _Frontier08Path
    from unittest import mock as _frontier08_mock
    from scripts.osrs_phase7_staging_frontier08 import (
        ROOT as PHASE7_FRONTIER08_ROOT,
        EVIDENCE_FILE as PHASE7_FRONTIER08_EVIDENCE_FILE,
        EVIDENCE_SHA256 as PHASE7_FRONTIER08_EVIDENCE_SHA,
        SOURCE_PINS as PHASE7_FRONTIER08_PINS,
        UNRESOLVED as PHASE7_FRONTIER08_UNRESOLVED,
        build_phase7_eighth_frontier_preview,
    )
    eighth_frontier = build_phase7_eighth_frontier_preview()
    assert eighth_frontier.activation_authorised is False
    assert eighth_frontier.automatic_eligibility_authorised is False
    assert eighth_frontier.missing_field_exception_is_historical_resolution is False
    assert eighth_frontier.source_verified_for_preview_only is True
    assert eighth_frontier.frozen_requirements_status == 'FIELD_ABSENT'
    assert eighth_frontier.evidence_status == 'SUPPLEMENTAL_VERIFIED_PREVIEW_ONLY'
    assert eighth_frontier.unresolved_findings == {
        'a_porcine_of_interest': PHASE7_FRONTIER08_UNRESOLVED,
    }
    assert len(eighth_frontier.unmodelled_access['a_porcine_of_interest']) == 4
    assert len(eighth_frontier.previous_frontier.preview_catalogue) == 211
    assert len(eighth_frontier.preview_catalogue) == 212
    assert eighth_frontier.preview_catalogue[:211] == (
        eighth_frontier.previous_frontier.preview_catalogue
    )
    assert eighth_frontier.added_quest_ids == ('a_porcine_of_interest',)
    assert len({x.quest_id for x in eighth_frontier.preview_catalogue}) == 212
    assert len(get_phase5_curated_quest_requirements()) == 151
    _porcine = eighth_frontier.preview_catalogue[-1]
    assert _porcine.quest_id == 'a_porcine_of_interest'
    assert _porcine.direct_skill_requirements == {}
    assert _porcine.prerequisite_quest_ids == ()
    assert _porcine.direct_skill_boostability == {}
    assert resolve('a_porcine_of_interest', eighth_frontier.preview_catalogue).quest_ids == (
        'a_porcine_of_interest',
    )
    with pytest.raises(
        QuestRequirementError, match='Unknown quest requirement id'
    ):
        resolve_phase5_curated_quest_skill_requirements(('a_porcine_of_interest',))
    assert 'scripts/osrs_phase7_staging_frontier07.py' in PHASE7_FRONTIER08_PINS
    assert 'data/osrs_requirement_reviews_v1.json' in PHASE7_FRONTIER08_PINS
    import hashlib as _frontier08_hashlib
    _evidence_path = PHASE7_FRONTIER08_ROOT / PHASE7_FRONTIER08_EVIDENCE_FILE
    assert _frontier08_hashlib.sha256(_evidence_path.read_bytes()).hexdigest() == (
        PHASE7_FRONTIER08_EVIDENCE_SHA
    )
    _orig08_read = _Frontier08Path.read_bytes
    def _tampered08_evidence(self):
        if self.resolve() == _evidence_path.resolve():
            return b'UNAUTHORISED MISSING SOURCE EXCEPTION MODIFICATION'
        return _orig08_read(self)
    with _frontier08_mock.patch.object(
        _Frontier08Path, 'read_bytes', _tampered08_evidence
    ):
        with pytest.raises(ValueError, match='evidence fingerprint changed'):
            build_phase7_eighth_frontier_preview()

    # Phase 7: immutable, fail-closed consolidated blocker registry (280.523).
    from dataclasses import FrozenInstanceError as _BlockerFrozenError
    from pathlib import Path as _BlockerPath
    from unittest import mock as _blocker_mock
    from scripts.osrs_phase7_eligibility_blockers import (
        ROOT as PHASE7_BLOCKER_ROOT,
        PINS as PHASE7_BLOCKER_PINS,
        NOT_AUTHORISED as PHASE7_NOT_AUTHORISED,
        build_phase7_blocker_report,
    )
    _blocker_report = build_phase7_blocker_report()
    assert _blocker_report.activation_authorised is False
    assert _blocker_report.automatic_eligibility_authorised is False
    assert _blocker_report.live_catalogue_size == 151
    assert len(_blocker_report.records) == 61
    assert len({r.quest_id for r in _blocker_report.records}) == 61
    assert all(r.status == PHASE7_NOT_AUTHORISED and
               r.activation_authorised is False and
               r.automatic_eligibility_authorised is False and
               r.has(PHASE7_NOT_AUTHORISED)
               for r in _blocker_report.records)
    assert _blocker_report.count('HISTORICAL_UNRESOLVED_FINDING') == 45
    assert _blocker_report.count('UNKNOWN_BOOSTABILITY') == 6
    assert _blocker_report.count('UNKNOWN_SKILL_START_TIME') == 17
    # Earlier audit counted 31 exact lowercase flags; two source records
    # contain uppercase UNKNOWN. Both must be reported, not dropped.
    assert _blocker_report.count('UNKNOWN_PREREQUISITE_START_TIME') == 33
    assert _blocker_report.count('SOURCE_CASE_VARIANT_UNKNOWN_FLAG') == 2
    assert _blocker_report.count('QUEST_POINTS_UNMEASURED') == 6
    assert _blocker_report.count('ACCESS_UNMEASURED') == 43
    assert _blocker_report.count('PREVIEW_ONLY_PREREQUISITE') == 27
    assert _blocker_report.count('ALTERNATIVE_OR_COMPOUND_ROUTE_REVIEW') == 10
    assert _blocker_report.count('NONMANDATORY_SKILL_ROUTE_UNMEASURED') == 5
    assert _blocker_report.count('MISSING_FROZEN_REQUIREMENTS_FIELD') == 1
    assert _blocker_report.count('EXPLICIT_UNMEASURED_CONDITION') == 5
    for _record in _blocker_report.records:
        assert _blocker_report.for_quest(_record.quest_id) is _record
        with pytest.raises(QuestRequirementError, match='Unknown quest requirement id'):
            resolve_phase5_curated_quest_skill_requirements((_record.quest_id,))
    with pytest.raises(KeyError):
        _blocker_report.for_quest('this_is_not_staged')
    _porcine_block = _blocker_report.for_quest('a_porcine_of_interest')
    assert _porcine_block.has('MISSING_FROZEN_REQUIREMENTS_FIELD')
    assert _porcine_block.has('HISTORICAL_UNRESOLVED_FINDING')
    assert _porcine_block.has('ACCESS_UNMEASURED')
    _sir_amik_block = _blocker_report.for_quest('recipe_for_disaster_freeing_sir_amik_varze')
    assert any(b.code == 'QUEST_POINTS_UNMEASURED' and '107' in b.detail
               for b in _sir_amik_block.blockers)
    assert {'miniquest_mage_arena_ii', 'wanted'} == {
        r.quest_id for r in _blocker_report.records
        if r.has('SOURCE_CASE_VARIANT_UNKNOWN_FLAG')
    }
    assert any('UNKNOWN' in m.original_json for m in
               _blocker_report.for_quest('wanted').metadata)
    with pytest.raises(_BlockerFrozenError):
        _porcine_block.status = 'ELIGIBLE'
    with pytest.raises(_BlockerFrozenError):
        _porcine_block.blockers[0].code = 'ELIGIBLE'
    _protected = PHASE7_BLOCKER_ROOT / 'data/osrs_requirement_reviews_v1.json'
    assert 'data/osrs_requirement_reviews_v1.json' in PHASE7_BLOCKER_PINS
    _original_read = _BlockerPath.read_bytes
    def _tampered_blocker_read(self):
        if self.resolve() == _protected.resolve():
            return b'UNAUTHORISED HISTORICAL REVIEW CHANGE'
        return _original_read(self)
    with _blocker_mock.patch.object(_BlockerPath, 'read_bytes', _tampered_blocker_read):
        with pytest.raises(ValueError, match='Protected source fingerprint mismatch'):
            build_phase7_blocker_report()
    # Phase 7: fail-closed, unverified Quest Points comparisons (280.524).
    from dataclasses import FrozenInstanceError as _QPFrozenError
    from pathlib import Path as _QPPath
    from unittest import mock as _qp_mock
    from scripts.osrs_phase7_quest_point_evidence import (
        BLOCKER_MODULE as _QP_BLOCKER_MODULE,
        EXPECTED_THRESHOLDS as _QP_EXPECTED_THRESHOLDS,
        NO_OBSERVATION as _QP_NO_OBSERVATION,
        BELOW as _QP_BELOW,
        AT_OR_ABOVE as _QP_AT_OR_ABOVE,
        COMPARISON_SCOPE as _QP_SCOPE,
        build_phase7_quest_point_evidence_report as _qp_evidence,
    )
    _qpt = _qp_evidence()
    assert _qpt.scope == _QP_SCOPE
    assert _qpt.activation_authorised is False
    assert _qpt.automatic_eligibility_authorised is False
    assert _qpt.player_evidence_verified is False
    assert _qpt.supplied_unverified_points is None
    assert len(_qpt.comparisons) == 6
    assert {r.quest_id: r.required_points for r in _qpt.comparisons} == _QP_EXPECTED_THRESHOLDS
    assert {r.comparison_status for r in _qpt.comparisons} == {_QP_NO_OBSERVATION}
    assert all(not r.activation_authorised and
               not r.automatic_eligibility_authorised and
               not r.player_evidence_verified and
               r.blocker_record.has('PREVIEW_ONLY_NOT_AUTHORISED') and
               r.blocker_record.has('QUEST_POINTS_UNMEASURED')
               for r in _qpt.comparisons)
    assert _qpt.for_quest('recipe_for_disaster_freeing_sir_amik_varze').source_quest_point_start_flag == 'unknown'
    assert _qpt.for_quest('recipe_for_disaster_defeating_the_culinaromancer').source_quest_point_start_flag == 'yes'
    assert _qpt.for_quest('while_guthix_sleeps').source_quest_point_start_flag == 'yes'
    assert _qpt.for_quest('enlightened_journey').source_quest_point_start_flag is None
    for _supplied in (0, 19, 20, 31, 32, 99, 100, 106, 107, 174, 175, 179, 180, 200):
        _result = _qp_evidence(_supplied)
        assert _result.supplied_unverified_points == _supplied
        assert _result.activation_authorised is False
        assert _result.player_evidence_verified is False
        for _q in _result.comparisons:
            assert _q.comparison_status == (_QP_BELOW if _supplied < _q.required_points
                                            else _QP_AT_OR_ABOVE)
            assert _q.blocker_record.has('PREVIEW_ONLY_NOT_AUTHORISED')
            assert _q.blocker_record.has('QUEST_POINTS_UNMEASURED')
            assert not _q.activation_authorised and not _q.automatic_eligibility_authorised
            assert not _q.player_evidence_verified
            assert _q.scope == _QP_SCOPE
    for _invalid in (True, False, -1, 1.0, 180.5, '180', [], {}, object()):
        with pytest.raises(ValueError, match='non-negative integer'):
            _qp_evidence(_invalid)
    with pytest.raises(KeyError):
        _qpt.for_quest('a_porcine_of_interest')
    with pytest.raises(_QPFrozenError):
        _qpt.comparisons[0].comparison_status = 'ELIGIBLE'
    with pytest.raises(_QPFrozenError):
        _qpt.comparisons[0].blocker_record.activation_authorised = True
    _qp_original_read = _QPPath.read_bytes
    def _qp_tampered(self):
        if self.resolve() == _QP_BLOCKER_MODULE.resolve():
            return b'TAMPERED BLOCKER REGISTRY'
        return _qp_original_read(self)
    with _qp_mock.patch.object(_QPPath, 'read_bytes', _qp_tampered):
        with pytest.raises(ValueError, match='Consolidated blocker registry fingerprint changed'):
            _qp_evidence()
    # Phase 7: frozen start-time and partial progression reporting (280.525).
    from dataclasses import FrozenInstanceError as _SPFrozenError
    from pathlib import Path as _SPPath
    from unittest import mock as _sp_mock
    from scripts.osrs_phase7_start_progress_evidence import (
        REGISTRY_FILE as _SP_REGISTRY,
        QUEST_POINTS_FILE as _SP_QUEST_POINTS,
        NO_PLAYER_PROGRESSION_EVIDENCE as _SP_NO_EVIDENCE,
        REPORT_SCOPE as _SP_SCOPE,
        build_phase7_start_progress_report as _sp_build,
    )
    _spr = _sp_build()
    assert _spr.scope == _SP_SCOPE
    assert _spr.activation_authorised is False
    assert _spr.automatic_eligibility_authorised is False
    assert _spr.player_progress_verified is False
    assert len(_spr.records) == 61
    for _sp_kind, _sp_any, _sp_unknown in (
        ('required_to_start', 43, 17),
        ('prerequisite_start_flags', 35, 33),
        ('quest_point_start_flags', 11, 9),
    ):
        assert _spr.quest_count(_sp_kind) == _sp_any
        assert _spr.quest_count(_sp_kind, unknown_only=True) == _sp_unknown
    assert all(_r.status == 'PREVIEW_ONLY_NOT_AUTHORISED' and
               _r.original_blocker_record.has('PREVIEW_ONLY_NOT_AUTHORISED') and
               _r.activation_authorised is False and
               _r.automatic_eligibility_authorised is False and
               _r.player_progress_verified is False and
               all(_f.evidence_status == _SP_NO_EVIDENCE and
                   _f.original_token.lower() in ('yes', 'no', 'unknown') and
                   _f.activation_authorised is False and
                   _f.automatic_eligibility_authorised is False
                   for _f in _r.flags) and
               all(_p.evidence_status == _SP_NO_EVIDENCE and
                   _p.activation_authorised is False and
                   _p.automatic_eligibility_authorised is False
                   for _p in _r.progress)
               for _r in _spr.records)
    _sp_wanted = _spr.for_quest('wanted')
    assert any(_f.kind == 'prerequisite_start_flags' and
               _f.original_token == 'UNKNOWN' and _f.is_unknown
               for _f in _sp_wanted.flags)
    _sp_training = _spr.for_quest('miniquest_barbarian_training')
    assert any(_f.original_token == 'NO' and not _f.is_unknown
               for _f in _sp_training.flags)
    _sp_rag = _spr.for_quest('rag_and_bone_man_ii')
    assert any(_f.original_token == 'yes' and not _f.is_unknown and
               _f.source_key == 'rag_and_bone_man_i'
               for _f in _sp_rag.flags)
    assert any(_f.original_token == 'no' and not _f.is_unknown
               for _f in _sp_rag.flags)
    assert sum(any(p.source_kind == 'HISTORICAL_FINDING_CODE_ONLY'
                   for p in _r.progress) for _r in _spr.records) == 7
    assert sum(any(p.source_kind == 'TYPED_PARTIAL_PROGRESSION_UNMEASURED'
                   for p in _r.progress) for _r in _spr.records) == 2
    assert sum(p.source_kind == 'TYPED_PARTIAL_PROGRESSION_UNMEASURED'
               for _r in _spr.records for p in _r.progress) == 3
    assert sum(p.source_kind == 'TYPED_PARTIAL_PROGRESSION_UNMEASURED'
               for p in _spr.for_quest('miniquest_curse_of_the_empty_lord').progress) == 2
    assert sum(p.source_kind == 'TYPED_PARTIAL_PROGRESSION_UNMEASURED'
               for p in _spr.for_quest('rag_and_bone_man_ii').progress) == 1
    assert any(p.exact_source_text == 'STARTED_LEGENDS_QUEST_ACCESS_NOT_MODELLED'
               for p in _spr.for_quest('recipe_for_disaster_freeing_sir_amik_varze').progress)
    with pytest.raises(KeyError):
        _spr.for_quest('not_a_reviewed_quest')
    with pytest.raises(_SPFrozenError):
        _sp_wanted.player_progress_verified = True
    with pytest.raises(_SPFrozenError):
        _sp_wanted.flags[0].original_token = 'yes'
    _sp_original_read = _SPPath.read_bytes
    def _sp_tampered_registry(self):
        if self.resolve() == _SP_REGISTRY.resolve():
            return b'TAMPERED BLOCKER REGISTRY'
        return _sp_original_read(self)
    with _sp_mock.patch.object(_SPPath, 'read_bytes', _sp_tampered_registry):
        with pytest.raises(ValueError, match='Protected predecessor fingerprint changed'):
            _sp_build()
    def _sp_tampered_questpoints(self):
        if self.resolve() == _SP_QUEST_POINTS.resolve():
            return b'TAMPERED QUEST POINTS REPORT'
        return _sp_original_read(self)
    with _sp_mock.patch.object(_SPPath, 'read_bytes', _sp_tampered_questpoints):
        with pytest.raises(ValueError, match='Protected predecessor fingerprint changed'):
            _sp_build()
    # Phase 7: fail-closed optional skill and unmeasured access reporting (280.526).
    from dataclasses import FrozenInstanceError as _CRFrozenError
    from pathlib import Path as _CRPath
    from unittest import mock as _cr_mock
    from scripts.osrs_phase7_conditional_routes_evidence import (
        PREDECESSOR_PINS as _CR_PINS,
        UNMEASURED as _CR_UNMEASURED,
        SCOPE as _CR_SCOPE,
        build_phase7_conditional_route_report as _cr_build,
    )
    _crr = _cr_build()
    assert _crr.scope == _CR_SCOPE
    assert _crr.activation_authorised is False
    assert _crr.automatic_eligibility_authorised is False
    assert _crr.player_evidence_verified is False
    assert len(_crr.records) == 61
    _cr_alt_quests = {
        'enakhras_lament', 'miniquest_curse_of_the_empty_lord',
        'my_arms_big_adventure', 'rag_and_bone_man_ii', 'rum_deal',
    }
    assert {r.quest_id for r in _crr.records if r.alternatives} == _cr_alt_quests
    assert sum(len(r.alternatives) for r in _crr.records) == 5
    assert sum(r.has_broad_route_review_flag for r in _crr.records) == 10
    assert sum(bool(r.alternatives) and r.has_broad_route_review_flag
               for r in _crr.records) == 5
    assert sum(sum(n.kind == 'UNMODELLED_ACCESS' for n in r.access_notes)
               for r in _crr.records) == 79
    assert sum(any(n.kind == 'UNMODELLED_ACCESS' for n in r.access_notes)
                   for r in _crr.records) == 43
    assert sum(sum(n.kind == 'ACCESS_SCOPE_CAUTION' for n in r.access_notes)
               for r in _crr.records) == 13
    assert all(r.status == 'PREVIEW_ONLY_NOT_AUTHORISED' and
               r.original_blocker_record.has('PREVIEW_ONLY_NOT_AUTHORISED') and
               r.activation_authorised is False and
               r.automatic_eligibility_authorised is False and
               r.player_evidence_verified is False and
               all(a.player_evidence_status == _CR_UNMEASURED and
                   a.is_compulsory_direct_skill is False and
                   a.activation_authorised is False and
                   a.automatic_eligibility_authorised is False and
                   a.source_bypass_marker and a.source_condition_detail and
                   a.listed_start_flag in ('yes','no','unknown')
                   for a in r.alternatives) and
               all(n.player_evidence_status == _CR_UNMEASURED and
                   n.activation_authorised is False and
                   n.automatic_eligibility_authorised is False
                   for n in r.access_notes)
               for r in _crr.records)
    _cr_expectations = {
        'enakhras_lament': ('firemaking', 45, 'yes', 'no'),
        'miniquest_curse_of_the_empty_lord': ('prayer', 31, 'no', 'no'),
        'my_arms_big_adventure': ('woodcutting', 10, 'no', 'unknown'),
        'rag_and_bone_man_ii': ('defence', 20, 'no', 'no'),
        'rum_deal': ('fishing', 50, 'yes', 'no'),
    }
    for _cr_qid, _cr_expect in _cr_expectations.items():
        _cr_entry = _crr.for_quest(_cr_qid)
        assert len(_cr_entry.alternatives) == 1
        _cr_alt = _cr_entry.alternatives[0]
        assert (_cr_alt.skill, _cr_alt.listed_level,
                _cr_alt.listed_boostability, _cr_alt.listed_start_flag) == _cr_expect
        assert _cr_entry.original_blocker_record.has('NONMANDATORY_SKILL_ROUTE_UNMEASURED')
        assert _cr_entry.original_blocker_record.has('EXPLICIT_UNMEASURED_CONDITION')
    # The broad warning must never be misrepresented as a typed alternative.
    assert not _crr.for_quest('desert_treasure_ii_the_fallen_empire').alternatives
    assert _crr.for_quest('desert_treasure_ii_the_fallen_empire').has_broad_route_review_flag
    assert any('Warriors' in n.original_text for n in
               _crr.for_quest('while_guthix_sleeps').access_notes)
    with pytest.raises(KeyError):
        _crr.for_quest('not_a_reviewed_quest')
    with pytest.raises(_CRFrozenError):
        _crr.records[0].activation_authorised = True
    with pytest.raises(_CRFrozenError):
        _crr.for_quest('rum_deal').alternatives[0].is_compulsory_direct_skill = True
    _cr_original_read = _CRPath.read_bytes
    for _cr_name, _cr_expected in _CR_PINS.items():
        def _cr_tampered_predecessor(self):
            if self.resolve() == (_CRPath('scripts') / _CRPath(_cr_name).name).resolve():
                return b'TAMPERED PHASE 7 CONDITION SOURCE'
            return _cr_original_read(self)
        with _cr_mock.patch.object(_CRPath, 'read_bytes', _cr_tampered_predecessor):
            with pytest.raises(ValueError, match='Protected predecessor fingerprint changed'):
                _cr_build()
    # Phase 7: source-faithful parser-omission and discrepancy boundary (280.527).
    from dataclasses import FrozenInstanceError as _SIFrozenError
    from pathlib import Path as _SIPath
    from unittest import mock as _si_mock
    from scripts.osrs_phase7_source_integrity_evidence import (
        PREDECESSOR_PINS as _SI_PINS, PARSER_OMISSION_CODES as _SI_PARSER,
        SOURCE_DISCREPANCY_CODES as _SI_DISCREPANCIES,
        SCOPE as _SI_SCOPE,
        build_phase7_source_integrity_report as _si_build,
    )
    _sir = _si_build()
    assert _sir.scope == _SI_SCOPE
    assert _sir.activation_authorised is False
    assert _sir.automatic_eligibility_authorised is False
    assert _sir.player_evidence_verified is False
    assert _sir.prerequisite_graph_modified is False
    assert len(_sir.records) == 61
    assert sum(len(r.parser_omissions) for r in _sir.records) == 6
    assert sum(bool(r.parser_omissions) for r in _sir.records) == 5
    assert sum(len(r.published_source_discrepancies) for r in _sir.records) == 2
    assert sum(len(r.inherited_or_started_milestones) for r in _sir.records) == 7
    assert sum(len(r.preview_only_parsed_prerequisites) for r in _sir.records) == 44
    assert sum(bool(r.preview_only_parsed_prerequisites) for r in _sir.records) == 27
    _si_finding_quests = {
        'desert_treasure_ii_the_fallen_empire', 'miniquest_his_faithful_servants',
        'miniquest_lair_of_tarn_razorlor', 'miniquest_the_generals_shadow',
        'secrets_of_the_north',
    }
    assert {r.quest_id for r in _sir.records if r.parser_omissions} == _si_finding_quests
    assert {r.quest_id for r in _sir.records if r.published_source_discrepancies} == {
        'miniquest_hopespears_will', 'recipe_for_disaster_another_cooks_quest'}
    assert all(r.status == 'PREVIEW_ONLY_NOT_AUTHORISED' and
               r.original_blockers.has('PREVIEW_ONLY_NOT_AUTHORISED') and
               r.activation_authorised is False and
               r.automatic_eligibility_authorised is False and
               r.player_evidence_verified is False and
               r.missing_links_inferred_as_prerequisites is False and
               all(f.code in _SI_PARSER and f.original_status == 'UNRESOLVED' and
                   f.exact_detail and f.requires_separate_review is True and
                   f.player_evidence_status == 'NOT_OBSERVED_OR_VERIFIED' and
                   f.activation_authorised is False and
                   f.automatic_eligibility_authorised is False for f in r.parser_omissions) and
               all(f.code in _SI_DISCREPANCIES and f.exact_detail and
                   f.original_status == 'UNRESOLVED' for f in r.published_source_discrepancies)
               for r in _sir.records)
    # Missing parser links must remain absent from the operational preview graph.
    _si_servants = _sir.for_quest('miniquest_his_faithful_servants')
    assert _si_servants.parsed_direct_prerequisites == ()
    assert any('Priest in Peril' in f.exact_detail for f in _si_servants.parser_omissions)
    _si_lair = _sir.for_quest('miniquest_lair_of_tarn_razorlor')
    assert _si_lair.parsed_direct_prerequisites == ()
    assert any('Haunted Mine' in f.exact_detail for f in _si_lair.parser_omissions)
    _si_shadow = _sir.for_quest('miniquest_the_generals_shadow')
    assert _si_shadow.parsed_direct_prerequisites == ()
    assert {f.code for f in _si_shadow.parser_omissions} == {
        'CURSE_OF_THE_EMPTY_LORD_LINK_NOT_PARSED', 'FIGHT_ARENA_LINK_NOT_PARSED'}
    assert not _sir.for_quest('wanted').parser_omissions
    assert _sir.for_quest('wanted').preview_only_parsed_prerequisites == (
        'miniquest_enter_the_abyss',)
    assert any('Cook' in f.exact_detail for f in
               _sir.for_quest('recipe_for_disaster_another_cooks_quest').published_source_discrepancies)
    assert any(f.evidence_refs for r in _sir.records for f in r.parser_omissions)
    with pytest.raises(KeyError):
        _sir.for_quest('invalid_quest')
    with pytest.raises(_SIFrozenError):
        _sir.records[0].activation_authorised = True
    with pytest.raises(_SIFrozenError):
        _sir.for_quest('miniquest_his_faithful_servants').parser_omissions[0].requires_separate_review = False
    _si_original_read = _SIPath.read_bytes
    for _si_name in _SI_PINS:
        def _si_tampered(self):
            if self.resolve() == (_SIPath(_si_name)).resolve():
                return b'TAMPERED PHASE 7 SOURCE INTEGRITY'
            return _si_original_read(self)
        with _si_mock.patch.object(_SIPath, 'read_bytes', _si_tampered):
            with pytest.raises(ValueError, match='Protected predecessor fingerprint changed'):
                _si_build()
    # Phase 7: source-frozen boostability, live metadata gaps and multi-stage requirements (280.528).
    from dataclasses import FrozenInstanceError as _bo_frozen
    from pathlib import Path as _bo_Path
    from unittest import mock as _bo_mock
    from scripts.osrs_phase7_boostability_evidence import (
        PREDECESSOR_PINS as _bo_pins,
        LIVE_METADATA_GAP_IDS as _bo_live_gaps,
        DISPUTE_IDS as _bo_disputes,
        SCOPE as _bo_scope,
        build_phase7_boostability_report as _bo_build,
    )
    _bo_report = _bo_build()
    assert _bo_report.scope == _bo_scope
    assert _bo_report.activation_authorised is False
    assert _bo_report.automatic_eligibility_authorised is False
    assert _bo_report.player_evidence_verified is False
    assert len(_bo_report.records) == 74
    assert sum(r.scope == "EXISTING_LIVE_REVIEW_ONLY" for r in _bo_report.records) == 13
    assert sum(r.scope == "STAGED_REVIEW_ONLY" for r in _bo_report.records) == 61
    assert {r.quest_id for r in _bo_report.records
            if r.live_boostability_metadata_missing} == _bo_live_gaps
    assert {r.quest_id for r in _bo_report.records
            if r.source_conflicts} == _bo_disputes
    assert sum(len(r.source_conflicts) for r in _bo_report.records) == 4
    assert {r.quest_id for r in _bo_report.records
            if r.start_flag_discrepancies} == {"miniquest_hopespears_will"}
    assert all(r.status == "NOT_AUTHORISED_FOR_PLAYER_ELIGIBILITY"
               and r.activation_authorised is False
               and r.automatic_eligibility_authorised is False
               and r.player_evidence_verified is False
               and all(row.source_boostable in ("yes", "no", "unknown")
                       and row.source_required_to_start in ("yes", "no", "unknown")
                       and row.exact_source_text and row.source_line > 0
                       and row.player_observation == "NOT_OBSERVED_OR_VERIFIED"
                       and row.activation_authorised is False
                       and row.automatic_eligibility_authorised is False
                       for row in r.source_rows)
               and all(f.frozen_status == "UNRESOLVED" and
                       f.exact_frozen_detail and
                       f.independently_resolved_for_eligibility is False
                       for f in r.source_conflicts + r.start_flag_discrepancies)
               for r in _bo_report.records)
    _bo_dark = _bo_report.for_quest("darkness_of_hallowvale")
    assert _bo_dark.live_boostability_metadata_missing is True
    assert len(_bo_dark.conditional_stage_checks) == 2
    assert {(s.skill, s.start_level, s.start_boostability,
             s.later_level, s.later_boostability)
            for s in _bo_dark.conditional_stage_checks} == {
                ("agility", 26, "boostable", 25, "unboostable"),
                ("thieving", 22, "boostable", 22, "unboostable"),
            }
    assert all(s.both_checkpoints_required_to_be_modelled is True
               and s.player_evidence_verified is False
               and s.activation_authorised is False
               and "unboostable" in s.exact_footnote_source
               for s in _bo_dark.conditional_stage_checks)
    assert all(r.conditional_stage_checks == () for r in _bo_report.records
               if r.quest_id != "darkness_of_hallowvale")
    assert _bo_report.for_quest("a_porcine_of_interest").source_rows == ()
    assert _bo_report.for_quest("recipe_for_disaster_another_cooks_quest").source_rows[0].source_boostable == "no"
    assert _bo_report.for_quest("in_aid_of_the_myreque").live_boostability_metadata_missing
    assert _bo_report.for_quest("miniquest_hopespears_will").source_rows[0].source_required_to_start == "unknown"
    with pytest.raises(KeyError):
        _bo_report.for_quest("not_a_reviewed_quest")
    with pytest.raises(_bo_frozen):
        _bo_dark.conditional_stage_checks[0].activation_authorised = True
    with pytest.raises(_bo_frozen):
        _bo_dark.source_rows[0].source_boostable = "yes"
    _bo_original_read = _bo_Path.read_bytes
    for _bo_filename in _bo_pins:
        def _bo_tampered(self):
            if self.resolve() == _bo_Path(_bo_filename).resolve():
                return b"TAMPERED FROZEN BOOSTABILITY EVIDENCE"
            return _bo_original_read(self)
        with _bo_mock.patch.object(_bo_Path, "read_bytes", _bo_tampered):
            with pytest.raises(ValueError, match="Protected predecessor fingerprint changed"):
                _bo_build()
    # Phase 7 combined source evidence matrix: report-only, never player eligibility.
    from scripts.osrs_phase7_readiness_matrix import (
        build_phase7_review_readiness_matrix as _rm_build,
        SOURCE_PINS as _rm_source_pins,
    )
    from pathlib import Path as _rm_Path
    from unittest import mock as _rm_mock
    _rm_matrix = _rm_build()
    _rm_counts = _rm_matrix.counts()
    assert _rm_counts == {
        "reviews": 74,
        "live_review_only": 13,
        "preview_only": 61,
        "live_metadata_gaps": 5,
        "source_boostability_conflict_quests": 4,
        "source_prayer_start_flag_discrepancy_quests": 1,
        "multi_stage_quests": 1,
        "unknown_boostability_quests": 6,
        "unknown_skill_start_quests": 17,
        "unknown_prerequisite_start_quests": 33,
        "quest_points_unverified": 6,
        "optional_route_quests": 5,
        "access_or_scope_note_quests": 56,
        "parser_omission_quests": 5,
        "started_inherited_finding_quests": 7,
        "preview_dependency_quests": 27,
        "records_authorised_for_new_eligibility": 0,
    }
    assert _rm_matrix.activation_authorised is False
    assert _rm_matrix.automatic_eligibility_authorised is False
    assert _rm_matrix.player_evidence_verified is False
    assert all(not r.activation_authorised and not r.automatic_eligibility_authorised
               and not r.player_evidence_verified for r in _rm_matrix.records)
    assert _rm_matrix.for_quest("a_kingdom_divided").status == (
        "PREVIEW_ONLY_NOT_AUTHORISED")
    assert _rm_matrix.for_quest("a_kingdom_divided").original_blocker_codes == (
        "PREVIEW_ONLY_NOT_AUTHORISED",)
    assert _rm_matrix.for_quest("wanted").required_quest_points_unverified == 32
    assert "miniquest_enter_the_abyss" in _rm_matrix.for_quest(
        "wanted").unknown_prerequisite_start_flags
    assert _rm_matrix.for_quest("darkness_of_hallowvale").location == "EXISTING_LIVE"
    assert _rm_matrix.for_quest("darkness_of_hallowvale").multi_stage_skill_pairs == (
        "agility", "thieving")
    assert _rm_matrix.for_quest("while_guthix_sleeps").required_quest_points_unverified == 180
    assert "firemaking" in _rm_matrix.for_quest("while_guthix_sleeps").unknown_boostability_skills
    assert _rm_matrix.for_quest("miniquest_the_generals_shadow").parser_omission_codes == (
        "CURSE_OF_THE_EMPTY_LORD_LINK_NOT_PARSED", "FIGHT_ARENA_LINK_NOT_PARSED")
    assert "PARENT_PAGE_BOOSTABILITY_CONFLICT" in _rm_matrix.for_quest(
        "recipe_for_disaster_another_cooks_quest").source_dispute_codes
    assert _rm_matrix.for_quest("a_porcine_of_interest").status == (
        "PREVIEW_ONLY_NOT_AUTHORISED")
    with pytest.raises(KeyError):
        _rm_matrix.for_quest("not_a_reviewed_quest")
    _rm_original_read_bytes = _rm_Path.read_bytes
    _rm_tamper = (
        _rm_Path(__file__).resolve().parents[1] /
        "scripts/osrs_phase7_boostability_evidence.py"
    )
    def _rm_tampered_read_bytes(_self):
        if _self.resolve() == _rm_tamper.resolve():
            return b"TAMPERED REPORTING MODULE"
        return _rm_original_read_bytes(_self)
    with _rm_mock.patch.object(_rm_Path, "read_bytes", _rm_tampered_read_bytes):
        with pytest.raises(ValueError, match="Upstream SHA-256 mismatch"):
            _rm_build()
    # Phase 8: pure three-valued hypothetical condition model, never eligibility.
    from scripts.osrs_phase8_condition_simulator import (
        all_states as _p8_all, any_states as _p8_any,
        MET as _p8_met, UNMET as _p8_unmet, UNKNOWN as _p8_unknown,
        compare_synthetic_points as _p8_cmp,
        build_hypothetical_condition_model as _p8_build,
        MATRIX_PATH as _p8_matrix_path,
    )
    from pathlib import Path as _p8_Path
    from unittest import mock as _p8_mock
    assert _p8_all((_p8_met, _p8_unknown)) == _p8_unknown
    assert _p8_all((_p8_unmet, _p8_unknown)) == _p8_unmet
    assert _p8_all((_p8_met, _p8_met)) == _p8_met
    assert _p8_any((_p8_unmet, _p8_unknown)) == _p8_unknown
    assert _p8_any((_p8_met, _p8_unknown)) == _p8_met
    assert _p8_any((_p8_unmet, _p8_unmet)) == _p8_unmet
    for bad in ((), (_p8_met, 'UNTRUSTED'), ('TRUE',)):
        with pytest.raises(ValueError, match='recognised state'):
            _p8_all(bad)
        with pytest.raises(ValueError, match='recognised state'):
            _p8_any(bad)
    _p8_all_reviewed = _p8_build()
    assert len(_p8_all_reviewed.plans) == 74
    assert not _p8_all_reviewed.player_evidence_verified
    assert not _p8_all_reviewed.automatic_eligibility_authorised
    assert not _p8_all_reviewed.activation_authorised
    assert all(p.all_conditions_state == _p8_unknown for p in _p8_all_reviewed.plans)
    assert all(p.trace('INDEPENDENT_NEW_ELIGIBILITY_AUTHORISATION').state == _p8_unknown
               for p in _p8_all_reviewed.plans)
    _p8_qp_thresholds = {
        'enlightened_journey': 20,
        'wanted': 32,
        'swan_song': 100,
        'recipe_for_disaster_freeing_sir_amik_varze': 107,
        'recipe_for_disaster_defeating_the_culinaromancer': 175,
        'while_guthix_sleeps': 180,
    }
    for _p8_qid, _p8_threshold in _p8_qp_thresholds.items():
        _p8_plan = _p8_all_reviewed.for_quest(_p8_qid)
        assert _p8_plan.required_points == _p8_threshold
        assert _p8_plan.trace('QUEST_POINTS_SYNTHETIC_COMPARISON').state == _p8_unknown
        for _p8_value, _p8_expected in (
            (None, _p8_unknown),
            (_p8_threshold - 1, _p8_unmet),
            (_p8_threshold, _p8_met),
            (_p8_threshold + 1, _p8_met),
        ):
            assert _p8_cmp(_p8_threshold, _p8_value) == _p8_expected
    for _p8_value, _p8_expected, _p8_total in (
        (31, _p8_unmet, _p8_unmet),
        (32, _p8_met, _p8_unknown),
        (33, _p8_met, _p8_unknown),
    ):
        assert _p8_cmp(32, _p8_value) == _p8_expected
        assert _p8_all((_p8_expected, _p8_unknown)) == _p8_total
    _p8_dark = _p8_all_reviewed.for_quest('darkness_of_hallowvale')
    assert _p8_dark.catalogue_scope == 'EXISTING_LIVE'
    assert _p8_dark.trace('MULTI_STAGE_SKILL_CHECKPOINTS').state == _p8_unknown
    assert _p8_dark.trace('SOURCE_DISPUTE').state == _p8_unknown
    assert _p8_dark.trace('LIVE_BOOSTABILITY_METADATA_GAP').state == _p8_unknown
    for _p8_bad in (True, False, -1, 1.5, '50', 1000001):
        with pytest.raises(ValueError, match='bounded non-negative integer'):
            _p8_build(quest_id='wanted', synthetic_points=_p8_bad)
    with pytest.raises(ValueError, match='explicit quest ID'):
        _p8_build(synthetic_points=40)
    with pytest.raises(ValueError, match='no recorded Quest Points'):
        _p8_build(quest_id='darkness_of_hallowvale', synthetic_points=30)
    with pytest.raises(KeyError, match='Quest outside reviewed model'):
        _p8_build().for_quest('not_reviewed')
    _p8_original_read = _p8_Path.read_bytes
    def _p8_tampered(self):
        if self.resolve() == _p8_matrix_path.resolve():
            return b'SOURCE TAMPERING ATTEMPT'
        return _p8_original_read(self)
    with _p8_mock.patch.object(_p8_Path, 'read_bytes', _p8_tampered):
        with pytest.raises(ValueError, match='Readiness matrix fingerprint changed'):
            _p8_build(quest_id='wanted', synthetic_points=32)
    # Phase 8: fully hypothetical optional routes and separate stage checkpoints.
    from scripts.osrs_phase8_route_stage_simulator import (
        MET as _p8r_met, UNMET as _p8r_unmet, UNKNOWN as _p8r_unknown,
        ROUTE_IDS as _p8r_ids, NOT_AUTHORISED as _p8r_not_auth,
        compare_synthetic_level as _p8r_compare,
        synthetic_choice_state as _p8r_choice,
        verify_evidence as _p8r_verify,
        simulate_route as _p8r_route,
        simulate_darkness_stages as _p8r_darkness,
        PREDECESSOR_SHA256 as _p8r_pins, ROOT as _p8r_root,
    )
    from pathlib import Path as _p8r_Path
    from unittest import mock as _p8r_mock
    assert len(_p8r_ids) == 5
    _p8r_routes, _p8r_stages = _p8r_verify()
    assert set(_p8r_routes) == _p8r_ids
    assert tuple(s.skill for s in _p8r_stages) == ('agility','thieving')
    assert tuple((s.start_level, s.later_level) for s in _p8r_stages) == ((26,25),(22,22))
    for _p8r_required in (20, 22, 25, 26, 31, 45, 50):
        assert _p8r_compare(_p8r_required, None) == _p8r_unknown
        assert _p8r_compare(_p8r_required, _p8r_required-1) == _p8r_unmet
        assert _p8r_compare(_p8r_required, _p8r_required) == _p8r_met
        assert _p8r_compare(_p8r_required, _p8r_required+1) == _p8r_met
    assert _p8r_choice(None) == _p8r_unknown
    assert _p8r_choice(True) == _p8r_met
    assert _p8r_choice(False) == _p8r_unmet
    for _p8r_bad in (-1, 1.5, True, False, '50', 1_000_001):
        with pytest.raises(ValueError, match='bounded non-negative integer'):
            _p8r_compare(50, _p8r_bad)
    for _p8r_bad in ('yes', 1, 0, {}, []):
        with pytest.raises(ValueError, match='true/false/unknown'):
            _p8r_choice(_p8r_bad)
    with pytest.raises(ValueError, match='positive source skill'):
        _p8r_compare(0, 50)
    with pytest.raises(ValueError, match='optional route quest'):
        _p8r_route('wanted', synthetic_effective_level=50)
    _p8r_route_case = _p8r_route('rum_deal', synthetic_effective_level=49,
                                 synthetic_other_route=True)
    assert _p8r_route_case.source_skill == 'fishing'
    assert _p8r_route_case.listed_skill_level == 50
    assert _p8r_route_case.synthetic_level_state == _p8r_unmet
    assert _p8r_route_case.synthetic_other_route_state == _p8r_met
    assert _p8r_route_case.synthetic_any_state == _p8r_met
    assert _p8r_route_case.overall_state == _p8r_unknown
    assert _p8r_route_case.status == _p8r_not_auth
    assert not _p8r_route_case.player_evidence_verified
    assert not _p8r_route_case.activation_authorised
    assert not _p8r_route_case.automatic_eligibility_authorised
    _p8r_under = _p8r_route('rum_deal',synthetic_effective_level=49,
                            synthetic_other_route=False)
    assert _p8r_under.synthetic_any_state == _p8r_unmet
    assert _p8r_under.overall_state == _p8r_unmet
    _p8r_dark_pass = _p8r_darkness(synthetic_start_agility=26,
                                    synthetic_later_base_agility=25,
                                    synthetic_start_thieving=22,
                                    synthetic_later_base_thieving=22)
    assert _p8r_dark_pass.synthetic_four_checkpoints_state == _p8r_met
    assert _p8r_dark_pass.overall_state == _p8r_unknown
    assert _p8r_dark_pass.source_boostability_dispute_unresolved
    assert _p8r_dark_pass.status == _p8r_not_auth
    assert not _p8r_dark_pass.activation_authorised
    assert not _p8r_dark_pass.automatic_eligibility_authorised
    assert not _p8r_dark_pass.player_evidence_verified
    assert [(x.start_boostability,x.later_boostability)
            for x in _p8r_dark_pass.checkpoints] == [
            ('boostable','unboostable'),('boostable','unboostable')]
    _p8r_dark_later_fail = _p8r_darkness(synthetic_start_agility=26,
                                          synthetic_later_base_agility=24,
                                          synthetic_start_thieving=22,
                                          synthetic_later_base_thieving=22)
    assert _p8r_dark_later_fail.checkpoints[0].synthetic_start_state == _p8r_met
    assert _p8r_dark_later_fail.checkpoints[0].synthetic_later_state == _p8r_unmet
    assert _p8r_dark_later_fail.overall_state == _p8r_unmet
    _p8r_dark_unknown = _p8r_darkness()
    assert _p8r_dark_unknown.overall_state == _p8r_unknown
    _p8r_source = _p8r_root / 'scripts/osrs_phase7_conditional_routes_evidence.py'
    assert _p8r_pins['scripts/osrs_phase7_conditional_routes_evidence.py']
    _p8r_read = _p8r_Path.read_bytes
    def _p8r_tampered(self):
        if self.resolve() == _p8r_source.resolve():
            return b'SOURCE TAMPERING ATTEMPT'
        return _p8r_read(self)
    with _p8r_mock.patch.object(_p8r_Path, 'read_bytes', _p8r_tampered):
        with pytest.raises(ValueError, match='protected source fingerprint changed'):
            _p8r_verify()
    # Phase 8: source-pinned hypothetical partial quest milestones and parser omissions.
    from scripts.osrs_phase8_progress_simulator import (
        EXPECTED_TYPED as _p8_typed,
        UNKNOWN as _p8_unknown,
        MET as _p8_met,
        UNMET as _p8_unmet,
        _parse_flags as _p8_parse_flags,
        compare_hypothetical_milestone as _p8_compare_milestone,
        simulate_progression as _p8_simulate_progression,
        verify_source as _p8_verify_progress_sources,
    )
    assert _p8_compare_milestone(None) == _p8_unknown
    assert _p8_compare_milestone(True) == _p8_met
    assert _p8_compare_milestone(False) == _p8_unmet
    for _bad in (0, 1, '', 'yes', [], {}):
        with pytest.raises(ValueError):
            _p8_compare_milestone(_bad)
    _typed_rows, _, _source_rows, _inventory = _p8_verify_progress_sources()
    assert set(_typed_rows) == set(_p8_typed)
    assert _inventory.original_live_count == 151
    assert _inventory.original_preview_count == 61
    assert len(_inventory.quest_ids) == 61
    assert len(_inventory.explicitly_typed_milestones) == 3
    assert _inventory.historical_progression_quest_count == 7
    assert _inventory.historical_progression_finding_count == 7
    assert _inventory.parser_omission_quest_count == 5
    assert _inventory.parser_omission_finding_count == 6
    assert not _inventory.player_evidence_verified
    assert not _inventory.activation_authorised
    assert not _inventory.automatic_eligibility_authorised
    assert not _inventory.prerequisite_graph_modified
    _started = _p8_simulate_progression(
        'miniquest_curse_of_the_empty_lord', synthetic_milestones={
            'desert_treasure_i': True, 'the_restless_ghost': True,
        })
    assert len(_started.typed_milestones) == 2
    assert _started.synthetic_milestones_state == _p8_met
    assert _started.overall_state == _p8_unknown
    assert len(_started.historical_progression_findings) == 1
    assert not _started.missing_parser_links
    assert all(not item.is_completed_quest_prerequisite for item in _started.typed_milestones)
    assert all(item.partial_quest_id not in _started.parsed_direct_prerequisites
               for item in _started.typed_milestones)
    assert not _started.player_evidence_verified
    assert not _started.activation_authorised
    assert not _started.automatic_eligibility_authorised
    assert not _started.inferred_missing_links
    _partial = _p8_simulate_progression(
        'rag_and_bone_man_ii', synthetic_milestones={
            'creature_of_fenkenstrain': False,
        })
    assert _partial.synthetic_milestones_state == _p8_unmet
    assert _partial.overall_state == _p8_unmet
    assert len(_partial.historical_progression_findings) == 1
    assert not _partial.activation_authorised
    assert not _partial.automatic_eligibility_authorised
    assert not _partial.inferred_missing_links
    assert _p8_parse_flags(['desert_treasure_i=true', 'the_restless_ghost=unknown']) == {
        'desert_treasure_i': True, 'the_restless_ghost': None,
    }
    for _bad in ('yes', 'fake=wat', 'x=1', '=true'):
        with pytest.raises(ValueError):
            _p8_parse_flags([_bad])
    with pytest.raises(ValueError):
        _p8_parse_flags(['x=true', 'x=false'])
    for _qid, _flags in (
        ('miniquest_curse_of_the_empty_lord', {'not_a_milestone': True}),
        ('rag_and_bone_man_ii', {'creature_of_fenkenstrain': 1}),
        ('miniquest_the_generals_shadow', {'desert_treasure_i': True}),
        ('darkness_of_hallowvale', {}),
    ):
        with pytest.raises(ValueError):
            _p8_simulate_progression(_qid, synthetic_milestones=_flags)
    assert {r.quest_id for r in _source_rows.values() if r.parser_omissions} == {
        'desert_treasure_ii_the_fallen_empire', 'miniquest_his_faithful_servants',
        'miniquest_lair_of_tarn_razorlor', 'miniquest_the_generals_shadow',
        'secrets_of_the_north',
    }
    assert sum(len(r.parser_omissions) for r in _source_rows.values()) == 6
    # Phase 8: source-pinned hypothetical parsed prerequisite references; never player evidence.
    from scripts.osrs_phase8_prerequisite_simulator import (
        PINS as _p8pr_pins,
        UNKNOWN as _p8pr_unknown,
        MET as _p8pr_met,
        UNMET as _p8pr_unmet,
        _parse_args as _p8pr_parse,
        synthetic_reference_state as _p8pr_comparison,
        simulate_parsed_prerequisites as _p8pr_simulate,
        verify_source as _p8pr_verify,
    )
    assert _p8pr_comparison(True) == _p8pr_met
    assert _p8pr_comparison(False) == _p8pr_unmet
    assert _p8pr_comparison(None) == _p8pr_unknown
    for _p8pr_bad in (1, 0, '', 'yes', [], {}):
        with pytest.raises(ValueError):
            _p8pr_comparison(_p8pr_bad)
    assert _p8pr_parse(['fight_arena=true', 'hazeel_cult=unknown']) == {
        'fight_arena': True, 'hazeel_cult': None,
    }
    for _p8pr_bad_arg in ('foo', '=true', 'foo=TRUE', 'foo=1'):
        with pytest.raises(ValueError):
            _p8pr_parse([_p8pr_bad_arg])
    with pytest.raises(ValueError):
        _p8pr_parse(['foo=true', 'foo=false'])
    _p8pr_sources, _p8pr_starts, _p8pr_summary = _p8pr_verify()
    assert (_p8pr_summary.reviewed_preview_quest_count,
            _p8pr_summary.quests_with_preview_only_direct_prerequisites,
            _p8pr_summary.original_staged_to_staged_direct_edges,
            _p8pr_summary.quests_with_parser_omissions,
            _p8pr_summary.original_parser_omission_count,
            _p8pr_summary.unknown_prerequisite_flag_quest_count) == (61, 27, 44, 5, 6, 33)
    assert not _p8pr_summary.player_evidence_verified
    assert not _p8pr_summary.original_prerequisite_graph_modified
    assert not _p8pr_summary.activation_authorised
    assert not _p8pr_summary.automatic_eligibility_authorised
    _p8pr_wanted_ids = tuple(_p8pr_sources['wanted'].parsed_direct_prerequisites)
    assert set(_p8pr_wanted_ids) == {
        'recruitment_drive', 'the_lost_tribe', 'priest_in_peril',
        'miniquest_enter_the_abyss',
    }
    _p8pr_wanted = _p8pr_simulate(
        'wanted', synthetic_references={_key: True for _key in _p8pr_wanted_ids})
    assert _p8pr_wanted.synthetic_parsed_reference_state == _p8pr_met
    assert _p8pr_wanted.overall_state == _p8pr_unknown
    assert tuple(row.prerequisite_quest_id for row in _p8pr_wanted.parsed_references) == _p8pr_wanted_ids
    assert all(row.original_source_start_token == 'UNKNOWN'
               for row in _p8pr_wanted.parsed_references)
    assert sum(row.is_preview_only_prerequisite for row in _p8pr_wanted.parsed_references) == 1
    assert all(not row.player_evidence_verified for row in _p8pr_wanted.parsed_references)
    assert not _p8pr_wanted.activation_authorised
    assert not _p8pr_wanted.automatic_eligibility_authorised
    _p8pr_shadow = _p8pr_simulate('miniquest_the_generals_shadow')
    assert not _p8pr_shadow.parsed_references
    assert _p8pr_shadow.synthetic_parsed_reference_state == _p8pr_unknown
    assert _p8pr_shadow.overall_state == _p8pr_unknown
    assert {x.finding_code for x in _p8pr_shadow.unparsed_source_links} == {
        'CURSE_OF_THE_EMPTY_LORD_LINK_NOT_PARSED', 'FIGHT_ARENA_LINK_NOT_PARSED',
    }
    assert all(not x.graph_edge_inserted and not x.target_quest_id_inferred
               for x in _p8pr_shadow.unparsed_source_links)
    assert not _p8pr_shadow.original_prerequisite_graph_modified
    for _p8pr_bad_quest, _p8pr_bad_refs in (
        ('miniquest_the_generals_shadow', {'fight_arena': True}),
        ('wanted', {'not_a_recorded_prerequisite': True}),
        ('wanted', {'recruitment_drive': 1}),
        ('darkness_of_hallowvale', {}),
    ):
        with pytest.raises(ValueError):
            _p8pr_simulate(_p8pr_bad_quest, synthetic_references=_p8pr_bad_refs)
    from pathlib import Path as _p8pr_Path
    from unittest import mock as _p8pr_mock
    _p8pr_source_file = _p8pr_Path(__file__).resolve().parents[1] / 'scripts/osrs_phase8_progress_simulator.py'
    assert _p8pr_pins['scripts/osrs_phase8_progress_simulator.py']
    _p8pr_read_bytes = _p8pr_Path.read_bytes
    def _p8pr_forged_bytes(self):
        if self.resolve() == _p8pr_source_file.resolve():
            return b'FORGED PREREQUISITE EVIDENCE'
        return _p8pr_read_bytes(self)
    with _p8pr_mock.patch.object(_p8pr_Path, 'read_bytes', _p8pr_forged_bytes):
        with pytest.raises(ValueError, match='Protected evidence fingerprint changed'):
            _p8pr_verify()
    # Phase 8 Step 280.534: hypothetical direct skills preserve source uncertainty.
    from scripts.osrs_phase8_skill_simulator import (
        PINS as _p8sk_pins,
        BOOST_UNKNOWN as _p8sk_unknown_label,
        OPTIONAL as _p8sk_optional,
        MULTI_STAGE as _p8sk_multistage,
        compare_skill_synthetically as _p8sk_compare,
        parse_levels as _p8sk_parse,
        simulate_direct_skills as _p8sk_simulate,
        verify_source as _p8sk_verify,
    )
    assert _p8sk_compare(50, 'no', base=49, effective=99) == 'UNMET_IN_SYNTHETIC_TEST_ONLY'
    assert _p8sk_compare(50, 'no', base=50, effective=99) == 'MET_IN_SYNTHETIC_TEST_ONLY'
    assert _p8sk_compare(50, 'yes', base=45, effective=50) == 'MET_IN_SYNTHETIC_TEST_ONLY'
    assert _p8sk_compare(50, 'yes', base=45) == 'UNKNOWN_NOT_VERIFIED'
    assert _p8sk_compare(50, 'yes', base=50) == 'MET_IN_SYNTHETIC_TEST_ONLY'
    assert _p8sk_compare(50, 'unknown', base=99, effective=99) == 'UNKNOWN_NOT_VERIFIED'
    assert _p8sk_parse(['mining=50', 'crafting=0']) == {'mining': 50, 'crafting': 0}
    for _p8sk_bad in ('mining=', '=10', 'mining=yes', 'mining=1.0', 'mining=-1'):
        with pytest.raises(ValueError):
            _p8sk_parse([_p8sk_bad])
    with pytest.raises(ValueError):
        _p8sk_parse(['mining=4', 'mining=5'])
    for _p8sk_bad in (True, -1, 1.2, 1_000_001):
        with pytest.raises(ValueError):
            _p8sk_compare(50, 'no', base=_p8sk_bad)
    with pytest.raises(ValueError):
        _p8sk_compare(50, 'maybe', base=50)
    _p8sk_byid, _p8sk_alternatives, _p8sk_inventory = _p8sk_verify()
    assert (_p8sk_inventory.reviewed_quests, _p8sk_inventory.reviewed_live_quests,
            _p8sk_inventory.preview_only_quests, _p8sk_inventory.optional_skill_quests,
            _p8sk_inventory.source_boostability_dispute_quests,
            _p8sk_inventory.source_unknown_boostability_quests,
            _p8sk_inventory.live_metadata_gap_quests,
            _p8sk_inventory.source_multi_stage_quests) == (74, 13, 61, 5, 4, 6, 5, 1)
    assert len(_p8sk_alternatives) == 5 and len(_p8sk_byid) == 74
    assert not _p8sk_inventory.player_evidence_verified
    assert not _p8sk_inventory.activation_authorised
    assert not _p8sk_inventory.automatic_eligibility_authorised
    _p8sk_unknown = _p8sk_simulate('a_ruff_situation', synthetic_base_levels={'crafting': 99})
    assert _p8sk_unknown.rows[0].original_boostability == 'unknown'
    assert _p8sk_unknown.rows[0].timing_state == 'UNKNOWN_NOT_VERIFIED'
    assert _p8sk_unknown.rows[0].synthetic_numeric_state == 'UNKNOWN_NOT_VERIFIED'
    assert _p8sk_unknown.overall_state == 'UNKNOWN_NOT_VERIFIED'
    _p8sk_rum = _p8sk_simulate('rum_deal', synthetic_base_levels={'fishing': 0})
    assert {x.skill for x in _p8sk_rum.rows if x.treatment == _p8sk_optional} == {'fishing'}
    assert _p8sk_rum.overall_state == 'UNKNOWN_NOT_VERIFIED'
    _p8sk_dark = _p8sk_simulate('darkness_of_hallowvale',
        synthetic_base_levels={'agility': 99, 'thieving': 99})
    assert {x.skill for x in _p8sk_dark.rows if x.treatment == _p8sk_multistage} == {'agility', 'thieving'}
    assert _p8sk_dark.required_separate_stage_skills == ('agility', 'thieving')
    assert 'CROSS_PAGE_BOOSTABILITY_DISCREPANCY' in _p8sk_dark.original_source_disputes
    assert _p8sk_dark.overall_state == 'UNKNOWN_NOT_VERIFIED'
    assert not _p8sk_dark.activation_authorised
    assert not _p8sk_dark.automatic_eligibility_authorised
    with pytest.raises(ValueError, match='cannot be supplied'):
        _p8sk_simulate('wanted', synthetic_base_levels={'sailing': 99})
    assert _p8sk_pins['scripts/osrs_phase8_prerequisite_simulator.py']
    from pathlib import Path as _p8sk_Path
    from unittest import mock as _p8sk_mock
    _p8sk_tamper_path = _p8sk_Path(__file__).resolve().parents[1] / 'scripts/osrs_phase7_boostability_evidence.py'
    _p8sk_original_read = _p8sk_Path.read_bytes
    def _p8sk_forged(self):
        if self.resolve() == _p8sk_tamper_path.resolve():
            return b'FORGED SKILL BOOSTABILITY SOURCE'
        return _p8sk_original_read(self)
    with _p8sk_mock.patch.object(_p8sk_Path, 'read_bytes', _p8sk_forged):
        with pytest.raises(ValueError, match='Protected evidence fingerprint changed'):
            _p8sk_verify()
    # Phase 8 Step 280.535: source-pinned composite models never grant eligibility.
    from scripts.osrs_phase8_composite_simulator import (
        PINS as _p8co_pins,
        AUTHORITY_CODE as _p8co_gate,
        MET as _p8co_met,
        UNMET as _p8co_unmet,
        UNKNOWN as _p8co_unknown,
        build_composite_plan as _p8co_build,
        compose_states as _p8co_compose,
    )
    assert _p8co_compose((_p8co_met,)) == _p8co_unknown
    assert _p8co_compose((_p8co_unmet, _p8co_met)) == _p8co_unmet
    assert _p8co_compose((_p8co_unknown, _p8co_met)) == _p8co_unknown
    assert _p8co_compose(()) == _p8co_unknown
    with pytest.raises(ValueError):
        _p8co_compose(('MET',))
    with pytest.raises(ValueError):
        _p8co_compose([_p8co_met])
    _p8co_wanted = _p8co_build(
        'wanted', hypothetical_quest_points=32,
        hypothetical_prerequisite_markers={
            'recruitment_drive': True, 'the_lost_tribe': True,
            'priest_in_peril': True, 'miniquest_enter_the_abyss': True,
        },
    )
    assert _p8co_wanted.quest_id == 'wanted'
    assert _p8co_wanted.original_scope == 'PREVIEW_ONLY'
    assert _p8co_wanted.state('QUEST_POINTS') == _p8co_met
    assert _p8co_wanted.state('PARSED_PREREQUISITE_MARKERS') == _p8co_met
    assert _p8co_wanted.state(_p8co_gate) == _p8co_unknown
    assert _p8co_wanted.synthetic_measurable_components_state == _p8co_met
    assert _p8co_wanted.overall_state == _p8co_unknown
    assert _p8co_wanted.required_quest_points == 32
    assert _p8co_wanted.supplied_quest_points_synthetic == 32
    assert set(_p8co_wanted.parsed_reference_ids) == {
        'recruitment_drive', 'the_lost_tribe',
        'priest_in_peril', 'miniquest_enter_the_abyss',
    }
    assert not _p8co_wanted.player_evidence_verified
    assert not _p8co_wanted.activation_authorised
    assert not _p8co_wanted.automatic_eligibility_authorised
    assert not _p8co_wanted.live_catalogue_modified
    assert not _p8co_wanted.prerequisite_graph_modified
    with pytest.raises(ValueError, match='Quest Points'):
        _p8co_build('wanted', hypothetical_quest_points=True)
    with pytest.raises(ValueError, match='only to Darkness'):
        _p8co_build('wanted', hypothetical_stage_levels={'start_agility': 26})
    with pytest.raises(ValueError, match='No supported optional'):
        _p8co_build('wanted', hypothetical_route_bypass=True)
    with pytest.raises(ValueError, match='Route bypass'):
        _p8co_build('rum_deal', hypothetical_route_bypass=1)
    assert _p8co_pins['scripts/osrs_phase8_skill_simulator.py']
    from pathlib import Path as _p8co_Path
    from unittest import mock as _p8co_mock
    _p8co_source = _p8co_Path(__file__).resolve().parents[1] / 'scripts/osrs_phase8_skill_simulator.py'
    _p8co_original_read = _p8co_Path.read_bytes
    def _p8co_forged_read(self):
        if self.resolve() == _p8co_source.resolve():
            return b'FORGED_COMPOSITE_SOURCE'
        return _p8co_original_read(self)
    with _p8co_mock.patch.object(_p8co_Path, 'read_bytes', _p8co_forged_read):
        with pytest.raises(ValueError, match='Protected upstream source changed'):
            _p8co_build('wanted')
    # Phase 8 Step 280.537: opt-in fast path must preserve exact original output.
    from scripts.osrs_phase8_fast_context_280537 import (
        build_fast_source_verified_plan as _p8fast,
    )
    from dataclasses import asdict as _p8fast_asdict
    _p8fast_plan = _p8fast('wanted', hypothetical_quest_points=32,
        hypothetical_prerequisite_markers={
            'recruitment_drive': True, 'the_lost_tribe': True,
            'priest_in_peril': True, 'miniquest_enter_the_abyss': True,
        })
    assert _p8fast_asdict(_p8fast_plan) == _p8fast_asdict(_p8co_wanted)
    assert _p8fast_plan.overall_state == _p8co_unknown
    assert not _p8fast_plan.player_evidence_verified
    assert not _p8fast_plan.activation_authorised
    assert not _p8fast_plan.automatic_eligibility_authorised
    with pytest.raises(ValueError, match='Quest Points'):
        _p8fast('wanted', hypothetical_quest_points=True)
    from unittest import mock as _p8fast_mock
    _p8fast_source = _p8co_Path(__file__).resolve().parents[1] / 'scripts/osrs_phase8_composite_simulator.py'
    _p8fast_original_read = _p8co_Path.read_bytes
    def _p8fast_tampered(self):
        if self.resolve() == _p8fast_source.resolve():
            return b'TAMPERED_COMPOSITE_SOURCE'
        return _p8fast_original_read(self)
    with _p8fast_mock.patch.object(_p8co_Path, 'read_bytes', _p8fast_tampered):
        with pytest.raises(ValueError, match='Protected upstream source changed'):
            _p8fast('wanted')
    # Phase 8 Step 280.539: source-pinned direct-skill optimisation is simulation only.
    from scripts.osrs_phase8_skill_fast_context_280539 import (
        build_fast_skill_source_verified_plan as _p8fast_skill,
    )
    _p8fs_args = {'hypothetical_base_levels': {'magic': 45, 'defence': 65}}
    _p8fs_original = _p8co_build('kings_ransom', **_p8fs_args)
    _p8fs_optimised = _p8fast_skill('kings_ransom', **_p8fs_args)
    assert _p8fast_asdict(_p8fs_optimised) == _p8fast_asdict(_p8fs_original)
    assert _p8fs_optimised.state('COMPULSORY_DIRECT_SKILLS') == 'MET_IN_SYNTHETIC_TEST_ONLY'
    assert _p8fs_optimised.overall_state == _p8co_unknown
    assert not _p8fs_optimised.player_evidence_verified
    assert not _p8fs_optimised.activation_authorised
    assert not _p8fs_optimised.automatic_eligibility_authorised
    _p8fs_unknown = _p8fast_skill('a_ruff_situation',
        hypothetical_base_levels={'crafting': 99})
    assert _p8fs_unknown.state('COMPULSORY_DIRECT_SKILLS') == 'UNKNOWN_NOT_VERIFIED'
    with pytest.raises(ValueError, match='Needs established full simulator'):
        _p8fast_skill('enakhras_lament', hypothetical_base_levels={'firemaking': 99})
    with pytest.raises(ValueError, match='Synthetic skill levels'):
        _p8fast_skill('kings_ransom', hypothetical_base_levels={'defence': True})
    with pytest.raises(ValueError, match='Source skill observations disagree'):
        _p8fast_skill('kings_ransom', hypothetical_base_levels={'farming': 99})
    _p8fs_proposal_file = _p8co_Path(__file__).resolve().parents[1] / 'data/osrs_requirement_proposals_v1.json'
    _p8fs_original_read = _p8co_Path.read_bytes
    def _p8fs_tampered(self):
        if self.resolve() == _p8fs_proposal_file.resolve():
            return b'TAMPERED_FROZEN_PROPOSAL'
        return _p8fs_original_read(self)
    with _p8fast_mock.patch.object(_p8co_Path, 'read_bytes', _p8fs_tampered):
        with pytest.raises(ValueError, match='Protected upstream source changed'):
            _p8fast_skill('kings_ransom')
    # Permanent review-only approval verification without adding tests.
    from scripts.validate_osrs_phase6_review_batches_05_06 import (
        validate as validate_phase6_batches_05_06,
    )
    assert validate_phase6_batches_05_06() is True
    from scripts.validate_osrs_phase6_review_batch07 import (
        validate as validate_phase6_batch07,
    )
    assert validate_phase6_batch07() is True
    from scripts.validate_osrs_phase6_review_batch08 import (
        validate as validate_phase6_batch08,
    )
    assert validate_phase6_batch08() is True
    from scripts.validate_osrs_phase6_review_batch09 import (
        validate as validate_phase6_batch09,
    )
    assert validate_phase6_batch09() is True
    from scripts.validate_osrs_phase6_review_batch10 import (
        validate as validate_phase6_batch10,
    )
    assert validate_phase6_batch10() is True
    from scripts.validate_osrs_phase6_review_batch11 import (
        validate as validate_phase6_batch11,
    )
    assert validate_phase6_batch11() is True
    from scripts.validate_osrs_phase6_review_batch12 import (
        validate as validate_phase6_batch12,
    )
    assert validate_phase6_batch12() is True


@pytest.mark.parametrize("quest_id", sorted(CORRECTED))
def test_corrected_direct_requirements(scenarios, quest_id):
    _, _, corrected = scenarios
    quest = lookup(corrected)[quest_id]
    skills, prerequisites, boostability = CORRECTED[quest_id]

    assert quest.direct_skill_requirements == skills
    assert quest.prerequisite_quest_ids == prerequisites
    assert quest.direct_skill_boostability == boostability


@pytest.mark.parametrize("quest_id", (
    "icthlarins_little_helper",
    "contact",
    "beneath_cursed_sands",
    "dragon_slayer_ii",
))
def test_gertrudes_cat_inherited(scenarios, quest_id):
    _, _, corrected = scenarios

    result = resolve(quest_id, corrected)
    assert "gertrudes_cat" in result.quest_ids


@pytest.mark.parametrize("quest_id", (
    "in_search_of_the_myreque",
    "in_aid_of_the_myreque",
    "darkness_of_hallowvale",
    "a_taste_of_hope",
    "sins_of_the_father",
    "a_night_at_the_theatre",
    "the_blood_moon_rises",
))
def test_myreque_agility_inherited_as_boostable(scenarios, quest_id):
    _, _, corrected = scenarios

    result = resolve(quest_id, corrected)

    assert result.effective_skill_requirements["agility"] >= 25
    assert (
        result.skill_boostability_thresholds["agility"]["yes"]
        >= 25
    )


@pytest.mark.parametrize("quest_id", (
    "troll_stronghold",
    "eadgars_ruse",
    "troll_romance",
    "dream_mentor",
    "dragon_slayer_ii",
))
def test_troll_stronghold_requirements_inherited(
    scenarios, quest_id
):
    _, _, corrected = scenarios

    result = resolve(quest_id, corrected)

    assert "death_plateau" in result.quest_ids
    assert result.effective_skill_requirements["agility"] >= 15
    assert (
        result.skill_boostability_thresholds["agility"]["yes"]
        >= 15
    )


def test_a_tail_of_two_cats_is_already_covered(scenarios):
    _, legacy, corrected = scenarios

    before = resolve("a_tail_of_two_cats", legacy)
    after = resolve("a_tail_of_two_cats", corrected)

    assert "gertrudes_cat" in before.quest_ids
    assert before == after


def test_exactly_fifteen_resolver_results_change(scenarios):
    _, legacy, corrected = scenarios

    changed = {
        quest.quest_id
        for quest in legacy
        if (
            resolve(quest.quest_id, legacy)
            != resolve(quest.quest_id, corrected)
        )
    }

    assert changed == EXPECTED_AFFECTED
    assert len(changed) == 15
