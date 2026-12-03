"""Tests for the race storage and the race cog's parts that need no Discord."""

import random
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast

import discord
import pytest

from cogs.race import (
    Action,
    RaceButton,
)
from cogs.race import _turn_view as turn_view
from cogs.race import (
    apply_press,
    board_embed,
    invite_text,
    pick_start,
    plan_today,
    song_description,
    window_bounds,
)
from db.database import Database
from db.races import RacePhase, RaceRepo, Song
from wisp import race as game
from wisp.race import LANES, Deal, Move, Race
from wisp.rules import RACE_JOIN_TIME, RACE_MAX_PLAYERS, RACE_WINDOWS

GUILD = 100
OTHER_GUILD = 200
DAY = date(2026, 12, 2)
NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
A, B, C = 11, 22, 33
RACE_ID = 7


def names(user_id: int) -> str:
    return f"Player {user_id}"


def racing(*user_ids: int) -> Race:
    race = game.new_race(list(user_ids), random.Random(1))
    game.start_turn(race, random.Random(1))
    race.mines, race.rats = [], []
    return race


# ---
# Storage
# ---


async def test_planning_a_window_twice_keeps_the_first(db: Database) -> None:
    races = RaceRepo(db)
    assert await races.plan(GUILD, DAY, 0, NOW)
    assert not await races.plan(GUILD, DAY, 0, NOW + timedelta(hours=1))
    [row] = await races.unfinished()
    assert (row.guild_id, row.day, row.slot, row.start_at) == (GUILD, DAY, 0, NOW)
    assert row.phase is RacePhase.PLANNED
    assert row.joined == ()
    assert not row.is_test


async def test_a_skipped_plan_is_not_unfinished(db: Database) -> None:
    races = RaceRepo(db)
    await races.plan(GUILD, DAY, 1, NOW, RacePhase.SKIPPED, "too late")
    assert await races.unfinished() == []


async def test_update_saves_joined_times_and_state(db: Database) -> None:
    races = RaceRepo(db)
    race_id = await races.start_now(GUILD, NOW, is_test=True)
    deadline = NOW + RACE_JOIN_TIME
    await races.update(
        race_id,
        phase=RacePhase.JOINING,
        joined=(A, B),
        deadline=deadline,
        state='{"x": 1}',
    )
    row = await races.get(race_id)
    assert row is not None
    assert row.is_test
    assert row.day is None and row.slot is None
    assert row.joined == (A, B)
    assert row.deadline == deadline
    assert row.state == '{"x": 1}'


async def test_update_refuses_unknown_columns(db: Database) -> None:
    races = RaceRepo(db)
    race_id = await races.start_now(GUILD, NOW, is_test=False)
    with pytest.raises(ValueError):
        await races.update(race_id, guild_id=OTHER_GUILD)


async def test_get_finds_nothing_for_an_unknown_id(db: Database) -> None:
    assert await RaceRepo(db).get(12345) is None


async def test_live_in_sees_only_that_servers_live_race(db: Database) -> None:
    races = RaceRepo(db)
    planned = await races.start_now(GUILD, NOW, is_test=False)
    assert await races.live_in(GUILD) is None
    await races.update(planned, phase=RacePhase.RACING)
    live = await races.live_in(GUILD)
    assert live is not None and live.id == planned
    assert await races.live_in(OTHER_GUILD) is None
    await races.update(planned, phase=RacePhase.DONE)
    assert await races.live_in(GUILD) is None


async def test_unfinished_lists_oldest_first(db: Database) -> None:
    races = RaceRepo(db)
    later = await races.start_now(GUILD, NOW + timedelta(hours=1), is_test=False)
    sooner = await races.start_now(OTHER_GUILD, NOW, is_test=False)
    done = await races.start_now(GUILD, NOW, is_test=False)
    await races.update(done, phase=RacePhase.CANCELED)
    assert [row.id for row in await races.unfinished()] == [sooner, later]


async def test_songs_making_lists_finished_races_still_making_one(
    db: Database,
) -> None:
    races = RaceRepo(db)
    making = await races.start_now(GUILD, NOW, is_test=False)
    posted = await races.start_now(GUILD, NOW, is_test=False)
    racing_now = await races.start_now(GUILD, NOW, is_test=False)
    await races.update(making, phase=RacePhase.DONE, song=Song.MAKING)
    await races.update(posted, phase=RacePhase.DONE, song=Song.POSTED, song_url="u")
    await races.update(racing_now, phase=RacePhase.RACING, song=Song.MAKING)
    assert [row.id for row in await races.songs_making()] == [making]


# ---
# The schedule
# ---


def test_window_bounds_are_on_the_utc_day() -> None:
    for slot, (opens, closes) in enumerate(RACE_WINDOWS):
        start, end = window_bounds(DAY, slot)
        assert start == datetime(2026, 12, 2, opens, tzinfo=UTC)
        assert end == datetime(2026, 12, 2, closes, tzinfo=UTC)


@pytest.mark.parametrize("seed", range(20))
def test_a_start_falls_inside_the_window_with_time_to_join(seed: int) -> None:
    early = datetime(2026, 12, 2, 1, 0, tzinfo=UTC)
    start = pick_start(DAY, 0, early, random.Random(seed))
    opens, closes = window_bounds(DAY, 0)
    assert start is not None
    assert opens <= start <= closes - RACE_JOIN_TIME


def test_a_start_is_never_before_now() -> None:
    opens, _ = window_bounds(DAY, 0)
    now = opens + timedelta(minutes=30)
    start = pick_start(DAY, 0, now, random.Random(3))
    assert start is not None and start >= now


def test_no_start_once_the_window_is_too_late() -> None:
    _, closes = window_bounds(DAY, 0)
    assert pick_start(DAY, 0, closes - RACE_JOIN_TIME, random.Random(1)) is None
    assert pick_start(DAY, 0, closes + timedelta(hours=1), random.Random(1)) is None


async def test_plan_today_plans_each_window_once(db: Database) -> None:
    races = RaceRepo(db)
    bot = cast(Any, SimpleNamespace(races=races))
    afternoon = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
    await plan_today(bot, GUILD, afternoon, random.Random(5))
    await plan_today(bot, GUILD, afternoon, random.Random(6))
    unfinished = await races.unfinished()
    assert [(row.slot, row.phase) for row in unfinished] == [(0, RacePhase.PLANNED)]
    rows = await db.fetchall(
        f"SELECT slot, phase FROM {db.t('races')} ORDER BY slot", ()
    )
    assert [(row["slot"], row["phase"]) for row in rows] == [
        (0, RacePhase.PLANNED.value),
        (1, RacePhase.SKIPPED.value),
    ]


# ---
# The invite
# ---


def test_the_invite_pings_the_role_and_lists_racers_in_color() -> None:
    role = cast(discord.Role, SimpleNamespace(mention="<@&5>"))
    text = invite_text("", role, (A, B), "Starts soon", is_test=False)
    first, status, racers = text.split("\n")
    assert first.startswith("<@&5> ♪ **WiSP's MUSIC FEST RACE**")
    assert status == "Starts soon"
    assert racers == (
        f"・Racers (2/{RACE_MAX_PLAYERS}): "
        f"{LANES[0].circle} <@{A}> {LANES[1].circle} <@{B}>"
    )


def test_a_test_invite_says_so_and_pings_nobody() -> None:
    text = invite_text("", None, (), "Starts soon", is_test=True)
    assert text.startswith("♪ **WiSP's MUSIC FEST RACE** (test)")
    assert "<@&" not in text
    assert text.endswith("nobody yet")


# ---
# The board
# ---


def test_the_board_embed_shows_the_turn_and_its_gif() -> None:
    race = racing(A, B)
    embed = board_embed(race, NOW + timedelta(minutes=1), "", "rat.gif")
    assert embed.description is not None
    assert game.board(race) in embed.description
    assert "**Turn 1** ends <t:" in embed.description
    assert embed.footer.text
    assert embed.image.url == "attachment://rat.gif"


def test_a_finished_board_has_no_turn_or_legend() -> None:
    race = racing(A, B)
    embed = board_embed(race, None, "", None)
    assert embed.description is not None
    assert "Turn" not in embed.description
    assert embed.footer.text is None
    assert embed.image.url is None


def _buttons(view: discord.ui.View) -> list[discord.ui.Button[discord.ui.View]]:
    """The view's buttons, each taken out of the RaceButton that holds it."""
    return [item.item for item in view.children if isinstance(item, RaceButton)]


def _ids(view: discord.ui.View) -> list[str]:
    return [
        button.custom_id for button in _buttons(view) if button.custom_id is not None
    ]


async def test_the_turn_view_shows_the_moves_and_what_is_up() -> None:
    race = racing(A, B)
    race.bonus_offered = False
    race.sabotage_offered = False
    assert _ids(turn_view(RACE_ID, race)) == [
        f"wisp:race:{RACE_ID}:1:forward",
        f"wisp:race:{RACE_ID}:1:gamble",
        f"wisp:race:{RACE_ID}:1:wait",
    ]
    race.bonus_offered = True
    race.sabotage_offered = True
    race.deal = Deal(A)
    assert _ids(turn_view(RACE_ID, race))[3:] == [
        f"wisp:race:{RACE_ID}:1:bonus",
        f"wisp:race:{RACE_ID}:1:sabotage",
        f"wisp:race:{RACE_ID}:1:deal",
    ]


async def test_a_taken_bonus_shows_who_and_locks() -> None:
    race = racing(A, B)
    race.bonus_offered = True
    race.sabotage_offered = True
    race.bonus_by = B
    view = turn_view(RACE_ID, race)
    bonus = next(button for button in _buttons(view) if button.label == "Bonus taken")
    assert bonus.disabled
    assert str(bonus.emoji) == LANES[1].circle
    assert f"wisp:race:{RACE_ID}:1:sabotage" not in _ids(view)


@pytest.mark.parametrize(
    ("custom_id", "expected"),
    [
        ("wisp:race:7:3:forward", ("7", "3", "forward", None)),
        ("wisp:race:7:3:aim:22", ("7", "3", "aim", "22")),
        ("wisp:race:7:3:dance", None),
        ("wisp:race:join:7", None),
    ],
)
def test_the_button_template_reads_its_custom_id(
    custom_id: str, expected: tuple[str, str, str, str | None] | None
) -> None:
    match = RaceButton.__discord_ui_compiled_template__.fullmatch(custom_id)
    if expected is None:
        assert match is None
    else:
        assert match is not None
        assert (match["race"], match["turn"], match["action"], match["target"]) == (
            expected
        )


# ---
# Pressing
# ---


def test_a_move_is_locked_in_once() -> None:
    race = racing(A, B)
    first = apply_press(RACE_ID, race, A, Action.GAMBLE, None, names)
    assert first.changed and "Gamble" in first.answer
    assert race.moves == {A: Move.GAMBLE}
    again = apply_press(RACE_ID, race, A, Action.FORWARD, None, names)
    assert not again.changed
    assert again.answer == "♪ You already chose."
    assert race.moves == {A: Move.GAMBLE}


def test_an_outsider_is_turned_away() -> None:
    race = racing(A, B)
    outcome = apply_press(RACE_ID, race, C, Action.FORWARD, None, names)
    assert outcome.answer == "♪ You're not in this race."
    assert race.moves == {}


def test_the_bonus_goes_to_the_first_press_and_redraws_the_board() -> None:
    race = racing(A, B)
    race.bonus_offered = True
    first = apply_press(RACE_ID, race, B, Action.BONUS, None, names)
    assert first.changed and first.redraw
    assert race.bonus_by == B
    late = apply_press(RACE_ID, race, A, Action.BONUS, None, names)
    assert late.answer == "♪ Too slow, somebody beat you to it."


async def test_sabotage_hands_the_saboteur_a_private_picker() -> None:
    race = racing(A, B, C)
    race.sabotage_offered = True
    outcome = apply_press(RACE_ID, race, A, Action.SABOTAGE, None, names)
    assert race.saboteur == A and outcome.redraw
    assert outcome.view is not None
    assert _ids(outcome.view) == [
        f"wisp:race:{RACE_ID}:1:aim:{B}",
        f"wisp:race:{RACE_ID}:1:aim:{C}",
    ]
    aimed = apply_press(RACE_ID, race, A, Action.AIM, C, names)
    assert aimed.changed
    assert race.sabotaged == C


def test_aiming_without_a_target_does_nothing() -> None:
    race = racing(A, B)
    outcome = apply_press(RACE_ID, race, A, Action.AIM, None, names)
    assert not outcome.changed
    assert outcome.answer == "♪ You can't pick them."


async def test_the_snitch_deal_runs_from_finder_to_partner() -> None:
    race = racing(A, B, C)
    race.deal = Deal(A)
    stranger = apply_press(RACE_ID, race, B, Action.DEAL, None, names)
    assert stranger.answer == "♪ That isn't yours to press."
    opened = apply_press(RACE_ID, race, A, Action.DEAL, None, names)
    assert opened.view is not None and not opened.changed
    assert _ids(opened.view) == [
        f"wisp:race:{RACE_ID}:1:partner:{B}",
        f"wisp:race:{RACE_ID}:1:partner:{C}",
    ]
    picked = apply_press(RACE_ID, race, A, Action.PARTNER, B, names)
    assert picked.changed and picked.ping == B
    assert race.deal is not None and race.deal.partner == B
    answer = apply_press(RACE_ID, race, B, Action.DEAL, None, names)
    assert answer.view is not None
    assert _ids(answer.view) == [
        f"wisp:race:{RACE_ID}:1:quiet",
        f"wisp:race:{RACE_ID}:1:rat",
    ]
    ratted = apply_press(RACE_ID, race, B, Action.RAT, None, names)
    assert ratted.answer == "♪ Locked in: Rat."
    assert apply_press(RACE_ID, race, B, Action.QUIET, None, names).answer == (
        "♪ You already chose."
    )


def test_the_song_request_names_the_winner() -> None:
    assert "Rosa" in song_description("Rosa")
