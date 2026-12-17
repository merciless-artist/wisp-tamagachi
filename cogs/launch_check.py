"""What a server still needs before Wisp's launch there, for staff.

`!wisp launch` and `!wisp setup` both end with it.
"""

from datetime import datetime
from typing import TYPE_CHECKING

import discord

from wisp.moody import songs_short
from wisp.rules import MOODY_STAGES
from wisp.text import count, countdown

if TYPE_CHECKING:
    from app import WispBot


def _at(moment: datetime) -> str:
    """The launch's date and time, in each reader's own time zone, and how far
    away it is."""
    return f"<t:{int(moment.timestamp())}:F> ({countdown(moment)})"


async def missing_songs(bot: "WispBot", guild_id: int) -> list[str]:
    """One line per stage that has too few songs for Name That Song to play."""
    lines: list[str] = []
    for stage in MOODY_STAGES:
        short = songs_short(await bot.moody.for_stage(guild_id, stage))
        if short:
            lines.append(f"{stage.label} needs {count(short, 'more song')}")
    return lines


async def song_lines(bot: "WispBot", guild_id: int) -> list[str]:
    """A line when Name That Song can't play yet at some stage, else none."""
    short = await missing_songs(bot, guild_id)
    if not short:
        return []
    return [
        "・Name That Song won't play yet: "
        + ", ".join(short)
        + ". Add lyrics with /wispadmin moody add, or copy them with "
        "/wispadmin moody copy"
    ]


async def launch_check(bot: "WispBot", guild: discord.Guild) -> list[str]:
    """What staff still need to do before Wisp's launch here, one line each.

    Empty when nothing is missing.
    """
    settings = await bot.settings.get(guild.id)
    lines: list[str] = []
    if settings.house_channel_id is None:
        lines.append("・Run !wisp setup first.")
    if not await bot.settings.roles(guild.id):
        lines.append("・No feeding roles: !wisp roles add @role")
    if settings.helper_role_id is None:
        lines.append("・No Caretaker role: !wisp helperrole @role")
    return lines + await song_lines(bot, guild.id)


async def launch_line(bot: "WispBot", guild: discord.Guild) -> str:
    """Whether Wisp has launched here, and if not, when he will."""
    settings = await bot.settings.get(guild.id)
    if await bot.lives.has_real(guild.id):
        return "♪ Wisp has launched here."
    if settings.launch_at is None:
        line = (
            "♪ Wisp hasn't launched here and no launch time is set, so he lays "
            "no egg until staff run !wisp launch or !wisp begin."
        )
    else:
        line = f"♪ Wisp's first egg is set for {_at(settings.launch_at)}."
    if settings.first_life_name:
        line += f" His first life will be called {settings.first_life_name}."
    return line


async def launch_status(bot: "WispBot", guild: discord.Guild) -> str:
    """Where this server's launch stands, and what is still missing."""
    missing = await launch_check(bot, guild)
    lines = [await launch_line(bot, guild)]
    lines += ["**Still to do**", *missing] if missing else ["・Nothing is missing."]
    return "\n".join(lines)
