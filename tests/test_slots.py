"""Tests for the slot machine: its odds and pay, the spins a day and the room post.

Discord objects are fakes; the repositories are the real ones.
"""

import random
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

import app
from cogs import slots
from cogs.slots import SpinAgainButton, gif_path, pay_text, spins_left_text
from db.activity import ActivityRepo
from db.database import Database
from db.players import PlayerRepo
from db.settings import SettingsRepo
from db.slots import SlotRepo
from wisp.links import Track, TrackKind
from wisp.rules import SLOT_PAYOUTS, SLOT_SPINS_PER_DAY, SlotSymbol
from wisp.slots import LOSS_GIFS, OUTCOMES, Result, Spin, payout, spin
from wisp.text import daily_reset

GUILD_ID = 100
HOUSE_ID = 20
THREAD_ID = 70
USER_ID = 1
OTHER_USER_ID = 2
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
NO_PING = discord.AllowedMentions.none().to_dict()
WELCOME = "♪ This is your storage locker with Wisp"
CD_WIN = Spin(Result.WIN, SlotSymbol.CD, "wins/win-cd")
LOSS = Spin(Result.LOSS, None, "losses/loss-1")

# ---
# Pure rules
# ---


def test_every_result_has_its_gif_on_disk() -> None:
    landed = [spun for spun, _ in OUTCOMES if spun is not None]
    landed += [Spin(Result.LOSS, None, gif) for gif in LOSS_GIFS]
    for each in landed:
        assert gif_path(each).is_file(), each.gif


def test_the_bomb_is_never_wild_for_the_jackpot() -> None:
    results = {(spun.result, spun.symbol) for spun, _ in OUTCOMES if spun}
    assert (Result.JACKPOT, SlotSymbol.VIIBR) in results
    assert (Result.WILD, SlotSymbol.VIIBR) not in results
    assert all(
        symbol is not SlotSymbol.VIIBR
        for result, symbol in results
        if result is Result.WIN
    )


def test_payouts_follow_the_chart() -> None:
    assert SLOT_PAYOUTS == {
        SlotSymbol.NOTE: 1,
        SlotSymbol.HELMET: 1,
        SlotSymbol.CHEESE: 2,
        SlotSymbol.HEART: 2,
        SlotSymbol.NOU: 3,
        SlotSymbol.CD: 3,
        SlotSymbol.STAR: 5,
        SlotSymbol.FIRE: 5,
        SlotSymbol.VIIBR: 10,
    }
    wild = next(spun for spun, _ in OUTCOMES if spun and spun.result is Result.WILD)
    assert wild.base_points == SLOT_PAYOUTS[wild.symbol]  # type: ignore[index]


@pytest.mark.parametrize(
    ("base", "suno", "viibr"),
    [(0, 0, 0), (1, 1, 2), (2, 2, 3), (3, 3, 5), (5, 5, 8), (10, 10, 15)],
)
def test_viibr_spins_pay_half_again_rounded_up(
    base: int, suno: int, viibr: int
) -> None:
    assert payout(base, viibr=False) == suno
    assert payout(base, viibr=True) == viibr


def test_a_spin_pays_about_one_point_and_mostly_loses() -> None:
    rng = random.Random(7)
    landed = [spin(rng) for _ in range(20_000)]
    average = sum(each.base_points for each in landed) / len(landed)
    results = Counter(each.result for each in landed)
    assert 0.9 < average < 1.1
    assert 0.5 < results[Result.LOSS] / len(landed) < 0.6
    assert results[Result.JACKPOT] > 0
    assert {each.gif for each in landed if each.result is Result.LOSS} == set(LOSS_GIFS)


def test_pay_text() -> None:
    assert pay_text(LOSS, viibr=True, points=0) == "no luck this time"
    assert pay_text(CD_WIN, viibr=False, points=3) == "+3 points"
    assert (
        pay_text(CD_WIN, viibr=True, points=5)
        == "+3 points x1.5 ViiBR bonus = +5 points"
    )


def test_spins_left_text() -> None:
    assert spins_left_text(3, 1, NOW) == "2 spins left today."
    assert spins_left_text(2, 1, NOW) == "1 spin left today."
    assert spins_left_text(1, 1, NOW) == "Feed Wisp another track for another spin."
    assert spins_left_text(3, 3, NOW) == (
        f"That's all 3 spins for today. More {daily_reset(NOW)}."
    )


# ---
# Fakes
# ---


class FakeServer:
    """A guild with Wisp's House, which makes the member's room once."""

    def __init__(self) -> None:
        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = GUILD_ID
        self.thread = MagicMock(spec=discord.Thread)
        self.thread.id = THREAD_ID
        self.thread.parent_id = HOUSE_ID
        self.thread.archived = False
        self.thread.guild = self.guild
        self.thread.mention = f"<#{THREAD_ID}>"
        self.thread.send = AsyncMock()
        self.thread.add_user = AsyncMock()
        self.made = False
        self.house = MagicMock(spec=discord.TextChannel)
        self.house.id = HOUSE_ID
        self.house.create_thread = AsyncMock(side_effect=self._create_thread)
        self.house.send = AsyncMock()
        self.member = member_of(USER_ID)
        self.guild.get_channel_or_thread.side_effect = {HOUSE_ID: self.house}.get
        self.guild.get_member.side_effect = {USER_ID: self.member}.get

    def _create_thread(self, *, name: str, **_kwargs: Any) -> MagicMock:
        self.made = True
        self.thread.name = name
        return self.thread

    async def fetch_channel(self, channel_id: int) -> MagicMock:
        if not self.made or channel_id != THREAD_ID:
            raise discord.NotFound(MagicMock(status=404), "Unknown Channel")
        return self.thread

    def sends(self) -> list[Any]:
        """Every post in the room but its welcome, none of them able to ping."""
        sent = []
        for call in self.thread.send.await_args_list:
            if str(call.args[0]).startswith(WELCOME):
                continue
            assert call.kwargs["allowed_mentions"].to_dict() == NO_PING
            sent.append(call)
        return sent


def member_of(user_id: int) -> MagicMock:
    member = MagicMock(spec=discord.Member)
    member.id = user_id
    member.display_name = f"Member{user_id}"
    member.mention = f"<@{user_id}>"
    member.roles = []
    return member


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
    wisp_bot.slots = SlotRepo(db)
    monkeypatch.setattr(wisp_bot, "get_guild", lambda _id: server.guild)
    monkeypatch.setattr(wisp_bot, "fetch_channel", server.fetch_channel)
    yield wisp_bot


@pytest.fixture(autouse=True)
async def configured(bot: app.WispBot) -> None:
    await bot.settings.update(GUILD_ID, house_channel_id=HOUSE_ID)
    await bot.players.activate(GUILD_ID, USER_ID, NOW - timedelta(days=1))


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> list[datetime]:
    now = [NOW]
    monkeypatch.setattr(discord.utils, "utcnow", lambda: now[0])
    return now


@pytest.fixture(autouse=True)
def lands(monkeypatch: pytest.MonkeyPatch) -> list[Spin]:
    """Where the next spins land, in order; set before spinning."""
    queue: list[Spin] = []
    monkeypatch.setattr(slots, "spin", lambda _rng: queue.pop(0))
    return queue


def make_interaction(bot: app.WispBot, server: FakeServer) -> MagicMock:
    interaction = MagicMock(spec=discord.Interaction)
    interaction.client = bot
    interaction.guild = server.guild
    interaction.guild_id = GUILD_ID
    interaction.channel = server.thread
    interaction.user = server.member
    interaction.response = MagicMock()
    interaction.response.defer = AsyncMock()
    interaction.response.send_message = AsyncMock()
    interaction.response.is_done = MagicMock(return_value=True)
    interaction.followup = MagicMock()
    interaction.followup.send = AsyncMock()
    interaction.edit_original_response = AsyncMock()
    return interaction


def replies(interaction: MagicMock) -> list[str]:
    sent = []
    for call in interaction.followup.send.await_args_list:
        assert call.kwargs["ephemeral"] is True
        assert call.kwargs["allowed_mentions"].to_dict() == NO_PING
        sent.append(str(call.args[0]))
    return sent


async def feed(bot: app.WispBot, *kinds: TrackKind, at: datetime = NOW) -> None:
    for index, kind in enumerate(kinds):
        track = Track(kind, f"{kind}:{at.date()}-{index}", f"https://x.test/{index}")
        moment = at + timedelta(minutes=index)
        await bot.activity_log.record_feed(
            GUILD_ID, 1, USER_ID, track, 1, 900 + index, moment
        )


async def points(bot: app.WispBot) -> int:
    return (await bot.players.get(GUILD_ID, USER_ID)).lifetime_points


# ---
# Spinning
# ---


async def test_first_tracks_today_are_in_order_and_today_only(bot: app.WispBot) -> None:
    await feed(bot, TrackKind.SUNO, at=NOW - timedelta(days=1))
    await feed(bot, TrackKind.VIIBR, TrackKind.SUNO, TrackKind.VIIBR, TrackKind.SUNO)
    kinds = await bot.activity_log.first_tracks_today(GUILD_ID, USER_ID, NOW, 3)
    assert kinds == [TrackKind.VIIBR, TrackKind.SUNO, TrackKind.VIIBR]


async def test_no_track_no_spin(bot: app.WispBot, server: FakeServer) -> None:
    interaction = make_interaction(bot, server)
    await slots.start_slots(interaction)
    assert replies(interaction) == [slots._NO_SPINS]
    assert server.sends() == []


async def test_a_spin_posts_its_gif_and_pays(
    bot: app.WispBot, server: FakeServer, lands: list[Spin]
) -> None:
    await feed(bot, TrackKind.SUNO)
    lands.append(CD_WIN)
    interaction = make_interaction(bot, server)
    await slots.start_slots(interaction)
    (sent,) = server.sends()
    assert sent.args[0] == (
        f"♪ <@{USER_ID}> spun the slots ・ +3 points\n"
        "Feed Wisp another track for another spin."
    )
    assert sent.kwargs["file"].filename == "win-cd.gif"
    assert sent.kwargs["view"].children == []
    assert replies(interaction) == [f"♪ Your spin is in <#{THREAD_ID}>."]
    assert await points(bot) == 3


async def test_a_viibr_spin_pays_the_bonus_and_offers_another(
    bot: app.WispBot, server: FakeServer, lands: list[Spin]
) -> None:
    await feed(bot, TrackKind.VIIBR, TrackKind.SUNO)
    lands.append(CD_WIN)
    await slots.start_slots(make_interaction(bot, server))
    (sent,) = server.sends()
    assert "+3 points x1.5 ViiBR bonus = +5 points\n1 spin left today." in sent.args[0]
    (again,) = sent.kwargs["view"].children
    assert isinstance(again, SpinAgainButton)
    assert again.user_id == USER_ID
    assert await points(bot) == 5


async def test_spin_again_uses_the_next_tracks_spin(
    bot: app.WispBot, server: FakeServer, lands: list[Spin]
) -> None:
    await feed(bot, TrackKind.VIIBR, TrackKind.SUNO)
    lands.extend([LOSS, CD_WIN])
    await slots.start_slots(make_interaction(bot, server))
    pressed = make_interaction(bot, server)
    await SpinAgainButton(USER_ID).callback(pressed)
    pressed.edit_original_response.assert_awaited_once_with(view=None)
    first, second = server.sends()
    assert "no luck this time" in first.args[0]
    assert "+3 points\n" in second.args[0]
    assert replies(pressed) == []
    assert await points(bot) == 3


async def test_only_three_spins_a_day(
    bot: app.WispBot, server: FakeServer, lands: list[Spin], clock: list[datetime]
) -> None:
    await feed(bot, *[TrackKind.SUNO] * (SLOT_SPINS_PER_DAY + 1))
    lands.extend([LOSS] * SLOT_SPINS_PER_DAY)
    for _ in range(SLOT_SPINS_PER_DAY):
        await slots.start_slots(make_interaction(bot, server))
    late = make_interaction(bot, server)
    await slots.start_slots(late)
    assert len(server.sends()) == SLOT_SPINS_PER_DAY
    assert replies(late) == [
        f"♪ That's all 3 spins for today. More {daily_reset(NOW)}."
    ]
    clock[0] = NOW + timedelta(days=1)
    tomorrow = make_interaction(bot, server)
    await slots.start_slots(tomorrow)
    assert replies(tomorrow) == [slots._NO_SPINS]


async def test_spin_again_is_only_for_its_member(
    bot: app.WispBot, server: FakeServer
) -> None:
    other = make_interaction(bot, server)
    other.user = member_of(OTHER_USER_ID)
    assert await SpinAgainButton(USER_ID).interaction_check(other) is False
    other.response.send_message.assert_awaited_once_with(
        slots._SOMEONE_ELSES, ephemeral=True
    )


async def test_a_member_who_has_not_joined_cannot_spin(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.member = member_of(OTHER_USER_ID)
    interaction = make_interaction(bot, server)
    await slots.start_slots(interaction)
    assert replies(interaction)[0].startswith("♪ Open /wisp board first")
