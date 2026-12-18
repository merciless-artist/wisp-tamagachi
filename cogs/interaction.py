"""/wisp menu: everything a member can do with Wisp, one button each.

`/wisp menu` posts the menu right where members are talking, usually Wisp's
House: one Components V2 message of Myra's lines, each followed by its
button on a row of its own. The buttons keep their persistent custom ids,
so presses work after a restart and on menus posted long ago, and every
press is answered only to the member who pressed it.
"""

from typing import TYPE_CHECKING, Any, Final

import discord

from cogs.channels import show_where_asked
from cogs.conversation import PokeButton
from cogs.groups import require_guild, wisp
from cogs.one_header import one_header
from cogs.rhyme_duel import PlayButton
from cogs.snacks import FeedButton, ShopButton, SnackPackButton
from cogs.viibeez import ViiBeeZButton
from cogs.wisp_lunchbox import LunchboxButton

if TYPE_CHECKING:
    from app import WispBot

_VAULT_LABEL: Final = "ViiBR Vault"


# ---
# The menu
# ---


def interaction_lines() -> list[tuple[str, discord.ui.Item[Any]]]:
    """Myra's lines, in order, each with the button under it."""
    return [
        ("Feed Wisp a treat other than a music track!", FeedButton()),
        ("Poke Wisp to earn Wisp Coins!", PokeButton("Poke")),
        (
            "Visit the ViiBR Vault to buy presents and vanity roles!",
            ShopButton(_VAULT_LABEL),
        ),
        (
            "Check your Snack Pack items here or check your personal storage locker",
            SnackPackButton("Snack Pack"),
        ),
        ("Play games with Wisp!", PlayButton()),
        ("Collect and trade ViiBeeZ cards!", ViiBeeZButton()),
        (
            "Check out Wisp's Lunchbox with his favorite songs, toys and more!",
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


@wisp.command(name="menu", description="Post Wisp's buttons: feed, poke, shop, play.")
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
    await show_where_asked(interaction, settings, interaction_layout(), "Wisp's menu")


async def setup(bot: "WispBot") -> None:
    """Load the menu extension; its command joins the shared group on import."""
