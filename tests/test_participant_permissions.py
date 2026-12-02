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
from utils import database


@pytest.fixture(autouse=True)
def participant_test_database():
    assert os.getenv("PGDATABASE") == "danbot_test"

    assert os.getenv("PGHOST", "").strip().lower() in {
        "localhost",
        "127.0.0.1",
        "::1",
    }

    assert not any(
        os.getenv(key)
        for key in ("PGHOSTADDR", "PGSERVICE", "PGSERVICEFILE")
    )

    database.reset_tables()
    yield


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as test_client:
        yield test_client


def create_viewer(
    client,
    *,
    linked=True,
    assigned=False,
    account_role="PLAYER"
):
    database.add_team(
        "Private Roster Team",
        0,
        None
    )

    team = database.get_team_by_name(
        "Private Roster Team"
    )
    team_id = team[3]

    player_id = None

    if linked:
        database.add_player(
            "Permission Tester",
            0,
            0,
            0,
            team_id if assigned else None,
            0
        )

        player = database.get_player_by_name(
            "Permission Tester"
        )
        player_id = player[0]

    database.add_user(
        "Permission Viewer",
        "test-password"
    )

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE users
            SET account_role = %s,
                player_id = %s
            WHERE username = %s
            """,
            (
                account_role,
                player_id,
                "Permission Viewer"
            )
        )

    response = client.post(
        "/login",
        data={
            "username": "Permission Viewer",
            "password": "test-password"
        }
    )

    assert response.status_code == 302

    return player_id, team_id


@pytest.mark.parametrize(
    "linked",
    [False, True],
    ids=["unlinked", "linked_without_team"]
)
def test_non_participant_can_view_clean_board(
    client,
    linked
):
    create_viewer(client, linked=linked)

    response = client.get(
        "/board/",
        follow_redirects=False
    )

    assert response.status_code == 200

    html = response.get_data(as_text=True)

    assert "Current Board" in html
    assert "Private Roster Team" not in html
    assert "Team Data" not in html
    assert "Player Data" not in html
    assert "Submit Evidence" not in html


def test_non_participant_board_ignores_team_cookie(client):
    create_viewer(client)

    client.set_cookie(
        "teamname",
        "Private Roster Team"
    )

    response = client.get(
        "/board/",
        follow_redirects=False
    )

    assert response.status_code == 200

    html = response.get_data(as_text=True)

    assert "Private Roster Team" not in html


@pytest.mark.parametrize(
    "url",
    [
        "/user/team",
        "/user/team/Private%20Roster%20Team",
        "/user/player",
        "/user/player/Permission%20Tester",
        "/user/evidence/submit",
        "/user/leaderboard",
        "/board/Private%20Roster%20Team",
    ]
)
def test_linked_non_participant_cannot_access_event_pages(
    client,
    url
):
    create_viewer(client)

    response = client.get(
        url,
        follow_redirects=False
    )

    assert response.status_code in {302, 303, 403, 404}

    if response.status_code in {302, 303}:
        assert "/user/account" in response.location


def test_non_participant_cannot_request_team_progress(client):
    create_viewer(client)

    response = client.get(
        "/board/get_progress",
        query_string={
            "teamName": "Private Roster Team",
            "tileName": "Example Tile"
        }
    )

    assert response.status_code == 403


def test_team_assignment_grants_participant_access(client):
    player_id, team_id = create_viewer(client)

    database.change_player_team(
        player_id,
        team_id
    )

    response = client.get(
        "/board/",
        follow_redirects=False
    )

    assert response.status_code == 302
    assert "/board/Private%20Roster%20Team" in response.location

    response = client.get(
        "/user/team/Private%20Roster%20Team"
    )

    assert response.status_code == 200


def test_unassigned_admin_retains_event_access(client):
    create_viewer(
        client,
        linked=False,
        account_role="ADMIN"
    )

    response = client.get(
        "/user/team/Private%20Roster%20Team"
    )

    assert response.status_code == 200


def test_unassigned_player_can_link_dashboard_account():
    database.add_player(
        "Unassigned Link Tester",
        0,
        0,
        0,
        None,
        0
    )

    player = database.get_player_by_name(
        "Unassigned Link Tester"
    )

    discord_id = 987654321012345678

    database.link_player_to_discord(
        player[0],
        discord_id,
        "Link Tester",
        "link.tester"
    )

    database.add_user(
        "Unassigned Dashboard",
        "test-password"
    )

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT user_id
            FROM users
            WHERE username = %s
            """,
            ("Unassigned Dashboard",)
        )
        user_id = cursor.fetchone()[0]

    code = database.create_dashboard_link_code(
        user_id
    )

    result = database.redeem_dashboard_link_code(
        discord_id,
        code
    )

    assert result["user_id"] == user_id
    assert result["player_id"] == player[0]

    with database.connect() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT player_id
            FROM users
            WHERE user_id = %s
            """,
            (user_id,)
        )

        assert cursor.fetchone()[0] == player[0]

    linked_player = database.get_player_by_name(
        "Unassigned Link Tester"
    )

    assert linked_player[5] is None
    assert linked_player[7] == discord_id
