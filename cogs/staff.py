"""Staff commands: typed `!wisp <command>` text commands, for staff only.

Members play through the /wisp slash commands; staff type their commands so
they never dig through slash menus. Anyone who is not staff is ignored without
a word. Bare `!wisp` is kept free for the help menu. Setup and the FAQ rebuild
also have /wispadmin slash forms, which refuse non-staff privately.
"""

import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, TypeAlias

import discord
import pymysql
from discord.ext import commands

from cogs.channels import may_post_in

if TYPE_CHECKING:
    from app import WispBot

log = logging.getLogger("wisp")

PREFIX: Final = "!wisp "
STAFF_ONLY: Final = "That command is for staff."
_NO_PING: Final = discord.AllowedMentions.none()
_CHANNEL_ARGUMENT: Final = re.compile(r"<#([0-9]{15,20})>|([0-9]{15,20})")
_NOT_EVERYONE: Final = (
    "♪ Everyone has that role, so it can't make anyone staff. Pick another role."
)

StaffContext: TypeAlias = commands.Context["WispBot"]

# ---
# Who is staff
# ---


async def is_staff(bot: "WispBot", member: discord.Member) -> bool:
    """Whether a member may use the staff commands.

    Staff have Manage Server, hold one of the guild's staff roles, or own
    Wisp's Discord application, which counts in every server. discord.py
    fetches the owner once and keeps it. The @everyone role never counts,
    even when stored, since every member has it.
    """
    if member.guild_permissions.manage_guild:
        return True
    staff_roles = await bot.settings.staff_roles(member.guild.id)
    if any(role.id in staff_roles and not role.is_default() for role in member.roles):
        return True
    return await bot.is_owner(member)


async def refused(interaction: discord.Interaction["WispBot"]) -> bool:
    """Turn away a staff slash command from anyone but staff; True if refused.

    The refusal is private. Discord already hides the command from members
    without Manage Server, unless a server's integration settings show it.
    """
    user = interaction.user
    if isinstance(user, discord.Member) and await is_staff(interaction.client, user):
        return False
    await interaction.response.send_message(STAFF_ONLY, ephemeral=True)
    return True


async def is_known_staff(bot: "WispBot", author: discord.abc.User) -> bool:
    """Whether a message's author is staff, as far as can be told.

    When it cannot be told, because the database or Discord failed, the
    failure is logged and the author does not count as staff, so nothing is
    posted in reply to someone who may not be staff.
    """
    if not isinstance(author, discord.Member):
        return False
    try:
        return await is_staff(bot, author)
    except (pymysql.err.Error, discord.HTTPException):
        log.exception("Could not tell whether %d is staff", author.id)
        return False


async def staff_check(ctx: StaffContext) -> bool:
    """The check every staff command runs before its arguments are read."""
    return await is_known_staff(ctx.bot, ctx.author)


def _starts_with_prefix(content: str) -> bool:
    return content[: len(PREFIX)].lower() == PREFIX


def is_command(content: str) -> bool:
    """Whether a message is a staff command: bare `!wisp`, or `!wisp ` and more.

    Case does not matter.
    """
    return _starts_with_prefix(content) or content.strip().lower() == PREFIX.strip()


def command_prefix(_bot: "WispBot", message: discord.Message) -> str:
    """The `!wisp ` prefix in whatever case the message typed it."""
    content = message.content
    return content[: len(PREFIX)] if _starts_with_prefix(content) else PREFIX


# ---
# Replies
# ---


def guild_of(ctx: StaffContext) -> discord.Guild:
    """The guild a staff command was used in.

    Raises:
        commands.NoPrivateMessage: The command did not come from a guild.
    """
    if ctx.guild is None:
        raise commands.NoPrivateMessage()
    return ctx.guild


async def reply(
    ctx: StaffContext, text: str, picture: discord.File | None = None
) -> None:
    """Answer a staff command in its channel, pinging nobody, with any picture.

    Where Wisp may not post, such as the track drop, the answer goes to his
    House instead; with no House it is only logged.
    """
    bot = ctx.bot
    guild = guild_of(ctx)
    channel: discord.abc.Messageable = ctx.channel
    tracks_id = (await bot.settings.get(guild.id)).tracks_channel_id
    if not may_post_in(channel, tracks_id):
        house = await bot.house_channel(guild)
        if house is None:
            log.warning("No House to answer %s in", command_context(ctx))
            return
        channel = house
    if picture is None:
        await channel.send(text, allowed_mentions=_NO_PING)
    else:
        await channel.send(text, file=picture, allowed_mentions=_NO_PING)


def _typed(command: commands.Command[Any, ..., Any]) -> str:
    """A command as staff type it after the prefix, with its arguments."""
    return f"{command.qualified_name} {command.usage or ''}".rstrip()


def usage_line(command: commands.Command[Any, ..., Any]) -> str:
    """How to type a staff command, for when its arguments are wrong."""
    return f"♪ Usage: {PREFIX}{_typed(command)}"


def cannot_see_line(channel: str) -> str:
    """Tell staff Wisp can't see the channel they named, given as a mention."""
    return (
        f"♪ Wisp can't see {channel}. If it's the right channel, give Wisp "
        "View Channel there, then try again."
    )


def unseen_channel(
    guild: discord.Guild | None, error: commands.CommandError
) -> str | None:
    """The channel a staff command named that Wisp can't see, as a mention.

    discord.py fails a channel argument both when Wisp can't see the channel
    (or it was deleted) and when it is the wrong kind. A named channel missing
    from the server as Wisp sees it is the first; one he can see, or words
    that name no channel, are wrong arguments, so None.
    """
    if guild is None:
        return None
    errors = error.errors if isinstance(error, commands.BadUnionArgument) else [error]
    for each in errors:
        if not isinstance(each, commands.ChannelNotFound):
            continue
        named = _CHANNEL_ARGUMENT.fullmatch(str(each.argument))
        if named is None:
            continue
        channel_id = int(named[1] or named[2])
        if guild.get_channel_or_thread(channel_id) is None:
            return f"<#{channel_id}>"
    return None


def command_context(ctx: StaffContext) -> str:
    """The command as an error report names it, such as "!wisp roles add"."""
    command = ctx.command
    return f"{PREFIX}{command.qualified_name}" if command else "a staff command"


# ---
# The help menu
# ---


@dataclass(frozen=True)
class _Entry:
    """One line of the help menu: the commands it covers and what they do."""

    names: tuple[str, ...]
    what: str


_MENU: Final[tuple[tuple[str, tuple[_Entry, ...]], ...]] = (
    (
        "Setup",
        (
            _Entry(
                ("setup",),
                "Set WiSP's channels, then make his House panel, Studio threads "
                "and badges.",
            ),
            _Entry(("staff",), "Who counts as staff. Manage Server always does."),
            _Entry(("roles",), "The roles whose tracks feed WiSP."),
            _Entry(("food",), "How much a ViiBR track and a Suno track fill him."),
            _Entry(
                ("helperrole",),
                "The Caretaker role: given to everyone who feeds him, pinged by "
                "his House posts.",
            ),
            _Entry(("beta",), "Open or close beta testing."),
            _Entry(("polls",), "The channel where voting in a poll pays WC."),
            _Entry(
                ("launch",),
                "When his first real life starts here, and its name (like Beta). "
                "Alone, it shows what's still missing.",
            ),
            _Entry(("faq",), "Repost the FAQ thread after its pictures change."),
            _Entry(
                ("limits",),
                "His chat limits and today's AI use.",
            ),
        ),
    ),
    (
        "WiSP",
        (
            _Entry(
                ("freeze", "unfreeze"), "Pause or restart his meters, chores and age."
            ),
            _Entry(("begin",), "Start his next life when no button can be pressed."),
            _Entry(("say",), "Post as WiSP, here or in a channel."),
            _Entry(("song",), "Post a song in Jam Space as WiSP."),
        ),
    ),
    (
        "Members",
        (
            _Entry(("punish",), "Give their next offense and its ban."),
            _Entry(("block",), "Ban them for good at once, for misusing his AI."),
            _Entry(("unban",), "End their ban. Their offense count stays."),
            _Entry(("strip",), "Take WC away, never below 0."),
            _Entry(
                ("resetname",),
                "Clear their name and post a new name button in the House.",
            ),
        ),
    ),
    (
        "Tests",
        (
            # The race is turned off for now; put these back with "cogs.race".
            # _Entry(("race",), "Start a real race now, outside the schedule."),
            # _Entry(("racetest",), "A test race: no ping, one racer is enough."),
            _Entry(("testlife",), "Play a test life on the real WiSP."),
            _Entry(("testdrawing",), "WiSP draws one picture right here."),
        ),
    ),
)
_SLASH_LINES: Final = (
    "・`/wispadmin setup`, `/wispadmin faq`: The same as above, answered only "
    "to you.",
    "・`/wispadmin moody add | list | remove`: The song lines WiSP grumbles "
    "when he's moody.",
)
MENU_COMMANDS: Final = frozenset(
    name for _, entries in _MENU for entry in entries for name in entry.names
)


def is_bare_prefix(content: str) -> bool:
    """Whether a message is `!wisp` and nothing else, the way to open the menu."""
    return content.strip().lower() == PREFIX.strip()


def staff_menu(bot: "WispBot") -> str:
    """The staff help menu: every staff command, how to type it and what it does.

    A command the bot has not loaded is left out.
    """
    lines = [
        "♪ **WiSP STAFF COMMANDS**",
        f"・Type each one after `{PREFIX.strip()}`. Only staff can use them.",
    ]
    for heading, entries in _MENU:
        shown = [line for entry in entries if (line := _menu_line(bot, entry))]
        if shown:
            lines += ["", f"**{heading}**", *shown]
    lines += ["", "**Slash commands**", *_SLASH_LINES]
    return "\n".join(lines)


def _menu_line(bot: "WispBot", entry: _Entry) -> str:
    """The entry's line, or "" when none of its commands is loaded."""
    typed = [
        f"`{_typed(command)}`"
        for name in entry.names
        if (command := bot.get_command(name)) is not None
    ]
    return f"・{' / '.join(typed)}: {entry.what}" if typed else ""


# ---
# Staff roles
# ---


@commands.group(
    name="staff",
    invoke_without_command=True,
    case_insensitive=True,
    usage="add @role | remove @role | list",
)
async def staff(ctx: StaffContext) -> None:
    """Explain the staff role commands when no known one was typed."""
    await reply(ctx, usage_line(staff))


@staff.command(name="add", usage="@role")
async def staff_add(ctx: StaffContext, role: discord.Role) -> None:
    """Make a role's members Wisp staff; @everyone is refused."""
    if role.is_default():
        await reply(ctx, _NOT_EVERYONE)
        return
    await ctx.bot.settings.add_staff_role(guild_of(ctx).id, role.id)
    await reply(ctx, f"♪ {role.mention} is now a Wisp staff role.")


@staff.command(name="remove", usage="@role")
async def staff_remove(ctx: StaffContext, role: discord.Role) -> None:
    """Stop a role's members being Wisp staff."""
    await ctx.bot.settings.remove_staff_role(guild_of(ctx).id, role.id)
    await reply(ctx, f"♪ {role.mention} is no longer a Wisp staff role.")


@staff.command(name="list")
async def staff_list(ctx: StaffContext) -> None:
    """List the staff roles."""
    role_ids = await ctx.bot.settings.staff_roles(guild_of(ctx).id)
    if role_ids:
        mentions = (f"・<@&{role_id}>" for role_id in sorted(role_ids))
        text = "\n".join(["♪ Wisp staff roles", *mentions])
    else:
        text = (
            "♪ No staff roles yet. Members with Manage Server are always staff. "
            f"Add a role with {PREFIX}staff add @role."
        )
    await reply(ctx, text)


async def setup(bot: "WispBot") -> None:
    """Load the staff role commands."""
    bot.add_command(staff)
