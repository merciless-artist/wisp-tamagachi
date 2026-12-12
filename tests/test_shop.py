"""Tests for the ViiBR Vault post: Myra's shelf pictures, with nothing to press.

Discord objects are fakes; the settings are the real ones.
"""

from collections.abc import Iterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

import app
from cogs import shop
from cogs.boards import board_for
from cogs.shop import SHELVES, ensure_shelves
from cogs.studio import VAULT_WINDOW, post_url
from db.database import Database
from db.settings import Settings, SettingsRepo

GUILD_ID = 100
SHOP_ID = 60
NO_PING = discord.AllowedMentions.none().to_dict()

# ---
# Fakes
# ---


class FakeShop:
    """The ViiBR Vault post, which keeps what is sent, edited and deleted."""

    def __init__(self) -> None:
        self.thread = MagicMock(spec=discord.Thread)
        self.thread.id = SHOP_ID
        self.sent: list[dict[str, Any]] = []
        self.deleted: list[int] = []
        self.edited: dict[int, str] = {}
        self.thread.send = AsyncMock(side_effect=self._send)
        self.thread.get_partial_message.side_effect = self._partial

    async def _send(self, **kwargs: Any) -> MagicMock:
        self.sent.append(kwargs)
        return MagicMock(spec=discord.Message, id=9000 + len(self.sent))

    def _partial(self, message_id: int) -> MagicMock:
        message = MagicMock(spec=discord.PartialMessage)

        async def delete() -> None:
            self.deleted.append(message_id)

        async def edit(*, content: str, allowed_mentions: Any) -> None:
            assert allowed_mentions.to_dict() == NO_PING
            self.edited[message_id] = content

        message.delete = AsyncMock(side_effect=delete)
        message.edit = AsyncMock(side_effect=edit)
        return message


@pytest.fixture
def shop_server(monkeypatch: pytest.MonkeyPatch) -> FakeShop:
    server = FakeShop()

    async def thread(_bot: app.WispBot, _guild_id: int, attr: str) -> MagicMock:
        assert attr == "shop_thread_id"
        return server.thread

    monkeypatch.setattr(shop, "studio_thread", thread)
    return server


@pytest.fixture
def bot(db: Database, monkeypatch: pytest.MonkeyPatch) -> Iterator[app.WispBot]:
    wisp_bot = app.WispBot()
    wisp_bot.settings = SettingsRepo(db)
    wisp_bot.report_error = AsyncMock()  # type: ignore[method-assign]
    monkeypatch.setattr(wisp_bot, "get_guild", lambda _id: MagicMock())
    yield wisp_bot


# ---
# The shelves
# ---


async def test_the_pictures_are_posted_in_order_once_with_nothing_to_press(
    bot: app.WispBot, shop_server: FakeShop
) -> None:
    await bot.settings.update(GUILD_ID, shop_thread_id=SHOP_ID)

    await ensure_shelves(bot, GUILD_ID)
    await ensure_shelves(bot, GUILD_ID)

    assert [post["file"].filename for post in shop_server.sent] == [
        "VV_Snacks.gif",
        "VV_Tamas-tech.gif",
        "VV_Dolls-Books.png",
        "VV_VanityRoles.png",
    ]
    for post in shop_server.sent:
        assert "view" not in post
        assert post["file"].fp.closed
        assert post["allowed_mentions"].to_dict() == NO_PING
    settings = await bot.settings.get(GUILD_ID)
    assert settings.shop_message_ids == (9001, 9002, 9003, 9004)
    assert shop_server.deleted == []
    assert shop_server.edited == {SHOP_ID: VAULT_WINDOW}


@pytest.mark.parametrize("stored", [(11, 12), (11, 12, 13, 14, 15)])
async def test_a_post_with_other_shelves_is_posted_again(
    bot: app.WispBot, shop_server: FakeShop, stored: tuple[int, ...]
) -> None:
    """A post that stopped part way, or the five shelves that had menus."""
    await bot.settings.update(GUILD_ID, shop_thread_id=SHOP_ID, shop_message_ids=stored)

    await ensure_shelves(bot, GUILD_ID)

    assert tuple(shop_server.deleted) == stored
    assert len(shop_server.sent) == len(SHELVES)
    assert (await bot.settings.get(GUILD_ID)).shop_message_ids == (
        9001,
        9002,
        9003,
        9004,
    )


async def test_no_vault_post_means_no_shelves(
    bot: app.WispBot, shop_server: FakeShop
) -> None:
    await ensure_shelves(bot, GUILD_ID)

    assert shop_server.sent == []


async def test_a_failed_shelf_is_reported_once_and_tried_again(
    bot: app.WispBot, shop_server: FakeShop
) -> None:
    await bot.settings.update(GUILD_ID, shop_thread_id=SHOP_ID)
    shop_server.thread.send.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Permissions"
    )

    await ensure_shelves(bot, GUILD_ID)
    await ensure_shelves(bot, GUILD_ID)

    report = bot.report_error
    assert isinstance(report, AsyncMock)
    report.assert_awaited_once()
    call = report.await_args
    assert call is not None
    assert call.args[1] == "posting the ViiBR Vault shelves"
    assert shop_server.thread.send.await_count == 2


def test_the_post_says_where_to_shop() -> None:
    assert "press ViiBR Vault in `/wisp menu`" in VAULT_WINDOW


# ---
# The post
# ---


def test_a_posts_link() -> None:
    assert post_url(GUILD_ID, None) is None
    assert post_url(GUILD_ID, SHOP_ID) == (
        f"https://discord.com/channels/{GUILD_ID}/{SHOP_ID}"
    )


def test_chat_in_the_vault_post_is_cleared() -> None:
    board = board_for(Settings(shop_thread_id=SHOP_ID), SHOP_ID)

    assert board is not None
    assert (board.title, board.purpose) == ("ViiBR Vault", "window shopping")
