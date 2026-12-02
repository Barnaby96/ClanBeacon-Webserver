import os
import sys
from pathlib import Path

import pytest
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from main import create_app
from routes import dink
from utils import database, db_entities


TEST_SECRET = "danbot-dink-test-secret"
TEST_ENDPOINT = f"/dink/{TEST_SECRET}"
PLAYER_NAME = "Unassigned Scoring Tester"
ACCOUNT_HASH = "test-unassigned-scoring-hash"
DROP_NAME = "Unassigned Test Drop"
PET_NAME = "Unassigned Test Pet"
DISCORD_ID = 987654321012345678


@pytest.fixture(autouse=True)
def scoring_test_database():
    assert os.getenv("PGDATABASE") == "danbot_test"

    assert os.getenv("PGHOST", "").strip().lower() in {
        "localhost", "127.0.0.1", "::1"
    }

    assert not any(
        os.getenv(key)
        for key in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE")
    )

    database.reset_tables()
    yield


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DINK_INGEST_SECRET", TEST_SECRET)
    monkeypatch.setenv("TRACKING", "TRUE")

    monkeypatch.setattr(
        dink,
        "is_dink_tracking_active",
        lambda: True
    )

    monkeypatch.setattr(
        dink.completion_notifications,
        "notify_progress_completions",
        lambda *args, **kwargs: None
    )

    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as test_client:
        yield test_client


def create_unassigned_player():
    database.add_player(
        PLAYER_NAME, 0, 0, 0, None, 0
    )

    player = db_entities.Player(
        database.get_player_by_name(PLAYER_NAME)
    )

    assert player.team_id is None

    return player.player_id


def create_scoring_tile(condition_type="DROP"):
    trigger = (
        DROP_NAME
        if condition_type == "DROP"
        else PET_NAME
    )

    tile_id = database.add_tile_with_conditions(
        tile_name="Unassigned Scoring Objective",
        tile_points=1,
        tile_rules="Non-participant scoring regression",
        conditions=[{
            "completion_path": 1,
            "condition_type": condition_type,
            "condition_trigger": trigger,
            "target": 1
        }]
    )

    database.set_tile_board_coordinate(tile_id, "A1")

    return tile_id


def loot_payload(quantity=1):
    return {
        "playerName": PLAYER_NAME,
        "dinkAccountHash": ACCOUNT_HASH,
        "type": "LOOT",
        "extra": {
            "items": [{
                "name": DROP_NAME,
                "quantity": quantity
            }]
        }
    }


def pet_payload():
    return {
        "playerName": PLAYER_NAME,
        "dinkAccountHash": ACCOUNT_HASH,
        "type": "PET",
        "extra": {
            "petName": PET_NAME
        }
    }


def killcount_payload(boss):
    return {
        "playerName": PLAYER_NAME,
        "dinkAccountHash": ACCOUNT_HASH,
        "type": "KILL_COUNT",
        "extra": {
            "boss": boss,
            "killCount": 1
        }
    }


def send_notification(client, payload):
    response = client.post(
        TEST_ENDPOINT,
        json=payload
    )

    assert response.status_code == 200, (
        response.get_data(as_text=True)
    )

    return response.get_json()


def event_status(event_id):
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT status FROM dink_events WHERE event_id = %s",
            (event_id,)
        )
        row = cursor.fetchone()

    assert row is not None

    return row[0]


def assert_no_scoring():
    with database.connect() as conn:
        cursor = conn.cursor()

        for table in (
            "tile_condition_progress",
            "completed_tiles",
            "dink_event_progress",
        ):
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            assert cursor.fetchone()[0] == 0, (
                f"Unexpected scoring records in {table}"
            )

        cursor.execute(
            "SELECT COALESCE(SUM(team_points), 0) FROM teams"
        )

        assert cursor.fetchone()[0] == 0

        cursor.execute(
            "SELECT tiles_completed FROM players "
            "WHERE lower(player_name) = lower(%s)",
            (PLAYER_NAME,)
        )

        assert cursor.fetchone()[0] == 0


def import_player_into_team(player_id):
    result = database.import_wom_competition(
        123456,
        {"Imported Scoring Team": [PLAYER_NAME]},
        "Test Evidence",
        {PLAYER_NAME.lower(): 987654}
    )

    assert result["imported"] is True
    assert result["conflicts"] == []
    assert result["players_created"] == 0
    assert result["players_reused"] == 1

    player = db_entities.Player(
        database.get_player_by_name(PLAYER_NAME)
    )

    team = db_entities.Team(
        database.get_team_by_name("Imported Scoring Team")
    )

    assert player.player_id == player_id
    assert player.team_id == team.team_id

    return team.team_id


def test_unassigned_identity_links_without_scoring_and_survives_import(
    client
):
    player_id = create_unassigned_player()
    tile_id = create_scoring_tile()

    database.link_player_to_discord(
        player_id,
        DISCORD_ID,
        "Scoring Tester",
        "scoring.tester"
    )

    database.add_user(
        "Scoring Dashboard",
        "test-password"
    )

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT user_id FROM users WHERE username = %s",
            ("Scoring Dashboard",)
        )
        user_id = cursor.fetchone()[0]

    code = database.create_dashboard_link_code(user_id)

    link = database.redeem_dashboard_link_code(
        DISCORD_ID,
        code
    )

    assert link["player_id"] == player_id

    payload = loot_payload()

    first = send_notification(client, payload)

    second = send_notification(
        client,
        killcount_payload("Goblin")
    )

    third = send_notification(
        client,
        killcount_payload("Man")
    )

    assert first["observations"] == 1
    assert second["observations"] == 2
    assert third["observations"] == 3
    assert third["identity_status"] == "LINKED"

    for result in (first, second, third):
        assert event_status(
            result["event_id"]
        ) == "IGNORED"

    assert database.get_pending_dink_events_by_hash(
        ACCOUNT_HASH
    ) == []

    assert_no_scoring()

    team_id = import_player_into_team(player_id)

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT player_id FROM users WHERE user_id = %s",
            (user_id,)
        )

        assert cursor.fetchone()[0] == player_id

        cursor.execute(
            "SELECT COUNT(*) FROM players "
            "WHERE lower(player_name) = lower(%s)",
            (PLAYER_NAME,)
        )

        assert cursor.fetchone()[0] == 1

    player_row = database.get_player_by_name(PLAYER_NAME)

    assert player_row[7] == DISCORD_ID

    identity = database.get_dink_identity_by_hash(
        ACCOUNT_HASH
    )

    assert identity[1] == player_id
    assert identity[3] == "LINKED"

    retry = send_notification(client, payload)

    assert retry["identity_status"] == "DUPLICATE"
    assert_no_scoring()

    new_event = send_notification(
        client,
        loot_payload(quantity=2)
    )

    assert new_event["processing_status"] == "PROCESSED"

    assert len(
        database.get_completed_tiles_by_team_id_and_tile_id(
            team_id,
            tile_id
        )
    ) == 1


def test_notification_received_before_assignment_cannot_score_on_link(
    client
):
    player_id = create_unassigned_player()
    tile_id = create_scoring_tile()

    first = send_notification(
        client,
        loot_payload()
    )

    assert first["observations"] == 1

    team_id = import_player_into_team(player_id)

    send_notification(
        client,
        killcount_payload("Goblin")
    )

    third = send_notification(
        client,
        killcount_payload("Man")
    )

    assert third["identity_status"] == "LINKED"

    assert event_status(
        first["event_id"]
    ) == "IGNORED"

    assert_no_scoring()

    new_event = send_notification(
        client,
        loot_payload(quantity=2)
    )

    assert new_event["processing_status"] == "PROCESSED"

    assert len(
        database.get_completed_tiles_by_team_id_and_tile_id(
            team_id,
            tile_id
        )
    ) == 1


@pytest.mark.parametrize(
    "condition_type",
    ["DROP", "PET"]
)
def test_linked_non_participant_notification_is_safely_ignored(
    client,
    condition_type
):
    player_id = create_unassigned_player()
    create_scoring_tile(condition_type)

    for boss in ("Goblin", "Man", "Spider"):
        result = send_notification(
            client,
            killcount_payload(boss)
        )

    assert result["identity_status"] == "LINKED"

    identity = database.get_dink_identity_by_hash(
        ACCOUNT_HASH
    )

    assert identity[1] == player_id
    assert identity[3] == "LINKED"

    payload = (
        loot_payload()
        if condition_type == "DROP"
        else pet_payload()
    )

    result = send_notification(client, payload)

    assert result["identity_status"] == "LINKED"
    assert result["processing_status"] == "IGNORED"

    assert event_status(
        result["event_id"]
    ) == "IGNORED"

    assert_no_scoring()



# WOM participant eligibility regressions.


def create_wom_scoring_tile(condition_type, metric):
    tile_id = database.add_tile_with_conditions(
        tile_name=f"WOM Eligibility {metric}",
        tile_points=1,
        tile_rules="WOM participant eligibility regression",
        conditions=[{
            "completion_path": 1,
            "condition_type": condition_type,
            "condition_trigger": metric,
            "target": 1000
        }]
    )

    database.set_tile_board_coordinate(tile_id, "A1")

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT condition_id FROM tile_conditions "
            "WHERE tile_id = %s",
            (tile_id,)
        )

        rows = cursor.fetchall()

    assert len(rows) == 1

    return tile_id, rows[0][0]


def get_wom_eligibility_progress(team_id, condition_id):
    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT progress FROM tile_condition_progress "
            "WHERE team_id = %s AND condition_id = %s",
            (team_id, condition_id)
        )

        row = cursor.fetchone()

    return 0 if row is None else int(row[0])


def assert_no_wom_checkpoints(player_id):
    with database.connect() as conn:
        cursor = conn.cursor()

        for table in (
            "wom_metric_state",
            "wom_condition_state",
        ):
            cursor.execute(
                f"SELECT COUNT(*) FROM {table} "
                "WHERE player_id = %s",
                (player_id,)
            )

            assert cursor.fetchone()[0] == 0, (
                f"Unexpected checkpoint in {table}"
            )


@pytest.mark.parametrize(
    "condition_type,metric",
    [
        ("EXPERIENCE", "mining"),
        ("KILLCOUNT", "vorkath"),
    ]
)
def test_wom_unassigned_player_does_not_score_or_consume_gains(
    condition_type,
    metric
):
    player_id = create_unassigned_player()

    _, condition_id = create_wom_scoring_tile(
        condition_type,
        metric
    )

    for gain in (100, 150):
        result = database.apply_wom_metric_progress(
            123456,
            player_id,
            condition_type,
            metric,
            gain
        )

        assert result["new_gain"] == 0
        assert result["tiles"] == []

        assert_no_scoring()
        assert_no_wom_checkpoints(player_id)

    # Assign the existing registered player through the
    # actual WOM competition roster import.
    team_id = import_player_into_team(player_id)

    # All competition-to-date gains remain eligible.
    result = database.apply_wom_metric_progress(
        123456,
        player_id,
        condition_type,
        metric,
        200
    )

    assert result["previous_gain"] == 0
    assert result["new_gain"] == 200

    assert get_wom_eligibility_progress(
        team_id,
        condition_id
    ) == 200

    # Repeating the refresh must not double-credit gains.
    repeated = database.apply_wom_metric_progress(
        123456,
        player_id,
        condition_type,
        metric,
        200
    )

    assert repeated["new_gain"] == 0

    assert get_wom_eligibility_progress(
        team_id,
        condition_id
    ) == 200


def test_wom_refresh_only_scores_assigned_competition_participants(
    monkeypatch
):
    from utils import wom_tracking

    competition_id = 123456

    eligible_name = "WOM Eligible"
    unassigned_name = "WOM No Team"
    absent_name = "WOM Absent"

    imported = database.import_wom_competition(
        competition_id,
        {
            "WOM Eligibility Team": [
                eligible_name,
                unassigned_name,
                absent_name,
            ]
        },
        "Test Evidence",
        {
            eligible_name.lower(): 10001,
            unassigned_name.lower(): 10002,
            absent_name.lower(): 10003,
        }
    )

    assert imported["imported"] is True

    eligible = db_entities.Player(
        database.get_player_by_name(eligible_name)
    )

    unassigned = db_entities.Player(
        database.get_player_by_name(unassigned_name)
    )

    absent = db_entities.Player(
        database.get_player_by_name(absent_name)
    )

    team_id = eligible.team_id

    assert team_id is not None
    assert absent.team_id == team_id

    # Reproduce a registered WOM participant who has not
    # yet received a local Bingo team assignment.
    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            "UPDATE players SET team_id = NULL "
            "WHERE player_id = %s",
            (unassigned.player_id,)
        )

        assert cursor.rowcount == 1
        conn.commit()

    _, condition_id = create_wom_scoring_tile(
        "EXPERIENCE",
        "mining"
    )

    calls = []

    def competition_details(requested_id, metric=None):
        calls.append((requested_id, metric))

        assert requested_id == competition_id
        assert metric == "mining"

        return {
            "participations": [
                {
                    "playerId": 10002,
                    "progress": {"gained": 500}
                },
                {
                    "playerId": 10001,
                    "progress": {"gained": 100}
                },
            ]
        }

    monkeypatch.setattr(
        wom_tracking.wom,
        "get_competition_details",
        competition_details
    )

    monkeypatch.setattr(
        wom_tracking.completion_notifications,
        "notify_progress_completions",
        lambda *args, **kwargs: None
    )

    result = wom_tracking.process_wom_competition()

    assert calls == [(competition_id, "mining")]

    assert result["competition_id"] == competition_id
    assert result["metrics_processed"] == 1
    assert result["players_processed"] == 1
    assert result["errors"] == []
    assert result["tiles_completed"] == []

    assert get_wom_eligibility_progress(
        team_id,
        condition_id
    ) == 100

    assert_no_wom_checkpoints(unassigned.player_id)
    assert_no_wom_checkpoints(absent.player_id)

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT player_id, last_processed_gain "
            "FROM wom_metric_state "
            "WHERE competition_id = %s",
            (competition_id,)
        )

        assert cursor.fetchall() == [
            (eligible.player_id, 100)
        ]

        cursor.execute(
            "SELECT player_id, last_processed_gain "
            "FROM wom_condition_state "
            "WHERE competition_id = %s",
            (competition_id,)
        )

        assert cursor.fetchall() == [
            (eligible.player_id, 100)
        ]



# Identity conflicts involving non-participants must
# remain visible without becoming eligible for scoring.


@pytest.mark.parametrize(
    "linked_before_conflict",
    [False, True],
    ids=["pending-identity", "linked-identity"]
)
def test_unassigned_identity_conflict_remains_reviewable_without_scoring(
    client,
    linked_before_conflict
):
    player_id = create_unassigned_player()

    create_scoring_tile()

    conflicting_name = "Conflicting Scoring Tester"

    database.add_player(
        conflicting_name,
        0,
        0,
        0,
        None,
        0
    )

    conflicting_player = db_entities.Player(
        database.get_player_by_name(conflicting_name)
    )

    assert conflicting_player.team_id is None

    bosses = (
        ("Goblin", "Man", "Spider")
        if linked_before_conflict
        else ("Goblin",)
    )

    for boss in bosses:
        original_result = send_notification(
            client,
            killcount_payload(boss)
        )

        assert event_status(
            original_result["event_id"]
        ) == "IGNORED"

    assert original_result["identity_status"] == (
        "LINKED"
        if linked_before_conflict
        else "PENDING"
    )

    # A different registered RSN claims the same Dink hash.
    payload = loot_payload()
    payload["playerName"] = conflicting_name

    conflict = send_notification(
        client,
        payload
    )

    conflict_event_id = conflict["event_id"]

    assert conflict["identity_status"] == "CONFLICT"
    assert conflict["processing_status"] == "IGNORED"

    assert event_status(conflict_event_id) == "IGNORED"

    # The identity review system must retain the original
    # observed RSN and the conflicting claimed RSN.
    review_rows = [
        row
        for row in database.get_dink_identity_review_rows()
        if row[0] == ACCOUNT_HASH
    ]

    assert len(review_rows) == 1

    review = review_rows[0]

    assert review[1] == PLAYER_NAME

    assert review[2] == (
        "LINKED"
        if linked_before_conflict
        else "CONFLICT"
    )

    assert review[9] == len(bosses)
    assert conflicting_name in review[10]

    # Ineligible events must not appear in the historical
    # scoring review queue.
    pending_review_ids = {
        row[0]
        for row in database.get_pending_dink_event_review_rows()
    }

    assert conflict_event_id not in pending_review_ids

    assert database.get_pending_dink_events_by_hash(
        ACCOUNT_HASH
    ) == []

    # Confirm ignored-event minimisation preserves the
    # metadata required for identity review.
    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT player_name, dink_account_hash, "
            "raw_payload, event_fingerprint "
            "FROM dink_events WHERE event_id = %s",
            (conflict_event_id,)
        )

        row = cursor.fetchone()

        assert row is not None
        assert row[0] == conflicting_name
        assert row[1] == ACCOUNT_HASH
        assert row[2] == {}
        assert row[3]

    assert_no_scoring()

    # Assign the legitimate player to a Bingo team.
    import_player_into_team(player_id)

    # Staff can still resolve the account identity.
    if not linked_before_conflict:
        link_result = database.manually_link_dink_identity(
            ACCOUNT_HASH,
            player_id
        )

        assert link_result["status"] == "LINKED"

    identity = database.get_dink_identity_by_hash(
        ACCOUNT_HASH
    )

    assert identity[1] == player_id
    assert identity[3] == "LINKED"

    # Even with a valid team and linked identity, the
    # ignored historical notification cannot be scored.
    with pytest.raises(
        ValueError,
        match="cannot be processed from status IGNORED"
    ):
        database.process_dink_event_progress(
            event_id=conflict_event_id,
            player_id=player_id,
            event_progress=[{
                "condition_type": "DROP",
                "trigger": DROP_NAME,
                "amount": 1
            }]
        )

    assert event_status(conflict_event_id) == "IGNORED"

    assert_no_scoring()

    # The conflicting identity information remains
    # available after manual resolution or team assignment.
    final_review = [
        row
        for row in database.get_dink_identity_review_rows()
        if row[0] == ACCOUNT_HASH
    ]

    assert len(final_review) == 1
    assert conflicting_name in final_review[0][10]
