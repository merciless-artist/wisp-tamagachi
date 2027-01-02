"""Tests for the feeding pipeline and Wisp's House announcements.

Discord objects are fakes; the repositories are the real ones.
"""

import asyncio
import logging
import random
import re
from collections.abc import AsyncIterator, Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from discord.ext import commands

import app
from cogs import announce, feeding, pictures
from cogs.announce import BEGIN_AGAIN, BEGIN_ID, post_events
from cogs.feeding import Feeding
from cogs.share_links import ShareLinkResolver
from cogs.slots import SlotsButton
from cogs.studio import CARETAKER_PINGS_ID
from db.activity import ActivityRepo, InteractionKind
from db.beta import BetaRepo
from db.database import Database
from db.gifts import GiftRepo
from db.keepsakes import KeepsakeRepo
from db.lives import LifeRepo
from db.players import PlayerRepo
from db.settings import SettingsRepo
from db.story import LifeStoryRepo
from wisp import rules
from wisp.life import Event, EventKind, Life, Phase, new_egg
from wisp.links import ShareLink, Track, TrackKind
from wisp.rules import Stage

GUILD_ID = 100
FORUM_ID = 10
HOUSE_ID = 20
TRACKS_ID = 30
MEALTIME_ID = 50
QUALIFYING_ROLE = 7
OTHER_ROLE = 8
FIRST_USER = 1
SECOND_USER = 2

VIIBR_URL = "https://viibrmusic.com/songs/11111111-1111-1111-1111-111111111111"
VIIBR_URL_2 = "https://viibrmusic.com/songs/22222222-2222-2222-2222-222222222222"
SUNO_URL = "https://suno.com/song/33333333-3333-3333-3333-333333333333"
# With one member feeding him this week a viibrmusic.com track gives the most
# Health (TRACK_HEALTH_MAX, 20 instead of its 5 meal points), and every track
# the same per meal point.
ALONE_PER_POINT = rules.TRACK_HEALTH_MAX / rules.MEAL_POINTS[TrackKind.VIIBR]


# ---
# Fakes
# ---


class FakeServer:
    """A guild with Wisp's House and the Mealtime thread."""

    def __init__(self) -> None:
        self.house = MagicMock(spec=discord.TextChannel)
        self.house.send = AsyncMock()
        self.mealtime = MagicMock(spec=discord.Thread)
        self.mealtime.id = MEALTIME_ID
        self.mealtime.parent_id = FORUM_ID
        self.mealtime.archived = False
        self.mealtime.send = AsyncMock()
        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = GUILD_ID
        self.channels: dict[int, MagicMock] = {HOUSE_ID: self.house}
        self.guild.get_channel_or_thread.side_effect = self.channels.get

    async def fetch_channel(self, channel_id: int) -> MagicMock:
        threads = {MEALTIME_ID: self.mealtime}
        if channel_id not in threads:
            raise discord.NotFound(MagicMock(status=404), "Unknown Channel")
        return threads[channel_id]


def make_member(user_id: int = FIRST_USER, role_id: int = QUALIFYING_ROLE) -> MagicMock:
    role = MagicMock(spec=discord.Role)
    role.id = role_id
    member = MagicMock(spec=discord.Member)
    member.id = user_id
    member.bot = False
    member.roles = [role]
    member.display_name = f"Member{user_id}"
    member.mention = f"<@{user_id}>"
    return member


def make_channel(channel_id: int = TRACKS_ID) -> MagicMock:
    channel = MagicMock(spec=discord.TextChannel)
    channel.id = channel_id
    return channel


def make_thread(parent_id: int, thread_id: int = 999) -> MagicMock:
    thread = MagicMock(spec=discord.Thread)
    thread.id = thread_id
    thread.parent_id = parent_id
    return thread


class MessageFactory:
    """Builds fake messages with increasing ids in the fake guild."""

    def __init__(self, guild: MagicMock) -> None:
        self._guild = guild
        self._next_id = 5000

    def __call__(
        self,
        content: str,
        *,
        author: MagicMock | None = None,
        channel: MagicMock | None = None,
    ) -> MagicMock:
        self._next_id += 1
        message = MagicMock(spec=discord.Message)
        message.id = self._next_id
        message.guild = self._guild
        message.author = author if author is not None else make_member()
        message.channel = channel if channel is not None else make_channel()
        message.content = content
        return message


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


@pytest.fixture
def bot(
    db: Database, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> Iterator[app.WispBot]:
    wisp_bot = app.WispBot()
    wisp_bot.settings = SettingsRepo(db)
    wisp_bot.beta = BetaRepo(db)
    wisp_bot.lives = LifeRepo(db)
    wisp_bot.story = LifeStoryRepo(db)
    wisp_bot.players = PlayerRepo(db)
    wisp_bot.activity_log = ActivityRepo(db)
    wisp_bot.keepsakes = KeepsakeRepo(db)
    wisp_bot.gifts = GiftRepo(db)
    monkeypatch.setattr(wisp_bot, "get_guild", lambda _id: server.guild)
    monkeypatch.setattr(wisp_bot, "fetch_channel", server.fetch_channel)
    yield wisp_bot


@pytest.fixture
def cog(bot: app.WispBot) -> Feeding:
    return Feeding(bot)


@pytest.fixture
def message(server: FakeServer) -> MessageFactory:
    return MessageFactory(server.guild)


async def configure(
    bot: app.WispBot, *, roles: tuple[int, ...] = (QUALIFYING_ROLE,)
) -> None:
    await bot.settings.update(
        GUILD_ID,
        tracks_channel_id=TRACKS_ID,
        house_channel_id=HOUSE_ID,
        studio_forum_id=FORUM_ID,
        mealtime_thread_id=MEALTIME_ID,
    )
    for role_id in roles:
        await bot.settings.add_role(GUILD_ID, role_id)


async def activate(bot: app.WispBot, user_id: int = FIRST_USER) -> None:
    await bot.players.activate(GUILD_ID, user_id, discord.utils.utcnow())


async def start_life(
    bot: app.WispBot,
    *,
    phase: Phase = Phase.ALIVE,
    health: float = 50.0,
    egg_food: int = 0,
) -> Life:
    now = discord.utils.utcnow()
    life = new_egg(1, now)
    life.phase = phase
    if phase is Phase.ALIVE:
        life.stage = life.peak_stage = Stage.BABY
        life.hatched_at = life.stage_started_at = now
    life.health = health
    life.egg_food = egg_food
    return await bot.lives.insert(GUILD_ID, life)


@pytest.fixture
async def ready(bot: app.WispBot) -> Life:
    """A configured guild with a living Wisp and one activated member."""
    await configure(bot)
    await activate(bot)
    return await start_life(bot)


def sends_without_pinging(kwargs: dict[str, Any]) -> bool:
    """Whether a send used AllowedMentions.none() and nothing else but a file
    or buttons."""
    mentions = kwargs["allowed_mentions"]
    return set(kwargs) <= {"allowed_mentions", "file", "view"} and (
        mentions.to_dict() == discord.AllowedMentions.none().to_dict()
    )


def mentions_version(text: str, version: int) -> bool:
    return re.search(rf"(?<!\d){version}(?!\d)", text) is not None


async def current_life(bot: app.WispBot) -> Life:
    life = await bot.lives.current(GUILD_ID)
    assert life is not None
    return life


async def assert_nothing_fed(bot: app.WispBot) -> None:
    """Nothing was fed or recorded."""
    life = await current_life(bot)
    assert life.health == 50.0
    assert life.egg_food == 0
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert (player.lifetime_points, player.bond) == (0, 0)
    now = discord.utils.utcnow()
    assert await bot.activity_log.track_points_today(GUILD_ID, FIRST_USER, now) == 0


async def assert_untouched(bot: app.WispBot, server: FakeServer) -> None:
    """Nothing was fed, recorded or posted."""
    await assert_nothing_fed(bot)
    server.mealtime.send.assert_not_awaited()
    server.house.send.assert_not_awaited()


def assert_no_post(server: FakeServer) -> None:
    """Neither the House nor Mealtime got a post."""
    server.house.send.assert_not_awaited()
    server.mealtime.send.assert_not_awaited()


# ---
# Feeding
# ---


async def test_viibr_track_feeds_five_and_forwards(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    post = message(f"new one {VIIBR_URL}")

    await cog.on_message(post)

    life = await current_life(bot)
    assert life.health == 70.0
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert player.lifetime_points == 5
    assert player.balance == 5
    assert player.bond == rules.BOND_PER_VIIBR_TRACK
    now = discord.utils.utcnow()
    assert await bot.activity_log.track_points_today(GUILD_ID, FIRST_USER, now) == 5

    server.mealtime.send.assert_awaited_once()
    (text,) = server.mealtime.send.await_args.args
    first, second = text.split("\n")
    assert first == f"♪ <@{FIRST_USER}> fed WiSP ・ {VIIBR_URL}"
    assert second.startswith("This fed WiSP. Here's what it earned you: 5 WC")
    assert sends_without_pinging(server.mealtime.send.await_args.kwargs)
    assert post.method_calls == []
    server.house.send.assert_not_awaited()


async def test_a_fed_track_counts_as_beta_testing(
    cog: Feeding,
    bot: app.WispBot,
    message: MessageFactory,
    ready: Life,
) -> None:
    before = discord.utils.utcnow().replace(microsecond=0)

    await cog.on_message(message(f"new one {VIIBR_URL}"))

    assert (await bot.beta.last_active(GUILD_ID))[FIRST_USER] >= before


HELPER_ROLE = 60


def set_up_helper_role(server: FakeServer) -> MagicMock:
    """The guild's helper role, found by id; returns it."""
    role = MagicMock(spec=discord.Role)
    role.id = HELPER_ROLE
    server.guild.get_role.side_effect = {HELPER_ROLE: role}.get
    return role


async def test_a_fed_track_gives_the_helper_role(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)
    role = set_up_helper_role(server)
    author = make_member()
    author.add_roles = AsyncMock()

    await cog.on_message(message(VIIBR_URL, author=author))

    author.add_roles.assert_awaited_once_with(role, reason="Did something with WiSP")


async def test_a_track_that_does_not_feed_gives_no_helper_role(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)
    set_up_helper_role(server)
    author = make_member(role_id=OTHER_ROLE)
    author.add_roles = AsyncMock()

    await cog.on_message(message(VIIBR_URL, author=author))

    await assert_nothing_fed(bot)
    assert_no_post(server)
    author.add_roles.assert_not_awaited()


@pytest.mark.parametrize(
    ("roles", "banned", "feeds"),
    [
        ((QUALIFYING_ROLE, HELPER_ROLE), False, True),
        ((QUALIFYING_ROLE,), False, False),
        ((HELPER_ROLE,), False, False),
        ((QUALIFYING_ROLE, HELPER_ROLE), True, False),
    ],
)
async def test_a_caretaker_with_a_feeding_role_feeds_without_opening_the_board(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    roles: tuple[int, ...],
    banned: bool,
    feeds: bool,
) -> None:
    await configure(bot)
    await start_life(bot)
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)
    set_up_helper_role(server)
    if banned:
        until = discord.utils.utcnow() + timedelta(days=1)
        await bot.players.set_offense(GUILD_ID, FIRST_USER, 1, until, False)
    author = make_member()
    author.roles = [make_member(role_id=role_id).roles[0] for role_id in roles]

    await cog.on_message(message(VIIBR_URL, author=author))

    if feeds:
        assert (await current_life(bot)).health == 70.0
        server.mealtime.send.assert_awaited_once()
    else:
        await assert_untouched(bot, server)


@pytest.mark.parametrize("channel_id", [TRACKS_ID, HOUSE_ID])
async def test_a_track_wanting_the_caretaker_role_gets_its_button_once(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    channel_id: int,
) -> None:
    await configure(bot)
    await start_life(bot)
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)
    set_up_helper_role(server)
    first = message(VIIBR_URL, channel=make_channel(channel_id))
    second = message(VIIBR_URL_2, channel=make_channel(channel_id))

    await cog.on_message(first)
    await cog.on_message(second)

    await assert_untouched(bot, server)
    first.reply.assert_awaited_once()
    assert first.reply.await_args.args == (feeding.CARETAKER_OFFER,)
    sent = first.reply.await_args.kwargs
    assert [item.custom_id for item in sent["view"].children] == [CARETAKER_PINGS_ID]
    assert (
        sent["allowed_mentions"].to_dict() == discord.AllowedMentions.none().to_dict()
    )
    second.reply.assert_not_awaited()


def press_answering(post: MagicMock, presser: MagicMock) -> MagicMock:
    """A press of the Caretaker button under Wisp's answer to `post`."""
    interaction = MagicMock(spec=discord.Interaction)
    interaction.guild = post.guild
    interaction.user = presser
    interaction.message = MagicMock(spec=discord.Message)
    interaction.message.channel = post.channel
    interaction.message.reference.message_id = post.id
    post.channel.fetch_message = AsyncMock(return_value=post)
    return interaction


@pytest.mark.parametrize(("presser", "feeds"), [(FIRST_USER, True), (2, False)])
async def test_the_caretaker_button_feeds_the_track_it_answered_to_its_member_only(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    presser: int,
    feeds: bool,
) -> None:
    await configure(bot)
    await start_life(bot)
    post = message(VIIBR_URL)
    interaction = press_answering(post, make_member(presser))

    await cog.on_caretaker_button(interaction)
    await cog.on_caretaker_button(interaction)

    if feeds:
        assert (await current_life(bot)).health == 70.0
        server.mealtime.send.assert_awaited_once()
    else:
        await assert_untouched(bot, server)


async def test_the_caretaker_button_feeds_nothing_when_the_track_was_deleted(
    cog: Feeding, bot: app.WispBot, server: FakeServer, message: MessageFactory
) -> None:
    await configure(bot)
    await start_life(bot)
    post = message(VIIBR_URL)
    interaction = press_answering(post, make_member())
    post.channel.fetch_message.side_effect = discord.NotFound(
        MagicMock(status=404), "Unknown Message"
    )

    await cog.on_caretaker_button(interaction)

    await assert_untouched(bot, server)


@pytest.mark.parametrize(
    ("role_id", "helper_set", "alive"),
    [
        (OTHER_ROLE, True, True),
        (QUALIFYING_ROLE, False, True),
        (QUALIFYING_ROLE, True, False),
    ],
)
async def test_no_caretaker_button_when_it_would_not_help(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    role_id: int,
    helper_set: bool,
    alive: bool,
) -> None:
    await configure(bot)
    if alive:
        await start_life(bot)
    if helper_set:
        await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)
    set_up_helper_role(server)
    post = message(VIIBR_URL, author=make_member(role_id=role_id))

    await cog.on_message(post)

    post.reply.assert_not_awaited()
    assert_no_post(server)


async def test_a_caretaker_button_that_cannot_be_posted_is_reported_in_the_house(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
) -> None:
    await configure(bot)
    await start_life(bot)
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)
    set_up_helper_role(server)
    post = message(VIIBR_URL)
    post.reply.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Permissions"
    )

    await cog.on_message(post)

    (text,) = server.house.send.await_args.args
    assert text.startswith("Error in offering the Caretaker button: Forbidden")


async def test_a_fed_track_gives_no_helper_role_to_who_turned_it_off(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)
    await bot.players.set_help_pings_off(GUILD_ID, FIRST_USER, True)
    set_up_helper_role(server)
    author = make_member()
    author.add_roles = AsyncMock()

    await cog.on_message(message(VIIBR_URL, author=author))

    server.mealtime.send.assert_awaited_once()
    author.add_roles.assert_not_awaited()


async def test_a_helper_role_that_cannot_be_given_never_spoils_the_feed(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)
    set_up_helper_role(server)
    author = make_member()
    author.add_roles = AsyncMock(
        side_effect=discord.Forbidden(MagicMock(status=403), "Missing Permissions")
    )

    await cog.on_message(message(VIIBR_URL, author=author))

    assert (await current_life(bot)).health == 70.0
    server.mealtime.send.assert_awaited_once()
    server.house.send.assert_not_awaited()
    assert f"Could not give {FIRST_USER} the helper role" in caplog.text


async def test_a_fed_track_fills_health_and_restarts_its_stretch(
    cog: Feeding,
    bot: app.WispBot,
    message: MessageFactory,
    ready: Life,
) -> None:
    ready.health_stretch = 10800.0
    ready.wellbeing_stretch = 10800.0
    await bot.lives.save(GUILD_ID, ready)

    await cog.on_message(message(f"new one {VIIBR_URL}"))

    life = await current_life(bot)
    assert life.health == ready.health + 20.0
    assert life.health_stretch == 0.0
    assert life.wellbeing_stretch == 10800.0
    assert life.wellbeing == ready.wellbeing


class LowRng(random.Random):
    """An rng whose `uniform` always lands on the low end of its range."""

    def uniform(self, a: float, b: float) -> float:
        return a


async def test_a_fed_track_schedules_a_mess(
    cog: Feeding,
    bot: app.WispBot,
    message: MessageFactory,
    ready: Life,
) -> None:
    assert isinstance(cog.rng, random.Random)
    cog.rng = LowRng()

    await cog.on_message(message(f"new one {VIIBR_URL}"))

    life = await current_life(bot)
    assert life.mess_in == rules.MESS_DELAY_MIN.total_seconds()
    assert life.mess_left == 0.0


async def test_receipt_shows_what_a_hangry_feed_earned(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await configure(bot)
    await activate(bot)
    await start_life(bot, health=5.0)
    emojis = {"wisp_hangry": "<:wisp_hangry:1>", "wisp_coin_mini": "<:coin:3>"}
    monkeypatch.setattr(bot, "emoji", lambda name: emojis.get(name, ""))

    await cog.on_message(message(SUNO_URL))

    (text,) = server.mealtime.send.await_args.args
    assert text.split("\n")[1] == (
        "<:wisp_hangry:1> This fed WiSP. Here's what it earned you: "
        "<:coin:3> 1 WC ・ 1 slot spin"
    )
    (spin,) = server.mealtime.send.await_args.kwargs["view"].children
    assert isinstance(spin, SlotsButton)
    assert (spin.item.label, spin.item.custom_id) == ("Spin", "wisp:play:slots")


async def test_receipt_counts_viibr_bond(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await cog.on_message(message(VIIBR_URL))

    (text,) = server.mealtime.send.await_args.args
    assert text.split("\n")[1] == (
        "This fed WiSP. Here's what it earned you: "
        f"5 WC ・ {rules.BOND_PER_VIIBR_TRACK} bond ・ 1 slot spin"
    )


async def test_receipt_drops_the_spin_after_the_days_spins(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("cogs.feeding.SLOT_SPINS_PER_DAY", 0)

    await cog.on_message(message(SUNO_URL))

    (text,) = server.mealtime.send.await_args.args
    assert text.split("\n")[1] == "This fed WiSP. Here's what it earned you: 1 WC"


async def test_happy_mood_gets_the_happy_emoji(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        bot, "emoji", lambda name: {"wisp_happy": "<:wisp_happy:2>"}.get(name, "")
    )

    await cog.on_message(message(SUNO_URL))

    (text,) = server.mealtime.send.await_args.args
    assert text.split("\n")[1].startswith("<:wisp_happy:2> This fed WiSP.")


async def test_suno_track_feeds_one_no_bond(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await cog.on_message(message(SUNO_URL))

    assert (await current_life(bot)).health == 54.0
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert (player.lifetime_points, player.bond) == (1, 0)
    server.mealtime.send.assert_awaited_once()


async def test_staff_food_values_set_what_each_track_feeds(
    cog: Feeding,
    bot: app.WispBot,
    message: MessageFactory,
    ready: Life,
) -> None:
    await bot.settings.update(GUILD_ID, viibr_meal_points=8)

    await cog.on_message(message(VIIBR_URL))
    await cog.on_message(message(SUNO_URL))

    suno = rules.MEAL_POINTS[TrackKind.SUNO]
    health = 50.0 + (8 + suno) * ALONE_PER_POINT
    assert (await current_life(bot)).health == health == 86.0
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert player.lifetime_points == 8 + suno


async def test_unset_food_values_use_the_rules(
    cog: Feeding,
    bot: app.WispBot,
    message: MessageFactory,
    ready: Life,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rules, "MEAL_POINTS", {TrackKind.VIIBR: 7, TrackKind.SUNO: 2})
    await bot.settings.update(GUILD_ID, suno_meal_points=3)

    await cog.on_message(message(VIIBR_URL))
    await cog.on_message(message(SUNO_URL))

    assert (await current_life(bot)).health == 50.0 + (7 + 3) * ALONE_PER_POINT


def make_staff_context(bot: app.WispBot, server: FakeServer) -> MagicMock:
    ctx = MagicMock(spec=commands.Context)
    ctx.bot = bot
    ctx.guild = server.guild
    ctx.channel = MagicMock(spec=discord.TextChannel)
    ctx.channel.id = 60
    ctx.channel.send = AsyncMock()
    return ctx


async def test_food_command_saves_the_values(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    ctx = make_staff_context(bot, server)
    command: Any = feeding.set_food

    await command.callback(ctx, 12, 1)

    settings = await bot.settings.get(GUILD_ID)
    assert (settings.viibr_meal_points, settings.suno_meal_points) == (12, 1)
    ctx.channel.send.assert_awaited_once()
    assert ctx.channel.send.await_args.args == (
        "♪ Food values: viibrmusic.com track 12 meal points, "
        "Suno track 1 meal point.",
    )
    assert sends_without_pinging(ctx.channel.send.await_args.kwargs)
    server.house.send.assert_not_awaited()


async def test_the_food_command_joins_the_bot_with_the_feeding_cog(
    bot: app.WispBot,
) -> None:
    await feeding.setup(bot)

    assert bot.get_command("food") is feeding.set_food
    assert isinstance(bot.get_cog("Feeding"), Feeding)


async def test_no_feeder_role_is_passed_over_silently(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await cog.on_message(message(VIIBR_URL, author=make_member(role_id=OTHER_ROLE)))

    await assert_nothing_fed(bot)
    assert_no_post(server)


async def test_no_roles_configured_is_passed_over_silently(
    cog: Feeding, bot: app.WispBot, server: FakeServer, message: MessageFactory
) -> None:
    await configure(bot, roles=())
    await activate(bot)
    await start_life(bot)

    await cog.on_message(message(VIIBR_URL))

    await assert_nothing_fed(bot)
    assert_no_post(server)


async def test_not_activated_is_passed_over_silently(
    cog: Feeding, bot: app.WispBot, server: FakeServer, message: MessageFactory
) -> None:
    await configure(bot)
    await start_life(bot)

    await cog.on_message(message(VIIBR_URL))

    await assert_nothing_fed(bot)
    assert_no_post(server)


@pytest.mark.parametrize("offense", ["forever", "future"])
async def test_banned_is_passed_over_silently(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
    offense: str,
) -> None:
    until = discord.utils.utcnow() + timedelta(hours=1)
    await bot.players.set_offense(
        GUILD_ID,
        FIRST_USER,
        1,
        until if offense == "future" else None,
        offense == "forever",
    )

    await cog.on_message(message(VIIBR_URL))

    await assert_nothing_fed(bot)
    assert_no_post(server)


async def test_ban_landing_after_the_first_check_stops_the_feed(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    read_player = bot.players.get
    reads = 0

    async def get_then_ban(guild_id: int, user_id: int) -> Any:
        nonlocal reads
        player = await read_player(guild_id, user_id)
        reads += 1
        if reads == 1:
            await bot.players.set_offense(guild_id, user_id, 1, None, True)
        return player

    monkeypatch.setattr(bot.players, "get", get_then_ban)

    await cog.on_message(message(VIIBR_URL))

    monkeypatch.setattr(bot.players, "get", read_player)
    await assert_nothing_fed(bot)
    assert_no_post(server)


async def test_expired_ban_feeds_again(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    past = discord.utils.utcnow() - timedelta(hours=1)
    await bot.players.set_offense(GUILD_ID, FIRST_USER, 1, past, False)

    await cog.on_message(message(VIIBR_URL))

    assert (await current_life(bot)).health == 70.0


async def test_duplicate_track_is_passed_over_silently(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await cog.on_message(message(VIIBR_URL))
    await cog.on_message(message(f"again {VIIBR_URL}"))

    assert (await current_life(bot)).health == 70.0
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert (player.lifetime_points, player.bond) == (5, 10)
    server.mealtime.send.assert_awaited_once()
    server.house.send.assert_not_awaited()


# ---
# viibrmusic.com share links
# ---

SHARE_CODE = "bDBmywB5"
SHARE_URL = f"https://viibrmusic.com/s/{SHARE_CODE}"


@pytest.fixture
async def viibr_site(bot: app.WispBot) -> AsyncIterator[list[str]]:
    """A local viibrmusic.com whose share link names VIIBR_URL's song.

    It yields the paths it was asked for.
    """
    asked: list[str] = []

    async def share(request: web.Request) -> web.Response:
        asked.append(request.path)
        if request.match_info["code"] != SHARE_CODE:
            return web.Response(status=404)
        return web.Response(status=307, headers={"Location": VIIBR_URL})

    site = web.Application()
    site.router.add_get("/s/{code}", share)
    server = TestServer(site)
    await server.start_server()
    bot.share_links = ShareLinkResolver(
        origins={"viibrmusic.com": str(server.make_url("/"))}
    )
    try:
        yield asked
    finally:
        await bot.share_links.close()
        await server.close()


async def test_a_share_link_feeds_wisp_once_as_its_song(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
    viibr_site: list[str],
) -> None:
    await cog.on_message(message(f"new one {SHARE_URL}"))
    await cog.on_message(message(f"same song {VIIBR_URL}"))

    assert viibr_site == [f"/s/{SHARE_CODE}"]
    assert (await current_life(bot)).health == 70.0
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert (player.lifetime_points, player.bond) == (5, 10)
    server.mealtime.send.assert_awaited_once()
    (forwarded,) = server.mealtime.send.await_args.args
    assert SHARE_URL in forwarded
    assert VIIBR_URL not in forwarded
    server.house.send.assert_not_awaited()


async def test_a_share_link_for_no_song_is_passed_over_silently(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
    viibr_site: list[str],
) -> None:
    await cog.on_message(message("https://viibrmusic.com/s/zzzzzzzz"))

    assert viibr_site == ["/s/zzzzzzzz"]
    await assert_nothing_fed(bot)
    assert_no_post(server)


async def test_a_share_link_is_not_checked_for_a_member_who_cannot_feed(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
    viibr_site: list[str],
) -> None:
    await cog.on_message(message(SHARE_URL, author=make_member(role_id=OTHER_ROLE)))
    await cog.on_message(message(SHARE_URL, channel=make_channel(TRACKS_ID + 1)))

    assert viibr_site == []
    await assert_nothing_fed(bot)
    assert_no_post(server)


async def test_a_share_link_is_resolved_outside_the_guild_lock(
    cog: Feeding,
    bot: app.WispBot,
    message: MessageFactory,
    ready: Life,
    viibr_site: list[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    held: list[bool] = []
    resolve = bot.share_links.resolve

    async def resolve_and_check(link: ShareLink) -> Track | None:
        held.append(bot.guild_lock(GUILD_ID).locked())
        return await resolve(link)

    monkeypatch.setattr(bot.share_links, "resolve", resolve_and_check)

    await cog.on_message(message(SHARE_URL))

    assert held == [False]
    assert (await current_life(bot)).health == 70.0


async def test_an_unreachable_viibr_site_is_reported_in_the_house_and_not_fed(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    gone = TestServer(web.Application())
    await gone.start_server()
    origin = str(gone.make_url("/"))
    await gone.close()
    bot.share_links = ShareLinkResolver(origins={"viibrmusic.com": origin})
    post = message(SHARE_URL)

    try:
        await cog.on_message(post)
    finally:
        await bot.share_links.close()

    (report,) = [call.args[0] for call in server.house.send.await_args_list]
    assert report.startswith(
        "Error in checking a viibrmusic.com share link: ClientConnectorError"
    )
    post.channel.send.assert_not_called()
    server.mealtime.send.assert_not_awaited()
    assert (await current_life(bot)).health == 50.0
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert (player.lifetime_points, player.bond) == (0, 0)


async def test_daily_cap_clamps_then_passes_over_silently(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    now = discord.utils.utcnow()
    life_id = ready.id
    assert life_id is not None
    await bot.activity_log.record_interaction(
        GUILD_ID, life_id, FIRST_USER, InteractionKind.FEED, 0, 12, now
    )

    await cog.on_message(message(VIIBR_URL))
    await cog.on_message(message(VIIBR_URL_2))

    assert (await current_life(bot)).health == 50.0 + 3 * ALONE_PER_POINT
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert player.lifetime_points == 3
    assert await bot.activity_log.track_points_today(GUILD_ID, FIRST_USER, now) == 15
    server.mealtime.send.assert_awaited_once()
    server.house.send.assert_not_awaited()


async def test_the_meal_cap_doubles_while_sick(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    now = discord.utils.utcnow()
    assert ready.id is not None
    ready.cold_left = rules.SICK_FOR.total_seconds()
    ready.had_cold = True
    ready.health = 20.0
    await bot.lives.save(GUILD_ID, ready)
    await bot.activity_log.record_interaction(
        GUILD_ID,
        ready.id,
        FIRST_USER,
        InteractionKind.FEED,
        0,
        rules.DAILY_MEAL_CAP,
        now,
    )

    for song in range(1, 5):
        await cog.on_message(
            message(
                f"https://viibrmusic.com/songs/{song:08d}-4444-4444-4444-444444444444"
            )
        )

    assert (await current_life(bot)).health == 20.0 + 15 * ALONE_PER_POINT
    cap = rules.DAILY_MEAL_CAP + rules.SICK_EXTRA_MEAL_CAP
    assert await bot.activity_log.track_points_today(GUILD_ID, FIRST_USER, now) == cap
    assert server.mealtime.send.await_count == 3
    server.house.send.assert_not_awaited()


async def test_one_feed_per_message(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await cog.on_message(message(f"{SUNO_URL} and {VIIBR_URL}"))

    assert (await current_life(bot)).health == 54.0
    server.mealtime.send.assert_awaited_once()
    (text,) = server.mealtime.send.await_args.args
    assert SUNO_URL in text
    assert VIIBR_URL not in text


async def test_post_in_tracks_forum_thread_counts(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await cog.on_message(message(VIIBR_URL, channel=make_thread(parent_id=TRACKS_ID)))

    assert (await current_life(bot)).health == 70.0
    server.mealtime.send.assert_awaited_once()


async def test_a_track_in_his_house_feeds_him_like_the_track_drop(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await cog.on_message(message(VIIBR_URL, channel=make_channel(HOUSE_ID)))

    assert (await current_life(bot)).health == 70.0
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert (player.lifetime_points, player.bond) == (5, 10)
    server.mealtime.send.assert_awaited_once()
    server.house.send.assert_not_awaited()


@pytest.mark.parametrize(
    "places", [(HOUSE_ID, TRACKS_ID), (TRACKS_ID, HOUSE_ID)], ids=["house", "drop"]
)
async def test_a_track_posted_in_both_places_feeds_once(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
    places: tuple[int, int],
) -> None:
    for place in places:
        await cog.on_message(message(VIIBR_URL, channel=make_channel(place)))

    assert (await current_life(bot)).health == 70.0
    server.mealtime.send.assert_awaited_once()
    server.house.send.assert_not_awaited()


@pytest.mark.parametrize(
    "channel",
    [
        make_channel(999),
        make_thread(parent_id=999),
        make_thread(parent_id=HOUSE_ID),
    ],
    ids=["other-channel", "thread-of-other-channel", "thread-of-the-house"],
)
async def test_other_channels_ignored(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
    channel: MagicMock,
) -> None:
    await cog.on_message(message(VIIBR_URL, channel=channel))

    await assert_untouched(bot, server)


async def test_simultaneous_feeds_both_count(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await activate(bot, SECOND_USER)

    await asyncio.gather(
        cog.on_message(message(VIIBR_URL, author=make_member(FIRST_USER))),
        cog.on_message(message(VIIBR_URL_2, author=make_member(SECOND_USER))),
    )

    assert (await current_life(bot)).health == 90.0
    assert server.mealtime.send.await_count == 2
    for user_id in (FIRST_USER, SECOND_USER):
        assert (await bot.players.get(GUILD_ID, user_id)).lifetime_points == 5


async def record_track_feeders(
    bot: app.WispBot, life: Life, users: range, ago: timedelta
) -> None:
    """Record a track fed by each of `users`, `ago` before now."""
    assert life.id is not None
    at = discord.utils.utcnow() - ago
    for user_id in users:
        await bot.activity_log.record_interaction(
            GUILD_ID, life.id, user_id, InteractionKind.FEED, 0, 5, at
        )


@pytest.mark.parametrize(
    ("others", "health"),
    [(0, 70.0), (2, 70.0), (4, 62.8), (7, 58.0), (12, 54.92307692307692)],
)
async def test_a_track_fills_more_health_when_fewer_people_feed_him(
    cog: Feeding,
    bot: app.WispBot,
    message: MessageFactory,
    ready: Life,
    others: int,
    health: float,
) -> None:
    await record_track_feeders(bot, ready, range(10, 10 + others), timedelta(days=6))

    await cog.on_message(message(VIIBR_URL))

    assert (await current_life(bot)).health == pytest.approx(health)
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert (player.lifetime_points, player.balance) == (5, 5)


async def test_feeders_from_over_a_week_ago_do_not_count(
    cog: Feeding,
    bot: app.WispBot,
    message: MessageFactory,
    ready: Life,
) -> None:
    week = rules.ACTIVE_FEEDER_WINDOW
    await record_track_feeders(bot, ready, range(10, 30), week + timedelta(hours=1))

    await cog.on_message(message(VIIBR_URL))

    assert (await current_life(bot)).health == 70.0


async def test_snackers_do_not_count_as_track_feeders(
    cog: Feeding,
    bot: app.WispBot,
    message: MessageFactory,
    ready: Life,
) -> None:
    assert ready.id is not None
    now = discord.utils.utcnow()
    for user_id in range(10, 30):
        await bot.activity_log.record_interaction(
            GUILD_ID, ready.id, user_id, InteractionKind.SNACK, 0, 5, now
        )

    await cog.on_message(message(VIIBR_URL))

    assert (await current_life(bot)).health == 70.0


async def test_a_full_day_of_snacks_does_not_stop_a_track(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    assert ready.id is not None
    now = discord.utils.utcnow()
    await bot.activity_log.record_interaction(
        GUILD_ID,
        ready.id,
        FIRST_USER,
        InteractionKind.SNACK,
        0,
        rules.DAILY_SNACK_CAP,
        now,
    )

    await cog.on_message(message(VIIBR_URL))

    assert (await current_life(bot)).health == 70.0
    assert await bot.activity_log.track_points_today(GUILD_ID, FIRST_USER, now) == 5
    server.mealtime.send.assert_awaited_once()
    server.house.send.assert_not_awaited()


async def test_egg_feed_that_completes_starts_hatching_event(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
) -> None:
    await configure(bot)
    await activate(bot)
    await start_life(
        bot, phase=Phase.EGG, health=0.0, egg_food=rules.EGG_FOOD_NEEDED - 5
    )
    feeder = make_member()
    server.guild.get_member.side_effect = {FIRST_USER: feeder}.get

    await cog.on_message(message(VIIBR_URL, author=feeder))

    life = await current_life(bot)
    assert life.phase is Phase.HATCHING
    assert life.hatched_by == FIRST_USER
    cracking, won = server.house.send.await_args_list
    assert mentions_version(cracking.args[0], 1)
    assert won.args[0].startswith("♪ Member1 gets WiSP v1's Eggshell")
    assert all(sends_without_pinging(post.kwargs) for post in (cracking, won))
    kept = await bot.keepsakes.of(GUILD_ID, FIRST_USER)
    assert [keepsake.title for keepsake in kept] == ["WiSP v1's Eggshell"]
    server.mealtime.send.assert_awaited_once()


async def test_no_life_is_silent_and_the_key_is_not_recorded(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
) -> None:
    await configure(bot)
    await activate(bot)

    await cog.on_message(message(VIIBR_URL))

    assert_no_post(server)
    life = await start_life(bot)
    assert life.id is not None
    track = Track(TrackKind.VIIBR, VIIBR_URL.rsplit("/", 1)[1], VIIBR_URL)
    recorded = await bot.activity_log.record_feed(
        GUILD_ID, life.id, FIRST_USER, track, 5, 1, discord.utils.utcnow()
    )
    assert recorded is True


async def test_bot_authors_and_direct_messages_are_ignored(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    robot = make_member()
    robot.bot = True
    direct = message(VIIBR_URL)
    direct.guild = None

    await cog.on_message(message(VIIBR_URL, author=robot))
    await cog.on_message(direct)

    await assert_untouched(bot, server)


async def test_message_without_a_track_is_silent(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await cog.on_message(message("just chatting https://example.com/song"))

    await assert_untouched(bot, server)


async def test_chat_without_a_track_reads_no_settings(
    cog: Feeding,
    bot: app.WispBot,
    message: MessageFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    get = AsyncMock()
    monkeypatch.setattr(bot.settings, "get", get)

    await cog.on_message(message("just chatting"))

    get.assert_not_awaited()


async def test_finished_life_is_passed_over_silently(
    cog: Feeding, bot: app.WispBot, server: FakeServer, message: MessageFactory
) -> None:
    await configure(bot)
    await activate(bot)
    await start_life(bot, phase=Phase.DEAD)

    await cog.on_message(message(VIIBR_URL))

    assert_no_post(server)
    now = discord.utils.utcnow()
    assert await bot.activity_log.track_points_today(GUILD_ID, FIRST_USER, now) == 0


async def test_failed_forward_is_posted_in_mealtime_and_keeps_the_feed(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    server.mealtime.send.side_effect = [
        discord.HTTPException(MagicMock(status=400), "Invalid Form Body"),
        None,
    ]

    await cog.on_message(message(VIIBR_URL))

    assert (await current_life(bot)).health == 70.0
    assert server.mealtime.send.await_count == 2
    report = server.mealtime.send.await_args
    assert report.args[0].startswith(
        "Error in forwarding a track to Mealtime: HTTPException"
    )
    assert sends_without_pinging(report.kwargs)
    server.house.send.assert_not_awaited()


async def test_forward_failure_goes_to_the_house_when_mealtime_cannot_be_posted_to(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    server.mealtime.send.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Access"
    )

    await cog.on_message(message(VIIBR_URL))

    assert (await current_life(bot)).health == 70.0
    assert server.mealtime.send.await_count == 2
    server.house.send.assert_awaited_once()
    (report,) = server.house.send.await_args.args
    assert report.startswith("Error in forwarding a track to Mealtime: Forbidden")
    assert sends_without_pinging(server.house.send.await_args.kwargs)


async def test_forward_failure_without_a_mealtime_thread_goes_to_the_house(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await bot.settings.update(GUILD_ID, studio_forum_id=None)

    await cog.on_message(message(VIIBR_URL))

    server.mealtime.send.assert_not_awaited()
    (report,) = server.house.send.await_args.args
    assert report.startswith("Error in forwarding a track to Mealtime: StudioError")


@pytest.mark.parametrize("in_thread", [False, True])
async def test_a_listener_error_in_the_track_drop_is_posted_in_the_house(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
    monkeypatch: pytest.MonkeyPatch,
    in_thread: bool,
) -> None:
    channel = make_thread(TRACKS_ID) if in_thread else make_channel()
    channel.send = AsyncMock()
    post = message(VIIBR_URL, channel=channel)
    monkeypatch.setattr(
        bot.lives, "current", AsyncMock(side_effect=RuntimeError("bug"))
    )

    try:
        await cog.on_message(post)
    except RuntimeError:
        await bot.on_error("on_message", post)

    channel.send.assert_not_awaited()
    server.house.send.assert_awaited_once()
    assert server.house.send.await_args.args == (
        "Error in on_message: RuntimeError: bug",
    )


# ---
# Meeting Wisp
# ---


async def test_third_day_of_feeding_introduces_him_after_the_posts(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    assert ready.id is not None
    now = discord.utils.utcnow()
    for days in (2, 1):
        await bot.activity_log.record_interaction(
            GUILD_ID,
            ready.id,
            FIRST_USER,
            InteractionKind.PLAY,
            0,
            0,
            now - timedelta(days=days),
        )
    order: list[str] = []
    server.mealtime.send.side_effect = lambda *a, **k: order.append("mealtime")
    server.house.send.side_effect = lambda *a, **k: order.append("house")

    await cog.on_message(message(VIIBR_URL))

    assert order == ["mealtime", "house"]
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert player.met_at is not None
    assert (await current_life(bot)).growth == rules.GROWTH_PER_BOND_MOMENT
    (button,) = server.house.send.await_args.kwargs["view"].children
    assert button.item.custom_id == f"wisp:name:{FIRST_USER}"


async def test_first_day_of_feeding_does_not_introduce_him(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await cog.on_message(message(VIIBR_URL))

    server.house.send.assert_not_awaited()
    assert (await bot.players.get(GUILD_ID, FIRST_USER)).met_at is None


# ---
# Announcements
# ---


@pytest.fixture
def assets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(announce, "ASSETS_DIR", tmp_path)
    monkeypatch.setattr(pictures, "ASSETS_DIR", tmp_path)
    return tmp_path


def add_image(assets: Path, folder: str, name: str) -> None:
    target = assets / folder / f"{name}.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"png")


async def test_stage_up_posts_line_with_stage_image(
    bot: app.WispBot, server: FakeServer, ready: Life, assets: Path
) -> None:
    await configure(bot)
    add_image(assets, "stages", "child")

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.CHILD)])

    stage_post, _tv_wish = server.house.send.await_args_list
    (text,) = stage_post.args
    assert "child" in text
    assert sends_without_pinging(stage_post.kwargs)
    assert stage_post.kwargs["file"].filename == "child.png"


async def test_missing_image_means_text_only(
    bot: app.WispBot, server: FakeServer, ready: Life, assets: Path
) -> None:
    await configure(bot)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.TEEN)])

    stage_post, _tv_wish = server.house.send.await_args_list
    assert "file" not in stage_post.kwargs
    assert sends_without_pinging(stage_post.kwargs)


@pytest.mark.parametrize(
    ("folder", "name", "event"),
    [
        ("stages", "baby", Event(EventKind.HATCHED)),
        ("events", "hatched", Event(EventKind.HATCHED)),
    ],
)
async def test_hatched_image_falls_back_between_folders(
    bot: app.WispBot,
    server: FakeServer,
    ready: Life,
    assets: Path,
    folder: str,
    name: str,
    event: Event,
) -> None:
    await configure(bot)
    add_image(assets, folder, name)

    await post_events(bot, GUILD_ID, [event])

    hatch_post, _tv_wish = server.house.send.await_args_list
    assert hatch_post.kwargs["file"].filename == f"{name}.png"


def asks_to_begin_again(post: Any) -> bool:
    """Whether a House post is the Begin again question with its one button."""
    view = post.kwargs.get("view")
    return (
        post.args == (BEGIN_AGAIN,)
        and view is not None
        and [item.custom_id for item in view.children] == [BEGIN_ID]
    )


async def test_death_is_announced_then_staff_are_asked_and_no_egg_is_laid(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await configure(bot)
    add_image(assets, "events", "died")
    life = await start_life(bot, phase=Phase.DEAD, health=0.0)
    assert life.version == 1

    await post_events(bot, GUILD_ID, [Event(EventKind.DIED)])

    after = await current_life(bot)
    assert (after.version, after.phase) == (1, Phase.DEAD)
    assert server.house.send.await_count == 2
    died, question = server.house.send.await_args_list
    assert died.kwargs["file"].filename == "died.png"
    assert mentions_version(died.args[0], 1)
    assert asks_to_begin_again(question)
    sent = dict(question.kwargs)
    sent.pop("view")
    assert sends_without_pinging(sent)
    assert "file" not in sent


async def test_a_cold_egg_is_announced_then_staff_are_asked_and_no_egg_is_laid(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await configure(bot)
    await start_life(bot, phase=Phase.COLD, health=0.0)

    await post_events(bot, GUILD_ID, [Event(EventKind.EGG_COLD)])

    after = await current_life(bot)
    assert (after.version, after.phase) == (1, Phase.COLD)
    assert server.house.send.await_count == 2
    assert asks_to_begin_again(server.house.send.await_args_list[1])


async def test_a_repeated_death_event_asks_again_and_never_lays_an_egg(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await configure(bot)
    await start_life(bot, phase=Phase.DEAD, health=0.0)

    await post_events(bot, GUILD_ID, [Event(EventKind.DIED)])
    await post_events(bot, GUILD_ID, [Event(EventKind.DIED)])

    after = await current_life(bot)
    assert (after.version, after.phase) == (1, Phase.DEAD)
    questions = [
        post for post in server.house.send.await_args_list if asks_to_begin_again(post)
    ]
    assert len(questions) == 2


@pytest.mark.parametrize("kind", [EventKind.DIED, EventKind.EGG_COLD])
async def test_stale_ending_is_not_announced(
    bot: app.WispBot, server: FakeServer, ready: Life, assets: Path, kind: EventKind
) -> None:
    await configure(bot)

    await post_events(bot, GUILD_ID, [Event(kind)])

    server.house.send.assert_not_awaited()
    assert (await current_life(bot)).version == 1


async def test_a_missing_house_is_logged_once_and_no_egg_is_laid(
    bot: app.WispBot,
    server: FakeServer,
    assets: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await configure(bot)
    await bot.settings.update(GUILD_ID, house_channel_id=None)
    await start_life(bot, phase=Phase.DEAD, health=0.0)

    with caplog.at_level(logging.ERROR, logger="wisp"):
        await post_events(bot, GUILD_ID, [Event(EventKind.DIED)])

    after = await current_life(bot)
    assert (after.version, after.phase) == (1, Phase.DEAD)
    server.house.send.assert_not_awaited()
    assert caplog.text.count("Error in posting to WiSP's House") == 1


async def test_failed_house_posts_are_reported_and_no_egg_is_laid(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await configure(bot)
    await start_life(bot, phase=Phase.DEAD, health=0.0)
    server.house.send.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Access"
    )

    await post_events(bot, GUILD_ID, [Event(EventKind.DIED)])

    after = await current_life(bot)
    assert (after.version, after.phase) == (1, Phase.DEAD)
    posts = server.house.send.await_args_list
    assert len(posts) == 4
    for report in posts[1::2]:
        assert report.args[0].startswith("Error in posting to WiSP's House: Forbidden")
    assert asks_to_begin_again(posts[2])


async def test_no_events_posts_nothing(
    bot: app.WispBot, server: FakeServer, ready: Life
) -> None:
    await configure(bot)

    await post_events(bot, GUILD_ID, [])

    server.house.send.assert_not_awaited()


# ---
# Receipts in the track drop
# ---


def upload_happy_emoji(bot: app.WispBot) -> MagicMock:
    emoji = MagicMock(spec=discord.Emoji)
    emoji.name = rules.FED_REACTION
    bot.emojis_by_name = {rules.FED_REACTION: emoji}
    return emoji


async def test_a_fed_track_gets_wisps_reaction(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    emoji = upload_happy_emoji(bot)
    post = message(VIIBR_URL)

    await cog.on_message(post)

    post.add_reaction.assert_awaited_once_with(emoji)
    server.house.send.assert_not_awaited()


async def test_a_fed_track_gets_no_reaction_when_the_emoji_is_not_uploaded(
    cog: Feeding,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    post = message(VIIBR_URL)

    await cog.on_message(post)

    post.add_reaction.assert_not_awaited()
    server.house.send.assert_not_awaited()


async def test_a_refused_track_gets_no_reaction(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    upload_happy_emoji(bot)
    await cog.on_message(message(VIIBR_URL))
    repeat = message(VIIBR_URL)

    await cog.on_message(repeat)

    repeat.add_reaction.assert_not_awaited()
    server.house.send.assert_not_awaited()


async def test_a_failed_reaction_is_reported_in_the_house_and_keeps_the_feed(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    upload_happy_emoji(bot)
    post = message(VIIBR_URL)
    post.add_reaction.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Permissions"
    )

    await cog.on_message(post)

    assert (await current_life(bot)).health == 70.0
    server.mealtime.send.assert_awaited_once()
    server.house.send.assert_awaited_once()
    (text,) = server.house.send.await_args.args
    assert text.startswith("Error in reacting to a fed track: Forbidden")


async def test_a_staff_command_in_the_track_drop_is_left_alone(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await cog.on_message(message(f"!wisp food 5 1 {VIIBR_URL}"))
    await cog.on_message(message(f"!WISP {SUNO_URL}"))

    await assert_untouched(bot, server)
    track = Track(TrackKind.VIIBR, VIIBR_URL.rsplit("/", 1)[1], VIIBR_URL)
    assert ready.id is not None
    assert await bot.activity_log.record_feed(
        GUILD_ID, ready.id, FIRST_USER, track, 5, 1, discord.utils.utcnow()
    )


async def test_a_plain_message_in_the_track_drop_gets_nothing(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    upload_happy_emoji(bot)
    post = message("this one is on repeat all day")

    await cog.on_message(post)

    await assert_untouched(bot, server)
    post.add_reaction.assert_not_awaited()


async def test_a_track_staff_made_worth_nothing_is_passed_over_silently(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await bot.settings.update(GUILD_ID, viibr_meal_points=0)

    await cog.on_message(message(VIIBR_URL))

    await assert_nothing_fed(bot)
    assert_no_post(server)


async def test_a_frozen_wisp_is_still_fed(
    cog: Feeding,
    bot: app.WispBot,
    server: FakeServer,
    message: MessageFactory,
    ready: Life,
) -> None:
    await bot.settings.update(GUILD_ID, frozen=True)

    await cog.on_message(message(VIIBR_URL))

    assert (await current_life(bot)).health == 70.0
    server.mealtime.send.assert_awaited_once()
    server.house.send.assert_not_awaited()
