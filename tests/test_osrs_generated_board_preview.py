from utils.osrs_capability_profiles import (
    CapabilityProfile,
    CapabilityProfileSet,
)
from utils.osrs_generated_board_preview import (
    build_capability_candidate_order_key,
    build_filtered_generation_candidates,
    build_generated_board_candidate_key,
    get_curated_generated_board_preview_summary,
    build_generated_board_preview_summary,
    get_curated_generated_board_preview_summary,
)
from utils.board_generation import (
    BoardAssemblyError,
    ContributionMode,
    Route,
    RouteMode,
    TileCandidate,
    TileCategory,
    TrackingSource,
    assemble_board_candidates,
)
from utils.osrs_tile_catalogue import get_curated_tile_generation_candidates


def test_build_generated_board_preview_summary_groups_rows_by_point_value():
    board = assemble_board_candidates(
        get_curated_tile_generation_candidates()
    )

    summary = build_generated_board_preview_summary(
        board
    )

    assert summary.candidate_count == 25
    assert summary.counts_by_point_value == {
        1: 5,
        2: 5,
        3: 5,
        4: 5,
        5: 5,
    }
    assert set(summary.rows_by_point_value) == {
        1,
        2,
        3,
        4,
        5,
    }
    assert all(
        len(rows) == 5
        for rows in summary.rows_by_point_value.values()
    )


def test_curated_generated_board_preview_summary_includes_tags_and_routes():
    summary = get_curated_generated_board_preview_summary()

    rows = [
        row
        for point_rows in summary.rows_by_point_value.values()
        for row in point_rows
    ]

    assert len(rows) == 25
    assert all(
        row.title
        for row in rows
    )
    assert all(
        row.route_descriptions
        for row in rows
    )
    assert any(
        "source:zulrah" in row.hard_unique_tags
        for row in rows
    )


def test_generated_board_preview_summary_accepts_capability_profiles():
    summary = get_curated_generated_board_preview_summary(
        capability_profiles=CapabilityProfileSet(
            source="teams",
            profiles=(
                CapabilityProfile(
                    profile_id="1",
                    display_name="Team One",
                    player_count=5,
                    scores={
                        "solo_boss_score": 9,
                    },
                ),
                CapabilityProfile(
                    profile_id="2",
                    display_name="Team Two",
                    player_count=5,
                    scores={
                        "solo_boss_score": 0,
                    },
                ),
            ),
        )
    )

    rows = [
        row
        for point_rows in summary.rows_by_point_value.values()
        for row in point_rows
    ]

    zulrah_row = next(
        row
        for row in rows
        if "source:zulrah" in row.hard_unique_tags
    )

    assert zulrah_row.capability_score_field == "solo_boss_score"
    assert zulrah_row.capability_score_field_label == "Solo boss"
    assert zulrah_row.capability_warning_level == "danger"
    assert "Solo boss" in zulrah_row.capability_summary_text


def make_capability_order_test_candidate(title, boss_id):
    return TileCandidate(
        title=title,
        point_value=1,
        primary_category=TileCategory.KILLCOUNT,
        route_mode=next(iter(RouteMode)),
        routes=(
            Route(
                route_type=TileCategory.KILLCOUNT,
                tracking_source=next(iter(TrackingSource)),
                contribution_mode=next(iter(ContributionMode)),
                display_text=title,
                target=1,
                boss_id=boss_id,
                source_id=boss_id,
            ),
        ),
    )


def test_capability_candidate_order_key_prefers_balanced_candidates():
    balanced_candidate = make_capability_order_test_candidate(
        "Balanced Zulrah",
        "zulrah",
    )
    risky_candidate = make_capability_order_test_candidate(
        "Risky Nex",
        "nex",
    )

    capability_profiles = CapabilityProfileSet(
        source="teams",
        profiles=(
            CapabilityProfile(
                profile_id="1",
                display_name="Team One",
                player_count=5,
                scores={
                    "solo_boss_score": 10,
                    "group_boss_score": 10,
                },
            ),
            CapabilityProfile(
                profile_id="2",
                display_name="Team Two",
                player_count=5,
                scores={
                    "solo_boss_score": 10,
                    "group_boss_score": 0,
                },
            ),
        ),
    )

    key = build_capability_candidate_order_key(
        capability_profiles
    )

    assert key(balanced_candidate) < key(risky_candidate)


def test_generated_board_preview_only_uses_capability_order_with_profiles(monkeypatch):
    captured = {}

    def fake_assemble_board_candidates(candidates, candidate_order_key=None):
        captured["candidate_order_key"] = candidate_order_key

        class FakeBoard:
            candidates = ()

        return FakeBoard()

    monkeypatch.setattr(
        "utils.osrs_generated_board_preview.assemble_board_candidates",
        fake_assemble_board_candidates,
    )

    get_curated_generated_board_preview_summary()

    assert captured["candidate_order_key"] is None

    get_curated_generated_board_preview_summary(
        capability_profiles=CapabilityProfileSet(
            source="teams",
            profiles=(),
        )
    )

    assert captured["candidate_order_key"] is not None


def test_generated_board_preview_falls_back_when_capability_order_cannot_assemble_board(
    monkeypatch,
):
    captured_order_keys = []

    class FakeBoard:
        candidates = ()

    def fake_assemble_board_candidates(candidates, candidate_order_key=None):
        captured_order_keys.append(candidate_order_key)

        if candidate_order_key is not None:
            raise BoardAssemblyError("Could not fill generated board.")

        return FakeBoard()

    monkeypatch.setattr(
        "utils.osrs_generated_board_preview.assemble_board_candidates",
        fake_assemble_board_candidates,
    )

    summary = get_curated_generated_board_preview_summary(
        capability_profiles=CapabilityProfileSet(
            source="teams",
            profiles=(),
        )
    )

    assert summary.candidate_count == 0
    assert summary.capability_ordering_applied is True
    assert summary.capability_ordering_fell_back is True
    assert summary.capability_ordering_fallback_reason == (
        "Could not fill generated board."
    )
    assert captured_order_keys[0] is not None
    assert captured_order_keys[1] is None


def test_generated_board_preview_summary_marks_capability_ordering_applied(monkeypatch):
    captured = {}

    def fake_assemble_board_candidates(candidates, candidate_order_key=None):
        captured["candidate_order_key"] = candidate_order_key

        class FakeBoard:
            candidates = ()

        return FakeBoard()

    monkeypatch.setattr(
        "utils.osrs_generated_board_preview.assemble_board_candidates",
        fake_assemble_board_candidates,
    )

    summary = get_curated_generated_board_preview_summary(
        capability_profiles=CapabilityProfileSet(
            source="teams",
            profiles=(),
        )
    )

    assert captured["candidate_order_key"] is not None
    assert summary.capability_ordering_applied is True
    assert summary.capability_ordering_fell_back is False
    assert summary.capability_ordering_fallback_reason is None


def test_generated_board_candidate_key_is_stable():
    candidate = next(
        candidate
        for candidate in get_curated_tile_generation_candidates()
        if candidate.title == "Complete 800 Giant Mole KC"
    )

    assert build_generated_board_candidate_key(candidate) == (
        build_generated_board_candidate_key(candidate)
    )
    assert len(build_generated_board_candidate_key(candidate)) == 64


def test_generated_board_candidate_key_distinguishes_point_tiers():
    candidates = get_curated_tile_generation_candidates()

    lower_tier = next(
        candidate
        for candidate in candidates
        if candidate.title == "Complete 500 Giant Mole KC"
    )
    higher_tier = next(
        candidate
        for candidate in candidates
        if candidate.title == "Complete 800 Giant Mole KC"
    )

    assert build_generated_board_candidate_key(lower_tier) != (
        build_generated_board_candidate_key(higher_tier)
    )


def test_generated_board_preview_rows_include_tile_key():
    summary = get_curated_generated_board_preview_summary()
    row = next(iter(summary.rows_by_point_value.values()))[0]

    assert row.tile_key
    assert len(row.tile_key) == 64


def test_build_filtered_generation_candidates_bans_exact_tile_key_only():
    candidates = tuple(
        candidate
        for candidate in get_curated_tile_generation_candidates()
        if candidate.title in {
            "Complete 500 Giant Mole KC",
            "Complete 800 Giant Mole KC",
        }
    )

    banned_key = build_generated_board_candidate_key(
        next(
            candidate
            for candidate in candidates
            if candidate.title == "Complete 800 Giant Mole KC"
        )
    )

    filtered = build_filtered_generation_candidates(
        candidates,
        banned_tile_keys=(
            banned_key,
        ),
    )

    assert {
        candidate.title
        for candidate in filtered
    } == {
        "Complete 500 Giant Mole KC",
    }


def test_reroll_summary_keeps_selected_tile_and_excludes_unkept_exact_tile():
    first_summary = get_curated_generated_board_preview_summary()

    first_rows = tuple(
        row
        for rows in first_summary.rows_by_point_value.values()
        for row in rows
    )

    kept_row = first_rows[0]
    banned_row = first_rows[1]

    rerolled_summary = get_curated_generated_board_preview_summary(
        kept_tile_keys=(
            kept_row.tile_key,
        ),
        banned_tile_keys=(
            banned_row.tile_key,
        ),
    )

    rerolled_rows = tuple(
        row
        for rows in rerolled_summary.rows_by_point_value.values()
        for row in rows
    )

    rerolled_keys = {
        row.tile_key
        for row in rerolled_rows
    }

    assert kept_row.tile_key in rerolled_keys
    assert banned_row.tile_key not in rerolled_keys

def test_preview_accepts_procedural_candidate_pool(monkeypatch):
    from utils import osrs_generated_board_preview as preview
    supplied = ("procedural",)
    monkeypatch.setattr(preview, "get_curated_tile_generation_candidates", lambda: ("curated",))
    monkeypatch.setattr(preview, "get_preselected_generation_candidates", lambda pool, **kw: (pool, kw["kept_tile_keys"]))
    monkeypatch.setattr(preview, "build_filtered_generation_candidates", lambda pool, **kw: (pool, kw["banned_tile_keys"]))
    monkeypatch.setattr(preview, "assemble_preview_board", lambda pool, **kw: (pool, kw["preselected_candidates"]))
    monkeypatch.setattr(preview, "build_generated_board_preview_summary", lambda board, **kw: board)
    result = preview.get_curated_generated_board_preview_summary(generation_candidates=supplied, kept_tile_keys=("keep",), banned_tile_keys=("ban",))
    assert result == ((supplied, ("ban",)), (supplied, ("keep",)))

def test_seeded_randomised_board_varies_and_reproduces():
    from utils.osrs_generated_board_preview import assemble_randomised_preview_board
    from utils.osrs_tile_catalogue import get_procedural_tile_generation_candidates
    candidates = get_procedural_tile_generation_candidates()
    first = assemble_randomised_preview_board(candidates, seed=42)
    repeated = assemble_randomised_preview_board(candidates, seed=42)
    alternate = assemble_randomised_preview_board(candidates, seed=43)
    titles = lambda board: tuple(t.title for t in board.candidates)
    assert titles(first) == titles(repeated)
    assert titles(first) != titles(alternate)
    for board in (first, repeated, alternate):
        assert len(board.candidates) == 25
        assert sorted(t.point_value for t in board.candidates) == [tier for tier in range(1, 6) for _ in range(5)]

def test_randomised_preview_retries_with_new_order(monkeypatch):
    import utils.osrs_generated_board_preview as preview
    from utils.board_generation import BoardAssemblyError
    attempts = []
    completed = object()
    def fake_assemble(candidates, preselected_candidates=()):
        attempts.append((tuple(candidates), preselected_candidates))
        if len(attempts) == 1:
            raise BoardAssemblyError("First attempt rejected")
        return completed
    monkeypatch.setattr(preview, "assemble_preview_board", fake_assemble)
    result = preview.assemble_randomised_preview_board(range(12), seed=42, max_attempts=2, preselected_candidates=("kept",))
    assert result is completed
    assert len(attempts) == 2
    assert attempts[0][0] != attempts[1][0]
    assert all(kept == ("kept",) for _, kept in attempts)

def test_randomised_preview_preserves_actual_kept_tile():
    from utils.osrs_tile_catalogue import get_procedural_tile_generation_candidates
    from utils.osrs_generated_board_preview import assemble_randomised_preview_board
    candidates = get_procedural_tile_generation_candidates()
    kept = next(t for t in candidates if t.title == "Gain 500,000 Cooking XP")
    for seed in (42, 43):
        board = assemble_randomised_preview_board(candidates, seed=seed, preselected_candidates=(kept,))
        assert board.candidates[0] == kept
        assert board.candidates.count(kept) == 1
        assert len(board.candidates) == 25

def test_randomised_preview_rejects_exhausted_pool():
    import pytest
    from utils.board_generation import BoardAssemblyError
    from utils.osrs_tile_catalogue import get_procedural_tile_generation_candidates
    from utils.osrs_generated_board_preview import assemble_randomised_preview_board
    candidate = get_procedural_tile_generation_candidates()[0]
    with pytest.raises(BoardAssemblyError, match="after 3 attempts"):
        assemble_randomised_preview_board((candidate,), seed=42, max_attempts=3)

def test_missing_kept_reroll_tile_raises():
    import pytest
    from utils.board_generation import BoardAssemblyError
    from utils.osrs_generated_board_preview import get_preselected_generation_candidates
    with pytest.raises(BoardAssemblyError, match="Kept tile"):
        get_preselected_generation_candidates((), kept_tile_keys=("missing-kept-tile",))

def test_randomised_preview_reroll_preserves_kept_and_banned(monkeypatch):
    import utils.osrs_generated_board_preview as preview
    from utils.osrs_tile_catalogue import get_curated_tile_generation_candidates
    candidates = get_curated_tile_generation_candidates()
    kept = next(t for t in candidates if t.title == "Gain 500,000 Cooking XP")
    banned = next(t for t in candidates if t.title == "Complete 25 Calvar'ion KC")
    kept_key = preview.build_generated_board_candidate_key(kept)
    banned_key = preview.build_generated_board_candidate_key(banned)
    monkeypatch.setattr(preview, "build_generated_board_preview_summary", lambda board, **kwargs: board)
    def generate(seed):
        return preview.get_curated_generated_board_preview_summary(generation_candidates=candidates, kept_tile_keys=(kept_key,), banned_tile_keys=(banned_key,), random_seed=seed)
    first, repeated, alternate = generate(42), generate(42), generate(43)
    titles = lambda board: tuple(t.title for t in board.candidates)
    assert titles(first) == titles(repeated)
    assert titles(first) != titles(alternate)
    for board in (first, repeated, alternate):
        assert sum(t == kept for t in board.candidates) == 1
        assert banned not in board.candidates
        assert len(board.candidates) == 25

def test_seeded_randomisation_with_capability_profiles(monkeypatch):
    import utils.osrs_generated_board_preview as preview
    from utils.osrs_tile_catalogue import get_curated_tile_generation_candidates
    monkeypatch.setattr(preview, "build_capability_candidate_order_key", lambda profiles: lambda tile: (0, 0, 0, len(tile.title)))
    monkeypatch.setattr(preview, "build_generated_board_preview_summary", lambda board, **kwargs: board)
    candidates = get_curated_tile_generation_candidates()
    def titles(seed):
        result = preview.get_curated_generated_board_preview_summary(capability_profiles=object(), generation_candidates=candidates, random_seed=seed)
        return tuple(tile.title for tile in result.candidates)
    assert titles(42) == titles(42)
    assert titles(42) != titles(43)

def test_capability_randomised_fallback_stays_randomised(monkeypatch):
    import utils.osrs_generated_board_preview as preview
    from utils.board_generation import BoardAssemblyError
    calls = []
    completed = object()
    def fake_random(candidates, seed=None, max_attempts=50, preselected_candidates=(), balance_band_order_key=None):
        calls.append((seed, balance_band_order_key is not None))
        if balance_band_order_key is not None:
            raise BoardAssemblyError("Capability-ranked attempts failed")
        return completed
    def reject_deterministic(*args, **kwargs):
        raise AssertionError("Deterministic fallback was used")
    monkeypatch.setattr(preview, "build_capability_candidate_order_key", lambda profiles: lambda tile: (0,))
    monkeypatch.setattr(preview, "assemble_randomised_preview_board", fake_random)
    monkeypatch.setattr(preview, "assemble_preview_board", reject_deterministic)
    monkeypatch.setattr(preview, "build_generated_board_preview_summary", lambda board, **kwargs: (board, kwargs))
    board, metadata = preview.get_curated_generated_board_preview_summary(capability_profiles=object(), random_seed=42)
    assert board is completed
    assert calls == [(42, True), (42, False)]
    assert metadata["capability_ordering_fell_back"] is True


def _make_access_filter_test_candidates():
    return (
        make_capability_order_test_candidate(
            "Accessible source",
            "synthetic_accessible",
        ),
        make_capability_order_test_candidate(
            "Inaccessible source",
            "synthetic_inaccessible",
        ),
        make_capability_order_test_candidate(
            "Unknown source",
            "synthetic_unknown",
        ),
        make_capability_order_test_candidate(
            "Missing assessment source",
            "synthetic_missing",
        ),
    )


def test_access_filter_requires_every_team_to_be_accessible():
    from utils.osrs_generated_board_preview import (
        build_access_filtered_generation_candidates,
        build_generated_board_candidate_key,
    )

    candidates = _make_access_filter_test_candidates()

    ready, blocked, unknown, missing = candidates

    keys = {
        candidate.title: build_generated_board_candidate_key(
            candidate
        )
        for candidate in candidates
    }

    assessments = {
        "Zamorak": {
            key: "accessible"
            for key in keys.values()
        },
        "Saradomin": {
            keys[ready.title]: "accessible",
            keys[blocked.title]: "inaccessible",
            keys[unknown.title]: "unknown",
            # Deliberately no assessment for 'missing'.
        },
    }

    filtered = build_access_filtered_generation_candidates(
        candidates,
        candidate_access_by_team=assessments,
    )

    assert filtered == (ready,)


def test_access_filter_fails_closed_without_team_evidence():
    from utils.osrs_generated_board_preview import (
        build_access_filtered_generation_candidates,
        build_generated_board_candidate_key,
    )

    candidate = _make_access_filter_test_candidates()[0]
    key = build_generated_board_candidate_key(candidate)

    # No participating-team assessments cannot establish access.
    assert build_access_filtered_generation_candidates(
        (candidate,),
        candidate_access_by_team={},
    ) == ()

    # A missing team assessment cannot be treated as accessible.
    assert build_access_filtered_generation_candidates(
        (candidate,),
        candidate_access_by_team={
            "Zamorak": {key: "accessible"},
            "Saradomin": {},
        },
    ) == ()

    # Unexpected status values cannot grant access.
    assert build_access_filtered_generation_candidates(
        (candidate,),
        candidate_access_by_team={
            "Zamorak": {key: True},
        },
    ) == ()


def test_access_filter_precedes_kept_tile_selection_and_assembly(
    monkeypatch,
):
    import pytest

    from utils.board_generation import BoardAssemblyError
    from utils import osrs_generated_board_preview as preview

    allowed, blocked = (
        _make_access_filter_test_candidates()[:2]
    )

    allowed_key = preview.build_generated_board_candidate_key(
        allowed
    )
    blocked_key = preview.build_generated_board_candidate_key(
        blocked
    )

    assessments = {
        "Zamorak": {
            allowed_key: "accessible",
            blocked_key: "inaccessible",
        },
    }

    assembled_pools = []

    def fake_assemble(candidates, **kwargs):
        assembled_pools.append(tuple(candidates))
        return "synthetic assembled board"

    monkeypatch.setattr(
        preview,
        "assemble_preview_board",
        fake_assemble,
    )

    monkeypatch.setattr(
        preview,
        "build_generated_board_preview_summary",
        lambda board, **kwargs: board,
    )

    result = preview.get_curated_generated_board_preview_summary(
        generation_candidates=(allowed, blocked),
        candidate_access_by_team=assessments,
    )

    assert result == "synthetic assembled board"
    assert assembled_pools == [(allowed,)]

    # An organiser must not be able to retain an ineligible
    # candidate through the kept-tile mechanism.
    with pytest.raises(
        BoardAssemblyError,
        match="Kept tile",
    ):
        preview.get_curated_generated_board_preview_summary(
            generation_candidates=(allowed, blocked),
            candidate_access_by_team=assessments,
            kept_tile_keys=(blocked_key,),
        )

    # No second assembly attempt may bypass the access gate.
    assert assembled_pools == [(allowed,)]


def _dagannoth_prime_supreme_review_cases():
    return (
        (
            "dagannoth_prime",
            "dagannoth_prime_uniques",
            frozenset((
                "seers_ring", "skeletal_bottoms",
                "skeletal_top", "mud_battlestaff",
            )),
            "build_reviewed_prime_drop_route_access_profiles",
        ),
        (
            "dagannoth_supreme",
            "dagannoth_supreme_uniques",
            frozenset((
                "archers_ring", "spined_chaps",
                "spined_body", "seercull",
            )),
            "build_reviewed_supreme_drop_route_access_profiles",
        ),
    )


def _dagannoth_review_drop_candidates(source_id, group_id):
    from utils.board_generation import TileCategory
    from utils.osrs_tile_catalogue import (
        get_curated_tile_generation_candidates,
    )

    return tuple(
        candidate
        for candidate in get_curated_tile_generation_candidates()
        if candidate.primary_category == TileCategory.DROP
        and any(
            route.source_id == source_id
            or route.drop_group_id == group_id
            for route in candidate.routes
        )
    )


def test_dagannoth_prime_supreme_require_verified_access():
    from utils.osrs_content_access import (
        build_access_profile_for_content,
        get_content_access_requirement,
    )

    for source_id, _, _, _ in _dagannoth_prime_supreme_review_cases():
        requirement = get_content_access_requirement(source_id)

        assert requirement.requirements_verified is True
        assert requirement.required_quest_ids == ()
        assert requirement.mandatory_skill_requirements == {}
        assert requirement.additional_access_flags == frozenset()

        profile = build_access_profile_for_content(source_id)

        assert profile.effective_skill_requirements == {}
        assert profile.access_flags == frozenset()


def test_dagannoth_prime_supreme_exact_reviewed_drop_metadata():
    from utils.board_generation import TrackingSource
    from utils.osrs_drop_groups import get_drop_group_definition
    from utils import osrs_generated_board_preview as preview

    for source_id, group_id, items, builder_name in (
        _dagannoth_prime_supreme_review_cases()
    ):
        candidates = _dagannoth_review_drop_candidates(
            source_id, group_id
        )

        assert len(candidates) == 8

        definition = get_drop_group_definition(group_id)

        assert tuple(definition.source_ids) == (source_id,)
        assert frozenset(definition.drop_ids) == items
        assert tuple(definition.drop_counting_modes) == (
            "distinct_drops",
        ) * 4

        assert all(len(candidate.routes) == 1 for candidate in candidates)

        routes = tuple(candidate.routes[0] for candidate in candidates)

        assert all(route.source_id == source_id for route in routes)
        assert all(route.drop_group_id == group_id for route in routes)
        assert all(
            route.tracking_source == TrackingSource.DINK
            for route in routes
        )

        assert {
            route.target for route in routes
            if route.drop_id is None
        } == {1, 2, 3, 4}

        assert {
            route.drop_id for route in routes
            if route.drop_id is not None
        } == items

        builder = getattr(preview, builder_name)
        metadata = builder(candidates)

        expected_keys = {
            preview.build_generated_board_candidate_key(candidate)
            for candidate in candidates
        }

        assert set(metadata) == expected_keys

        for entries in metadata.values():
            assert isinstance(entries, tuple)
            assert len(entries) == 1

            entry = entries[0]

            assert entry["group_source_mapping_verified"] is True

            reviews = entry["source_access_review_records"]

            assert len(reviews) == 1
            assert reviews[0]["source_id"] == source_id
            assert reviews[0]["content_id"] == source_id
            assert reviews[0]["requirements_reviewed"] is True
            assert reviews[0]["evidence_refs"]


def test_dagannoth_prime_supreme_metadata_fails_closed_on_drift():
    from dataclasses import replace

    from utils.board_generation import TileCategory
    from utils.osrs_tile_catalogue import (
        get_curated_tile_generation_candidates,
    )
    from utils import osrs_generated_board_preview as preview

    catalogue = tuple(get_curated_tile_generation_candidates())

    for source_id, group_id, _, builder_name in (
        _dagannoth_prime_supreme_review_cases()
    ):
        candidates = _dagannoth_review_drop_candidates(
            source_id, group_id
        )

        assert len(candidates) == 8

        builder = getattr(preview, builder_name)

        assert builder(candidates[:-1]) == {}
        assert builder(candidates + (candidates[0],)) == {}

        pet = next(
            candidate for candidate in catalogue
            if candidate.primary_category == TileCategory.PET
            and any(
                route.source_id == source_id
                for route in candidate.routes
            )
        )

        assert builder(candidates[:-1] + (pet,)) == {}

        original_candidate = candidates[0]
        original_route = original_candidate.routes[0]

        altered_route = replace(
            original_route,
            source_id="dagannoth_rex",
        )
        altered_candidate = replace(
            original_candidate,
            routes=(altered_route,),
        )

        assert builder(
            (altered_candidate,) + candidates[1:]
        ) == {}


def test_dagannoth_prime_supreme_opt_in_source_review(monkeypatch):
    """Reviewed DROP access must not fall back to legacy eligibility."""
    from dataclasses import replace

    from utils.board_generation import TileCategory
    from utils import osrs_generated_board_preview as preview
    from utils import osrs_tile_catalogue as catalogue

    all_candidates = tuple(
        catalogue.get_curated_tile_generation_candidates()
    )

    prime = _dagannoth_review_drop_candidates(
        "dagannoth_prime", "dagannoth_prime_uniques"
    )
    supreme = _dagannoth_review_drop_candidates(
        "dagannoth_supreme", "dagannoth_supreme_uniques"
    )

    pets = tuple(
        candidate for candidate in all_candidates
        if candidate.primary_category == TileCategory.PET
        and any(
            route.source_id in (
                "dagannoth_prime", "dagannoth_supreme"
            )
            for route in candidate.routes
        )
    )

    kc = next(
        candidate for candidate in all_candidates
        if candidate.primary_category == TileCategory.KILLCOUNT
    )

    assert len(prime) == 8
    assert len(supreme) == 8
    assert len(pets) == 2

    key = preview.build_generated_board_candidate_key

    # This test checks integration plumbing, not the independent KC
    # evaluator. Team statuses are simulated intentionally.
    monkeypatch.setattr(
        preview,
        "build_verified_killcount_route_access_profiles",
        lambda candidates: {},
    )

    monkeypatch.setattr(
        preview,
        "get_curated_generated_board_preview_summary",
        lambda **kwargs: tuple(kwargs["generation_candidates"]),
    )

    for altered_prime in (False, True):
        current_prime = prime

        if altered_prime:
            original_candidate = prime[0]
            altered_route = replace(
                original_candidate.routes[0],
                source_id="synthetic_mismatched_source",
            )
            altered_candidate = replace(
                original_candidate,
                routes=(altered_route,),
            )
            current_prime = (
                altered_candidate,
            ) + prime[1:]

        pool = (kc,) + current_prime + supreme + pets

        monkeypatch.setattr(
            catalogue,
            "get_procedural_tile_generation_candidates",
            lambda *, killcount_candidates: pool,
        )

        captured = {}

        def fake_team_access(
            candidates,
            *,
            capability_result,
            participating_team_names,
            route_access_profiles_by_candidate,
        ):
            captured["candidates"] = tuple(candidates)
            captured["profiles"] = dict(
                route_access_profiles_by_candidate
            )

            def status(candidate, team_name):
                if candidate.primary_category == TileCategory.KILLCOUNT:
                    return "accessible"

                entries = route_access_profiles_by_candidate.get(
                    key(candidate)
                )

                if (
                    not isinstance(entries, tuple)
                    or len(entries) != 1
                    or not isinstance(entries[0], dict)
                    or entries[0].get(
                        "group_source_mapping_verified"
                    ) is not True
                ):
                    return "unknown"

                reviews = entries[0].get(
                    "source_access_review_records"
                )

                if (
                    not isinstance(reviews, tuple)
                    or len(reviews) != 1
                    or reviews[0].get("source_id")
                    != candidate.routes[0].source_id
                    or reviews[0].get(
                        "requirements_reviewed"
                    ) is not True
                ):
                    return "unknown"

                # In the unaltered scenario, Beta cannot establish
                # Supreme access. All other valid reviews pass.
                if (
                    not altered_prime
                    and team_name == "Beta"
                    and candidate.routes[0].source_id
                    == "dagannoth_supreme"
                ):
                    return "unknown"

                return "accessible"

            return {
                team_name: {
                    key(candidate): status(candidate, team_name)
                    for candidate in candidates
                }
                for team_name in participating_team_names
            }

        monkeypatch.setattr(
            preview,
            "build_candidate_access_by_team",
            fake_team_access,
        )

        result = preview.get_opt_in_procedural_killcount_board_preview_summary(
            killcount_candidates=(kc,),
            capability_result=object(),
            participating_team_names=("Alpha", "Beta"),
        )

        reviewed_keys = {
            key(candidate)
            for candidate in captured["candidates"]
        }

        expected_reviewed_keys = (
            {key(kc)}
            | {key(candidate) for candidate in current_prime}
            | {key(candidate) for candidate in supreme}
        )

        assert reviewed_keys == expected_reviewed_keys

        # PET candidates belong to the unchanged legacy path.
        assert not any(
            key(candidate) in reviewed_keys
            for candidate in pets
        )

        result_keys = {
            key(candidate) for candidate in result
        }

        assert key(kc) in result_keys
        assert all(
            key(candidate) in result_keys
            for candidate in pets
        )

        prime_keys = {
            key(candidate) for candidate in current_prime
        }
        supreme_keys = {
            key(candidate) for candidate in supreme
        }

        if altered_prime:
            # One altered source invalidates all eight Prime tiles.
            assert not (prime_keys & result_keys)
            assert supreme_keys <= result_keys
        else:
            assert prime_keys <= result_keys

            # A single team's unknown status excludes Supreme.
            assert not (supreme_keys & result_keys)
