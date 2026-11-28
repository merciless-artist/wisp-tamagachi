"""Tests for beta testing: the join button, the staff command, what counts as
testing, the history backfill and the daily idle check.

Discord objects are fakes; the repositories are the real ones.
"""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pymysql
import pytest
from discord.ext import commands

import app
from cogs import beta as beta_cog
from cogs.beta import (
    BETA_JOIN_ID,
    JOIN_LABEL,
    BetaJoinButton,
    BetaTesting,
    beta,
    beta_off,
    post_text,
    sweep_testers,
)
from cogs.lifetest_runs import LifeTestRun
from db.activity import ActivityRepo, InteractionKind
from db.beta import BetaRepo
from db.database import Database
from db.players import PlayerRepo
from db.schema import create_tables
from db.settings import SettingsRepo
from wisp.links import Track, TrackKind
from wisp.rules import BETA_IDLE
from wisp.text import MESSAGE_LIMIT, text_length

GUILD_ID = 100
OTHER_GUILD_ID = 101
WAITING_ID = 30
FEEDBACK_ID = 31
ELSEWHERE_ID = 32
NEW_ROOM_ID = 33
BETA_ROLE = 55
OTHER_ROLE = 56
POST_ID = 70
NEW_POST_ID = 71
TESTER_ID = 1
SECOND_ID = 2
THIRD_ID = 3
NOW = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
NO_PING = discord.AllowedMentions.none().to_dict()
CLOSED = "♪ Beta testing isn't open right now."
ALREADY = "♪ You're already a beta tester."
WELCOME = (
    "♪ You're a beta tester now. Play with Wisp at least once every 14 days "
    "to keep the role."
)

# ---
# Fakes
# ---


def make_role(role_id: int, default: bool = False) -> MagicMock:
    role = MagicMock(spec=discord.Role)
    role.id = role_id
    role.mention = f"<@&{role_id}>"
    role.is_default.return_value = default
    return role


def make_channel(spec: type, channel_id: int) -> MagicMock:
    channel = MagicMock(spec=spec)
    channel.id = channel_id
    channel.mention = f"<#{channel_id}>"
    channel.send = AsyncMock(return_value=MagicMock(id=POST_ID))
    return channel


def not_found() -> discord.NotFound:
    return discord.NotFound(MagicMock(status=404), "Unknown")


def forbidden() -> discord.Forbidden:
    return discord.Forbidden(MagicMock(status=403), "Missing Permissions")


def server_error() -> discord.HTTPException:
    return discord.HTTPException(MagicMock(status=500), "boom")


class FakeServer:
    """A guild with the beta role, the waiting room and members fetched by id."""

    def __init__(self) -> None:
        self.role = make_role(BETA_ROLE)
        self.roles: dict[int, MagicMock] = {BETA_ROLE: self.role}
        self.members: dict[int, MagicMock] = {}
        self.fetch_errors: dict[int, discord.HTTPException] = {}
        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = GUILD_ID
        self.guild.get_role.side_effect = lambda role_id: self.roles.get(role_id)
        self.guild.get_channel_or_thread.return_value = None
        self.guild.fetch_member = AsyncMock(side_effect=self._fetch)
        self.waiting = make_channel(discord.TextChannel, WAITING_ID)
        self.feedback = make_channel(discord.ForumChannel, FEEDBACK_ID)
        self.here = make_channel(discord.TextChannel, ELSEWHERE_ID)
        self.post = MagicMock()
        self.post.edit = AsyncMock()
        self.waiting.get_partial_message.return_value = self.post

    def add(
        self, user_id: int, *role_ids: int, manage_guild: bool = False
    ) -> MagicMock:
        member = MagicMock(spec=discord.Member)
        member.id = user_id
        member.bot = False
        member.guild = self.guild
        member.roles = [make_role(role_id) for role_id in role_ids]
        member.guild_permissions = discord.Permissions(manage_guild=manage_guild)
        member.add_roles = AsyncMock()
        member.remove_roles = AsyncMock()
        self.members[user_id] = member
        return member

    async def _fetch(self, user_id: int) -> MagicMock:
        if user_id in self.fetch_errors:
            raise self.fetch_errors[user_id]
        if user_id not in self.members:
            raise not_found()
        return self.members[user_id]

    def sent(self, channel: MagicMock | None = None) -> list[str]:
        """What was posted in a channel, none of it able to ping."""
        texts = []
        for call in (channel or self.here).send.await_args_list:
            assert call.kwargs["allowed_mentions"].to_dict() == NO_PING
            texts.append(str(call.args[0]))
        return texts


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
    """Wisp's clock: set `clock[0]` to move time."""
    now = [NOW]
    monkeypatch.setattr(discord.utils, "utcnow", lambda: now[0])
    return now


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


@pytest.fixture
def bot(
    db: Database, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> Iterator[app.WispBot]:
    wisp_bot = app.WispBot()
    wisp_bot.settings = SettingsRepo(db)
    wisp_bot.players = PlayerRepo(db)
    wisp_bot.activity_log = ActivityRepo(db)
    wisp_bot.beta = BetaRepo(db)
    monkeypatch.setattr(
        wisp_bot, "get_guild", lambda guild_id: {GUILD_ID: server.guild}.get(guild_id)
    )
    monkeypatch.setattr(wisp_bot, "is_owner", AsyncMock(return_value=False))
    yield wisp_bot


async def open_beta(bot: app.WispBot) -> None:
    await bot.settings.update(
        GUILD_ID,
        beta_role_id=BETA_ROLE,
        waiting_room_channel_id=WAITING_ID,
        feedback_channel_id=FEEDBACK_ID,
    )


def make_ctx(bot: app.WispBot, server: FakeServer) -> MagicMock:
    ctx = MagicMock(spec=commands.Context)
    ctx.bot = bot
    ctx.guild = server.guild
    ctx.channel = server.here
    return ctx


async def invoke(command: Any, *args: Any) -> None:
    await command.callback(*args)


# ---
# The repository
# ---


async def test_activity_only_ever_moves_forward(bot: app.WispBot) -> None:
    repo = bot.beta
    await repo.mark_active(GUILD_ID, TESTER_ID, NOW)

    await repo.mark_active(GUILD_ID, TESTER_ID, NOW - timedelta(days=3))
    assert await repo.last_active(GUILD_ID) == {TESTER_ID: NOW}

    later = NOW + timedelta(hours=2, microseconds=500)
    await repo.mark_active(GUILD_ID, TESTER_ID, later)
    assert await repo.last_active(GUILD_ID) == {TESTER_ID: later.replace(microsecond=0)}
    assert await repo.last_active(OTHER_GUILD_ID) == {}


async def test_joining_again_starts_the_time_over(bot: app.WispBot) -> None:
    repo = bot.beta
    await repo.join(GUILD_ID, TESTER_ID, NOW)

    await repo.join(GUILD_ID, TESTER_ID, NOW - timedelta(days=1))

    assert await repo.joined(GUILD_ID) == {TESTER_ID: NOW - timedelta(days=1)}


async def test_leaving_forgets_the_tester_but_keeps_their_activity(
    bot: app.WispBot,
) -> None:
    repo = bot.beta
    await repo.join(GUILD_ID, TESTER_ID, NOW)
    await repo.join(GUILD_ID, SECOND_ID, NOW)
    await repo.mark_active(GUILD_ID, TESTER_ID, NOW)

    await repo.leave(GUILD_ID, TESTER_ID)

    assert await repo.joined(GUILD_ID) == {SECOND_ID: NOW}
    assert await repo.last_active(GUILD_ID) == {TESTER_ID: NOW}


async def test_candidates_are_testers_active_members_and_players(
    bot: app.WispBot,
) -> None:
    await bot.beta.join(GUILD_ID, TESTER_ID, NOW)
    await bot.beta.mark_active(GUILD_ID, SECOND_ID, NOW)
    await bot.players.activate(GUILD_ID, THIRD_ID, NOW)
    await bot.beta.mark_active(GUILD_ID, TESTER_ID, NOW)
    await bot.beta.join(OTHER_GUILD_ID, 9, NOW)

    assert await bot.beta.candidates(GUILD_ID) == {TESTER_ID, SECOND_ID, THIRD_ID}
    assert await bot.beta.candidates(OTHER_GUILD_ID) == {9}


async def test_the_backfill_reads_each_members_last_real_action(
    db: Database, bot: app.WispBot
) -> None:
    log = bot.activity_log
    day = timedelta(days=1)
    track = Track(TrackKind.SUNO, "suno:abc", "https://suno.com/s/abc")
    await log.record_interaction(
        GUILD_ID, 1, TESTER_ID, InteractionKind.PLAY, 0, 0, NOW - 5 * day
    )
    await log.record_interaction(
        GUILD_ID, 1, TESTER_ID, InteractionKind.CHAT, 0, 0, NOW - day
    )
    await log.record_interaction(
        GUILD_ID, 1, TESTER_ID, InteractionKind.POKE, 0, 0, NOW - day
    )
    await log.record_feed(GUILD_ID, 1, SECOND_ID, track, 1, 9, NOW - 4 * day)
    await db.execute(
        f"INSERT INTO {db.t('gift_attempts')} "
        "(guild_id, life_id, user_id, gift, kept, at) VALUES (%s, 1, %s, 'x', 1, %s)",
        (GUILD_ID, SECOND_ID, (NOW - 2 * day).replace(tzinfo=None)),
    )
    await db.execute(
        f"INSERT INTO {db.t('cravings')} (guild_id, user_id, day, snack, last_at) "
        "VALUES (%s, %s, %s, 'cheese', %s)",
        (GUILD_ID, THIRD_ID, NOW.date(), (NOW - 6 * day).replace(tzinfo=None)),
    )
    await db.execute(
        f"INSERT INTO {db.t('life_story')} "
        "(guild_id, life_id, kind, stage, member_id, at) VALUES "
        "(%s, 1, 'medicine', 'child', %s, %s), (%s, 1, 'medicine', 'child', NULL, %s), "
        "(%s, 1, 'hatched', 'baby', %s, %s)",
        (
            GUILD_ID,
            THIRD_ID,
            (NOW - 3 * day).replace(tzinfo=None),
            GUILD_ID,
            NOW.replace(tzinfo=None),
            GUILD_ID,
            TESTER_ID,
            NOW.replace(tzinfo=None),
        ),
    )
    await bot.beta.mark_active(GUILD_ID, SECOND_ID, NOW - 10 * day)
    await bot.beta.mark_active(OTHER_GUILD_ID, TESTER_ID, NOW)
    await log.record_interaction(
        OTHER_GUILD_ID, 1, TESTER_ID, InteractionKind.FEED, 0, 0, NOW - 9 * day
    )
    await db.execute(f"DELETE FROM {db.t('data_fixes')}")

    await create_tables(db)
    await create_tables(db)

    assert await bot.beta.last_active(GUILD_ID) == {
        TESTER_ID: NOW - 5 * day,
        SECOND_ID: NOW - 2 * day,
        THIRD_ID: NOW - 3 * day,
    }
    assert await bot.beta.last_active(OTHER_GUILD_ID) == {TESTER_ID: NOW}


async def test_the_beta_settings_are_saved(db: Database, bot: app.WispBot) -> None:
    await open_beta(bot)
    await bot.settings.update(GUILD_ID, beta_button_message_id=POST_ID)

    settings = await SettingsRepo(db).get(GUILD_ID)
    assert (
        settings.beta_role_id,
        settings.waiting_room_channel_id,
        settings.beta_button_message_id,
        settings.feedback_channel_id,
    ) == (BETA_ROLE, WAITING_ID, POST_ID, FEEDBACK_ID)


def test_the_repo_is_on_the_bot() -> None:
    assert isinstance(app.WispBot().beta, BetaRepo)


# ---
# The join button
# ---


async def press_join(
    bot: app.WispBot, server: FakeServer, member: MagicMock
) -> MagicMock:
    interaction = MagicMock(spec=discord.Interaction)
    interaction.client = bot
    interaction.guild = server.guild
    interaction.guild_id = GUILD_ID
    interaction.channel = server.waiting
    interaction.user = member
    interaction.response = MagicMock()
    interaction.response.is_done.return_value = True
    interaction.response.defer = AsyncMock()
    interaction.followup = MagicMock()
    interaction.followup.send = AsyncMock()
    await BetaJoinButton().callback(interaction)
    interaction.response.defer.assert_awaited_once_with()
    return interaction


def private_texts(interaction: MagicMock) -> list[str]:
    texts = []
    for call in interaction.followup.send.await_args_list:
        assert call.kwargs["ephemeral"] is True
        assert call.kwargs["allowed_mentions"].to_dict() == NO_PING
        texts.append(str(call.args[0]))
    return texts


async def test_the_button_says_beta_testing_is_closed_without_a_role(
    bot: app.WispBot, server: FakeServer
) -> None:
    member = server.add(TESTER_ID)

    pressed = await press_join(bot, server, member)

    assert private_texts(pressed) == [CLOSED]
    member.add_roles.assert_not_awaited()
    assert await bot.beta.joined(GUILD_ID) == {}


async def test_the_button_says_closed_when_the_role_was_deleted(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    del server.roles[BETA_ROLE]
    member = server.add(TESTER_ID)

    pressed = await press_join(bot, server, member)

    assert private_texts(pressed) == [CLOSED]
    member.add_roles.assert_not_awaited()


async def test_pressing_join_gives_the_role_and_starts_the_time(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    member = server.add(TESTER_ID)

    pressed = await press_join(bot, server, member)

    member.add_roles.assert_awaited_once_with(server.role, reason="Joined beta testing")
    assert await bot.beta.joined(GUILD_ID) == {TESTER_ID: NOW}
    assert private_texts(pressed) == [WELCOME]


async def test_a_tester_with_the_role_is_told_and_gets_a_row_once(
    bot: app.WispBot, server: FakeServer, clock: list[datetime]
) -> None:
    await open_beta(bot)
    member = server.add(TESTER_ID, BETA_ROLE)

    first = await press_join(bot, server, member)
    clock[0] = NOW + timedelta(days=2)
    again = await press_join(bot, server, member)

    assert private_texts(first) == private_texts(again) == [ALREADY]
    member.add_roles.assert_not_awaited()
    assert await bot.beta.joined(GUILD_ID) == {TESTER_ID: NOW}


async def test_a_join_that_fails_is_reported_and_records_nothing(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    member = server.add(TESTER_ID)
    member.add_roles.side_effect = forbidden()

    await press_join(bot, server, member)

    (report,) = server.sent(server.waiting)
    assert report.startswith("Error in the Join beta testing button: Forbidden:")
    assert await bot.beta.joined(GUILD_ID) == {}


async def test_the_button_is_rebuilt_from_its_fixed_custom_id() -> None:
    item = discord.ui.Button[discord.ui.View](label=JOIN_LABEL, custom_id=BETA_JOIN_ID)
    match = BetaJoinButton.__discord_ui_compiled_template__.fullmatch(BETA_JOIN_ID)
    assert match is not None

    rebuilt = await BetaJoinButton.from_custom_id(MagicMock(), item, match)

    assert (rebuilt.item.custom_id, rebuilt.item.label) == (BETA_JOIN_ID, JOIN_LABEL)


def test_the_post_text_is_plain_and_fits_one_message() -> None:
    text = post_text()

    assert text == (
        "♪ Want to help test Wisp?\n"
        "\n"
        "・Press the button to join beta testing.\n"
        "・Life gets busy, we get it. If you don't play with Wisp for 14 days, "
        "the Beta Testers role goes away on its own, no hard feelings.\n"
        "・When you're ready to test again, come back and press it."
    )
    assert text_length(text) < MESSAGE_LIMIT
    assert BETA_IDLE.days == 14


# ---
# Staff commands
# ---


async def run_beta(
    bot: app.WispBot, server: FakeServer, room: MagicMock | None = None
) -> str:
    """Run !wisp beta and return its answer, the last post."""
    await invoke(
        beta,
        make_ctx(bot, server),
        room or server.waiting,
        server.role,
        server.feedback,
    )
    return server.sent()[-1]


def post_view(call: Any) -> discord.ui.View:
    assert call.kwargs["allowed_mentions"].to_dict() == NO_PING
    view = call.kwargs["view"]
    assert isinstance(view, discord.ui.View) and view.timeout is None
    (button,) = view.children
    assert isinstance(button, BetaJoinButton)
    assert "embed" not in call.kwargs
    return view


async def test_beta_saves_the_settings_and_posts_the_button(
    bot: app.WispBot, server: FakeServer
) -> None:
    answer = await run_beta(bot, server)

    settings = await bot.settings.get(GUILD_ID)
    assert (
        settings.beta_role_id,
        settings.waiting_room_channel_id,
        settings.feedback_channel_id,
        settings.beta_button_message_id,
    ) == (BETA_ROLE, WAITING_ID, FEEDBACK_ID, POST_ID)
    call = server.waiting.send.await_args
    assert call.args == (post_text(),)
    post_view(call)
    assert answer == (
        "♪ Beta testing is open.\n"
        f"・Waiting room: <#{WAITING_ID}>, with the join button\n"
        f"・Beta role: <@&{BETA_ROLE}>\n"
        f"・Feedback channel: <#{FEEDBACK_ID}>\n"
        "・Testers who don't play with Wisp for 14 days lose the role\n"
        f"・Wisp needs Manage Roles, and his own role above <@&{BETA_ROLE}>."
    )


async def test_beta_again_edits_the_post_instead_of_posting_twice(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_beta(bot, server)

    await run_beta(bot, server)

    server.waiting.send.assert_awaited_once()
    server.waiting.get_partial_message.assert_called_once_with(POST_ID)
    edit = server.post.edit.await_args
    assert edit.kwargs["content"] == post_text()
    post_view(edit)


async def test_a_post_that_is_gone_is_posted_again(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, beta_button_message_id=POST_ID)
    room = make_channel(discord.TextChannel, NEW_ROOM_ID)
    room.get_partial_message.return_value.edit = AsyncMock(side_effect=not_found())
    room.send.return_value = MagicMock(id=NEW_POST_ID)

    await run_beta(bot, server, room)

    room.send.assert_awaited_once()
    settings = await bot.settings.get(GUILD_ID)
    assert (settings.waiting_room_channel_id, settings.beta_button_message_id) == (
        NEW_ROOM_ID,
        NEW_POST_ID,
    )


async def test_beta_refuses_everyone(bot: app.WispBot, server: FakeServer) -> None:
    await invoke(
        beta,
        make_ctx(bot, server),
        server.waiting,
        make_role(GUILD_ID, default=True),
        server.feedback,
    )

    assert server.sent() == [
        "♪ Everyone has that role, so it can't mark beta testers. Pick another role."
    ]
    assert (await bot.settings.get(GUILD_ID)).beta_role_id is None
    server.waiting.send.assert_not_awaited()


async def test_beta_off_clears_only_the_role(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_beta(bot, server)

    await invoke(beta_off, make_ctx(bot, server))

    settings = await bot.settings.get(GUILD_ID)
    assert settings.beta_role_id is None
    assert (
        settings.waiting_room_channel_id,
        settings.feedback_channel_id,
        settings.beta_button_message_id,
    ) == (WAITING_ID, FEEDBACK_ID, POST_ID)
    assert server.sent()[-1] == (
        "♪ Beta testing is closed. Wisp won't check testers, and the join "
        "button says it isn't open."
    )


def test_beta_off_is_its_subcommand_with_a_usage_line() -> None:
    assert beta.get_command("off") is beta_off
    assert beta.get_command("OFF") is beta_off
    assert beta.usage == "#waiting-room @role #feedback | off"


async def test_beta_loads_its_cog_command_and_button(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_dynamic_items = MagicMock()
    monkeypatch.setattr(bot, "add_dynamic_items", add_dynamic_items)
    add_cog = AsyncMock()
    monkeypatch.setattr(bot, "add_cog", add_cog)

    await beta_cog.setup(bot)

    add_dynamic_items.assert_called_once_with(BetaJoinButton)
    assert add_cog.await_args is not None
    (cog,) = add_cog.await_args.args
    assert isinstance(cog, BetaTesting)
    assert bot.get_command("beta") is beta
    assert bot.get_command("beta off") is beta_off
    assert "cogs.beta" in app.EXTENSIONS


# ---
# Feedback posts and poll votes
# ---


def make_message(
    server: FakeServer,
    channel: MagicMock,
    content: str = "the vault button did nothing",
    *,
    is_bot: bool = False,
) -> MagicMock:
    message = MagicMock(spec=discord.Message)
    message.guild = server.guild
    message.channel = channel
    message.content = content
    author = server.add(TESTER_ID)
    author.bot = is_bot
    message.author = author
    return message


def feedback_spot(kind: str) -> MagicMock:
    """The feedback channel itself as a text channel, or a post in its forum."""
    if kind == "text-channel":
        return make_channel(discord.TextChannel, FEEDBACK_ID)
    thread = make_channel(discord.Thread, 77)
    thread.parent_id = FEEDBACK_ID
    return thread


@pytest.mark.parametrize("kind", ["text-channel", "forum-post"])
async def test_a_post_in_the_feedback_channel_counts_as_testing(
    bot: app.WispBot, server: FakeServer, kind: str
) -> None:
    await open_beta(bot)

    await BetaTesting(bot).on_message(make_message(server, feedback_spot(kind)))

    assert await bot.beta.last_active(GUILD_ID) == {TESTER_ID: NOW}


@pytest.mark.parametrize(
    ("where", "content", "is_bot"),
    [
        ("elsewhere", "hello", False),
        ("feedback", "hello", True),
        ("feedback", "!wisp beta off", False),
    ],
    ids=["other-channel", "bot", "command"],
)
async def test_other_posts_do_not_count_as_testing(
    bot: app.WispBot, server: FakeServer, where: str, content: str, is_bot: bool
) -> None:
    await open_beta(bot)
    channel = server.feedback if where == "feedback" else server.here

    await BetaTesting(bot).on_message(
        make_message(server, channel, content, is_bot=is_bot)
    )

    assert await bot.beta.last_active(GUILD_ID) == {}


async def test_a_feedback_post_without_a_feedback_channel_does_not_count(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, beta_role_id=BETA_ROLE)

    await BetaTesting(bot).on_message(make_message(server, server.feedback))

    assert await bot.beta.last_active(GUILD_ID) == {}


def vote(guild_id: int | None, user_id: int = TESTER_ID) -> MagicMock:
    payload = MagicMock(spec=discord.RawPollVoteActionEvent)
    payload.guild_id = guild_id
    payload.user_id = user_id
    return payload


async def test_a_poll_vote_counts_as_testing(bot: app.WispBot) -> None:
    await open_beta(bot)
    cog = BetaTesting(bot)

    await cog.on_raw_poll_vote_add(vote(GUILD_ID))
    await cog.on_raw_poll_vote_add(vote(OTHER_GUILD_ID))
    await cog.on_raw_poll_vote_add(vote(None))

    assert await bot.beta.last_active(GUILD_ID) == {TESTER_ID: NOW}
    assert await bot.beta.last_active(OTHER_GUILD_ID) == {}


async def test_a_poll_vote_the_database_cannot_save_is_reported(
    bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    await bot.settings.update(GUILD_ID, house_channel_id=ELSEWHERE_ID)
    server.guild.get_channel_or_thread.return_value = server.here
    monkeypatch.setattr(
        bot.beta,
        "mark_active",
        AsyncMock(side_effect=pymysql.err.OperationalError(2013, "Lost")),
    )

    await BetaTesting(bot).on_raw_poll_vote_add(vote(GUILD_ID))

    (report,) = server.sent()
    assert report.startswith(
        "Error in counting a poll vote as testing: OperationalError:"
    )


# ---
# The daily idle check
# ---


async def idle_since(bot: app.WispBot, user_id: int, ago: timedelta) -> None:
    await bot.beta.mark_active(GUILD_ID, user_id, NOW - ago)


async def test_a_tester_idle_for_more_than_fourteen_days_loses_the_role(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    await bot.beta.join(GUILD_ID, TESTER_ID, NOW - timedelta(days=30))
    await idle_since(bot, TESTER_ID, BETA_IDLE + timedelta(seconds=1))
    member = server.add(TESTER_ID, BETA_ROLE)

    await sweep_testers(bot, server.guild, NOW)

    member.remove_roles.assert_awaited_once_with(
        server.role, reason="No Wisp testing for 14 days"
    )
    assert await bot.beta.joined(GUILD_ID) == {}
    server.here.send.assert_not_awaited()


async def test_a_tester_idle_for_exactly_fourteen_days_keeps_it(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    await idle_since(bot, TESTER_ID, BETA_IDLE)
    member = server.add(TESTER_ID, BETA_ROLE)

    await sweep_testers(bot, server.guild, NOW)

    member.remove_roles.assert_not_awaited()


async def test_staff_are_never_removed(bot: app.WispBot, server: FakeServer) -> None:
    await open_beta(bot)
    await idle_since(bot, TESTER_ID, timedelta(days=40))
    member = server.add(TESTER_ID, BETA_ROLE, manage_guild=True)

    await sweep_testers(bot, server.guild, NOW)

    member.remove_roles.assert_not_awaited()


async def test_a_member_whose_staff_check_fails_is_skipped(
    bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    await open_beta(bot)
    for user_id in (TESTER_ID, SECOND_ID):
        await idle_since(bot, user_id, timedelta(days=40))
    failing = server.add(TESTER_ID, BETA_ROLE)
    idle = server.add(SECOND_ID, BETA_ROLE)

    async def owner(member: discord.abc.User) -> bool:
        if member.id == TESTER_ID:
            raise server_error()
        return False

    monkeypatch.setattr(bot, "is_owner", owner)

    await sweep_testers(bot, server.guild, NOW)

    failing.remove_roles.assert_not_awaited()
    idle.remove_roles.assert_awaited_once()


async def test_someone_who_joined_again_recently_keeps_the_role(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    await idle_since(bot, TESTER_ID, timedelta(days=30))
    await bot.beta.join(GUILD_ID, TESTER_ID, NOW - timedelta(days=1))
    member = server.add(TESTER_ID, BETA_ROLE)

    await sweep_testers(bot, server.guild, NOW)

    member.remove_roles.assert_not_awaited()


@pytest.mark.parametrize(("days", "removed"), [(20, True), (3, False)])
async def test_a_tester_with_no_rows_goes_by_their_first_board(
    bot: app.WispBot, server: FakeServer, days: int, removed: bool
) -> None:
    await open_beta(bot)
    await bot.players.activate(GUILD_ID, TESTER_ID, NOW - timedelta(days=days))
    member = server.add(TESTER_ID, BETA_ROLE)

    await sweep_testers(bot, server.guild, NOW)

    assert member.remove_roles.await_count == int(removed)
    assert await bot.beta.joined(GUILD_ID) == {}


async def test_a_tester_first_seen_gets_a_fresh_start(
    bot: app.WispBot, server: FakeServer, clock: list[datetime]
) -> None:
    await open_beta(bot)
    await bot.players.set_name(GUILD_ID, TESTER_ID, "Myra")
    member = server.add(TESTER_ID, BETA_ROLE)

    await sweep_testers(bot, server.guild, NOW)

    member.remove_roles.assert_not_awaited()
    assert await bot.beta.joined(GUILD_ID) == {TESTER_ID: NOW}

    await sweep_testers(bot, server.guild, NOW + BETA_IDLE + timedelta(seconds=1))

    member.remove_roles.assert_awaited_once()


async def test_members_without_the_role_are_left_alone(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    await idle_since(bot, TESTER_ID, timedelta(days=40))
    await bot.players.set_name(GUILD_ID, SECOND_ID, "Sam")
    member = server.add(TESTER_ID, OTHER_ROLE)
    server.add(SECOND_ID)

    await sweep_testers(bot, server.guild, NOW)

    member.remove_roles.assert_not_awaited()
    assert await bot.beta.joined(GUILD_ID) == {}


async def test_a_tester_who_left_the_server_is_forgotten(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    await bot.beta.join(GUILD_ID, TESTER_ID, NOW - timedelta(days=1))
    await idle_since(bot, TESTER_ID, timedelta(days=1))

    await sweep_testers(bot, server.guild, NOW)

    assert await bot.beta.joined(GUILD_ID) == {}
    assert await bot.beta.last_active(GUILD_ID) == {TESTER_ID: NOW - timedelta(days=1)}


async def test_a_forbidden_removal_stops_the_check_and_is_reported_once(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    await bot.settings.update(GUILD_ID, house_channel_id=ELSEWHERE_ID)
    server.guild.get_channel_or_thread.return_value = server.here
    for user_id in (TESTER_ID, SECOND_ID):
        await bot.beta.join(GUILD_ID, user_id, NOW - timedelta(days=30))
        server.add(user_id, BETA_ROLE).remove_roles.side_effect = forbidden()

    await sweep_testers(bot, server.guild, NOW)

    (report,) = server.sent()
    assert report.startswith("Error in the beta testing check: Forbidden:")
    server.members[SECOND_ID].remove_roles.assert_not_awaited()
    assert set(await bot.beta.joined(GUILD_ID)) == {TESTER_ID, SECOND_ID}


async def test_a_forbidden_member_fetch_stops_the_check_and_is_reported_once(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    await bot.settings.update(GUILD_ID, house_channel_id=ELSEWHERE_ID)
    server.guild.get_channel_or_thread.return_value = server.here
    for user_id in (TESTER_ID, SECOND_ID):
        await bot.beta.join(GUILD_ID, user_id, NOW - timedelta(days=30))
    server.fetch_errors[TESTER_ID] = forbidden()
    idle = server.add(SECOND_ID, BETA_ROLE)

    await sweep_testers(bot, server.guild, NOW)

    (report,) = server.sent()
    assert report.startswith("Error in the beta testing check: Forbidden:")
    idle.remove_roles.assert_not_awaited()
    assert set(await bot.beta.joined(GUILD_ID)) == {TESTER_ID, SECOND_ID}


async def test_another_discord_failure_is_reported_and_the_check_goes_on(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    await bot.settings.update(GUILD_ID, house_channel_id=ELSEWHERE_ID)
    server.guild.get_channel_or_thread.return_value = server.here
    for user_id in (TESTER_ID, SECOND_ID):
        await bot.beta.join(GUILD_ID, user_id, NOW - timedelta(days=30))
    server.fetch_errors[TESTER_ID] = server_error()
    idle = server.add(SECOND_ID, BETA_ROLE)

    await sweep_testers(bot, server.guild, NOW)

    (report,) = server.sent()
    assert report.startswith("Error in the beta testing check: HTTPException:")
    idle.remove_roles.assert_awaited_once()
    assert set(await bot.beta.joined(GUILD_ID)) == {TESTER_ID}


async def test_without_a_beta_role_nobody_is_checked(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.beta.join(GUILD_ID, TESTER_ID, NOW - timedelta(days=30))
    server.add(TESTER_ID, BETA_ROLE)

    await sweep_testers(bot, server.guild, NOW)

    server.guild.fetch_member.assert_not_awaited()


async def test_the_check_runs_once_per_utc_day(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    await idle_since(bot, TESTER_ID, timedelta(days=40))
    member = server.add(TESTER_ID, BETA_ROLE)
    cog = BetaTesting(bot)

    await cog.run_sweeps(NOW)
    await cog.run_sweeps(NOW.replace(hour=23, minute=59))

    assert server.guild.fetch_member.await_count == 1
    member.remove_roles.assert_awaited_once()

    await cog.run_sweeps(NOW + timedelta(days=1))

    assert server.guild.fetch_member.await_count == 2


async def test_a_guild_with_a_test_life_running_is_skipped(
    bot: app.WispBot, server: FakeServer
) -> None:
    await open_beta(bot)
    await bot.beta.join(GUILD_ID, TESTER_ID, NOW - timedelta(days=30))
    member = server.add(TESTER_ID, BETA_ROLE)
    bot.test_runs[GUILD_ID] = MagicMock(spec=LifeTestRun)

    await BetaTesting(bot).run_sweeps(NOW)

    member.remove_roles.assert_not_awaited()


async def test_a_database_failure_is_reported_and_retried_the_same_day(
    bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    await open_beta(bot)
    await bot.settings.update(GUILD_ID, house_channel_id=ELSEWHERE_ID)
    server.guild.get_channel_or_thread.return_value = server.here
    await bot.beta.join(GUILD_ID, TESTER_ID, NOW - timedelta(days=30))
    member = server.add(TESTER_ID, BETA_ROLE)
    real_joined = bot.beta.joined
    monkeypatch.setattr(
        bot.beta,
        "joined",
        AsyncMock(side_effect=pymysql.err.OperationalError(2013, "Lost")),
    )
    cog = BetaTesting(bot)

    await cog.run_sweeps(NOW)

    (report,) = server.sent()
    assert report.startswith("Error in the beta testing check: OperationalError:")
    monkeypatch.setattr(bot.beta, "joined", real_joined)
    await cog.run_sweeps(NOW + timedelta(hours=1))
    member.remove_roles.assert_awaited_once()
