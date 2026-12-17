"""Launching Wisp on a new server.

A server that has never had a real Wisp lays no egg by itself: staff set Wisp
up quietly, test with `!wisp testlife` if they like, then either set a launch
time with `!wisp launch` or lay the first egg with `!wisp begin`. The first
real life can carry a name, such as "Beta". Whatever was earned or tested
before it is forgotten then (`cogs.announce._lay_first`).
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import discord
from discord.ext import commands

from cogs.announce import lay_first_egg
from cogs.launch_check import launch_status
from cogs.life_loop import show_egg
from cogs.staff import StaffContext, guild_of, reply
from wisp.rules import FIRST_LIFE_NAME_MAX

if TYPE_CHECKING:
    from app import WispBot

_TIME_FORMAT: Final = "%Y-%m-%d %H:%M"
_USAGE: Final = (
    "♪ Type `!wisp launch YYYY-MM-DD HH:MM [name]` (UTC), "
    "`!wisp launch now [name]` or `!wisp launch off`."
)
_ALREADY_LIVE: Final = (
    "♪ This server already has a real Wisp, so there is nothing to launch. "
    "A launch only lays a server's first life."
)


def parse_launch(text: str, now: datetime) -> tuple[datetime, str | None] | None:
    """Read `!wisp launch`'s words: when, then an optional name for the life.

    `now` or a UTC time typed `YYYY-MM-DD HH:MM`. None when it can't be read.
    The name is cut to FIRST_LIFE_NAME_MAX characters.
    """
    words = text.split()
    if not words:
        return None
    if words[0].lower() == "now":
        when, rest = now, words[1:]
    else:
        if len(words) < 2:
            return None
        try:
            when = datetime.strptime(f"{words[0]} {words[1]}", _TIME_FORMAT)
        except ValueError:
            return None
        when, rest = when.replace(tzinfo=UTC), words[2:]
    name = " ".join(rest)[:FIRST_LIFE_NAME_MAX].strip() or None
    return when, name


@commands.group(
    name="launch", invoke_without_command=True, usage="YYYY-MM-DD HH:MM [name]"
)
async def launch(ctx: StaffContext, *, text: str = "") -> None:
    """Set when this server's first real Wisp is laid, and what he is called.

    With nothing after it, say where the launch stands. `now` lays the egg
    right away. A server that already had a real Wisp has nothing to launch.
    """
    bot = ctx.bot
    guild = guild_of(ctx)
    if not text.strip():
        await reply(ctx, await launch_status(bot, guild))
        return
    if await bot.lives.has_real(guild.id):
        await reply(ctx, _ALREADY_LIVE)
        return
    now = discord.utils.utcnow()
    parsed = parse_launch(text, now)
    if parsed is None:
        await reply(ctx, _USAGE)
        return
    when, name = parsed
    changes: dict[str, object] = {"launch_at": when}
    if name is not None:
        changes["first_life_name"] = name
    await bot.settings.update(guild.id, **changes)
    egg = await lay_first_egg(bot, guild.id, now) if when <= now else None
    if egg is not None:
        await show_egg(bot, guild.id, egg, now)
        await reply(ctx, f"♪ Wisp v{egg.label} is here. His egg is in the House.")
        return
    await reply(ctx, await launch_status(bot, guild))


@launch.command(name="off")
async def launch_off(ctx: StaffContext) -> None:
    """Clear the launch time, so only !wisp begin lays the first egg."""
    await ctx.bot.settings.update(guild_of(ctx).id, launch_at=None)
    await reply(ctx, "♪ No launch time now. Wisp lays no egg here until !wisp begin.")


async def setup(bot: "WispBot") -> None:
    """Load `!wisp launch`."""
    bot.add_command(launch)
