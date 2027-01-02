"""Private menus: the Vault's pages and the snack menu.

A menu lives only in the memory of the bot that sent it. It never times out
(`Lasting`), and the custom id of everything in it carries this run's token.
After a restart the old menu still shows; `ClosedMenu` and `ClosedPage` catch
a press on its selects and its buttons and offer a button that opens the menu
again. A press on a menu this run sent goes to the menu itself: discord.py
offers every press to the dynamic items as well as to the live view, so they
turn away this run's token and each press is answered once.
"""

import re
import secrets
from typing import Any, Final

import discord

from cogs.speech import CARDS_ID, FEED_ID, VAULT_ID, house_view

RUN: Final = secrets.token_hex(4)
CLOSED: Final = "♪ This menu closed when WiSP restarted."
_REOPENS: Final = {"feed": FEED_ID, "viibeezpack": CARDS_ID}
"""The button that opens each slot's menu; every other slot is the Vault's."""


class Lasting:
    """Makes a menu view never time out, whatever a send sets.

    discord.py gives a private follow-up's view 15 minutes when it has none;
    this timeout stays None, so the menu lasts until the bot restarts.
    """

    @property
    def timeout(self) -> float | None:
        """Always None: the menu never times out."""
        return None

    @timeout.setter
    def timeout(self, value: float | None) -> None:
        """Ignore the timeout a send would set."""


def menu_id(slot: str, run: str = RUN) -> str:
    """The custom id of `run`'s `slot` select, such as "snacks"."""
    return f"wisp:menu:{run}:{slot}"


def page_id(slot: str, run: str = RUN) -> str:
    """The custom id of `run`'s `slot` button, such as "merch"."""
    return f"wisp:page:{run}:{slot}"


async def _say_closed(interaction: discord.Interaction, slot: str) -> None:
    """Tell the member `slot`'s menu closed, with a button that opens it again."""
    again = discord.ui.Button[discord.ui.View](
        label="Open it again",
        style=discord.ButtonStyle.primary,
        custom_id=_REOPENS.get(slot, VAULT_ID),
    )
    await interaction.response.defer(ephemeral=True, thinking=True)
    await interaction.followup.send(
        CLOSED, view=house_view(again), ephemeral=True, wait=True
    )


class ClosedMenu(
    discord.ui.DynamicItem[discord.ui.Select[Any]],
    template=re.compile(r"wisp:menu:(?P<run>[0-9a-f]{8}):(?P<slot>[a-z]+)"),
):
    """A select of a menu sent before Wisp last restarted.

    It answers the press privately, so the member is never shown "This
    interaction failed". A select of a menu sent since the restart is left to
    that menu.
    """

    def __init__(self, slot: str, run: str) -> None:
        super().__init__(discord.ui.Select(custom_id=menu_id(slot, run)))
        self.slot = slot
        self.run = run

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[Any],
        match: re.Match[str],
        /,
    ) -> "ClosedMenu":
        """Rebuild the select a press reached."""
        return cls(match["slot"], match["run"])

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        """Only a menu from an earlier run is closed; this run's menus answer."""
        return self.run != RUN

    async def callback(self, interaction: discord.Interaction) -> None:
        """Tell the member the menu closed and offer to open it again."""
        await _say_closed(interaction, self.slot)


class ClosedPage(
    discord.ui.DynamicItem[discord.ui.Button[Any]],
    template=re.compile(r"wisp:page:(?P<run>[0-9a-f]{8}):(?P<slot>[a-z]+)"),
):
    """A page button of a Vault opened before Wisp last restarted.

    It answers as `ClosedMenu` does.
    """

    def __init__(self, slot: str, run: str) -> None:
        super().__init__(discord.ui.Button(custom_id=page_id(slot, run)))
        self.slot = slot
        self.run = run

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[Any],
        match: re.Match[str],
        /,
    ) -> "ClosedPage":
        """Rebuild the button a press reached."""
        return cls(match["slot"], match["run"])

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        """Only a page from an earlier run is closed; this run's pages answer."""
        return self.run != RUN

    async def callback(self, interaction: discord.Interaction) -> None:
        """Tell the member the menu closed and offer to open it again."""
        await _say_closed(interaction, self.slot)
