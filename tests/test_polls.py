"""Tests for wisp coins from poll votes: the listener and the staff command.

Discord objects are fakes; the repositories are the real ones.
"""

from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pymysql
import pytest
from discord.ext import commands

import app
from cogs.polls import Polls, polls, polls_off
from db.database import Database
from db.lives import LifeRepo
from db.players import PlayerRepo
from db.polls import PollRepo
from db.settings import SettingsRepo
from wisp.life import new_egg
from wisp.rules import POLL_VOTE_POINTS

GUILD_ID = 100
POLLS_ID = 40
ELSEWHERE_ID = 41
FEED_ROLE = 60
VOTER_ID = 1
POLL_ID = 900
OTHER_POLL_ID = 901
NOW = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
NO_PING = discord.AllowedMentions.none().to_dict()

# ---
# Fakes
# ---


def make_channel(channel_id: int) -> MagicMock:
    channel = MagicMock(spec=discord.TextChannel)
    channel.id = channel_id
    channel.mention = f"<#{channel_id}>"
    channel.send = AsyncMock()
    return channel


class FakeServer:
    """A guild with a polls channel, another channel and members by id."""

    def __init__(self) -> None:
        self.polls = make_channel(POLLS_ID)
        self.here = make_channel(ELSEWHERE_ID)
        self.members: dict[int, MagicMock] = {}
        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = GUILD_ID
        self.guild.get_channel_or_thread.side_effect = {
            POLLS_ID: self.polls,
            ELSEWHERE_ID: self.here,
        }.get
        self.guild.get_member.side_effect = self.members.get
        self.guild.fetch_member = AsyncMock(
            side_effect=discord.NotFound(MagicMock(status=404), "Unknown")
        )

    def add(self, user_id: int, *role_ids: int, is_bot: bool = False) -> MagicMock:
        member = MagicMock(spec=discord.Member)
        member.id = user_id
        member.bot = is_bot
        member.roles = [
            MagicMock(spec=discord.Role, id=role_id) for role_id in role_ids
        ]
        self.members[user_id] = member
        return member


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(discord.utils, "utcnow", lambda: NOW)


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
    wisp_bot.lives = LifeRepo(db)
    wisp_bot.polls = PollRepo(db)
    monkeypatch.setattr(
        wisp_bot, "get_guild", lambda guild_id: {GUILD_ID: server.guild}.get(guild_id)
    )
    monkeypatch.setattr(wisp_bot, "report_error", AsyncMock())
    yield wisp_bot


async def ready(bot: app.WispBot, server: FakeServer) -> None:
    """A polls channel, a life, and a voter who can feed Wisp."""
    await bot.settings.update(GUILD_ID, polls_channel_id=POLLS_ID)
    await bot.settings.add_role(GUILD_ID, FEED_ROLE)
    await bot.lives.insert(GUILD_ID, new_egg(1, NOW))
    await bot.players.activate(GUILD_ID, VOTER_ID, NOW)
    server.add(VOTER_ID, FEED_ROLE)


def vote(
    message_id: int = POLL_ID, channel_id: int = POLLS_ID, user_id: int = VOTER_ID
) -> MagicMock:
    payload = MagicMock(spec=discord.RawPollVoteActionEvent)
    payload.guild_id = GUILD_ID
    payload.channel_id = channel_id
    payload.message_id = message_id
    payload.user_id = user_id
    return payload


async def balance(bot: app.WispBot, user_id: int = VOTER_ID) -> int:
    return (await bot.players.get(GUILD_ID, user_id)).balance


def make_ctx(bot: app.WispBot, server: FakeServer) -> MagicMock:
    ctx = MagicMock(spec=commands.Context)
    ctx.bot = bot
    ctx.guild = server.guild
    ctx.channel = server.here
    return ctx


async def invoke(command: Any, *args: Any) -> None:
    await command.callback(*args)


# ---
# Paying for a vote
# ---


async def test_a_first_vote_in_the_polls_channel_pays_and_counts_on_the_board(
    bot: app.WispBot, server: FakeServer
) -> None:
    await ready(bot, server)

    await Polls(bot).on_raw_poll_vote_add(vote())

    assert await balance(bot) == POLL_VOTE_POINTS == 2
    life = await bot.lives.current(GUILD_ID)
    assert life is not None and life.id is not None
    assert await bot.players.top_earners(GUILD_ID, life.id, 5) == [(VOTER_ID, 2)]
    server.polls.send.assert_not_awaited()


async def test_more_votes_in_the_same_poll_pay_nothing_more(
    bot: app.WispBot, server: FakeServer
) -> None:
    await ready(bot, server)
    cog = Polls(bot)

    await cog.on_raw_poll_vote_add(vote())
    await cog.on_raw_poll_vote_add(vote())

    assert await balance(bot) == POLL_VOTE_POINTS


async def test_each_poll_pays_once(bot: app.WispBot, server: FakeServer) -> None:
    await ready(bot, server)
    cog = Polls(bot)

    await cog.on_raw_poll_vote_add(vote(POLL_ID))
    await cog.on_raw_poll_vote_add(vote(OTHER_POLL_ID))

    assert await balance(bot) == 2 * POLL_VOTE_POINTS


async def test_a_poll_outside_the_polls_channel_pays_nothing(
    bot: app.WispBot, server: FakeServer
) -> None:
    await ready(bot, server)

    await Polls(bot).on_raw_poll_vote_add(vote(channel_id=ELSEWHERE_ID))

    assert await balance(bot) == 0


async def test_no_polls_channel_pays_nothing(
    bot: app.WispBot, server: FakeServer
) -> None:
    await ready(bot, server)
    await bot.settings.update(GUILD_ID, polls_channel_id=None)

    await Polls(bot).on_raw_poll_vote_add(vote())

    assert await balance(bot) == 0


async def test_a_member_who_cannot_feed_wisp_is_not_paid(
    bot: app.WispBot, server: FakeServer
) -> None:
    await ready(bot, server)
    server.add(VOTER_ID)

    await Polls(bot).on_raw_poll_vote_add(vote())

    assert await balance(bot) == 0


async def test_a_voter_who_left_the_server_is_ignored(
    bot: app.WispBot, server: FakeServer
) -> None:
    await ready(bot, server)
    server.members.clear()

    await Polls(bot).on_raw_poll_vote_add(vote())

    assert await balance(bot) == 0
    bot.report_error.assert_not_awaited()  # type: ignore[attr-defined]


async def test_a_vote_the_database_cannot_save_is_reported(
    bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    await ready(bot, server)
    error = pymysql.err.OperationalError(2013, "Lost connection")
    monkeypatch.setattr(bot.polls, "count_vote", AsyncMock(side_effect=error))

    await Polls(bot).on_raw_poll_vote_add(vote())

    bot.report_error.assert_awaited_once_with(  # type: ignore[attr-defined]
        server.guild, "paying for a poll vote", error
    )


# ---
# Staff command
# ---


async def test_staff_set_the_polls_channel_and_turn_it_off(
    bot: app.WispBot, server: FakeServer
) -> None:
    ctx = make_ctx(bot, server)

    await invoke(polls, ctx, server.polls)

    assert (await bot.settings.get(GUILD_ID)).polls_channel_id == POLLS_ID
    said = server.here.send.await_args
    assert said.args[0] == (
        f"♪ Voting in a poll in <#{POLLS_ID}> now pays 2 WC, once per poll."
    )
    assert said.kwargs["allowed_mentions"].to_dict() == NO_PING

    await invoke(polls_off, ctx)

    assert (await bot.settings.get(GUILD_ID)).polls_channel_id is None
    assert server.here.send.await_args.args[0] == "♪ Poll votes pay nothing now."
