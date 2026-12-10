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
from cogs.rhyme_duel import PlayButton
from cogs.snacks import FeedButton, ShopButton, SnackPackButton
from cogs.studio import post_url
from cogs.wisp_lunchbox import LunchboxButton

if TYPE_CHECKING:
    from app import WispBot

_VAULT_LABEL: Final = "ViiBR Vault"


# ---
# The menu
# ---


def interaction_lines(vault_link: str | None) -> list[tuple[str, discord.ui.Item[Any]]]:
    """Myra's lines, in order, each with the button under it.

    ViiBR Vault jumps to `vault_link`, the ViiBR Vault post; before there is
    one it opens the Vault privately.
    """
    vault: discord.ui.Item[Any] = (
        ShopButton(_VAULT_LABEL)
        if vault_link is None
        else discord.ui.Button(
            label=_VAULT_LABEL, style=discord.ButtonStyle.link, url=vault_link
        )
    )
    return [
        ("Feed Wisp a treat other than a music track!", FeedButton()),
        ("Poke Wisp to earn engagement points and Wisp Coins!", PokeButton("Poke")),
        ("Visit the ViiBR Vault to buy presents and vanity roles!", vault),
        (
            "Check your Snack Pack items here or check your personal storage locker",
            SnackPackButton("Snack Pack"),
        ),
        ("Play games with Wisp!", PlayButton()),
        (
            "Check out Wisp's Lunchbox with his favorite songs, toys and more!",
            LunchboxButton(),
        ),
    ]


def interaction_layout(vault_link: str | None) -> discord.ui.LayoutView:
    """The menu: each of Myra's lines, then its button on a row of its own."""
    layout = discord.ui.LayoutView(timeout=None)
    for text, button in interaction_lines(vault_link):
        layout.add_item(discord.ui.TextDisplay(text))
        layout.add_item(discord.ui.ActionRow(button))
    return layout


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
    layout = interaction_layout(post_url(guild_id, settings.shop_thread_id))
    await show_where_asked(interaction, settings, layout, "Wisp's menu")


async def setup(bot: "WispBot") -> None:
    """Load the menu extension; its command joins the shared group on import."""
