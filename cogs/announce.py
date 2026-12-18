"""Announcements in Wisp's House and Mealtime, shared by the cogs that speak."""

import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import discord
import pymysql

from cogs.assets import (
    ASSETS_DIR,
    MoodGif,
    asset_image,
    gift_art,
    moment_image,
    mood_image,
)
from cogs.pictures import Picture, art_kwargs, life_image, sick_image
from cogs.speech import (
    VAULT_LABEL,
    ai_reply,
    feed_button,
    games_button,
    house_view,
    poke_button,
    poke_view,
    vault_button,
)
from cogs.studio import (
    StudioError,
    help_ping_role,
    studio_thread,
    with_caretaker_pings,
)
from db.gifts import tv_stages
from db.keepsakes import Keepsake, KeepsakeKind
from db.players import Player
from wisp.gifts import due_episode, named
from wisp.life import (
    Event,
    EventKind,
    Life,
    Meter,
    Phase,
    egg_after,
    is_over,
    mood,
)
from wisp.lines import FIELDS, Moment
from wisp.rules import (
    GIFT_BY_KEY,
    HEALTH_STRETCH,
    LAST_EMBER_GIFTS,
    LEADERBOARD_SIZE,
    LONELY_PICTURES,
    STARTER_COINS,
    WANTED_GIFT,
    WELLBEING_STRETCH,
    Stage,
)
from wisp.story import Entry, entries_from
from wisp.text import channel_or, count, round_half_up
from wisp.voice import goodbye_prompt

if TYPE_CHECKING:
    from app import WispBot

_NO_PING: Final = discord.AllowedMentions.none()
_ENDINGS: Final = frozenset({EventKind.DIED, EventKind.EGG_COLD, EventKind.FAREWELL})
BEGIN_ID: Final = "wisp:begin"
BEGIN_AGAIN: Final = "♪ Do you want to begin again?"
_BABY_STAGE: Final = "baby"
_GIVING: Final = "giving a keepsake"
_POSTING: Final = "posting to WiSP's House"
_EDITING: Final = "editing a post in WiSP's House"
_NEW_STAGE: Final = frozenset(
    {EventKind.HATCHED, EventKind.STAGE_UP, EventKind.GREW_OLD}
)
_DROPS_TITLE: Final = "♪ WiSP's meters dropped"
_DROP_REASONS: Final = {
    Meter.HEALTH: "nobody fed him a track for {span}. Drop a track in {drop}.",
    Meter.WELLBEING: (
        "nobody chatted, played or poked him, or gave him a snack or gift, "
        "for {span}. Talk to him here or use the buttons below."
    ),
}
_GENERAL_NEWS: Final = (
    "@everyone\n# WiSP just {news} today! Go give him a birthday poke!"
)
_PING_EVERYONE: Final = discord.AllowedMentions(everyone=True, users=False, roles=False)
_GENERAL_CONTEXT: Final = "sharing WiSP's new stage in general chat"
# Events whose House post calls the Caretakers (the helper role) to come help.
_CALLS_CARETAKERS: Final = frozenset({EventKind.LONELY})
# Events whose House post carries the buttons that answer it: feeding fills
# his Health, a poke or a game his Wellbeing.
_FEED_EVENTS: Final = frozenset({EventKind.HUNGRY, EventKind.FADING})
_COMPANY_EVENTS: Final = frozenset({EventKind.LONELY})
_TV_WISH_CONTEXT: Final = "asking for WiSP's TV"
_STAGE_KEEPSAKES: Final = {
    Stage.CHILD: KeepsakeKind.FIRST_SPARK,
    Stage.TEEN: KeepsakeKind.TEEN_SPARK,
    Stage.ADULT: KeepsakeKind.ADULT_SPARK,
    Stage.ROCKSTAR: KeepsakeKind.GUITAR_PICK,
}

# ---
# Images
# ---


def _image_for(event: Event) -> Path | None:
    """Return the image for an event, or None for text only.

    Most events show the first of their pictures that exists. Hungry shows
    his stage's annoyed gif, fading its angry gif and lonely its crying gif
    (see `_lonely_image`). Catching his cold shows his stage's sick picture
    and getting better shows him well again, as his stage's picture.
    """
    stages = ASSETS_DIR / "stages"
    events = ASSETS_DIR / "events"
    candidates: list[tuple[Path, str]] = []
    match event.kind:
        case EventKind.LONELY if event.stage is not None:
            return _lonely_image(event.stage)
        case EventKind.HUNGRY if event.stage is not None:
            return mood_image(event.stage, MoodGif.ANNOYED, random.Random())
        case EventKind.FADING if event.stage is not None:
            return mood_image(event.stage, MoodGif.ANGRY, random.Random())
        case EventKind.SICK if event.stage is not None:
            return sick_image(event.stage)
        case EventKind.STAGE_UP | EventKind.GREW_OLD | EventKind.RECOVERED if (
            event.stage is not None
        ):
            candidates = [(stages, event.stage.value)]
        case EventKind.HATCHED:
            candidates = [(stages, _BABY_STAGE), (events, "hatched")]
        case (
            EventKind.HATCH_STARTED
            | EventKind.DIED
            | EventKind.EGG_COLD
            | EventKind.FAREWELL
        ):
            candidates = [(events, event.kind.value)]
    return next(
        (path for folder, name in candidates if (path := asset_image(folder, name))),
        None,
    )


def _lonely_image(stage: Stage) -> Path | None:
    """The stage's crying gif, else its LONELY_PICTURES picture, or None."""
    if (crying := mood_image(stage, MoodGif.CRY, random.Random())) is not None:
        return crying
    name = LONELY_PICTURES.get(stage)
    return None if name is None else moment_image(name)


def ill_be_bach_image() -> Path | None:
    """Myra's "i'll be bach" picture he drops after every ending, or None."""
    return asset_image(ASSETS_DIR / "events", "ill_be_bach")


def keepsake_image(kind: KeepsakeKind) -> Path | None:
    """Return a keepsake's picture when it exists, or None for text only."""
    return asset_image(ASSETS_DIR / "keepsakes", kind.value)


# ---
# Wisp's House
# ---


@dataclass(frozen=True)
class Upload:
    """A picture made in memory, sent under `filename`."""

    data: bytes
    filename: str


def _open_art(image: Path | Upload) -> discord.File:
    """The file to send for a picture on disk or one made in memory."""
    if isinstance(image, Upload):
        return discord.File(BytesIO(image.data), filename=image.filename)
    return discord.File(image)


class _House:
    """Wisp's House channel, resolved once so a missing one is reported once."""

    def __init__(self, bot: "WispBot", guild_id: int) -> None:
        self._bot = bot
        self._guild_id = guild_id
        self._guild: discord.Guild | None = None
        self._channel: discord.abc.Messageable | None = None
        self._opened = False

    async def open(self) -> None:
        """Find the House channel once, or report that it cannot be found."""
        if self._opened:
            return
        self._opened = True
        self._guild = self._bot.get_guild(self._guild_id)
        self._channel = await self._bot.house_channel(self._guild)
        if self._channel is not None:
            return
        await self._bot.report_error(
            self._guild,
            _POSTING,
            LookupError("the House channel is not set or cannot be seen"),
        )

    async def say(
        self,
        text: str,
        image: Path | Upload | None = None,
        view: discord.ui.View | None = None,
        ping: int | None = None,
        ping_role: int | None = None,
    ) -> discord.Message | None:
        """Post a line, with an image or buttons when given, and return the post.

        Nobody is pinged unless `ping` names the one member or `ping_role` the
        one role that may be. A failure is reported and returns None, as does a
        missing House.
        """
        if self._channel is None:
            return None
        extras: dict[str, Any] = {}
        art = None if image is None else _open_art(image)
        if art is not None:
            extras["file"] = art
        if view is not None:
            extras["view"] = view
        mentions = (
            _NO_PING
            if ping is None and ping_role is None
            else discord.AllowedMentions(
                everyone=False,
                roles=False if ping_role is None else [discord.Object(ping_role)],
                users=False if ping is None else [discord.Object(ping)],
                replied_user=False,
            )
        )
        try:
            return await self._channel.send(text, allowed_mentions=mentions, **extras)
        except discord.DiscordException as error:
            await self._bot.report_error(self._guild, _POSTING, error)
            return None
        finally:
            if art is not None:
                art.close()

    async def edit(
        self, message_id: int, text: str, view: discord.ui.View | None
    ) -> None:
        """Replace a House post's words and its buttons, pinging nobody.

        A failure, a missing post included, is reported.
        """
        if self._channel is None:
            return
        try:
            message = await self._channel.fetch_message(message_id)
            await message.edit(content=text, view=view, allowed_mentions=_NO_PING)
        except discord.DiscordException as error:
            await self._bot.report_error(self._guild, _EDITING, error)


# ---
# Mealtime
# ---


async def say_in_mealtime(
    bot: "WispBot", guild: discord.Guild, text: str, context: str
) -> None:
    """Post in the Mealtime thread without pinging anyone.

    A failure is reported as `context`, in Mealtime, or in Wisp's House when
    Mealtime cannot be reached.
    """
    thread: discord.Thread | None = None
    try:
        thread = await studio_thread(bot, guild.id, "mealtime_thread_id")
        await thread.send(text, allowed_mentions=_NO_PING)
    except (discord.DiscordException, StudioError) as error:
        await bot.report_error(guild, context, error, where=thread)


# ---
# Events
# ---


def _fields(
    moment: Moment,
    version: str,
    event: Event | None,
    name: str | None,
    snack: str | None,
) -> dict[str, str]:
    available = {"version": version}
    if event is not None and event.stage is not None:
        available["stage"] = event.stage.value
    if name is not None:
        available["name"] = name
    if snack is not None:
        available["snack"] = snack
    return {field: available[field] for field in FIELDS[moment]}


def _line(
    bot: "WispBot",
    moment: Moment,
    life: Life,
    event: Event | None = None,
    name: str | None = None,
    snack: str | None = None,
) -> str:
    return bot.lines.pick(
        moment, mood(life), **_fields(moment, life.label, event, name, snack)
    )


async def say_in_house(
    bot: "WispBot",
    guild_id: int,
    moment: Moment,
    life: Life,
    *,
    name: str | None = None,
    snack: str | None = None,
    prefix: str = "",
    image: Path | None = None,
    view: discord.ui.View | None = None,
    ping: int | None = None,
    ping_role: int | None = None,
) -> discord.Message | None:
    """Say one line for a moment in Wisp's House, in the mood of `life`.

    `name` and `snack` fill the line's name and snack when the moment has
    them, `prefix` goes in front of the line, `image` attaches a file, `view`
    adds buttons, `ping` is the one member and `ping_role` the one role the
    post may ping. Returns the post, or None when the House is missing or the
    post failed; either is reported.
    """
    return await post_in_house(
        bot,
        guild_id,
        prefix + _line(bot, moment, life, name=name, snack=snack),
        image,
        view,
        ping,
        ping_role,
    )


async def post_in_house(
    bot: "WispBot",
    guild_id: int,
    text: str,
    image: Path | Upload | None = None,
    view: discord.ui.View | None = None,
    ping: int | None = None,
    ping_role: int | None = None,
) -> discord.Message | None:
    """Post text in Wisp's House, with an image or buttons when given.

    Nobody is pinged unless `ping` names the one member or `ping_role` the
    one role that may be. Returns the post, or None when the House is missing
    or the post failed; either is reported.
    """
    house = _House(bot, guild_id)
    await house.open()
    return await house.say(text, image, view, ping, ping_role)


async def edit_in_house(
    bot: "WispBot",
    guild_id: int,
    message_id: int,
    text: str,
    view: discord.ui.View | None = None,
) -> None:
    """Replace the words of a House post, and its buttons with those of `view`.

    Without a view the buttons go. Nobody is pinged. A failure, a missing post
    included, is reported, never raised.
    """
    house = _House(bot, guild_id)
    await house.open()
    await house.edit(message_id, text, view)


async def remember(
    bot: "WispBot", guild_id: int, life_id: int | None, entries: Sequence[Entry]
) -> None:
    """Save moments of his life to his story; a failure is reported, not raised."""
    if life_id is None or not entries:
        return
    try:
        await bot.story.add(guild_id, life_id, entries)
    except (pymysql.err.Error, OSError) as error:
        await bot.report_error(
            bot.get_guild(guild_id), "saving a moment of WiSP's life", error
        )


async def post_events(bot: "WispBot", guild_id: int, events: list[Event]) -> None:
    """Announce life events in Wisp's House and save them to his story.

    Each event is spoken in Wisp's voice with the image for it when one exists.
    Getting lonely starts with the helper role and pings it, with the
    Caretaker pings switch under it, when `help_ping_role` gives one; no
    other event pings anyone. Each new stage is also shared in the server's
    general chat when staff set one, but never during a staff test life. A
    death, a cold egg or a farewell gives any Last Embers and then asks
    staff whether to begin again; no egg is laid until they press the
    button. An ending is skipped when the current life is not over, which
    means it is stale. Hatching, each stage up and growing old give a
    keepsake to the member who was there. A new stage with an episode due
    ends with him asking for TV Shows, once even when he grew twice. A
    missing House channel is reported once; the embers are still given.
    """
    if not events:
        return
    life = await bot.lives.current(guild_id)
    if life is None:
        return
    await remember(bot, guild_id, life.id, entries_from(events, discord.utils.utcnow()))
    house = _House(bot, guild_id)
    await house.open()
    drops = [event for event in events if event.kind is EventKind.METER_DROP]
    for event in events:
        if event.kind is EventKind.METER_DROP:
            continue
        if event.kind in _ENDINGS and not is_over(life):
            continue
        moment = Moment(event.kind.value)
        role_id = (
            await help_ping_role(bot, guild_id, life)
            if event.kind in _CALLS_CARETAKERS
            else None
        )
        text = _line(bot, moment, life, event)
        buttons = _answer_view(event.kind)
        if role_id is not None:
            text = f"<@&{role_id}> {text}"
            buttons = with_caretaker_pings(buttons)
        await house.say(text, _image_for(event), buttons, ping_role=role_id)
        if event.kind in _NEW_STAGE and guild_id not in bot.test_runs:
            await _tell_general(bot, guild_id, event)
        if (kind := _milestone(event)) is not None:
            await _give_milestone(bot, guild_id, house, life, kind)
        if event.kind in _ENDINGS:
            await _ask_to_begin_again(bot, guild_id, house, discord.utils.utcnow())
    if not is_over(life) and any(event.kind in _NEW_STAGE for event in events):
        await _ask_for_tv(bot, guild_id, house, life)
    if drops and not is_over(life):
        settings = await bot.settings.get(guild_id)
        await house.say(
            meter_drops_text(drops, settings.tracks_channel_id),
            view=_drops_view(drops),
        )


def _answer_view(kind: EventKind) -> discord.ui.View | None:
    """The buttons that answer an event's House post, or None when it has none.

    Members should never have to hunt for them: a hungry or fading Wisp gets
    Feed WiSP, a lonely one Poke Wisp and Games.
    """
    if kind in _FEED_EVENTS:
        return house_view(feed_button())
    if kind in _COMPANY_EVENTS:
        return house_view(poke_button(), games_button())
    return None


def _drops_view(drops: list[Event]) -> discord.ui.View:
    """The buttons that fill the meters that dropped: Feed WiSP for Health,
    Poke Wisp and Games for Wellbeing."""
    dropped = {drop.meter for drop in drops}
    buttons = []
    if Meter.HEALTH in dropped:
        buttons.append(feed_button())
    if Meter.WELLBEING in dropped:
        buttons += [poke_button(), games_button()]
    return house_view(*buttons)


# ---
# Wisp's TV
# ---


async def _ask_for_tv(bot: "WispBot", guild_id: int, house: _House, life: Life) -> None:
    """Ask the House for TV Shows at his new stage while an episode is due.

    Before his first this life he asks for the TV; after it, he begs for his
    show's next episode like a fan. His line comes with what to do and the TV
    he would get at this stage, when its picture exists. Nothing is asked
    when no episode is due. A database failure is reported in Wisp's House
    and asks for nothing.
    """
    if life.id is None:
        return
    try:
        kept = await bot.gifts.kept(guild_id, life.id)
    except (pymysql.err.Error, OSError) as error:
        await bot.report_error(bot.get_guild(guild_id), _TV_WISH_CONTEXT, error)
        return
    watched = tv_stages(kept)
    episode = due_episode(life.stage, watched)
    if episode is None:
        return
    tv = GIFT_BY_KEY[WANTED_GIFT]
    if watched:
        wish = bot.lines.pick(Moment.EPISODE_WISH, mood(life))
        how = (
            f"♪ WiSP wants episode {episode.number} of {episode.show.name}. "
            f"Give him {named(tv)} with the {VAULT_LABEL} button to play it."
        )
    else:
        wish = bot.lines.pick(Moment.TV_WISH, mood(life))
        how = (
            f"♪ WiSP wants {named(tv)}. Give them to him with the {VAULT_LABEL} "
            "button and he keeps them for sure."
        )
    text = f"{wish}\n{how}"
    await house.say(
        text, gift_art(tv, life.stage), house_view(vault_button(VAULT_LABEL))
    )


# ---
# Meter drops
# ---


def _span(length: timedelta) -> str:
    """A stretch in words: "6 hours", "1 hour", "45 minutes", "1 hour 30 minutes"."""
    hours, minutes = divmod(int(length.total_seconds()) // 60, 60)
    parts = [count(hours, "hour")] if hours else []
    if minutes or not hours:
        parts.append(count(minutes, "minute"))
    return " ".join(parts)


def meter_drops_text(
    drops: list[Event],
    tracks_channel_id: int | None,
) -> str:
    """One House post naming every meter that dropped in a tick, and why.

    The track drop is a channel link when staff set it and plain words when
    not; the buttons are under the post (`_drops_view`). The numbers are whole,
    rounded as the card's bars round them, and the loss is the difference of
    the shown numbers.
    """
    where = {"drop": channel_or("the track drop", tracks_channel_id)}
    lengths = {Meter.HEALTH: HEALTH_STRETCH, Meter.WELLBEING: WELLBEING_STRETCH}
    lines = [_DROPS_TITLE]
    for drop in drops:
        if drop.meter is None:
            continue
        span = _span(lengths[drop.meter])
        reason = _DROP_REASONS[drop.meter].format(span=span, **where)
        shown = round_half_up(drop.value)
        lost = round_half_up(drop.value + drop.lost) - shown
        lines.append(
            f"・{drop.meter.value.capitalize()} -{lost} (now {shown}): {reason}"
        )
    return "\n".join(lines)


# ---
# General chat
# ---


def general_news(event: Event) -> str:
    """Myra's line for general chat when Wisp hatches or reaches a new stage."""
    if event.kind is EventKind.HATCHED or event.stage is None:
        return _GENERAL_NEWS.format(news="hatched")
    stage = event.stage.label.lower()
    article = "an" if stage[0] in "aeiou" else "a"
    return _GENERAL_NEWS.format(news=f"became {article} {stage}")


async def _tell_general(bot: "WispBot", guild_id: int, event: Event) -> None:
    """Share a new stage in general chat, with its picture, pinging @everyone.

    Nothing is posted when staff set no general chat. One that cannot be
    seen, or a failed post, is reported in Wisp's House.
    """
    channel_id = (await bot.settings.get(guild_id)).general_channel_id
    if channel_id is None:
        return
    guild = bot.get_guild(guild_id)
    channel = None if guild is None else guild.get_channel_or_thread(channel_id)
    if not isinstance(channel, discord.abc.Messageable):
        error = LookupError(f"general chat {channel_id} cannot be seen")
        await bot.report_error(guild, _GENERAL_CONTEXT, error)
        return
    image = _image_for(event)
    art = None if image is None else discord.File(image)
    try:
        await channel.send(
            general_news(event),
            allowed_mentions=_PING_EVERYONE,
            **art_kwargs("file", art),
        )
    except discord.DiscordException as error:
        await bot.report_error(guild, _GENERAL_CONTEXT, error)
    finally:
        if art is not None:
            art.close()


# ---
# Milestone keepsakes
# ---


def _milestone(event: Event) -> KeepsakeKind | None:
    """The keepsake a big moment gives, or None for any other event."""
    match event.kind:
        case EventKind.HATCH_STARTED:
            return KeepsakeKind.EGGSHELL
        case EventKind.GREW_OLD:
            return KeepsakeKind.TIME_PIECE
        case EventKind.STAGE_UP if event.stage is not None:
            return _STAGE_KEEPSAKES.get(event.stage)
    return None


async def _give_milestone(
    bot: "WispBot", guild_id: int, house: _House, life: Life, kind: KeepsakeKind
) -> None:
    """Give a big moment's keepsake to the member who was there, and say so.

    The Eggshell goes to the member whose feed filled the egg; every other one
    to the member who last interacted with this life. Nobody gets it when
    there is no such member, when they are banned or when they already have it.
    A database or network failure is reported in Wisp's House and never stops
    the events after it.
    """
    if life.id is None:
        return
    try:
        user_id = (
            life.hatched_by
            if kind is KeepsakeKind.EGGSHELL
            else await bot.activity_log.latest_interactor(guild_id, life.id)
        )
        if user_id is None:
            return
        now = discord.utils.utcnow()
        player = await bot.players.get(guild_id, user_id)
        if player.is_banned(now):
            return
        keepsake = Keepsake(kind, life.version, now)
        if not await bot.keepsakes.give(guild_id, user_id, kind, life.version, now):
            return
        name = display_name(bot.get_guild(guild_id), player)
    except (pymysql.err.Error, OSError) as error:
        await bot.report_error(bot.get_guild(guild_id), _GIVING, error)
        return
    won = _line(bot, Moment.KEEPSAKE_WON, life, name=name)
    await house.say(f"♪ {name} gets {keepsake.title}\n{won}", keepsake_image(kind))


# ---
# The next life
# ---


@dataclass(frozen=True)
class _Embers:
    """A full life's Last Ember and the members it was newly given to."""

    life: Life
    ember: Keepsake
    receivers: tuple[Player, ...]


def begin_button(*, disabled: bool = False) -> "discord.ui.Button[discord.ui.View]":
    """The Begin again button. Presses reach `BeginButton` by its custom id."""
    return discord.ui.Button(
        label="Begin again",
        style=discord.ButtonStyle.primary,
        custom_id=BEGIN_ID,
        disabled=disabled,
    )


def begin_view(*, disabled: bool = False) -> discord.ui.View:
    """A view with just the Begin again button, disabled once it has been used."""
    view = discord.ui.View(timeout=None)
    view.add_item(begin_button(disabled=disabled))
    return view


async def lay_first_egg(bot: "WispBot", guild_id: int, now: datetime) -> Life | None:
    """Lay the first real egg of a server at its launch time, if that has come.

    Nothing is laid until staff set a launch time with `!wisp launch` and it
    has passed, so Wisp can be set up quietly ahead of a launch; staff can
    also lay it any time with `!wisp begin`. Once a real life exists, the one
    after it waits for Begin again, so nothing happens here then. Returns the
    egg, or None when none was laid. Takes `bot.guild_lock`, so it must be
    called outside it.
    """
    if guild_id in bot.test_runs:
        return None
    settings = await bot.settings.get(guild_id)
    if settings.launch_at is None or now < settings.launch_at:
        return None
    async with bot.guild_lock(guild_id):
        if await bot.lives.has_real(guild_id):
            return None
        egg = await _lay_first(bot, guild_id, now)
    await _announce_egg(bot, _House(bot, guild_id), egg)
    return egg


async def _lay_first(bot: "WispBot", guild_id: int, now: datetime) -> Life:
    """Lay a server's first real egg, v1, as a fresh start; call under the lock.

    Staff test lives played before it are forgotten, and so is every wisp
    coin, bond and Rhyme Duel score earned before it (`LifeRepo.clear_tests`,
    `PlayerRepo.start_over`), so testing ahead of a launch never shows. The
    egg takes the name staff gave the first life, such as "Beta".
    """
    settings = await bot.settings.get(guild_id)
    await bot.lives.clear_tests(guild_id)
    await bot.players.start_over(guild_id)
    egg = egg_after(None, await bot.lives.next_version(guild_id), now)
    egg.name = settings.first_life_name
    egg = await bot.lives.insert(guild_id, egg)
    await start_new_game(bot, guild_id)
    return egg


async def begin_again(bot: "WispBot", guild_id: int, now: datetime) -> Life | None:
    """Lay the next egg after an ended life, when staff press Begin again.

    After a full life it is a coal egg, already halfway hatched; after any
    other ending it is a fresh egg. Last Embers the ended life never gave,
    because its ending was not announced, are given and announced first.
    Returns the new egg, or None when a life that is not over is already here
    (someone pressed first, or the button is stale): then nothing is laid or
    posted. Takes `bot.guild_lock`, so two presses at once lay one egg; it
    must be called outside it.

    Each new egg is a new game: every wallet goes back to the starter coins
    and every Snack Pack is emptied, while keepsakes, pictures, bond and the
    Hall of Fame stay. A staff test life starts no new game. On a server that
    has never had a real life, outside a test run, it lays the first real
    egg instead (`_lay_first`).
    """
    async with bot.guild_lock(guild_id):
        ended = await bot.lives.current(guild_id)
        if ended is not None and not is_over(ended):
            return None
        if guild_id not in bot.test_runs and not await bot.lives.has_real(guild_id):
            egg = await _lay_first(bot, guild_id, now)
            await _announce_egg(bot, _House(bot, guild_id), egg)
            return egg
        embers = await _give_last_embers(bot, guild_id, ended, now)
        egg = await _lay_after(bot, guild_id, ended, now)
        if guild_id not in bot.test_runs:
            await start_new_game(bot, guild_id)
    house = _House(bot, guild_id)
    await _announce_embers(bot, guild_id, house, embers)
    await _announce_egg(bot, house, egg)
    return egg


async def start_new_game(bot: "WispBot", guild_id: int) -> None:
    """Reset what a new game starts again: wallets and Snack Packs."""
    await bot.players.start_fresh(guild_id, STARTER_COINS)
    await bot.activity_log.empty_snack_packs(guild_id)


async def _ask_to_begin_again(
    bot: "WispBot", guild_id: int, house: _House, now: datetime
) -> None:
    """Give an ended life's Last Embers, then ask staff whether to begin again.

    Nothing happens while the current life goes on. After the embers the
    House is told who won the game (`_winner`). The goodbyes are written
    after the lock is released, since AI calls take seconds. Right before the
    question he drops his "i'll be bach" picture on its own, when it exists.
    """
    async with bot.guild_lock(guild_id):
        ended = await bot.lives.current(guild_id)
        if ended is None or not is_over(ended):
            return
        embers = await _give_last_embers(bot, guild_id, ended, now)
        winner = await _winner(bot, guild_id, ended, now)
    await _announce_embers(bot, guild_id, house, embers)
    if winner is not None:
        await house.say(winner_text(ended, *winner))
    if (bach := ill_be_bach_image()) is not None:
        await house.say("", bach)
    await house.say(BEGIN_AGAIN, view=begin_view())


async def _winner(
    bot: "WispBot", guild_id: int, ended: Life, now: datetime
) -> tuple[int, int] | None:
    """Who won an ended life's game: the top of its Leaderboard and their coins.

    The winner is the member who earned the most wisp coins in that life and
    is not banned. None after a staff test life, or when nobody earned any.
    """
    if ended.id is None or ended.is_test:
        return None
    top = await bot.players.top_earners(guild_id, ended.id, LEADERBOARD_SIZE)
    for user_id, earned in top:
        if not (await bot.players.get(guild_id, user_id)).is_banned(now):
            return user_id, earned
    return None


def winner_text(life: Life, user_id: int, earned: int) -> str:
    """The House line that names the winner of `life`'s game."""
    return (
        f"♪ <@{user_id}> wins WiSP v{life.label} ・ "
        f"top of the Leaderboard with {earned} WC"
    )


async def _lay_after(
    bot: "WispBot", guild_id: int, ended: Life | None, now: datetime
) -> Life:
    """Store the egg that follows `ended` as the next version; call under the lock."""
    version = await bot.lives.next_version(guild_id)
    return await bot.lives.insert(guild_id, egg_after(ended, version, now))


async def _announce_embers(
    bot: "WispBot", guild_id: int, house: _House, embers: _Embers | None
) -> None:
    """Tell the House who got the Last Ember, each with a goodbye from his AI voice.

    A failure while announcing one member's ember is reported in Wisp's House
    and the rest still come.
    """
    if embers is None or not embers.receivers:
        return
    await house.open()
    guild = bot.get_guild(guild_id)
    for player in embers.receivers:
        name = display_name(guild, player)
        try:
            notes = await bot.notes.recent(guild_id, player.user_id)
        except (pymysql.err.Error, OSError) as error:
            await bot.report_error(guild, _GIVING, error)
            continue
        heading = f"♪ {name} gets {embers.ember.title}"
        goodbye = await _goodbye(bot, guild, embers.life, name, notes)
        await house.say(
            f"{heading}\n{goodbye}", keepsake_image(KeepsakeKind.LAST_EMBER)
        )


async def _announce_egg(bot: "WispBot", house: _House, egg: Life) -> None:
    """Post a new egg in the House with its picture and the Poke Wisp button."""
    await house.open()
    moment = Moment.COAL_EGG if egg.from_coal else Moment.NEW_EGG
    await house.say(_line(bot, moment, egg), life_image(egg), poke_view())


async def _give_last_embers(
    bot: "WispBot", guild_id: int, ended: Life | None, now: datetime
) -> _Embers | None:
    """Give a full life's Last Ember to its top sharers who are not banned."""
    if ended is None or ended.phase is not Phase.PASSED or ended.id is None:
        return None
    ember = Keepsake(KeepsakeKind.LAST_EMBER, ended.version, now)
    receivers: list[Player] = []
    top = await bot.activity_log.top_this_life(guild_id, ended.id, LAST_EMBER_GIFTS)
    for user_id, _points in top:
        player = await bot.players.get(guild_id, user_id)
        if player.is_banned(now):
            continue
        if await bot.keepsakes.give(
            guild_id, user_id, ember.kind, ember.version, ember.given_at
        ):
            receivers.append(player)
    return _Embers(ended, ember, tuple(receivers))


def display_name(guild: discord.Guild | None, player: Player) -> str:
    """The name Wisp calls a member, else their server name, else a mention."""
    if player.name is not None:
        return player.name
    member = guild.get_member(player.user_id) if guild is not None else None
    return member.display_name if member is not None else f"<@{player.user_id}>"


async def _goodbye(
    bot: "WispBot",
    guild: discord.Guild | None,
    life: Life,
    name: str,
    notes: list[str],
) -> str:
    """Wisp's goodbye to one member he gives his Last Ember to.

    It is in his AI voice, with what he remembers about them, or his canned
    line when the AI has no answer.
    """
    reply = await ai_reply(bot, guild, goodbye_prompt(life.version, name, notes))
    if reply is None:
        return _line(bot, Moment.LAST_EMBER, life, name=name)
    return reply.text


# ---
# Pinned messages
# ---


async def show_in_thread(
    bot: "WispBot",
    guild_id: int,
    thread_attr: str,
    message_attr: str,
    content: str,
    label: str,
    view: discord.ui.View | None = None,
    image: Path | None = None,
    *,
    clear_image: bool = False,
) -> None:
    """Keep one pinned message in a Studio thread showing `content`.

    Args:
        bot: The running bot.
        guild_id: The guild whose Studio to use.
        thread_attr: The Settings field of the thread, such as "status_thread_id".
        message_attr: The Settings field of the message, such as
            "status_message_id".
        content: The message text.
        label: What the message is, for error reports ("status card").
        view: Buttons to show on the message, or None to leave it as it is.
        image: The picture the message shows, or None to leave its picture as
            it is.
        clear_image: With no `image`, take the message's picture off instead
            of leaving it.

    The stored message is edited. If it is gone, a new one is posted, pinned and
    stored. The picture is uploaded only when it is not the one this process
    last attached to that message, so an unchanged picture is not sent every
    tick; after a restart it is attached once more. When Discord refuses the
    picture, the message is updated without it and the refusal is posted on
    its own, once per streak.

    A failure is posted in the thread, or in Wisp's House when the thread
    cannot be reached, once per streak of failures. It is never raised,
    so one broken display cannot stop the rest of a tick.
    """
    key = (guild_id, message_attr)
    thread: discord.Thread | None = None
    try:
        thread = await studio_thread(bot, guild_id, thread_attr)
        await _show(
            bot,
            guild_id,
            thread,
            message_attr,
            content,
            label,
            view,
            image,
            clear_image and image is None,
        )
    except (discord.DiscordException, StudioError) as error:
        if key not in bot.failing_displays:
            bot.failing_displays.add(key)
            await bot.report_error(
                bot.get_guild(guild_id), f"updating the {label}", error, where=thread
            )
    else:
        bot.failing_displays.discard(key)


async def _show(
    bot: "WispBot",
    guild_id: int,
    thread: discord.Thread,
    message_attr: str,
    content: str,
    label: str,
    view: discord.ui.View | None,
    image: Path | None,
    clear_image: bool,
) -> None:
    key = (guild_id, message_attr)
    picture = Picture(bot, guild_id, thread, message_attr, label)
    extras: dict[str, Any] = {} if view is None else {"view": view}
    cleared: dict[str, Any] = {"attachments": []} if clear_image else {}
    message_id: int | None = getattr(await bot.settings.get(guild_id), message_attr)
    if message_id is not None:
        message = thread.get_partial_message(message_id)
        shown = image is not None and bot.shown_images.get(key) == (
            message_id,
            image.name,
        )
        try:
            _, attached = await picture.attach(
                None if shown else image,
                lambda art: message.edit(
                    content=content,
                    allowed_mentions=_NO_PING,
                    **extras,
                    **cleared,
                    **art_kwargs("attachments", art),
                ),
            )
        except discord.NotFound:
            pass
        else:
            if attached is not None:
                bot.shown_images[key] = (message_id, attached)
            elif clear_image:
                bot.shown_images.pop(key, None)
            return
    posted, attached = await picture.attach(
        image,
        lambda art: thread.send(
            content,
            allowed_mentions=_NO_PING,
            **extras,
            **art_kwargs("file", art),
        ),
    )
    if attached is not None:
        bot.shown_images[key] = (posted.id, attached)
    await bot.settings.update(guild_id, **{message_attr: posted.id})
    try:
        await posted.pin()
    except discord.HTTPException as error:
        await bot.report_error(
            bot.get_guild(guild_id), f"pinning the {label}", error, where=thread
        )
