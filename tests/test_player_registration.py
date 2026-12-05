import asyncio
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import cogs.UserCog as user_cog_module
from cogs.UserCog import UserCog
from utils import database


@pytest.fixture(autouse=True)
def player_registration_test_database():
    if os.getenv("PGDATABASE") != "danbot_test":
        pytest.fail(
            "Player registration tests must only run against "
            "PGDATABASE=danbot_test"
        )

    database.reset_tables()
    yield


class FakeRegisterContext:
    def __init__(
        self,
        author_id=12345,
        display_name="Clan Nickname",
        username="discord.username",
        roles=None
    ):
        self.author = SimpleNamespace(
            id=author_id,
            display_name=display_name,
            name=username,
            roles=roles or []
        )

        self.deferred = False
        self.responses = []

    async def defer(self, ephemeral=False):
        self.deferred = True
        self.defer_ephemeral = ephemeral

    async def respond(
        self,
        content=None,
        **kwargs
    ):
        self.responses.append(
            {
                "content": content,
                **kwargs
            }
        )


def run_register(ctx, rsn):
    cog = UserCog(
        bot=None
    )

    return asyncio.run(
        UserCog.register.callback(
            cog,
            ctx,
            rsn
        )
    )


def create_player(player_name):
    database.add_team(
        "Registration Team",
        0,
        ""
    )

    team = database.get_team_by_name(
        "Registration Team"
    )

    database.add_player(
        player_name,
        0,
        0,
        0,
        team[3],
        0
    )

    return database.get_player_by_name(
        player_name
    )


def test_link_player_to_discord_stores_identity():
    player = create_player(
        "Link Tester"
    )

    database.link_player_to_discord(
        player[0],
        111111111111111111,
        "First Nickname",
        "first.username"
    )

    linked_player = database.get_player_by_name(
        "Link Tester"
    )

    assert linked_player[7] == 111111111111111111
    assert linked_player[10] == "First Nickname"
    assert linked_player[11] == "first.username"


def test_link_player_to_discord_allows_same_id_refresh():
    player = create_player(
        "Refresh Tester"
    )

    database.link_player_to_discord(
        player[0],
        222222222222222222,
        "Old Nickname",
        "old.username"
    )

    database.link_player_to_discord(
        player[0],
        222222222222222222,
        "New Nickname",
        "new.username"
    )

    linked_player = database.get_player_by_name(
        "Refresh Tester"
    )

    assert linked_player[7] == 222222222222222222
    assert linked_player[10] == "New Nickname"
    assert linked_player[11] == "new.username"


def test_link_player_to_discord_rejects_different_id():
    player = create_player(
        "Ownership Tester"
    )

    database.link_player_to_discord(
        player[0],
        333333333333333333,
        "Owner Nickname",
        "owner.username"
    )

    database.link_player_to_discord(
        player[0],
        444444444444444444,
        "Attacker Nickname",
        "attacker.username"
    )

    linked_player = database.get_player_by_name(
        "Ownership Tester"
    )

    assert linked_player[7] == 333333333333333333
    assert linked_player[10] == "Owner Nickname"
    assert linked_player[11] == "owner.username"


def test_register_refreshes_only_existing_discord_link(
    monkeypatch
):
    existing_player = (
        5,
        "Existing RSN",
        0,
        0,
        0,
        2,
        0,
        555555555555555555,
        0,
        None,
        "Old Nickname",
        "old.username"
    )

    link_calls = []
    link_options = []

    def successful_link(*args, **kwargs):
        link_calls.append(args)
        link_options.append(kwargs)
        return True

    monkeypatch.setattr(
        database,
        "get_player_by_discord_user_id",
        lambda discord_user_id: (
            existing_player
            if discord_user_id == 555555555555555555
            else None
        )
    )

    monkeypatch.setattr(
        database,
        "link_player_to_discord",
        successful_link
    )

    monkeypatch.setattr(
        user_cog_module,
        "get_group_member",
        lambda rsn: pytest.fail(
            "An already-linked Discord account should not "
            "look up the supplied RSN."
        )
    )

    ctx = FakeRegisterContext(
        author_id=555555555555555555,
        display_name="Updated Nickname",
        username="updated.username"
    )

    run_register(
        ctx,
        "existing rsn"
    )

    assert link_calls == [
        (
            5,
            555555555555555555,
            "Updated Nickname",
            "updated.username"
        )
    ]

    assert len(link_options) == 1
    assert link_options[0].get("refresh_only", False) is True
    assert link_options[0]["registration_started_at"] is not None

    assert len(ctx.responses) == 1
    assert (
        "already linked to **Existing RSN**"
        in ctx.responses[0]["content"]
    )


def test_register_new_link_stores_discord_names(
    monkeypatch
):
    player_tuple = (
        7,
        "New RSN",
        0,
        0,
        0,
        3,
        0,
        None,
        0,
        9001,
        None,
        None
    )

    team_tuple = (
        "New Team",
        0,
        "",
        3,
        777
    )

    link_calls = []
    link_options = []

    def successful_link(*args, **kwargs):
        link_calls.append(args)
        link_options.append(kwargs)
        return True

    monkeypatch.setattr(
        database,
        "get_player_by_discord_user_id",
        lambda discord_user_id: None
    )

    monkeypatch.setattr(
        database,
        "get_team_by_discord_role_id",
        lambda role_id: (
            team_tuple
            if role_id == 777
            else None
        )
    )

    monkeypatch.setattr(
        user_cog_module,
        "get_group_member",
        lambda rsn: {
            "displayName": "New RSN"
        }
    )

    monkeypatch.setattr(
        database,
        "get_player_by_name",
        lambda player_name: player_tuple
    )

    monkeypatch.setattr(
        database,
        "link_player_to_discord",
        successful_link
    )

    ctx = FakeRegisterContext(
        author_id=666666666666666666,
        display_name="New Clan Nickname",
        username="new.username",
        roles=[
            SimpleNamespace(
                id=777
            )
        ]
    )

    run_register(
        ctx,
        "New RSN"
    )

    assert link_calls == [
        (
            7,
            666666666666666666,
            "New Clan Nickname",
            "new.username"
        )
    ]

    assert len(link_options) == 1
    assert link_options[0].get("refresh_only", False) is False
    assert link_options[0]["registration_started_at"] is not None

    assert len(ctx.responses) == 1
    assert "Registration complete" in ctx.responses[0]["content"]


@pytest.mark.parametrize(
    "role_ids",
    [
        [],
        [777],
        [777, 888],
    ],
    ids=[
        "no_team_roles",
        "one_team_role",
        "multiple_team_roles",
    ]
)
def test_register_new_player_independent_of_team_roles(
    monkeypatch,
    role_ids
):
    for team_name, role_id in (
        ("Recognised Team One", 777),
        ("Recognised Team Two", 888),
    ):
        database.add_team(team_name, 0, "")

        team = database.get_team_by_name(team_name)

        database.set_team_discord_role_id(
            team[3],
            role_id
        )

        assert database.get_team_by_discord_role_id(
            role_id
        ) is not None

    monkeypatch.setattr(
        user_cog_module,
        "get_group_member",
        lambda rsn: {
            "displayName": "Unassigned RSN"
        }
    )

    ctx = FakeRegisterContext(
        roles=[
            SimpleNamespace(id=role_id)
            for role_id in role_ids
        ]
    )

    run_register(ctx, "Unassigned RSN")

    player = database.get_player_by_name(
        "Unassigned RSN"
    )

    assert player is not None
    assert player[5] is None
    assert player[7] == ctx.author.id
    assert player[10] == ctx.author.display_name
    assert player[11] == ctx.author.name

    assert len(ctx.responses) == 1
    assert ctx.responses[0]["ephemeral"] is True
    assert "Registration complete" in ctx.responses[0]["content"]


@pytest.mark.parametrize(
    "role_ids",
    [
        [],
        [777],
    ],
    ids=[
        "no_team_roles",
        "conflicting_team_role",
    ]
)
def test_register_preserves_existing_roster_assignment(
    monkeypatch,
    role_ids
):
    existing_player = create_player("Rostered RSN")

    database.add_team(
        "Different Registration Team",
        0,
        ""
    )

    different_team = database.get_team_by_name(
        "Different Registration Team"
    )

    database.set_team_discord_role_id(
        different_team[3],
        777
    )

    monkeypatch.setattr(
        user_cog_module,
        "get_group_member",
        lambda rsn: {
            "displayName": "Rostered RSN"
        }
    )

    ctx = FakeRegisterContext(
        roles=[
            SimpleNamespace(id=role_id)
            for role_id in role_ids
        ]
    )

    run_register(ctx, "Rostered RSN")

    player = database.get_player_by_name(
        "Rostered RSN"
    )

    assert player is not None
    assert player[0] == existing_player[0]
    assert player[5] == existing_player[5]
    assert player[7] == ctx.author.id

    assert len(ctx.responses) == 1
    assert ctx.responses[0]["ephemeral"] is True
    assert "Registration complete" in ctx.responses[0]["content"]



def test_stale_registration_attempt_cannot_restore_unlinked_character():
    player_id = create_player("Stale Register")[0]
    discord_id = 777777777777777777

    assert database.link_player_to_discord(
        player_id,
        discord_id,
        "Original Nickname",
        "original.username"
    ) is True

    original_attempt = (
        database.get_discord_registration_started_at()
    )

    # Reproduce the relevant state after an organiser unlink.
    with database.connect() as conn:
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO player_identity_resets (
                player_id,
                reset_at
            )
            VALUES (
                %s,
                clock_timestamp()
            )
            """,
            (player_id,)
        )

        cursor.execute(
            """
            UPDATE players
            SET discord_user_id = NULL,
                discord_display_name = NULL,
                discord_username = NULL
            WHERE player_id = %s
            """,
            (player_id,)
        )

        conn.commit()

    assert database.link_player_to_discord(
        player_id,
        discord_id,
        "Stale Nickname",
        "stale.username",
        refresh_only=True,
        registration_started_at=original_attempt
    ) is False

    assert database.link_player_to_discord(
        player_id,
        discord_id,
        "Stale New Link",
        "stale.new",
        registration_started_at=original_attempt
    ) is False

    assert database.get_player_by_discord_user_id(
        discord_id
    ) is None

    fresh_attempt = (
        database.get_discord_registration_started_at()
    )

    # Even a fresh refresh cannot establish a missing link.
    assert database.link_player_to_discord(
        player_id,
        discord_id,
        "Refresh Nickname",
        "refresh.username",
        refresh_only=True,
        registration_started_at=fresh_attempt
    ) is False

    assert database.link_player_to_discord(
        player_id,
        discord_id,
        "Fresh Nickname",
        "fresh.username",
        registration_started_at=fresh_attempt
    ) is True

    player = database.get_player_by_name("Stale Register")
    assert player[7] == discord_id
    assert player[10] == "Fresh Nickname"
    assert player[11] == "fresh.username"


def test_discord_id_cannot_be_claimed_by_second_character():
    owner_id = create_player("Discord Owner")[0]

    database.add_player(
        "Discord Claimant",
        0,
        0,
        0,
        None,
        0
    )

    claimant_id = database.get_player_by_name(
        "Discord Claimant"
    )[0]

    discord_id = 888888888888888888

    assert database.link_player_to_discord(
        owner_id,
        discord_id
    ) is True

    assert database.link_player_to_discord(
        claimant_id,
        discord_id
    ) is False

    assert database.get_player_by_discord_user_id(
        discord_id
    )[0] == owner_id

    assert database.get_player_by_name(
        "Discord Claimant"
    )[7] is None


@pytest.mark.parametrize(
    "existing_registration",
    [
        pytest.param(True, id="refresh-rejected"),
        pytest.param(False, id="new-link-rejected")
    ]
)
def test_register_does_not_report_success_when_link_rejected(
    monkeypatch,
    existing_registration
):
    player_id = create_player("Rejected Link")[0]
    discord_id = 999999999999999999

    if existing_registration:
        assert database.link_player_to_discord(
            player_id,
            discord_id
        ) is True

    monkeypatch.setattr(
        user_cog_module,
        "get_group_member",
        lambda rsn: {"displayName": "Rejected Link"}
    )

    calls = []

    def rejected_link(*args, **kwargs):
        calls.append((args, kwargs))
        return False

    monkeypatch.setattr(
        database,
        "link_player_to_discord",
        rejected_link
    )

    ctx = FakeRegisterContext(
        author_id=discord_id,
        display_name="Rejected Nickname",
        username="rejected.username"
    )

    run_register(ctx, "Rejected Link")

    assert len(calls) == 1
    assert (
        calls[0][1].get("refresh_only", False)
        is existing_registration
    )
    assert calls[0][1]["registration_started_at"] is not None

    assert len(ctx.responses) == 1

    message = ctx.responses[0]["content"]

    assert "Please run `/register` again" in message
    assert "Registration complete" not in message
    assert "have been refreshed" not in message

@pytest.mark.parametrize("mode", ["confirm", "cancel", "expired", "wrong-user", "active",
                                  "unknown-target", "missing-id", "wom-changed", "stale", "owned"])
def test_register_character_switch_confirmation(monkeypatch, mode):
    from types import SimpleNamespace
    import time
    discord_id = 987654321
    old = create_player("Switch Old")
    assert database.link_player_to_discord(old[0], discord_id, "Original", "original")
    database.add_player("Switch New", 0, 0, 0, None, 0)
    target = database.get_player_by_name("Switch New")
    if mode == "owned":
        assert database.link_player_to_discord(target[0], discord_id + 1)
    if mode == "active":
        with database.connect() as conn:
            cursor = conn.cursor()
            cursor.execute("""INSERT INTO bingo_config (config_id, wom_competition_id,
                wom_competition_starts_at, wom_competition_ends_at)
                VALUES (1, 123456, clock_timestamp() - INTERVAL '1 hour', clock_timestamp() + INTERVAL '1 hour')
                ON CONFLICT (config_id) DO UPDATE SET wom_competition_id = EXCLUDED.wom_competition_id,
                wom_competition_starts_at = EXCLUDED.wom_competition_starts_at,
                wom_competition_ends_at = EXCLUDED.wom_competition_ends_at""")
            conn.commit()
    lookups = []
    def wom_lookup(rsn):
        lookups.append(rsn)
        if mode == "unknown-target":
            return None
        if mode == "missing-id":
            return {"displayName": "Switch New"}
        return {"displayName": "Switch New", "id": 810901 if mode != "wom-changed" or len(lookups) == 1 else 810902}
    monkeypatch.setattr(user_cog_module, "get_group_member", wom_lookup)
    messages = []
    author = SimpleNamespace(id=discord_id, display_name="New Display", name="new-user")
    class Context:
        def __init__(self):
            self.author = author
            self.view = None
        async def defer(self, *, ephemeral=False):
            assert ephemeral
        async def respond(self, content, *, ephemeral=False, view=None):
            assert ephemeral
            messages.append(content)
            self.view = view
    class Response:
        async def defer(self, *, ephemeral=False):
            assert ephemeral
        async def send_message(self, content, *, ephemeral=False):
            assert ephemeral
            messages.append(content)
    class Followup:
        async def send(self, content, *, ephemeral=False):
            assert ephemeral
            messages.append(content)
    ctx = Context()
    async def scenario():
        await UserCog.register.callback(UserCog(bot=None), ctx, "Switch New")
        if mode in {"active", "unknown-target", "missing-id"}:
            assert ctx.view is None
            return
        assert ctx.view is not None
        assert "expires after 60 seconds" in messages[-1]
        assert database.get_player_by_discord_user_id(discord_id)[0] == old[0]
        if mode == "stale":
            with database.connect() as conn:
                cursor = conn.cursor()
                cursor.execute("INSERT INTO player_identity_resets (player_id, reset_at) VALUES (%s, clock_timestamp())", (old[0],))
                conn.commit()
        interaction = SimpleNamespace(user=author, response=Response(), followup=Followup())
        if mode == "wrong-user":
            interaction.user = SimpleNamespace(id=discord_id + 10)
        confirm, cancel = ctx.view.children
        if mode == "expired":
            # Patch only the module's monotonic function for the direct callback invocation.
            # The loop is not allowed to advance under the patched clock.
            original_clock = time.monotonic
            with monkeypatch.context() as patch:
                patch.setattr(time, "monotonic", lambda: original_clock() + 61)
                await confirm.callback(interaction)
        elif mode == "cancel":
            await cancel.callback(interaction)
            await confirm.callback(interaction)
        else:
            await confirm.callback(interaction)
            if mode == "confirm":
                await confirm.callback(interaction)
        ctx.view.stop()
    asyncio.run(scenario())
    expected = {
        "confirm": "Character switch complete", "cancel": "Character change cancelled",
        "expired": "no longer available", "wrong-user": "another participant",
        "active": "active Bingo event", "unknown-target": "not found",
        "missing-id": "no valid WOM identity", "wom-changed": "WOM character changed",
        "stale": "registration changed", "owned": "already linked to a Discord account"
    }[mode]
    assert any(expected in message for message in messages)
    current = database.get_player_by_discord_user_id(discord_id)
    assert current[0] == (target[0] if mode == "confirm" else old[0])
    if mode == "confirm":
        assert sum("Character switch complete" in m for m in messages) == 1
        assert current[9] == 810901
    else:
        assert all("Character switch complete" not in m for m in messages)
    if mode == "active":
        assert not lookups

