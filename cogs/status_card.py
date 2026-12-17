"""Wisp's Status post: a plain first message, then his live card.

The post's first message is one line of plain text and no picture, so the
card's own title is the post's only header (Myra's rule: one header a page,
never a picture title over the card). Under it is the card, one Components V2
message: the card in WiSP's Favorites style, then its WiSP's House button,
which jumps to the House where members type `/wisp menu` for their buttons.
The card is pinned and edited in place.
"""

from typing import TYPE_CHECKING, Final

import discord

from cogs.headers import Buttons, HeadedCard, show_headed_card
from cogs.studio import StudioError, studio_thread

if TYPE_CHECKING:
    from app import WispBot

_CARD_ATTR: Final = "status_message_id"
_LABEL: Final = "status card"
_PICTURE_KEY: Final = "status picture"
STATUS_FIRST_LINE: Final = "♪ How Wisp is doing, live. His card is just below."
_NO_PING: Final = discord.AllowedMentions.none()
_CARD: Final = HeadedCard(
    title_attr="status_title_message_id",
    card_attr=_CARD_ATTR,
    label=_LABEL,
    post=STATUS_FIRST_LINE.removeprefix("♪ "),
)


# ---
# The card's button
# ---


def status_buttons(house_link: str | None) -> Buttons:
    """The live status card's one button, WiSP's House, which jumps to
    `house_link`, where members open `/wisp menu`; before staff set a House
    the card has no button.
    """
    if house_link is None:
        return []
    return [
        [
            discord.ui.Button(
                label="WiSP's House",
                style=discord.ButtonStyle.link,
                url=house_link,
            )
        ]
    ]


# ---
# The Status post
# ---


async def show_status(
    bot: "WispBot",
    guild_id: int,
    content: str,
    rows: Buttons,
) -> None:
    """Show `content` in the Status post, with its `rows` of buttons.

    A post from before the card had a message of its own, whose first
    message is still the card, is brought over: its first message becomes the
    plain first line and the card is posted under it. A failure is
    posted in the thread, or in Wisp's House when the thread cannot be
    reached, once per streak of failures. It is never raised.
    """
    key = (guild_id, _CARD_ATTR)
    thread: discord.Thread | None = None
    try:
        thread = await studio_thread(bot, guild_id, "status_thread_id")
        card_id = (await bot.settings.get(guild_id)).status_message_id
        posted = card_id is not None and card_id != thread.id
        await _show_first_line(bot, guild_id, thread, posted)
        await show_headed_card(
            bot, guild_id, thread, content, rows, _CARD, card_id if posted else None
        )
    except (discord.DiscordException, StudioError) as error:
        if key not in bot.failing_displays:
            bot.failing_displays.add(key)
            await bot.report_error(
                bot.get_guild(guild_id), f"updating the {_LABEL}", error, where=thread
            )
    else:
        bot.failing_displays.discard(key)


async def _show_first_line(
    bot: "WispBot", guild_id: int, thread: discord.Thread, posted: bool
) -> None:
    """Make the post's first message the plain first line, with no picture.

    That takes off the Status banner older posts have, which would be a
    second header. It is edited once per process, or while the card still
    lives in it (`posted` is False). A first message that is gone is left
    alone.
    """
    key = (guild_id, _PICTURE_KEY)
    if posted and bot.shown_images.get(key) == (thread.id, ""):
        return
    try:
        await thread.get_partial_message(thread.id).edit(
            content=STATUS_FIRST_LINE,
            view=None,
            attachments=[],
            allowed_mentions=_NO_PING,
        )
    except discord.NotFound:
        return
    bot.shown_images[key] = (thread.id, "")
