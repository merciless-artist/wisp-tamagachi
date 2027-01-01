"""The limits on his AI, his buttons and games, and staff's `!wisp limits`."""

import random
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

import app
from ai.chain import AIChain, ProviderError
from ai.prompt import Prompt
from cogs import limits as limits_cog
from db.database import Database
from db.settings import SettingsRepo
from wisp import rules
from wisp.limits import (
    BUSY_LINES,
    EGG_SLOW_LINE,
    SLOW_LINES,
    TIRED_EGG_LINES,
    TIRED_LINES,
    AIGate,
    GameGate,
    Limits,
    PressGate,
    Verdict,
    game_wait_line,
    limit_line,
    limits_from_json,
    limits_to_json,
)

GUILD = 100
OTHER_GUILD = 200
ALICE = 1
BOB = 2
NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)

# ---
# The numbers
# ---


def test_limits_round_trip_and_keep_only_changes() -> None:
    assert limits_to_json(Limits()) is None
    changed = Limits(member_day=5, game_gap=60)
    saved = limits_to_json(changed)
    assert saved == '{"game_gap": 60, "member_day": 5}'
    assert limits_from_json(saved) == changed


@pytest.mark.parametrize(
    "saved",
    [None, "", "not json", "[1, 2]", '{"member_day": 0}', '{"member_day": "5"}'],
)
def test_unreadable_limits_are_the_defaults(saved: str | None) -> None:
    assert limits_from_json(saved) == Limits()


def test_unknown_saved_limits_are_ignored() -> None:
    assert limits_from_json('{"nope": 3, "server_day": 9}') == Limits(server_day=9)


def test_his_lines_have_no_em_dash_and_no_unicode_emoji() -> None:
    lines = (*TIRED_LINES, *TIRED_EGG_LINES, *BUSY_LINES, *SLOW_LINES, EGG_SLOW_LINE)
    for line in lines:
        assert "—" not in line
        assert all(ord(char) < 0x2000 or char in "♪" for char in line), line


# ---
# His AI
# ---


def test_a_member_gets_their_daily_share_then_is_tired() -> None:
    gate = AIGate()
    limits = Limits(member_day=2, member_minute=100)
    assert gate.claim(GUILD, ALICE, NOW, limits) is Verdict.OK
    assert gate.claim(GUILD, ALICE, NOW, limits) is Verdict.OK
    assert gate.claim(GUILD, ALICE, NOW, limits) is Verdict.MEMBER_DAY
    assert gate.claim(GUILD, BOB, NOW, limits) is Verdict.OK
    assert gate.claim(OTHER_GUILD, ALICE, NOW, limits) is Verdict.OK
    assert gate.member_today(GUILD, ALICE, NOW) == 2
    assert gate.used_today(GUILD, NOW) == 3


def test_the_counts_start_again_at_midnight_utc() -> None:
    gate = AIGate()
    limits = Limits(member_day=1, server_day=1)
    assert gate.claim(GUILD, ALICE, NOW, limits) is Verdict.OK
    assert gate.claim(GUILD, ALICE, NOW, limits) is Verdict.MEMBER_DAY
    tomorrow = NOW.replace(hour=0) + timedelta(days=1)
    assert gate.claim(GUILD, ALICE, tomorrow, limits) is Verdict.OK


def test_the_server_day_holds_back_everyone_and_his_chime_ins() -> None:
    gate = AIGate()
    limits = Limits(server_day=2)
    gate.claim(GUILD, ALICE, NOW, limits)
    gate.claim(GUILD, None, NOW, limits)
    assert gate.claim(GUILD, BOB, NOW, limits) is Verdict.SERVER_DAY
    assert gate.claim(GUILD, None, NOW, limits) is Verdict.SERVER_DAY


def test_the_minute_limits_clear_after_a_minute() -> None:
    gate = AIGate()
    limits = Limits(member_minute=2, server_minute=3)
    assert gate.claim(GUILD, ALICE, NOW, limits) is Verdict.OK
    assert gate.claim(GUILD, ALICE, NOW, limits) is Verdict.OK
    assert gate.claim(GUILD, ALICE, NOW, limits) is Verdict.MEMBER_MINUTE
    assert gate.claim(GUILD, BOB, NOW, limits) is Verdict.OK
    assert gate.claim(GUILD, BOB, NOW, limits) is Verdict.SERVER_MINUTE
    later = NOW + timedelta(minutes=1)
    assert gate.claim(GUILD, ALICE, later, limits) is Verdict.OK


def test_staff_always_get_through_but_still_count() -> None:
    gate = AIGate()
    limits = Limits(member_day=1, server_day=1, server_minute=1, member_minute=1)
    for _ in range(3):
        assert gate.claim(GUILD, ALICE, NOW, limits, staff=True) is Verdict.OK
    assert gate.used_today(GUILD, NOW) == 3
    assert gate.claim(GUILD, BOB, NOW, limits) is Verdict.SERVER_DAY


def test_a_limit_for_today_is_told_once_a_day() -> None:
    gate = AIGate()
    assert gate.should_tell(GUILD, ALICE, Verdict.MEMBER_DAY, NOW)
    later = NOW + timedelta(hours=3)
    assert not gate.should_tell(GUILD, ALICE, Verdict.SERVER_DAY, later)
    assert gate.should_tell(GUILD, BOB, Verdict.MEMBER_DAY, later)
    assert gate.should_tell(GUILD, ALICE, Verdict.MEMBER_DAY, NOW + timedelta(days=1))


def test_slow_down_is_told_at_most_once_a_minute() -> None:
    gate = AIGate()
    assert gate.should_tell(GUILD, ALICE, Verdict.MEMBER_MINUTE, NOW)
    soon = NOW + rules.NUDGE_GAP - timedelta(seconds=1)
    assert not gate.should_tell(GUILD, ALICE, Verdict.SERVER_MINUTE, soon)
    assert gate.should_tell(GUILD, ALICE, Verdict.SERVER_MINUTE, NOW + rules.NUDGE_GAP)


def test_the_busiest_members_come_first() -> None:
    gate = AIGate()
    limits = Limits()
    for _ in range(3):
        gate.spend(GUILD, BOB, NOW)
    gate.spend(GUILD, ALICE, NOW)
    gate.spend(GUILD, None, NOW)
    assert gate.busiest(GUILD, NOW) == [(BOB, 3), (ALICE, 1)]
    assert gate.verdict(GUILD, ALICE, NOW, limits) is Verdict.OK


@pytest.mark.parametrize(
    ("found", "egg", "lines"),
    [
        (Verdict.MEMBER_DAY, False, TIRED_LINES),
        (Verdict.SERVER_DAY, False, TIRED_LINES),
        (Verdict.SERVER_MINUTE, False, BUSY_LINES),
        (Verdict.MEMBER_MINUTE, False, SLOW_LINES),
        (Verdict.MEMBER_DAY, True, TIRED_EGG_LINES),
        (Verdict.MEMBER_MINUTE, True, (EGG_SLOW_LINE,)),
    ],
)
def test_he_says_what_fits_the_limit(
    found: Verdict, egg: bool, lines: tuple[str, ...]
) -> None:
    assert limit_line(found, random.Random(1), egg=egg) in lines


# ---
# Light calls
# ---


class Fake:
    def __init__(self, name: str, answer: str | None) -> None:
        self.name = name
        self.answer = answer
        self.asked = 0

    async def complete(self, session: object, prompt: Prompt) -> str:
        self.asked += 1
        if self.answer is None:
            raise ProviderError("down")
        return self.answer


async def test_light_calls_ask_the_light_provider_first() -> None:
    big = Fake("groq", "big answer")
    lite = Fake("gemini lite", "lite answer")
    ai = AIChain([big, lite], light_first=["gemini lite"])
    try:
        prompt = Prompt("system", "user")
        assert await ai.complete(prompt, light=True) == "lite answer"
        assert await ai.complete(prompt) == "big answer"
    finally:
        await ai.close()
    assert (big.asked, lite.asked) == (1, 1)


async def test_a_light_call_falls_back_to_the_rest() -> None:
    big = Fake("groq", "big answer")
    lite = Fake("gemini lite", None)
    ai = AIChain([big, lite], light_first=["gemini lite"])
    try:
        assert await ai.complete(Prompt("s", "u"), light=True) == "big answer"
    finally:
        await ai.close()


# ---
# Buttons and games
# ---


def test_the_same_button_twice_inside_the_gap_is_held_back() -> None:
    gate = PressGate()
    assert gate.allow(ALICE, "wisp:poke", NOW)
    assert not gate.allow(ALICE, "wisp:poke", NOW + timedelta(seconds=1))
    assert gate.allow(ALICE, "wisp:other", NOW + timedelta(seconds=1))
    assert gate.allow(BOB, "wisp:poke", NOW + timedelta(seconds=1))
    assert gate.allow(ALICE, "wisp:poke", NOW + rules.BUTTON_GAP)


def test_a_burst_of_presses_is_held_back_until_the_window_passes() -> None:
    gate = PressGate()
    for index in range(rules.BUTTON_BURST):
        assert gate.allow(ALICE, f"button {index}", NOW)
    assert not gate.allow(ALICE, "one more", NOW)
    assert gate.allow(ALICE, "one more", NOW + rules.BUTTON_WINDOW)


def test_the_button_nudge_is_rare() -> None:
    gate = PressGate()
    assert gate.nudge_due(ALICE, NOW)
    assert not gate.nudge_due(ALICE, NOW + timedelta(seconds=2))
    assert gate.nudge_due(ALICE, NOW + rules.BUTTON_WINDOW)


def test_games_are_spaced_out_per_member() -> None:
    gate = GameGate()
    gap = timedelta(seconds=30)
    assert gate.wait_left(GUILD, ALICE, NOW, gap) is None
    assert gate.wait_left(GUILD, ALICE, NOW, gap) is None
    gate.note_start(GUILD, ALICE, NOW)
    assert gate.wait_left(GUILD, ALICE, NOW + timedelta(seconds=10), gap) == (
        timedelta(seconds=20)
    )
    assert gate.wait_left(GUILD, BOB, NOW, gap) is None
    assert gate.wait_left(GUILD, ALICE, NOW + gap, gap) is None


def test_the_wait_line_counts_seconds() -> None:
    assert game_wait_line(timedelta(seconds=1)).endswith("1 second.")
    assert game_wait_line(timedelta(seconds=19.6)).endswith("20 seconds.")


# ---
# The press gate on the bot
# ---


def press(user_id: int, manage_guild: bool = False) -> MagicMock:
    interaction = MagicMock()
    interaction.user = MagicMock(spec=discord.Member)
    interaction.user.id = user_id
    interaction.user.guild_permissions.manage_guild = manage_guild
    interaction.response.send_message = AsyncMock()
    interaction.response.defer = AsyncMock()
    return interaction


async def test_the_bot_holds_back_a_button_mashed_too_fast() -> None:
    bot = app.WispBot()
    reached: list[str] = []
    store: Any = bot._connection._view_store
    store.dispatch_view = lambda kind, custom_id, interaction: reached.append(custom_id)
    bot._gate_presses()

    first = press(ALICE)
    store.dispatch_view(2, "wisp:poke", first)
    second = press(ALICE)
    store.dispatch_view(2, "wisp:poke", second)
    third = press(ALICE)
    store.dispatch_view(2, "wisp:poke", third)
    for task in list(bot._held_back):
        await task

    assert reached == ["wisp:poke"]
    second.response.send_message.assert_awaited_once()
    assert second.response.send_message.await_args.kwargs == {"ephemeral": True}
    third.response.defer.assert_awaited_once()
    third.response.send_message.assert_not_awaited()

    staff = press(BOB, manage_guild=True)
    store.dispatch_view(2, "wisp:poke", staff)
    store.dispatch_view(2, "wisp:poke", staff)
    assert reached == ["wisp:poke", "wisp:poke", "wisp:poke"]


# ---
# !wisp limits
# ---


def test_the_card_shows_every_limit_and_todays_use() -> None:
    card = limits_cog.limits_card(Limits(member_day=5), 12, [(BOB, 4)], NOW)
    assert "`member-day` **5**" in card and "(changed)" in card
    assert f"`server-day` **{rules.AI_PER_SERVER_DAY}**" in card
    assert f"**12** of {rules.AI_PER_SERVER_DAY}" in card
    assert f"<@{BOB}> 4" in card


async def test_staff_set_and_reset_limits(db: Database) -> None:
    bot = app.WispBot()
    bot.settings = SettingsRepo(db)
    ctx = MagicMock()
    ctx.bot = bot
    ctx.guild.id = GUILD
    replies: list[str] = []

    async def fake_reply(_ctx: object, text: str) -> None:
        replies.append(text)

    set_limit: Any = limits_cog.limits_set.callback
    reset_limit: Any = limits_cog.limits_reset.callback
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(limits_cog, "reply", fake_reply)
        patch.setattr(limits_cog, "guild_of", lambda c: c.guild)
        await set_limit(ctx, "Member-Day", 7)
        await set_limit(ctx, "game-gap", 90)
        assert await bot.limits(GUILD) == Limits(member_day=7, game_gap=90)

        await reset_limit(ctx, "member-day")
        assert await bot.limits(GUILD) == Limits(game_gap=90)

        await set_limit(ctx, "bogus", 7)
        await reset_limit(ctx, "all")
        assert await bot.limits(GUILD) == Limits()

    assert (
        replies[0] == "♪ `member-day` is now **7**: AI answers one member gets a day."
    )
    assert replies[3].startswith("♪ Usage:") or "limits set" in replies[3]
    assert replies[4] == "♪ Every limit is back to its default."


def test_old_presses_are_forgotten() -> None:
    gate = PressGate()
    for user in range(rules.PRESSES_KEPT + 1):
        gate.allow(user, "button", NOW)
    gate.nudge_due(5, NOW)
    later = NOW + rules.BUTTON_WINDOW
    gate.allow(1, "button", later)
    assert set(gate._recent) == {1}
    assert gate._nudged_at == {}
