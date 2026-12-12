"""The ViiBR Vault post: Myra's shelf pictures in the Studio, to look at.

The post's first message shows Myra's ViiBR Vault banner and says where to
shop. Under it comes one message per shelf picture. Nothing is sold here: the
shop is the private Vault (`cogs.snacks`), opened from `/wisp menu`.
"""

import contextlib
from typing import TYPE_CHECKING, Final

import discord

from cogs.assets import ASSETS_DIR
from cogs.players import EXPECTED_FAILURES
from cogs.studio import VAULT_WINDOW, StudioError, studio_thread

if TYPE_CHECKING:
    from app import WispBot

_NO_PING: Final = discord.AllowedMentions.none()
_SHELF_DIR: Final = ASSETS_DIR / "gifts" / "VV_Store"
_LABEL: Final = "ViiBR Vault shelves"

SHELVES: Final = (
    "VV_Snacks.gif",
    "VV_Tamas-tech.gif",
    "VV_Dolls-Books.png",
    "VV_VanityRoles.png",
)
"""The shelf pictures in ASSETS/gifts/VV_Store, in the order they are posted."""


async def _post_shelves(bot: "WispBot", guild_id: int, thread: discord.Thread) -> None:
    """Delete the stored shelves, then post every picture in order and store them.

    The post's first message is brought up to date too, for a post made when
    the shelves had menus. What was posted is stored even when posting stops
    part way, so the next try deletes it first.
    """
    with contextlib.suppress(discord.NotFound):
        await thread.get_partial_message(thread.id).edit(
            content=VAULT_WINDOW, allowed_mentions=_NO_PING
        )
    settings = await bot.settings.get(guild_id)
    for message_id in settings.shop_message_ids or ():
        with contextlib.suppress(discord.NotFound):
            await thread.get_partial_message(message_id).delete()
    posted: list[int] = []
    try:
        for shelf in SHELVES:
            picture = discord.File(_SHELF_DIR / shelf)
            try:
                message = await thread.send(file=picture, allowed_mentions=_NO_PING)
            finally:
                picture.close()
            posted.append(message.id)
    finally:
        await bot.settings.update(guild_id, shop_message_ids=tuple(posted))


async def ensure_shelves(bot: "WispBot", guild_id: int) -> None:
    """Post the ViiBR Vault's shelves when its post does not have them all.

    Once the Studio is set up, a guild without a stored shelf per shelf gets
    them posted again: a new post, a release with other shelves, or a post
    that stopped part way. A failure is posted in the Vault post, or in
    Wisp's House when it cannot be reached, once per streak of failures; it
    is never raised.
    """
    settings = await bot.settings.get(guild_id)
    if settings.shop_thread_id is None:
        return
    if len(settings.shop_message_ids or ()) == len(SHELVES):
        return
    key = (guild_id, _LABEL)
    thread: discord.Thread | None = None
    try:
        thread = await studio_thread(bot, guild_id, "shop_thread_id")
        await _post_shelves(bot, guild_id, thread)
    except (*EXPECTED_FAILURES, StudioError, OSError) as error:
        if key not in bot.failing_displays:
            bot.failing_displays.add(key)
            await bot.report_error(
                bot.get_guild(guild_id), f"posting the {_LABEL}", error, where=thread
            )
    else:
        bot.failing_displays.discard(key)
