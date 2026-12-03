from dataclasses import dataclass, field, replace

from utils.board_generation import (
    AccessConfidence,
    AccessFlag,
    canonical_id,
    normalise_skill_requirements,
)
from utils.osrs_quest_data import (
    DARKMEYER_REQUIRED_QUEST_IDS,
    VORKATH_REQUIRED_QUEST_IDS,
    ZULRAH_REQUIRED_QUEST_IDS,
)
from utils.osrs_phase5_quest_resolver import (
    build_phase5_access_profile_from_quests,
)


class ContentAccessError(ValueError):
    pass


@dataclass(frozen=True)
class ContentAccessRequirement:
    content_id: str
    display_name: str
    required_quest_ids: tuple[str, ...] = field(default_factory=tuple)
    recommended_skill_requirements: dict[str, int] = field(default_factory=dict)
    mandatory_skill_requirements: dict[str, int] = field(default_factory=dict)
    requirements_verified: bool = False
    additional_access_flags: frozenset[AccessFlag] = field(default_factory=frozenset)
    access_confidence: AccessConfidence = AccessConfidence.MEDIUM

    def __post_init__(self):
        canonical_content_id = canonical_id(
            self.content_id
        )

        if canonical_content_id is None or canonical_content_id == "":
            raise ValueError(
                "Content access requirement must have a content_id."
            )

        object.__setattr__(
            self,
            "content_id",
            canonical_content_id
        )
        object.__setattr__(
            self,
            "required_quest_ids",
            tuple(
                canonical_id(quest_id)
                for quest_id in self.required_quest_ids
                if canonical_id(quest_id) is not None
                and canonical_id(quest_id) != ""
            )
        )
        object.__setattr__(
            self,
            "recommended_skill_requirements",
            normalise_skill_requirements(
                self.recommended_skill_requirements,
                f"{self.display_name} recommended"
            )
        )
        object.__setattr__(
            self,
            "mandatory_skill_requirements",
            normalise_skill_requirements(
                self.mandatory_skill_requirements,
                f"{self.display_name} mandatory"
            )
        )
        if type(self.requirements_verified) is not bool:
            raise ValueError("Access verification must be explicitly boolean.")
        object.__setattr__(
            self,
            "additional_access_flags",
            frozenset(
                self.additional_access_flags
            )
        )


CURATED_CONTENT_ACCESS_REQUIREMENTS = (
    ContentAccessRequirement(
        content_id="zulrah",
        display_name="Zulrah",
        required_quest_ids=ZULRAH_REQUIRED_QUEST_IDS,
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="vorkath",
        display_name="Vorkath",
        required_quest_ids=VORKATH_REQUIRED_QUEST_IDS,
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="darkmeyer",
        display_name="Darkmeyer",
        required_quest_ids=DARKMEYER_REQUIRED_QUEST_IDS,
    ),
    # Skill-gate reviews for the ten initial procedural KC bosses. The
    # remaining eight do not have a separately measured mandatory skill gate
    # other than Kraken's Slayer/Magic assignment requirements. Skill-free
    # does NOT mean easy: combat preparedness is handled by tile balancing.
    # Barrows: Priest in Peril is presumed completed under Bingo quest policy.
    # Calvar'ion/Artio: a respective boss Slayer task is a diary alternative;
    # acquisition of an obtainable task is presumed, not checked against WOM.
    ContentAccessRequirement(
        content_id="giant_mole", display_name="Giant Mole",
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="scurrius", display_name="Scurrius",
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="sarachnis", display_name="Sarachnis",
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="barrows_chests", display_name="Barrows chests",
        requirements_verified=True,
    ),
    # Separate source-access record for Barrows equipment DROP groups.
    # The reviewed Priest in Peril quest permits access to Morytania.
    # Equipment provenance and group eligibility require separate review;
    # this access record does not authorise DROP groups on its own.
    ContentAccessRequirement(
        content_id="barrows_brothers",
        display_name="Barrows Brothers",
        required_quest_ids=("priest_in_peril",),
        requirements_verified=True,
    ),
    # Lunar Chest DROP access is inherited from the active Perilous Moons
    # quest review (including Twilight's Promise). This source record alone
    # does not approve DROP provenance, combat or live DINK attribution.
    # Chambers of Xeric has no mandatory quest/skill entrance requirement.
    # Source access does NOT establish practical raid readiness, live DINK
    # attribution, or eligibility for timed Challenge Mode tertiary rewards.
    # Normal Theatre of Blood rewards require access to Morytania via the
    # already approved Priest in Peril quest. This is not a practical combat
    # readiness check and does not authorise timed Hard Mode tertiary rewards.
    # Tombs of Amascut requires the activated Beneath Cursed Sands quest;
    # Contact! and its prerequisites are inherited by the quest resolver.
    # No raid-level or practical combat proficiency is inferred from WOM.
    # Araxxor: 92 Slayer, access to Morytania via the approved Priest in
    # Peril quest, and an Araxyte/spider task presumed obtainable under Bingo
    # policy. Combat preparedness, active assignments and rare drop rates
    # are not determined by the mandatory skill eligibility gate.
    # Grotesque Guardians: 75 Slayer and approved Priest in Peril for
    # Morytania access. A Gargoyle/Grotesque Guardians Slayer assignment and
    # one-off brittle key unlock are presumed obtainable under Bingo policy.
    # No live task check, combat-readiness guarantee or DINK provenance claim.
    # Corporeal Beast has no mandatory quest or numerical skill gate.
    # Its practical combat difficulty, loot assignment, and DINK provenance
    # must be reviewed separately from eligibility to attempt the source.
    # Fortis Colosseum access requires Children of the Sun for Varlamore.
    # Reward-wave thresholds (wave 4/7/12) are separate from entry access;
    # combat readiness and DINK provenance remain independently unverified.
    # Nex: Desert Treasure I and 70 Agility, Hitpoints, Ranged and Strength.
    # The Frozen Door miniquest itself remains PENDING/NOT_ACTIVATED in the
    # protected quest review: completion, frozen-key/GWD access and combat
    # readiness cannot be confirmed by WOM. Under the organiser-approved
    # Bingo planning policy unmeasured completion is assumed, NOT verified.
    # No claim of live DINK source/item provenance or difficulty balancing.
    ContentAccessRequirement(
        content_id="nex", display_name="Nex",
        required_quest_ids=("desert_treasure_i",),
        mandatory_skill_requirements={
            "agility": 70, "hitpoints": 70, "ranged": 70, "strength": 70,
        },
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="fortis_colosseum", display_name="Fortis Colosseum",
        required_quest_ids=("children_of_the_sun",),
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="corporeal_beast", display_name="Corporeal Beast",
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="grotesque_guardians", display_name="Grotesque Guardians",
        required_quest_ids=("priest_in_peril",),
        mandatory_skill_requirements={"slayer": 75},
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="araxxor", display_name="Araxxor",
        required_quest_ids=("priest_in_peril",),
        mandatory_skill_requirements={"slayer": 92},
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="tombs_of_amascut", display_name="Tombs of Amascut",
        required_quest_ids=("beneath_cursed_sands",),
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="theatre_of_blood", display_name="Theatre of Blood",
        required_quest_ids=("priest_in_peril",),
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="chambers_of_xeric", display_name="Chambers of Xeric",
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="lunar_chest", display_name="Lunar Chest",
        required_quest_ids=("perilous_moons",),
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="kraken", display_name="Kraken",
        mandatory_skill_requirements={"slayer": 87, "magic": 50},
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="dagannoth_rex", display_name="Dagannoth Rex",
        requirements_verified=True,
    ),
    # Normal Dagannoth Kings lair access has no universal mandatory
    # skill or completed-quest gate. Optional shortcuts and Slayer-only
    # areas are not universal requirements.
    ContentAccessRequirement(
        content_id="dagannoth_prime", display_name="Dagannoth Prime",
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="dagannoth_supreme", display_name="Dagannoth Supreme",
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="calvarion", display_name="Calvar'ion",
        requirements_verified=True,
    ),
    ContentAccessRequirement(
        content_id="artio", display_name="Artio",
        requirements_verified=True,
    ),
    # Unsired source skill requirement. Task/alternative access
    # has not been independently verified; retain unknown eligibility.
    ContentAccessRequirement(
        content_id="unsired",
        display_name="Abyssal Sire (Unsired)",
        mandatory_skill_requirements={"slayer": 85},
        requirements_verified=False,
    ),
)


def get_curated_content_access_requirements():
    return CURATED_CONTENT_ACCESS_REQUIREMENTS


def build_content_access_lookup(content_access_requirements=None):
    if content_access_requirements is None:
        content_access_requirements = CURATED_CONTENT_ACCESS_REQUIREMENTS

    lookup = {}

    for requirement in content_access_requirements:
        if requirement.content_id in lookup:
            raise ContentAccessError(
                f"Duplicate content access id: {requirement.content_id}"
            )

        lookup[requirement.content_id] = requirement

    return lookup


def get_content_access_requirement(content_id, content_access_requirements=None):
    lookup = build_content_access_lookup(
        content_access_requirements
    )
    content_id = canonical_id(
        content_id
    )

    if content_id not in lookup:
        raise ContentAccessError(
            f"Unknown content access id: {content_id}"
        )

    return lookup[content_id]


def build_access_profile_for_content(content_id, content_access_requirements=None):
    requirement = get_content_access_requirement(
        content_id,
        content_access_requirements
    )

    profile = build_phase5_access_profile_from_quests(
        required_quest_ids=requirement.required_quest_ids,
        recommended_skill_requirements=requirement.recommended_skill_requirements,
        additional_access_flags=requirement.additional_access_flags,
        access_confidence=requirement.access_confidence,
    )
    if not requirement.mandatory_skill_requirements:
        return profile
    # Merge explicit mandatory boss skill gates with any quest-chain skills.
    # Keep the stricter requirement if the same skill appears in both.
    merged = dict(profile.effective_skill_requirements)
    for skill, level in requirement.mandatory_skill_requirements.items():
        merged[skill] = max(merged.get(skill, 0), level)
    return replace(profile, effective_skill_requirements=merged)
