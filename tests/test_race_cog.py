"""Tests for the race storage and the race cog's parts that need no Discord."""

import random
from datetime import UTC, date, datetime, time, timedelta
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

import cogs.race as race_cog
from cogs.race import (
    Action,
    RaceButton,
)
from cogs.race import _turn_view as turn_view
from cogs.race import (
    advance,
    apply_press,
    board_embed,
    deliver_song,
    invite_text,
    is_race_day,
    last_call_text,
    pick_start,
    plan_today,
    race_blocker,
    race_languages,
    song_description,
    window_bounds,
)
from cogs.rooms import RoomError
from cogs.studio import StudioError
from db.database import Database
from db.players import PlayerRepo
from db.races import RacePhase, RaceRepo, Song
from wisp import race as game
from wisp.language import Language
from wisp.race import LANES, Deal, Event, EventKind, Move, Race
from wisp.race_text import RACE_TEXT
from wisp.rules import (
    RACE_BONUS,
    RACE_FIRST_DAY,
    RACE_JOIN_TIME,
    RACE_LAST_CALL,
    RACE_MAX_PLAYERS,
    RACE_MAX_TURNS,
    RACE_STAFF_COVERS,
    RACE_TEST_JOIN_TIME,
    RACE_TEST_MIN_PLAYERS,
    RACE_WINDOWS,
)
from wisp.text import text_length

GUILD = 100
OTHER_GUILD = 200
DAY = date(2026, 12, 2)
NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
A, B, C = 11, 22, 33
RACE_ID = 7
EN = RACE_TEXT[Language.EN]
FR = RACE_TEXT[Language.FR]
EMBED_TEXT_LIMIT = 4096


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


async def test_last_staff_start_counts_only_real_staff_races_that_ran(
    db: Database,
) -> None:
    races = RaceRepo(db)
    assert await races.last_staff_start(GUILD) is None
    await races.plan(GUILD, DAY, 0, NOW + timedelta(hours=3))
    await races.start_now(GUILD, NOW + timedelta(hours=4), is_test=True)
    await races.start_now(OTHER_GUILD, NOW + timedelta(hours=5), is_test=False)
    for phase in (RacePhase.SKIPPED, RacePhase.CANCELED):
        gone = await races.start_now(GUILD, NOW + timedelta(hours=6), is_test=False)
        await races.update(gone, phase=phase)
    assert await races.last_staff_start(GUILD) is None
    await races.start_now(GUILD, NOW, is_test=False)
    await races.start_now(GUILD, NOW + timedelta(hours=1), is_test=False)
    assert await races.last_staff_start(GUILD) == NOW + timedelta(hours=1)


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


def test_race_evenings_take_turns_europe_then_america() -> None:
    days = [RACE_FIRST_DAY + timedelta(days=offset) for offset in range(8)]
    assert [is_race_day(day) for day in days] == [True, False] * 4
    opens = sorted(
        window_bounds(day, slot)[0]
        for day in days
        if is_race_day(day)
        for slot in range(len(RACE_WINDOWS))
    )
    gaps = {later - sooner for sooner, later in zip(opens, opens[1:])}
    assert gaps == {timedelta(hours=18), timedelta(hours=30)}


async def test_a_day_between_race_days_plans_nothing(db: Database) -> None:
    races = RaceRepo(db)
    bot = cast(Any, SimpleNamespace(races=races))
    off_day = RACE_FIRST_DAY + timedelta(days=1)
    await plan_today(
        bot, GUILD, datetime.combine(off_day, time(), UTC), random.Random(1)
    )
    assert await db.fetchall(f"SELECT id FROM {db.t('races')}", ()) == []


async def test_plan_today_plans_each_window_once(db: Database) -> None:
    races = RaceRepo(db)
    bot = cast(Any, SimpleNamespace(races=races))
    afternoon = datetime.combine(RACE_FIRST_DAY, time(12), UTC)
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


def _blocker_bot(races: RaceRepo) -> Any:
    """Enough of a bot for race_blocker to reach its life check, finding none."""
    lives = SimpleNamespace(current=AsyncMock(return_value=None))
    return SimpleNamespace(test_runs={}, races=races, lives=lives)


@pytest.mark.parametrize(
    ("after", "scheduled", "expected"),
    [
        (RACE_STAFF_COVERS / 2, True, "staff started this evening's race already"),
        (RACE_STAFF_COVERS, True, "Wisp isn't alive"),
        (RACE_STAFF_COVERS / 2, False, "Wisp isn't alive"),
    ],
    ids=["scheduled soon after", "scheduled once covered", "another staff race"],
)
async def test_a_staff_race_stands_in_for_that_evenings_scheduled_race(
    db: Database, after: timedelta, scheduled: bool, expected: str
) -> None:
    races = RaceRepo(db)
    await races.start_now(GUILD, NOW, is_test=False)
    guild = cast(discord.Guild, SimpleNamespace(id=GUILD))
    reason = await race_blocker(
        _blocker_bot(races), guild, NOW + after, until=None, scheduled=scheduled
    )
    assert reason == expected


# ---
# The invite
# ---


INVITE_ID = 555
LAST_CALL_ID = 556


def _house() -> MagicMock:
    house = MagicMock(spec=discord.TextChannel)
    house.send = AsyncMock(return_value=SimpleNamespace(id=INVITE_ID))
    return house


def _invite_bot(races: RaceRepo, house: MagicMock | None) -> Any:
    """Enough of a bot to post a test race's invite in `house`."""
    return SimpleNamespace(
        races=races,
        house_channel=AsyncMock(return_value=house),
        emoji=lambda _name: "",
    )


async def _cut_off_race(races: RaceRepo) -> int:
    """A test race a restart cut off: joining, past its deadline, no invite."""
    race_id = await races.start_now(GUILD, NOW - timedelta(minutes=5), is_test=True)
    await races.update(
        race_id, phase=RacePhase.JOINING, deadline=NOW - timedelta(minutes=3)
    )
    return race_id


async def test_an_invite_a_restart_cut_off_is_posted_with_the_whole_join_time(
    db: Database,
) -> None:
    races = RaceRepo(db)
    race_id = await _cut_off_race(races)
    house = _house()
    guild = cast(discord.Guild, SimpleNamespace(id=GUILD))
    row = await races.get(race_id)
    assert row is not None
    await advance(_invite_bot(races, house), guild, row, NOW, random.Random(1))
    house.send.assert_awaited_once()
    after = await races.get(race_id)
    assert after is not None
    assert after.phase is RacePhase.JOINING
    assert after.invite_message_id == INVITE_ID
    assert after.deadline == NOW + RACE_TEST_JOIN_TIME


async def test_a_real_race_opens_joining_five_minutes_ahead_and_pings(
    db: Database,
) -> None:
    races = RaceRepo(db)
    race_id = await races.start_now(GUILD, NOW, is_test=False)
    await races.update(race_id, phase=RacePhase.JOINING)
    house = _house()
    role = SimpleNamespace(id=5, mention="<@&5>")
    bot = _invite_bot(races, house)
    bot.settings = SimpleNamespace(
        get=AsyncMock(return_value=SimpleNamespace(helper_role_id=5))
    )
    guild = cast(
        discord.Guild, SimpleNamespace(id=GUILD, get_role=lambda _role_id: role)
    )
    row = await races.get(race_id)
    assert row is not None
    await advance(bot, guild, row, NOW, random.Random(1))
    after = await races.get(race_id)
    assert after is not None
    assert after.deadline == NOW + RACE_JOIN_TIME
    text = house.send.await_args.args[0]
    assert text.startswith("<@&5> ")
    assert f"Race starts <t:{int(after.deadline.timestamp())}:R>!" in text
    assert house.send.await_args.kwargs["allowed_mentions"].roles == [role]


async def _joining_race(
    races: RaceRepo, deadline: datetime, joined: tuple[int, ...]
) -> int:
    """A test race with its invite up, joining until `deadline`."""
    race_id = await races.start_now(GUILD, NOW - timedelta(minutes=1), is_test=True)
    await races.update(
        race_id,
        phase=RacePhase.JOINING,
        deadline=deadline,
        invite_message_id=INVITE_ID,
        joined=joined,
    )
    return race_id


def _last_call_house() -> MagicMock:
    house = _house()
    house.send = AsyncMock(return_value=SimpleNamespace(id=LAST_CALL_ID))
    house.get_partial_message = lambda message_id: SimpleNamespace(
        jump_url=f"https://discord.com/channels/{GUILD}/1/{message_id}"
    )
    return house


async def test_a_minute_before_the_start_the_house_gets_one_last_call(
    db: Database,
) -> None:
    races = RaceRepo(db)
    deadline = NOW + RACE_LAST_CALL - timedelta(seconds=1)
    race_id = await _joining_race(races, deadline, (A,))
    house = _last_call_house()
    bot = _invite_bot(races, house)
    guild = cast(discord.Guild, SimpleNamespace(id=GUILD))
    row = await races.get(race_id)
    assert row is not None
    await advance(bot, guild, row, NOW, random.Random(1))
    house.send.assert_awaited_once()
    text = house.send.await_args.args[0]
    assert text.startswith(f"♪ Race starts <t:{int(deadline.timestamp())}:R>!")
    assert f"Racers so far: 1 ({RACE_TEST_MIN_PLAYERS} needed)" in text
    assert text.endswith(f"https://discord.com/channels/{GUILD}/1/{INVITE_ID}")
    called = await races.get(race_id)
    assert called is not None
    assert called.phase is RacePhase.JOINING
    assert called.last_call_message_id == LAST_CALL_ID
    await advance(bot, guild, called, NOW, random.Random(1))
    house.send.assert_awaited_once()


@pytest.mark.parametrize(
    ("left", "joined"),
    [
        (RACE_LAST_CALL + timedelta(seconds=1), (A,)),
        (RACE_LAST_CALL - timedelta(seconds=1), tuple(range(1, RACE_MAX_PLAYERS + 1))),
    ],
    ids=["too early", "race full"],
)
async def test_no_last_call_too_early_or_once_the_race_is_full(
    db: Database, left: timedelta, joined: tuple[int, ...]
) -> None:
    races = RaceRepo(db)
    race_id = await _joining_race(races, NOW + left, joined)
    house = _last_call_house()
    row = await races.get(race_id)
    assert row is not None
    guild = cast(discord.Guild, SimpleNamespace(id=GUILD))
    await advance(_invite_bot(races, house), guild, row, NOW, random.Random(1))
    house.send.assert_not_awaited()


def test_the_last_call_pings_the_role() -> None:
    role = cast(discord.Role, SimpleNamespace(mention="<@&5>"))
    text = last_call_text(role, NOW, 2, 3, "LINK")
    assert text == (
        f"<@&5> ♪ Race starts <t:{int(NOW.timestamp())}:R>!\n"
        "・Racers so far: 2 (3 needed). Press **Join** on the invite: LINK"
    )


async def test_a_cut_off_invite_with_no_house_skips_the_race(db: Database) -> None:
    races = RaceRepo(db)
    race_id = await _cut_off_race(races)
    guild = cast(discord.Guild, SimpleNamespace(id=GUILD))
    row = await races.get(race_id)
    assert row is not None
    await advance(_invite_bot(races, None), guild, row, NOW, random.Random(1))
    after = await races.get(race_id)
    assert after is not None
    assert after.phase is RacePhase.SKIPPED
    assert after.note == "the House is not set, or is not a text channel"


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
# Start now
# ---


def _press_start_bot(races: RaceRepo, language: Language | None) -> Any:
    """Enough of a bot for a member who plays Rhyme Duel in `language`."""
    return SimpleNamespace(
        races=races,
        players=SimpleNamespace(
            get=AsyncMock(return_value=SimpleNamespace(rhyme_language=language))
        ),
    )


async def _press_start(
    races: RaceRepo, race_id: int, language: Language | None = None
) -> list[str]:
    """Press Start now on the race's invite; return what the presser was told."""
    interaction = MagicMock(spec=discord.Interaction)
    interaction.client = _press_start_bot(races, language)
    interaction.guild_id = GUILD
    interaction.user = SimpleNamespace(id=A)
    interaction.response = MagicMock()
    interaction.response.is_done.return_value = True
    interaction.response.defer = AsyncMock()
    interaction.followup = MagicMock()
    interaction.followup.send = AsyncMock()
    await race_cog.StartNowButton(race_id).callback(interaction)
    interaction.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
    for call in interaction.followup.send.await_args_list:
        assert call.kwargs["ephemeral"] is True
    return [str(call.args[0]) for call in interaction.followup.send.await_args_list]


async def _real_joining_race(
    races: RaceRepo, deadline: datetime, joined: tuple[int, ...]
) -> int:
    """A real race with its invite up, joining until `deadline`."""
    race_id = await races.start_now(GUILD, NOW, is_test=False)
    await races.update(
        race_id,
        phase=RacePhase.JOINING,
        deadline=deadline,
        invite_message_id=INVITE_ID,
        joined=joined,
    )
    return race_id


async def test_the_invite_has_join_then_start_now() -> None:
    join, start = race_cog._join_view(RACE_ID).children
    assert isinstance(join, race_cog.JoinButton)
    assert isinstance(start, race_cog.StartNowButton)
    assert start.item.label == "Start now ・ Empezar ya ・ Commencer"
    assert start.item.custom_id == f"wisp:race:start:{RACE_ID}"


async def test_start_now_is_rebuilt_from_its_custom_id() -> None:
    template = race_cog.StartNowButton.__discord_ui_compiled_template__
    match = template.fullmatch(f"wisp:race:start:{RACE_ID}")
    assert match is not None
    rebuilt = await race_cog.StartNowButton.from_custom_id(
        MagicMock(), MagicMock(), match
    )
    assert rebuilt.race_id == RACE_ID


async def test_start_now_with_enough_racers_ends_joining_now(db: Database) -> None:
    races = RaceRepo(db)
    later = discord.utils.utcnow() + RACE_JOIN_TIME
    race_id = await _real_joining_race(races, later, (A, B, C))

    answers = await _press_start(races, race_id)

    assert answers == ["♪ The race is starting!"]
    after = await races.get(race_id)
    assert after is not None
    assert after.phase is RacePhase.JOINING
    assert after.deadline is not None
    assert after.deadline <= discord.utils.utcnow()


async def test_start_now_with_too_few_racers_keeps_waiting(db: Database) -> None:
    races = RaceRepo(db)
    later = discord.utils.utcnow() + RACE_JOIN_TIME
    race_id = await _real_joining_race(races, later, (A, B))
    before = await races.get(race_id)

    answers = await _press_start(races, race_id)

    assert answers == ["♪ The race needs 3 racers to start. 2 joined so far."]
    assert await races.get(race_id) == before


async def test_a_test_race_starts_now_with_one_racer(db: Database) -> None:
    races = RaceRepo(db)
    later = discord.utils.utcnow() + RACE_TEST_JOIN_TIME
    race_id = await _joining_race(races, later, (A,))

    assert await _press_start(races, race_id) == ["♪ The race is starting!"]


async def test_start_now_after_joining_closed_changes_nothing(db: Database) -> None:
    races = RaceRepo(db)
    race_id = await _real_joining_race(
        races, discord.utils.utcnow() - timedelta(seconds=1), (A, B, C)
    )
    before = await races.get(race_id)

    answers = await _press_start(races, race_id)

    assert answers == ["♪ Joining this race is closed."]
    assert await races.get(race_id) == before


async def test_start_now_answers_in_the_pressers_language(db: Database) -> None:
    races = RaceRepo(db)
    later = discord.utils.utcnow() + RACE_JOIN_TIME
    race_id = await _real_joining_race(races, later, (A,))

    answers = await _press_start(races, race_id, Language.FR)

    assert answers == [
        "♪ La course a besoin de 3 coureurs pour commencer. "
        "Inscrits pour l'instant : 1."
    ]


# ---
# The board
# ---


def test_the_board_embed_shows_the_board_and_its_gif() -> None:
    race = racing(A, B)
    embed = board_embed(race, NOW + timedelta(minutes=1), "", "rat.gif")
    assert embed.description is not None
    assert game.board(race) in embed.description
    assert "Turn 1" not in embed.description
    assert embed.footer.text
    assert embed.image.url == "attachment://rat.gif"


def test_a_finished_board_has_no_turn_or_legend() -> None:
    race = racing(A, B)
    embed = board_embed(race, None, "", None)
    assert embed.description is not None
    assert "Turn" not in embed.description
    assert embed.footer.text is None
    assert embed.image.url is None


# ---
# The turn header above the board
# ---


def test_the_header_shows_the_turn_its_end_and_who_still_picks() -> None:
    race = racing(A, B, C)
    deadline = NOW + timedelta(minutes=1)
    heading, status = race_cog.turn_header(race, deadline).split("\n")
    assert heading == (
        f"### Turn 1 of {RACE_MAX_TURNS} ・ everyone picks a move ・ ends "
        f"<t:{int(deadline.timestamp())}:R>"
    )
    assert status == (
        f"・Still picking: {LANES[0].circle} <@{A}> {LANES[1].circle} <@{B}> "
        f"{LANES[2].circle} <@{C}>"
    )


def test_a_racer_who_picked_leaves_the_still_picking_line() -> None:
    race = racing(A, B)
    race.moves[A] = Move.FORWARD
    status = race_cog.turn_header(race, NOW).split("\n")[1]
    assert status == f"・Still picking: {LANES[1].circle} <@{B}>"


def test_racers_who_cant_move_are_never_waited_on() -> None:
    race = racing(A, B, C)
    race.racers[0].lost_turns = 1
    race.racers[1].waiting = True
    race.racers[2].out = True
    assert race_cog.turn_header(race, NOW).endswith("\n・Everyone has picked!")


def test_the_header_speaks_the_race_languages() -> None:
    race = racing(A, B)
    race.languages = [Language.ES]
    race.moves = {A: Move.FORWARD, B: Move.WAIT}
    heading, spanish, status = race_cog.turn_header(race, NOW).split("\n")
    assert heading.startswith("### Turn 1 of")
    assert spanish.startswith(f"-# Turno 1 de {RACE_MAX_TURNS} ・ todos eligen")
    assert status == "・Everyone has picked! / ¡Todos eligieron!"


def _board_thread() -> tuple[discord.Guild, AsyncMock]:
    """A guild whose race thread holds a board message; return its edit."""
    edit = AsyncMock()
    thread = MagicMock(spec=discord.Thread)
    thread.get_partial_message = lambda _message_id: SimpleNamespace(edit=edit)
    guild = cast(discord.Guild, SimpleNamespace(get_thread=lambda _id: thread))
    return guild, edit


async def test_a_pick_redraws_only_the_header_and_pings_nobody(
    db: Database,
) -> None:
    races = RaceRepo(db)
    race_id = await races.start_now(GUILD, NOW, is_test=True)
    deadline = NOW + timedelta(minutes=1)
    await races.update(
        race_id,
        phase=RacePhase.RACING,
        thread_id=5,
        board_message_id=6,
        deadline=deadline,
    )
    row = await races.get(race_id)
    assert row is not None
    race = racing(A, B)
    race.moves[A] = Move.GAMBLE
    guild, edit = _board_thread()

    await race_cog._refresh_header(guild, row, race)

    edit.assert_awaited_once()
    call = edit.await_args
    assert call is not None
    assert call.kwargs["content"] == race_cog.turn_header(race, deadline)
    assert call.kwargs["allowed_mentions"].to_dict()["parse"] == []
    assert set(call.kwargs) == {"content", "allowed_mentions"}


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
        ("wisp:race:start:7", None),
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
    first = apply_press(RACE_ID, race, A, Action.GAMBLE, None, names, EN)
    assert first.changed and "Gamble" in first.answer
    assert race.moves == {A: Move.GAMBLE}
    again = apply_press(RACE_ID, race, A, Action.FORWARD, None, names, EN)
    assert not again.changed
    assert again.answer == "♪ You already chose."
    assert race.moves == {A: Move.GAMBLE}


def test_an_outsider_is_turned_away() -> None:
    race = racing(A, B)
    outcome = apply_press(RACE_ID, race, C, Action.FORWARD, None, names, EN)
    assert outcome.answer == "♪ You're not in this race."
    assert race.moves == {}


def test_the_bonus_goes_to_the_first_press_and_redraws_the_board() -> None:
    race = racing(A, B)
    race.bonus_offered = True
    first = apply_press(RACE_ID, race, B, Action.BONUS, None, names, EN)
    assert first.changed and first.redraw
    assert race.bonus_by == B
    late = apply_press(RACE_ID, race, A, Action.BONUS, None, names, EN)
    assert late.answer == "♪ Too slow, somebody beat you to it."


async def test_sabotage_hands_the_saboteur_a_private_picker() -> None:
    race = racing(A, B, C)
    race.sabotage_offered = True
    outcome = apply_press(RACE_ID, race, A, Action.SABOTAGE, None, names, EN)
    assert race.saboteur == A and outcome.redraw
    assert outcome.view is not None
    assert _ids(outcome.view) == [
        f"wisp:race:{RACE_ID}:1:aim:{B}",
        f"wisp:race:{RACE_ID}:1:aim:{C}",
    ]
    aimed = apply_press(RACE_ID, race, A, Action.AIM, C, names, EN)
    assert aimed.changed
    assert race.sabotaged == C


def test_aiming_without_a_target_does_nothing() -> None:
    race = racing(A, B)
    outcome = apply_press(RACE_ID, race, A, Action.AIM, None, names, EN)
    assert not outcome.changed
    assert outcome.answer == "♪ You can't pick them."


async def test_the_snitch_deal_runs_from_finder_to_partner() -> None:
    race = racing(A, B, C)
    race.deal = Deal(A)
    stranger = apply_press(RACE_ID, race, B, Action.DEAL, None, names, EN)
    assert stranger.answer == "♪ That isn't yours to press."
    opened = apply_press(RACE_ID, race, A, Action.DEAL, None, names, EN)
    assert opened.view is not None and not opened.changed
    assert _ids(opened.view) == [
        f"wisp:race:{RACE_ID}:1:partner:{B}",
        f"wisp:race:{RACE_ID}:1:partner:{C}",
    ]
    picked = apply_press(RACE_ID, race, A, Action.PARTNER, B, names, EN)
    assert picked.changed and picked.ping == B
    assert race.deal is not None and race.deal.partner == B
    answer = apply_press(RACE_ID, race, B, Action.DEAL, None, names, EN)
    assert answer.view is not None
    assert _ids(answer.view) == [
        f"wisp:race:{RACE_ID}:1:quiet",
        f"wisp:race:{RACE_ID}:1:rat",
    ]
    ratted = apply_press(RACE_ID, race, B, Action.RAT, None, names, EN)
    assert ratted.answer == "♪ Locked in: Rat."
    assert apply_press(RACE_ID, race, B, Action.QUIET, None, names, EN).answer == (
        "♪ You already chose."
    )


def test_the_song_request_names_the_winner() -> None:
    assert "Rosa" in song_description("Rosa")


SONG_URL = "https://suno.com/song/abc"
RACES_THREAD_ID = 70


def _place() -> MagicMock:
    place = MagicMock(spec=discord.Thread)
    place.send = AsyncMock()
    return place


async def _won_race(races: RaceRepo) -> int:
    """A finished real race A won, its song still being made."""
    race_id = await races.start_now(GUILD, NOW, is_test=False)
    await races.update(
        race_id,
        phase=RacePhase.DONE,
        joined=(A, B),
        thread_id=RACES_THREAD_ID,
        state=game.to_json(racing(A, B)),
        winner_id=A,
        song=Song.MAKING,
    )
    return race_id


class SongPlaces:
    """The three places a winner's song goes, faked, and the bot around them."""

    def __init__(
        self, races: RaceRepo, monkeypatch: pytest.MonkeyPatch, *, here: bool = True
    ) -> None:
        self.races_thread = _place()
        self.locker = _place()
        self.jam_space = _place()
        self.open_room = AsyncMock(return_value=self.locker)
        self.studio_thread = AsyncMock(return_value=self.jam_space)
        monkeypatch.setattr(race_cog, "open_room", self.open_room)
        monkeypatch.setattr(race_cog, "studio_thread", self.studio_thread)
        winner = SimpleNamespace(id=A, display_name="Rosa")
        self.guild = SimpleNamespace(
            id=GUILD,
            get_member=lambda user_id: winner if here and user_id == A else None,
            get_thread=lambda thread_id: (
                self.races_thread if thread_id == RACES_THREAD_ID else None
            ),
        )
        self.bot = SimpleNamespace(
            races=races,
            songs=SimpleNamespace(make_song=AsyncMock(return_value=SONG_URL)),
            get_guild=lambda guild_id: self.guild if guild_id == GUILD else None,
            report_error=AsyncMock(),
        )

    async def deliver(self, race_id: int) -> None:
        row = await self.bot.races.get(race_id)
        assert row is not None
        await deliver_song(cast(Any, self.bot), row)


async def test_the_winners_song_goes_to_the_race_their_locker_and_jam_space(
    db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    races = RaceRepo(db)
    race_id = await _won_race(races)
    places = SongPlaces(races, monkeypatch)
    await places.deliver(race_id)
    yours = f"♪ {game.tag(racing(A, B), A)}, here's your song from Wisp: {SONG_URL}"
    for place in (places.races_thread, places.locker):
        place.send.assert_awaited_once()
        assert place.send.await_args.args == (yours,)
        pinged = place.send.await_args.kwargs["allowed_mentions"]
        assert [user.id for user in pinged.users] == [A]
    places.open_room.assert_awaited_once()
    places.studio_thread.assert_awaited_once_with(places.bot, GUILD, "jam_thread_id")
    places.jam_space.send.assert_awaited_once()
    jam = places.jam_space.send.await_args
    assert jam.args == (
        f"♪ <@{A}> won the Music Fest race, so Wisp made them a song: {SONG_URL}",
    )
    assert jam.kwargs["allowed_mentions"].users is False
    places.bot.report_error.assert_not_awaited()
    row = await races.get(race_id)
    assert row is not None
    assert (row.song, row.song_url) == (Song.POSTED, SONG_URL)


@pytest.mark.parametrize(
    "broken",
    [
        RoomError("Open /wisp board first so Wisp can give you a storage locker."),
        StudioError("Could not open the Studio thread jam_thread_id."),
    ],
    ids=["no locker", "no jam space"],
)
async def test_a_place_that_fails_is_reported_and_the_rest_still_get_the_song(
    db: Database, monkeypatch: pytest.MonkeyPatch, broken: Exception
) -> None:
    races = RaceRepo(db)
    race_id = await _won_race(races)
    places = SongPlaces(races, monkeypatch)
    lookup = places.open_room if isinstance(broken, RoomError) else places.studio_thread
    lookup.side_effect = broken
    await places.deliver(race_id)
    places.races_thread.send.assert_awaited_once()
    working = places.jam_space if isinstance(broken, RoomError) else places.locker
    working.send.assert_awaited_once()
    places.bot.report_error.assert_awaited_once()
    assert places.bot.report_error.await_args.args[2] is broken


async def test_a_winner_who_left_gets_no_locker_post(
    db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    races = RaceRepo(db)
    race_id = await _won_race(races)
    places = SongPlaces(races, monkeypatch, here=False)
    await places.deliver(race_id)
    places.open_room.assert_not_awaited()
    places.races_thread.send.assert_awaited_once()
    places.jam_space.send.assert_awaited_once()
    places.bot.report_error.assert_not_awaited()


# ---
# Languages
# ---


async def test_a_race_speaks_its_racers_other_languages(db: Database) -> None:
    players = PlayerRepo(db)
    await players.set_rhyme_language(GUILD, A, Language.FR)
    await players.set_rhyme_language(GUILD, B, Language.ES)
    await players.set_rhyme_language(GUILD, 44, Language.FR)
    await players.set_rhyme_language(GUILD, 55, Language.EN)
    bot = cast(Any, SimpleNamespace(players=players))
    assert await race_languages(bot, GUILD, (A, C, B, 44, 55)) == [
        Language.ES,
        Language.FR,
    ]
    assert await race_languages(bot, GUILD, (C, 55)) == []


async def test_the_board_buttons_read_in_the_race_languages() -> None:
    race = racing(A, B)
    race.languages = [Language.FR]
    race.bonus_offered = True
    race.sabotage_offered = True
    labels = [button.label for button in _buttons(turn_view(RACE_ID, race))]
    assert labels == [
        "Forward ・ Avancer",
        "Gamble ・ Tenter",
        "Wait ・ Attendre",
        f"Bonus +{RACE_BONUS}",
        "Sabotage",
    ]


def test_a_press_is_answered_in_the_pressers_language() -> None:
    race = racing(A, B)
    race.languages = [Language.FR]
    assert apply_press(RACE_ID, race, A, Action.FORWARD, None, names, FR).answer == (
        "♪ C'est noté : Avancer, +1."
    )
    assert apply_press(RACE_ID, race, A, Action.WAIT, None, names, FR).answer == (
        "♪ Tu as déjà choisi."
    )
    assert apply_press(RACE_ID, race, C, Action.WAIT, None, names, EN).answer == (
        "♪ You're not in this race."
    )


async def test_the_snitch_deal_asks_in_the_partners_language() -> None:
    race = racing(A, B)
    race.deal = Deal(A, partner=B)
    asked = apply_press(RACE_ID, race, B, Action.DEAL, None, names, FR)
    assert asked.answer.startswith(f"♪ Pacte de balance avec {LANES[0].circle} <@{A}>")
    assert asked.view is not None
    assert [button.label for button in _buttons(asked.view)] == [
        "Se taire",
        "Balancer",
    ]


def test_the_board_shows_other_languages_as_small_lines() -> None:
    race = racing(A, B)
    race.languages = [Language.ES]
    race.events = [Event(EventKind.FORWARD, A, amount=1)]
    embed = board_embed(race, NOW + timedelta(minutes=1), "", None)
    assert embed.description is not None
    lines = embed.description.split("\n")
    news = lines.index("**Last turn**")
    assert lines[news + 1] == "-# **Turno anterior**"
    assert lines[news + 3] == f"-# ・{LANES[0].circle} <@{A}> avanzó 1 casilla"
    assert embed.footer.text is not None
    assert embed.footer.text.split("\n")[1].startswith("Avanzar +1")


def test_the_board_says_who_is_out_and_can_only_sabotage() -> None:
    race = racing(A, B)
    race.languages = [Language.FR]
    race.racers[1].out = True
    embed = board_embed(race, NOW + timedelta(minutes=1), "", None)
    assert embed.description is not None
    lines = embed.description.split("\n")
    out = lines.index(f"・Out of the race, Sabotage only: {LANES[1].circle} <@{B}>")
    assert lines[out + 1] == (
        f"-# ・Hors course, sabotage seulement : {LANES[1].circle} <@{B}>"
    )


def test_the_board_names_nobody_out_when_everyone_races() -> None:
    embed = board_embed(racing(A, B), NOW + timedelta(minutes=1), "", None)
    assert embed.description is not None
    assert "Out of the race" not in embed.description


def _busy_race(events: int) -> Race:
    """Eight racers, both other languages, a deal, the Bonus and Sabotage up."""
    user_ids = [10**17 + index for index in range(RACE_MAX_PLAYERS)]
    race = racing(*user_ids)
    race.languages = [Language.ES, Language.FR]
    race.bonus_offered = race.sabotage_offered = True
    race.deal = Deal(user_ids[0], partner=user_ids[1])
    for racer in race.racers[:4]:
        racer.lost_turns = 1
    for racer in race.racers[4:]:
        racer.waiting = True
    kinds = list(EventKind)
    race.events = [
        Event(
            kinds[index % len(kinds)],
            user_ids[index % len(user_ids)],
            user_ids[(index + 1) % len(user_ids)],
            amount=2,
        )
        for index in range(events)
    ]
    return race


def _busy_board(events: int) -> str:
    embed = board_embed(_busy_race(events), NOW + timedelta(minutes=1), "", None)
    assert embed.description is not None
    assert text_length(embed.description) <= EMBED_TEXT_LIMIT
    return embed.description


def test_a_busy_turn_in_three_languages_fits_the_board() -> None:
    board = _busy_board(12)
    assert "**Last turn**\n-# **Turno anterior**\n-# **Tour précédent**" in board
    assert "-# ・Se saltan el turno:" in board


def test_a_board_too_long_keeps_the_turn_and_writes_the_news_in_english() -> None:
    board = _busy_board(16)
    assert "**Last turn**\n-#" not in board
    assert "-# ・Se saltan el turno:" in board
    assert "-# ・Passent leur tour :" in board


def test_a_board_too_long_even_then_is_english() -> None:
    board = _busy_board(48)
    assert "-# " not in board
    embed = board_embed(_busy_race(48), NOW + timedelta(minutes=1), "", None)
    assert embed.footer.text is not None and "\n" not in embed.footer.text
