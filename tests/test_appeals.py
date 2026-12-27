"""Tests for sending on appeals from the ViiBeeZ card site.

The site is a local server and Discord users are fakes; the database is real.
"""

from collections.abc import AsyncIterator
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest
import pytest_asyncio
from aiohttp import web
from aiohttp.test_utils import TestServer

import app
from cogs.appeals import Appeals, appeal_text
from db.database import Database
from db.site_key import SiteKeyRepo
from wisp.text import MESSAGE_LIMIT, text_length

READER_ID = 5
APPEAL = {"id": 1, "user_id": "9", "username": "sad_*fan*", "words": "It was a mistake"}


class Site:
    """The card site's side: what is waiting, and what WiSP said about it."""

    def __init__(self) -> None:
        self.waiting: list[dict[str, Any]] = [APPEAL]
        self.approved = True
        self.to: str | None = str(READER_ID)
        self.broken = False
        self.keys: set[str] = set()
        self.told: list[dict[str, Any]] = []

    async def appeals(self, request: web.Request) -> web.Response:
        self.keys.add(request.headers["Authorization"])
        if not self.approved:
            return web.json_response({"error": "no"}, status=403)
        return web.json_response({"to": self.to, "appeals": self.waiting})

    async def sent(self, request: web.Request) -> web.Response:
        assert request.headers["Origin"] == f"http://{request.host}"
        if self.broken:
            return web.json_response({"error": "down"}, status=500)
        said = await request.json()
        self.told.append(said)
        self.waiting = [one for one in self.waiting if one["id"] != said["id"]]
        return web.json_response({"ok": True})


@pytest.fixture
def site() -> Site:
    return Site()


@pytest.fixture
def reader() -> MagicMock:
    return MagicMock(spec=discord.User, send=AsyncMock())


@pytest_asyncio.fixture
async def desk(db: Database, site: Site, reader: MagicMock) -> AsyncIterator[Appeals]:
    routes = web.Application()
    routes.router.add_get("/api/bot/appeals", site.appeals)
    routes.router.add_post("/api/bot/appeals", site.sent)
    server = TestServer(routes)
    await server.start_server()
    bot = MagicMock(spec=app.WispBot, db=db, fetch_user=AsyncMock(return_value=reader))
    bot.get_user.return_value = None
    cog = Appeals(bot, str(server.make_url("")).rstrip("/"))
    try:
        yield cog
    finally:
        await cog.cog_unload()
        await server.close()


def refused(kind: type[discord.HTTPException], status: int) -> discord.HTTPException:
    return kind(MagicMock(status=status, reason="no"), "no")


async def test_an_appeal_is_sent_on_once(
    desk: Appeals, site: Site, reader: MagicMock
) -> None:
    await desk.run()
    await desk.run()

    reader.send.assert_awaited_once()
    text = reader.send.await_args.args[0]
    assert "sad\\_\\*fan\\*" in text
    assert "<@9>" in text
    assert text.endswith(">>> It was a mistake")
    assert site.told == [{"id": 1, "sent": True}]


async def test_the_key_is_kept(desk: Appeals, site: Site, db: Database) -> None:
    await desk.run()
    key = await SiteKeyRepo(db).get()

    assert len(key) == 64
    assert key == await SiteKeyRepo(db).get()
    assert site.keys == {f"Bearer {key}"}


async def test_nothing_is_sent_until_the_site_approves(
    desk: Appeals, site: Site, reader: MagicMock
) -> None:
    site.approved = False
    await desk.run()
    site.approved, site.to = True, None
    await desk.run()

    reader.send.assert_not_awaited()
    assert site.told == []


@pytest.mark.parametrize(
    "error", [refused(discord.Forbidden, 403), refused(discord.NotFound, 404)]
)
async def test_a_closed_door_is_told_to_the_site(
    desk: Appeals, site: Site, reader: MagicMock, error: discord.HTTPException
) -> None:
    reader.send.side_effect = error
    await desk.run()

    assert site.told == [{"id": 1, "sent": False}]


async def test_discord_trouble_leaves_the_appeal_waiting(
    desk: Appeals, site: Site, reader: MagicMock
) -> None:
    reader.send.side_effect = [refused(discord.DiscordServerError, 500), None]
    await desk.run()
    assert site.told == []

    await desk.run()
    assert site.told == [{"id": 1, "sent": True}]


async def test_an_appeal_is_not_sent_twice_when_the_site_breaks(
    desk: Appeals, site: Site, reader: MagicMock
) -> None:
    site.broken = True
    await desk.run()
    site.broken = False
    await desk.run()

    reader.send.assert_awaited_once()
    assert site.told == [{"id": 1, "sent": True}]


def test_the_longest_appeal_fits_one_message() -> None:
    longest = {**APPEAL, "username": "_" * 32, "words": "x" * 1500}
    text = appeal_text(longest)

    assert text_length(text) <= MESSAGE_LIMIT
    assert text.endswith("x" * 1500)


def test_appeals_is_a_loaded_extension() -> None:
    assert "cogs.appeals" in app.EXTENSIONS
