"""Staff's `!wisp limits`: see today's AI use and change a server's limits."""

from dataclasses import asdict, replace
from datetime import datetime
from typing import TYPE_CHECKING

import discord
from discord.ext import commands

from cogs.staff import PREFIX, StaffContext, guild_of, reply, usage_line
from wisp.limits import LIMIT_NAMES, Limits, limits_to_json
from wisp.rules import LIMIT_MAX
from wisp.text import daily_reset

if TYPE_CHECKING:
    from app import WispBot

_NAMES = " | ".join(LIMIT_NAMES)


def limits_card(
    limits: Limits,
    used_today: int,
    busiest: list[tuple[int, int]],
    now: datetime,
) -> str:
    """The limits as staff see them, with how much of today's AI is used."""
    values = asdict(limits)
    default = asdict(Limits())
    lines = ["♪ **WiSP's limits** (staff are never limited)"]
    for name, (field, what) in LIMIT_NAMES.items():
        changed = "" if values[field] == default[field] else " (changed)"
        lines.append(f"・`{name}` **{values[field]}**: {what}{changed}")
    lines += ["", f"AI answers today: **{used_today}** of {limits.server_day}"]
    if busiest:
        lines.append(
            "Chattiest today: "
            + ", ".join(f"<@{user_id}> {used}" for user_id, used in busiest)
        )
    lines += [
        "",
        f"Change one with `{PREFIX}limits set <name> <number>`, "
        f"put it back with `{PREFIX}limits reset <name>` "
        f"(or `{PREFIX}limits reset all`). Counts start over "
        f"{daily_reset(now)} and when WiSP restarts.",
    ]
    return "\n".join(lines)


async def _save(bot: "WispBot", guild_id: int, limits: Limits) -> None:
    await bot.settings.update(guild_id, limits_json=limits_to_json(limits))


@commands.group(
    name="limits",
    invoke_without_command=True,
    case_insensitive=True,
    usage=f"set <{_NAMES}> <number> | reset <name | all>",
)
async def limits(ctx: StaffContext) -> None:
    """Show the server's limits and today's AI use."""
    bot = ctx.bot
    guild_id = guild_of(ctx).id
    now = discord.utils.utcnow()
    await reply(
        ctx,
        limits_card(
            await bot.limits(guild_id),
            bot.ai_gate.used_today(guild_id, now),
            bot.ai_gate.busiest(guild_id, now),
            now,
        ),
    )


@limits.command(name="set", usage=f"<{_NAMES}> <number>")
async def limits_set(
    ctx: StaffContext, name: str, value: commands.Range[int, 1, LIMIT_MAX]
) -> None:
    """Change one limit for this server."""
    found = LIMIT_NAMES.get(name.lower())
    if found is None:
        await reply(ctx, usage_line(limits_set))
        return
    bot = ctx.bot
    guild_id = guild_of(ctx).id
    field, what = found
    await _save(bot, guild_id, replace(await bot.limits(guild_id), **{field: value}))
    await reply(ctx, f"♪ `{name.lower()}` is now **{value}**: {what}.")


@limits.command(name="reset", usage="<name | all>")
async def limits_reset(ctx: StaffContext, name: str) -> None:
    """Put one limit, or all of them, back to the default."""
    bot = ctx.bot
    guild_id = guild_of(ctx).id
    if name.lower() == "all":
        await _save(bot, guild_id, Limits())
        await reply(ctx, "♪ Every limit is back to its default.")
        return
    found = LIMIT_NAMES.get(name.lower())
    if found is None:
        await reply(ctx, usage_line(limits_reset))
        return
    field, what = found
    default = getattr(Limits(), field)
    await _save(bot, guild_id, replace(await bot.limits(guild_id), **{field: default}))
    await reply(ctx, f"♪ `{name.lower()}` is back to **{default}**: {what}.")


async def setup(bot: "WispBot") -> None:
    """Load the limits command."""
    bot.add_command(limits)
