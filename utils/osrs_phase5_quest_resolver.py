"""Authorised Phase 5 quest resolver.

The historical curated catalogue remains unchanged.
This module exposes the independently authorised
151-quest catalogue for Phase 5 integration.

No database access, writes or activation-record changes
are performed by this module.
"""

from scripts.osrs_phase5_authorised_catalogue import (
    build_authorised_phase5_catalogue,
)
from utils.osrs_phase6_curated_corrections_batch02 import (
    build_phase6_batch02_corrected_catalogue,
)
from utils.board_generation import AccessConfidence
from utils.osrs_quest_requirements import (
    build_access_profile_from_quests,
    resolve_quest_skill_requirements,
)


def get_phase5_curated_quest_requirements():
    """Return the authorised 151-quest catalogue.

    The underlying builder verifies the independent
    authorisation and all protected source evidence.
    """
    return build_authorised_phase5_catalogue()


def resolve_phase5_curated_quest_skill_requirements(
    required_quest_ids,
):
    """Resolve recursive skill requirements using Phase 5."""
    return resolve_quest_skill_requirements(
        required_quest_ids=required_quest_ids,
        quest_requirements=(
            build_phase6_batch02_corrected_catalogue()
        ),
    )


def build_phase5_access_profile_from_quests(
    required_quest_ids,
    recommended_skill_requirements=None,
    additional_access_flags=None,
    access_confidence=AccessConfidence.MEDIUM,
):
    """Build an access profile using authorised Phase 5 data."""
    return build_access_profile_from_quests(
        required_quest_ids=required_quest_ids,
        quest_requirements=(
            build_phase6_batch02_corrected_catalogue()
        ),
        recommended_skill_requirements=(
            recommended_skill_requirements
        ),
        additional_access_flags=additional_access_flags,
        access_confidence=access_confidence,
    )


def main():
    from utils.osrs_quest_data import (
        get_curated_quest_requirements,
    )

    historical = tuple(
        get_curated_quest_requirements()
    )
    authorised = tuple(
        get_phase5_curated_quest_requirements()
    )

    assert len(historical) == 148
    assert len(authorised) == 151
    assert authorised[:148] == historical

    targets = {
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

    print("PHASE 5 - AUTHORISED QUEST RESOLVER")
    print("Historical catalogue:", len(historical))
    print("Authorised catalogue:", len(authorised))

    for quest_id, expected_skills in targets.items():
        resolved = (
            resolve_phase5_curated_quest_skill_requirements(
                (quest_id,)
            )
        )

        assert (
            resolved.effective_skill_requirements
            == expected_skills
        ), (
            "Unexpected requirements: " + quest_id
        )

        profile = build_phase5_access_profile_from_quests(
            required_quest_ids=(quest_id,)
        )

        assert (
            profile.effective_skill_requirements
            == expected_skills
        ), (
            "Unexpected access profile: " + quest_id
        )

        assert len(resolved.quest_ids) >= 2

        print(
            quest_id,
            "| skills:",
            len(expected_skills),
            "| chain:",
            len(resolved.quest_ids),
            "| PASS",
        )

    print("Historical catalogue: UNCHANGED")
    print("Live application routing: NOT YET CHANGED")
    print("PHASE 5 QUEST RESOLVER: PASS")


if __name__ == "__main__":
    main()
