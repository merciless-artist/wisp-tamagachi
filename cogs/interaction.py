"""/wisp menu: everything a member can do with Wisp, one button each.

The Everything else button on the House panel opens the same menu, only to
the member who pressed it.

`/wisp menu` posts the menu right where members are talking, usually Wisp's
House: one Components V2 message of Myra's lines, each followed by its
button on a row of its own. The buttons keep their persistent custom ids,
so presses work after a restart and on menus posted long ago, and every
press is answered only to the member who pressed it.
"""

import re
from typing import TYPE_CHECKING, Any, Final

import discord

from cogs.channels import show_where_asked
from cogs.conversation import PokeButton
from cogs.groups import require_guild, wisp
from cogs.one_header import one_header
from cogs.players import press
from cogs.rhyme_duel import PlayButton
from cogs.snacks import FeedButton, ShopButton, SnackPackButton
from cogs.speech import MENU_ID, VAULT_LABEL, menu_button
from cogs.viibeez import ViiBeeZButton
from cogs.wisp_lunchbox import LunchboxButton

if TYPE_CHECKING:
    from app import WispBot

_NO_PING: Final = discord.AllowedMentions.none()

# ---
# The menu
# ---


def interaction_lines() -> list[tuple[str, discord.ui.Item[Any]]]:
    """Myra's lines, in order, each with the button under it."""
    return [
        ("Feed WiSP a treat other than a music track!", FeedButton()),
        ("Poke WiSP to earn WiSP Coins!", PokeButton("Poke")),
        (
            "Visit the ViiBR Vault to buy presents and vanity roles!",
            ShopButton(VAULT_LABEL),
        ),
        (
            "Check your Snack Pack items here or check your personal storage locker",
            SnackPackButton("Snack Pack"),
        ),
        ("Play games with WiSP!", PlayButton()),
        ("Collect and trade ViiBeeZ cards!", ViiBeeZButton()),
        (
            "Check out WiSP's Lunchbox with his favorite songs, toys and more!",
            LunchboxButton(),
        ),
    ]


def interaction_layout() -> discord.ui.LayoutView:
    """The menu: each of Myra's lines, then its button on a row of its own."""
    layout = discord.ui.LayoutView(timeout=None)
    for text, button in interaction_lines():
        layout.add_item(discord.ui.TextDisplay(text))
        layout.add_item(discord.ui.ActionRow(button))
    return one_header(layout)


# ---
# The command
# ---


@wisp.command(name="menu", description="Post WiSP's buttons: feed, poke, shop, play.")
async def wisp_menu(interaction: discord.Interaction["WispBot"]) -> None:
    """Post the menu in the channel where it was asked for. Anyone may use it.

    It pings nobody. The interaction is acknowledged privately first, so a
    failure tells only the member; where it goes is `show_where_asked`'s
    rule (only to the member in the Studio, to the House from where Wisp
    never posts).
    """
    guild_id = require_guild(interaction)
    await interaction.response.defer(ephemeral=True)
    settings = await interaction.client.settings.get(guild_id)
    await show_where_asked(interaction, settings, interaction_layout(), "WiSP's menu")


# ---
# The Everything else button
# ---


async def _open_menu(interaction: discord.Interaction) -> None:
    """Show the presser the whole menu, privately.

    It is a follow-up sent with `wait`, so discord.py files its view under the
    menu's own message id. Filed under the shared key a direct answer gets, its
    timeout could unregister the persistent buttons for everyone.
    """
    await interaction.response.defer(ephemeral=True, thinking=True)
    await interaction.followup.send(
        view=interaction_layout(),
        ephemeral=True,
        allowed_mentions=_NO_PING,
        wait=True,
    )


class MenuButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(MENU_ID),
):
    """The Everything else button, which shows its presser the whole menu.

    Its custom id is fixed, so the button keeps working after the bot restarts.
    """

    def __init__(self) -> None:
        super().__init__(menu_button())

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "MenuButton":
        """Rebuild the button after a restart."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Show the menu privately."""
        await press(interaction, "the Everything else button", _open_menu)


async def setup(bot: "WispBot") -> None:
    """Register the Everything else button so it works after a restart.

    The command joins the shared group on import.
    """
    bot.add_dynamic_items(MenuButton)
