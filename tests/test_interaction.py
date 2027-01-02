"""Tests for /wisp menu: Myra's lines, each with its button.

Discord objects are fakes; the settings repository is the real one.
"""

from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

import app
from cogs import interaction as interaction_cog
from cogs.conversation import PokeButton
from cogs.interaction import MenuButton, interaction_layout, interaction_lines
from cogs.rhyme_duel import PlayButton
from cogs.snacks import FeedButton, ShopButton, SnackPackButton
from cogs.viibeez import ViiBeeZButton
from cogs.wisp_lunchbox import LunchboxButton
from db.database import Database
from db.settings import SettingsRepo

GUILD_ID = 100
FORUM_ID = 10
HOUSE_ID = 20
TRACKS_ID = 40
LOUNGE_ID = 50
SHOP_ID = 60
VAULT_LINK = f"https://discord.com/channels/{GUILD_ID}/{SHOP_ID}"
NO_PING = discord.AllowedMentions.none().to_dict()
LINES = [
    "Feed WiSP a treat other than a music track!",
    "Poke WiSP to earn WiSP Coins!",
    "Visit the ViiBR Vault to buy presents and vanity roles!",
    "Check your Snack Pack items here or check your personal storage locker",
    "Play games with WiSP!",
    "Collect and trade ViiBeeZ cards!",
    "Check out WiSP's Lunchbox with his favorite songs, toys and more!",
]

# ---
# Fakes
# ---


@pytest.fixture
def house() -> MagicMock:
    channel = MagicMock(spec=discord.TextChannel)
    channel.send = AsyncMock()
    return channel


@pytest.fixture
async def bot(
    db: Database, house: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[app.WispBot]:
    wisp_bot = app.WispBot()
    wisp_bot.settings = SettingsRepo(db)
    await wisp_bot.settings.update(
        GUILD_ID,
        house_channel_id=HOUSE_ID,
        studio_forum_id=FORUM_ID,
        tracks_channel_id=TRACKS_ID,
        shop_thread_id=SHOP_ID,
    )

    async def house_channel(_guild: object) -> MagicMock:
        return house

    monkeypatch.setattr(wisp_bot, "house_channel", house_channel)
    yield wisp_bot


def make_interaction(bot: app.WispBot, channel_id: int = LOUNGE_ID) -> MagicMock:
    """An interaction in the channel `channel_id` of the server."""
    interaction = MagicMock(spec=discord.Interaction)
    interaction.client = bot
    interaction.guild = MagicMock(spec=discord.Guild)
    interaction.guild_id = GUILD_ID
    interaction.channel = MagicMock(spec=discord.TextChannel)
    interaction.channel.id = channel_id
    interaction.channel.send = AsyncMock()
    interaction.delete_original_response = AsyncMock()
    interaction.response = MagicMock()
    interaction.response.defer = AsyncMock()
    interaction.followup = MagicMock()
    interaction.followup.send = AsyncMock()
    return interaction


async def open_menu(interaction: MagicMock) -> None:
    command: Any = interaction_cog.wisp_menu
    await command.callback(interaction)


def sent_menu(call: Any) -> discord.ui.LayoutView:
    """The menu one send posted, pinging nobody."""
    assert "content" not in call.kwargs and call.args == ()
    assert call.kwargs["allowed_mentions"].to_dict() == NO_PING
    view = call.kwargs["view"]
    assert isinstance(view, discord.ui.LayoutView)
    return view


def card_parts(view: discord.ui.LayoutView) -> list[tuple[str, discord.ui.Item[Any]]]:
    """The card's text displays, each paired with the one button on the row after it."""
    children = list(view.children)
    parts = []
    for text, row in zip(children[::2], children[1::2], strict=True):
        assert isinstance(text, discord.ui.TextDisplay)
        assert isinstance(row, discord.ui.ActionRow)
        (button,) = row.children
        parts.append((text.content, button))
    return parts


def label(button: discord.ui.Item[Any]) -> str | None:
    shown = button.item if isinstance(button, discord.ui.DynamicItem) else button
    assert isinstance(shown, discord.ui.Button)
    return shown.label


# ---
# The card
# ---


async def test_each_line_is_followed_by_its_persistent_button() -> None:
    parts = card_parts(interaction_layout())

    assert [text for text, _ in parts] == LINES
    assert [
        (type(button), label(button), button.item.custom_id)
        for _, button in parts
        if isinstance(button, discord.ui.DynamicItem)
    ] == [
        (FeedButton, "Feed WiSP", "wisp:feed"),
        (PokeButton, "Poke", "wisp:poke"),
        (ShopButton, "ViiBR Vault", "wisp:vault"),
        (SnackPackButton, "Snack Pack", "wisp:snackpack"),
        (PlayButton, "Games", "wisp:play"),
        (ViiBeeZButton, "ViiBeeZ", "wisp:cards"),
        (LunchboxButton, "Lunchbox", "wisp:lunchbox"),
    ]
    assert interaction_layout().timeout is None


async def test_everything_else_opens_the_menu_only_to_the_presser(
    bot: app.WispBot,
) -> None:
    interaction = make_interaction(bot)

    await MenuButton().callback(interaction)

    call = interaction.followup.send.await_args
    assert call.kwargs["ephemeral"] is True
    assert call.kwargs["wait"] is True
    assert [text for text, _ in card_parts(sent_menu(call))] == LINES
    interaction.channel.send.assert_not_awaited()


async def test_the_lines_match_the_card() -> None:
    lines = interaction_lines()
    parts = card_parts(interaction_layout())

    assert [(text, label(button)) for text, button in lines] == [
        (text, label(button)) for text, button in parts
    ]


# ---
# /wisp menu
# ---


async def test_the_menu_is_posted_publicly_where_it_was_asked_for(
    bot: app.WispBot, house: MagicMock
) -> None:
    interaction = make_interaction(bot)

    await open_menu(interaction)

    interaction.response.defer.assert_awaited_once_with(ephemeral=True)
    (post,) = interaction.channel.send.await_args_list
    assert [text for text, _ in card_parts(sent_menu(post))] == LINES
    interaction.delete_original_response.assert_awaited_once_with()
    interaction.followup.send.assert_not_awaited()
    house.send.assert_not_awaited()


async def test_asked_for_in_the_track_drop_it_goes_to_the_house(
    bot: app.WispBot, house: MagicMock
) -> None:
    interaction = make_interaction(bot, TRACKS_ID)

    await open_menu(interaction)

    interaction.channel.send.assert_not_awaited()
    (post,) = house.send.await_args_list
    sent_menu(post)
    told = interaction.followup.send.await_args
    assert told.args == (f"♪ WiSP's menu is open in <#{HOUSE_ID}>.",)
    assert told.kwargs["ephemeral"] is True


async def test_asked_for_in_a_studio_thread_it_is_shown_privately(
    bot: app.WispBot, house: MagicMock
) -> None:
    interaction = make_interaction(bot)
    interaction.channel = MagicMock(spec=discord.Thread)
    interaction.channel.id = 98
    interaction.channel.parent_id = FORUM_ID
    interaction.channel.send = AsyncMock()

    await open_menu(interaction)

    interaction.channel.send.assert_not_awaited()
    house.send.assert_not_awaited()
    (call,) = interaction.followup.send.await_args_list
    assert call.kwargs["ephemeral"] is True
    sent_menu(call)
    interaction.delete_original_response.assert_not_awaited()


async def test_the_menu_is_a_member_command_of_the_wisp_group() -> None:
    command: Any = interaction_cog.wisp_menu
    assert (command.parent.name, command.name) == ("wisp", "menu")
