import os
import re
import sys
from pathlib import Path

import pytest
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from main import create_app
from utils import database


@pytest.fixture(autouse=True)
def admin_user_accounts_test_database():
    if os.getenv("PGDATABASE") != "danbot_test":
        pytest.fail(
            "Admin user account tests must only run against "
            "PGDATABASE=danbot_test"
        )

    database.reset_tables()
    yield


@pytest.fixture()
def client():
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as test_client:
        yield test_client


def create_test_user(
    username,
    password,
    account_role="PLAYER"
):
    database.add_user(
        username,
        password
    )

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            '''
            UPDATE users
            SET
                email = %s,
                account_role = %s,
                is_admin = %s
            WHERE LOWER(BTRIM(username))
                = LOWER(BTRIM(%s))
            RETURNING user_id
            ''',
            (
                f"{username.casefold().replace(' ', '-')}@example.test",
                account_role,
                account_role in {
                    "ADMIN",
                    "ORGANISER"
                },
                username
            )
        )

        user_id = cursor.fetchone()[0]
        conn.commit()

    return user_id


def login_user(
    client,
    username,
    password
):
    response = client.post(
        "/login",
        data={
            "username": username,
            "password": password
        }
    )

    assert response.status_code == 302


def test_admin_home_links_to_user_accounts(
    client
):
    create_test_user(
        "Organiser User",
        "test-password",
        account_role="ORGANISER"
    )
    login_user(
        client,
        "Organiser User",
        "test-password"
    )

    response = client.get(
        "/admin/",
        follow_redirects=True
    )

    html = response.get_data(
        as_text=True
    )

    assert response.status_code == 200
    assert "Admin Dashboard" in html
    assert "User Accounts" in html
    assert "/admin/user_accounts" in html


def test_organiser_can_promote_player_to_admin(
    client
):
    create_test_user(
        "Organiser User",
        "test-password",
        account_role="ORGANISER"
    )
    player_user_id = create_test_user(
        "Player User",
        "test-password",
        account_role="PLAYER"
    )

    login_user(
        client,
        "Organiser User",
        "test-password"
    )

    response = client.post(
        "/admin/user_accounts",
        data={
            "user_id": str(player_user_id),
            "account_role": "ADMIN"
        },
        follow_redirects=True
    )

    html = response.get_data(
        as_text=True
    )
    updated_user = database.get_user_by_username(
        "Player User"
    )

    assert response.status_code == 200
    assert "Updated Player User to ADMIN." in html
    assert updated_user.account_role == "ADMIN"
    assert updated_user.is_admin


def test_admin_cannot_manage_user_accounts(
    client
):
    create_test_user(
        "Admin User",
        "test-password",
        account_role="ADMIN"
    )

    login_user(
        client,
        "Admin User",
        "test-password"
    )

    response = client.get(
        "/admin/user_accounts"
    )

    assert response.status_code == 403


def test_organiser_cannot_demote_self(
    client
):
    organiser_user_id = create_test_user(
        "Organiser User",
        "test-password",
        account_role="ORGANISER"
    )

    login_user(
        client,
        "Organiser User",
        "test-password"
    )

    response = client.post(
        "/admin/user_accounts",
        data={
            "user_id": str(organiser_user_id),
            "account_role": "PLAYER"
        },
        follow_redirects=True
    )

    html = response.get_data(
        as_text=True
    )
    organiser_user = database.get_user_by_username(
        "Organiser User"
    )

    assert response.status_code == 200
    assert "You cannot remove your own organiser access." in html
    assert organiser_user.account_role == "ORGANISER"
    assert organiser_user.is_organiser


def test_organiser_can_reset_player_password(
    client
):
    create_test_user(
        "Organiser User",
        "test-password",
        account_role="ORGANISER"
    )
    player_user_id = create_test_user(
        "Player User",
        "old-password",
        account_role="PLAYER"
    )

    login_user(
        client,
        "Organiser User",
        "test-password"
    )

    response = client.post(
        "/admin/user_accounts",
        data={
            "action": "reset_password",
            "user_id": str(player_user_id),
            "confirmation_username": "Player User"
        },
        follow_redirects=True
    )

    html = response.get_data(
        as_text=True
    )

    temporary_password_match = re.search(
        r"Temporary password: ([A-Za-z0-9_-]+)",
        html
    )
    updated_user = database.get_user_by_username(
        "Player User"
    )

    assert response.status_code == 200
    assert "Reset password for Player User." in html
    assert temporary_password_match
    assert not database.check_password(
        updated_user.password,
        "old-password"
    )
    assert database.check_password(
        updated_user.password,
        temporary_password_match.group(1)
    )


def test_organiser_password_reset_requires_exact_username(
    client
):
    create_test_user(
        "Organiser User",
        "test-password",
        account_role="ORGANISER"
    )
    player_user_id = create_test_user(
        "Player User",
        "old-password",
        account_role="PLAYER"
    )

    login_user(
        client,
        "Organiser User",
        "test-password"
    )

    response = client.post(
        "/admin/user_accounts",
        data={
            "action": "reset_password",
            "user_id": str(player_user_id),
            "confirmation_username": "player user"
        },
        follow_redirects=True
    )

    html = response.get_data(
        as_text=True
    )
    updated_user = database.get_user_by_username(
        "Player User"
    )

    assert response.status_code == 200
    assert "Type Player User exactly to reset this password." in html
    assert database.check_password(
        updated_user.password,
        "old-password"
    )



def test_identity_reset_boundaries_survive_schema_setup():
    database.add_player(
        "Reset Boundary Tester",
        0,
        0,
        0,
        None,
        0
    )

    player_id = database.get_player_by_name(
        "Reset Boundary Tester"
    )[0]

    test_hash = "identity-reset-schema-test-hash"

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT COUNT(*) FROM player_identity_resets"
        )
        assert cursor.fetchone()[0] == 0

        cursor.execute(
            "SELECT COUNT(*) FROM dink_identity_resets"
        )
        assert cursor.fetchone()[0] == 0

        cursor.execute(
            """
            INSERT INTO player_identity_resets (
                player_id,
                reset_at
            )
            VALUES (%s, CURRENT_TIMESTAMP)
            RETURNING reset_at
            """,
            (player_id,)
        )
        player_reset_at = cursor.fetchone()[0]

        cursor.execute(
            """
            INSERT INTO dink_identity_resets (
                dink_account_hash,
                reset_at
            )
            VALUES (%s, CURRENT_TIMESTAMP)
            RETURNING reset_at
            """,
            (test_hash,)
        )
        dink_reset_at = cursor.fetchone()[0]

        conn.commit()

    database.ensure_schema()

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT reset_at
            FROM player_identity_resets
            WHERE player_id = %s
            """,
            (player_id,)
        )
        assert cursor.fetchone() == (player_reset_at,)

        cursor.execute(
            """
            SELECT reset_at
            FROM dink_identity_resets
            WHERE dink_account_hash = %s
            """,
            (test_hash,)
        )
        assert cursor.fetchone() == (dink_reset_at,)

    assert database.get_player_by_id(player_id) is not None



def _create_unlink_test_character():
    user_id = create_test_user(
        "Unlink Test User",
        "test-password"
    )

    database.add_team(
        "Unlink Test Team",
        0,
        ""
    )

    from utils import db_entities

    team_id = db_entities.Team(
        database.get_team_by_name("Unlink Test Team")
    ).team_id

    database.add_player(
        "Unlink Tester",
        2,
        500,
        0,
        team_id,
        1
    )

    player_id = database.get_player_by_name(
        "Unlink Tester"
    )[0]

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE players
            SET
                wom_player_id = 123456,
                discord_user_id = 987654,
                discord_display_name = 'Test Display',
                discord_username = 'test-discord'
            WHERE player_id = %s
            """,
            (player_id,)
        )

        cursor.execute(
            """
            UPDATE users
            SET player_id = %s
            WHERE user_id = %s
            """,
            (player_id, user_id)
        )

        cursor.execute(
            """
            INSERT INTO dink_identities (
                dink_account_hash,
                player_id,
                observed_rsn,
                status,
                linked_at
            )
            VALUES
                (
                    'unlink-linked-hash',
                    %s,
                    'Unlink Tester',
                    'LINKED',
                    CURRENT_TIMESTAMP
                ),
                (
                    'unlink-pending-hash',
                    NULL,
                    'unlink tester',
                    'PENDING',
                    NULL
                ),
                (
                    'unlink-conflict-hash',
                    %s,
                    'Conflicting Name',
                    'CONFLICT',
                    NULL
                )
            """,
            (player_id, player_id)
        )

        cursor.execute(
            """
            INSERT INTO dashboard_link_codes (
                user_id,
                code_hash,
                expires_at
            )
            VALUES (
                %s,
                'unlink-old-code',
                CURRENT_TIMESTAMP + INTERVAL '10 minutes'
            )
            """,
            (user_id,)
        )

        conn.commit()

    return user_id, player_id


def test_full_character_unlink_preserves_records():
    user_id, player_id = _create_unlink_test_character()

    other_user_id = create_test_user(
        "Other Test User",
        "other-password"
    )

    database.add_player(
        "Other Tester",
        0,
        0,
        0,
        None,
        0
    )

    other_player_id = database.get_player_by_name(
        "Other Tester"
    )[0]

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            UPDATE users
            SET player_id = %s
            WHERE user_id = %s
            """,
            (other_player_id, other_user_id)
        )

        cursor.execute(
            """
            UPDATE players
            SET discord_user_id = 123987
            WHERE player_id = %s
            """,
            (other_player_id,)
        )

        cursor.execute(
            """
            INSERT INTO dink_identities (
                dink_account_hash,
                player_id,
                observed_rsn,
                status,
                linked_at
            )
            VALUES (
                'unrelated-hash',
                %s,
                'Other Tester',
                'LINKED',
                CURRENT_TIMESTAMP
            )
            """,
            (other_player_id,)
        )

        cursor.execute(
            """
            INSERT INTO dashboard_link_codes (
                user_id,
                code_hash,
                expires_at
            )
            VALUES (
                %s,
                'other-code',
                CURRENT_TIMESTAMP + INTERVAL '10 minutes'
            )
            """,
            (other_user_id,)
        )

        cursor.execute(
            """
            INSERT INTO dink_events (
                event_fingerprint,
                dink_account_hash,
                player_name,
                player_id,
                event_type,
                raw_payload,
                status
            )
            VALUES
                (
                    'unlink-old-processed-event',
                    'unlink-linked-hash',
                    'Unlink Tester',
                    %s,
                    'KILL_COUNT',
                    '{}'::jsonb,
                    'PROCESSED'
                ),
                (
                    'unlink-old-pending-event',
                    'unlink-pending-hash',
                    'Unlink Tester',
                    NULL,
                    'KILL_COUNT',
                    '{}'::jsonb,
                    'PENDING_IDENTITY'
                )
            """,
            (player_id,)
        )

        cursor.execute(
            "SELECT * FROM dink_events ORDER BY event_id"
        )
        historical_events = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                player_name,
                deaths,
                gp_gained,
                tiles_completed,
                team_id,
                pet_count,
                player_points,
                wom_player_id
            FROM players
            WHERE player_id = %s
            """,
            (player_id,)
        )
        preserved_player_data = cursor.fetchone()

        cursor.execute(
            """
            SELECT username, email, password, account_role, is_admin
            FROM users
            WHERE user_id = %s
            """,
            (user_id,)
        )
        preserved_user_data = cursor.fetchone()

        conn.commit()

    result = database.unlink_dashboard_character(
        user_id,
        player_id
    )

    assert result["user_id"] == user_id
    assert result["player_id"] == player_id
    assert result["player_name"] == "Unlink Tester"
    assert result["removed_identities"] == 2
    assert result["preserved_conflicts"] == 1

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                player_name,
                deaths,
                gp_gained,
                tiles_completed,
                team_id,
                pet_count,
                player_points,
                wom_player_id
            FROM players
            WHERE player_id = %s
            """,
            (player_id,)
        )
        assert cursor.fetchone() == preserved_player_data

        cursor.execute(
            """
            SELECT
                discord_user_id,
                discord_display_name,
                discord_username
            FROM players
            WHERE player_id = %s
            """,
            (player_id,)
        )
        assert cursor.fetchone() == (None, None, None)

        cursor.execute(
            """
            SELECT username, email, password, account_role, is_admin
            FROM users
            WHERE user_id = %s
            """,
            (user_id,)
        )
        assert cursor.fetchone() == preserved_user_data

        cursor.execute(
            "SELECT player_id FROM users WHERE user_id = %s",
            (user_id,)
        )
        assert cursor.fetchone() == (None,)

        cursor.execute(
            "SELECT player_id FROM users WHERE user_id = %s",
            (other_user_id,)
        )
        assert cursor.fetchone() == (other_player_id,)

        cursor.execute(
            """
            SELECT discord_user_id
            FROM players
            WHERE player_id = %s
            """,
            (other_player_id,)
        )
        assert cursor.fetchone() == (123987,)

        cursor.execute(
            """
            SELECT player_id, status, linked_at
            FROM dink_identities
            WHERE dink_account_hash = 'unlink-conflict-hash'
            """
        )
        assert cursor.fetchone() == (None, "CONFLICT", None)

        cursor.execute(
            """
            SELECT dink_account_hash, player_id, status
            FROM dink_identities
            WHERE dink_account_hash != 'unlink-conflict-hash'
            """
        )
        assert cursor.fetchall() == [
            ("unrelated-hash", other_player_id, "LINKED")
        ]

        cursor.execute(
            """
            SELECT user_id
            FROM dashboard_link_codes
            ORDER BY user_id
            """
        )
        assert cursor.fetchall() == [(other_user_id,)]

        cursor.execute(
            """
            SELECT player_id, reset_at
            FROM player_identity_resets
            """
        )
        assert cursor.fetchall() == [
            (player_id, result["reset_at"])
        ]

        cursor.execute(
            """
            SELECT dink_account_hash, reset_at
            FROM dink_identity_resets
            ORDER BY dink_account_hash
            """
        )
        assert cursor.fetchall() == [
            ("unlink-conflict-hash", result["reset_at"]),
            ("unlink-linked-hash", result["reset_at"]),
            ("unlink-pending-hash", result["reset_at"])
        ]

        cursor.execute(
            "SELECT * FROM dink_events ORDER BY event_id"
        )
        assert cursor.fetchall() == historical_events


def test_full_character_unlink_blocks_active_event(monkeypatch):
    user_id, player_id = _create_unlink_test_character()

    monkeypatch.setenv("TRACKING", "FALSE")

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO bingo_config (
                config_id,
                wom_competition_id,
                wom_competition_starts_at,
                wom_competition_ends_at
            )
            VALUES (
                1,
                123456,
                CURRENT_TIMESTAMP - INTERVAL '1 hour',
                CURRENT_TIMESTAMP + INTERVAL '1 hour'
            )
            ON CONFLICT (config_id)
            DO UPDATE SET
                wom_competition_id =
                    EXCLUDED.wom_competition_id,
                wom_competition_starts_at =
                    EXCLUDED.wom_competition_starts_at,
                wom_competition_ends_at =
                    EXCLUDED.wom_competition_ends_at
            """
        )
        conn.commit()

    with pytest.raises(ValueError, match="active Bingo event"):
        database.unlink_dashboard_character(
            user_id,
            player_id
        )

    assert database.get_user_by_id(user_id).player_id == player_id
    assert database.get_player_by_discord_user_id(987654) is not None

    identity = database.get_dink_identity_by_hash(
        "unlink-linked-hash"
    )

    assert identity[1] == player_id
    assert identity[3] == "LINKED"

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT COUNT(*) FROM player_identity_resets"
        )
        assert cursor.fetchone()[0] == 0

        cursor.execute(
            "SELECT COUNT(*) FROM dink_identity_resets"
        )
        assert cursor.fetchone()[0] == 0

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM dashboard_link_codes
            WHERE user_id = %s
            """,
            (user_id,)
        )
        assert cursor.fetchone()[0] == 1


def test_full_character_unlink_rejects_stale_association():
    user_id, player_id = _create_unlink_test_character()

    with pytest.raises(ValueError, match="linked character has changed"):
        database.unlink_dashboard_character(
            user_id,
            player_id + 1000
        )

    assert database.get_user_by_id(user_id).player_id == player_id
    assert database.get_player_by_discord_user_id(987654) is not None

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM player_identity_resets"
        )
        assert cursor.fetchone()[0] == 0


def test_full_character_unlink_repeated_request_is_safe():
    user_id, player_id = _create_unlink_test_character()

    result = database.unlink_dashboard_character(
        user_id,
        player_id
    )

    with pytest.raises(ValueError, match="already unlinked"):
        database.unlink_dashboard_character(
            user_id,
            player_id
        )

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT player_id, reset_at
            FROM player_identity_resets
            """
        )

        assert cursor.fetchall() == [
            (player_id, result["reset_at"])
        ]

    assert database.get_user_by_id(user_id).player_id is None
    assert database.get_player_by_id(player_id) is not None


def test_full_character_unlink_rejects_incomplete_event_timing():
    user_id, player_id = _create_unlink_test_character()

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO bingo_config (
                config_id,
                wom_competition_id,
                wom_competition_starts_at,
                wom_competition_ends_at
            )
            VALUES (1, 123456, NULL, NULL)
            ON CONFLICT (config_id)
            DO UPDATE SET
                wom_competition_id = 123456,
                wom_competition_starts_at = NULL,
                wom_competition_ends_at = NULL
            """
        )

        conn.commit()

    with pytest.raises(ValueError, match="timing is incomplete"):
        database.unlink_dashboard_character(
            user_id,
            player_id
        )

    assert database.get_user_by_id(user_id).player_id == player_id
    assert database.get_player_by_discord_user_id(987654) is not None



def test_unlinked_character_can_use_fresh_dashboard_link_code():
    import hashlib

    user_id, player_id = _create_unlink_test_character()
    old_code = "AAAA-BBBB-CCCC"

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE dashboard_link_codes
            SET code_hash = %s
            WHERE user_id = %s
            """,
            (
                hashlib.sha256(old_code.encode("utf-8")).hexdigest(),
                user_id
            )
        )
        conn.commit()

    with pytest.raises(ValueError, match="already linked"):
        database.create_dashboard_link_code(user_id)

    database.unlink_dashboard_character(user_id, player_id)

    # Simulate the existing registration helper being used
    # to register the character again through Discord.
    database.link_player_to_discord(
        player_id,
        987654,
        "Registered Again",
        "registered-again"
    )

    assert database.get_player_by_discord_user_id(987654) is not None

    with pytest.raises(ValueError, match="invalid or has expired"):
        database.redeem_dashboard_link_code(987654, old_code)

    fresh_code = database.create_dashboard_link_code(user_id)

    linked = database.redeem_dashboard_link_code(
        987654,
        fresh_code
    )

    assert linked["user_id"] == user_id
    assert linked["player_id"] == player_id
    assert database.get_user_by_id(user_id).player_id == player_id

    with pytest.raises(ValueError, match="invalid or has expired"):
        database.redeem_dashboard_link_code(987654, fresh_code)

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM dashboard_link_codes
            WHERE user_id = %s
            """,
            (user_id,)
        )
        assert cursor.fetchone()[0] == 0


def test_replaced_dashboard_link_code_cannot_be_redeemed():
    user_id, player_id = _create_unlink_test_character()

    database.unlink_dashboard_character(user_id, player_id)

    database.link_player_to_discord(
        player_id,
        987654,
        "Registered Again",
        "registered-again"
    )

    first_code = database.create_dashboard_link_code(user_id)
    second_code = database.create_dashboard_link_code(user_id)

    assert first_code != second_code

    with pytest.raises(ValueError, match="invalid or has expired"):
        database.redeem_dashboard_link_code(987654, first_code)

    assert database.get_user_by_id(user_id).player_id is None

    result = database.redeem_dashboard_link_code(
        987654,
        second_code
    )

    assert result["player_id"] == player_id
    assert database.get_user_by_id(user_id).player_id == player_id



@pytest.mark.parametrize(
    "account_hash",
    [
        pytest.param("unlink-linked-hash", id="revoked-hash"),
        pytest.param("previously-unseen-hash", id="character-boundary"),
    ]
)
def test_unlink_blocks_in_flight_dink_event(account_hash):
    user_id, player_id = _create_unlink_test_character()

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO dink_events (
                event_fingerprint,
                dink_account_hash,
                player_name,
                player_id,
                event_type,
                raw_payload,
                status,
                received_at
            )
            VALUES (
                'in-flight-reset-event',
                %s,
                'Unlink Tester',
                %s,
                'KILL_COUNT',
                '{}'::jsonb,
                'RECEIVED',
                CURRENT_TIMESTAMP - INTERVAL '1 minute'
            )
            RETURNING event_id
            """,
            (account_hash, player_id)
        )
        event_id = cursor.fetchone()[0]

        cursor.execute(
            "SELECT * FROM dink_events WHERE event_id = %s",
            (event_id,)
        )
        original_event = cursor.fetchone()
        conn.commit()

    database.unlink_dashboard_character(user_id, player_id)

    assert database.record_pending_dink_identity(
        account_hash,
        "Unlink Tester",
        event_id=event_id
    ) == "PENDING"

    assert database.get_dink_identity_by_hash(account_hash) is None

    result = database.try_link_dink_identity(
        account_hash,
        "Unlink Tester",
        event_id=event_id
    )

    assert result == {
        "status": "PENDING",
        "observations": 0,
        "player_id": None
    }

    assert database.update_dink_event_identity(
        event_id,
        player_id,
        "RECEIVED"
    ) is False

    with pytest.raises(
        database.DinkIdentityResetError,
        match="predates an identity verification reset"
    ):
        database.process_dink_event_progress(
            event_id,
            player_id,
            []
        )

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM dink_events WHERE event_id = %s",
            (event_id,)
        )
        assert cursor.fetchone() == original_event

        cursor.execute(
            """
            INSERT INTO dink_events (
                event_fingerprint,
                dink_account_hash,
                player_name,
                event_type,
                raw_payload,
                status
            )
            VALUES (
                'fresh-reset-event',
                %s,
                'Unlink Tester',
                'KILL_COUNT',
                '{}'::jsonb,
                'PENDING_IDENTITY'
            )
            RETURNING event_id
            """,
            (account_hash,)
        )
        fresh_event_id = cursor.fetchone()[0]
        conn.commit()

    assert database.record_pending_dink_identity(
        account_hash,
        "Unlink Tester",
        event_id=fresh_event_id
    ) == "PENDING"

    result = database.try_link_dink_identity(
        account_hash,
        "Unlink Tester",
        event_id=fresh_event_id
    )

    assert result == {
        "status": "PENDING",
        "observations": 1,
        "player_id": None
    }


def test_dink_identity_transaction_lock_modes():
    with database.connect() as first:
        with database.connect() as second:
            first_cursor = first.cursor()
            second_cursor = second.cursor()

            database._lock_dink_identity_transaction(
                first_cursor
            )

            second_cursor.execute(
                "SELECT pg_try_advisory_xact_lock_shared(281151, 1)"
            )
            assert second_cursor.fetchone()[0] is True

            second.rollback()

            second_cursor.execute(
                "SELECT pg_try_advisory_xact_lock(281151, 1)"
            )
            assert second_cursor.fetchone()[0] is False

            first.rollback()
            second.rollback()

            database._lock_dink_identity_transaction(
                first_cursor,
                exclusive=True
            )

            second_cursor.execute(
                "SELECT pg_try_advisory_xact_lock_shared(281151, 1)"
            )
            assert second_cursor.fetchone()[0] is False

            first.rollback()
            second.rollback()

            second_cursor.execute(
                "SELECT pg_try_advisory_xact_lock_shared(281151, 1)"
            )
            assert second_cursor.fetchone()[0] is True

            second.rollback()



@pytest.mark.parametrize(
    "interrupted_operation",
    [
        pytest.param("linked-update", id="linked-update"),
        pytest.param("pending-record", id="pending-record"),
        pytest.param("pending-link", id="pending-link"),
    ]
)
def test_dink_ingestion_handles_intervening_unlink(
    monkeypatch,
    interrupted_operation
):
    from routes import dink

    user_id, player_id = _create_unlink_test_character()

    account_hash = (
        "unlink-linked-hash"
        if interrupted_operation == "linked-update"
        else "route-reset-unseen-hash"
    )

    calls = []
    original_events = []

    def unlink_before_operation(event_id):
        assert event_id is not None

        with database.connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM dink_events WHERE event_id = %s",
                (event_id,)
            )
            original_events.append(cursor.fetchone())

        assert original_events[-1] is not None

        database.unlink_dashboard_character(
            user_id,
            player_id
        )
        calls.append(event_id)

    if interrupted_operation == "linked-update":
        original = database.update_dink_event_identity

        def interrupted_update(event_id, player_id, status):
            unlink_before_operation(event_id)
            return original(event_id, player_id, status)

        monkeypatch.setattr(
            database,
            "update_dink_event_identity",
            interrupted_update
        )

    elif interrupted_operation == "pending-record":
        original = database.record_pending_dink_identity

        def interrupted_record(*args, **kwargs):
            unlink_before_operation(kwargs["event_id"])
            return original(*args, **kwargs)

        monkeypatch.setattr(
            database,
            "record_pending_dink_identity",
            interrupted_record
        )

    else:
        original = database.try_link_dink_identity

        def interrupted_link(*args, **kwargs):
            unlink_before_operation(kwargs["event_id"])
            return original(*args, **kwargs)

        monkeypatch.setattr(
            database,
            "try_link_dink_identity",
            interrupted_link
        )

    result = dink.ingest_dink_event({
        "playerName": "Unlink Tester",
        "dinkAccountHash": account_hash,
        "type": "KILL_COUNT",
        "extra": {
            "boss": "Goblin",
            "killCount": 1
        }
    })

    assert len(calls) == 1
    assert result["event_id"] == calls[0]
    assert result["status"] == "PENDING"
    assert result["player_id"] is None
    assert result["observations"] is None
    assert result["scoring_ignored"] is False

    assert database.get_dink_identity_by_hash(
        account_hash
    ) is None

    assert database.count_dink_identity_observations(
        account_hash,
        "Unlink Tester"
    ) == 0

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM dink_events WHERE event_id = %s",
            (calls[0],)
        )
        assert cursor.fetchone() == original_events[0]


def test_dink_pending_replay_handles_intervening_unlink(
    monkeypatch
):
    from routes import dink

    user_id, player_id = _create_unlink_test_character()
    account_hash = "unlink-linked-hash"

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO dink_events (
                event_fingerprint,
                dink_account_hash,
                player_name,
                event_type,
                raw_payload,
                status,
                received_at
            )
            VALUES (
                'interrupted-replay-reset-event',
                %s,
                'Unlink Tester',
                'KILL_COUNT',
                '{}'::jsonb,
                'PENDING_IDENTITY',
                CURRENT_TIMESTAMP - INTERVAL '1 minute'
            )
            RETURNING event_id
            """,
            (account_hash,)
        )

        event_id = cursor.fetchone()[0]

        cursor.execute(
            "SELECT * FROM dink_events WHERE event_id = %s",
            (event_id,)
        )
        original_event = cursor.fetchone()
        conn.commit()

    original_selection = (
        database.get_pending_dink_events_by_hash
    )
    selected = []

    def select_then_unlink(dink_account_hash):
        events = original_selection(dink_account_hash)
        selected.extend(event[0] for event in events)

        assert event_id in selected

        database.unlink_dashboard_character(
            user_id,
            player_id
        )
        return events

    monkeypatch.setattr(
        database,
        "get_pending_dink_events_by_hash",
        select_then_unlink
    )

    monkeypatch.setattr(
        dink,
        "get_dink_event_progress",
        lambda payload: []
    )

    monkeypatch.setattr(
        dink.completion_notifications,
        "notify_progress_completions",
        lambda *args: pytest.fail(
            "A stale replay must not issue completion notifications."
        )
    )

    monkeypatch.setattr(
        dink,
        "cleanup_ignored_dink_event",
        lambda *args: pytest.fail(
            "A stale replay must not clean up historical evidence."
        )
    )

    result = dink.process_pending_dink_events(
        account_hash,
        player_id
    )

    assert event_id in selected
    assert result == []

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM dink_events WHERE event_id = %s",
            (event_id,)
        )
        assert cursor.fetchone() == original_event


def test_dink_http_processing_handles_intervening_unlink(
    client,
    monkeypatch
):
    from flask import url_for
    from routes import dink

    user_id, player_id = _create_unlink_test_character()
    account_hash = "unlink-linked-hash"

    secret = "clanbeacon-http-reset-regression-test-secret"

    monkeypatch.setenv("DINK_INGEST_SECRET", secret)

    monkeypatch.setattr(
        dink,
        "is_dink_tracking_active",
        lambda: True
    )

    endpoints = {
        rule.endpoint
        for rule in client.application.url_map.iter_rules()
        if rule.endpoint.endswith(".handle_request")
        and "provided_secret" in rule.arguments
        and "POST" in rule.methods
    }

    assert len(endpoints) == 1

    with client.application.test_request_context():
        endpoint = url_for(
            next(iter(endpoints)),
            provided_secret=secret
        )

    original_processing = (
        database.process_dink_event_progress
    )

    interrupted = []
    original_events = []
    reset_refusals = []

    def process_after_unlink(
        event_id,
        player_id,
        event_progress,
        **kwargs
    ):
        with database.connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT *
                FROM dink_events
                WHERE event_id = %s
                """,
                (event_id,)
            )
            original_events.append(cursor.fetchone())

        assert original_events[-1] is not None

        database.unlink_dashboard_character(
            user_id,
            player_id
        )

        interrupted.append(event_id)

        try:
            return original_processing(
                event_id=event_id,
                player_id=player_id,
                event_progress=event_progress,
                **kwargs
            )
        except database.DinkIdentityResetError:
            reset_refusals.append(event_id)
            raise

    monkeypatch.setattr(
        database,
        "process_dink_event_progress",
        process_after_unlink
    )

    monkeypatch.setattr(
        dink.completion_notifications,
        "notify_progress_completions",
        lambda *args: pytest.fail(
            "Interrupted HTTP processing must not notify completions."
        )
    )

    monkeypatch.setattr(
        dink,
        "cleanup_ignored_dink_event",
        lambda *args: pytest.fail(
            "Interrupted HTTP processing must preserve evidence."
        )
    )

    response = client.post(
        endpoint,
        json={
            "playerName": "Unlink Tester",
            "dinkAccountHash": account_hash,
            "type": "KILL_COUNT",
            "extra": {
                "boss": "Goblin",
                "killCount": 1
            }
        }
    )

    assert response.status_code == 200

    result = response.get_json()

    assert len(interrupted) == 1
    assert reset_refusals == interrupted
    assert result["event_id"] == interrupted[0]
    assert result["message"] == "Dink event received"
    assert result["identity_status"] == "PENDING"
    assert result["observations"] is None
    assert result["processing_status"] is None

    assert database.get_user_by_id(user_id).player_id is None

    assert database.get_dink_identity_by_hash(
        account_hash
    ) is None

    assert database.count_dink_identity_observations(
        account_hash,
        "Unlink Tester"
    ) == 0

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT *
            FROM dink_events
            WHERE event_id = %s
            """,
            (interrupted[0],)
        )

        assert cursor.fetchone() == original_events[0]




def _unlink_accounts_url(client):
    from flask import url_for

    with client.application.test_request_context():
        return url_for("admin_routes.user_accounts")


def _read_unlink_form(response, user_id):
    from html.parser import HTMLParser

    class FormParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.current = None
            self.forms = []

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)

            if tag == "form":
                classes = attrs.get("class", "").split()

                if "osrs-user-unlink-form" in classes:
                    self.current = {}
                else:
                    self.current = None

            elif tag == "input" and self.current is not None:
                if "name" in attrs:
                    self.current[attrs["name"]] = attrs.get("value", "")

        def handle_endtag(self, tag):
            if tag == "form" and self.current is not None:
                self.forms.append(self.current)
                self.current = None

    parser = FormParser()
    parser.feed(response.get_data(as_text=True))

    matches = [
        form for form in parser.forms
        if form.get("user_id") == str(user_id)
    ]

    assert len(matches) <= 1
    return matches[0] if matches else None


def _prepare_organiser_unlink_form(client):
    user_id, player_id = _create_unlink_test_character()

    create_test_user(
        "Unlink Organiser",
        "organiser-test-password",
        "ORGANISER"
    )

    login_user(
        client,
        "Unlink Organiser",
        "organiser-test-password"
    )

    url = _unlink_accounts_url(client)
    response = client.get(url)

    assert response.status_code == 200

    form = _read_unlink_form(response, user_id)

    assert form is not None
    assert form["action"] == "unlink_character"
    assert form["unlink_token"]

    form["confirmation_username"] = (
        database.get_user_by_id(user_id).username
    )

    return url, form, user_id, player_id


def test_organiser_can_unlink_character_from_dashboard(client):
    url, form, user_id, player_id = (
        _prepare_organiser_unlink_form(client)
    )

    response = client.post(url, data=form)
    assert response.status_code == 302

    assert database.get_user_by_id(user_id).player_id is None
    assert database.get_player_by_id(player_id) is not None
    assert database.get_player_by_discord_user_id(987654) is None
    assert database.get_dink_identity_by_hash("unlink-linked-hash") is None
    assert database.get_dink_identity_by_hash("unlink-pending-hash") is None

    response = client.get(url)
    assert response.status_code == 200
    assert _read_unlink_form(response, user_id) is None


@pytest.mark.parametrize(
    "failure",
    [
        pytest.param("missing-token", id="missing-token"),
        pytest.param("tampered-token", id="tampered-token"),
        pytest.param("wrong-username", id="wrong-username"),
        pytest.param("wrong-target", id="wrong-target"),
        pytest.param("different-session", id="different-session"),
    ]
)
def test_dashboard_unlink_rejects_invalid_confirmation(
    client, failure
):
    url, form, user_id, player_id = (
        _prepare_organiser_unlink_form(client)
    )

    expected_status = 400

    if failure == "missing-token":
        form.pop("unlink_token")

    elif failure == "tampered-token":
        form["unlink_token"] = "invalid-signature"

    elif failure == "wrong-username":
        form["confirmation_username"] = "Incorrect Username"
        expected_status = 302

    elif failure == "wrong-target":
        form["user_id"] = str(
            create_test_user("Different User", "different-password")
        )

    else:
        with client.session_transaction() as session:
            session.pop("character_unlink_nonce", None)

        assert client.get(url).status_code == 200

    response = client.post(url, data=form)

    assert response.status_code == expected_status
    assert database.get_user_by_id(user_id).player_id == player_id
    assert database.get_player_by_discord_user_id(987654) is not None
    assert database.get_dink_identity_by_hash("unlink-linked-hash") is not None


@pytest.mark.parametrize("account_role", ["ADMIN", "PLAYER"])
def test_non_organiser_cannot_unlink_character(client, account_role):
    user_id, player_id = _create_unlink_test_character()

    create_test_user(
        "Unauthorised User",
        "unauthorised-password",
        account_role
    )

    login_user(
        client,
        "Unauthorised User",
        "unauthorised-password"
    )

    response = client.post(
        _unlink_accounts_url(client),
        data={
            "action": "unlink_character",
            "user_id": str(user_id),
            "unlink_token": "invalid",
            "confirmation_username": (
                database.get_user_by_id(user_id).username
            )
        }
    )

    assert response.status_code == 403
    assert database.get_user_by_id(user_id).player_id == player_id


def test_dashboard_unlink_rejects_stale_same_character_form(client):
    url, old_form, user_id, player_id = (
        _prepare_organiser_unlink_form(client)
    )

    database.unlink_dashboard_character(user_id, player_id)

    assert database.link_player_to_discord(
        player_id, 987654, "Registered Again", "registered-again"
    )

    code = database.create_dashboard_link_code(user_id)
    database.redeem_dashboard_link_code(987654, code)

    response = client.post(url, data=old_form)
    assert response.status_code == 302

    assert database.get_user_by_id(user_id).player_id == player_id
    assert database.get_player_by_discord_user_id(987654) is not None

    response = client.get(url)
    fresh_form = _read_unlink_form(response, user_id)

    assert fresh_form is not None
    assert fresh_form["unlink_token"] != old_form["unlink_token"]

    fresh_form["confirmation_username"] = (
        database.get_user_by_id(user_id).username
    )

    response = client.post(url, data=fresh_form)
    assert response.status_code == 302
    assert database.get_user_by_id(user_id).player_id is None


def test_dashboard_unlink_unavailable_during_active_event(
    client, monkeypatch
):
    url, form, user_id, player_id = (
        _prepare_organiser_unlink_form(client)
    )

    monkeypatch.setenv("TRACKING", "FALSE")

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO bingo_config (
                config_id,
                wom_competition_id,
                wom_competition_starts_at,
                wom_competition_ends_at
            )
            VALUES (
                1,
                123456,
                CURRENT_TIMESTAMP - INTERVAL '1 hour',
                CURRENT_TIMESTAMP + INTERVAL '1 hour'
            )
            ON CONFLICT (config_id)
            DO UPDATE SET
                wom_competition_id =
                    EXCLUDED.wom_competition_id,
                wom_competition_starts_at =
                    EXCLUDED.wom_competition_starts_at,
                wom_competition_ends_at =
                    EXCLUDED.wom_competition_ends_at
            """
        )

        assert cursor.rowcount == 1
        conn.commit()

    response = client.get(url)

    assert response.status_code == 200
    assert _read_unlink_form(response, user_id) is None

    # A valid form obtained before the event must also be refused.
    response = client.post(url, data=form)
    assert response.status_code == 302

    assert database.get_user_by_id(user_id).player_id == player_id
    assert database.get_player_by_discord_user_id(987654) is not None


@pytest.mark.parametrize(
    "unlink_first",
    [
        pytest.param(True, id="unlink-lock-first"),
        pytest.param(False, id="processing-lock-first"),
    ]
)
def test_unlink_and_dink_processing_serialize_concurrently(
    monkeypatch,
    unlink_first
):
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor

    user_id, player_id = _create_unlink_test_character()
    account_hash = "unlink-linked-hash"

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO dink_events (
                event_fingerprint,
                dink_account_hash,
                player_name,
                player_id,
                event_type,
                raw_payload,
                status,
                received_at
            )
            VALUES (
                'concurrent-unlink-processing-event',
                %s,
                'Unlink Tester',
                %s,
                'KILL_COUNT',
                '{}'::jsonb,
                'RECEIVED',
                CURRENT_TIMESTAMP - INTERVAL '1 minute'
            )
            RETURNING event_id
            """,
            (account_hash, player_id)
        )

        event_id = cursor.fetchone()[0]

        cursor.execute(
            "SELECT * FROM dink_events WHERE event_id = %s",
            (event_id,)
        )

        original_event = cursor.fetchone()
        conn.commit()

    original_lock = database._lock_dink_identity_transaction

    holder_acquired = threading.Event()
    release_holder = threading.Event()
    waiter_started = threading.Event()

    backend_pids = {}

    def controlled_lock(cursor, *, exclusive=False):
        is_holder = exclusive == unlink_first

        cursor.execute("SELECT pg_backend_pid()")
        backend_pid = cursor.fetchone()[0]

        if is_holder:
            backend_pids["holder"] = backend_pid

            original_lock(cursor, exclusive=exclusive)
            holder_acquired.set()

            assert release_holder.wait(timeout=15), (
                "Timed out waiting to release the first transaction."
            )

        else:
            backend_pids["waiter"] = backend_pid
            waiter_started.set()

            original_lock(cursor, exclusive=exclusive)

    monkeypatch.setattr(
        database,
        "_lock_dink_identity_transaction",
        controlled_lock
    )

    def perform_unlink():
        return database.unlink_dashboard_character(
            user_id,
            player_id
        )

    def perform_processing():
        try:
            return database.process_dink_event_progress(
                event_id,
                player_id,
                []
            )
        except database.DinkIdentityResetError:
            return {"status": "RESET_REFUSED"}

    first_operation = (
        perform_unlink if unlink_first else perform_processing
    )

    second_operation = (
        perform_processing if unlink_first else perform_unlink
    )

    observed_wait = False

    with ThreadPoolExecutor(max_workers=2) as executor:
        first_future = executor.submit(first_operation)

        try:
            assert holder_acquired.wait(timeout=5), (
                "First transaction did not acquire its advisory lock."
            )

            second_future = executor.submit(second_operation)

            assert waiter_started.wait(timeout=5), (
                "Second transaction did not attempt its advisory lock."
            )

            assert (
                backend_pids["holder"] != backend_pids["waiter"]
            ), "Transactions must use separate PostgreSQL connections."

            deadline = time.monotonic() + 5

            with database.connect() as observer:
                cursor = observer.cursor()

                while time.monotonic() < deadline:
                    cursor.execute(
                        """
                        SELECT EXISTS (
                            SELECT 1
                            FROM pg_locks
                            WHERE locktype = 'advisory'
                              AND pid = %s
                              AND classid = 281151
                              AND objid = 1
                              AND objsubid = 2
                              AND NOT granted
                        )
                        """,
                        (backend_pids["waiter"],)
                    )

                    observed_wait = cursor.fetchone()[0]

                    if observed_wait:
                        break

                    if second_future.done():
                        break

                    time.sleep(0.025)

            assert observed_wait, (
                "The competing transaction did not wait on the "
                "expected PostgreSQL advisory lock."
            )

            assert not second_future.done(), (
                "The competing transaction completed before release."
            )

        finally:
            release_holder.set()

        first_result = first_future.result(timeout=15)
        second_result = second_future.result(timeout=15)

    unlink_result = (
        first_result if unlink_first else second_result
    )

    processing_result = (
        second_result if unlink_first else first_result
    )

    assert unlink_result["user_id"] == user_id
    assert unlink_result["player_id"] == player_id

    assert database.get_user_by_id(user_id).player_id is None
    assert database.get_player_by_id(player_id) is not None
    assert database.get_dink_identity_by_hash(account_hash) is None

    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM dink_events WHERE event_id = %s",
            (event_id,)
        )

        final_event = cursor.fetchone()

        assert final_event is not None

        if unlink_first:
            assert processing_result["status"] == "RESET_REFUSED"
            assert final_event == original_event

        else:
            assert processing_result["status"] == "IGNORED"
            assert processing_result["progress"] == []

            cursor.execute(
                """
                SELECT player_id, status, raw_payload
                FROM dink_events
                WHERE event_id = %s
                """,
                (event_id,)
            )

            assert cursor.fetchone() == (
                player_id,
                "IGNORED",
                {}
            )

        cursor.execute(
            """
            SELECT reset_at
            FROM player_identity_resets
            WHERE player_id = %s
            """,
            (player_id,)
        )

        assert cursor.fetchone()[0] == unlink_result["reset_at"]


def test_event_reset_preserves_registration_and_reuses_player_identity():
    user_id, player_id = _create_unlink_test_character()
    permanent_queries = (
        "SELECT * FROM users ORDER BY user_id",
        "SELECT * FROM dashboard_link_codes ORDER BY user_id",
        "SELECT * FROM dink_identities ORDER BY dink_account_hash",
        "SELECT * FROM player_identity_resets ORDER BY player_id",
        "SELECT * FROM dink_identity_resets ORDER BY dink_account_hash",
        """SELECT player_id, player_name, discord_user_id,
                  discord_display_name, discord_username, wom_player_id
           FROM players ORDER BY player_id""",
    )

    def snapshot_identity(cursor):
        result = []
        for query in permanent_queries:
            cursor.execute(query)
            result.append(cursor.fetchall())
        return result

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """SELECT team_id, player_name, wom_player_id FROM players
               WHERE player_id = %s""", (player_id,)
        )
        old_team, player_name, wom_id = cursor.fetchone()
        assert old_team is not None and wom_id is not None
        cursor.execute(
            """UPDATE players SET deaths = 3, gp_gained = 4200,
                   tiles_completed = 2.5, pet_count = 2, player_points = 7.5
               WHERE player_id = %s""", (player_id,)
        )
        cursor.execute(
            """INSERT INTO players (player_name, deaths, gp_gained,
                   tiles_completed, pet_count, player_points)
               VALUES ('Unassigned Reset Tester', 1, 50, 0.5, 1, 2)
               RETURNING player_id"""
        )
        unassigned_id = cursor.fetchone()[0]
        cursor.execute(
            """INSERT INTO player_identity_resets (player_id, reset_at)
               VALUES (%s, clock_timestamp() - INTERVAL '1 day')
               ON CONFLICT (player_id) DO UPDATE SET reset_at = EXCLUDED.reset_at""",
            (player_id,)
        )
        cursor.execute(
            """INSERT INTO dink_identity_resets (dink_account_hash, reset_at)
               VALUES ('reset-test-historical-hash', clock_timestamp() - INTERVAL '1 day')
               ON CONFLICT (dink_account_hash) DO UPDATE SET reset_at = EXCLUDED.reset_at"""
        )
        cursor.execute(
            """INSERT INTO bingo_config (config_id, wom_competition_id,
                   wom_competition_starts_at, wom_competition_ends_at, evidence_codeword)
               VALUES (1, 123456, CURRENT_TIMESTAMP - INTERVAL '2 days',
                   CURRENT_TIMESTAMP - INTERVAL '1 day', 'old-event')
               ON CONFLICT (config_id) DO UPDATE SET
                   wom_competition_id = EXCLUDED.wom_competition_id,
                   wom_competition_starts_at = EXCLUDED.wom_competition_starts_at,
                   wom_competition_ends_at = EXCLUDED.wom_competition_ends_at,
                   evidence_codeword = EXCLUDED.evidence_codeword"""
        )
        cursor.execute(
            """INSERT INTO wom_poll_slots (competition_id,
                   competition_starts_at, competition_ends_at, scheduled_for)
               SELECT wom_competition_id, wom_competition_starts_at,
                   wom_competition_ends_at, wom_competition_starts_at
               FROM bingo_config WHERE config_id = 1"""
        )
        cursor.execute(
            """INSERT INTO dink_events (event_fingerprint, dink_account_hash,
                   player_name, player_id, event_type, raw_payload, status)
               VALUES ('persistent-reset-old-event', 'unlink-linked-hash',
                   %s, %s, 'KILL_COUNT', '{}'::jsonb, 'RECEIVED')
               RETURNING event_id""", (player_name, player_id)
        )
        old_event_id = cursor.fetchone()[0]
        before = snapshot_identity(cursor)
        assert len(before[0]) >= 1 and len(before[1]) >= 1
        assert {row[3] for row in before[2]} >= {'LINKED', 'PENDING', 'CONFLICT'}
        assert len(before[3]) >= 1 and len(before[4]) >= 1
        cursor.execute("SELECT MAX(player_id) FROM players")
        max_player_id = cursor.fetchone()[0]
        cursor.execute("SELECT MAX(team_id) FROM teams")
        max_team_id = cursor.fetchone()[0]
        conn.commit()

    database.reset_bingo_event_data()

    with database.connect() as conn:
        cursor = conn.cursor()
        assert snapshot_identity(cursor) == before
        cursor.execute(
            """SELECT team_id, deaths, gp_gained, tiles_completed,
                      pet_count, player_points FROM players ORDER BY player_id"""
        )
        counters = cursor.fetchall()
        assert len(counters) == len(before[-1])
        assert all(row == (None, 0, 0, 0, 0, 0) for row in counters)
        for table in ("teams", "bingo_config", "dink_events", "wom_poll_slots",
                      "wom_metric_state", "wom_condition_state", "tiles",
                      "tile_condition_progress", "completed_tiles", "manual_evidence",
                      "dink_event_progress", "staff_review_decisions"):
            cursor.execute("SELECT COUNT(*) FROM " + table)
            assert cursor.fetchone()[0] == 0, table
        cursor.execute(
            """INSERT INTO players (player_name) VALUES ('New Reset Tester')
               RETURNING player_id"""
        )
        assert cursor.fetchone()[0] > max_player_id
        cursor.execute(
            """INSERT INTO dink_events (event_fingerprint, dink_account_hash,
                   player_name, player_id, event_type, raw_payload, status)
               VALUES ('persistent-reset-new-event', 'unlink-linked-hash',
                   %s, %s, 'KILL_COUNT', '{}'::jsonb, 'RECEIVED')
               RETURNING event_id""", (player_name, player_id)
        )
        assert cursor.fetchone()[0] > old_event_id
        conn.commit()

    result = database.import_wom_competition(
        123457, {"Next Event Team": [player_name]}, "new-event",
        {player_name.lower(): wom_id}
    )
    assert result["imported"] is True
    assert result["players_created"] == 0
    assert result["players_reused"] == 1

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """SELECT p.team_id, t.team_name, p.wom_player_id, p.discord_user_id,
                      p.deaths, p.gp_gained, p.tiles_completed, p.pet_count,
                      p.player_points
               FROM players p JOIN teams t ON p.team_id = t.team_id
               WHERE p.player_id = %s""", (player_id,)
        )
        row = cursor.fetchone()
        assert row[0] > max_team_id
        assert row[1:] == ("Next Event Team", wom_id, 987654, 0, 0, 0, 0, 0)
        cursor.execute("SELECT player_id FROM users WHERE user_id = %s", (user_id,))
        assert cursor.fetchone()[0] == player_id
        cursor.execute("SELECT team_id FROM players WHERE player_id = %s", (unassigned_id,))
        assert cursor.fetchone()[0] is None
        after = snapshot_identity(cursor)
        assert after[:-1] == before[:-1]



@pytest.mark.parametrize("operation", ["player", "team"])
def test_roster_removal_preserves_registration(operation):
    user_id, player_id = _create_unlink_test_character()
    queries = (
        "SELECT * FROM users ORDER BY user_id",
        "SELECT * FROM dashboard_link_codes ORDER BY user_id",
        "SELECT * FROM dink_identities ORDER BY dink_account_hash",
        "SELECT * FROM player_identity_resets ORDER BY player_id",
        "SELECT * FROM dink_identity_resets ORDER BY dink_account_hash",
        """SELECT player_id, player_name, deaths, gp_gained,
                  tiles_completed, pet_count, player_points, wom_player_id,
                  discord_user_id, discord_display_name, discord_username
           FROM players ORDER BY player_id""",
    )
    def identity_snapshot(cursor):
        rows = []
        for query in queries:
            cursor.execute(query)
            rows.append(cursor.fetchall())
        return rows

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT team_id FROM players WHERE player_id = %s", (player_id,))
        team_id = cursor.fetchone()[0]
        assert team_id is not None
        cursor.execute(
            """INSERT INTO players (player_name, team_id, deaths, gp_gained,
                      tiles_completed, pet_count, player_points)
               VALUES ('Removal Teammate', %s, 1, 100, 0.5, 1, 2)
               RETURNING player_id""", (team_id,)
        )
        teammate_id = cursor.fetchone()[0]
        cursor.execute(
            """INSERT INTO teams (team_name, team_points) VALUES ('Unrelated Removal Team', 0)
               RETURNING team_id"""
        )
        unrelated_team_id = cursor.fetchone()[0]
        cursor.execute(
            """INSERT INTO players (player_name, team_id) VALUES ('Unrelated Removal Player', %s)
               RETURNING player_id""", (unrelated_team_id,)
        )
        unrelated_id = cursor.fetchone()[0]
        cursor.execute(
            """INSERT INTO player_identity_resets (player_id, reset_at)
               VALUES (%s, clock_timestamp() - INTERVAL '1 day')""", (player_id,)
        )
        cursor.execute(
            """INSERT INTO dink_identity_resets (dink_account_hash, reset_at)
               VALUES ('removal-historical-hash', clock_timestamp() - INTERVAL '1 day')"""
        )
        before = identity_snapshot(cursor)
        conn.commit()

    if operation == "player":
        database.remove_player(player_id)
        database.remove_player(player_id)  # repeat safely
    else:
        database.remove_team(team_id)
        database.remove_team(team_id)  # repeat safely

    with database.connect() as conn:
        cursor = conn.cursor()
        assert identity_snapshot(cursor) == before
        cursor.execute("SELECT player_id, team_id FROM players ORDER BY player_id")
        membership = dict(cursor.fetchall())
        assert membership[player_id] is None
        assert membership[teammate_id] == (team_id if operation == "player" else None)
        assert membership[unrelated_id] == unrelated_team_id
        cursor.execute("SELECT team_id FROM teams ORDER BY team_id")
        remaining_teams = {row[0] for row in cursor.fetchall()}
        assert (team_id in remaining_teams) == (operation == "player")
        assert unrelated_team_id in remaining_teams
        cursor.execute("SELECT player_id FROM users WHERE user_id = %s", (user_id,))
        assert cursor.fetchone()[0] == player_id



def test_wom_reimport_unassigns_removed_participants():
    user_id, player_id = _create_unlink_test_character()
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT player_name, wom_player_id FROM players WHERE player_id = %s", (player_id,))
        removed_name, removed_wom_id = cursor.fetchone()
    ids = {removed_name.lower(): removed_wom_id, "roster retained": 810002,
           "roster moved": 810003, "roster other": 810004, "roster new": 810005}
    initial = {"Roster Alpha": [removed_name, "Roster Retained", "Roster Moved"],
               "Roster Beta": ["Roster Other"]}
    updated = {"Roster Alpha": ["Roster Retained"],
               "Roster Beta": ["Roster Other", "Roster Moved", "Roster New"]}
    timing = dict(competition_starts_at="2030-01-01T00:00:00Z",
                  competition_ends_at="2030-01-08T00:00:00Z")
    result = database.import_wom_competition(810100, initial, "roster-probe", ids, **timing)
    assert result["imported"] and result["players_reused"] == 1
    tile_id = database.add_tile_with_conditions(
        tile_name="Roster Preservation Tile", tile_points=4, tile_rules="",
        conditions=[{"completion_path": 1, "condition_type": "MANUAL",
                     "condition_trigger": None, "target": 1}])
    permanent_queries = (
        "SELECT * FROM users ORDER BY user_id",
        "SELECT * FROM dashboard_link_codes ORDER BY user_id",
        "SELECT * FROM dink_identities ORDER BY dink_account_hash",
        "SELECT * FROM player_identity_resets ORDER BY player_id",
        "SELECT * FROM dink_identity_resets ORDER BY dink_account_hash",
        "SELECT * FROM partial_completions ORDER BY player_id, team_id, tile_id",
        "SELECT * FROM teams ORDER BY team_id",
    )
    def snapshot():
        with database.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""SELECT p.player_name, p.player_id, p.wom_player_id,
                              p.discord_user_id, p.team_id, t.team_name,
                              p.player_points, p.tiles_completed, p.deaths,
                              p.gp_gained, p.pet_count, p.discord_display_name,
                              p.discord_username FROM players p
                              LEFT JOIN teams t ON t.team_id = p.team_id
                              ORDER BY p.player_id""")
            players = {row[0]: row[1:] for row in cursor.fetchall()}
            permanent = []
            for query in permanent_queries:
                cursor.execute(query)
                permanent.append(cursor.fetchall())
            return players, permanent
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("""UPDATE players SET player_points = 7, tiles_completed = 1.5,
                          deaths = 2, gp_gained = 420, pet_count = 1 WHERE player_id = %s
                          RETURNING team_id""", (player_id,))
        old_team_id = cursor.fetchone()[0]
        cursor.execute("""INSERT INTO partial_completions (player_id, team_id, tile_id, partial_completion)
                          VALUES (%s, %s, %s, 0.6)""", (player_id, old_team_id, tile_id))
        cursor.execute("UPDATE teams SET team_points = 5 WHERE team_id = %s", (old_team_id,))
        cursor.execute("INSERT INTO players (player_name) VALUES ('Already Unassigned') RETURNING player_id")
        unassigned_id = cursor.fetchone()[0]
        conn.commit()
    before, permanent_before = snapshot()
    plan = database.preview_wom_competition_import(810100, updated, "roster-probe", ids, **timing)
    assert not plan["has_conflicts"] and plan["has_changes"]
    assert {"player_name": removed_name, "current_team_name": "Roster Alpha",
            "new_team_name": "Unassigned (not in WOM roster)"} in plan["memberships_to_update"]
    assert snapshot() == (before, permanent_before)
    result = database.import_wom_competition(810100, updated, "roster-probe", ids, **timing)
    assert result["imported"] and result["players_created"] == 1 and result["players_reused"] == 3
    after, permanent_after = snapshot()
    assert permanent_after == permanent_before
    assert set(after) == set(before) | {"Roster New"}
    for name in before:
        assert after[name][:3] == before[name][:3]
        assert after[name][5:] == before[name][5:]
    assert after[removed_name][3:5] == (None, None)
    assert after["Roster Retained"][4] == "Roster Alpha"
    assert after["Roster Moved"][4] == after["Roster Other"][4] == after["Roster New"][4] == "Roster Beta"
    assert after["Already Unassigned"][0] == unassigned_id
    assert after["Already Unassigned"][3:5] == (None, None)
    assert not database.preview_wom_competition_import(810100, updated, "roster-probe", ids, **timing)["has_changes"]
    assert database.import_wom_competition(810100, updated, "roster-probe", ids, **timing)["imported"]
    assert snapshot() == (after, permanent_after)
    # Removal alone must appear in the preview, and a returning character reuses its identity.
    returning = {"Roster Alpha": [removed_name], "Roster Beta": ["Roster Other", "Roster Moved", "Roster New"]}
    assert database.import_wom_competition(810100, returning, "roster-probe", ids, **timing)["imported"]
    final, permanent_final = snapshot()
    assert final[removed_name] == before[removed_name]
    assert final["Roster Retained"][3:5] == (None, None)
    assert permanent_final == permanent_before


def test_wom_reimport_refuses_empty_and_conflicting_rosters():
    user_id, player_id = _create_unlink_test_character()
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT player_name, wom_player_id, team_id FROM players WHERE player_id = %s", (player_id,))
        name, wom_id, team_id = cursor.fetchone()
    for operation in (database.preview_wom_competition_import, database.import_wom_competition):
        with pytest.raises(ValueError, match="at least one participant"):
            operation(810100, {}, "roster-probe")
    conflict = database.import_wom_competition(810100, {"New Team": [name]}, "roster-probe", {name.lower(): wom_id + 1})
    assert not conflict["imported"] and conflict["conflicts"]
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT player_name, wom_player_id, team_id FROM players WHERE player_id = %s", (player_id,))
        assert cursor.fetchone() == (name, wom_id, team_id)
        cursor.execute("SELECT player_id FROM users WHERE user_id = %s", (user_id,))
        assert cursor.fetchone()[0] == player_id
        cursor.execute("SELECT COUNT(*) FROM teams WHERE team_name = 'New Team'")
        assert cursor.fetchone()[0] == 0


def test_organiser_mediated_switch_preserves_account_and_character_history(client, monkeypatch):
    """Exercise the existing organiser unlink, Discord register and link callbacks."""
    import asyncio
    from types import SimpleNamespace
    import cogs.UserCog as user_cog_module
    from cogs.UserCog import UserCog

    url, form, user_id, old_id = _prepare_organiser_unlink_form(client)
    # WOM is authoritative: the old character retains its earlier scores,
    # but is not a participant in the upcoming competition.
    # Use the real importer, with synthetic future dates, not a live WOM call.
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT clock_timestamp() + INTERVAL '1 day', clock_timestamp() + INTERVAL '2 days'")
        starts_at, ends_at = cursor.fetchone()
    result = database.import_wom_competition(
        810200, {"Switch Future Team": ["Switch New RSN"]}, "switch-evidence",
        {"switch new rsn": 810201},
        competition_starts_at=starts_at, competition_ends_at=ends_at
    )
    assert result["imported"]
    target_id = database.get_player_by_name("Switch New RSN")[0]
    assert target_id != old_id

    def snapshot(cursor):
        cursor.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
        user = cursor.fetchone()
        cursor.execute("""SELECT player_id, player_name, deaths, gp_gained,
                          tiles_completed, team_id, pet_count, player_points, wom_player_id
                          FROM players WHERE player_id IN (%s, %s) ORDER BY player_id""",
                       (old_id, target_id))
        players = cursor.fetchall()
        cursor.execute("SELECT * FROM dink_events ORDER BY event_id")
        return user, players, cursor.fetchall()

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("""INSERT INTO dink_events (event_fingerprint, dink_account_hash,
                          player_name, player_id, event_type, raw_payload, status)
                          VALUES ('switch-old-history', 'unlink-linked-hash', 'Unlink Tester',
                                  %s, 'KILL_COUNT', '{}'::jsonb, 'PROCESSED')""", (old_id,))
        before = snapshot(cursor)
        assert before[1][0][5] is None
        assert before[1][1][5] is not None
        conn.commit()

    # Use a fresh form after the import; the form must remain organiser-only.
    response = client.get(url)
    assert response.status_code == 200
    form = _read_unlink_form(response, user_id)
    assert form is not None
    form["confirmation_username"] = database.get_user_by_id(user_id).username
    response = client.post(url, data=form)
    assert response.status_code == 302
    assert database.get_user_by_id(user_id).player_id is None
    assert database.get_player_by_discord_user_id(987654) is None
    assert database.get_dink_identity_by_hash("unlink-linked-hash") is None

    class Context:
        def __init__(self):
            self.author = SimpleNamespace(id=987654, display_name="Switch Display", name="switch-user", roles=[])
            self.responses = []
        async def defer(self, *, ephemeral=False):
            assert ephemeral is True
        async def respond(self, content, *, ephemeral=False):
            assert ephemeral is True
            self.responses.append(content)

    monkeypatch.setattr(user_cog_module, "get_group_member", lambda rsn: {
        "displayName": "Switch New RSN", "id": 810201
    } if rsn == "Switch New RSN" else None)
    cog = UserCog(bot=None)
    ctx = Context()
    asyncio.run(UserCog.register.callback(cog, ctx, "Switch New RSN"))
    assert len(ctx.responses) == 1 and "Registration complete" in ctx.responses[0]
    assert database.get_player_by_discord_user_id(987654)[0] == target_id
    code = database.create_dashboard_link_code(user_id)
    ctx = Context()
    asyncio.run(UserCog.link_dashboard.callback(cog, ctx, code))
    assert len(ctx.responses) == 1 and "Dashboard linking complete" in ctx.responses[0]
    assert database.get_user_by_id(user_id).player_id == target_id

    with database.connect() as conn:
        cursor = conn.cursor()
        after = snapshot(cursor)
        # Only the dashboard player FK may change; password, role and account ID remain intact.
        cursor.execute("SELECT ordinal_position FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'users' AND column_name = 'player_id'")
        player_index = cursor.fetchone()[0] - 1
        assert before[0][player_index] == old_id and after[0][player_index] == target_id
        assert before[0][:player_index] + before[0][player_index+1:] == after[0][:player_index] + after[0][player_index+1:]
        assert after[1:] == before[1:]
        cursor.execute("SELECT COUNT(*) FROM dashboard_link_codes WHERE user_id = %s", (user_id,))
        assert cursor.fetchone()[0] == 0
        cursor.execute("SELECT COUNT(*) FROM dink_identities WHERE player_id = %s AND status = 'LINKED'", (target_id,))
        assert cursor.fetchone()[0] == 0
        cursor.execute("SELECT reset_at FROM player_identity_resets WHERE player_id = %s", (old_id,))
        assert cursor.fetchone()[0] is not None

    # New character verification requires three distinct fresh observations.
    new_hash = "switch-new-character-hash"
    for count in range(1, 4):
        with database.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""INSERT INTO dink_events (event_fingerprint, dink_account_hash,
                              player_name, event_type, raw_payload, status)
                              VALUES (%s, %s, 'Switch New RSN', 'KILL_COUNT',
                                      '{}'::jsonb, 'PENDING_IDENTITY') RETURNING event_id""",
                           (f"switch-fresh-{count}", new_hash))
            event_id = cursor.fetchone()[0]
            conn.commit()
        assert database.record_pending_dink_identity(new_hash, "Switch New RSN", event_id=event_id) == "PENDING"
        verified = database.try_link_dink_identity(new_hash, "Switch New RSN", event_id=event_id)
        assert verified["observations"] == count
        assert verified["status"] == ("LINKED" if count == 3 else "PENDING")
        assert verified["player_id"] == (target_id if count == 3 else None)
    assert database.get_dink_identity_by_hash(new_hash)[1] == target_id
    assert database.get_dink_identity_by_hash("unlink-linked-hash") is None

@pytest.mark.parametrize("mode", ["existing", "new", "discord-only"])
def test_atomic_character_switch_preserves_identity_and_requires_fresh_dink(mode):
    user_id, old_id = _create_unlink_test_character()
    name, wom_id = "Switch Alt", 810500
    team_id = None
    if mode == "existing":
        database.add_team("Switch Target Team", 0, "")
        team_id = database.get_team_by_name("Switch Target Team")[3]
        database.add_player(name, 4, 123, 0.5, team_id, 2)
    with database.connect() as conn:
        cursor = conn.cursor()
        if mode in ("existing", "new"):
            cursor.execute("""INSERT INTO bingo_config (config_id, wom_competition_id,
                              wom_competition_starts_at, wom_competition_ends_at)
                              VALUES (1, 810501, clock_timestamp() + %s::interval, clock_timestamp() + %s::interval)
                              ON CONFLICT (config_id) DO UPDATE SET wom_competition_id = EXCLUDED.wom_competition_id,
                              wom_competition_starts_at = EXCLUDED.wom_competition_starts_at,
                              wom_competition_ends_at = EXCLUDED.wom_competition_ends_at""",
                           ("1 day", "2 days") if mode == "existing" else ("-2 days", "-1 day"))
        if mode == "discord-only":
            cursor.execute("UPDATE users SET player_id = NULL WHERE user_id = %s", (user_id,))
            cursor.execute("DELETE FROM dashboard_link_codes WHERE user_id = %s", (user_id,))
        cursor.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
        user_before = cursor.fetchone()
        cursor.execute("""SELECT player_name, deaths, gp_gained, tiles_completed, team_id,
                                 pet_count, player_points, wom_player_id FROM players WHERE player_id = %s""", (old_id,))
        old_before = cursor.fetchone()
        cursor.execute("SELECT player_id FROM players WHERE player_name = %s", (name,))
        existing = cursor.fetchone()
        if existing:
            cursor.execute("UPDATE players SET wom_player_id = %s, player_points = 2.5 WHERE player_id = %s", (wom_id, existing[0]))
        cursor.execute("""INSERT INTO dink_identities (dink_account_hash, observed_rsn, status)
                          VALUES ('switch-target-pending', %s, 'PENDING')""", (name,))
        for number in range(3):
            cursor.execute("""INSERT INTO dink_events (event_fingerprint, dink_account_hash,
                              player_name, event_type, raw_payload, status)
                              VALUES (%s, 'switch-target-pending', %s, 'KILL_COUNT', '{}'::jsonb,
                                      'PENDING_IDENTITY')""", (f"pre-switch-{number}", name))
        cursor.execute("""INSERT INTO dink_events (event_fingerprint, dink_account_hash,
                          player_name, player_id, event_type, raw_payload, status)
                          VALUES ('switch-previous', 'unlink-linked-hash', 'Unlink Tester', %s,
                                  'KILL_COUNT', '{}'::jsonb, 'PROCESSED')""", (old_id,))
        cursor.execute("SELECT * FROM dink_events ORDER BY event_id")
        events_before = cursor.fetchall()
        conn.commit()
    started = database.get_discord_registration_started_at()
    result = database.switch_registered_character(987654, old_id, name, wom_id,
        "New Display", "new-discord", registration_started_at=started)
    target_id = result["player_id"]
    assert target_id != old_id and result["old_player_id"] == old_id
    assert result["dashboard_linked"] is (mode != "discord-only")
    if existing:
        assert target_id == existing[0]
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
        user_after = cursor.fetchone()
        cursor.execute("""SELECT ordinal_position FROM information_schema.columns
                          WHERE table_schema = current_schema() AND table_name = 'users' AND column_name = 'player_id'""")
        index = cursor.fetchone()[0] - 1
        assert user_after[index] == (target_id if mode != "discord-only" else None)
        assert user_after[:index] + user_after[index+1:] == user_before[:index] + user_before[index+1:]
        cursor.execute("""SELECT player_name, deaths, gp_gained, tiles_completed, team_id,
                                 pet_count, player_points, wom_player_id FROM players WHERE player_id = %s""", (old_id,))
        assert cursor.fetchone() == old_before
        cursor.execute("SELECT discord_user_id, discord_display_name, discord_username FROM players WHERE player_id = %s", (old_id,))
        assert cursor.fetchone() == (None, None, None)
        cursor.execute("""SELECT player_name, deaths, gp_gained, tiles_completed, team_id, pet_count,
                                 player_points, wom_player_id, discord_user_id, discord_display_name, discord_username
                          FROM players WHERE player_id = %s""", (target_id,))
        expected_counters = (4, 123, 0.5, team_id, 2, 2.5) if existing else (0, 0, 0, None, 0, 0)
        assert cursor.fetchone() == (name, *expected_counters, wom_id, 987654, "New Display", "new-discord")
        cursor.execute("SELECT * FROM dink_events ORDER BY event_id")
        assert cursor.fetchall() == events_before
        cursor.execute("SELECT dink_account_hash, player_id, status, linked_at FROM dink_identities ORDER BY dink_account_hash")
        assert cursor.fetchall() == [("unlink-conflict-hash", None, "CONFLICT", None)]
        cursor.execute("SELECT player_id, reset_at FROM player_identity_resets ORDER BY player_id")
        assert cursor.fetchall() == [(old_id, result["reset_at"]), (target_id, result["reset_at"])]
        cursor.execute("SELECT COUNT(*) FROM dashboard_link_codes WHERE user_id = %s", (user_id,))
        assert cursor.fetchone()[0] == 0
    # Three old observations must not count, even for the same destination hash.
    for number in range(1, 4):
        with database.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""INSERT INTO dink_events (event_fingerprint, dink_account_hash,
                              player_name, event_type, raw_payload, status)
                              VALUES (%s, 'switch-target-pending', %s, 'KILL_COUNT', '{}'::jsonb,
                                      'PENDING_IDENTITY') RETURNING event_id""", (f"post-switch-{number}", name))
            event_id = cursor.fetchone()[0]
            conn.commit()
        assert database.record_pending_dink_identity("switch-target-pending", name, event_id=event_id) == "PENDING"
        verification = database.try_link_dink_identity("switch-target-pending", name, event_id=event_id)
        assert verification["observations"] == number
        assert verification["status"] == ("LINKED" if number == 3 else "PENDING")
        assert verification["player_id"] == (target_id if number == 3 else None)


@pytest.mark.parametrize("mode, message", [
    ("active", "active Bingo event"), ("incomplete", "timing is incomplete"),
    ("discord-owned", "already linked to a Discord"),
    ("dashboard-owned", "already linked to a dashboard"),
    ("dink-linked", "existing Dink identity claim"), ("dink-conflict", "existing Dink identity claim"),
    ("wom-mismatch", "Conflicting WOM identity"), ("stale-old", "registration changed"),
    ("stale-target", "registration changed"), ("same-character", "existing character"),
])
def test_atomic_character_switch_refusal_leaves_registration_unchanged(mode, message, monkeypatch):
    user_id, old_id = _create_unlink_test_character()
    name, wom_id = "Switch Alt", 810500
    database.add_player(name, 0, 0, 0, None, 0)
    target_id = database.get_player_by_name(name)[0]
    if mode == "dashboard-owned":
        other_id = create_test_user("Other Switch User", "other-password")
    monkeypatch.setenv("TRACKING", "FALSE")
    started = database.get_discord_registration_started_at()
    with database.connect() as conn:
        cursor = conn.cursor()
        if mode == "active":
            cursor.execute("""INSERT INTO bingo_config (config_id, wom_competition_id, wom_competition_starts_at, wom_competition_ends_at)
                              VALUES (1, 810501, clock_timestamp() - INTERVAL '1 hour', clock_timestamp() + INTERVAL '1 hour')
                              ON CONFLICT (config_id) DO UPDATE SET wom_competition_id = EXCLUDED.wom_competition_id,
                              wom_competition_starts_at = EXCLUDED.wom_competition_starts_at,
                              wom_competition_ends_at = EXCLUDED.wom_competition_ends_at""")
        elif mode == "incomplete":
            cursor.execute("""INSERT INTO bingo_config (config_id, wom_competition_id)
                              VALUES (1, 810501) ON CONFLICT (config_id) DO UPDATE SET
                              wom_competition_id = EXCLUDED.wom_competition_id,
                              wom_competition_starts_at = NULL, wom_competition_ends_at = NULL""")
        elif mode == "discord-owned":
            cursor.execute("UPDATE players SET discord_user_id = 987655 WHERE player_id = %s", (target_id,))
        elif mode == "dashboard-owned":
            cursor.execute("UPDATE users SET player_id = %s WHERE user_id = %s", (target_id, other_id))
        elif mode == "dink-linked":
            cursor.execute("""INSERT INTO dink_identities (dink_account_hash, player_id, observed_rsn, status, linked_at)
                              VALUES ('target-claimed', %s, %s, 'LINKED', clock_timestamp())""", (target_id, name))
        elif mode == "dink-conflict":
            cursor.execute("""INSERT INTO dink_identities (dink_account_hash, observed_rsn, status)
                              VALUES ('target-conflict', %s, 'CONFLICT')""", (name,))
        elif mode == "wom-mismatch":
            cursor.execute("UPDATE players SET wom_player_id = %s WHERE player_id = %s", (wom_id + 1, target_id))
        elif mode in ("stale-old", "stale-target"):
            cursor.execute("INSERT INTO player_identity_resets (player_id, reset_at) VALUES (%s, clock_timestamp())",
                           (old_id if mode == "stale-old" else target_id,))
        elif mode == "same-character":
            name, wom_id = "Unlink Tester", 123456
        conn.commit()
    queries = ("SELECT * FROM users ORDER BY user_id", "SELECT * FROM players ORDER BY player_id",
               "SELECT * FROM dashboard_link_codes ORDER BY user_id", "SELECT * FROM dink_identities ORDER BY dink_account_hash",
               "SELECT * FROM player_identity_resets ORDER BY player_id", "SELECT * FROM dink_identity_resets ORDER BY dink_account_hash",
               "SELECT * FROM dink_events ORDER BY event_id", "SELECT * FROM bingo_config ORDER BY config_id")
    def snapshot():
        with database.connect() as conn:
            cursor = conn.cursor()
            rows = []
            for query in queries:
                cursor.execute(query)
                rows.append(cursor.fetchall())
            return rows
    before = snapshot()
    with pytest.raises(ValueError, match=message):
        database.switch_registered_character(987654, old_id, name, wom_id,
            "Attempted", "attempted", registration_started_at=started)
    assert snapshot() == before

@pytest.mark.parametrize("mode", ["shared-target", "same-account"])
def test_concurrent_character_switch_claims_are_serialised(monkeypatch, mode):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event, local
    import time

    user_id, old_id = _create_unlink_test_character()
    discord_id = 987654
    target_name, target_wom_id = "Concurrent Alt", 821001
    database.add_player(target_name, 0, 0, 0, None, 0)
    target_id = database.get_player_by_name(target_name)[0]
    if mode == "shared-target":
        other_user_id = create_test_user("Concurrent Second User", "second-password")
        database.add_player("Second Old", 2, 300, 0, None, 1)
        other_old_id = database.get_player_by_name("Second Old")[0]
        other_discord_id = 987655
        assert database.link_player_to_discord(other_old_id, other_discord_id)
        with database.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE users SET player_id = %s WHERE user_id = %s",
                           (other_old_id, other_user_id))
            conn.commit()
        other_before = database.get_player_by_name("Second Old")
        second_name, second_wom_id = target_name, target_wom_id
        expected_error = "already linked to a Discord account"
    else:
        other_user_id, other_old_id, other_discord_id = user_id, old_id, discord_id
        second_name, second_wom_id = "Concurrent Other", 821002
        database.add_player(second_name, 0, 0, 0, None, 0)
        second_before = database.get_player_by_name(second_name)
        expected_error = "registration changed"
    first_started = database.get_discord_registration_started_at()
    second_started = database.get_discord_registration_started_at()
    held, entering, release = Event(), Event(), Event()
    worker = local()
    pids = {}
    original_lock = database._lock_dink_identity_transaction

    def observe_lock(cursor, *, exclusive=False):
        role = getattr(worker, "role", None)
        if role is None:
            return original_lock(cursor, exclusive=exclusive)
        assert exclusive
        cursor.execute("SET LOCAL lock_timeout = '15s'")
        cursor.execute("SELECT pg_backend_pid()")
        pids[role] = cursor.fetchone()[0]
        if role == "second":
            entering.set()
        original_lock(cursor, exclusive=exclusive)
        if role == "first":
            held.set()
            assert release.wait(20), "First transaction was not released."

    monkeypatch.setattr(database, "_lock_dink_identity_transaction", observe_lock)

    def perform(role, actor, current, name, wom_id, started):
        worker.role = role
        try:
            return database.switch_registered_character(
                actor, current, name, wom_id, role, role,
                registration_started_at=started)
        except ValueError as error:
            return str(error)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(perform, "first", discord_id, old_id,
                            target_name, target_wom_id, first_started)
        try:
            assert held.wait(10), "First transaction never acquired the lock."
            second = pool.submit(perform, "second", other_discord_id, other_old_id,
                                 second_name, second_wom_id, second_started)
            assert entering.wait(10), "Second transaction never attempted the lock."
            assert pids["first"] != pids["second"]
            deadline = time.monotonic() + 8
            observed = False
            while time.monotonic() < deadline:
                with database.connect() as conn:
                    cursor = conn.cursor()
                    cursor.execute("""SELECT pid, granted FROM pg_locks
                        WHERE locktype = 'advisory' AND classid = 281151
                          AND objid = 1 AND objsubid = 2 AND pid IN (%s, %s)""",
                        (pids["first"], pids["second"]))
                    locks = set(cursor.fetchall())
                if (pids["first"], True) in locks and (pids["second"], False) in locks:
                    observed = True
                    break
                time.sleep(0.05)
            assert observed, "No actual PostgreSQL advisory-lock wait was observed."
            assert not first.done() and not second.done()
        finally:
            release.set()
        result = first.result(timeout=25)
        refusal = second.result(timeout=25)
    assert isinstance(result, dict), result
    assert result["player_id"] == target_id
    assert isinstance(refusal, str) and expected_error in refusal, refusal
    assert database.get_user_by_id(user_id).player_id == target_id
    assert database.get_player_by_discord_user_id(discord_id)[0] == target_id
    assert database.get_player_by_name("Unlink Tester")[7] is None
    if mode == "shared-target":
        assert database.get_user_by_id(other_user_id).player_id == other_old_id
        assert database.get_player_by_discord_user_id(other_discord_id) == other_before
    else:
        assert database.get_player_by_name(second_name) == second_before
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT player_id FROM player_identity_resets ORDER BY player_id")
        assert {row[0] for row in cursor.fetchall()} == {old_id, target_id}
        cursor.execute("SELECT COUNT(*) FROM users WHERE player_id = %s", (target_id,))
        assert cursor.fetchone()[0] == 1
        cursor.execute("SELECT COUNT(*) FROM players WHERE discord_user_id = %s", (discord_id,))
        assert cursor.fetchone()[0] == 1


def test_delayed_switch_cannot_override_round_trip_registration():
    user_id, old_id = _create_unlink_test_character()
    delayed_started = database.get_discord_registration_started_at()
    first = database.switch_registered_character(
        987654, old_id, "Round Trip Alt", 821003,
        registration_started_at=database.get_discord_registration_started_at())
    assert first["player_id"] != old_id
    second = database.switch_registered_character(
        987654, first["player_id"], "Unlink Tester", 123456,
        registration_started_at=database.get_discord_registration_started_at())
    assert second["player_id"] == old_id
    queries = ("SELECT * FROM players ORDER BY player_id", "SELECT * FROM users ORDER BY user_id",
               "SELECT * FROM player_identity_resets ORDER BY player_id",
               "SELECT * FROM dink_identity_resets ORDER BY dink_account_hash",
               "SELECT * FROM dink_identities ORDER BY dink_account_hash",
               "SELECT * FROM dashboard_link_codes ORDER BY user_id")
    def snapshot():
        with database.connect() as conn:
            cursor = conn.cursor()
            rows = []
            for query in queries:
                cursor.execute(query)
                rows.append(cursor.fetchall())
            return rows
    before = snapshot()
    # The original player ID matches again, but the reset boundary must reject the old request.
    with pytest.raises(ValueError, match="registration changed"):
        database.switch_registered_character(
            987654, old_id, "Delayed Alt", 821004,
            registration_started_at=delayed_started)
    assert snapshot() == before
    assert database.get_user_by_id(user_id).player_id == old_id
    assert database.get_player_by_discord_user_id(987654)[0] == old_id
    assert database.get_player_by_name("Delayed Alt") is None

def test_wom_configuration_only_import_preserves_unassigned_registration():
    user_id, player_id = _create_unlink_test_character()
    database.remove_player(player_id)
    queries = (
        "SELECT * FROM players ORDER BY player_id",
        "SELECT * FROM teams ORDER BY team_id",
        "SELECT * FROM users ORDER BY user_id",
        "SELECT * FROM dashboard_link_codes ORDER BY user_id",
        "SELECT * FROM dink_identities ORDER BY dink_account_hash",
        "SELECT * FROM player_identity_resets ORDER BY player_id",
        "SELECT * FROM dink_identity_resets ORDER BY dink_account_hash",
    )

    def snapshot():
        with database.connect() as conn:
            cursor = conn.cursor()
            result = []
            for query in queries:
                cursor.execute(query)
                result.append(cursor.fetchall())
            return result

    assert database.get_player_by_id(player_id)[5] is None
    before = snapshot()
    timing = dict(competition_starts_at="2030-01-01T00:00:00Z",
                  competition_ends_at="2030-01-08T00:00:00Z")
    plan = database.preview_wom_competition_import(810900, {}, "config-only", **timing)
    assert plan["has_changes"] and not plan["has_conflicts"]
    assert not plan["memberships_to_update"]
    assert not plan["teams_to_create"] and not plan["players_to_create"]
    assert snapshot() == before
    result = database.import_wom_competition(810900, {}, "config-only", **timing)
    assert result == {"imported": True, "conflicts": [], "teams_created": 0,
                      "players_created": 0, "players_reused": 0}
    assert database.get_wom_competition_id() == 810900
    assert database.get_evidence_codeword() == "config-only"
    assert database.get_user_by_id(user_id).player_id == player_id
    assert snapshot() == before
    assert not database.preview_wom_competition_import(810900, {}, "config-only", **timing)["has_changes"]
    # A named but empty roster is not the legacy configuration-only mapping.
    for operation in (database.preview_wom_competition_import, database.import_wom_competition):
        with pytest.raises(ValueError, match="at least one participant"):
            operation(810901, {"Empty Team": []}, "invalid", **timing)
    assert database.get_wom_competition_id() == 810900
    assert snapshot() == before

def test_connected_launch_rehearsal(client, monkeypatch):
    """One synthetic event; use actual application entry points and a shared database."""
    import asyncio
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    import requests
    import cogs.UserCog as user_cog_module
    from cogs.UserCog import UserCog
    from routes import dink
    from utils import wom, wom_tracking
    from flask import has_app_context, has_request_context

    # The shared fixture uses a context-managed FlaskClient. Do not issue
    # requests through it in a multi-user test: Flask-Login caches current_user
    # in the application context. Use independent non-preserving clients.
    client = client.application.test_client()
    assert not client.preserve_context
    assert not has_app_context() and not has_request_context()

    # No real WOM or Discord HTTP calls; the test runner separately guards PostgreSQL.
    def unexpected_http(*args, **kwargs):
        pytest.fail("Unexpected external HTTP request during the synthetic rehearsal")
    monkeypatch.setattr(requests.sessions.Session, "request", unexpected_http)
    monkeypatch.setenv("TRACKING", "TRUE")
    names = ("Rehearsal A", "Rehearsal B", "Rehearsal X")
    ids = dict(zip(names, (820101, 820102, 820103)))
    discord_ids = dict(zip(names, (820100001, 820100002, 820100003)))
    competition_id = 820100
    codeword = "rehearsal-evidence"
    roster = {"RehearsalAlpha": [names[0]], "RehearsalBeta": [names[1]]}
    now = datetime.now(timezone.utc)
    starts_at, ends_at = now + timedelta(hours=1), now + timedelta(hours=3)
    monkeypatch.setattr(user_cog_module, "get_group_member", lambda rsn: {
        "displayName": rsn, "id": ids[rsn]
    } if rsn in ids else None)

    class Context:
        def __init__(self, name):
            self.author = SimpleNamespace(id=discord_ids[name], display_name=name,
                                          name=name.lower().replace(" ", "-"), roles=[])
            self.responses = []
        async def defer(self, *, ephemeral=False):
            assert ephemeral is True
        async def respond(self, content, *, ephemeral=False):
            assert ephemeral is True
            self.responses.append(content)

    print("REHEARSAL 1: register three characters and link dashboard accounts before roster import", flush=True)
    player_ids, user_ids = {}, {}
    for name in names:
        ctx = Context(name)
        asyncio.run(UserCog.register.callback(UserCog(bot=None), ctx, name))
        assert len(ctx.responses) == 1 and "Registration complete" in ctx.responses[0]
        player = database.get_player_by_name(name)
        assert player is not None and player[5] is None and player[7] == discord_ids[name]
        player_ids[name] = player[0]
        user_ids[name] = create_test_user(name + " user", "rehearsal-test-password")
        code = database.create_dashboard_link_code(user_ids[name])
        ctx = Context(name)
        asyncio.run(UserCog.link_dashboard.callback(UserCog(bot=None), ctx, code))
        assert len(ctx.responses) == 1 and "Dashboard linking complete" in ctx.responses[0]
        assert database.get_user_by_id(user_ids[name]).player_id == player_ids[name]
    assert len(set(player_ids.values())) == 3

    print("REHEARSAL 2: organiser previews and imports a two-team WOM competition", flush=True)
    create_test_user("Rehearsal Organiser", "rehearsal-organiser-password", "ORGANISER")
    organiser = client.application.test_client()
    login_user(organiser, "Rehearsal Organiser", "rehearsal-organiser-password")
    member_rows = [
        {"teamName": team, "playerId": ids[name],
         "player": {"id": ids[name], "displayName": name, "username": name.lower()}}
        for team, members in roster.items() for name in members
    ]
    metric_gains = {"mining": (100, 20, 500), "vorkath": (4, 1, 9)}
    metric_calls = []
    def competition_details(requested_id, metric=None):
        assert int(requested_id) == competition_id
        if metric is None:
            return {"id": competition_id, "title": "Synthetic Launch Rehearsal", "type": "team",
                    "metric": "overall", "startsAt": starts_at.isoformat(), "endsAt": ends_at.isoformat(),
                    "participations": member_rows}
        assert metric in metric_gains, metric
        metric_calls.append(metric)
        return {"participations": [{"playerId": ids[name], "progress": {"gained": gain}}
                                  for name, gain in zip(names, metric_gains[metric])]}
    monkeypatch.setattr(wom, "get_competition_details", competition_details)
    monkeypatch.setattr(wom_tracking.wom, "get_competition_details", competition_details)
    monkeypatch.setattr(wom_tracking.completion_notifications, "notify_progress_completions", lambda *a, **k: None)
    from flask import url_for
    with client.application.test_request_context():
        setup_url = url_for("admin_routes.bingo_setup")
    form = {"competition_id": str(competition_id), "evidence_codeword": codeword}
    response = organiser.post(setup_url, data=dict(form, action="preview"))
    assert response.status_code == 200
    assert all(database.get_player_by_id(pid)[5] is None for pid in player_ids.values())
    response = organiser.post(setup_url, data=dict(form, action="import"))
    assert response.status_code == 200
    assert database.get_wom_competition_id() == competition_id
    assert database.get_evidence_codeword() == codeword
    teams = {}
    for name in names[:2]:
        row = database.get_player_by_name(name)
        assert row[0] == player_ids[name] and row[7] == discord_ids[name] and row[9] == ids[name]
        assert row[5] is not None
        teams[name] = row[5]
        assert database.get_user_by_id(user_ids[name]).player_id == row[0]
    assert teams[names[0]] != teams[names[1]]
    assert database.get_player_by_id(player_ids[names[2]])[5] is None
    assert not dink.is_dink_tracking_active()

    print("REHEARSAL 3: participant access, then simulate event start", flush=True)
    login_user(client, names[0] + " user", "rehearsal-test-password")
    with client.session_transaction() as session:
        assert str(session.get("_user_id")) == str(user_ids[names[0]])
    assert client.get("/user/team/RehearsalAlpha").status_code == 200
    assert not has_app_context() and not has_request_context()
    outsider = client.application.test_client()
    assert not outsider.preserve_context
    login_user(outsider, names[2] + " user", "rehearsal-test-password")
    with outsider.session_transaction() as session:
        assert str(session.get("_user_id")) == str(user_ids[names[2]])
    assert not has_app_context() and not has_request_context()
    response = outsider.get("/user/team/RehearsalAlpha")
    assert response.status_code in (302, 403), (
        "Verified unassigned account received unexpected team-page status: "
        + str(response.status_code)
    )
    assert not has_app_context() and not has_request_context()
    print("REHEARSAL 6a: pre-start hidden, clue and revealed board states", flush=True)
    stage_two_tiles = {}
    for coordinate, label, kind, trigger, points in (
        ("A3", "Rehearsal Hidden Drop", "DROP", "Rehearsal Prize Drop", 3),
        ("A4", "Rehearsal Hidden Pet", "PET", "Rehearsal Prize Pet", 4),
        ("A5", "Rehearsal Manual Task", "MANUAL", "Rehearsal Manual Proof", 5),
    ):
        tid = database.add_tile_with_conditions(
            tile_name=label, tile_points=points, tile_rules=label + " rules",
            conditions=[{"completion_path": 1, "condition_type": kind,
                         "condition_trigger": trigger, "target": 1}])
        database.set_tile_board_coordinate(tid, coordinate)
        with database.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT condition_id FROM tile_conditions WHERE tile_id = %s", (tid,))
            rows = cursor.fetchall()
            assert len(rows) == 1
        stage_two_tiles[kind] = (tid, rows[0][0], label)
    drop_tile, drop_condition, drop_label = stage_two_tiles["DROP"]
    pet_tile, pet_condition, pet_label = stage_two_tiles["PET"]
    manual_tile, manual_condition, manual_label = stage_two_tiles["MANUAL"]
    def board_html():
        response = client.get("/board/RehearsalAlpha")
        assert response.status_code == 200
        return response.get_data(as_text=True)
    def visibility(tid, **form):
        with client.application.test_request_context():
            path = url_for("tile_management.update_tile_visibility", tile_id=tid)
        response = organiser.post(path, data=form)
        assert response.status_code == 302
    visibility(drop_tile, hidden_message="Rehearsal mystery")
    html = board_html()
    assert drop_label not in html and pet_label not in html
    assert "Rehearsal mystery" in html
    visibility(drop_tile, hidden_message="Rehearsal mystery", hidden_teaser="Rehearsal cryptic clue")
    html = board_html()
    assert "Rehearsal cryptic clue" in html and drop_label not in html
    visibility(drop_tile, prestart_revealed="on", hidden_message="Rehearsal mystery",
               hidden_teaser="Rehearsal cryptic clue")
    html = board_html()
    assert drop_label in html and pet_label not in html

    # Move only the synthetic competition clock. No production scheduler or wait involved.
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("""UPDATE bingo_config SET wom_competition_starts_at = clock_timestamp() - INTERVAL '1 hour',
                          wom_competition_ends_at = clock_timestamp() + INTERVAL '2 hours'
                          WHERE config_id = 1 AND wom_competition_id = %s""", (competition_id,))
        assert cursor.rowcount == 1
        conn.commit()
    assert dink.is_dink_tracking_active()

    print("REHEARSAL 4: three distinct Dink observations during the active event", flush=True)
    dink_hash = "synthetic-rehearsal-a-hash"
    for count, boss in enumerate(("Goblin", "Man", "Spider"), 1):
        payload = {"playerName": names[0], "dinkAccountHash": dink_hash, "type": "KILL_COUNT",
                   "extra": {"boss": boss, "killCount": 1}}
        result = dink.ingest_dink_event(payload)
        assert result["observations"] == count
        assert result["status"] == ("LINKED" if count == 3 else "PENDING")
        assert result["player_id"] == (player_ids[names[0]] if count == 3 else None)
    identity = database.get_dink_identity_by_hash(dink_hash)
    assert identity[1] == player_ids[names[0]] and identity[3] == "LINKED"

    print("REHEARSAL 5: WOM XP and KC attribution and repeated-refresh idempotency", flush=True)
    conditions = {}
    for coordinate, kind, metric, target in (("A1", "EXPERIENCE", "mining", 1000),
                                             ("A2", "KILLCOUNT", "vorkath", 10)):
        tile = database.add_tile_with_conditions(tile_name="Rehearsal " + metric, tile_points=1,
                    tile_rules="Synthetic rehearsal only", conditions=[{"completion_path": 1,
                    "condition_type": kind, "condition_trigger": metric, "target": target}])
        database.set_tile_board_coordinate(tile, coordinate)
        with database.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT condition_id FROM tile_conditions WHERE tile_id = %s", (tile,))
            rows = cursor.fetchall()
            assert len(rows) == 1
            conditions[metric] = rows[0][0]

    def snapshot_scoring():
        with database.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT team_id, condition_id, progress FROM tile_condition_progress ORDER BY team_id, condition_id")
            progress = {(r[0], r[1]): int(r[2]) for r in cursor.fetchall()}
            cursor.execute("SELECT player_id, metric, last_processed_gain FROM wom_metric_state WHERE competition_id = %s ORDER BY player_id, metric", (competition_id,))
            checkpoints = {(r[0], r[1]): int(r[2]) for r in cursor.fetchall()}
            cursor.execute("SELECT player_id, condition_id, last_processed_gain FROM wom_condition_state WHERE competition_id = %s ORDER BY player_id, condition_id", (competition_id,))
            condition_checkpoints = {(r[0], r[1]): int(r[2]) for r in cursor.fetchall()}
            cursor.execute("SELECT player_id, player_points, tiles_completed FROM players ORDER BY player_id")
            counters = cursor.fetchall()
            cursor.execute("SELECT COUNT(*) FROM completed_tiles")
            completed = cursor.fetchone()[0]
            return progress, checkpoints, condition_checkpoints, counters, completed

    # Deliberately simulate an inconsistent WOM response: the registered outsider
    # was never imported into this competition and has no persisted WOM ID.
    assert database.get_player_by_id(player_ids[names[2]])[9] is None
    expected_errors = [
        {"error": "WOM participant is not linked to a ClanBeacon player.",
         "metric": metric, "wom_player_id": ids[names[2]]}
        for metric in sorted(metric_gains)
    ]
    result = wom_tracking.process_wom_competition()
    assert result["competition_id"] == competition_id and result["metrics_processed"] == 2
    assert sorted(result["errors"], key=lambda error: error["metric"]) == expected_errors
    assert result["tiles_completed"] == []
    assert sorted(metric_calls) == ["mining", "vorkath"]
    before_repeat = snapshot_scoring()
    expected_progress = {(teams[name], conditions[metric]): metric_gains[metric][i]
                         for i, name in enumerate(names[:2]) for metric in metric_gains}
    expected_checkpoints = {(player_ids[name], metric): metric_gains[metric][i]
                            for i, name in enumerate(names[:2]) for metric in metric_gains}
    expected_condition_checkpoints = {(player_ids[name], conditions[metric]): metric_gains[metric][i]
                                      for i, name in enumerate(names[:2]) for metric in metric_gains}
    assert before_repeat[:3] == (expected_progress, expected_checkpoints, expected_condition_checkpoints)
    assert before_repeat[-1] == 0
    assert all(row[1:] == (0, 0) for row in before_repeat[3]
               if row[0] == player_ids[names[2]])
    assert sum(row[0] == player_ids[names[2]] for row in before_repeat[3]) == 1
    assert database.get_player_by_id(player_ids[names[2]])[5] is None
    metric_calls.clear()
    result = wom_tracking.process_wom_competition()
    assert sorted(result["errors"], key=lambda error: error["metric"]) == expected_errors
    assert result["tiles_completed"] == []
    assert sorted(metric_calls) == ["mining", "vorkath"]
    assert snapshot_scoring() == before_repeat
    print("REHEARSAL STAGE ONE: registration, roster, access, identity and WOM scoring PASS", flush=True)

    print("REHEARSAL 6b: start reveals remaining hidden tiles", flush=True)
    html = board_html()
    assert drop_label in html and pet_label in html and manual_label in html
    print("REHEARSAL 7: authenticated Dink loot and pet scoring, duplicate delivery and replay", flush=True)
    from test_dink import TEST_DINK_ENDPOINT, TEST_DINK_INGEST_SECRET
    monkeypatch.setenv("DINK_INGEST_SECRET", TEST_DINK_INGEST_SECRET)
    ingest_client = client.application.test_client()
    alpha, beta = teams[names[0]], teams[names[1]]
    def completed(team_id, tile_id):
        return len(database.get_completed_tiles_by_team_id_and_tile_id(team_id, tile_id))
    def team_points(team_id):
        with database.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT team_points FROM teams WHERE team_id = %s", (team_id,))
            return float(cursor.fetchone()[0])
    def post_dink(payload):
        response = ingest_client.post(TEST_DINK_ENDPOINT, json=payload)
        assert response.status_code == 200
        data = response.get_json()
        assert data["identity_status"] == "LINKED"
        return data
    def loot(quantity):
        return {"playerName": names[0], "dinkAccountHash": dink_hash, "type": "LOOT",
                "extra": {"items": [{"name": "Rehearsal Prize Drop", "quantity": quantity}]}}
    alpha_base, beta_base = team_points(alpha), team_points(beta)
    assert completed(alpha, drop_tile) == completed(beta, drop_tile) == 0
    payload = loot(1)
    assert post_dink(payload)["processing_status"] == "PROCESSED"
    assert completed(alpha, drop_tile) == 1 and completed(beta, drop_tile) == 0
    assert team_points(alpha) == alpha_base + 3
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT event_id FROM dink_events WHERE event_fingerprint = %s",
                       (dink.create_dink_event_fingerprint(payload),))
        first_event_id = cursor.fetchone()[0]
    after_drop = snapshot_scoring()
    response = ingest_client.post(TEST_DINK_ENDPOINT, json=payload)
    assert response.status_code == 200
    assert snapshot_scoring() == after_drop and team_points(alpha) == alpha_base + 3
    # A distinct delivery of the same drop after completion must not score twice.
    # Invalidating the first completion should reconcile the later eligible evidence.
    post_dink(loot(2))
    assert completed(alpha, drop_tile) == 1 and team_points(alpha) == alpha_base + 3
    with organiser.session_transaction() as session:
        reviewer_id = int(session["_user_id"])
    database.invalidate_bingo_evidence(
        subject_type="DINK_EVENT", subject_id=first_event_id,
        reason_code="INCORRECT_EVIDENCE", review_source="WEB",
        reviewer_id=reviewer_id, reviewer_name="Rehearsal Organiser",
        details="Synthetic invalidation and suppressed evidence replay")
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM evidence_invalidations WHERE subject_type = 'DINK_EVENT' AND subject_id = %s", (first_event_id,))
        assert cursor.fetchone()[0] == 1
    assert completed(alpha, drop_tile) == 1 and team_points(alpha) == alpha_base + 3
    assert completed(beta, drop_tile) == 0
    beta_hash = "synthetic-rehearsal-b-hash"
    for count, boss in enumerate(("Goblin", "Man", "Spider"), 1):
        result = dink.ingest_dink_event({"playerName": names[1], "dinkAccountHash": beta_hash,
            "type": "KILL_COUNT", "extra": {"boss": boss, "killCount": 1}})
        assert result["observations"] == count
        assert result["status"] == ("LINKED" if count == 3 else "PENDING")
    assert post_dink({"playerName": names[1], "dinkAccountHash": beta_hash, "type": "PET",
                     "extra": {"petName": "Rehearsal Prize Pet"}})["processing_status"] == "PROCESSED"
    assert completed(beta, pet_tile) == 1 and completed(alpha, pet_tile) == 0
    assert team_points(beta) == beta_base + 4

    print("REHEARSAL 8: dashboard and Discord evidence submission and actual staff review", flush=True)
    import hashlib
    import io
    import tempfile
    import uuid
    from pathlib import Path
    from PIL import Image
    from utils import manual_evidence_files
    from routes import user_routes as user_routes_module
    from cogs.UserCog import ManualEvidenceDetailsModal, ManualEvidenceSubmissionState
    from test_manual_evidence_discord import FakeAttachment, FakeInteraction
    def png(colour):
        buf = io.BytesIO()
        Image.new("RGB", (2, 2), colour).save(buf, format="PNG")
        return buf.getvalue()
    # Isolate storage to a temporary directory. The real evidence record, author,
    # review and scoring functions are not mocked. Existing file tests cover the resolver.
    with tempfile.TemporaryDirectory(prefix="ClanBeacon-rehearsal-evidence-") as evidence_dir:
        saved = []
        real_save = manual_evidence_files.save_manual_evidence_file
        def save_synthetic_evidence(file_bytes, filename):
            assert filename.lower().endswith(".png")
            unique_name = str(uuid.uuid4()) + ".png"
            local_path = Path(evidence_dir) / unique_name
            local_path.write_bytes(file_bytes)
            digest = hashlib.sha256(file_bytes).hexdigest()
            assert hashlib.sha256(local_path.read_bytes()).hexdigest() == digest
            saved.append(digest)
            return {"evidence_path": "uploads/manual_evidence/" + unique_name,
                    "evidence_sha256": digest}
        monkeypatch.setattr(manual_evidence_files, "save_manual_evidence_file", save_synthetic_evidence)
        for module in (user_routes_module, user_cog_module):
            if getattr(module, "save_manual_evidence_file", None) is real_save:
                monkeypatch.setattr(module, "save_manual_evidence_file", save_synthetic_evidence)
        def evidence_rows(name):
            with database.connect() as conn:
                cursor = conn.cursor()
                cursor.execute("""SELECT evidence_id, player_id, team_id, tile_id, condition_id,
                                  amount, status, submission_source, evidence_sha256
                                  FROM manual_evidence WHERE player_id = %s ORDER BY evidence_id""",
                               (player_ids[name],))
                return cursor.fetchall()
        web_bytes = png("red")
        response = client.post("/user/evidence/submit", data={
            "condition_id": str(manual_condition), "amount": "1", "description": "Synthetic web proof",
            "evidence_file": (io.BytesIO(web_bytes), "proof.png")}, content_type="multipart/form-data")
        assert response.status_code == 302
        rows = evidence_rows(names[0])
        assert len(rows) == 1
        web_id = rows[0][0]
        assert rows[0][1:] == (player_ids[names[0]], alpha, manual_tile, manual_condition,
                               1, "PENDING", "WEB", hashlib.sha256(web_bytes).hexdigest())
        assert completed(alpha, manual_tile) == 0
        response = organiser.post("/admin/dink_events", data={
            "action": "accept_manual_evidence", "evidence_id": str(web_id)})
        assert response.status_code == 302
        assert evidence_rows(names[0])[0][6] == "ACCEPTED"
        assert completed(alpha, manual_tile) == 1 and team_points(alpha) == alpha_base + 8
        def submit_discord(colour):
            attachment = FakeAttachment("proof.png", data=png(colour))
            state = ManualEvidenceSubmissionState(
                submitter_id=discord_ids[names[1]], submitter_name=names[1],
                player_id=player_ids[names[1]], player_name=names[1], screenshot=attachment,
                evidence_codeword=codeword, guild_id=111, channel_id=222)
            state.tile_id, state.tile_name = manual_tile, manual_label
            state.condition_id, state.condition_label = manual_condition, "Rehearsal Manual Proof"
            interaction = FakeInteraction(user_id=discord_ids[names[1]], display_name=names[1])
            async def submit():
                modal = ManualEvidenceDetailsModal(state)
                modal.amount._input_value = "1"
                modal.description._input_value = "Synthetic Discord proof"
                await modal.callback(interaction)
            asyncio.run(submit())
            assert state.submitted is True and attachment.read_calls == 1
            assert interaction.response.messages[-1]["ephemeral"] is True
            row = evidence_rows(names[1])[-1]
            assert row[1:] == (player_ids[names[1]], beta, manual_tile, manual_condition,
                               1, "PENDING", "DISCORD", hashlib.sha256(attachment.data).hexdigest())
            return row[0]
        rejected_id = submit_discord("blue")
        response = organiser.post("/admin/dink_events", data={
            "action": "reject_manual_evidence", "evidence_id": str(rejected_id),
            "reason_code": "INSUFFICIENT_EVIDENCE", "reason": "Synthetic rejection"})
        assert response.status_code == 302
        assert evidence_rows(names[1])[0][6] == "REJECTED"
        assert completed(beta, manual_tile) == 0 and team_points(beta) == beta_base + 4
        accepted_id = submit_discord("green")
        assert accepted_id != rejected_id
        response = organiser.post("/admin/dink_events", data={
            "action": "accept_manual_evidence", "evidence_id": str(accepted_id)})
        assert response.status_code == 302
        assert [row[6] for row in evidence_rows(names[1])] == ["REJECTED", "ACCEPTED"]
        assert completed(beta, manual_tile) == 1 and team_points(beta) == beta_base + 9
        assert len(saved) == 3 and len(set(saved)) == 3
    assert completed(alpha, pet_tile) == completed(beta, drop_tile) == 0
    assert snapshot_scoring()[1:3] == before_repeat[1:3]
    assert all(row[1:] == (0, 0) for row in snapshot_scoring()[3]
               if row[0] == player_ids[names[2]])
    print("REHEARSAL STAGE TWO: visibility, Dink drop/pet, replay, evidence submission and review PASS", flush=True)

    print("REHEARSAL 9: event conclusion and deadline protection", flush=True)
    from utils import final_results
    from io import BytesIO
    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute("""UPDATE bingo_config SET wom_competition_ends_at = clock_timestamp() - INTERVAL '1 minute'
                          WHERE config_id = 1 AND wom_competition_id = %s""", (competition_id,))
        assert cursor.rowcount == 1
        conn.commit()
    assert not dink.is_dink_tracking_active()
    assert database.is_wom_competition_ended()
    final_scoring = snapshot_scoring()
    final_points = (team_points(alpha), team_points(beta))
    response = ingest_client.post(TEST_DINK_ENDPOINT, json=loot(3))
    assert response.status_code == 200
    assert snapshot_scoring() == final_scoring
    assert (team_points(alpha), team_points(beta)) == final_points
    with pytest.raises(ValueError, match="WOM competition has ended"):
        database.add_manual_evidence(player_id=player_ids[names[0]], condition_id=pet_condition,
            amount=1, evidence_path="manual-evidence/late.png", evidence_sha256="a" * 64,
            submission_source="WEB", submitter_id=user_ids[names[0]], submitter_name=names[0])
    print("REHEARSAL 10: final results publication and actual history snapshot", flush=True)
    with database.connect() as conn:
        cursor = conn.cursor()
        for tid in (alpha, beta):
            cursor.execute("UPDATE teams SET team_webhook = %s WHERE team_id = %s",
                           (f"https://discord.com/api/webhooks/{tid}/synthetic", tid))
        conn.commit()
    sent = []
    def capture_send(url, message, board_image, discord_role_id=None, **kwargs):
        sent.append((url, message, board_image.read()))
    monkeypatch.setattr(final_results, "send_completion_webhook", capture_send)
    monkeypatch.setattr(final_results.board_renderer, "render_bingo_board",
                        lambda *args, **kwargs: BytesIO(b"synthetic board image"))
    result = final_results.publish_final_results_to_team_webhooks(
        published_by_user=SimpleNamespace(id=reviewer_id, username="Rehearsal Organiser"))
    assert result["sent_count"] == 2 and result["failed"] == []
    assert len(sent) == 2 and len({row[0] for row in sent}) == 2
    history_id = result["history_id"]
    history = database.get_bingo_history_record(history_id)
    assert history is not None
    rankings = history["leaderboard_snapshot"]["teams"]
    assert [(row["team_name"], float(row["bingo_points"])) for row in rankings] == [
        ("RehearsalBeta", final_points[1]), ("RehearsalAlpha", final_points[0])]
    assert history["board_snapshot"]["winning_team_id"] == beta
    assert len(history["board_snapshot"]["completed_coordinates"]) == 2
    print("REHEARSAL 11: reset ended event and import next roster", flush=True)
    def permanent_identity():
        with database.connect() as conn:
            cursor = conn.cursor()
            rows = []
            for query in ("SELECT * FROM users ORDER BY user_id",
                          "SELECT * FROM dashboard_link_codes ORDER BY user_id",
                          "SELECT * FROM dink_identities ORDER BY dink_account_hash",
                          "SELECT * FROM player_identity_resets ORDER BY player_id",
                          "SELECT * FROM dink_identity_resets ORDER BY dink_account_hash",
                          "SELECT player_id, player_name, wom_player_id, discord_user_id, discord_display_name, discord_username FROM players ORDER BY player_id"):
                cursor.execute(query)
                rows.append(cursor.fetchall())
            return rows
    identity_before = permanent_identity()
    database.reset_bingo_event_data(expected_competition_id=str(competition_id))
    assert permanent_identity() == identity_before
    assert database.get_bingo_history_record(history_id) == history
    with database.connect() as conn:
        cursor = conn.cursor()
        for table in ("teams", "tiles", "completed_tiles", "dink_events", "manual_evidence",
                      "wom_metric_state", "wom_condition_state", "bingo_config", "staff_review_decisions"):
            cursor.execute("SELECT COUNT(*) FROM " + table)
            assert cursor.fetchone()[0] == 0, table
        cursor.execute("SELECT team_id, deaths, gp_gained, tiles_completed, pet_count, player_points FROM players")
        assert cursor.fetchall() == [(None, 0, 0, 0, 0, 0)] * 3
    assert client.get("/user/team/RehearsalAlpha").status_code in (302, 403)
    result = database.import_wom_competition(competition_id + 1,
        {"RehearsalNext": [names[0], names[1]]}, "next-event-proof",
        {name.lower(): ids[name] for name in names[:2]},
        competition_starts_at=(now + timedelta(days=1)).isoformat(),
        competition_ends_at=(now + timedelta(days=2)).isoformat())
    assert result["imported"] and result["players_created"] == 0 and result["players_reused"] == 2
    assert permanent_identity() == identity_before
    assert database.get_bingo_history_record(history_id) == history
    for name in names:
        assert database.get_user_by_id(user_ids[name]).player_id == player_ids[name]
    assert client.get("/user/team/RehearsalNext").status_code == 200
    assert outsider.get("/user/team/RehearsalNext").status_code in (302, 403)
    assert not dink.is_dink_tracking_active()
    print("REHEARSAL STAGE THREE: deadline, publication, reset and returning registration PASS", flush=True)

@pytest.mark.parametrize("role", [None, "PLAYER", "ADMIN", "ORGANISER"],
                         ids=["anonymous", "player", "admin", "organiser"])
def test_legacy_full_database_reset_is_retired(monkeypatch, role):
    """No website caller may invoke the destructive database reset."""
    _create_unlink_test_character()
    app = create_app()
    app.config["TESTING"] = True
    client = app.test_client()
    if role is not None:
        username = "Retirement " + role
        uid = create_test_user(username, "test-password", account_role=role)
        login_user(client, username, "test-password")
        with client.session_transaction() as session:
            assert str(session["_user_id"]) == str(uid)
    assert not any(rule.rule == "/admin/reset_database" or
                   rule.endpoint.endswith(".reset_database")
                   for rule in app.url_map.iter_rules())

    def snapshot():
        with database.connect() as conn:
            cursor = conn.cursor()
            rows = []
            for table, key in (("users", "user_id"), ("players", "player_id"),
                               ("teams", "team_id"), ("dink_identities", "dink_account_hash"),
                               ("dashboard_link_codes", "user_id"), ("bingo_config", "config_id"),
                               ("bingo_history", "history_id")):
                cursor.execute(f"SELECT * FROM {table} ORDER BY {key}")
                rows.append(cursor.fetchall())
            return rows

    before = snapshot()
    assert all(before[i] for i in range(5))
    def forbidden_reset(*args, **kwargs):
        pytest.fail("Legacy website request attempted a destructive reset")
    monkeypatch.setattr(database, "reset_tables", forbidden_reset)
    for method in ("GET", "POST"):
        response = client.open("/admin/reset_database", method=method)
        assert response.status_code == 404
        assert snapshot() == before
    if role in ("ADMIN", "ORGANISER"):
        response = client.get("/admin/", follow_redirects=True)
        assert response.status_code == 200
        assert "/admin/reset_database" not in response.get_data(as_text=True)
    assert snapshot() == before

