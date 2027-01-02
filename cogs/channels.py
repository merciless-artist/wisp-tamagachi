"""Channel helpers shared by the bot and its cogs."""

import contextlib
from typing import TYPE_CHECKING, Final

import discord

from db.settings import Settings

if TYPE_CHECKING:
    from app import WispBot

_NO_PING: Final = discord.AllowedMentions.none()


def in_channel(channel: object, channel_id: int | None) -> bool:
    """Whether `channel` is the channel `channel_id` or a thread or post inside it."""
    if channel_id is None:
        return False
    parent_id = channel.parent_id if isinstance(channel, discord.Thread) else None
    return channel_id in (getattr(channel, "id", None), parent_id)


def may_post_in(
    channel: discord.abc.Messageable, tracks_channel_id: int | None
) -> bool:
    """Whether Wisp may post in `channel`.

    He never posts in the track drop or a thread or post inside it, apart from
    answering a track with the Caretaker button (`cogs.feeding`). A partial
    channel cannot be placed, so it might be inside the track drop: he does not
    post there either.
    """
    return not isinstance(channel, discord.PartialMessageable) and not in_channel(
        channel, tracks_channel_id
    )


def where_of(interaction: discord.Interaction) -> discord.abc.Messageable | None:
    """The channel or thread an interaction happened in, if Wisp can post there."""
    channel = interaction.channel
    return channel if isinstance(channel, discord.abc.Messageable) else None


async def show_where_asked(
    interaction: discord.Interaction["WispBot"],
    settings: Settings,
    layout: discord.ui.LayoutView,
    name: str,
) -> None:
    """Post `layout` in the channel where a member's /wisp command asked for it.

    The interaction must already be acknowledged privately. The message pings
    nobody, and the private acknowledgement is then removed; failing to
    remove it is ignored, since the message is already out. Asked for in a
    Studio thread, which keeps to its own cards, it is shown only to the
    member. Asked for where Wisp never posts, such as the track drop, it goes
    to his House instead and the member is told "`name` is open in" the
    House; with no House it is shown only to them.
    """
    channel = where_of(interaction)
    if in_channel(channel, settings.studio_forum_id):
        await _send_privately(interaction, layout)
        return
    if channel is not None and may_post_in(channel, settings.tracks_channel_id):
        await channel.send(view=layout, allowed_mentions=_NO_PING)
        with contextlib.suppress(discord.HTTPException):
            await interaction.delete_original_response()
        return
    house = await interaction.client.house_channel(interaction.guild)
    if house is None:
        await _send_privately(interaction, layout)
        return
    await house.send(view=layout, allowed_mentions=_NO_PING)
    await interaction.followup.send(
        f"♪ {name} is open in <#{settings.house_channel_id}>.",
        ephemeral=True,
        allowed_mentions=_NO_PING,
    )


async def _send_privately(
    interaction: discord.Interaction, layout: discord.ui.LayoutView
) -> None:
    await interaction.followup.send(
        view=layout, ephemeral=True, allowed_mentions=_NO_PING
    )
