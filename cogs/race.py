"""Wisp's Music Fest race: members race to give him a ride to the Fest.

One evening a day, Europe's then America's in turn, an invite goes up in the
House and pings the Caretakers five minutes ahead, with one more ping a minute
before the start; once enough have joined, anyone can press Start now to go
early. Whoever presses Join races in the Races thread, on one embed
redrawn every turn. The first to the Fest wins a song Wisp makes on his Suno account,
posted in the Races thread, their storage locker and Jam Space.
Racers who play Rhyme Duel in Español or Français see the race in their
language too (`wisp.race_text`).

Every race is a row in `races` holding its whole state, so a restart picks
it up where it was and every button keeps working. The game itself is in
`wisp.race`.
"""

import asyncio
import random
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum, auto
from pathlib import Path
from typing import TYPE_CHECKING, Final

import discord
import pymysql
from discord.ext import commands, tasks

from ai.chain import ProviderError
from cogs.assets import ASSETS_DIR, MoodGif, mood_image
from cogs.players import EXPECTED_FAILURES, bot_of, is_frozen, press, say_privately
from cogs.rooms import RoomError, open_room
from cogs.staff import StaffContext, guild_of, reply
from cogs.studio import StudioError, helper_role, studio_thread
from db.races import RacePhase, RaceRow, Song
from wisp import race as game
from wisp.chores import is_napping, nap_ends_at
from wisp.language import Language
from wisp.life import Life, Phase
from wisp.race import LANES, Choice, EventKind, Move, Race, Refusal
from wisp.race_text import (
    JOIN_LABEL,
    START_LABEL,
    RaceText,
    every_language,
    in_languages,
    label,
    text_for,
)
from wisp.rules import (
    RACE_BONUS,
    RACE_DEAL_QUIET,
    RACE_DEAL_RAT,
    RACE_DEAL_RATTED,
    RACE_EVERY_DAYS,
    RACE_FIRST_DAY,
    RACE_FLIP_SPIN,
    RACE_FORWARD,
    RACE_GAMBLE_ODDS,
    RACE_JOIN_TIME,
    RACE_LAST_CALL,
    RACE_MAX_FAILURES,
    RACE_MAX_PLAYERS,
    RACE_MAX_TURNS,
    RACE_MIN_PLAYERS,
    RACE_SONG_CREDITS,
    RACE_STAFF_COVERS,
    RACE_STAGES,
    RACE_TEST_JOIN_TIME,
    RACE_TEST_MIN_PLAYERS,
    RACE_TICK,
    RACE_WAIT_ODDS,
    RACE_WAIT_PRIZE,
    RACE_WINDOWS,
)
from wisp.text import countdown, text_length

if TYPE_CHECKING:
    from app import WispBot

_NO_PING: Final = discord.AllowedMentions.none()
_COLOR: Final = 0xFF6A55
_RACE_ART: Final = ASSETS_DIR / "race"
_COIN_ART: Final = ASSETS_DIR / "coinflip"
_FEST_GIF: Final = _RACE_ART / "fest.gif"
_EVENT_GIFS: Final = (
    (EventKind.MINE, _RACE_ART / "landmine.gif"),
    (EventKind.MINE_SURVIVED, _RACE_ART / "landmine.gif"),
    (EventKind.SABOTAGED, _RACE_ART / "sabotage.gif"),
    (EventKind.RAT, _RACE_ART / "rat.gif"),
)
_CHEERS: Final = ("wisp_excited", "wisp_happy", "wisp_lol", "wisp_wink")
_THREAD_NAME: Final = "Music Fest Races"
_THREAD_ARCHIVE_MINUTES: Final = 10080
"""A week: the longest Discord lets a thread sit before it archives itself."""

_CONTEXT: Final = "the Music Fest race"
_JOIN_CONTEXT: Final = "the race's Join button"
_BUTTON_CONTEXT: Final = "the race buttons"
_SONG_CONTEXT: Final = "making the race winner's song"
_LOCKER_CONTEXT: Final = "posting the race winner's song in their storage locker"
_JAM_CONTEXT: Final = "posting the race winner's song in Jam Space"
_CREDITS_CONTEXT: Final = "checking Wisp's Suno credits"
_JOIN_TEMPLATE: Final = re.compile(r"wisp:race:join:(?P<race>[0-9]+)")
_START_CONTEXT: Final = "the race's Start now button"
_START_TEMPLATE: Final = re.compile(r"wisp:race:start:(?P<race>[0-9]+)")

_EMBED_TEXT_LIMIT: Final = 4096
"""The most text Discord takes in an embed's description."""


def _refusal(text: RaceText, refusal: Refusal) -> str:
    """Why a press did nothing, in the presser's language."""
    answers = {
        Refusal.NOT_RACING: text.not_racing,
        Refusal.OUT: text.out,
        Refusal.LOST_TURN: text.sitting_refusal,
        Refusal.WAITING: text.waiting_refusal,
        Refusal.ALREADY: text.already_chose,
        Refusal.NOT_OFFERED: text.not_offered,
        Refusal.TAKEN: text.taken,
        Refusal.NOT_YOURS: text.not_yours,
        Refusal.BAD_PICK: text.bad_pick,
    }
    return answers[refusal].format(odds=f"{RACE_WAIT_ODDS:.0%}", prize=RACE_WAIT_PRIZE)


def _legend(text: RaceText) -> str:
    return text.legend.format(
        forward=RACE_FORWARD,
        gamble=f"{RACE_GAMBLE_ODDS:.0%}",
        wait=f"{RACE_WAIT_ODDS:.0%}",
        prize=RACE_WAIT_PRIZE,
    )


def _deal_rules(text: RaceText) -> str:
    return text.deal_rules.format(
        quiet=RACE_DEAL_QUIET, rat=RACE_DEAL_RAT, back=RACE_DEAL_RATTED
    )


def _cheered(text: str, cheer: str) -> str:
    """`text` with Wisp's cheer at the end of its first, English, line."""
    first, newline, rest = text.partition("\n")
    return f"{first} {cheer}{newline}{rest}" if cheer else text


async def _presser_text(bot: "WispBot", guild_id: int | None, user_id: int) -> RaceText:
    """The race's words in the language the member plays Rhyme Duel in."""
    if guild_id is None:
        return text_for(None)
    return text_for((await bot.players.get(guild_id, user_id)).rhyme_language)


async def race_languages(
    bot: "WispBot", guild_id: int, user_ids: tuple[int, ...]
) -> list[Language]:
    """The racers' Rhyme Duel languages besides English, once each, in order."""
    picked = {
        (await bot.players.get(guild_id, user_id)).rhyme_language
        for user_id in user_ids
    }
    return [
        language
        for language in Language
        if language is not Language.EN and language in picked
    ]


# ---
# Where races happen
# ---

_locks: dict[int, asyncio.Lock] = {}


def _lock(race_id: int) -> asyncio.Lock:
    """The lock that lets one change at a time reach a race."""
    return _locks.setdefault(race_id, asyncio.Lock())


async def _house(bot: "WispBot", guild: discord.Guild) -> discord.TextChannel | None:
    """The House, where invites go, when it is a text channel threads can start in."""
    house = await bot.house_channel(guild)
    return house if isinstance(house, discord.TextChannel) else None


async def _thread_of(
    guild: discord.Guild, thread_id: int | None
) -> discord.Thread | None:
    """The thread with this id, or None when it is gone."""
    if thread_id is None:
        return None
    found = guild.get_thread(thread_id)
    if found is not None:
        return found
    try:
        fetched = await guild.fetch_channel(thread_id)
    except discord.NotFound:
        return None
    return fetched if isinstance(fetched, discord.Thread) else None


async def races_thread(
    bot: "WispBot", guild: discord.Guild, house: discord.TextChannel
) -> discord.Thread:
    """The lasting Races thread off the House, opened again or made the first time."""
    thread = await _thread_of(guild, (await bot.settings.get(guild.id)).race_thread_id)
    if thread is not None:
        return await thread.edit(archived=False) if thread.archived else thread
    thread = await house.create_thread(
        name=_THREAD_NAME,
        type=discord.ChannelType.public_thread,
        auto_archive_duration=_THREAD_ARCHIVE_MINUTES,
    )
    await bot.settings.update(guild.id, race_thread_id=thread.id)
    return thread


async def _edit_invite(
    house: discord.TextChannel | None, row: RaceRow, text: str, *, keep_join: bool
) -> None:
    """Rewrite the invite in the House; without `keep_join` its button goes.

    A deleted invite is left alone.
    """
    if house is None or row.invite_message_id is None:
        return
    view = _join_view(row.id) if keep_join else None
    try:
        await house.get_partial_message(row.invite_message_id).edit(
            content=text, view=view, allowed_mentions=_NO_PING
        )
    except discord.NotFound:
        return


def _cheer(bot: "WispBot", rng: random.Random) -> str:
    """One of Wisp's excited app emojis, or "" when none is uploaded."""
    uploaded = [emoji for name in _CHEERS if (emoji := bot.emoji(name))]
    return rng.choice(uploaded) if uploaded else ""


def _picture(path: Path) -> discord.File:
    return discord.File(path, filename=path.name)


# ---
# The schedule
# ---


def window_bounds(day: date, slot: int) -> tuple[datetime, datetime]:
    """When the race window `slot` opens and closes on the UTC `day`."""
    opens, closes = RACE_WINDOWS[slot]
    return (
        datetime.combine(day, time(opens), UTC),
        datetime.combine(day, time(closes), UTC),
    )


def latest_start(day: date, slot: int) -> datetime:
    """The last moment the window's invite can go up and still close in it."""
    return window_bounds(day, slot)[1] - RACE_JOIN_TIME


def pick_start(
    day: date, slot: int, now: datetime, rng: random.Random
) -> datetime | None:
    """A random start in the window and not before `now`; None once it is too late."""
    earliest = max(window_bounds(day, slot)[0], now)
    latest = latest_start(day, slot)
    if earliest >= latest:
        return None
    return earliest + timedelta(
        seconds=rng.uniform(0, (latest - earliest).total_seconds())
    )


def is_race_day(day: date) -> bool:
    """Whether the UTC `day` runs the race windows; the days between run none."""
    return (day - RACE_FIRST_DAY).days % RACE_EVERY_DAYS == 0


async def plan_today(
    bot: "WispBot", guild_id: int, now: datetime, rng: random.Random
) -> None:
    """Plan the server's races for today's windows; planning twice changes nothing.

    A day between race days plans nothing. A window already over when this
    runs is noted as skipped.
    """
    day = now.astimezone(UTC).date()
    if not is_race_day(day):
        return
    for slot in range(len(RACE_WINDOWS)):
        start = pick_start(day, slot, now, rng)
        if start is None:
            await bot.races.plan(
                guild_id,
                day,
                slot,
                window_bounds(day, slot)[0],
                RacePhase.SKIPPED,
                "its window was over when it was planned",
            )
        else:
            await bot.races.plan(guild_id, day, slot, start)


async def race_blocker(
    bot: "WispBot",
    guild: discord.Guild,
    now: datetime,
    *,
    until: datetime | None,
    scheduled: bool,
) -> str | datetime | None:
    """Why a real race can't start now, or None when it can.

    Asleep, he gets a later start, when he wakes, if that is before `until`.
    A scheduled race also waits out a staff test life, and gives way to a
    real staff race started within RACE_STAFF_COVERS before it. The House is
    checked by the caller.
    """
    if scheduled and guild.id in bot.test_runs:
        return "a staff test life was running"
    if scheduled:
        staff_start = await bot.races.last_staff_start(guild.id)
        if staff_start is not None and now - staff_start < RACE_STAFF_COVERS:
            return "staff started this evening's race already"
    life = await bot.lives.current(guild.id)
    if life is None or life.phase is not Phase.ALIVE:
        return "Wisp isn't alive"
    if life.stage not in RACE_STAGES:
        return "Wisp is too young to race (Teen and up)"
    if await is_frozen(bot, guild.id):
        return "Wisp is frozen"
    if is_napping(life):
        wakes = nap_ends_at(life, now)
        return wakes if until is not None and wakes < until else "Wisp is asleep"
    if helper_role(guild, await bot.settings.get(guild.id)) is None:
        return "no Caretaker role is set"
    if await bot.races.live_in(guild.id) is not None:
        return "another race was on"
    try:
        credits = await bot.songs.credits_left()
    except ProviderError as error:
        await bot.report_error(guild, _CREDITS_CONTEXT, error)
        return "Wisp's Suno account could not be checked"
    if credits < RACE_SONG_CREDITS:
        return f"Wisp has {credits} Suno credits, under {RACE_SONG_CREDITS}"
    return None


# ---
# The invite
# ---


def invite_text(
    cheer: str,
    role: discord.Role | None,
    joined: tuple[int, ...],
    status: str,
    *,
    is_test: bool,
) -> str:
    """The invite: the ping, what it is, `status` and who has joined so far."""
    title = "♪ **WiSP's MUSIC FEST RACE**" + (" (test)" if is_test else "")
    racers = " ".join(
        f"{lane.circle} <@{user_id}>" for lane, user_id in zip(LANES, joined)
    )
    lines = [
        " ".join(part for part in (role.mention if role else "", title, cheer) if part),
        status,
        f"・Racers ({len(joined)}/{RACE_MAX_PLAYERS}): {racers or 'nobody yet'}",
    ]
    return "\n".join(lines)


def _joining_status(deadline: datetime) -> str:
    return (
        f"Race starts {countdown(deadline)}! Wisp needs a ride to the Music Fest.\n"
        "Press **Join** to race. First one there wins a song made by Wisp."
    )


def last_call_text(
    role: discord.Role | None, deadline: datetime, joined: int, least: int, link: str
) -> str:
    """The ping a minute before the start: how many joined and where to join."""
    call = f"♪ Race starts {countdown(deadline)}!"
    return (
        " ".join(part for part in (role.mention if role else "", call) if part)
        + f"\n・Racers so far: {joined} ({least} needed). Press **Join** on the "
        f"invite: {link}"
    )


def _pinging(role: discord.Role | None) -> discord.AllowedMentions:
    """Mentions that ping `role` alone, or nobody."""
    return _NO_PING if role is None else discord.AllowedMentions(roles=[role])


def _least(row: RaceRow) -> int:
    """How many racers `row` needs to start."""
    return RACE_TEST_MIN_PLAYERS if row.is_test else RACE_MIN_PLAYERS


async def _invite_role(
    bot: "WispBot", guild: discord.Guild, row: RaceRow
) -> discord.Role | None:
    """The Caretaker role a real race pings; a test race pings nobody."""
    if row.is_test:
        return None
    return helper_role(guild, await bot.settings.get(guild.id))


def _join_view(race_id: int) -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    view.add_item(JoinButton(race_id))
    view.add_item(StartNowButton(race_id))
    return view


async def _open(
    bot: "WispBot", guild: discord.Guild, row: RaceRow, now: datetime
) -> None:
    """Put the invite up in the House, or skip or put off the race and say why."""
    house = await _house(bot, guild)
    reason: str | datetime | None
    if house is None:
        reason = "the House is not set, or is not a text channel"
    elif row.is_test:
        reason = None
    else:
        until = (
            None
            if row.day is None or row.slot is None
            else latest_start(row.day, row.slot)
        )
        reason = await race_blocker(
            bot, guild, now, until=until, scheduled=row.day is not None
        )
    if isinstance(reason, datetime):
        await bot.races.update(row.id, start_at=reason)
        return
    if reason is not None or house is None:
        await bot.races.update(
            row.id, phase=RacePhase.SKIPPED, note=reason, ended_at=now
        )
        return
    await _post_invite(bot, guild, house, row, now)


async def _post_lost_invite(
    bot: "WispBot", guild: discord.Guild, row: RaceRow, now: datetime
) -> None:
    """Post the invite a restart cut off, with the whole join time again.

    A restart between a race going to JOINING and its invite being saved
    leaves no invite for anyone to join from; the race already passed its
    checks then.
    """
    house = await _house(bot, guild)
    if house is None:
        await bot.races.update(
            row.id,
            phase=RacePhase.SKIPPED,
            note="the House is not set, or is not a text channel",
            ended_at=now,
        )
        return
    await _post_invite(bot, guild, house, row, now)


async def _post_invite(
    bot: "WispBot",
    guild: discord.Guild,
    house: discord.TextChannel,
    row: RaceRow,
    now: datetime,
) -> None:
    """Open joining and put the invite up in the House.

    Joining lasts RACE_JOIN_TIME, or RACE_TEST_JOIN_TIME for a staff test race.
    """
    deadline = now + (RACE_TEST_JOIN_TIME if row.is_test else RACE_JOIN_TIME)
    await bot.races.update(row.id, phase=RacePhase.JOINING, deadline=deadline)
    role = await _invite_role(bot, guild, row)
    message = await house.send(
        invite_text(
            bot.emoji("wisp_excited"),
            role,
            (),
            _joining_status(deadline),
            is_test=row.is_test,
        ),
        view=_join_view(row.id),
        allowed_mentions=_pinging(role),
    )
    await bot.races.update(row.id, invite_message_id=message.id)


def _last_call_due(row: RaceRow, now: datetime) -> bool:
    """Whether to ping once more: joining ends within RACE_LAST_CALL, not full.

    Each race gets one last call.
    """
    return (
        row.last_call_message_id is None
        and row.invite_message_id is not None
        and row.deadline is not None
        and now >= row.deadline - RACE_LAST_CALL
        and len(row.joined) < RACE_MAX_PLAYERS
    )


async def _last_call(bot: "WispBot", guild: discord.Guild, row: RaceRow) -> None:
    """Ping the Caretakers in the House a last time, linking the invite.

    Without a House nothing is sent; closing the race deals with that.
    """
    house = await _house(bot, guild)
    if house is None or row.deadline is None or row.invite_message_id is None:
        return
    role = await _invite_role(bot, guild, row)
    link = house.get_partial_message(row.invite_message_id).jump_url
    message = await house.send(
        last_call_text(role, row.deadline, len(row.joined), _least(row), link),
        allowed_mentions=_pinging(role),
    )
    await bot.races.update(row.id, last_call_message_id=message.id)


async def _join(interaction: discord.Interaction, race_id: int) -> None:
    """Put the member in the race with the next color, or say why not."""
    bot = bot_of(interaction)
    await interaction.response.defer(ephemeral=True, thinking=True)
    user_id = interaction.user.id
    text = await _presser_text(bot, interaction.guild_id, user_id)
    now = discord.utils.utcnow()
    joined: RaceRow | None = None
    async with _lock(race_id):
        row = await bot.races.get(race_id)
        if (
            row is None
            or row.phase is not RacePhase.JOINING
            or row.deadline is None
            or now >= row.deadline
        ):
            answer = text.join_closed
        elif user_id in row.joined:
            circle = LANES[row.joined.index(user_id)].circle
            answer = text.already_in.format(circle=circle)
        elif len(row.joined) >= RACE_MAX_PLAYERS:
            answer = text.race_full
        else:
            racers = (*row.joined, user_id)
            await bot.races.update(race_id, joined=racers)
            joined = await bot.races.get(race_id)
            answer = text.joined.format(
                circle=LANES[len(racers) - 1].circle, when=countdown(row.deadline)
            )
    if joined is not None and joined.deadline is not None and interaction.guild:
        role = await _invite_role(bot, interaction.guild, joined)
        invite = invite_text(
            bot.emoji("wisp_excited"),
            role,
            joined.joined,
            _joining_status(joined.deadline),
            is_test=joined.is_test,
        )
        if interaction.message is not None:
            await interaction.message.edit(content=invite, allowed_mentions=_NO_PING)
    await say_privately(interaction, answer)


class JoinButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=_JOIN_TEMPLATE,
):
    """The invite's Join button; the race's id is in its custom id."""

    def __init__(self, race_id: int) -> None:
        super().__init__(
            discord.ui.Button(
                label=JOIN_LABEL,
                style=discord.ButtonStyle.success,
                custom_id=f"wisp:race:join:{race_id}",
            )
        )
        self.race_id = race_id

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "JoinButton":
        """Rebuild the button after a restart."""
        return cls(int(match["race"]))

    async def callback(self, interaction: discord.Interaction) -> None:
        """Join whoever pressed it."""
        await press(
            interaction, _JOIN_CONTEXT, lambda pressed: _join(pressed, self.race_id)
        )


async def _start_now(interaction: discord.Interaction, race_id: int) -> None:
    """End joining now when enough have joined, or say why not.

    Joining ends by moving its deadline to now; the next race tick starts the
    race, as it would have at the deadline.
    """
    bot = bot_of(interaction)
    await interaction.response.defer(ephemeral=True, thinking=True)
    text = await _presser_text(bot, interaction.guild_id, interaction.user.id)
    now = discord.utils.utcnow()
    async with _lock(race_id):
        row = await bot.races.get(race_id)
        if (
            row is None
            or row.phase is not RacePhase.JOINING
            or row.deadline is None
            or now >= row.deadline
        ):
            answer = text.join_closed
        elif len(row.joined) < _least(row):
            answer = text.start_too_few.format(
                least=_least(row), joined=len(row.joined)
            )
        else:
            await bot.races.update(race_id, deadline=now)
            answer = text.starting
    await say_privately(interaction, answer)


class StartNowButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=_START_TEMPLATE,
):
    """The invite's Start now button; anyone may press it once enough joined."""

    def __init__(self, race_id: int) -> None:
        super().__init__(
            discord.ui.Button(
                label=START_LABEL,
                style=discord.ButtonStyle.primary,
                custom_id=f"wisp:race:start:{race_id}",
            )
        )
        self.race_id = race_id

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "StartNowButton":
        """Rebuild the button after a restart."""
        return cls(int(match["race"]))

    async def callback(self, interaction: discord.Interaction) -> None:
        """Start the race for whoever pressed it, when enough joined."""
        await press(
            interaction,
            _START_CONTEXT,
            lambda pressed: _start_now(pressed, self.race_id),
        )


async def _close_joining(
    bot: "WispBot",
    guild: discord.Guild,
    row: RaceRow,
    now: datetime,
    rng: random.Random,
) -> None:
    """End joining: call the race off when too few joined, else start it."""
    house = await _house(bot, guild)
    role = await _invite_role(bot, guild, row)
    cheer = bot.emoji("wisp_excited")
    least = _least(row)
    if len(row.joined) < least or house is None:
        await bot.races.update(
            row.id,
            phase=RacePhase.CANCELED,
            note=f"{len(row.joined)} joined" if house else "the House is gone",
            ended_at=now,
        )
        status = "Not enough racers joined. No race this time."
        await _edit_invite(
            house,
            row,
            invite_text(cheer, role, row.joined, status, is_test=row.is_test),
            keep_join=False,
        )
        if house is not None:
            await _post_missed(bot, guild, house, len(row.joined), least, rng)
        return
    race = game.new_race(list(row.joined), rng)
    race.languages = await race_languages(bot, guild.id, row.joined)
    game.start_turn(race, rng)
    thread = await races_thread(bot, guild, house)
    deadline = now + game.turn_length(race.turn)
    await bot.races.update(
        row.id,
        phase=RacePhase.RACING,
        state=game.to_json(race),
        thread_id=thread.id,
        deadline=deadline,
    )
    status = f"The race is on in {thread.mention}!"
    await _edit_invite(
        house,
        row,
        invite_text(cheer, role, row.joined, status, is_test=row.is_test),
        keep_join=False,
    )
    tags = " ".join(game.tag(race, user_id) for user_id in row.joined)
    racing = in_languages(race.languages, lambda text: text.racing.format(tags=tags))
    await thread.send(
        _cheered(racing, _cheer(bot, rng)),
        allowed_mentions=discord.AllowedMentions(
            users=[discord.Object(user_id) for user_id in row.joined]
        ),
    )
    started = await bot.races.get(row.id)
    if started is not None:
        await _show_board(bot, guild, thread, started, race, deadline, rng)


async def _post_missed(
    bot: "WispBot",
    guild: discord.Guild,
    house: discord.TextChannel,
    joined: int,
    least: int,
    rng: random.Random,
) -> None:
    """Say in the House that the race is off and Wisp missed the Fest, crying."""
    life = await bot.lives.current(guild.id)
    gif = None if life is None else mood_image(life.stage, MoodGif.CRY, rng)
    text = (
        f"♪ Only {joined} of the {least} racers needed joined. Nobody gave Wisp "
        "a ride, so he missed the Music Fest."
    )
    if gif is None:
        await house.send(text, allowed_mentions=_NO_PING)
    else:
        await house.send(text, file=_picture(gif), allowed_mentions=_NO_PING)


# ---
# The board
# ---


class Action(StrEnum):
    """What a race button does. The first three are the moves."""

    FORWARD = auto()
    GAMBLE = auto()
    WAIT = auto()
    BONUS = auto()
    SABOTAGE = auto()
    AIM = auto()
    DEAL = auto()
    PARTNER = auto()
    QUIET = auto()
    RAT = auto()


_MOVES: Final[
    dict[Action, tuple[Move, Callable[[RaceText], str], discord.ButtonStyle]]
] = {
    Action.FORWARD: (
        Move.FORWARD,
        lambda text: text.forward,
        discord.ButtonStyle.primary,
    ),
    Action.GAMBLE: (Move.GAMBLE, lambda text: text.gamble, discord.ButtonStyle.danger),
    Action.WAIT: (Move.WAIT, lambda text: text.wait, discord.ButtonStyle.secondary),
}


def _locked_in(text: RaceText, move: Move) -> str:
    """The private answer to a move button."""
    answers = {
        Move.FORWARD: text.locked_forward,
        Move.GAMBLE: text.locked_gamble,
        Move.WAIT: text.locked_wait,
    }
    return answers[move].format(
        forward=RACE_FORWARD, odds=f"{RACE_WAIT_ODDS:.0%}", prize=RACE_WAIT_PRIZE
    )


_TURN_TEMPLATE: Final = re.compile(
    r"wisp:race:(?P<race>[0-9]+):(?P<turn>[0-9]+):"
    rf"(?P<action>{'|'.join(Action)})(?::(?P<target>[0-9]+))?"
)


def _turn_view(race_id: int, race: Race) -> discord.ui.View:
    """The board's buttons for this turn, in the race's languages: the moves,
    then whatever is up."""
    languages = race.languages
    view = discord.ui.View(timeout=None)
    for action, (_, word, style) in _MOVES.items():
        view.add_item(
            RaceButton(
                race_id, race.turn, action, label=label(languages, word), style=style
            )
        )
    if race.bonus_offered:
        taken = race.bonus_by
        view.add_item(
            RaceButton(
                race_id,
                race.turn,
                Action.BONUS,
                label=(
                    label(
                        languages,
                        lambda text: text.bonus_button.format(bonus=RACE_BONUS),
                    )
                    if taken is None
                    else label(languages, lambda text: text.bonus_taken)
                ),
                emoji=None if taken is None else game.lane_of(race, taken).circle,
                style=discord.ButtonStyle.success,
                disabled=taken is not None,
                row=1,
            )
        )
    if game.sabotage_open(race):
        view.add_item(
            RaceButton(
                race_id,
                race.turn,
                Action.SABOTAGE,
                label=label(languages, lambda text: text.sabotage),
                style=discord.ButtonStyle.danger,
                row=1,
            )
        )
    if race.deal is not None:
        view.add_item(
            RaceButton(
                race_id,
                race.turn,
                Action.DEAL,
                label=label(languages, lambda text: text.snitch_deal),
                style=discord.ButtonStyle.secondary,
                row=1,
            )
        )
    return view


def _board_picture(
    race: Race, life: Life | None, rng: random.Random
) -> discord.File | None:
    """The gif for what just happened, else Wisp happy at his stage."""
    kinds = {event.kind for event in race.events}
    for kind, path in _EVENT_GIFS:
        if kind in kinds:
            return _picture(path)
    happy = None if life is None else mood_image(life.stage, MoodGif.HAPPY, rng)
    return None if happy is None else _picture(happy)


def _news_line(race: Race, event: game.Event, languages: list[Language]) -> str:
    """One line of the last turn's news, in `languages`."""
    return in_languages(languages, lambda text: f"・{game.describe(race, event, text)}")


def turn_header(race: Race, deadline: datetime) -> str:
    """The board message's text above the board: the turn, when it ends, and
    who still has to pick a move.

    Everyone picks at the same time, so this is what racers look for first.
    """
    languages = race.languages
    when = countdown(deadline)
    heading = in_languages(
        languages,
        lambda text: text.turn_header.format(
            turn=race.turn, turns=RACE_MAX_TURNS, when=when
        ),
    )
    picking = " ".join(
        game.tag(race, racer.user_id)
        for racer in race.racers
        if game.can_move(racer) and racer.user_id not in race.moves
    )
    if picking:
        words = " / ".join(every_language(languages, lambda text: text.still_picking))
        status = f"・{words}: {picking}"
    else:
        status = "・" + " / ".join(
            every_language(languages, lambda text: text.all_picked)
        )
    return f"### {heading}\n{status}"


def _turn_lines(race: Race, languages: list[Language]) -> list[str]:
    """What else is going on in the turn being played, in `languages`."""
    playing = game.in_play(race)
    sitting = " ".join(
        game.tag(race, racer.user_id) for racer in playing if racer.lost_turns
    )
    waiting = " ".join(
        game.tag(race, racer.user_id) for racer in playing if racer.waiting
    )
    out = " ".join(game.tag(race, racer.user_id) for racer in race.racers if racer.out)
    lines: list[Callable[[RaceText], str]] = []
    if out:
        lines.append(lambda text: text.knocked_out.format(tags=out))
    if sitting:
        lines.append(lambda text: text.sitting_out.format(tags=sitting))
    if waiting:
        lines.append(lambda text: text.waiting_shot.format(tags=waiting))
    if race.bonus_offered:
        lines.append(lambda text: text.bonus_up.format(bonus=RACE_BONUS))
    if race.sabotage_offered:
        lines.append(lambda text: text.sabotage_up)
    deal = race.deal
    if deal is not None:
        lander = game.tag(race, deal.lander)
        if deal.partner is None:
            lines.append(lambda text: text.deal_picking.format(lander=lander))
        else:
            partner = game.tag(race, deal.partner)
            lines.append(
                lambda text: text.deal_deciding.format(lander=lander, partner=partner)
            )
    return [in_languages(languages, line) for line in lines]


def _board_text(
    race: Race,
    deadline: datetime | None,
    cheer: str,
    news_languages: list[Language],
    turn_languages: list[Language],
) -> str:
    """The board embed's description: the board, the news in `news_languages`
    and the turn in `turn_languages`."""
    parts = [f"{cheer}\n{game.board(race)}" if cheer else game.board(race)]
    if race.events:
        news = [_news_line(race, event, news_languages) for event in race.events]
        heading = in_languages(news_languages, lambda text: text.last_turn)
        parts.append("\n".join([heading, *news]))
    turn = [] if deadline is None else _turn_lines(race, turn_languages)
    if turn:
        parts.append("\n".join(turn))
    return "\n\n".join(parts)


def board_embed(
    race: Race, deadline: datetime | None, cheer: str, picture: str | None
) -> discord.Embed:
    """The race message: the board, the last turn's news and this turn.

    With no `deadline` the race is over and only the board and news show.
    When the race's languages make it too long for Discord, the news goes
    English first, since the turn is what racers act on; then all of it.
    """
    languages = race.languages
    for news_languages, turn_languages in (
        (languages, languages),
        ([], languages),
        ([], []),
    ):
        description = _board_text(race, deadline, cheer, news_languages, turn_languages)
        if text_length(description) <= _EMBED_TEXT_LIMIT:
            break
    # No embed title: the turn line above the board is the message's one
    # header, and the race's invite names the race.
    embed = discord.Embed(description=description, color=_COLOR)
    if deadline is not None:
        embed.set_footer(text="\n".join(every_language(turn_languages, _legend)))
    if picture is not None:
        embed.set_image(url=f"attachment://{picture}")
    return embed


async def _show_board(
    bot: "WispBot",
    guild: discord.Guild,
    thread: discord.Thread,
    row: RaceRow,
    race: Race,
    deadline: datetime | None,
    rng: random.Random,
) -> None:
    """Redraw the race message for a new turn, or post it when there is none.

    With no `deadline` the race is over and the buttons go.
    """
    life = await bot.lives.current(guild.id)
    picture = _board_picture(race, life, rng)
    embed = board_embed(
        race,
        deadline,
        _cheer(bot, rng),
        None if picture is None else picture.filename,
    )
    files = [] if picture is None else [picture]
    header = None if deadline is None else turn_header(race, deadline)
    view = None if deadline is None else _turn_view(row.id, race)
    if row.board_message_id is not None:
        try:
            await thread.get_partial_message(row.board_message_id).edit(
                content=header,
                embed=embed,
                attachments=files,
                view=view,
                allowed_mentions=_NO_PING,
            )
            return
        except discord.NotFound:
            pass
    message = (
        await thread.send(embed=embed, files=files, allowed_mentions=_NO_PING)
        if view is None
        else await thread.send(
            header,
            embed=embed,
            files=files,
            view=view,
            allowed_mentions=_NO_PING,
        )
    )
    await bot.races.update(row.id, board_message_id=message.id)


async def _refresh_header(guild: discord.Guild, row: RaceRow, race: Race) -> None:
    """Redraw only the text above the board, as when a racer picks a move."""
    thread = await _thread_of(guild, row.thread_id)
    if thread is None or row.board_message_id is None or row.deadline is None:
        return
    try:
        await thread.get_partial_message(row.board_message_id).edit(
            content=turn_header(race, row.deadline), allowed_mentions=_NO_PING
        )
    except discord.NotFound:
        return


async def _refresh_buttons(guild: discord.Guild, row: RaceRow, race: Race) -> None:
    """Redraw only the board's buttons, as when the Bonus is taken mid-turn."""
    thread = await _thread_of(guild, row.thread_id)
    if thread is None or row.board_message_id is None:
        return
    try:
        await thread.get_partial_message(row.board_message_id).edit(
            view=_turn_view(row.id, race)
        )
    except discord.NotFound:
        return


# ---
# Pressing the race buttons
# ---


@dataclass
class _Outcome:
    """What a press did: the private answer, any picker, and what to update."""

    answer: str
    changed: bool = False
    view: discord.ui.View | None = None
    redraw: bool = False
    ping: int | None = None


def _picker(
    race_id: int,
    race: Race,
    action: Action,
    user_ids: list[int],
    name_of: Callable[[int], str],
) -> discord.ui.View:
    """Private buttons to pick a player, each in their color."""
    view = discord.ui.View(timeout=None)
    for user_id in user_ids:
        view.add_item(
            RaceButton(
                race_id,
                race.turn,
                action,
                user_id,
                label=name_of(user_id)[:80],
                emoji=game.lane_of(race, user_id).circle,
            )
        )
    return view


def _deal_view(race_id: int, race: Race, text: RaceText) -> discord.ui.View:
    """The private Stay quiet and Rat buttons of a snitch deal."""
    view = discord.ui.View(timeout=None)
    view.add_item(
        RaceButton(
            race_id,
            race.turn,
            Action.QUIET,
            label=text.stay_quiet,
            style=discord.ButtonStyle.success,
        )
    )
    view.add_item(
        RaceButton(
            race_id,
            race.turn,
            Action.RAT,
            label=text.rat_button,
            style=discord.ButtonStyle.danger,
        )
    )
    return view


def _deal_question(race: Race, other: int, text: RaceText) -> str:
    question = text.deal_question.format(other=game.tag(race, other))
    return f"{question}\n{_deal_rules(text)}"


def _open_deal(
    race_id: int,
    race: Race,
    user_id: int,
    name_of: Callable[[int], str],
    text: RaceText,
) -> _Outcome:
    """The Snitch deal button: the finder picks a partner, then both answer."""
    deal = race.deal
    if deal is None:
        return _Outcome(_refusal(text, Refusal.NOT_OFFERED))
    if user_id == deal.lander and deal.partner is None:
        partners = [racer.user_id for racer in game.deal_partners(race)]
        if not partners:
            return _Outcome(text.deal_nobody)
        return _Outcome(
            text.deal_found,
            view=_picker(race_id, race, Action.PARTNER, partners, name_of),
        )
    if deal.partner is None or user_id not in (deal.lander, deal.partner):
        return _Outcome(_refusal(text, Refusal.NOT_YOURS))
    if user_id in deal.choices:
        return _Outcome(_refusal(text, Refusal.ALREADY))
    other = deal.partner if user_id == deal.lander else deal.lander
    return _Outcome(
        _deal_question(race, other, text), view=_deal_view(race_id, race, text)
    )


def apply_press(
    race_id: int,
    race: Race,
    user_id: int,
    action: Action,
    target: int | None,
    name_of: Callable[[int], str],
    text: RaceText,
) -> _Outcome:
    """Do what the button `action` asks for `user_id`, changing `race`, and
    answer in `text`, the presser's language."""
    refusal: Refusal | None
    if action in _MOVES:
        move = _MOVES[action][0]
        refusal = game.choose(race, user_id, move)
        outcome = _Outcome(_locked_in(text, move), changed=True)
    elif action is Action.BONUS:
        refusal = game.take_bonus(race, user_id)
        outcome = _Outcome(
            text.bonus_grabbed.format(bonus=RACE_BONUS), changed=True, redraw=True
        )
    elif action is Action.SABOTAGE:
        refusal = game.claim_sabotage(race, user_id)
        targets = [racer.user_id for racer in game.sabotage_targets(race, user_id)]
        outcome = _Outcome(
            text.sabotage_who,
            changed=True,
            redraw=True,
            view=_picker(race_id, race, Action.AIM, targets, name_of),
        )
        if refusal is None and not targets:
            outcome.answer, outcome.view = text.sabotage_nobody, None
    elif action is Action.AIM and target is not None:
        refusal = game.aim_sabotage(race, user_id, target)
        outcome = _Outcome(text.sabotage_done, changed=True)
    elif action is Action.DEAL:
        return _open_deal(race_id, race, user_id, name_of, text)
    elif action is Action.PARTNER and target is not None:
        refusal = game.pick_partner(race, user_id, target)
        outcome = _Outcome(
            _deal_question(race, target, text),
            changed=True,
            view=_deal_view(race_id, race, text),
            ping=target,
        )
    elif action in (Action.QUIET, Action.RAT):
        refusal = game.answer_deal(race, user_id, Choice(action.value))
        said = text.stay_quiet if action is Action.QUIET else text.rat_button
        outcome = _Outcome(text.locked_choice.format(said=said), changed=True)
    else:
        refusal = Refusal.BAD_PICK
        outcome = _Outcome("")
    return outcome if refusal is None else _Outcome(_refusal(text, refusal))


async def _act(
    interaction: discord.Interaction,
    race_id: int,
    turn: int,
    action: Action,
    target: int | None,
) -> None:
    """Handle a race button press and answer it privately."""
    bot = bot_of(interaction)
    await interaction.response.defer(ephemeral=True, thinking=True)
    guild = interaction.guild
    user_id = interaction.user.id
    text = await _presser_text(bot, interaction.guild_id, user_id)

    def name_of(member_id: int) -> str:
        member = None if guild is None else guild.get_member(member_id)
        return member.display_name if member is not None else "Racer"

    async with _lock(race_id):
        row = await bot.races.get(race_id)
        race = None if row is None or row.state is None else game.from_json(row.state)
        if row is None or race is None or row.phase is not RacePhase.RACING:
            outcome = _Outcome(text.turn_over)
        elif race.turn != turn:
            outcome = _Outcome(text.turn_over)
        else:
            outcome = apply_press(race_id, race, user_id, action, target, name_of, text)
            if outcome.changed:
                await bot.races.update(race_id, state=game.to_json(race))
                if action in _MOVES and guild is not None:
                    await _refresh_header(guild, row, race)
    if row is not None and race is not None and guild is not None:
        if outcome.redraw:
            await _refresh_buttons(guild, row, race)
        if outcome.ping is not None:
            thread = await _thread_of(guild, row.thread_id)
            if thread is not None:
                partner, who = f"<@{outcome.ping}>", game.tag(race, user_id)
                await thread.send(
                    in_languages(
                        race.languages,
                        lambda each: each.deal_ping.format(
                            partner=partner, who=who, button=each.snitch_deal
                        ),
                    ),
                    allowed_mentions=discord.AllowedMentions(
                        users=[discord.Object(outcome.ping)]
                    ),
                )
    await say_privately(interaction, outcome.answer, view=outcome.view)


class RaceButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=_TURN_TEMPLATE,
):
    """A race button: on the board, or in a private picker.

    Its custom id holds the race, the turn it belongs to, what it does and
    any player it picks, so it keeps working after the bot restarts and a
    press from an old turn is turned away.
    """

    def __init__(
        self,
        race_id: int,
        turn: int,
        action: Action,
        target: int | None = None,
        *,
        label: str | None = None,
        style: discord.ButtonStyle = discord.ButtonStyle.secondary,
        emoji: str | None = None,
        disabled: bool = False,
        row: int | None = None,
    ) -> None:
        custom_id = f"wisp:race:{race_id}:{turn}:{action.value}"
        if target is not None:
            custom_id += f":{target}"
        super().__init__(
            discord.ui.Button(
                label=label,
                style=style,
                emoji=emoji,
                disabled=disabled,
                row=row,
                custom_id=custom_id,
            )
        )
        self.race_id = race_id
        self.turn = turn
        self.action = action
        self.target = target

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "RaceButton":
        """Rebuild the button a press reached."""
        target = match["target"]
        return cls(
            int(match["race"]),
            int(match["turn"]),
            Action(match["action"]),
            None if target is None else int(target),
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        """Do what the button does for whoever pressed it."""

        async def acted(pressed: discord.Interaction) -> None:
            await _act(pressed, self.race_id, self.turn, self.action, self.target)

        await press(
            interaction, _BUTTON_CONTEXT, acted, (*EXPECTED_FAILURES, ValueError)
        )


# ---
# Playing the turns
# ---


async def _lose_thread(bot: "WispBot", row: RaceRow, now: datetime) -> None:
    """Call off a race whose Races thread was deleted under it."""
    await bot.races.update(
        row.id,
        phase=RacePhase.CANCELED,
        note="the Races thread is gone",
        ended_at=now,
    )


async def _play(
    bot: "WispBot",
    guild: discord.Guild,
    row: RaceRow,
    now: datetime,
    rng: random.Random,
) -> None:
    """Play the turn once its time is up or everyone has chosen, then show it.

    The next turn starts, or the race goes to its finish.
    """
    if row.state is None:
        return
    due = row.deadline is None or now >= row.deadline
    if not due and not game.everyone_chose(game.from_json(row.state)):
        return
    async with _lock(row.id):
        fresh = await bot.races.get(row.id)
        if fresh is None or fresh.phase is not RacePhase.RACING or fresh.state is None:
            return
        race = game.from_json(fresh.state)
        game.play_turn(race, rng)
        over = bool(game.contenders(race)) or not game.in_play(race)
        deadline: datetime | None = None
        if over:
            await bot.races.update(
                row.id,
                phase=RacePhase.FINISHING,
                state=game.to_json(race),
                deadline=None,
            )
        else:
            game.start_turn(race, rng)
            deadline = now + game.turn_length(race.turn)
            await bot.races.update(row.id, state=game.to_json(race), deadline=deadline)
        played = await bot.races.get(row.id)
    if played is None:
        return
    thread = await _thread_of(guild, played.thread_id)
    if thread is None:
        await _lose_thread(bot, row, now)
        return
    await _show_board(bot, guild, thread, played, race, deadline, rng)
    if over:
        await _finish(bot, guild, played, now, rng)


async def _post_flips(
    thread: discord.Thread, race: Race, flips: list[game.Flip]
) -> None:
    """Show each tiebreak flip: Wisp's coin spins, then lands on a side."""
    languages = race.languages
    tied = sorted({flip.heads for flip in flips} | {flip.tails for flip in flips})
    tags = ", ".join(game.tag(race, user_id) for user_id in tied)
    await thread.send(
        in_languages(languages, lambda text: text.tie.format(tags=tags)),
        allowed_mentions=_NO_PING,
    )
    for flip in flips:
        heads, tails = game.tag(race, flip.heads), game.tag(race, flip.tails)
        winner = game.tag(race, flip.winner)
        won_heads = flip.winner == flip.heads
        intro = in_languages(
            languages, lambda text: text.flip_intro.format(heads=heads, tails=tails)
        )
        message = await thread.send(
            intro, file=_picture(_COIN_ART / "coinflip.gif"), allowed_mentions=_NO_PING
        )
        await asyncio.sleep(RACE_FLIP_SPIN.total_seconds())
        landed = in_languages(
            languages,
            lambda text: text.flip_landed.format(
                side=text.heads if won_heads else text.tails, winner=winner
            ),
        )
        side = "heads" if won_heads else "tails"
        await message.edit(
            content=f"{intro}\n{landed}",
            attachments=[_picture(_COIN_ART / f"{side}.png")],
            allowed_mentions=_NO_PING,
        )


async def _finish(
    bot: "WispBot",
    guild: discord.Guild,
    row: RaceRow,
    now: datetime,
    rng: random.Random,
) -> None:
    """Find the winner, by coin flip on a tie, and send them to the Fest.

    The winner is saved before the flips are shown, so a restart part way
    through never picks another. A real race's song is made after this.
    """
    if row.state is None:
        return
    race = game.from_json(row.state)
    thread = await _thread_of(guild, row.thread_id)
    if thread is None:
        await _lose_thread(bot, row, now)
        return
    winner = row.winner_id
    if winner is None:
        tied = game.contenders(race)
        if not tied:
            await bot.races.update(
                row.id,
                phase=RacePhase.DONE,
                note="nobody reached the Fest",
                ended_at=now,
            )
            await thread.send(
                in_languages(race.languages, lambda text: text.nobody),
                allowed_mentions=_NO_PING,
            )
            return
        winner, flips = game.flip_off(tied, rng)
        await bot.races.update(row.id, winner_id=winner)
        if flips:
            await _post_flips(thread, race, flips)
    who = game.tag(race, winner)
    arrived = in_languages(
        race.languages,
        lambda text: text.winner.format(who=who)
        + "\n"
        + (text.prize_test if row.is_test else text.prize_song),
    )
    await thread.send(
        _cheered(arrived, _cheer(bot, rng)),
        file=_picture(_FEST_GIF),
        allowed_mentions=discord.AllowedMentions(users=[discord.Object(winner)]),
    )
    await bot.races.update(
        row.id,
        phase=RacePhase.DONE,
        ended_at=now,
        song=None if row.is_test else Song.MAKING,
    )
    house = await _house(bot, guild)
    if house is not None:
        await house.send(
            f"♪ <@{winner}> won the Music Fest race! {thread.mention}",
            allowed_mentions=_NO_PING,
        )


async def advance(
    bot: "WispBot",
    guild: discord.Guild,
    row: RaceRow,
    now: datetime,
    rng: random.Random,
) -> None:
    """Move one race on to where it should be at `now`."""
    match row.phase:
        case RacePhase.PLANNED if now >= row.start_at:
            await _open(bot, guild, row, now)
        case RacePhase.JOINING if row.invite_message_id is None:
            await _post_lost_invite(bot, guild, row, now)
        case RacePhase.JOINING if row.deadline is None or now >= row.deadline:
            await _close_joining(bot, guild, row, now, rng)
        case RacePhase.JOINING if _last_call_due(row, now):
            await _last_call(bot, guild, row)
        case RacePhase.RACING:
            await _play(bot, guild, row, now, rng)
        case RacePhase.FINISHING:
            await _finish(bot, guild, row, now, rng)


# ---
# The prize
# ---


def song_description(name: str) -> str:
    """What Wisp asks Suno for: a victory song for the winner, by name."""
    return (
        f"An upbeat, joyful festival anthem celebrating {name}, who just won "
        "Wisp's Music Fest race. Wisp is a tiny fire sprite who loves music; "
        "this is the victory party at the festival."
    )


async def deliver_song(bot: "WispBot", row: RaceRow) -> None:
    """Make the winner's song and post its link where it belongs.

    It goes to the Races thread and the winner's storage locker, pinging
    them, and to Jam Space with Wisp's other music, pinging no one. A winner
    who left the server gets no locker post. The request's key is the race,
    so asking again after a restart gets the same song instead of paying for
    another. A failure to make it is posted as an error and the song is
    marked failed; a failed post is reported and the other places still get
    theirs.
    """
    guild = bot.get_guild(row.guild_id)
    if guild is None or row.winner_id is None or row.state is None:
        return
    winner = row.winner_id
    member = guild.get_member(winner)
    try:
        url = await bot.songs.make_song(
            song_description(member.display_name if member else "the winner"),
            key=f"wisp-race-{row.guild_id}-{row.id}",
        )
    except ProviderError as error:
        await bot.races.update(row.id, song=Song.FAILED, note=str(error)[:200])
        thread = await _thread_of(guild, row.thread_id)
        await bot.report_error(guild, _SONG_CONTEXT, error, where=thread)
        return
    await bot.races.update(row.id, song=Song.POSTED, song_url=url)
    race = game.from_json(row.state)
    tag = game.tag(race, winner)
    yours = in_languages(
        race.languages, lambda text: text.song.format(who=tag, url=url)
    )
    pinged = discord.AllowedMentions(users=[discord.Object(winner)])
    await _post_song(
        bot, guild, _SONG_CONTEXT, _thread_of(guild, row.thread_id), yours, pinged
    )
    if member is not None:
        await _post_song(
            bot, guild, _LOCKER_CONTEXT, open_room(bot, guild, member), yours, pinged
        )
    await _post_song(
        bot,
        guild,
        _JAM_CONTEXT,
        studio_thread(bot, guild.id, "jam_thread_id"),
        in_languages(
            race.languages,
            lambda text: text.jam_song.format(who=f"<@{winner}>", url=url),
        ),
        _NO_PING,
    )


async def _post_song(
    bot: "WispBot",
    guild: discord.Guild,
    context: str,
    where: Awaitable[discord.abc.Messageable | None],
    text: str,
    mentions: discord.AllowedMentions,
) -> None:
    """Post the song in one place, or nowhere when the place is gone.

    A failure is reported, not raised, so the next place still gets the song.
    """
    try:
        place = await where
        if place is not None:
            await place.send(text, allowed_mentions=mentions)
    except (RoomError, StudioError, discord.HTTPException) as error:
        await bot.report_error(guild, context, error)


# ---
# The race loop
# ---


class RaceLoop(commands.Cog):
    """Plans each day's races and moves every race along every RACE_TICK."""

    def __init__(self, bot: "WispBot") -> None:
        self.bot = bot
        self.rng = random.Random()
        self._planned: dict[int, date] = {}
        self._failures: dict[int, int] = {}
        self._songs: dict[int, asyncio.Task[None]] = {}

    async def cog_load(self) -> None:
        """Start the loop."""
        self.race_loop.start()

    async def cog_unload(self) -> None:
        """Stop the loop and any song still being made."""
        self.race_loop.cancel()
        for task in self._songs.values():
            task.cancel()

    @tasks.loop(seconds=RACE_TICK.total_seconds())
    async def race_loop(self) -> None:
        await self.run_tick(discord.utils.utcnow())

    @race_loop.before_loop
    async def _before_race_loop(self) -> None:
        await self.bot.wait_until_ready()

    @race_loop.error
    async def _on_race_loop_error(self, error: BaseException) -> None:
        await self.bot.report_error_everywhere("race loop", error)
        await asyncio.sleep(RACE_TICK.total_seconds())
        self.race_loop.restart()

    async def run_tick(self, now: datetime) -> None:
        """Plan today's races, move each race on and start any song to make.

        A race that fails is reported in its server and tried again next
        tick; after RACE_MAX_FAILURES failures in a row it is called off.
        """
        today = now.astimezone(UTC).date()
        for guild_id in await self.bot.settings.guilds():
            if self._planned.get(guild_id) != today:
                await plan_today(self.bot, guild_id, now, self.rng)
                self._planned[guild_id] = today
        for row in await self.bot.races.unfinished():
            guild = self.bot.get_guild(row.guild_id)
            if guild is not None:
                await self._advance(guild, row, now)
        for row in await self.bot.races.songs_making():
            if row.id not in self._songs:
                task = asyncio.create_task(self._make_song(row))
                self._songs[row.id] = task

    async def _advance(self, guild: discord.Guild, row: RaceRow, now: datetime) -> None:
        try:
            await advance(self.bot, guild, row, now, self.rng)
        except (pymysql.err.Error, discord.HTTPException, ValueError) as error:
            failures = self._failures.get(row.id, 0) + 1
            self._failures[row.id] = failures
            await self.bot.report_error(guild, _CONTEXT, error)
            if failures >= RACE_MAX_FAILURES:
                await self._call_off(row, failures, now)
            return
        self._failures.pop(row.id, None)

    async def _call_off(self, row: RaceRow, failures: int, now: datetime) -> None:
        """Stop a race that keeps failing; a failure here is reported too."""
        try:
            await self.bot.races.update(
                row.id,
                phase=RacePhase.CANCELED,
                note=f"called off after {failures} failures",
                ended_at=now,
            )
        except pymysql.err.Error as error:
            await self.bot.report_error(
                self.bot.get_guild(row.guild_id), _CONTEXT, error
            )
            return
        self._failures.pop(row.id, None)

    async def _make_song(self, row: RaceRow) -> None:
        """Deliver one winner's song; a failure is reported in its server."""
        try:
            await deliver_song(self.bot, row)
        except (pymysql.err.Error, discord.HTTPException, ValueError) as error:
            await self.bot.report_error(
                self.bot.get_guild(row.guild_id), _SONG_CONTEXT, error
            )
        finally:
            self._songs.pop(row.id, None)


# ---
# Staff commands
# ---


@commands.command(name="race")
async def race_now(ctx: StaffContext) -> None:
    """Start a race now, outside the schedule, with every other check.

    It is that evening's race: a scheduled one due soon after is skipped.
    """
    bot = ctx.bot
    guild = guild_of(ctx)
    now = discord.utils.utcnow()
    if await _house(bot, guild) is None:
        await reply(
            ctx, "♪ No race: Wisp's House is not set, or is not a text channel."
        )
        return
    reason = await race_blocker(bot, guild, now, until=None, scheduled=False)
    if reason is not None:
        await reply(ctx, f"♪ No race: {reason}.")
        return
    await bot.races.start_now(guild.id, now, is_test=False)
    await reply(ctx, "♪ The race invite is going up in the House.")


@commands.command(name="racetest")
async def race_test(ctx: StaffContext) -> None:
    """Start a test race now: no checks, no ping, one racer is enough, no song."""
    bot = ctx.bot
    guild = guild_of(ctx)
    now = discord.utils.utcnow()
    if await _house(bot, guild) is None:
        await reply(
            ctx, "♪ No race: Wisp's House is not set, or is not a text channel."
        )
        return
    if await bot.races.live_in(guild.id) is not None:
        await reply(ctx, "♪ No race: another race is on.")
        return
    await bot.races.start_now(guild.id, now, is_test=True)
    await reply(
        ctx,
        "♪ A test race is going up in the House: no ping, one racer is enough, "
        "and no song.",
    )


async def setup(bot: "WispBot") -> None:
    """Load the race loop, its staff commands and its buttons.

    The buttons are registered so they work after a restart.
    """
    await bot.add_cog(RaceLoop(bot))
    bot.add_command(race_now)
    bot.add_command(race_test)
    bot.add_dynamic_items(JoinButton, StartNowButton, RaceButton)
