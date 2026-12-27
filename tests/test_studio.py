"""Tests for the Studio setup and staff commands, run against fake Discord objects."""

import asyncio
import hashlib
import io
import re
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest import mock
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest
from discord import app_commands
from discord.ext import commands

import app
from cogs import faq, feeding, groups, pictures, studio
from cogs.assets import ASSETS_DIR as REAL_ASSETS_DIR
from cogs.speech import FEED_ID, PLAY_ID, POKE_ID, VAULT_ID, poke_view
from cogs.studio import (
    HOUSE_PANEL,
    StudioError,
    ensure_studio,
    missing_house_permissions,
    rules_text,
    studio_thread,
)
from db.badges import BadgeRepo
from db.database import Database
from db.lives import LifeRepo
from db.moody import MoodyRepo
from db.players import PlayerRepo
from db.settings import SettingsRepo
from db.story import LifeStoryRepo
from wisp import chores, rules
from wisp.life import new_egg
from wisp.links import TrackKind
from wisp.text import MESSAGE_LIMIT, SEPARATOR, frame_of, text_length, timestamp

# A day after daylight saving ended: Pacific is UTC-8.
RULES_DAY = date(2026, 11, 2)
GUILD_ID = 100
FORUM_ID = 10
OTHER_FORUM_ID = 11
HOUSE_ID = 20
TRACKS_ID = 30
COMMAND_CHANNEL_ID = 40

STATUS = "☀️ | STATUS (ʜᴇᴀʟᴛʜ | ᴡᴇʟʟʙᴇɪɴɢ | ʟɪꜰᴇ ꜱᴛᴀɢᴇ)"
MEALTIME = "🧡 | MEALTIME (ᴡʜᴀᴛ ᴡiꜱᴘ ᴀᴛᴇ)"
VAULT = "🏆 | LEADERBOARD (ᴡʜᴏ ɪꜱ ᴡɪɴɴɪɴɢ)"
HALL = "🌟 | HALL OF FAME (ᴀʟʟ ᴛɪᴍᴇ ʟᴇɢᴇɴᴅꜱ)"
OLD_VAULT = "🔒| The ViiBR Vault"
JAM = "⚡｜JAM SPACE (ᴡiꜱᴘ'ꜱ ᴍᴜꜱɪᴄ)"
FAQ = "📙｜WiSP FAQ (ʀᴜʟᴇꜱ | ɪɴꜰᴏ)"
SHOP = "🛍️ | ViiBR VAULT (ꜱʜᴏᴘ ꜰᴏʀ ᴛᴏʏꜱ | ꜱɴᴀᴄᴋꜱ | ᴇɴᴛᴇʀᴛᴀɪɴᴍᴇɴᴛ)"
INTERACTION = "🕹️ | INTERACT (ᴘᴏᴋᴇ | ᴘʟᴀʏ | ꜱɴᴀᴄᴋꜱ | ʟᴜɴᴄʜʙᴏx)"
GALLERY = "🎨 | GALLERY (ᴡiꜱᴘ'ꜱ ᴅʀᴀᴡɪɴɢꜱ)"
THREAD_NAMES = (STATUS, MEALTIME, VAULT, HALL, JAM, GALLERY, FAQ, SHOP)
THREAD_TITLES = (
    "Status",
    "Mealtime",
    "Leaderboard",
    "Hall of Fame",
    "Jam Space",
    "Gallery",
    "WiSP FAQ",
    "ViiBR Vault",
)
OLD_NAMES = (
    "Status",
    "Mealtime",
    OLD_VAULT,
    "Hall of Fame",
    "The Jam Space",
    "Gallery",
    "How WiSP Works",
    "Shop",
)
BANNERS = {
    MEALTIME: "wisp-studio-rooms/mealtime.png",
    JAM: "wisp-studio-rooms/jamspace.png",
    GALLERY: "wisp-studio-rooms/gallery.png",
    FAQ: "wisp-studio-rooms/faq.png",
}
STAND_IN_DIGEST = hashlib.sha256(b"png").hexdigest()[:8]
"""The stand-in banners are all the bytes b"png", so they share one digest."""
UPLOADED = {
    name: relative.removesuffix(".png").replace("/", "_") + f"_{STAND_IN_DIGEST}.png"
    for name, relative in BANNERS.items()
}
"""Each post's banner as Discord names it. The Status, Leaderboard, Hall of
Fame and ViiBR Vault posts have none: their banners spelled out the card's
title, a second header."""
FAQ_PICTURES = (
    "00_how_wisp_works_1.png",
    "01_basics_1.png",
    "01_basics_2.png",
    "01_basics_3.png",
    "01_basics_4.png",
    "02_feeding_1.png",
    "02_feeding_2.png",
    "02_feeding_3.png",
    "02_feeding_4.png",
    "03_vault_1.png",
    "03_vault_2.png",
    "03_vault_3.png",
    "03_vault_4.png",
    "03_vault_5.png",
    "04_lunchbox_1.png",
    "04_lunchbox_2.png",
    "04_lunchbox_3.png",
    "05_bond_1.png",
    "05_bond_2.png",
    "05_bond_3.png",
    "06_growing_1.png",
    "06_growing_2.png",
    "06_growing_3.png",
    "06_growing_4.png",
    "07_chores_1.png",
    "07_chores_2.png",
    "07_chores_3.png",
    "07_chores_4.png",
    "07_chores_5.png",
    "07_chores_6.png",
    "08_talking_1.png",
    "08_talking_2.png",
    "08_talking_3.png",
    "08_talking_4.png",
    "08_talking_5.png",
    "08_talking_6.png",
    "08_talking_7.png",
    "09_games_1.png",
    "09_games_2.png",
    "09_games_3.png",
    "09_games_4.png",
    "09_games_5.png",
    "09_games_6.png",
    "09_games_7.png",
    "10_cards_1.png",
    "10_cards_2.png",
    "10_cards_3.png",
    "10_cards_4.png",
    "11_ending_1.png",
    "11_ending_2.png",
    "11_ending_3.png",
    "12_fair_1.png",
    "12_fair_2.png",
)
FAQ_SECTION_SIZES = (1, 4, 4, 5, 3, 3, 4, 6, 7, 7, 4, 3, 2)
OLD_FAQ_PICTURES = (
    "00_how_wisp_works.png",
    "01_the_basics.png",
    "02_feeding_him.png",
    "03_vault_and_snack_pack.png",
    "04_lunchbox_and_gifts.png",
    "05_your_bond.png",
    "06_growing_up.png",
    "07_talking_to_him.png",
    "08_games.png",
    "09_end_of_a_life.png",
    "10_fair_play.png",
)
FAQ_TITLES = (
    "How WiSP Works",
    "The Basics",
    "Feeding Him",
    "The ViiBR Vault and Your Snack Pack",
    "WiSP's Lunchbox and Gifts",
    "Your Bond",
    "Growing Up",
    "Chores, Colds and Medicine",
    "Talking to Him",
    "Games",
    "ViiBeeZ Cards",
    "The End of a Life",
    "Fair Play",
)
EMOJI = "[🀀-🿿☀-♩♫-➿️]"
NO_PING = discord.AllowedMentions.none().to_dict()
THREAD_ATTRS = (
    "status_thread_id",
    "mealtime_thread_id",
    "vault_thread_id",
    "hall_thread_id",
    "jam_thread_id",
    "gallery_thread_id",
    "rules_thread_id",
    "shop_thread_id",
)


# ---
# Fakes
# ---


class FakeServer:
    """A guild with a Studio forum whose threads can be archived or deleted."""

    def __init__(self, forum_id: int = FORUM_ID) -> None:
        self.threads: dict[int, MagicMock] = {}
        self.messages: dict[int, MagicMock] = {}
        self.deleted: list[int] = []
        self.created_names: list[str] = []
        self._next_id = 1000
        self.house = MagicMock(spec=discord.TextChannel)
        self.house.id = HOUSE_ID
        self.house.mention = f"<#{HOUSE_ID}>"
        self.house.send = AsyncMock(side_effect=self._house_post)
        self.house.fetch_message = AsyncMock(side_effect=self._house_find)
        self.house_messages: dict[int, MagicMock] = {}
        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = GUILD_ID
        self.guild.features = []
        self.roles: dict[int, MagicMock] = {}
        self.guild.get_role.side_effect = self.roles.get
        self.guild.create_role = AsyncMock(side_effect=self._create_role)
        self.guild.get_channel.side_effect = self._get_channel
        self.guild.get_channel_or_thread.side_effect = self._get_house
        self.forum = self.make_forum(forum_id)
        self.forums = {forum_id: self.forum}

    def _create_role(self, *, name: str, **_fields: Any) -> MagicMock:
        self._next_id += 1
        role = MagicMock(spec=discord.Role)
        role.id = self._next_id
        role.name = name
        role.display_icon = None
        self.roles[role.id] = role
        return role

    def _house_post(self, content: str | None = None, **fields: Any) -> MagicMock:
        self._next_id += 1
        message = MagicMock(spec=discord.Message)
        message.id = self._next_id
        message.content = content
        message.sent_kwargs = fields
        message.pinned = False
        message.pin = AsyncMock(side_effect=lambda: setattr(message, "pinned", True))
        message.components = button_rows(fields.get("view"))
        message.attachments = file_names([fields["file"]] if "file" in fields else [])
        message.edit = AsyncMock(
            side_effect=lambda **edited: self._house_edit(message, edited)
        )
        self.house_messages[message.id] = message
        return message

    def _house_edit(self, message: MagicMock, edited: dict[str, Any]) -> MagicMock:
        if "view" in edited:
            message.components = button_rows(edited["view"])
        if "attachments" in edited:
            message.attachments = file_names(edited["attachments"])
        return message

    def _house_find(self, message_id: int) -> MagicMock:
        if message_id not in self.house_messages:
            raise discord.NotFound(MagicMock(status=404), "Unknown Message")
        return self.house_messages[message_id]

    def make_forum(self, forum_id: int) -> MagicMock:
        forum = MagicMock(spec=discord.ForumChannel)
        forum.id = forum_id
        forum.is_media.return_value = False
        forum.mention = f"<#{forum_id}>"
        forum.guild = self.guild
        forum.default_layout = discord.ForumLayoutType.not_set
        forum.edit = AsyncMock(side_effect=lambda **fields: self._edit(forum, fields))
        forum.create_thread = AsyncMock(
            side_effect=lambda **kwargs: self._create_thread(forum_id, **kwargs)
        )
        return forum

    def add_forum(self, forum_id: int) -> MagicMock:
        forum = self.make_forum(forum_id)
        self.forums[forum_id] = forum
        return forum

    def _get_channel(self, channel_id: int) -> MagicMock | None:
        return self.forums.get(channel_id)

    def _get_house(self, channel_id: int) -> MagicMock | None:
        return self.house if channel_id == HOUSE_ID else None

    def _create_thread(
        self, forum_id: int, *, name: str, content: str, **kwargs: Any
    ) -> discord.channel.ThreadWithMessage:
        self._next_id += 1
        thread = MagicMock(spec=discord.Thread)
        thread.id = self._next_id
        thread.name = name
        thread.parent_id = forum_id
        thread.archived = False
        thread.locked = False
        thread.flags = discord.ChannelFlags()
        thread.posts = []
        thread.send = AsyncMock(
            side_effect=lambda *args, **fields: self._post(thread, *args, **fields)
        )
        thread.edit = AsyncMock(side_effect=lambda **fields: self._edit(thread, fields))
        thread.fetch_message = AsyncMock(
            side_effect=lambda message_id: self._find(thread, message_id)
        )
        thread.get_partial_message.side_effect = lambda message_id: self._partial(
            thread, message_id
        )
        art: list[str] = (
            [FakeAttachment(kwargs["file"].filename)] if "file" in kwargs else []
        )
        message = self._message(thread, thread.id, content, art)
        self.threads[thread.id] = thread
        self.created_names.append(name)
        thread.create_kwargs = kwargs
        return discord.channel.ThreadWithMessage(thread, message)

    def add_thread(self, name: str, content: str) -> MagicMock:
        """A thread that already exists in the forum, as an older Wisp left it."""
        created = self._create_thread(self.forum.id, name=name, content=content)
        return self.threads[created.thread.id]

    def _message(
        self,
        thread: MagicMock,
        message_id: int,
        content: str | None,
        attachments: list[str],
    ) -> MagicMock:
        message = MagicMock(spec=discord.Message)
        message.id = message_id
        message.thread_id = thread.id
        message.content = content
        message.attachments = attachments
        message.sent_kwargs = {}
        message.pinned = False
        message.pin = AsyncMock(side_effect=lambda: setattr(message, "pinned", True))
        message.edit = AsyncMock(
            side_effect=lambda **fields: self._edit_message(message, fields)
        )
        self.messages[message_id] = message
        return message

    def _post(
        self, thread: MagicMock, content: str | None = None, **fields: Any
    ) -> MagicMock:
        self._next_id += 1
        art = fields.get("file")
        if art is not None:
            art.close()
        message = self._message(
            thread, self._next_id, content, [] if art is None else [art.filename]
        )
        message.sent_kwargs = fields
        thread.posts.append(message)
        return message

    def _partial(self, thread: MagicMock, message_id: int) -> MagicMock:
        async def edit(**fields: Any) -> MagicMock:
            found: MagicMock = await self._find(thread, message_id).edit(**fields)
            return found

        async def delete() -> None:
            self._find(thread, message_id)
            del self.messages[message_id]
            self.deleted.append(message_id)

        partial = MagicMock(spec=discord.PartialMessage)
        partial.id = message_id
        partial.edit = AsyncMock(side_effect=edit)
        partial.delete = AsyncMock(side_effect=delete)
        return partial

    def _edit(self, thread: MagicMock, fields: dict[str, Any]) -> MagicMock:
        for name, value in fields.items():
            if name == "pinned":
                thread.flags.pinned = value
            else:
                setattr(thread, name, value)
        return thread

    def _edit_message(self, message: MagicMock, fields: dict[str, Any]) -> MagicMock:
        if "attachments" in fields:
            message.attachments = [
                FakeAttachment(file.filename) for file in fields["attachments"]
            ]
            for file in fields["attachments"]:
                file.close()
        if "content" in fields:
            message.content = fields["content"]
        return message

    def _find(self, thread: MagicMock, message_id: int) -> MagicMock:
        message = self.messages.get(message_id)
        if message is None or message.thread_id != thread.id:
            raise discord.NotFound(MagicMock(status=404), "Unknown Message")
        return message

    def live_posts(self, thread: MagicMock) -> list[MagicMock]:
        """The thread's posts after its first, leaving out deleted ones."""
        return [post for post in thread.posts if post.id in self.messages]

    async def fetch_channel(self, channel_id: int) -> MagicMock:
        if channel_id not in self.threads:
            raise discord.NotFound(MagicMock(status=404), "Unknown Channel")
        return self.threads[channel_id]

    def thread_named(self, name: str) -> MagicMock:
        (match,) = [t for t in self.threads.values() if t.name == name]
        return match


def today() -> date:
    """Today in UTC: the day whose nap times the bot's rules post shows."""
    return discord.utils.utcnow().date()


class FakeAttachment(str):
    """An uploaded file as a starter post holds it: equal to its name, as tests
    compare it, with Discord's `filename` the code reads."""

    @property
    def filename(self) -> str:
        return str(self)


def file_names(files: list[discord.File]) -> list[str]:
    """The names of uploaded files, closed once read."""
    for file in files:
        file.close()
    return [file.filename for file in files]


def button_rows(view: discord.ui.View | None) -> list[discord.ActionRow]:
    """The component rows Discord would return for a message sent with `view`."""
    if view is None:
        return []
    rows: list[Any] = view.to_components()
    return [discord.ActionRow(row) for row in rows]


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


def house_posts(server: FakeServer) -> list[Any]:
    """The House sends other than the Poke Wisp panel."""
    return [
        call
        for call in server.house.send.await_args_list
        if call.args != (HOUSE_PANEL,)
    ]


def panels(server: FakeServer) -> list[MagicMock]:
    return [
        message
        for message in server.house_messages.values()
        if message.content == HOUSE_PANEL
    ]


def thumbnail_added(message: MagicMock) -> bool:
    return any("attachments" in call.kwargs for call in message.edit.await_args_list)


def add_thumbnails(art_dir: Path) -> None:
    for relative in BANNERS.values():
        path = art_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"png")


@pytest.fixture(autouse=True)
def art_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An ASSETS folder with only stand-in FAQ pictures, so no real art is sent."""
    faq_pictures = tmp_path / "faq"
    faq_pictures.mkdir()
    for name in FAQ_PICTURES:
        (faq_pictures / name).write_bytes(b"png")
    monkeypatch.setattr(studio, "ASSETS_DIR", tmp_path)
    monkeypatch.setattr(faq, "ASSETS_DIR", tmp_path)
    monkeypatch.setattr(pictures, "ASSETS_DIR", tmp_path)
    return tmp_path


def add_stage_art(art_dir: Path, *names: str) -> None:
    stages = art_dir / "stages"
    stages.mkdir(exist_ok=True)
    for name in names:
        (stages / f"{name}.png").write_bytes(b"png")


@pytest.fixture
def bot(
    db: Database, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> Iterator[app.WispBot]:
    wisp_bot = app.WispBot()
    wisp_bot.settings = SettingsRepo(db)
    wisp_bot.badges = BadgeRepo(db)
    wisp_bot.lives = LifeRepo(db)
    wisp_bot.story = LifeStoryRepo(db)
    wisp_bot.players = PlayerRepo(db)
    wisp_bot.moody = MoodyRepo(db)
    monkeypatch.setattr(wisp_bot, "get_guild", lambda _id: server.guild)
    monkeypatch.setattr(wisp_bot, "fetch_channel", server.fetch_channel)
    yield wisp_bot


def make_ctx(server: FakeServer, bot: app.WispBot) -> MagicMock:
    """A staff command used in a plain text channel of the fake guild."""
    ctx = MagicMock(spec=commands.Context)
    ctx.bot = bot
    ctx.guild = server.guild
    ctx.channel = MagicMock(spec=discord.TextChannel)
    ctx.channel.id = COMMAND_CHANNEL_ID
    ctx.channel.send = AsyncMock()
    return ctx


def make_channel(spec: type, channel_id: int) -> MagicMock:
    channel = MagicMock(spec=spec)
    channel.id = channel_id
    channel.mention = f"<#{channel_id}>"
    return channel


def make_role(role_id: int) -> MagicMock:
    role = MagicMock(spec=discord.Role)
    role.id = role_id
    role.mention = f"<@&{role_id}>"
    return role


async def run_setup(
    bot: app.WispBot, server: FakeServer, tracks: MagicMock | None = None
) -> MagicMock:
    ctx = make_ctx(server, bot)
    await invoke(
        studio.setup_studio,
        ctx,
        server.house,
        server.forum,
        tracks or make_channel(discord.TextChannel, TRACKS_ID),
    )
    return ctx


async def invoke(command: Any, *args: Any) -> None:
    await command.callback(*args)


def sent_text(ctx: MagicMock) -> str:
    """The one answer posted in the command's channel, unable to ping."""
    send = ctx.channel.send
    send.assert_awaited_once()
    (text,) = send.await_args.args
    assert set(send.await_args.kwargs) == {"allowed_mentions"}
    mentions = send.await_args.kwargs["allowed_mentions"]
    assert mentions.to_dict() == discord.AllowedMentions.none().to_dict()
    assert isinstance(text, str)
    return text


# ---
# Setup
# ---


async def test_setup_creates_eight_threads_with_the_vault(
    bot: app.WispBot, server: FakeServer
) -> None:
    ctx = await run_setup(bot, server)

    assert server.created_names == list(THREAD_NAMES)
    settings = await bot.settings.get(GUILD_ID)
    assert settings.house_channel_id == HOUSE_ID
    assert settings.studio_forum_id == FORUM_ID
    assert settings.tracks_channel_id == TRACKS_ID
    for name, attr in zip(THREAD_NAMES, THREAD_ATTRS, strict=True):
        assert getattr(settings, attr) == server.thread_named(name).id

    status = server.thread_named(STATUS)
    vault = server.thread_named(VAULT)
    rules_thread = server.thread_named(FAQ)
    assert settings.status_message_id == server.messages[status.id].id
    assert settings.vault_message_id == server.messages[vault.id].id
    server.messages[status.id].pin.assert_awaited_once()
    for name in (VAULT, MEALTIME, JAM, FAQ, SHOP):
        thread = server.thread_named(name)
        server.messages[thread.id].pin.assert_not_awaited()

    rules_thread.edit.assert_awaited_once_with(locked=True)
    for thread in server.threads.values():
        assert thread.create_kwargs == {"auto_archive_duration": 10080}

    text = sent_text(ctx)
    quoted = ", ".join(f'"{title}"' for title in THREAD_TITLES)
    assert f"Created threads: {quoted}" in text
    assert "・Badge roles created: Pickle Diplomat, Flame Keeper" in text
    assert (
        "・No feeding roles yet, so nobody can feed WiSP. "
        "Add one with !wisp roles add @role."
    ) in text
    assert not re.search(EMOJI, text)
    assert "Errors" not in text
    assert house_posts(server) == []


async def old_interaction_post(bot: app.WispBot, server: FakeServer) -> MagicMock:
    """The INTERACT post an older Wisp left in the Studio, pinned on top."""
    await run_setup(bot, server)
    old = server.add_thread(INTERACTION, "♪ Interaction")
    old.flags.pinned = True
    await bot.settings.update(GUILD_ID, interaction_thread_id=old.id)
    return old


async def test_the_old_interaction_post_is_unpinned_locked_and_archived(
    bot: app.WispBot, server: FakeServer
) -> None:
    old = await old_interaction_post(bot, server)

    settings = await ensure_studio(bot, GUILD_ID)

    assert old.edit.await_args_list == [
        mock.call(pinned=False),
        mock.call(locked=True, archived=True),
    ]
    assert (old.flags.pinned, old.locked, old.archived) == (False, True, True)
    assert settings.interaction_thread_id is None
    assert server.created_names == [*THREAD_NAMES, INTERACTION]
    assert house_posts(server) == []


async def test_the_old_interaction_post_is_closed_only_once(
    bot: app.WispBot, server: FakeServer
) -> None:
    old = await old_interaction_post(bot, server)
    await ensure_studio(bot, GUILD_ID)

    await ensure_studio(bot, GUILD_ID)

    assert old.edit.await_count == 2


async def test_the_old_interaction_post_loses_its_pin_before_status_gets_it(
    bot: app.WispBot, server: FakeServer
) -> None:
    old = await old_interaction_post(bot, server)
    status = server.thread_named(STATUS)
    status.flags.pinned = False
    order: list[str] = []
    for name, thread in (("interaction", old), ("status", status)):
        edit = thread.edit.side_effect

        def noted(name: str = name, edit: Any = edit, **fields: Any) -> MagicMock:
            if "pinned" in fields:
                order.append(f"{name}={fields['pinned']}")
            edited: MagicMock = edit(**fields)
            return edited

        thread.edit.side_effect = noted

    await ensure_studio(bot, GUILD_ID)

    assert order == ["interaction=False", "status=True"]
    assert status.flags.pinned


async def test_an_old_interaction_post_already_deleted_is_forgotten(
    bot: app.WispBot, server: FakeServer
) -> None:
    old = await old_interaction_post(bot, server)
    del server.threads[old.id]

    settings = await ensure_studio(bot, GUILD_ID)

    old.edit.assert_not_awaited()
    assert settings.interaction_thread_id is None
    assert house_posts(server) == []


async def test_an_old_interaction_post_that_cannot_be_closed_is_reported_once(
    bot: app.WispBot, server: FakeServer
) -> None:
    old = await old_interaction_post(bot, server)
    old.edit.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Permissions"
    )

    settings = await ensure_studio(bot, GUILD_ID)
    await ensure_studio(bot, GUILD_ID)

    (report,) = house_posts(server)
    assert report.args[0].startswith(
        "Error in closing the old Interaction post: Forbidden"
    )
    assert settings.interaction_thread_id is None


async def test_a_new_rules_post_shows_the_current_food_values(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, viibr_meal_points=12)

    await run_setup(bot, server)

    *_sections, rules_post = server.live_posts(server.thread_named(FAQ))
    assert rules_post.content == rules_text(
        {TrackKind.VIIBR: 12, TrackKind.SUNO: 1}, day=today()
    )


async def test_new_threads_carry_their_thumbnails(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    add_thumbnails(art_dir)

    await run_setup(bot, server)

    attached = {
        thread.name: thread.create_kwargs.pop("file")
        for thread in server.threads.values()
        if "file" in thread.create_kwargs
    }
    assert {name: art.filename for name, art in attached.items()} == UPLOADED
    assert all(art.fp.closed for art in attached.values())
    assert not any(thumbnail_added(message) for message in server.messages.values())


async def test_threads_without_art_are_text_only(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)

    for thread in server.threads.values():
        assert thread.create_kwargs == {"auto_archive_duration": 10080}


async def test_a_starter_without_a_picture_gets_its_banner(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    await run_setup(bot, server)
    add_thumbnails(art_dir)

    await ensure_studio(bot, GUILD_ID)

    for name, uploaded in UPLOADED.items():
        thread = server.thread_named(name)
        thread.fetch_message.assert_any_await(thread.id)
        assert server.messages[thread.id].attachments == [uploaded]
    assert not thumbnail_added(server.messages[server.thread_named(STATUS).id])
    assert house_posts(server) == []


async def test_posts_already_in_the_forum_get_new_banners_without_setup(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    await run_setup(bot, server)
    created = list(server.created_names)
    add_thumbnails(art_dir)

    await studio.refresh_banners(bot, GUILD_ID)

    for name, uploaded in UPLOADED.items():
        starter = server.messages[server.thread_named(name).id]
        assert starter.attachments == [uploaded]
    assert server.created_names == created


async def test_refreshing_banners_never_recreates_a_deleted_post(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    await run_setup(bot, server)
    add_thumbnails(art_dir)
    del server.threads[server.thread_named(GALLERY).id]
    created = list(server.created_names)

    await studio.refresh_banners(bot, GUILD_ID)

    assert server.created_names == created
    jam_starter = server.messages[server.thread_named(JAM).id]
    assert jam_starter.attachments == [UPLOADED[JAM]]


def test_every_banner_is_in_the_repo() -> None:
    for relative in BANNERS.values():
        assert (REAL_ASSETS_DIR / relative).is_file()


@pytest.mark.parametrize(
    "old",
    [
        ["mealtime.png"],
        ["wisp-studio-rooms_mealtime.png", "thumbs_mealtime.png"],
        ["wisp-studio-rooms_mealtime.png"],
    ],
)
async def test_a_starter_with_old_pictures_keeps_only_the_banner(
    bot: app.WispBot, server: FakeServer, art_dir: Path, old: list[str]
) -> None:
    await run_setup(bot, server)
    add_thumbnails(art_dir)
    starter = server.messages[server.thread_named(MEALTIME).id]
    starter.attachments = [FakeAttachment(name) for name in old]

    await ensure_studio(bot, GUILD_ID)

    assert starter.attachments == [UPLOADED[MEALTIME]]
    assert starter.content == "Every track that feeds WiSP lands here."


async def test_a_redrawn_banner_is_swapped_in(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    add_thumbnails(art_dir)
    await run_setup(bot, server)
    starter = server.messages[server.thread_named(MEALTIME).id]
    (art_dir / BANNERS[MEALTIME]).write_bytes(b"square png")

    await ensure_studio(bot, GUILD_ID)

    digest = hashlib.sha256(b"square png").hexdigest()[:8]
    assert starter.attachments == [f"wisp-studio-rooms_mealtime_{digest}.png"]
    jam_starter = server.messages[server.thread_named(JAM).id]
    assert jam_starter.attachments == [UPLOADED[JAM]]


async def test_a_starter_without_its_banner_file_is_left_alone(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    await run_setup(bot, server)
    starter = server.messages[server.thread_named(MEALTIME).id]
    starter.attachments = [FakeAttachment("mealtime.png")]

    await ensure_studio(bot, GUILD_ID)

    assert starter.attachments == ["mealtime.png"]
    assert not thumbnail_added(starter)


async def test_a_starter_that_has_its_banner_is_left_alone(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    add_thumbnails(art_dir)
    await run_setup(bot, server)

    await ensure_studio(bot, GUILD_ID)

    assert not any(thumbnail_added(message) for message in server.messages.values())


async def test_thumbnail_failure_is_posted_in_its_thread(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    await run_setup(bot, server)
    add_thumbnails(art_dir)
    mealtime = server.thread_named(MEALTIME)
    server.messages[mealtime.id].edit.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Permissions"
    )

    await ensure_studio(bot, GUILD_ID)

    (line,) = mealtime.send.await_args.args
    assert line.startswith("Error in adding the banner to Mealtime: Forbidden")
    jam_starter = server.messages[server.thread_named(JAM).id]
    assert jam_starter.attachments == [UPLOADED[JAM]]
    assert house_posts(server) == []


async def test_setup_is_idempotent(bot: app.WispBot, server: FakeServer) -> None:
    await run_setup(bot, server)
    first = await bot.settings.get(GUILD_ID)

    ctx = await run_setup(bot, server)

    assert server.created_names == list(THREAD_NAMES)
    assert await bot.settings.get(GUILD_ID) == first
    assert "Studio threads: all eight already exist" in sent_text(ctx)
    assert server.thread_named(FAQ).edit.await_count == 1
    assert server.messages[server.thread_named(STATUS).id].pin.await_count == 1
    assert house_posts(server) == []


ROOM_PERMISSIONS = discord.Permissions(
    create_private_threads=True,
    send_messages_in_threads=True,
    manage_threads=True,
)
PIN_MESSAGES = discord.Permissions(1 << 51)


def test_missing_house_permissions_lists_what_is_missing() -> None:
    house = MagicMock(spec=discord.TextChannel)
    me = MagicMock(spec=discord.Member)

    house.permissions_for.return_value = discord.Permissions(
        send_messages_in_threads=True
    )
    assert missing_house_permissions(house, me) == [
        "Create Private Threads",
        "Manage Threads",
        "Pin Messages",
    ]
    house.permissions_for.assert_called_once_with(me)

    house.permissions_for.return_value = ROOM_PERMISSIONS | PIN_MESSAGES
    assert missing_house_permissions(house, me) == []

    house.permissions_for.return_value = discord.Permissions(administrator=True)
    assert missing_house_permissions(house, me) == []


async def test_setup_names_the_house_permissions_rooms_still_need(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.house.permissions_for.return_value = ROOM_PERMISSIONS

    ctx = await run_setup(bot, server)

    text = sent_text(ctx)
    assert text.startswith("♪ WiSP is set up.")
    assert "・WiSP needs these in his House: Pin Messages" in text.splitlines()


async def test_setup_with_every_house_permission_names_none(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.house.permissions_for.return_value = ROOM_PERMISSIONS | PIN_MESSAGES

    ctx = await run_setup(bot, server)

    text = sent_text(ctx)
    assert "needs these" not in text
    assert "・New storage lockers: 0" in text.splitlines()


async def test_setup_says_when_no_helper_role_is_set(
    bot: app.WispBot, server: FakeServer
) -> None:
    ctx = await run_setup(bot, server)

    assert (
        "・No helper role yet, so nobody is pinged when WiSP needs a hand. "
        "Set one with !wisp helperrole @role."
    ) in sent_text(ctx).splitlines()


async def test_setup_names_the_helper_role(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.roles[55] = make_role(55)
    await bot.settings.update(GUILD_ID, helper_role_id=55)

    ctx = await run_setup(bot, server)

    lines = sent_text(ctx).splitlines()
    assert "・Helper role: <@&55>" in lines
    assert not any("No helper role" in line or "ping" in line for line in lines)


async def test_setup_warns_when_wisp_cannot_ping_the_helper_role(
    bot: app.WispBot, server: FakeServer
) -> None:
    role = make_role(55)
    role.mentionable = False
    server.roles[55] = role
    server.house.permissions_for.return_value = ROOM_PERMISSIONS | PIN_MESSAGES
    await bot.settings.update(GUILD_ID, helper_role_id=55)

    ctx = await run_setup(bot, server)

    lines = sent_text(ctx).splitlines()
    assert lines[lines.index("・Helper role: <@&55>") + 1] == (
        "・WiSP can't ping <@&55> yet. Turn on 'Allow anyone to @mention this "
        "role' for it, or give WiSP Mention Everyone in his House."
    )


async def test_setup_says_when_the_helper_role_was_deleted(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, helper_role_id=55)

    ctx = await run_setup(bot, server)

    lines = sent_text(ctx).splitlines()
    assert (
        "・The helper role was deleted, so nobody is pinged. "
        "Set one with !wisp helperrole @role."
    ) in lines
    assert not any(line.startswith("・Helper role:") for line in lines)


async def test_setup_makes_no_lockers_while_the_house_lacks_permissions(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.house.permissions_for.return_value = ROOM_PERMISSIONS

    ctx = await run_setup(bot, server)

    assert "storage lockers" not in sent_text(ctx)


async def test_setup_pins_the_status_post_to_the_top_once(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    await run_setup(bot, server)

    status = server.thread_named(STATUS)
    assert status.flags.pinned
    pins = [made for made in status.edit.await_args_list if "pinned" in made.kwargs]
    assert pins == [mock.call(pinned=True)]
    for name in THREAD_NAMES:
        if name != STATUS:
            assert not server.thread_named(name).flags.pinned


async def test_a_failed_post_pin_is_posted_in_its_thread_and_setup_carries_on(
    bot: app.WispBot, server: FakeServer
) -> None:
    original = server.forum.create_thread.side_effect

    def unpinnable(**kwargs: Any) -> discord.channel.ThreadWithMessage:
        created: discord.channel.ThreadWithMessage = original(**kwargs)
        thread = server.threads[created.thread.id]
        edit = thread.edit.side_effect

        def refuse_pin(**fields: Any) -> MagicMock:
            if "pinned" in fields:
                raise discord.Forbidden(MagicMock(status=403), "Missing Permissions")
            edited: MagicMock = edit(**fields)
            return edited

        thread.edit.side_effect = refuse_pin
        return created

    server.forum.create_thread.side_effect = unpinnable

    ctx = await run_setup(bot, server)

    status = server.thread_named(STATUS)
    lines = [sent.args[0] for sent in status.send.await_args_list if sent.args]
    (line,) = [line for line in lines if line.startswith("Error in")]
    assert line.startswith("Error in pinning the Status post: Forbidden")
    assert server.created_names == list(THREAD_NAMES)
    assert sent_text(ctx).startswith("♪ WiSP is set up.")


async def test_setup_shows_the_studio_as_a_list_once(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    await run_setup(bot, server)

    assert server.forum.default_layout == discord.ForumLayoutType.list_view
    server.forum.edit.assert_awaited_once_with(
        default_layout=discord.ForumLayoutType.list_view
    )


async def test_setup_turns_a_gallery_studio_into_a_list(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.forum.default_layout = discord.ForumLayoutType.gallery_view

    await run_setup(bot, server)

    assert server.forum.default_layout == discord.ForumLayoutType.list_view


async def test_a_failed_list_switch_is_posted_in_the_house_and_setup_carries_on(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.forum.edit.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Permissions"
    )

    ctx = await run_setup(bot, server)

    (post,) = house_posts(server)
    assert post.args[0].startswith(
        "Error in setting WiSP's Studio to list view: Forbidden"
    )
    assert server.created_names == list(THREAD_NAMES)
    assert sent_text(ctx).startswith("♪ WiSP is set up.")


async def test_setup_recreates_deleted_thread(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    before = await bot.settings.get(GUILD_ID)
    old = server.thread_named(MEALTIME)
    del server.threads[old.id]

    settings = await ensure_studio(bot, GUILD_ID)

    assert server.created_names == [*THREAD_NAMES, MEALTIME]
    assert settings.mealtime_thread_id not in (None, old.id)
    assert settings.mealtime_thread_id == server.thread_named(MEALTIME).id
    assert settings.status_thread_id == before.status_thread_id
    assert settings.status_message_id == before.status_message_id
    (post,) = house_posts(server)
    assert post.args == ('WiSP\'s Studio: recreated "Mealtime".',)
    assert post.kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )


async def test_recreated_threads_are_named_one_by_one_in_the_house(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    for name in (MEALTIME, JAM):
        del server.threads[server.thread_named(name).id]

    await ensure_studio(bot, GUILD_ID)

    (post,) = house_posts(server)
    assert post.args == ('WiSP\'s Studio: recreated "Mealtime", "Jam Space".',)


async def test_setup_recreates_a_pinned_card_thread_with_new_message_ids(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    before = await bot.settings.get(GUILD_ID)
    del server.threads[before.status_thread_id or 0]

    settings = await ensure_studio(bot, GUILD_ID)

    assert settings.status_thread_id != before.status_thread_id
    assert settings.status_message_id != before.status_message_id
    new_thread = server.thread_named(STATUS)
    server.messages[new_thread.id].pin.assert_awaited_once()


async def test_a_recreated_leaderboard_gets_a_new_card_left_unpinned(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    before = await bot.settings.get(GUILD_ID)
    del server.threads[before.vault_thread_id or 0]

    settings = await ensure_studio(bot, GUILD_ID)

    assert settings.vault_message_id != before.vault_message_id
    new_thread = server.thread_named(VAULT)
    server.messages[new_thread.id].pin.assert_not_awaited()


async def test_pin_failure_is_posted_in_its_thread_and_setup_carries_on(
    bot: app.WispBot, server: FakeServer
) -> None:
    original = server.forum.create_thread.side_effect

    def failing_pin(**kwargs: Any) -> discord.channel.ThreadWithMessage:
        created: discord.channel.ThreadWithMessage = original(**kwargs)
        server.messages[created.thread.id].pin.side_effect = discord.Forbidden(
            MagicMock(status=403), "Missing Permissions"
        )
        return created

    server.forum.create_thread.side_effect = failing_pin

    await run_setup(bot, server)

    assert server.created_names == list(THREAD_NAMES)
    (line,) = server.thread_named(STATUS).send.await_args.args
    assert line.startswith("Error in pinning the card in Status: Forbidden")
    for name in (VAULT, MEALTIME):
        server.thread_named(name).send.assert_not_awaited()
    assert house_posts(server) == []


async def test_lock_failure_is_posted_in_its_thread_and_setup_carries_on(
    bot: app.WispBot, server: FakeServer
) -> None:
    original = server.forum.create_thread.side_effect

    def failing_lock(**kwargs: Any) -> discord.channel.ThreadWithMessage:
        created: discord.channel.ThreadWithMessage = original(**kwargs)
        if kwargs["name"] == FAQ:
            server.threads[created.thread.id].edit.side_effect = discord.Forbidden(
                MagicMock(status=403), "Missing Permissions"
            )
        return created

    server.forum.create_thread.side_effect = failing_lock

    await run_setup(bot, server)

    assert server.created_names == list(THREAD_NAMES)
    (line,) = server.thread_named(FAQ).send.await_args_list[0].args
    assert line.startswith("Error in locking WiSP FAQ: Forbidden")
    assert house_posts(server) == []


async def test_rerun_locks_an_existing_unlocked_rules_thread(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    rules_thread = server.thread_named(FAQ)
    rules_thread.locked = False

    await ensure_studio(bot, GUILD_ID)

    assert server.created_names == list(THREAD_NAMES)
    assert rules_thread.locked is True
    assert rules_thread.edit.await_count == 2


async def test_rerun_unlocks_the_status_and_vault_posts_so_their_buttons_work(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    boards = [server.thread_named(name) for name in (STATUS, VAULT)]
    for thread in boards:
        assert thread.locked is False
        thread.locked = True

    await ensure_studio(bot, GUILD_ID)

    for thread in boards:
        assert thread.locked is False
        thread.edit.assert_awaited_with(locked=False)
    assert server.thread_named(FAQ).locked is True


async def test_rerun_renames_threads_that_have_their_old_names(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    for thread, old in zip(server.threads.values(), OLD_NAMES, strict=True):
        thread.name = old

    await ensure_studio(bot, GUILD_ID)

    assert server.created_names == list(THREAD_NAMES)
    assert [thread.name for thread in server.threads.values()] == list(THREAD_NAMES)
    for thread in server.threads.values():
        thread.edit.assert_any_await(name=thread.name)
    assert house_posts(server) == []


async def test_rerun_renames_the_old_vault_thread_to_the_leaderboard(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    vault_id = (await bot.settings.get(GUILD_ID)).vault_thread_id
    assert vault_id is not None
    vault = server.threads[vault_id]
    vault.name = OLD_VAULT

    settings = await ensure_studio(bot, GUILD_ID)

    assert vault.name == VAULT
    vault.edit.assert_any_await(name=VAULT)
    assert settings.vault_thread_id == vault_id
    assert server.created_names == list(THREAD_NAMES)


async def test_rename_failure_is_posted_in_its_thread_and_the_rest_carry_on(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    mealtime = server.thread_named(MEALTIME)
    jam = server.thread_named(JAM)
    mealtime.name = "Mealtime"
    mealtime.edit.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Permissions"
    )
    jam.name = "The Jam Space"

    await ensure_studio(bot, GUILD_ID)

    (line,) = mealtime.send.await_args.args
    assert line.startswith("Error in renaming Mealtime: Forbidden")
    assert jam.name == JAM
    assert house_posts(server) == []


async def test_rerun_pins_an_existing_unpinned_card(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    status_message = server.messages[server.thread_named(STATUS).id]
    status_message.pinned = False

    await ensure_studio(bot, GUILD_ID)

    assert server.created_names == list(THREAD_NAMES)
    assert status_message.pinned is True
    assert status_message.pin.await_count == 2
    vault_message = server.messages[server.thread_named(VAULT).id]
    vault_message.pin.assert_not_awaited()


async def test_rerun_skips_a_card_whose_message_is_gone(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    status = server.thread_named(STATUS)
    del server.messages[status.id]

    await ensure_studio(bot, GUILD_ID)

    assert server.created_names == list(THREAD_NAMES)
    assert house_posts(server) == []


async def test_thread_in_another_forum_is_recreated(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    server.add_forum(OTHER_FORUM_ID)
    await bot.settings.update(GUILD_ID, studio_forum_id=OTHER_FORUM_ID)

    settings = await ensure_studio(bot, GUILD_ID)

    assert len(server.created_names) == 2 * len(THREAD_NAMES)
    for attr in THREAD_ATTRS:
        thread_id = getattr(settings, attr)
        assert server.threads[thread_id].parent_id == OTHER_FORUM_ID


async def test_archived_thread_is_unarchived_not_recreated(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    mealtime = server.thread_named(MEALTIME)
    mealtime.archived = True

    await ensure_studio(bot, GUILD_ID)

    assert server.created_names == list(THREAD_NAMES)
    mealtime.edit.assert_awaited_once_with(archived=False)
    assert house_posts(server) == []


async def test_ensure_studio_without_a_forum_raises(bot: app.WispBot) -> None:
    with pytest.raises(StudioError, match="!wisp setup"):
        await ensure_studio(bot, GUILD_ID)


async def test_ensure_studio_with_a_non_forum_raises(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.forums[FORUM_ID] = MagicMock(spec=discord.TextChannel)
    await bot.settings.update(GUILD_ID, studio_forum_id=FORUM_ID)

    with pytest.raises(StudioError, match="forum"):
        await ensure_studio(bot, GUILD_ID)


async def test_ensure_studio_with_a_media_channel_raises(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.forum.is_media.return_value = True
    await bot.settings.update(GUILD_ID, studio_forum_id=FORUM_ID)

    with pytest.raises(StudioError, match="forum"):
        await ensure_studio(bot, GUILD_ID)


async def test_concurrent_ensure_creates_each_thread_once(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, studio_forum_id=FORUM_ID)

    await asyncio.gather(ensure_studio(bot, GUILD_ID), ensure_studio(bot, GUILD_ID))

    assert server.created_names == list(THREAD_NAMES)


# ---
# Wisp FAQ
# ---


def first_pictures(message_ids: tuple[int, ...]) -> list[int]:
    """The id of each section's first picture, from every picture's id."""
    assert len(message_ids) == len(FAQ_PICTURES)
    starts = [sum(FAQ_SECTION_SIZES[:index]) for index in range(len(FAQ_SECTION_SIZES))]
    return [message_ids[start] for start in starts]


def toc_lines(thread_id: int, message_ids: tuple[int, ...] | None) -> list[str]:
    assert message_ids is not None
    return [
        f"# [{title}](<https://discord.com/channels/{GUILD_ID}/{thread_id}/{id_}>)"
        for title, id_ in zip(FAQ_TITLES, first_pictures(message_ids), strict=True)
    ]


def sends_without_pinging(kwargs: dict[str, Any]) -> bool:
    return bool(
        kwargs["allowed_mentions"].to_dict() == discord.AllowedMentions.none().to_dict()
    )


def assert_faq_built(posts: list[MagicMock]) -> list[MagicMock]:
    """Check the posts are the 53 FAQ pictures, one each, then the rules post."""
    *sections, rules_post = posts
    assert [section.attachments for section in sections] == [
        [name] for name in FAQ_PICTURES
    ]
    assert all(section.content is None for section in sections)
    assert rules_post.attachments == []
    assert all(
        sends_without_pinging(post.sent_kwargs) for post in [*sections, rules_post]
    )
    return [*sections, rules_post]


async def test_setup_builds_the_faq_in_order(
    bot: app.WispBot, server: FakeServer
) -> None:
    tracks = make_channel(discord.TextChannel, TRACKS_ID)

    await run_setup(bot, server, tracks)

    thread = server.thread_named(FAQ)
    (first_post,) = [
        call.kwargs["content"]
        for call in server.forum.create_thread.await_args_list
        if call.kwargs["name"] == FAQ
    ]
    assert first_post == "Loading the FAQ..."
    *sections, rules_post = assert_faq_built(server.live_posts(thread))
    assert rules_post.content == rules_text(rules.MEAL_POINTS, day=today())
    settings = await bot.settings.get(GUILD_ID)
    assert settings.faq_message_ids == tuple(section.id for section in sections)
    assert settings.rules_message_id == rules_post.id
    starter = server.messages[thread.id]
    assert starter.content.splitlines() == toc_lines(
        thread.id, settings.faq_message_ids
    )
    assert sends_without_pinging(starter.edit.await_args.kwargs)
    assert thread.locked is True
    tracks.send.assert_not_called()
    assert house_posts(server) == []


async def test_the_faq_thread_has_its_thumbnail_and_table_of_contents(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    add_thumbnails(art_dir)

    await run_setup(bot, server)

    thread = server.thread_named(FAQ)
    starter = server.messages[thread.id]
    assert starter.attachments == [UPLOADED[FAQ]]
    settings = await bot.settings.get(GUILD_ID)
    assert starter.content.splitlines() == toc_lines(
        thread.id, settings.faq_message_ids
    )


async def test_food_command_edits_the_faq_rules_post(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    thread = server.thread_named(FAQ)
    posts = server.live_posts(thread)

    await invoke(feeding.set_food, make_ctx(server, bot), 12, 1)

    assert server.live_posts(thread) == posts
    assert posts[-1].content == rules_text(
        {TrackKind.VIIBR: 12, TrackKind.SUNO: 1}, day=today()
    )
    assert sends_without_pinging(posts[-1].edit.await_args.kwargs)


async def test_an_old_how_wisp_works_thread_is_renamed_and_filled(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    add_thumbnails(art_dir)
    old = server.add_thread(
        "How WiSP Works", rules_text(rules.MEAL_POINTS, day=today())
    )
    old.locked = True
    await bot.settings.update(
        GUILD_ID,
        studio_forum_id=FORUM_ID,
        rules_thread_id=old.id,
        rules_message_id=old.id,
    )

    await ensure_studio(bot, GUILD_ID)

    assert server.created_names == [
        "How WiSP Works",
        STATUS,
        MEALTIME,
        VAULT,
        HALL,
        JAM,
        GALLERY,
        SHOP,
    ]
    assert old.name == FAQ
    *sections, rules_post = assert_faq_built(server.live_posts(old))
    settings = await bot.settings.get(GUILD_ID)
    assert settings.rules_message_id == rules_post.id
    starter = server.messages[old.id]
    assert starter.attachments == [UPLOADED[FAQ]]
    assert starter.content.splitlines() == toc_lines(
        old.id, tuple(section.id for section in sections)
    )
    assert server.deleted == []
    assert house_posts(server) == []


async def test_a_built_faq_is_not_built_again(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    thread = server.thread_named(FAQ)
    posts = list(thread.posts)

    await ensure_studio(bot, GUILD_ID)

    assert thread.posts == posts
    assert server.deleted == []


async def test_missing_faq_pictures_are_posted_in_the_thread_and_setup_carries_on(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    missing = art_dir / "faq" / "05_bond_2.png"
    missing.unlink()

    ctx = await run_setup(bot, server)

    thread = server.thread_named(FAQ)
    (report,) = [post.content for post in thread.posts]
    assert report.startswith("Error in building the WiSP FAQ: FileNotFoundError")
    assert "05_bond_2.png" in report
    assert (await bot.settings.get(GUILD_ID)).faq_message_ids is None
    assert sent_text(ctx).startswith("♪ WiSP is set up.")
    assert house_posts(server) == []

    missing.write_bytes(b"png")
    await ensure_studio(bot, GUILD_ID)

    assert len(server.live_posts(thread)) == 1 + len(FAQ_PICTURES) + 1


async def test_a_build_that_fails_part_way_keeps_what_it_posted(
    bot: app.WispBot, server: FakeServer
) -> None:
    original = server.forum.create_thread.side_effect

    def flaky_faq(**kwargs: Any) -> discord.channel.ThreadWithMessage:
        created: discord.channel.ThreadWithMessage = original(**kwargs)
        if kwargs["name"] == FAQ:
            fake = server.threads[created.thread.id]
            post = fake.send.side_effect
            sends = 0

            def send(*args: Any, **fields: Any) -> MagicMock:
                nonlocal sends
                sends += 1
                if sends == 20:
                    raise discord.HTTPException(MagicMock(status=500), "Server Error")
                posted: MagicMock = post(*args, **fields)
                return posted

            fake.send.side_effect = send
        return created

    server.forum.create_thread.side_effect = flaky_faq

    await run_setup(bot, server)

    thread = server.thread_named(FAQ)
    *posted, report = server.live_posts(thread)
    assert report.content.startswith("Error in building the WiSP FAQ: HTTPException")
    assert [post.attachments for post in posted] == [
        [name] for name in FAQ_PICTURES[:19]
    ]
    settings = await bot.settings.get(GUILD_ID)
    assert settings.faq_message_ids == tuple(post.id for post in posted)
    assert settings.rules_message_id is None
    assert server.messages[thread.id].content == "Loading the FAQ..."

    await ensure_studio(bot, GUILD_ID)

    assert server.deleted == [post.id for post in posted]
    report_left, *rebuilt = server.live_posts(thread)
    assert report_left is report
    assert_faq_built(rebuilt)


async def test_a_faq_with_the_wrong_number_of_sections_is_rebuilt(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    thread = server.thread_named(FAQ)
    before = await bot.settings.get(GUILD_ID)
    assert before.faq_message_ids is not None
    await bot.settings.update(GUILD_ID, faq_message_ids=before.faq_message_ids[:-1])

    await ensure_studio(bot, GUILD_ID)

    assert server.deleted == [*before.faq_message_ids[:-1], before.rules_message_id]
    after = await bot.settings.get(GUILD_ID)
    assert after.faq_message_ids is not None
    assert len(after.faq_message_ids) == len(FAQ_PICTURES)
    live = server.live_posts(thread)
    assert live[0].id == before.faq_message_ids[-1]
    assert_faq_built(live[1:])


async def test_faq_command_deletes_and_reposts_the_faq(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    thread = server.thread_named(FAQ)
    before = await bot.settings.get(GUILD_ID)
    assert before.faq_message_ids is not None
    old_ids = [*before.faq_message_ids, before.rules_message_id]
    ctx = make_ctx(server, bot)

    await invoke(studio.rebuild_faq, ctx)

    assert server.deleted == old_ids
    *sections, rules_post = assert_faq_built(server.live_posts(thread))
    after = await bot.settings.get(GUILD_ID)
    assert after.faq_message_ids == tuple(section.id for section in sections)
    assert after.rules_message_id == rules_post.id
    assert rules_post.content == rules_text(rules.MEAL_POINTS, day=today())
    starter = server.messages[thread.id]
    assert starter.content.splitlines() == toc_lines(thread.id, after.faq_message_ids)
    assert sent_text(ctx) == "♪ The WiSP FAQ is rebuilt."
    assert server.created_names == list(THREAD_NAMES)
    assert house_posts(server) == []


async def test_every_picture_is_one_file_in_a_message_of_its_own(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)

    *pictures_posted, rules_post = server.live_posts(server.thread_named(FAQ))

    assert len(pictures_posted) == len(FAQ_PICTURES) == 53
    for post in pictures_posted:
        assert "file" in post.sent_kwargs
        assert "files" not in post.sent_kwargs
        assert post.content is None
    assert rules_post.attachments == []


async def test_each_table_of_contents_link_opens_its_sections_first_picture(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    thread = server.thread_named(FAQ)

    links = re.findall(
        r"\[(.+?)\]\(<https://discord.com/channels/(\d+)/(\d+)/(\d+)>\)",
        server.messages[thread.id].content,
    )

    assert [title for title, *_ in links] == list(FAQ_TITLES)
    assert {(guild, thread_id) for _, guild, thread_id, _ in links} == {
        (str(GUILD_ID), str(thread.id))
    }
    first_files = [
        server.messages[int(message_id)].attachments for *_, message_id in links
    ]
    assert first_files == [
        [FAQ_PICTURES[sum(FAQ_SECTION_SIZES[:index])]]
        for index in range(len(FAQ_SECTION_SIZES))
    ]


async def test_one_per_section_posts_from_before_are_deleted_on_the_rebuild(
    bot: app.WispBot, server: FakeServer
) -> None:
    old = server.add_thread(FAQ, "Loading the FAQ...")
    old_posts = [
        await old.send(file=discord.File(io.BytesIO(b"png"), filename=name))
        for name in OLD_FAQ_PICTURES
    ]
    old_rules = await old.send(rules_text(rules.MEAL_POINTS, day=today()))
    await bot.settings.update(
        GUILD_ID,
        studio_forum_id=FORUM_ID,
        rules_thread_id=old.id,
        rules_message_id=old_rules.id,
        faq_message_ids=tuple(post.id for post in old_posts),
    )

    await ensure_studio(bot, GUILD_ID)

    assert server.deleted == [*(post.id for post in old_posts), old_rules.id]
    *pictures_posted, rules_post = assert_faq_built(server.live_posts(old))
    settings = await bot.settings.get(GUILD_ID)
    assert settings.faq_message_ids == tuple(post.id for post in pictures_posted)
    assert settings.rules_message_id == rules_post.id
    assert server.messages[old.id].content.splitlines() == toc_lines(
        old.id, settings.faq_message_ids
    )


@pytest.mark.parametrize("count", [0, 11, 49, 52])
def test_the_table_of_contents_needs_one_id_per_picture(count: int) -> None:
    with pytest.raises(ValueError, match="53 picture messages"):
        faq.table_of_contents(GUILD_ID, 1, tuple(range(count)))


def test_the_code_lists_the_banner_pictures_and_all_of_them_are_in_the_repo() -> None:
    listed = [name for section in faq.FAQ_SECTIONS for name in section.pictures]

    assert listed == list(FAQ_PICTURES)
    assert [len(section.pictures) for section in faq.FAQ_SECTIONS] == list(
        FAQ_SECTION_SIZES
    )
    assert [section.title for section in faq.FAQ_SECTIONS] == list(FAQ_TITLES)
    assert faq.FAQ_PICTURE_COUNT == len(FAQ_PICTURES)
    on_disk = sorted(path.name for path in (REAL_ASSETS_DIR / "faq").iterdir())
    assert on_disk == sorted(FAQ_PICTURES)


async def test_faq_command_skips_posts_already_gone_and_never_the_first_post(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    thread = server.thread_named(FAQ)
    before = await bot.settings.get(GUILD_ID)
    assert before.faq_message_ids is not None
    gone, *kept = before.faq_message_ids
    del server.messages[gone]
    del server.messages[before.rules_message_id or 0]
    await bot.settings.update(GUILD_ID, rules_message_id=thread.id)
    ctx = make_ctx(server, bot)

    await invoke(studio.rebuild_faq, ctx)

    assert server.deleted == kept
    assert thread.id in server.messages
    assert_faq_built(server.live_posts(thread))
    assert sent_text(ctx) == "♪ The WiSP FAQ is rebuilt."


async def test_faq_command_without_a_studio_says_how_to_set_it_up(
    bot: app.WispBot, server: FakeServer
) -> None:
    ctx = make_ctx(server, bot)

    await invoke(studio.rebuild_faq, ctx)

    assert "!wisp setup" in sent_text(ctx)
    assert server.created_names == []


def test_table_of_contents_fits_one_message() -> None:
    biggest = tuple(10**20 - index for index in range(len(FAQ_PICTURES)))

    text = faq.table_of_contents(10**20, 10**20, biggest)

    assert text.splitlines() == [
        f"# [{title}](<https://discord.com/channels/{10**20}/{10**20}/{id_}>)"
        for title, id_ in zip(FAQ_TITLES, first_pictures(biggest), strict=True)
    ]
    assert text_length(text) < MESSAGE_LIMIT


# ---
# House panel
# ---


def has_care_buttons(message: MagicMock) -> bool:
    return [
        child.custom_id for row in message.components for child in row.children
    ] == [FEED_ID, POKE_ID, VAULT_ID, PLAY_ID]


async def test_setup_posts_and_pins_the_care_panel_in_the_house(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)

    (panel,) = panels(server)
    assert panel.pinned
    assert has_care_buttons(panel)
    assert panel.sent_kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )
    assert (await bot.settings.get(GUILD_ID)).house_panel_message_id == panel.id
    assert not re.search(EMOJI, HOUSE_PANEL)


async def test_setup_gives_the_panel_wisps_current_picture(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    add_stage_art(art_dir, "egg", "baby")
    await bot.lives.insert(GUILD_ID, new_egg(1, discord.utils.utcnow()))

    await run_setup(bot, server)

    (panel,) = panels(server)
    assert panel.attachments == ["egg.png"]
    assert bot.shown_images[(GUILD_ID, "house_panel_message_id")] == (
        panel.id,
        "egg.png",
    )


async def test_a_rerun_adds_the_picture_to_a_panel_without_one(
    bot: app.WispBot, server: FakeServer, art_dir: Path
) -> None:
    await run_setup(bot, server)
    (panel,) = panels(server)
    assert panel.attachments == []
    add_stage_art(art_dir, "egg")
    await bot.lives.insert(GUILD_ID, new_egg(1, discord.utils.utcnow()))

    await run_setup(bot, server)

    assert panels(server) == [panel]
    assert panel.attachments == ["egg.png"]
    (edit,) = panel.edit.await_args_list
    assert set(edit.kwargs) == {"attachments"}


async def test_a_panel_without_art_is_posted_and_pinned_without_a_picture(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.lives.insert(GUILD_ID, new_egg(1, discord.utils.utcnow()))

    ctx = await run_setup(bot, server)

    (panel,) = panels(server)
    assert panel.attachments == []
    assert panel.pinned
    assert sent_text(ctx).startswith("♪ WiSP is set up.")


async def test_a_rerun_leaves_the_panel_alone(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    (panel,) = panels(server)

    await run_setup(bot, server)

    assert panels(server) == [panel]
    panel.pin.assert_awaited_once()
    panel.edit.assert_not_awaited()
    assert (await bot.settings.get(GUILD_ID)).house_panel_message_id == panel.id


async def test_a_rerun_pins_the_panel_again_and_gives_back_its_buttons(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    (panel,) = panels(server)
    panel.pinned = False
    panel.components = []

    await run_setup(bot, server)

    assert panels(server) == [panel]
    assert panel.pinned
    assert has_care_buttons(panel)


async def test_an_older_poke_only_panel_gets_every_care_button(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    (panel,) = panels(server)
    panel.components = button_rows(poke_view())

    await run_setup(bot, server)

    assert panels(server) == [panel]
    assert has_care_buttons(panel)
    assert panel.edit.await_args.kwargs["content"] == HOUSE_PANEL


async def test_a_deleted_panel_is_posted_again(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    (old,) = panels(server)
    del server.house_messages[old.id]

    await run_setup(bot, server)

    (panel,) = panels(server)
    assert panel is not old
    assert panel.pinned
    assert (await bot.settings.get(GUILD_ID)).house_panel_message_id == panel.id


async def test_a_panel_that_cannot_be_pinned_is_reported_where_setup_ran(
    bot: app.WispBot, server: FakeServer
) -> None:
    original = server.house.send.side_effect

    def unpinnable(*args: Any, **kwargs: Any) -> MagicMock:
        message: MagicMock = original(*args, **kwargs)
        message.pin.side_effect = discord.Forbidden(
            MagicMock(status=403), "Missing Permissions"
        )
        return message

    server.house.send.side_effect = unpinnable

    ctx = await run_setup(bot, server)

    (panel,) = panels(server)
    assert not panel.pinned
    assert (await bot.settings.get(GUILD_ID)).house_panel_message_id == panel.id
    report, answer = (call.args[0] for call in ctx.channel.send.await_args_list)
    assert report.startswith(
        "Error in setting up the Poke WiSP panel in WiSP's House: Forbidden"
    )
    assert answer.startswith("♪ WiSP is set up.")
    assert house_posts(server) == []


# ---
# studio_thread
# ---


async def test_studio_thread_returns_the_stored_thread(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)

    thread = await studio_thread(bot, GUILD_ID, "mealtime_thread_id")

    assert thread is server.thread_named(MEALTIME)
    thread.edit.assert_not_awaited()


async def test_studio_thread_unarchives(bot: app.WispBot, server: FakeServer) -> None:
    await run_setup(bot, server)
    mealtime = server.thread_named(MEALTIME)
    mealtime.archived = True

    thread = await studio_thread(bot, GUILD_ID, "mealtime_thread_id")

    assert thread is mealtime
    mealtime.edit.assert_awaited_once_with(archived=False)


async def test_studio_thread_recreates_a_deleted_thread(
    bot: app.WispBot, server: FakeServer
) -> None:
    await run_setup(bot, server)
    old = server.thread_named(MEALTIME)
    del server.threads[old.id]

    thread = await studio_thread(bot, GUILD_ID, "mealtime_thread_id")

    assert thread is not old
    assert thread is server.thread_named(MEALTIME)
    assert (await bot.settings.get(GUILD_ID)).mealtime_thread_id == thread.id
    assert len(house_posts(server)) == 1


async def test_studio_thread_rejects_an_unknown_setting(
    bot: app.WispBot,
) -> None:
    with pytest.raises(ValueError, match="frozen"):
        await studio_thread(bot, GUILD_ID, "frozen")


# ---
# Roles
# ---


async def test_roles_add_list_remove(
    bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(feeding, "refresh_rules", AsyncMock())
    ctx = make_ctx(server, bot)
    await invoke(feeding.roles_list, ctx)
    assert "No qualifying roles" in sent_text(ctx)

    for role_id in (7, 5, 7):
        ctx = make_ctx(server, bot)
        await invoke(feeding.roles_add, ctx, [make_role(role_id)])
        assert f"<@&{role_id}>" in sent_text(ctx)
    assert await bot.settings.roles(GUILD_ID) == {5, 7}

    ctx = make_ctx(server, bot)
    await invoke(feeding.roles_list, ctx)
    listed = sent_text(ctx)
    assert listed.index("<@&5>") < listed.index("<@&7>")

    ctx = make_ctx(server, bot)
    await invoke(feeding.roles_remove, ctx, [make_role(5)])
    assert sent_text(ctx) == "♪ <@&5> no longer feeds WiSP."
    assert await bot.settings.roles(GUILD_ID) == {7}


async def test_several_roles_are_added_and_removed_in_one_command(
    bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    refresh = AsyncMock()
    monkeypatch.setattr(feeding, "refresh_rules", refresh)
    levels = [make_role(role_id) for role_id in (5, 10, 20, 10)]

    ctx = make_ctx(server, bot)
    await invoke(feeding.roles_add, ctx, levels)

    assert sent_text(ctx) == "♪ <@&5>, <@&10> and <@&20> can now feed WiSP."
    assert await bot.settings.roles(GUILD_ID) == {5, 10, 20}

    ctx = make_ctx(server, bot)
    await invoke(feeding.roles_remove, ctx, [make_role(5), make_role(20)])

    assert sent_text(ctx) == "♪ <@&5> and <@&20> no longer feed WiSP."
    assert await bot.settings.roles(GUILD_ID) == {10}
    assert refresh.await_count == 2


@pytest.mark.parametrize("command", ["roles_add", "roles_remove"])
async def test_a_roles_command_with_no_role_shows_its_usage(
    bot: app.WispBot,
    server: FakeServer,
    monkeypatch: pytest.MonkeyPatch,
    command: str,
) -> None:
    refresh = AsyncMock()
    monkeypatch.setattr(feeding, "refresh_rules", refresh)
    ctx = make_ctx(server, bot)

    await invoke(getattr(feeding, command), ctx, [])

    word = command.removeprefix("roles_")
    assert sent_text(ctx) == f"♪ Usage: !wisp roles {word} @role [@role...]"
    refresh.assert_not_awaited()


# ---
# Freeze
# ---


async def test_freeze_sets_flag(bot: app.WispBot, server: FakeServer) -> None:
    ctx = make_ctx(server, bot)
    await invoke(studio.freeze, ctx)
    assert (await bot.settings.get(GUILD_ID)).frozen is True
    assert "frozen" in sent_text(ctx).lower()

    ctx = make_ctx(server, bot)
    await invoke(studio.unfreeze, ctx)
    assert (await bot.settings.get(GUILD_ID)).frozen is False
    assert "unfrozen" in sent_text(ctx).lower()


async def test_freezing_says_meters_and_chores_pause(
    bot: app.WispBot, server: FakeServer
) -> None:
    ctx = make_ctx(server, bot)
    await invoke(studio.freeze, ctx)
    assert sent_text(ctx) == (
        "♪ WiSP is frozen. His meters, chores and age pause until you unfreeze him."
    )

    ctx = make_ctx(server, bot)
    await invoke(studio.unfreeze, ctx)
    assert sent_text(ctx) == "♪ WiSP is unfrozen. His meters, chores and age run again."


# ---
# Members' slash group
# ---


def assert_guild_only(group: app_commands.Group) -> None:
    assert group.guild_only
    contexts = group.allowed_contexts
    assert contexts is not None
    assert (contexts.guild, contexts.dm_channel, contexts.private_channel) == (
        True,
        False,
        False,
    )
    installs = group.allowed_installs
    assert installs is not None
    assert (installs.guild, installs.user) == (True, False)


def test_members_group_is_open_to_everyone_in_guilds() -> None:
    assert groups.wisp.default_permissions is None
    assert_guild_only(groups.wisp)


# ---
# Extension
# ---


async def test_the_studio_commands_join_the_bot(bot: app.WispBot) -> None:
    await studio.setup(bot)

    assert bot.get_command("setup") is studio.setup_studio
    assert bot.get_command("freeze") is studio.freeze
    assert bot.get_command("unfreeze") is studio.unfreeze
    assert bot.get_command("eggs") is None
    assert bot.get_command("faq") is studio.rebuild_faq
    assert bot.get_command("roles") is None


async def test_the_feeding_role_commands_join_the_bot(bot: app.WispBot) -> None:
    await feeding.setup(bot)

    assert bot.get_command("roles") is feeding.roles
    assert bot.get_command("roles add") is feeding.roles_add
    assert bot.get_command("roles remove") is feeding.roles_remove
    assert bot.get_command("roles list") is feeding.roles_list


@pytest.mark.parametrize("command", ["roles_add", "roles_remove"])
async def test_changing_the_feeding_roles_updates_the_rules_post(
    bot: app.WispBot,
    server: FakeServer,
    monkeypatch: pytest.MonkeyPatch,
    command: str,
) -> None:
    refresh = AsyncMock()
    monkeypatch.setattr(feeding, "refresh_rules", refresh)

    await invoke(getattr(feeding, command), make_ctx(server, bot), [make_role(5)])

    refresh.assert_awaited_once_with(bot, GUILD_ID)


async def test_the_rules_post_names_the_feeding_roles(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.add_role(GUILD_ID, 7)
    await bot.settings.add_role(GUILD_ID, 5)
    tracks = make_channel(discord.TextChannel, TRACKS_ID)

    await run_setup(bot, server, tracks)

    *_sections, posted = server.live_posts(server.thread_named(FAQ))
    assert posted.content == rules_text(rules.MEAL_POINTS, {5, 7}, day=today())
    assert "・Anyone with <@&5> or <@&7> who opened /wisp board" in posted.content
    assert sends_without_pinging(posted.sent_kwargs)


def test_studio_is_a_loaded_extension() -> None:
    assert "cogs.studio" in app.EXTENSIONS


# ---
# Rules post text
# ---


def test_rules_text_is_headed_as_the_quick_rules() -> None:
    assert rules_text(rules.MEAL_POINTS, day=today()).startswith(
        "♪ Quick rules (current numbers)\n"
    )


async def test_the_rules_post_has_a_blank_line_when_the_emoji_divider_is_too_long(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bot, "emoji", lambda name: f"<a:{name}:{'9' * 19}>")
    roles = {10**18 + offset for offset in range(4)}
    for role_id in roles:
        await bot.settings.add_role(GUILD_ID, role_id)
    divider = frame_of(bot.emoji).divider
    assert text_length(
        rules_text(rules.MEAL_POINTS, roles, day=today(), divider=divider)
    ) > (MESSAGE_LIMIT)

    text = await studio.rules_post(bot, GUILD_ID)

    assert text == rules_text(rules.MEAL_POINTS, roles, day=today(), divider="")
    assert "One WiSP per server: share music and he grows.\n\nWho can" in text
    assert SEPARATOR not in text and "<a:" not in text
    assert text_length(text) < MESSAGE_LIMIT


async def test_the_rules_post_has_the_footer_bar_divider_when_it_fits(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bot, "emoji", lambda name: f"<:{name}:1564444125976068186>")

    text = await studio.rules_post(bot, GUILD_ID)

    divider = frame_of(bot.emoji).divider
    assert text == rules_text(rules.MEAL_POINTS, day=today(), divider=divider)
    assert f"he grows.\n{divider}\nWho can" in text
    assert divider.count("<:") == 5 and ":wisp_waveform:" in divider
    assert text_length(text) < MESSAGE_LIMIT


async def test_the_rules_post_has_the_plain_divider_without_the_emojis(
    bot: app.WispBot,
) -> None:
    text = await studio.rules_post(bot, GUILD_ID)

    assert text == rules_text(rules.MEAL_POINTS, day=today())
    assert SEPARATOR in text


def test_rules_text_fits_one_message() -> None:
    assert text_length(rules_text(rules.MEAL_POINTS, day=today())) < MESSAGE_LIMIT
    biggest = {kind: rules.MEAL_POINTS_MAX for kind in TrackKind}
    assert text_length(rules_text(biggest, day=today())) < MESSAGE_LIMIT


def test_rules_text_fits_with_every_number_at_four_digits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in (
        "DAILY_MEAL_CAP",
        "MEET_AFTER_DAYS",
        "NAME_MAX",
        "OLD_FOGEY_AT_DAY",
        "FAREWELL_AT_DAY",
        "LAST_EMBER_GIFTS",
        "EGG_FOOD_NEEDED",
        "COAL_EGG_FOOD",
        "GIFT_COST",
        "BOND_PER_KEPT_GIFT",
        "COLLECTION_BOND_BONUS",
        "PLAYS_PER_DAY",
        "SICK_EXTRA_MEAL_CAP",
        "CHAT_CREDITS_PER_DAY",
        "POKE_CREDITS_PER_DAY",
        "WELLBEING_PER_CHAT",
        "WELLBEING_PER_SNACK",
        "WELLBEING_PER_GIFT",
        "HEALTH_PER_CLEANUP",
        "WELLBEING_PER_POKE",
        "WELLBEING_PER_PLAY",
        "ROCKSTAR_WELLBEING",
        "MEDICINE_COST",
        "CHAT_POINTS",
    ):
        monkeypatch.setattr(rules, name, 9999)
    for name in (
        "HEALTH_PENALTY",
        "WELLBEING_PENALTY",
        "TANTRUM_WELLBEING_PENALTY",
        "LIGHTS_WELLBEING_PENALTY",
    ):
        monkeypatch.setattr(rules, name, 9999.0)
    for name in (
        "SICK_FOR",
        "SNIFFLES_FOR",
        "HEALTH_STRETCH",
        "WELLBEING_STRETCH",
        "MESS_LEFT_FOR",
        "ROCKSTAR_WELLBEING_FOR",
    ):
        monkeypatch.setattr(rules, name, timedelta(hours=9999))
    for name in ("TANTRUM_WINDOW", "LIGHTS_WINDOW", "POX_HEALED_PER_MEAL_POINT"):
        monkeypatch.setattr(rules, name, timedelta(minutes=9999))
    monkeypatch.setattr(
        rules, "CHORE_POINTS", {chore: 9999 for chore in rules.CHORE_POINTS}
    )
    monkeypatch.setattr(
        rules,
        "BOND_TIERS",
        (("New face", 0), ("Familiar", 9999), ("Friend", 9999), ("Bandmate", 9999)),
    )
    monkeypatch.setattr(
        rules, "BAN_LADDER", (timedelta(days=9999), timedelta(days=9999), None)
    )

    many_roles = [10**19 + index for index in range(10)]
    text = rules_text({kind: 9999 for kind in TrackKind}, many_roles, day=today())

    assert "9999" in text
    assert "or 8 more" in text
    assert text_length(text) < MESSAGE_LIMIT


def test_rules_text_fits_with_many_long_feeding_roles() -> None:
    biggest = {kind: rules.MEAL_POINTS_MAX for kind in TrackKind}
    for roles_set in range(0, 12):
        roles = [10**19 + index for index in range(roles_set)]
        assert text_length(rules_text(biggest, roles, day=today())) < MESSAGE_LIMIT


@pytest.mark.parametrize(
    ("roles", "line"),
    [
        ((), "・Anyone with a role that can feed WiSP who opened /wisp board"),
        ((7,), "・Anyone with <@&7> who opened /wisp board"),
        ((9, 7), "・Anyone with <@&7> or <@&9> who opened /wisp board"),
        ((9, 7, 8), "・Anyone with <@&7>, <@&8> or 1 more who opened /wisp board"),
    ],
)
def test_rules_text_names_the_feeding_roles(roles: tuple[int, ...], line: str) -> None:
    text = rules_text(rules.MEAL_POINTS, roles, day=today())

    section = text.split("\nWho can feed him and earn WC\n")[1].split("\n\n")[0]
    assert section == line
    assert "Active Lounger" not in text


def test_rules_text_shows_the_food_values_it_is_given() -> None:
    text = rules_text({TrackKind.VIIBR: 12, TrackKind.SUNO: 1}, day=today())

    assert "・viibrmusic.com track: 12 meal points" in text
    assert "・Suno track: 1 meal point" in text


def test_rules_text_has_meters_vault_life_and_talking_sections() -> None:
    text = rules_text(rules.MEAL_POINTS, day=today())

    for heading in (
        "His meters",
        "The ViiBR Vault",
        "His life",
        "Talking to WiSP",
    ):
        assert f"\n{heading}\n" in text, heading
    assert "The Lunchbox" not in text
    assert "/wisp vault" in text
    assert "・New WiSP: WC and snacks reset" in text
    assert "Old Fogey" in text
    assert "Last Ember" in text
    assert "coal" in text
    assert "neglect" in text
    assert "Mention or reply to him in WiSP's House" in text
    assert "your lunchbox" not in text.lower()


def test_rules_text_points_to_the_snack_pack_and_wisps_lunchbox() -> None:
    text = rules_text(rules.MEAL_POINTS, day=today())

    section = text.split("\nThe ViiBR Vault\n")[1].split("\n\n")[0]
    assert (
        "・/wisp snackpack: your snacks and keepsakes. "
        "/wisp lunchbox: his favorites and gifts" in section
    )


def test_rules_text_explains_the_two_meters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rules, "PLAYS_PER_DAY", 4)

    text = rules_text(rules.MEAL_POINTS, day=today())

    section = text.split("\nHis meters\n")[1].split("\n\n")[0]
    health, wellbeing = section.split("\n")
    assert health.startswith(
        "・Health: tracks, cleanups. A track fills more when fewer feed. "
    )
    assert "6 h with no track costs 8" in health
    assert "Hangry when low, dies at 0" in health
    assert wellbeing.startswith(
        "・Wellbeing: chats (3 a day), pokes (3 a day), duels (4 a day), snacks, "
        "gifts"
    )
    assert "lonely" in wellbeing and "never hurt" in wellbeing
    assert "Rockstar: 80 for 4 days" in wellbeing
    for old in ("Hunger", "Happy", "Care", "drain", "Mood"):
        assert old not in text, old
    assert "\nWho can feed him and earn WC\n" in text


def test_rules_text_explains_the_chores(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rules, "MEDICINE_COST", 13)
    monkeypatch.setattr(rules, "MESS_LEFT_FOR", timedelta(hours=5))
    monkeypatch.setattr(rules, "TANTRUM_WELLBEING_PENALTY", 17.0)

    text = rules_text(rules.MEAL_POINTS, day=RULES_DAY)

    section = text.split("\nChores\n")[1].split("\n\n")[0]
    assert "First press wins WC" in section
    assert "Clean up his mess in 5 h or he catches a cold" in section
    assert "medicine (13 WC) cures it" in section
    assert "5 h" in section
    assert "Scold a tantrum in 4 h or Wellbeing drops 17" in section
    # 7am, 1pm and 10pm Pacific on RULES_DAY.
    naps = ", ".join(
        timestamp(datetime(2026, 11, day, hour, tzinfo=UTC))
        for day, hour in ((2, 15), (2, 21), (3, 6))
    )
    assert f"Lights off at naps ({naps}) in 4 h" in section
    assert "UTC" not in section and "Pacific" not in section


def test_rules_text_chore_numbers_come_from_the_rules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(chores, "NAP_LOCAL_HOURS", (17, 1, 12))
    monkeypatch.setattr(rules, "TANTRUM_WINDOW", timedelta(minutes=43))
    monkeypatch.setattr(rules, "LIGHTS_WINDOW", timedelta(minutes=47))
    monkeypatch.setattr(rules, "LIGHTS_WELLBEING_PENALTY", 53.0)
    monkeypatch.setattr(rules, "HEALTH_STRETCH", timedelta(hours=59))
    monkeypatch.setattr(rules, "HEALTH_PENALTY", 61.0)
    monkeypatch.setattr(rules, "ROCKSTAR_WELLBEING", 67)
    monkeypatch.setattr(rules, "ROCKSTAR_WELLBEING_FOR", timedelta(days=71))

    text = rules_text(rules.MEAL_POINTS, day=RULES_DAY)

    section = text.split("\nChores\n")[1].split("\n\n")[0]
    # 1am, 12pm and 5pm Pacific on RULES_DAY.
    naps = ", ".join(
        timestamp(datetime(2026, 11, day, hour, tzinfo=UTC))
        for day, hour in ((2, 9), (2, 20), (3, 1))
    )
    assert f"naps ({naps})" in section
    for number in ("43", "47", "53"):
        assert number in section, number
    meters = text.split("\nHis meters\n")[1].split("\n\n")[0]
    for number in ("59", "61", "67", "71"):
        assert number in meters, number


def test_rules_text_explains_monster_pox_and_the_bigger_meal_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rules, "DAILY_MEAL_CAP", 20)
    monkeypatch.setattr(rules, "SICK_EXTRA_MEAL_CAP", 7)
    monkeypatch.setattr(rules, "SICK_FOR", timedelta(hours=36))
    monkeypatch.setattr(rules, "POX_HEALED_PER_MEAL_POINT", timedelta(minutes=20))

    text = rules_text(rules.MEAL_POINTS, day=today())

    assert "・Each link feeds him once, for WC. Up to 20 a day" in text
    pox = next(line for line in text.split("\n") if "Monster Pox" in line)
    assert pox.startswith("・Once, as a Baby or Child: Monster Pox")
    assert "before Adult" not in pox
    assert "Monster Pox, 36 h max, 20 min off per meal point" in pox
    assert "faster drain" not in pox.lower()
    assert "He can't die" in pox
    assert "tracks count up to 27 a day" in pox


def test_rules_text_does_not_say_talking_earns_no_points() -> None:
    text = rules_text(rules.MEAL_POINTS, day=today())

    assert "no bond or points" not in text
    assert "Talking earns no bond" in text
    assert "・First chat or poke each day earns 1 WC" in text


def test_rules_text_chat_points_come_from_the_rules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rules, "CHAT_POINTS", 3)

    assert "・First chat or poke each day earns 3 WC" in rules_text(
        rules.MEAL_POINTS, day=today()
    )


def test_rules_text_explains_gifts_with_numbers_from_the_rules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rules, "GIFT_COST", 107)
    monkeypatch.setattr(rules, "BOND_PER_KEPT_GIFT", 109)
    monkeypatch.setattr(rules, "COLLECTION_BOND_BONUS", 113)

    text = rules_text(rules.MEAL_POINTS, day=today())

    section = text.split("\nThe ViiBR Vault\n")[1].split("\n\n")[0]
    assert "snacks and gifts" in section
    assert "・Gifts cost 107 WC and he might not keep them" in section
    assert "・/wisp vault spends WC on snacks and gifts" in section
    assert (
        "He keeps 2 a day: 109 bond each" in section
        and "+113 for a full set" in section
    )
    assert "New Wisps start over" in section


def test_rules_text_covers_every_topic() -> None:
    text = rules_text(rules.MEAL_POINTS, day=today())
    for phrase in (
        "a role that can feed WiSP",
        "/wisp board",
        "Suno",
        "viibrmusic.com",
        "track drop",
        "bond",
        "/wisp snackpack",
        "banned",
    ):
        assert phrase in text, phrase
    for tier, _needed in rules.BOND_TIERS:
        assert tier in text


def test_rules_text_uses_bot_style() -> None:
    text = rules_text(rules.MEAL_POINTS, day=today())
    assert "・" in text
    assert "♪" in text
    assert SEPARATOR in text
    assert not re.search(EMOJI, text.replace(SEPARATOR, ""))


def test_rules_text_numbers_come_from_the_rules(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(rules, "MEAL_POINTS", {TrackKind.VIIBR: 41, TrackKind.SUNO: 43})
    monkeypatch.setattr(rules, "DAILY_MEAL_CAP", 47)
    monkeypatch.setattr(rules, "PLAYS_PER_DAY", 109)
    monkeypatch.setattr(rules, "SICK_EXTRA_MEAL_CAP", 113)
    monkeypatch.setattr(rules, "SICK_FOR", timedelta(hours=127))
    monkeypatch.setattr(rules, "MEET_AFTER_DAYS", 53)
    monkeypatch.setattr(
        rules,
        "BOND_TIERS",
        (("New face", 0), ("Familiar", 59), ("Friend", 61), ("Bandmate", 67)),
    )
    monkeypatch.setattr(
        rules,
        "BAN_LADDER",
        (timedelta(days=71), timedelta(days=73), None),
    )
    monkeypatch.setattr(rules, "NAME_MAX", 79)
    monkeypatch.setattr(rules, "OLD_FOGEY_AT_DAY", 83)
    monkeypatch.setattr(rules, "FAREWELL_AT_DAY", 89)
    monkeypatch.setattr(rules, "LAST_EMBER_GIFTS", 97)
    monkeypatch.setattr(rules, "EGG_FOOD_NEEDED", 101)
    monkeypatch.setattr(rules, "COAL_EGG_FOOD", 103)

    text = rules_text(rules.MEAL_POINTS, day=today())

    for number in (41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97, 101, 103):
        assert str(number) in text, number
    for number in (109, 127, 160):
        assert str(number) in text, number
    assert "permanent" in text


# ---
# Picture files are closed
# ---


def spec_named(name: str) -> studio.StudioThread:
    return next(spec for spec in studio.STUDIO_THREADS if spec.name == name)


def kept_files(mock: AsyncMock, field: str) -> list[discord.File]:
    """The files each call to `mock` was given in `field`, a file or a list."""
    files: list[discord.File] = []
    for call in mock.await_args_list:
        given = call.kwargs.get(field)
        files.extend(given if isinstance(given, list) else [given] if given else [])
    return files


@pytest.mark.parametrize("fails", [False, True])
async def test_a_new_threads_banner_is_closed_after_creating_it(
    bot: app.WispBot, art_dir: Path, fails: bool
) -> None:
    add_thumbnails(art_dir)
    forum = MagicMock(spec=discord.ForumChannel)
    forum.guild = MagicMock(spec=discord.Guild, id=GUILD_ID)
    created = MagicMock()
    created.thread.id = 7001
    created.message.id = 7002
    forum.create_thread = AsyncMock(
        side_effect=(
            discord.HTTPException(MagicMock(status=500), "boom") if fails else None
        ),
        return_value=created,
    )

    if fails:
        with pytest.raises(discord.HTTPException):
            await studio._create_thread(bot, forum, spec_named(MEALTIME))
    else:
        await studio._create_thread(bot, forum, spec_named(MEALTIME))

    (banner,) = kept_files(forum.create_thread, "file")
    assert banner.filename == UPLOADED[MEALTIME]
    assert banner.fp.closed


@pytest.mark.parametrize("fails", [False, True])
async def test_an_added_banner_is_closed_after_the_edit(
    bot: app.WispBot, art_dir: Path, fails: bool
) -> None:
    add_thumbnails(art_dir)
    bot.report_error = AsyncMock()  # type: ignore[method-assign]
    starter = MagicMock(spec=discord.Message)
    starter.attachments = []
    starter.edit = AsyncMock(
        side_effect=(
            discord.HTTPException(MagicMock(status=500), "boom") if fails else None
        )
    )
    thread = MagicMock(spec=discord.Thread)
    thread.fetch_message = AsyncMock(return_value=starter)

    await studio._set_banner(
        bot, MagicMock(spec=discord.Guild), thread, spec_named(MEALTIME)
    )

    (banner,) = kept_files(starter.edit, "attachments")
    assert banner.filename == UPLOADED[MEALTIME]
    assert banner.fp.closed
    assert bot.report_error.await_count == (1 if fails else 0)


@pytest.mark.parametrize("failing", [None, 0, 3])
async def test_every_faq_picture_is_closed_after_its_post(
    bot: app.WispBot, failing: int | None
) -> None:
    thread = MagicMock(spec=discord.Thread)
    thread.id = 4242
    posts = 0

    async def send(*_args: Any, **_kwargs: Any) -> MagicMock:
        nonlocal posts
        posts += 1
        if posts - 1 == failing:
            raise discord.HTTPException(MagicMock(status=500), "boom")
        return MagicMock(spec=discord.Message, id=5000 + posts)

    thread.send = AsyncMock(side_effect=send)
    thread.get_partial_message.return_value.edit = AsyncMock()

    if failing is None:
        await faq.fill_faq(bot, GUILD_ID, thread, "the rules")
    else:
        with pytest.raises(discord.HTTPException):
            await faq.fill_faq(bot, GUILD_ID, thread, "the rules")

    pictures = kept_files(thread.send, "file")
    assert len(pictures) == (len(FAQ_PICTURES) if failing is None else failing + 1)
    assert all(picture.fp.closed for picture in pictures)


@pytest.mark.parametrize("name", [VAULT, HALL, SHOP])
async def test_an_old_title_banner_is_taken_off_and_other_pictures_stay(
    bot: app.WispBot, name: str
) -> None:
    spec = spec_named(name)
    banner = MagicMock(spec=discord.Attachment)
    banner.filename = "wisp-studio-rooms_leaderboard_1a2b3c4d.png"
    other = MagicMock(spec=discord.Attachment)
    other.filename = "shelf.png"
    starter = MagicMock(spec=discord.Message, content="", attachments=[banner, other])
    starter.edit = AsyncMock()
    thread = MagicMock(spec=discord.Thread)
    thread.fetch_message = AsyncMock(return_value=starter)

    await studio._set_banner(bot, MagicMock(spec=discord.Guild), thread, spec)

    edit = starter.edit.await_args.kwargs
    assert (edit["content"], edit["attachments"]) == (spec.content, [other])


async def test_a_post_with_no_banner_left_is_not_edited(bot: app.WispBot) -> None:
    starter = MagicMock(spec=discord.Message, content="hi", attachments=[])
    starter.edit = AsyncMock()
    thread = MagicMock(spec=discord.Thread)
    thread.fetch_message = AsyncMock(return_value=starter)

    await studio._set_banner(
        bot, MagicMock(spec=discord.Guild), thread, spec_named(VAULT)
    )

    starter.edit.assert_not_awaited()
