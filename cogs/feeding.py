"""Feeding: tracks shared in the track drop or Wisp's House feed him.

Each fed track is forwarded to Mealtime. Staff set how many meal points each
kind of track is worth with !wisp food. A track that feeds him gets his
reaction on the post and gives its member the helper role; one that does not
is passed over without a word.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Final

import aiohttp
import discord
from discord.ext import commands

from cogs.announce import post_events, say_in_mealtime
from cogs.channels import in_channel
from cogs.help_pings import give_caretaker, holds_role
from cogs.players import Blocker, feeder_blocker, maybe_meet
from cogs.slots import SlotsButton
from cogs.staff import StaffContext, guild_of, is_command, reply, usage_line
from cogs.studio import helper_role, with_caretaker_pings
from db.activity import InteractionKind
from db.settings import Settings, meal_points
from wisp.bond import daily_meal_cap, meal_grant
from wisp.chores import schedule_mess
from wisp.life import Event, Life, Mood, feed, is_over, mood, track_health
from wisp.links import ShareLink, Track, TrackKind, find_track
from wisp.rules import (
    ACTIVE_FEEDER_WINDOW,
    BOND_PER_VIIBR_TRACK,
    CARETAKER_OFFER_EVERY,
    FED_REACTION,
    MEAL_POINTS_MAX,
    SLOT_SPINS_PER_DAY,
)
from wisp.text import count, with_emoji
from wisp.voice import MINI_COIN_EMOJI

if TYPE_CHECKING:
    from app import WispBot

_NO_PING: Final = discord.AllowedMentions.none()
CARETAKER_OFFER: Final = (
    "♪ That song didn't feed WiSP, because you're not a Caretaker yet.\n"
    "・Press the button to get the role, and he'll eat it."
)
_TRACK_LABELS: Final = {
    TrackKind.VIIBR: "viibrmusic.com track",
    TrackKind.SUNO: "Suno track",
}
_MOOD_EMOJIS: Final = {
    Mood.HAPPY: "wisp_happy",
    Mood.HANGRY: "wisp_hangry",
    Mood.LONELY: "wisp_sad",
}


class NotFed(Exception):
    """A track did not feed Wisp."""


@dataclass(frozen=True)
class Meal:
    """What one fed track did: Wisp's events and mood, and what it earned.

    `spin` is whether it was one of the member's first SLOT_SPINS_PER_DAY
    tracks of the day, which each earn a slot spin.
    """

    events: list[Event]
    feeling: Mood
    coins: int
    bond: int
    spin: bool


def _feeds_here(channel: object, settings: Settings) -> bool:
    """Whether a track posted in `channel` can feed Wisp.

    The track drop counts with its threads and posts. Wisp's House counts as
    the channel alone: its threads hold members' rooms and the races.
    """
    if in_channel(channel, settings.tracks_channel_id):
        return True
    house_id = settings.house_channel_id
    return house_id is not None and getattr(channel, "id", None) == house_id


def track_bond(track: Track) -> int:
    """The bond a fed track earns: BOND_PER_VIIBR_TRACK for viibrmusic.com."""
    return BOND_PER_VIIBR_TRACK if track.kind is TrackKind.VIIBR else 0


async def track_blocker(
    bot: "WispBot",
    guild: discord.Guild,
    member: discord.Member,
    settings: Settings,
    now: datetime,
) -> Blocker | None:
    """The first reason the member's tracks may not feed Wisp, or None.

    It is `feeder_blocker`, except that a member who holds the helper role
    need not have opened /wisp board.
    """
    blocker = await feeder_blocker(bot, guild.id, member, now)
    if blocker is not Blocker.NOT_OPENED:
        return blocker
    role = helper_role(guild, settings)
    return None if role is not None and holds_role(member, role) else blocker


# ---
# Listener
# ---


class Feeding(commands.Cog):
    """Turns tracks posted by qualifying members into meals for Wisp.

    `rng` picks when the mess a fed track makes is due.
    """

    def __init__(self, bot: "WispBot") -> None:
        self.bot = bot
        self.rng = random.Random()

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        """Feed Wisp from a track in the track drop or his House, if it qualifies.

        Only the first valid track link in a message counts and each track counts once
        ever. A fed track gets Wisp's reaction; one that does not feed him gets
        nothing, since those notes would bury his House, apart from the Caretaker
        button for a member who only lacks that role (see `_offer_caretaker`), the one
        thing Wisp posts in the track drop. Staff commands and chat without a track
        feed nothing. A viibrmusic.com share link counts as the song it names, which
        the site is asked for once the member qualifies, outside the guild lock.
        """
        guild = message.guild
        author = message.author
        if guild is None or author.bot or not isinstance(author, discord.Member):
            return
        if is_command(message.content):
            return
        found = find_track(message.content)
        if found is None:
            return
        settings = await self.bot.settings.get(guild.id)
        if not _feeds_here(message.channel, settings):
            return
        now = discord.utils.utcnow()
        blocker = await track_blocker(self.bot, guild, author, settings, now)
        if blocker is Blocker.NOT_OPENED:
            await self._offer_caretaker(guild, message, settings, now)
        if blocker is not None:
            return
        await self._serve(guild, message, author, found, settings, now)

    @commands.Cog.listener()
    async def on_caretaker_button(self, interaction: discord.Interaction) -> None:
        """Feed Wisp the track a Caretaker button answered, once its member pressed it.

        `CaretakerPingsButton` sends this after giving its presser the helper
        role, which only a member with a feeding role gets. A button that
        answers no track of the presser's feeds nothing.
        """
        guild = interaction.guild
        author = interaction.user
        answer = interaction.message
        if (
            guild is None
            or answer is None
            or answer.reference is None
            or answer.reference.message_id is None
            or not isinstance(author, discord.Member)
        ):
            return
        try:
            message = await answer.channel.fetch_message(answer.reference.message_id)
        except discord.NotFound:
            return
        except discord.HTTPException as error:
            await self.bot.report_error(guild, "finding the track to feed", error)
            return
        found = find_track(message.content)
        if message.author.id != author.id or found is None:
            return
        settings = await self.bot.settings.get(guild.id)
        if not _feeds_here(answer.channel, settings):
            return
        now = discord.utils.utcnow()
        await self._serve(guild, message, author, found, settings, now)

    async def _serve(
        self,
        guild: discord.Guild,
        message: discord.Message,
        author: discord.Member,
        found: Track | ShareLink,
        settings: Settings,
        now: datetime,
    ) -> None:
        """Feed Wisp the track `found` in `message`, from a member who may feed him."""
        track = (
            await self._resolve(guild, found) if isinstance(found, ShareLink) else found
        )
        if track is None:
            return
        points = meal_points(settings)[track.kind]
        try:
            meal = await self._feed(guild.id, author.id, track, points, message.id, now)
        except NotFed:
            return
        await self._react(guild, message)
        await give_caretaker(self.bot, guild, author)
        await self._forward(guild, author, track, meal)
        await post_events(self.bot, guild.id, meal.events)
        await maybe_meet(
            self.bot, guild.id, author.id, display_name=author.display_name
        )

    async def _offer_caretaker(
        self,
        guild: discord.Guild,
        message: discord.Message,
        settings: Settings,
        now: datetime,
    ) -> None:
        """Answer a track that did not feed Wisp with the Caretaker button.

        A member gets it at most once every CARETAKER_OFFER_EVERY and is not
        pinged. Nothing is posted with no helper role set or no living Wisp. A
        failed post goes to Wisp's House.
        """
        if helper_role(guild, settings) is None:
            return
        life = await self.bot.lives.current(guild.id)
        if life is None or is_over(life):
            return
        if not await self.bot.players.claim_caretaker_offer(
            guild.id, message.author.id, now, CARETAKER_OFFER_EVERY
        ):
            return
        try:
            await message.reply(
                CARETAKER_OFFER, view=with_caretaker_pings(), allowed_mentions=_NO_PING
            )
        except discord.HTTPException as error:
            await self.bot.report_error(guild, "offering the Caretaker button", error)

    async def _resolve(self, guild: discord.Guild, link: ShareLink) -> Track | None:
        """The song a share link names, or None when it names none.

        When viibrmusic.com cannot be reached the link is not fed, and the error
        goes to Wisp's House, since he posts no errors in the track drop.
        """
        try:
            return await self.bot.share_links.resolve(link)
        except (aiohttp.ClientError, TimeoutError) as error:
            await self.bot.report_error(
                guild, "checking a viibrmusic.com share link", error
            )
            return None

    async def _react(self, guild: discord.Guild, message: discord.Message) -> None:
        """React to a fed track post with Wisp's emoji, when it is uploaded.

        A failed reaction goes to Wisp's House and never undoes the feed.
        """
        emoji = self.bot.app_emoji(FED_REACTION)
        if emoji is None:
            return
        try:
            await message.add_reaction(emoji)
        except discord.HTTPException as error:
            await self.bot.report_error(guild, "reacting to a fed track", error)

    async def _feed(
        self,
        guild_id: int,
        user_id: int,
        track: Track,
        points: int,
        message_id: int,
        now: datetime,
    ) -> Meal:
        """Record a feed worth `points` and apply it.

        As much of it as fits under the member's daily track limit is
        credited, through `credit_feed`.

        Raises:
            NotFed: The member is banned, no Wisp is living, the track is worth
                nothing, the daily limit is reached or he already ate it.
        """
        bot = self.bot
        async with bot.guild_lock(guild_id):
            if (await bot.players.get(guild_id, user_id)).is_banned(now):
                raise NotFed
            life = await bot.lives.current(guild_id)
            if life is None or is_over(life):
                raise NotFed
            eaten = await bot.activity_log.track_points_today(guild_id, user_id, now)
            grant = meal_grant(eaten, points, daily_meal_cap(life))
            if grant == 0:
                raise NotFed
            events = await credit_feed(
                bot, guild_id, life, user_id, track, grant, message_id, now, self.rng
            )
            fed = await bot.activity_log.tracks_fed_today(guild_id, user_id, now)
            return Meal(
                events,
                mood(life),
                grant,
                track_bond(track),
                fed <= SLOT_SPINS_PER_DAY,
            )

    async def _forward(
        self,
        guild: discord.Guild,
        author: discord.Member,
        track: Track,
        meal: Meal,
    ) -> None:
        """Post the track and what it earned the member in Mealtime, with a Spin
        button when it earned a slot spin.

        A failure is posted in Mealtime, or in Wisp's House when Mealtime cannot
        be reached.
        """
        earned = [with_emoji(self.bot.emoji(MINI_COIN_EMOJI), f"{meal.coins} WC")]
        if meal.bond:
            earned.append(f"{meal.bond} bond")
        if meal.spin:
            earned.append("1 slot spin")
        receipt = with_emoji(
            self.bot.emoji(_MOOD_EMOJIS[meal.feeling]),
            f"This fed WiSP. Here's what it earned you: {' ・ '.join(earned)}",
        )
        text = f"♪ {author.mention} fed WiSP ・ {track.url}\n{receipt}"
        view = None
        if meal.spin:
            view = discord.ui.View(timeout=None)
            view.add_item(SlotsButton("Spin"))
        await say_in_mealtime(
            self.bot, guild, text, "forwarding a track to Mealtime", view=view
        )


# ---
# Crediting a feed
# ---


async def credit_feed(
    bot: "WispBot",
    guild_id: int,
    life: Life,
    user_id: int,
    track: Track,
    grant: int,
    message_id: int,
    now: datetime,
    rng: random.Random,
) -> list[Event]:
    """Credit a member with feeding `life` `track`, worth `grant` meal points.

    The feed is recorded, the member earns its points (and bond, for a
    viibrmusic.com track), Wisp eats and a mess is made due when one may
    come; `rng` picks when. His Health gain follows how many members fed him
    a track in the last ACTIVE_FEEDER_WINDOW, this one included
    (`track_health`). Returns what happened to him. Call this under the
    guild lock; `life` is saved.

    Raises:
        NotFed: The life is not stored, or it already ate that track.
    """
    if life.id is None:
        raise NotFed
    if not await bot.activity_log.record_feed(
        guild_id, life.id, user_id, track, grant, message_id, now
    ):
        raise NotFed
    bond = track_bond(track)
    await bot.activity_log.record_interaction(
        guild_id, life.id, user_id, InteractionKind.FEED, bond, grant, now
    )
    await bot.players.add_points(guild_id, user_id, grant)
    if bond:
        await bot.players.add_bond(guild_id, user_id, bond)
    feeders = await bot.activity_log.track_feeders_since(
        guild_id, now - ACTIVE_FEEDER_WINDOW
    )
    events = feed(life, grant, user_id, now, health=track_health(grant, feeders))
    schedule_mess(life, rng)
    await bot.lives.save(guild_id, life)
    await bot.beta.mark_active(guild_id, user_id, now)
    return events


# ---
# Feeding roles and food values
# ---


@commands.group(
    name="roles",
    invoke_without_command=True,
    case_insensitive=True,
    usage="add @role [@role...] | remove @role [@role...] | list",
)
async def roles(ctx: StaffContext) -> None:
    """Explain the feeding role commands when no known one was typed."""
    await reply(ctx, usage_line(roles))


def _named(roles: Sequence[discord.Role]) -> str:
    """The roles as mentions, joined as "A", "A and B" or "A, B and C"."""
    mentions = [role.mention for role in roles]
    if len(mentions) == 1:
        return mentions[0]
    return f"{', '.join(mentions[:-1])} and {mentions[-1]}"


def _distinct(roles: Sequence[discord.Role]) -> list[discord.Role]:
    """The roles in the order typed, each once."""
    return list({role.id: role for role in roles}.values())


@roles.command(name="add", usage="@role [@role...]", ignore_extra=False)
async def roles_add(ctx: StaffContext, given: commands.Greedy[discord.Role]) -> None:
    """Add one or more qualifying roles."""
    chosen = _distinct(given)
    if not chosen:
        await reply(ctx, usage_line(roles_add))
        return
    guild_id = guild_of(ctx).id
    for role in chosen:
        await ctx.bot.settings.add_role(guild_id, role.id)
    await reply(ctx, f"♪ {_named(chosen)} can now feed WiSP.")


@roles.command(name="remove", usage="@role [@role...]", ignore_extra=False)
async def roles_remove(ctx: StaffContext, given: commands.Greedy[discord.Role]) -> None:
    """Remove one or more qualifying roles."""
    chosen = _distinct(given)
    if not chosen:
        await reply(ctx, usage_line(roles_remove))
        return
    guild_id = guild_of(ctx).id
    for role in chosen:
        await ctx.bot.settings.remove_role(guild_id, role.id)
    verb = "feeds" if len(chosen) == 1 else "feed"
    await reply(ctx, f"♪ {_named(chosen)} no longer {verb} WiSP.")


@roles.command(name="list")
async def roles_list(ctx: StaffContext) -> None:
    """List the qualifying roles."""
    role_ids = await ctx.bot.settings.roles(guild_of(ctx).id)
    if role_ids:
        mentions = (f"・<@&{role_id}>" for role_id in sorted(role_ids))
        text = "\n".join(["♪ Roles that can feed WiSP", *mentions])
    else:
        text = "♪ No qualifying roles yet. Add one with !wisp roles add @role."
    await reply(ctx, text)


@commands.command(
    name="food",
    usage=f"<viibr points> <suno points> (each 0 to {MEAL_POINTS_MAX})",
)
async def set_food(
    ctx: StaffContext,
    viibr: commands.Range[int, 0, MEAL_POINTS_MAX],
    suno: commands.Range[int, 0, MEAL_POINTS_MAX],
) -> None:
    """Save both food values."""
    bot = ctx.bot
    guild_id = guild_of(ctx).id
    await bot.settings.update(guild_id, viibr_meal_points=viibr, suno_meal_points=suno)
    await reply(
        ctx,
        f"♪ Food values: {_TRACK_LABELS[TrackKind.VIIBR]} "
        f"{count(viibr, 'meal point')}, {_TRACK_LABELS[TrackKind.SUNO]} "
        f"{count(suno, 'meal point')}.",
    )


async def setup(bot: "WispBot") -> None:
    """Load the feeding cog and the feeding role and food commands."""
    await bot.add_cog(Feeding(bot))
    bot.add_command(roles)
    bot.add_command(set_food)
