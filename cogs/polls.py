"""Wisp coins for voting in the server's polls channel."""

from typing import TYPE_CHECKING, Final

import discord
import pymysql
from discord.ext import commands

from cogs.channels import in_channel
from cogs.players import feeder_blocker
from cogs.staff import StaffContext, guild_of, reply
from wisp.rules import POLL_VOTE_POINTS

if TYPE_CHECKING:
    from app import WispBot

_CONTEXT: Final = "paying for a poll vote"
_OFF: Final = "♪ Poll votes pay nothing now."

# ---
# Paying for a vote
# ---


class Polls(commands.Cog):
    """Pays each member once for every poll they vote in."""

    def __init__(self, bot: "WispBot") -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_raw_poll_vote_add(
        self, payload: discord.RawPollVoteActionEvent
    ) -> None:
        """Pay a member POLL_VOTE_POINTS for their first vote in a poll.

        Only polls in the channel staff set with `!wisp polls` pay, and only
        members who can feed Wisp. Changing a vote, or voting for more than
        one answer, pays nothing more. Nothing is posted, so the polls
        channel stays the server's own; a failure is reported in his House.
        """
        guild = self.bot.get_guild(payload.guild_id) if payload.guild_id else None
        if guild is None:
            return
        try:
            await self._pay(guild, payload)
        except (pymysql.err.Error, discord.HTTPException) as error:
            await self.bot.report_error(guild, _CONTEXT, error)

    async def _pay(
        self, guild: discord.Guild, payload: discord.RawPollVoteActionEvent
    ) -> None:
        """Pay the voter when the poll is in the polls channel and they qualify."""
        bot = self.bot
        settings = await bot.settings.get(guild.id)
        channel = guild.get_channel_or_thread(payload.channel_id)
        if not in_channel(channel, settings.polls_channel_id):
            return
        try:
            member = guild.get_member(payload.user_id) or await guild.fetch_member(
                payload.user_id
            )
        except discord.NotFound:
            return
        now = discord.utils.utcnow()
        if member.bot or await feeder_blocker(bot, guild.id, member, now) is not None:
            return
        async with bot.guild_lock(guild.id):
            if await bot.polls.count_vote(guild.id, payload.message_id, member.id, now):
                await bot.players.add_points(guild.id, member.id, POLL_VOTE_POINTS)


# ---
# Staff command
# ---


@commands.group(
    name="polls",
    invoke_without_command=True,
    case_insensitive=True,
    usage="#channel | off",
)
async def polls(ctx: StaffContext, channel: discord.TextChannel) -> None:
    """Set the polls channel: a first vote in each poll there pays wisp coins."""
    await ctx.bot.settings.update(guild_of(ctx).id, polls_channel_id=channel.id)
    await reply(
        ctx,
        f"♪ Voting in a poll in {channel.mention} now pays {POLL_VOTE_POINTS} WC, "
        "once per poll.",
    )


@polls.command(name="off")
async def polls_off(ctx: StaffContext) -> None:
    """Stop paying for poll votes."""
    await ctx.bot.settings.update(guild_of(ctx).id, polls_channel_id=None)
    await reply(ctx, _OFF)


async def setup(bot: "WispBot") -> None:
    """Load the poll payer and its staff command."""
    await bot.add_cog(Polls(bot))
    bot.add_command(polls)
