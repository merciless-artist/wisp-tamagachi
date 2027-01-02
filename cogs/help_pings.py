"""Help pings: the helper role, pinged when Wisp needs a member's hand.

Staff choose the role with `!wisp helperrole`; only members with a role that can
feed him may have it. Such a member gets it the first time they do anything with
Wisp, and his House posts for a mess, a tantrum, lights off, getting lonely and
a new episode on his TV ping it. They turn it off and on again with the button
under their board, the Caretaker pings switch under any House post that pinged
them, or the same switch under a post staff put up with `!wisp caretaker`. One
who turned it off is never given it again by Wisp.
"""

import logging
import re
from typing import TYPE_CHECKING, Final

import discord
from discord.ext import commands

from cogs.groups import require_guild
from cogs.players import bot_of, press, say_privately
from cogs.staff import StaffContext, guild_of, reply, usage_line
from cogs.studio import (
    CARETAKER_PINGS_ID,
    CARETAKER_PINGS_LABEL,
    cannot_ping_line,
    helper_role,
    with_caretaker_pings,
)
from wisp.rules import FEEDING_ROLES_SHOWN
from wisp.text import MESSAGE_LIMIT, any_role, text_length

if TYPE_CHECKING:
    from app import WispBot

log = logging.getLogger("wisp")

HELP_PINGS_ID: Final = "wisp:helppings"
STOP_LABEL: Final = "Stop help pings"
GET_LABEL: Final = "Get help pings"
_GIVING: Final = "giving the helper role"
_DID_REASON: Final = "Did something with WiSP"
_ON_REASON: Final = "Turned help pings on"
_OFF_REASON: Final = "Turned help pings off"
_ON: Final = (
    "♪ Help pings are on. WiSP pings you when he needs a hand with a mess, "
    "a tantrum or the lights, when he's lonely, and when a new episode is on "
    "his TV."
)
_OFF: Final = (
    "♪ Help pings are off, and WiSP won't give them back on his own. "
    f"Press {GET_LABEL} to turn them on again."
)
_NO_PING: Final = discord.AllowedMentions.none()
_NO_ROLE: Final = "♪ There are no help pings right now: staff haven't set a role."
_MAY_NOT: Final = (
    "♪ That didn't work: you need one of the roles that can feed WiSP to be a "
    "Caretaker: {roles}."
)
_NOT_EVERYONE: Final = (
    "♪ Everyone has that role, so pinging it would ping the whole server. "
    "Pick another role."
)
_CANNOT_GIVE: Final = (
    "・Some members didn't get it; the error is above. WiSP needs Manage Roles, "
    "and his own role above {role}."
)

CARETAKER_POST: Final = (
    "♪ **Want to help look after WiSP?**\n"
    "Be a Caretaker and he pings you when he needs a hand: a mess, a tantrum, "
    "the lights, when he's lonely, or a new episode on his TV.\n"
    "・Press the button to get the role. Press it again to drop it."
)
_NO_ROLE_TO_GIVE: Final = (
    "♪ There's no Caretaker role to hand out yet. Set it with "
    "!wisp helperrole @role, then post the button."
)
_BOARD_COMMAND: Final = "wisp board"
_BUTTON_CANNOT_GIVE: Final = (
    "♪ Not posted: the button wouldn't work yet. WiSP needs Manage Roles, and "
    "his own role above {role}."
)

# ---
# The helper role
# ---


def holds_role(member: discord.Member, role: discord.Role) -> bool:
    """Whether `member` holds `role`."""
    return any(held.id == role.id for held in member.roles)


async def _may_have_it(
    bot: "WispBot", guild: discord.Guild, member: discord.Member
) -> bool:
    """Whether the member has one of the roles that can feed Wisp."""
    feeding = await bot.settings.roles(guild.id)
    return any(held.id in feeding for held in member.roles)


async def give_caretaker(
    bot: "WispBot", guild: discord.Guild, member: discord.Member
) -> bool:
    """Give the helper role to a member who did something with Wisp.

    Only a member with a role that can feed him gets it, never one who is banned from
    Wisp or turned it off. A Discord failure is only logged, so it never
    spoils what they did. Returns whether they hold the role now.
    """
    role = helper_role(guild, await bot.settings.get(guild.id))
    if role is None:
        return False
    if holds_role(member, role):
        return True
    if not await _may_have_it(bot, guild, member):
        return False
    player = await bot.players.get(guild.id, member.id)
    if player.help_pings_off or player.is_banned(discord.utils.utcnow()):
        return False
    try:
        await member.add_roles(role, reason=_DID_REASON)
    except discord.HTTPException as error:
        log.warning("Could not give %d the helper role: %s", member.id, error)
        return False
    return True


def _custom_id(interaction: discord.Interaction) -> object:
    """The custom id of the button pressed, or None when it was no button."""
    return None if interaction.data is None else interaction.data.get("custom_id")


async def on_interaction(interaction: discord.Interaction) -> None:
    """Give the helper role for any button or command of Wisp's.

    The two switches are left out, since they change the role themselves, and
    so is /wisp board, which gives it before it draws its button.
    """
    if (
        interaction.type is discord.InteractionType.autocomplete
        or _custom_id(interaction) in (HELP_PINGS_ID, CARETAKER_PINGS_ID)
        or (
            interaction.command is not None
            and interaction.command.qualified_name == _BOARD_COMMAND
        )
        or interaction.guild is None
        or not isinstance(interaction.user, discord.Member)
    ):
        return
    await give_caretaker(bot_of(interaction), interaction.guild, interaction.user)


async def board_toggle(
    bot: "WispBot", guild: discord.Guild, member: discord.Member
) -> bool | None:
    """Whether the member's board shows the help pings button holding the role.

    Opening the board counts as doing something with Wisp, so it gives the
    role first. None means no button: there is no helper role, or the member
    neither holds it nor may have it.
    """
    if await give_caretaker(bot, guild, member):
        return True
    if helper_role(guild, await bot.settings.get(guild.id)) is None:
        return None
    return False if await _may_have_it(bot, guild, member) else None


async def give_to_everyone_so_far(
    bot: "WispBot",
    guild: discord.Guild,
    role: discord.Role,
    where: discord.abc.Messageable | None,
) -> tuple[int, bool]:
    """Give `role` to every member who ever did something with Wisp, has a role
    that can feed him and lacks it.

    Members who turned help pings off, are banned from Wisp or left the server
    are skipped. A Discord failure is reported in `where`; a Forbidden stops
    the rest, since Wisp may not give the role to anyone then. Returns how many
    members got it and whether any failed.
    """
    given = 0
    failed = False
    now = discord.utils.utcnow()
    for player in await bot.players.joined_or_talked(guild.id):
        if player.help_pings_off or player.is_banned(now):
            continue
        try:
            member = await guild.fetch_member(player.user_id)
            if holds_role(member, role) or not await _may_have_it(bot, guild, member):
                continue
            await member.add_roles(role, reason=_DID_REASON)
        except discord.NotFound:
            continue
        except discord.HTTPException as error:
            failed = True
            await bot.report_error(guild, _GIVING, error, where=where)
            if isinstance(error, discord.Forbidden):
                break
            continue
        given += 1
    return given, failed


# ---
# The help pings button
# ---


class HelpPingsButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(HELP_PINGS_ID),
):
    """The button under /wisp board that turns the presser's help pings off or on.

    It reads "Stop help pings" for a member who holds the helper role and
    "Get help pings" for one who doesn't, and is relabelled on the board after
    each press. A press goes by the role the presser holds then, not by the
    label. Its custom id is fixed, so the button keeps working after the bot
    restarts, whatever its label.
    """

    def __init__(self, holds: bool = True) -> None:
        super().__init__(
            discord.ui.Button(
                label=STOP_LABEL if holds else GET_LABEL,
                style=discord.ButtonStyle.secondary,
                custom_id=HELP_PINGS_ID,
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "HelpPingsButton":
        """Rebuild the button after a restart."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Turn the presser's help pings off or on, privately."""
        await press(interaction, "the help pings button", self._toggle)

    async def _toggle(self, interaction: discord.Interaction) -> None:
        """Flip the presser's help pings, then relabel this button on their
        board to match.
        """
        await interaction.response.defer()
        turned_on = await _flip(interaction)
        if turned_on is None:
            return
        self.item.label = STOP_LABEL if turned_on else GET_LABEL
        await interaction.edit_original_response(
            view=self.view, allowed_mentions=_NO_PING
        )
        await say_privately(interaction, _ON if turned_on else _OFF)


class CaretakerPingsButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(CARETAKER_PINGS_ID),
):
    """The on/off switch under each House post that tags the Caretakers.

    The post is shared, so its label never changes: each press flips the
    presser's own help pings, the same as the button under their board, and
    says privately which way they went. Turning them on also sends
    `caretaker_button`, so a track the button answered can feed Wisp.
    """

    def __init__(self) -> None:
        super().__init__(
            discord.ui.Button(
                label=CARETAKER_PINGS_LABEL,
                style=discord.ButtonStyle.secondary,
                custom_id=CARETAKER_PINGS_ID,
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "CaretakerPingsButton":
        """Rebuild the switch from any House post that carries it."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Flip the presser's help pings, privately."""
        await press(interaction, "the Caretaker pings switch", self._toggle)

    async def _toggle(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer()
        turned_on = await _flip(interaction)
        if turned_on is None:
            return
        await say_privately(interaction, _ON if turned_on else _OFF)
        if turned_on:
            bot_of(interaction).dispatch("caretaker_button", interaction)


async def _flip(interaction: discord.Interaction) -> bool | None:
    """Turn help pings off for a presser who holds the helper role, on for one
    who doesn't, and return whether they are on now.

    The role changes first, so a failed change records nothing. With no
    helper role, or for a presser who may not have it, the presser is
    told why privately and this returns None.
    """
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    member = interaction.user
    guild = interaction.guild
    role = helper_role(guild, await bot.settings.get(guild_id))
    if guild is None or role is None or not isinstance(member, discord.Member):
        await say_privately(interaction, _NO_ROLE)
        return None
    turning_on = not holds_role(member, role)
    if turning_on and not await _may_have_it(bot, guild, member):
        feeding = any_role(await bot.settings.roles(guild_id), FEEDING_ROLES_SHOWN)
        await say_privately(interaction, _MAY_NOT.format(roles=feeding))
        return None
    if turning_on:
        await member.add_roles(role, reason=_ON_REASON)
    else:
        await member.remove_roles(role, reason=_OFF_REASON)
    await bot.players.set_help_pings_off(guild_id, member.id, not turning_on)
    return turning_on


# ---
# Staff commands
# ---


@commands.group(
    name="helperrole",
    invoke_without_command=True,
    case_insensitive=True,
    usage="@role | off",
)
async def helperrole(ctx: StaffContext, role: discord.Role) -> None:
    """Make `role` the helper role and give it to everyone who earned it.

    That is every member with a role that can feed Wisp who ever did something
    with him.
    @everyone is refused, since pinging it pings the whole server. The answer
    warns when Discord won't let Wisp ping the role, so staff can fix it.
    """
    if role.is_default():
        await reply(ctx, _NOT_EVERYONE)
        return
    guild = guild_of(ctx)
    await ctx.bot.settings.update(guild.id, helper_role_id=role.id)
    given, failed = await give_to_everyone_so_far(ctx.bot, guild, role, ctx.channel)
    lines = [
        f"♪ {role.mention} is WiSP's helper role now. His mess, tantrum, "
        "lights off, lonely and new episode posts in his House ping it.",
        "・Members with a role that can feed WiSP get it when they do anything "
        f"with him. Given to {given} just now",
        *await _ping_warning(ctx, role),
    ]
    if failed:
        lines.append(_CANNOT_GIVE.format(role=role.mention))
    await reply(ctx, "\n".join(lines))


async def _ping_warning(ctx: StaffContext, role: discord.Role) -> list[str]:
    """The warning when Wisp's House posts can't ping `role`, else nothing."""
    guild = guild_of(ctx)
    house_id = (await ctx.bot.settings.get(guild.id)).house_channel_id
    house = None if house_id is None else guild.get_channel(house_id)
    return cannot_ping_line(role, house, guild.me)


@helperrole.command(name="off")
async def helperrole_off(ctx: StaffContext) -> None:
    """Clear the helper role, so the House posts ping nobody."""
    await ctx.bot.settings.update(guild_of(ctx).id, helper_role_id=None)
    await reply(ctx, "♪ WiSP has no helper role now, so his House posts ping nobody.")


@commands.command(name="caretaker", usage="[#channel] [words...]")
async def caretaker(
    ctx: StaffContext,
    channel: discord.TextChannel | discord.Thread | discord.ForumChannel | None = None,
    *,
    words: str = CARETAKER_POST,
) -> None:
    """Post the Caretaker button in `channel`, or where the command was used.

    The post says `words`, or `CARETAKER_POST` without any, and pings nobody.
    It can be posted in as many places as staff like. Nothing is posted in a
    forum itself (only in one of its posts), for words too long for one
    message, or while there is no helper role Wisp can give. The command
    message is deleted after a post; a failed delete is only logged. Staff are
    warned when Wisp can't ping the role.
    """
    if isinstance(channel, discord.ForumChannel):
        await reply(
            ctx, f"{usage_line(caretaker)} ・ for a forum, name one of its posts"
        )
        return
    if text_length(words) > MESSAGE_LIMIT:
        await reply(
            ctx,
            f"{usage_line(caretaker)} ・ the words fit in "
            f"{MESSAGE_LIMIT:,} characters",
        )
        return
    guild = guild_of(ctx)
    role = helper_role(guild, await ctx.bot.settings.get(guild.id))
    if role is None:
        await reply(ctx, _NO_ROLE_TO_GIVE)
        return
    if not (guild.me.guild_permissions.manage_roles and role.is_assignable()):
        await reply(ctx, _BUTTON_CANNOT_GIVE.format(role=role.mention))
        return
    await (channel or ctx.channel).send(
        words, view=with_caretaker_pings(), allowed_mentions=_NO_PING
    )
    if warning := await _ping_warning(ctx, role):
        await reply(ctx, "\n".join(warning))
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        log.warning("Could not delete the !wisp caretaker message %d", ctx.message.id)


async def setup(bot: "WispBot") -> None:
    """Load the helper role commands, both help pings buttons and the listener
    that gives the role.
    """
    bot.add_command(helperrole)
    bot.add_command(caretaker)
    bot.add_dynamic_items(HelpPingsButton, CaretakerPingsButton)
    bot.add_listener(on_interaction)
