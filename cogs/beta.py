"""Beta testing: the join button, what counts as testing and the daily idle check.

Staff set it up with `!wisp beta`: a read-only waiting room holds one Wisp
post with a Join beta testing button, which gives the Beta Testers role. Once
a day Wisp takes the role back from every tester, staff aside, who did no real
testing for more than BETA_IDLE; they are back in the waiting room and can
press the button again. Real testing is doing something to Wisp, posting in
the bug reports and feedback channel, or voting in a poll.
"""

import asyncio
import logging
import re
from datetime import UTC, date, datetime
from typing import TYPE_CHECKING, Final

import discord
import pymysql
from discord.ext import commands, tasks

from cogs.channels import in_channel
from cogs.groups import require_guild
from cogs.help_pings import holds_role
from cogs.players import bot_of, press, say_privately
from cogs.staff import StaffContext, guild_of, is_command, is_staff, reply
from db.settings import Settings
from wisp.rules import BETA_IDLE, BETA_SWEEP_EVERY

if TYPE_CHECKING:
    from app import WispBot

log = logging.getLogger("wisp")

BETA_JOIN_ID: Final = "wisp:betajoin"
JOIN_LABEL: Final = "Join beta testing"
_DAYS: Final = BETA_IDLE.days
_JOIN_REASON: Final = "Joined beta testing"
_IDLE_REASON: Final = f"No Wisp testing for {_DAYS} days"
_CLOSED: Final = "♪ Beta testing isn't open right now."
_ALREADY: Final = "♪ You're already a beta tester."
_WELCOME: Final = (
    "♪ You're a beta tester now. Play with Wisp at least once every "
    f"{_DAYS} days to keep the role."
)
_NOT_EVERYONE: Final = (
    "♪ Everyone has that role, so it can't mark beta testers. Pick another role."
)
_NEEDS: Final = "・Wisp needs Manage Roles, and his own role above {role}."
_NO_PING: Final = discord.AllowedMentions.none()
_SWEEP_CONTEXT: Final = "the beta testing check"
_FEEDBACK_CONTEXT: Final = "counting a feedback post as testing"
_POLL_CONTEXT: Final = "counting a poll vote as testing"

# ---
# The post and its button
# ---


def beta_role(guild: discord.Guild | None, settings: Settings) -> discord.Role | None:
    """The guild's Beta Testers role, or None when none is set or it was deleted."""
    if guild is None or settings.beta_role_id is None:
        return None
    return guild.get_role(settings.beta_role_id)


def post_text() -> str:
    """The waiting room post above the join button."""
    return (
        "♪ Want to help test Wisp?\n"
        "\n"
        "・Press the button to join beta testing.\n"
        "・Life gets busy, we get it. If you don't play with Wisp for "
        f"{_DAYS} days, the Beta Testers role goes away on its own, "
        "no hard feelings.\n"
        "・When you're ready to test again, come back and press it."
    )


class BetaJoinButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(BETA_JOIN_ID),
):
    """The Join beta testing button under the waiting room post.

    Its custom id is fixed, so the button keeps working after the bot restarts.
    """

    def __init__(self) -> None:
        super().__init__(
            discord.ui.Button(
                label=JOIN_LABEL,
                style=discord.ButtonStyle.primary,
                custom_id=BETA_JOIN_ID,
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "BetaJoinButton":
        """Rebuild the button after a restart."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Make the presser a beta tester, privately."""
        await press(interaction, "the Join beta testing button", _join)


async def _join(interaction: discord.Interaction) -> None:
    """Give the presser the beta role and start their time as a tester.

    A tester who already holds the role is told so, and gets a tester row if
    they have none, so one given the role by hand is checked from now. The
    role is given first, so a failed change records nothing.
    """
    await interaction.response.defer()
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    member = interaction.user
    role = beta_role(interaction.guild, await bot.settings.get(guild_id))
    if role is None or not isinstance(member, discord.Member):
        await say_privately(interaction, _CLOSED)
        return
    now = discord.utils.utcnow()
    if holds_role(member, role):
        if member.id not in await bot.beta.joined(guild_id):
            await bot.beta.join(guild_id, member.id, now)
        await say_privately(interaction, _ALREADY)
        return
    await member.add_roles(role, reason=_JOIN_REASON)
    await bot.beta.join(guild_id, member.id, now)
    await say_privately(interaction, _WELCOME)


def _join_view() -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    view.add_item(BetaJoinButton())
    return view


async def show_post(bot: "WispBot", guild_id: int, room: discord.TextChannel) -> None:
    """Post the join button in the waiting room, or edit the post already there.

    A stored post that is gone, or is in another channel, is posted again.

    Raises:
        pymysql.err.Error: The database failed.
        discord.HTTPException: Discord failed.
    """
    settings = await bot.settings.get(guild_id)
    if settings.beta_button_message_id is not None:
        try:
            await room.get_partial_message(settings.beta_button_message_id).edit(
                content=post_text(), view=_join_view(), allowed_mentions=_NO_PING
            )
            return
        except discord.NotFound:
            pass
    posted = await room.send(post_text(), view=_join_view(), allowed_mentions=_NO_PING)
    await bot.settings.update(guild_id, beta_button_message_id=posted.id)


# ---
# Staff commands
# ---


@commands.group(
    name="beta",
    invoke_without_command=True,
    case_insensitive=True,
    usage="#waiting-room @role #feedback | off",
)
async def beta(
    ctx: StaffContext,
    waiting_room: discord.TextChannel,
    role: discord.Role,
    feedback: discord.TextChannel | discord.ForumChannel,
) -> None:
    """Open beta testing: save the channels and role, then post the join button.

    @everyone is refused, since every member holds it.
    """
    if role.is_default():
        await reply(ctx, _NOT_EVERYONE)
        return
    guild = guild_of(ctx)
    await ctx.bot.settings.update(
        guild.id,
        beta_role_id=role.id,
        waiting_room_channel_id=waiting_room.id,
        feedback_channel_id=feedback.id,
    )
    await show_post(ctx.bot, guild.id, waiting_room)
    lines = [
        "♪ Beta testing is open.",
        f"・Waiting room: {waiting_room.mention}, with the join button",
        f"・Beta role: {role.mention}",
        f"・Feedback channel: {feedback.mention}",
        f"・Testers who don't play with Wisp for {_DAYS} days lose the role",
        _NEEDS.format(role=role.mention),
    ]
    await reply(ctx, "\n".join(lines))


@beta.command(name="off")
async def beta_off(ctx: StaffContext) -> None:
    """Close beta testing: the check stops and the button says it isn't open."""
    await ctx.bot.settings.update(guild_of(ctx).id, beta_role_id=None)
    await reply(
        ctx,
        "♪ Beta testing is closed. Wisp won't check testers, and the join "
        "button says it isn't open.",
    )


# ---
# The daily idle check
# ---


async def sweep_testers(bot: "WispBot", guild: discord.Guild, now: datetime) -> None:
    """Take the beta role from every tester idle for more than BETA_IDLE.

    A tester's idle time runs from their last real testing or their joining,
    whichever is later, else from their first /wisp board. One with none of
    those is first seen now and gets a fresh BETA_IDLE. Members are fetched
    one by one, since Wisp has no members intent. A member who left is
    forgotten as a tester. Staff are never checked, and a member whose staff
    check fails is skipped. A missing permission stops this guild's check,
    since the rest would fail the same way; any other Discord failure is
    reported and the check goes on.

    Raises:
        pymysql.err.Error: The database failed.
    """
    role = beta_role(guild, await bot.settings.get(guild.id))
    if role is None:
        return
    joined = await bot.beta.joined(guild.id)
    active = await bot.beta.last_active(guild.id)
    activated = {
        player.user_id: player.activated_at
        for player in await bot.players.activated(guild.id)
    }
    for user_id in sorted(await bot.beta.candidates(guild.id)):
        try:
            member = await guild.fetch_member(user_id)
        except discord.NotFound:
            await bot.beta.leave(guild.id, user_id)
            continue
        except discord.HTTPException as error:
            await bot.report_error(guild, _SWEEP_CONTEXT, error)
            if isinstance(error, discord.Forbidden):
                return
            continue
        if not holds_role(member, role):
            continue
        try:
            if await is_staff(bot, member):
                continue
        except (pymysql.err.Error, discord.HTTPException):
            log.exception("Could not tell whether %d is staff", user_id)
            continue
        seen = [
            at for at in (active.get(user_id), joined.get(user_id)) if at is not None
        ]
        idle_since = max(seen) if seen else activated.get(user_id)
        if idle_since is None:
            await bot.beta.join(guild.id, user_id, now)
            continue
        if now - idle_since <= BETA_IDLE:
            continue
        try:
            await member.remove_roles(role, reason=_IDLE_REASON)
        except discord.HTTPException as error:
            await bot.report_error(guild, _SWEEP_CONTEXT, error)
            if isinstance(error, discord.Forbidden):
                return
            continue
        await bot.beta.leave(guild.id, user_id)


class BetaTesting(commands.Cog):
    """Counts feedback posts and poll votes as testing and runs the daily check."""

    def __init__(self, bot: "WispBot") -> None:
        self.bot = bot
        self._swept: dict[int, date] = {}

    async def cog_load(self) -> None:
        """Start the check's loop."""
        self.sweep_loop.start()

    async def cog_unload(self) -> None:
        """Stop the check's loop."""
        self.sweep_loop.cancel()

    @tasks.loop(seconds=BETA_SWEEP_EVERY.total_seconds())
    async def sweep_loop(self) -> None:
        await self.run_sweeps(discord.utils.utcnow())

    @sweep_loop.before_loop
    async def _before_sweep_loop(self) -> None:
        await self.bot.wait_until_ready()

    @sweep_loop.error
    async def _on_sweep_loop_error(self, error: BaseException) -> None:
        await self.bot.report_error_everywhere(_SWEEP_CONTEXT, error)
        await asyncio.sleep(BETA_SWEEP_EVERY.total_seconds())
        self.sweep_loop.restart()

    async def run_sweeps(self, now: datetime) -> None:
        """Check each guild's testers once per UTC day.

        A guild with a staff test life running, or that the bot can no longer
        see, is skipped. A guild's day counts as done only once its check
        ran, so a database failure, reported with that guild, is retried on
        the next run of the loop.
        """
        today = now.astimezone(UTC).date()
        for guild_id in await self.bot.settings.guilds():
            if guild_id in self.bot.test_runs or self._swept.get(guild_id) == today:
                continue
            guild = self.bot.get_guild(guild_id)
            if guild is None:
                continue
            try:
                await sweep_testers(self.bot, guild, now)
            except pymysql.err.Error as error:
                await self.bot.report_error(guild, _SWEEP_CONTEXT, error)
                continue
            self._swept[guild_id] = today

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        """Count a member's post in the feedback channel, or a thread or post
        in it, as testing."""
        guild = message.guild
        author = message.author
        if guild is None or author.bot or not isinstance(author, discord.Member):
            return
        if is_command(message.content):
            return
        try:
            settings = await self.bot.settings.get(guild.id)
            if in_channel(message.channel, settings.feedback_channel_id):
                await self.bot.beta.mark_active(
                    guild.id, author.id, discord.utils.utcnow()
                )
        except pymysql.err.Error as error:
            await self.bot.report_error(guild, _FEEDBACK_CONTEXT, error)

    @commands.Cog.listener()
    async def on_raw_poll_vote_add(
        self, payload: discord.RawPollVoteActionEvent
    ) -> None:
        """Count a vote in any poll in a guild Wisp is set up in as testing."""
        guild_id = payload.guild_id
        if guild_id is None:
            return
        try:
            if guild_id in await self.bot.settings.guilds():
                await self.bot.beta.mark_active(
                    guild_id, payload.user_id, discord.utils.utcnow()
                )
        except pymysql.err.Error as error:
            await self.bot.report_error(
                self.bot.get_guild(guild_id), _POLL_CONTEXT, error
            )


async def setup(bot: "WispBot") -> None:
    """Load beta testing, its staff command and its button."""
    await bot.add_cog(BetaTesting(bot))
    bot.add_command(beta)
    bot.add_dynamic_items(BetaJoinButton)
