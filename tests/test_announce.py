"""Tests for Wisp's House announcements, the next life and pinned messages.

Discord objects are fakes; the repositories are the real ones.
"""

import logging
from collections.abc import Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pymysql
import pytest

import app
from ai.chain import AllProvidersFailed
from ai.prompt import Prompt
from cogs import announce
from cogs import assets as art
from cogs import pictures
from cogs.announce import (
    BEGIN_AGAIN,
    BEGIN_ID,
    begin_again,
    begin_view,
    edit_in_house,
    general_news,
    lay_first_egg,
    post_events,
    post_in_house,
    show_in_thread,
    winner_text,
)
from cogs.assets import MOOD_GIFS
from cogs.lifetest_runs import LifeTestRun
from cogs.pictures import life_image
from cogs.speech import FEED_ID, PLAY_ID, POKE_ID, VAULT_ID
from db.activity import ActivityRepo, InteractionKind
from db.badges import BadgeRepo
from db.database import Database
from db.gifts import GiftRepo
from db.keepsakes import KeepsakeRepo
from db.lives import LifeRepo
from db.notes import NoteRepo
from db.players import PlayerRepo
from db.settings import SettingsRepo
from db.story import LifeStoryRepo
from wisp import rules
from wisp.life import Event, EventKind, Life, Meter, Mood, Phase, new_egg
from wisp.lines import LINES, Moment
from wisp.links import Track, TrackKind
from wisp.rules import Stage
from wisp.story import EntryKind

GUILD_ID = 100
FORUM_ID = 10
HOUSE_ID = 20
GENERAL_ID = 21
STATUS_ID = 60
TRACKS_ID = 22
BOARD_ID = 61
STATUS_MESSAGE_ID = 777
BOARD_MESSAGE_ID = 778
REPOSTED_ID = 888
NAMED = 1
MEMBER = 2
NAMELESS = 3
FOURTH = 4

# ---
# Fakes
# ---


class FakeThread:
    """A Studio thread whose stored message can be edited, lost or reposted."""

    def __init__(self, thread_id: int) -> None:
        self.reposted = MagicMock(spec=discord.Message)
        self.reposted.id = REPOSTED_ID
        self.reposted.pin = AsyncMock()
        self.edit: Any = AsyncMock()
        partial = MagicMock(spec=discord.PartialMessage)
        partial.edit = self.edit
        self.thread = MagicMock(spec=discord.Thread)
        self.thread.id = thread_id
        self.thread.parent_id = FORUM_ID
        self.thread.archived = False
        self.thread.send = AsyncMock(return_value=self.reposted)
        self.thread.get_partial_message.return_value = partial


class FakeServer:
    """A guild with Wisp's House and the Status and Vault threads."""

    def __init__(self) -> None:
        self.house = MagicMock(spec=discord.TextChannel)
        self.house.send = AsyncMock()
        self.general = MagicMock(spec=discord.TextChannel)
        self.general.send = AsyncMock()
        self.status = FakeThread(STATUS_ID)
        self.board = FakeThread(BOARD_ID)
        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = GUILD_ID
        self.guild.get_channel_or_thread.side_effect = {
            HOUSE_ID: self.house,
            GENERAL_ID: self.general,
        }.get
        self.members: dict[int, MagicMock] = {}
        self.guild.get_member.side_effect = self.members.get

    async def fetch_channel(self, channel_id: int) -> MagicMock:
        threads = {STATUS_ID: self.status.thread, BOARD_ID: self.board.thread}
        if channel_id not in threads:
            raise discord.NotFound(MagicMock(status=404), "Unknown Channel")
        return threads[channel_id]


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


@pytest.fixture
def bot(
    db: Database, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> Iterator[app.WispBot]:
    wisp_bot = app.WispBot()
    wisp_bot.settings = SettingsRepo(db)
    wisp_bot.lives = LifeRepo(db)
    wisp_bot.story = LifeStoryRepo(db)
    wisp_bot.players = PlayerRepo(db)
    wisp_bot.activity_log = ActivityRepo(db)
    wisp_bot.keepsakes = KeepsakeRepo(db)
    wisp_bot.gifts = GiftRepo(db)
    wisp_bot.badges = BadgeRepo(db)
    wisp_bot.notes = NoteRepo(db)
    monkeypatch.setattr(wisp_bot, "get_guild", lambda _id: server.guild)
    monkeypatch.setattr(wisp_bot, "fetch_channel", server.fetch_channel)
    yield wisp_bot


@pytest.fixture(autouse=True)
def ai(bot: app.WispBot, monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """Wisp's AI voice, answering with no words so goodbyes stay canned."""
    complete = AsyncMock(return_value="")
    monkeypatch.setattr(bot.ai, "complete", complete)
    return complete


@pytest.fixture(autouse=True)
async def configured(bot: app.WispBot) -> None:
    await bot.settings.update(
        GUILD_ID,
        house_channel_id=HOUSE_ID,
        studio_forum_id=FORUM_ID,
        status_thread_id=STATUS_ID,
        status_message_id=STATUS_MESSAGE_ID,
        vault_thread_id=BOARD_ID,
        vault_message_id=BOARD_MESSAGE_ID,
    )


async def show_status(
    bot: app.WispBot,
    content: str = "card",
    view: discord.ui.View | None = None,
    image: Path | None = None,
) -> None:
    await show_in_thread(
        bot,
        GUILD_ID,
        "status_thread_id",
        "status_message_id",
        content,
        "status card",
        view,
        image,
    )


async def show_board(bot: app.WispBot, content: str = "board") -> None:
    await show_in_thread(
        bot,
        GUILD_ID,
        "vault_thread_id",
        "vault_message_id",
        content,
        "ViiBR Vault card",
    )


def not_found() -> discord.NotFound:
    return discord.NotFound(MagicMock(status=404), "Unknown Message")


def forbidden() -> discord.Forbidden:
    return discord.Forbidden(MagicMock(status=403), "Missing Access")


# ---
# Editing and reposting
# ---


async def test_stored_message_is_edited_without_pinging(
    bot: app.WispBot, server: FakeServer
) -> None:
    await show_status(bot, "hello")

    server.status.thread.get_partial_message.assert_called_once_with(STATUS_MESSAGE_ID)
    server.status.edit.assert_awaited_once()
    kwargs = server.status.edit.await_args.kwargs
    assert kwargs["content"] == "hello"
    assert kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )
    server.status.thread.send.assert_not_awaited()
    server.house.send.assert_not_awaited()


async def test_each_display_uses_its_own_thread_and_message(
    bot: app.WispBot, server: FakeServer
) -> None:
    await show_board(bot, "the board")

    server.board.thread.get_partial_message.assert_called_once_with(BOARD_MESSAGE_ID)
    assert server.board.edit.await_args.kwargs["content"] == "the board"
    server.status.edit.assert_not_awaited()


async def test_lost_message_is_reposted_pinned_and_stored(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.board.edit.side_effect = not_found()

    await show_board(bot, "the board")

    send = server.board.thread.send
    send.assert_awaited_once()
    assert send.await_args.args == ("the board",)
    assert send.await_args.kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )
    server.board.reposted.pin.assert_awaited_once()
    settings = await bot.settings.get(GUILD_ID)
    assert settings.vault_message_id == REPOSTED_ID
    assert settings.status_message_id == STATUS_MESSAGE_ID
    server.house.send.assert_not_awaited()


async def test_no_stored_message_posts_one(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, status_message_id=None)

    await show_status(bot)

    server.status.edit.assert_not_awaited()
    server.status.thread.send.assert_awaited_once()
    assert (await bot.settings.get(GUILD_ID)).status_message_id == REPOSTED_ID


async def test_a_view_rides_along_on_the_edit(
    bot: app.WispBot, server: FakeServer
) -> None:
    view = discord.ui.View(timeout=None)

    await show_status(bot, view=view)

    assert server.status.edit.await_args.kwargs["view"] is view


async def test_a_view_rides_along_on_the_repost(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.status.edit.side_effect = not_found()
    view = discord.ui.View(timeout=None)

    await show_status(bot, view=view)

    assert server.status.thread.send.await_args.kwargs["view"] is view


async def test_without_a_view_the_message_keeps_its_buttons(
    bot: app.WispBot, server: FakeServer
) -> None:
    await show_status(bot)
    server.status.edit.side_effect = not_found()
    await show_status(bot)

    assert "view" not in server.status.edit.await_args.kwargs
    assert "view" not in server.status.thread.send.await_args.kwargs


# ---
# Pictures
# ---


def picture(tmp_path: Path, name: str) -> Path:
    path = tmp_path / f"{name}.png"
    path.write_bytes(b"png")
    return path


def attached(kwargs: dict[str, Any]) -> list[str]:
    files: list[discord.File] = kwargs.get("attachments", [])
    for file in files:
        file.close()
    return [file.filename for file in files]


async def test_a_picture_is_attached_on_the_first_edit(
    bot: app.WispBot, server: FakeServer, tmp_path: Path
) -> None:
    await show_status(bot, image=picture(tmp_path, "egg"))

    assert attached(server.status.edit.await_args.kwargs) == ["egg.png"]


async def test_an_unchanged_picture_is_not_uploaded_again(
    bot: app.WispBot, server: FakeServer, tmp_path: Path
) -> None:
    egg = picture(tmp_path, "egg")
    await show_status(bot, image=egg)
    await show_status(bot, "next tick", image=egg)

    first, second = server.status.edit.await_args_list
    assert attached(first.kwargs) == ["egg.png"]
    assert second.kwargs["content"] == "next tick"
    assert "attachments" not in second.kwargs


async def test_a_new_picture_replaces_the_old_one(
    bot: app.WispBot, server: FakeServer, tmp_path: Path
) -> None:
    await show_status(bot, image=picture(tmp_path, "egg"))
    await show_status(bot, image=picture(tmp_path, "baby"))

    assert attached(server.status.edit.await_args.kwargs) == ["baby.png"]


async def test_a_new_card_message_gets_the_picture_again(
    bot: app.WispBot, server: FakeServer, tmp_path: Path
) -> None:
    egg = picture(tmp_path, "egg")
    await show_status(bot, image=egg)
    await bot.settings.update(GUILD_ID, status_message_id=STATUS_MESSAGE_ID + 1)

    await show_status(bot, image=egg)

    server.status.thread.get_partial_message.assert_called_with(STATUS_MESSAGE_ID + 1)
    assert attached(server.status.edit.await_args.kwargs) == ["egg.png"]


async def test_a_reposted_card_carries_its_picture(
    bot: app.WispBot, server: FakeServer, tmp_path: Path
) -> None:
    server.status.edit.side_effect = not_found()

    await show_status(bot, image=picture(tmp_path, "egg"))

    art = server.status.thread.send.await_args.kwargs["file"]
    art.close()
    assert art.filename == "egg.png"


def refuse_pictures(field: str) -> Any:
    """A Discord call that refuses any picture and accepts plain text."""

    def call(*_args: Any, **kwargs: Any) -> None:
        if field in kwargs:
            raise forbidden()

    return call


async def test_a_refused_picture_still_updates_the_card_text(
    bot: app.WispBot, server: FakeServer, tmp_path: Path
) -> None:
    server.status.edit.side_effect = refuse_pictures("attachments")

    await show_status(bot, "the text", image=picture(tmp_path, "egg"))

    with_picture, without = server.status.edit.await_args_list
    assert attached(with_picture.kwargs) == ["egg.png"]
    assert without.kwargs["content"] == "the text"
    assert "attachments" not in without.kwargs
    (report,) = server.status.thread.send.await_args.args
    assert report.startswith("Error in attaching the status card picture: Forbidden")
    server.house.send.assert_not_awaited()


async def test_a_refused_picture_is_reported_once_per_streak_and_tried_again(
    bot: app.WispBot, server: FakeServer, tmp_path: Path
) -> None:
    egg = picture(tmp_path, "egg")
    server.status.edit.side_effect = refuse_pictures("attachments")
    await show_status(bot, image=egg)
    await show_status(bot, image=egg)
    assert server.status.edit.await_count == 4
    assert server.status.thread.send.await_count == 1

    server.status.edit.side_effect = None
    await show_status(bot, image=egg)
    assert attached(server.status.edit.await_args.kwargs) == ["egg.png"]
    await show_status(bot, image=egg)
    assert "attachments" not in server.status.edit.await_args.kwargs

    server.status.edit.side_effect = refuse_pictures("attachments")
    await show_status(bot, image=picture(tmp_path, "baby"))
    assert server.status.thread.send.await_count == 2


async def test_a_picture_failure_does_not_hide_a_card_failure(
    bot: app.WispBot, server: FakeServer, tmp_path: Path
) -> None:
    server.status.edit.side_effect = refuse_pictures("attachments")
    await show_status(bot, image=picture(tmp_path, "egg"))

    server.status.edit.side_effect = forbidden()
    await show_status(bot)

    reports = [call.args[0] for call in server.status.thread.send.await_args_list]
    assert [report.split(":")[0] for report in reports] == [
        "Error in attaching the status card picture",
        "Error in updating the status card",
    ]


async def test_a_reposted_card_whose_picture_is_refused_is_posted_as_text(
    bot: app.WispBot, server: FakeServer, tmp_path: Path
) -> None:
    server.status.edit.side_effect = not_found()
    refuse = refuse_pictures("file")

    def send(*args: Any, **kwargs: Any) -> MagicMock:
        refuse(*args, **kwargs)
        return server.status.reposted

    server.status.thread.send.side_effect = send

    await show_status(bot, "the text", image=picture(tmp_path, "egg"))

    sends = server.status.thread.send.await_args_list
    sends[0].kwargs["file"].close()
    assert sends[1].args == ("the text",)
    assert "file" not in sends[1].kwargs
    assert (
        sends[2]
        .args[0]
        .startswith("Error in attaching the status card picture: Forbidden")
    )
    assert (await bot.settings.get(GUILD_ID)).status_message_id == REPOSTED_ID
    server.status.reposted.pin.assert_awaited_once()


async def test_without_a_picture_the_attachment_is_kept(
    bot: app.WispBot, server: FakeServer, tmp_path: Path
) -> None:
    await show_status(bot, image=picture(tmp_path, "egg"))
    await show_status(bot)
    await show_board(bot)

    assert "attachments" not in server.status.edit.await_args.kwargs
    assert "attachments" not in server.board.edit.await_args.kwargs


async def test_a_picture_can_be_taken_off_the_card(
    bot: app.WispBot, server: FakeServer, tmp_path: Path
) -> None:
    await show_status(bot, image=picture(tmp_path, "egg"))
    await show_in_thread(
        bot,
        GUILD_ID,
        "status_thread_id",
        "status_message_id",
        "waiting",
        "status card",
        clear_image=True,
    )
    await show_status(bot, image=picture(tmp_path, "egg"))

    first, cleared, again = server.status.edit.await_args_list
    assert [file.filename for file in first.kwargs["attachments"]] == ["egg.png"]
    assert cleared.kwargs["attachments"] == []
    assert [file.filename for file in again.kwargs["attachments"]] == ["egg.png"]


# ---
# Failures
# ---


async def test_pin_failure_is_posted_in_the_thread_and_the_message_kept(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.board.edit.side_effect = not_found()
    server.board.reposted.pin.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Permissions"
    )

    await show_board(bot)

    assert (await bot.settings.get(GUILD_ID)).vault_message_id == REPOSTED_ID
    assert server.board.thread.send.await_count == 2
    (report,) = server.board.thread.send.await_args.args
    assert report.startswith("Error in pinning the ViiBR Vault card: Forbidden")
    server.house.send.assert_not_awaited()


async def test_edit_failure_is_posted_in_the_thread_with_the_label(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.status.edit.side_effect = forbidden()

    await show_status(bot)

    server.status.thread.send.assert_awaited_once()
    (report,) = server.status.thread.send.await_args.args
    assert report.startswith("Error in updating the status card: Forbidden")
    server.house.send.assert_not_awaited()


async def test_failure_is_reported_once_per_streak(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.status.edit.side_effect = forbidden()
    await show_status(bot)
    await show_status(bot)
    assert server.status.thread.send.await_count == 1

    server.status.edit.side_effect = None
    await show_status(bot)
    server.status.edit.side_effect = forbidden()
    await show_status(bot)

    assert server.status.thread.send.await_count == 2


async def test_streaks_are_tracked_per_display(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.status.edit.side_effect = forbidden()
    server.board.edit.side_effect = forbidden()

    await show_status(bot)
    await show_board(bot)
    await show_status(bot)
    await show_board(bot)

    assert server.status.thread.send.await_count == 1
    assert server.board.thread.send.await_count == 1


async def test_unreachable_studio_is_posted_in_the_house_not_raised(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, studio_forum_id=None, status_thread_id=None)

    await show_status(bot)

    server.house.send.assert_awaited_once()
    (report,) = server.house.send.await_args.args
    assert report.startswith("Error in updating the status card: StudioError")


# ---
# Posting and editing in the House
# ---


async def test_post_in_house_returns_the_message_or_none(
    bot: app.WispBot, server: FakeServer
) -> None:
    posted = MagicMock(spec=discord.Message)
    server.house.send.return_value = posted

    assert await post_in_house(bot, GUILD_ID, "hello") is posted

    server.house.send.side_effect = [
        discord.HTTPException(MagicMock(status=500), "boom"),
        None,
    ]
    assert await post_in_house(bot, GUILD_ID, "hello") is None
    report = server.house.send.await_args.args[0]
    assert report.startswith("Error in posting to WiSP's House: HTTPException")

    await bot.settings.update(GUILD_ID, house_channel_id=None)
    assert await post_in_house(bot, GUILD_ID, "hello") is None


@pytest.mark.parametrize("fails", [False, True])
async def test_post_in_house_closes_its_picture_whether_or_not_the_send_works(
    bot: app.WispBot, server: FakeServer, tmp_path: Path, fails: bool
) -> None:
    sent: list[discord.File] = []

    async def send(*_args: Any, **kwargs: Any) -> MagicMock:
        sent.append(kwargs["file"])
        if fails:
            raise discord.HTTPException(MagicMock(status=500), "boom")
        return MagicMock(spec=discord.Message)

    server.house.send = AsyncMock(side_effect=send)
    await post_in_house(bot, GUILD_ID, "hello", picture(tmp_path, "pic"))
    assert sent[0].fp.closed


@pytest.mark.parametrize("error", [forbidden(), ValueError("bad")])
async def test_an_attached_picture_is_closed_even_when_the_send_fails(
    bot: app.WispBot, tmp_path: Path, error: Exception
) -> None:
    sent: list[discord.File] = []
    refused = [error]

    async def send(art: discord.File | None) -> MagicMock:
        if art is not None:
            sent.append(art)
            raise refused[0]
        return MagicMock(spec=discord.Message)

    display = pictures.Picture(bot, GUILD_ID, None, "message", "test")
    try:
        await display.attach(picture(tmp_path, "pic"), send)
    except ValueError:
        pass
    assert sent[0].fp.closed


async def test_an_attached_picture_is_closed_after_a_good_send(
    bot: app.WispBot, tmp_path: Path
) -> None:
    sent: list[discord.File] = []

    async def send(art: discord.File | None) -> MagicMock:
        assert art is not None
        sent.append(art)
        return MagicMock(spec=discord.Message)

    display = pictures.Picture(bot, GUILD_ID, None, "message", "test")
    await display.attach(picture(tmp_path, "pic"), send)
    assert sent[0].fp.closed


async def test_edit_in_house_takes_the_buttons_away_without_pinging(
    bot: app.WispBot, server: FakeServer
) -> None:
    post = MagicMock(spec=discord.Message)
    post.edit = AsyncMock()
    server.house.fetch_message = AsyncMock(return_value=post)

    await edit_in_house(bot, GUILD_ID, 55, "new words")

    server.house.fetch_message.assert_awaited_once_with(55)
    post.edit.assert_awaited_once()
    kwargs = post.edit.await_args.kwargs
    assert (kwargs["content"], kwargs["view"]) == ("new words", None)
    assert sends_without_pinging(kwargs)


async def test_edit_in_house_reports_a_missing_message(
    bot: app.WispBot, server: FakeServer
) -> None:
    server.house.fetch_message = AsyncMock(side_effect=not_found())

    await edit_in_house(bot, GUILD_ID, 55, "new words")

    (report,) = server.house.send.await_args.args
    assert report.startswith("Error in editing a post in WiSP's House: NotFound")


# ---
# Growing old, the farewell and the next life
# ---


@pytest.fixture
def assets(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(announce, "ASSETS_DIR", tmp_path)
    monkeypatch.setattr(pictures, "ASSETS_DIR", tmp_path)
    monkeypatch.setattr(art, "ASSETS_DIR", tmp_path)
    return tmp_path


def add_image(assets: Path, folder: str, name: str, suffix: str = ".png") -> None:
    target = assets / folder / f"{name}{suffix}"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"art")


async def ended_life(bot: app.WispBot, phase: Phase, version: int = 3) -> Life:
    now = discord.utils.utcnow()
    life = new_egg(version, now - timedelta(days=rules.FAREWELL_AT_DAY + 1))
    life.phase = phase
    life.stage = Stage.OLD_FOGEY if phase is Phase.PASSED else Stage.ADULT
    life.peak_stage = Stage.ADULT
    life.hatched_at = now - timedelta(days=rules.FAREWELL_AT_DAY)
    life.ended_at = now
    return await bot.lives.insert(GUILD_ID, life)


async def shared(bot: app.WispBot, life: Life, points: dict[int, int]) -> None:
    """Record one feed per member worth the given meal points."""
    assert life.id is not None
    for user_id, meal_points in points.items():
        track = Track(TrackKind.SUNO, f"track-{user_id}", f"https://suno.com/{user_id}")
        await bot.activity_log.record_feed(
            GUILD_ID,
            life.id,
            user_id,
            track,
            meal_points,
            user_id,
            discord.utils.utcnow(),
        )


async def known_sharers(bot: app.WispBot, server: FakeServer, life: Life) -> None:
    """Four sharers: one named for Wisp, one only a server member, two unknown."""
    await shared(bot, life, {NAMED: 10, MEMBER: 6, NAMELESS: 3, FOURTH: 1})
    await bot.players.set_name(GUILD_ID, NAMED, "Aria")
    member = MagicMock(spec=discord.Member)
    member.display_name = "Bea"
    server.members[MEMBER] = member


def said(text: str, moment: Moment, **fields: str) -> bool:
    return text in {line.format(**fields) for line in LINES[(moment, Mood.HAPPY)]}


def gift_said(text: str, name: str, version: int) -> bool:
    heading, goodbye = text.split("\n")
    return heading == f"♪ {name} gets WiSP v{version}'s Last Ember" and said(
        goodbye, Moment.LAST_EMBER, name=name, version=str(version)
    )


def sends_without_pinging(kwargs: dict[str, Any]) -> bool:
    return bool(
        kwargs["allowed_mentions"].to_dict() == discord.AllowedMentions.none().to_dict()
    )


async def current_life(bot: app.WispBot) -> Life:
    life = await bot.lives.current(GUILD_ID)
    assert life is not None
    return life


async def embers(bot: app.WispBot, user_id: int) -> list[str]:
    return [keepsake.title for keepsake in await bot.keepsakes.of(GUILD_ID, user_id)]


def asks_to_begin_again(post: Any) -> bool:
    """Whether a House post is the question, with its one Begin again button."""
    view = post.kwargs.get("view")
    if post.args[0] != BEGIN_AGAIN or view is None or view.timeout is not None:
        return False
    (button,) = view.children
    return (
        isinstance(button, discord.ui.Button)
        and (button.label, button.custom_id, button.disabled)
        == ("Begin again", BEGIN_ID, False)
        and "file" not in post.kwargs
        and sends_without_pinging(post.kwargs)
    )


async def test_farewell_posts_line_then_gifts_then_asks_to_begin_again(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "events", "farewell")
    add_image(assets, "stages", "coal_egg")
    life = await ended_life(bot, Phase.PASSED)
    await known_sharers(bot, server, life)

    await post_events(bot, GUILD_ID, [Event(EventKind.FAREWELL)])

    posts = server.house.send.await_args_list
    assert len(posts) == 5
    farewell, named, member, nameless, question = posts
    assert said(farewell.args[0], Moment.FAREWELL, version="3")
    assert farewell.kwargs["file"].filename == "farewell.png"
    assert gift_said(named.args[0], "Aria", 3)
    assert gift_said(member.args[0], "Bea", 3)
    assert gift_said(nameless.args[0], f"<@{NAMELESS}>", 3)
    assert asks_to_begin_again(question)
    assert all(sends_without_pinging(post.kwargs) for post in posts)
    assert [old.version for old in await bot.lives.history(GUILD_ID)] == [3]
    for user_id in (NAMED, MEMBER, NAMELESS):
        assert await embers(bot, user_id) == ["WiSP v3's Last Ember"]
    assert await embers(bot, FOURTH) == []


async def test_an_ending_names_the_leaderboard_winner_after_the_embers(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await ended_life(bot, Phase.PASSED)
    await shared(bot, life, {NAMED: 10})
    await bot.players.add_points(GUILD_ID, NAMED, 40)
    await bot.players.add_points(GUILD_ID, MEMBER, 55)
    await bot.players.spend(GUILD_ID, MEMBER, 50)

    await post_events(bot, GUILD_ID, [Event(EventKind.FAREWELL)])

    _farewell, _ember, winner, question = server.house.send.await_args_list
    assert winner.args[0] == winner_text(life, MEMBER, 55)
    assert winner.args[0] == (
        f"♪ <@{MEMBER}> wins WiSP v3 ・ top of the Leaderboard with 55 WC"
    )
    assert sends_without_pinging(winner.kwargs)
    assert asks_to_begin_again(question)


async def test_a_banned_top_earner_does_not_win(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await ended_life(bot, Phase.DEAD)
    await bot.players.add_points(GUILD_ID, NAMED, 40)
    await bot.players.add_points(GUILD_ID, MEMBER, 55)
    await bot.players.set_offense(GUILD_ID, MEMBER, 1, None, True)

    await post_events(bot, GUILD_ID, [Event(EventKind.DIED)])

    _died, winner, _question = server.house.send.await_args_list
    assert winner.args[0] == winner_text(life, NAMED, 40)


async def test_a_staff_test_life_has_no_winner(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await ended_life(bot, Phase.DEAD)
    await bot.players.add_points(GUILD_ID, NAMED, 40)
    life.is_test = True
    await bot.lives.save(GUILD_ID, life)

    await post_events(bot, GUILD_ID, [Event(EventKind.DIED)])

    _died, question = server.house.send.await_args_list
    assert asks_to_begin_again(question)


@pytest.mark.parametrize(
    ("phase", "event"),
    [
        (Phase.DEAD, EventKind.DIED),
        (Phase.COLD, EventKind.EGG_COLD),
        (Phase.PASSED, EventKind.FAREWELL),
    ],
)
async def test_every_ending_asks_to_begin_again_and_lays_no_egg(
    bot: app.WispBot, server: FakeServer, assets: Path, phase: Phase, event: EventKind
) -> None:
    life = await ended_life(bot, phase)

    await post_events(bot, GUILD_ID, [Event(event)])

    ending, question = server.house.send.await_args_list
    assert said(ending.args[0], Moment(event.value), version="3")
    assert "view" not in ending.kwargs
    assert asks_to_begin_again(question)
    assert (await current_life(bot)).id == life.id
    assert await bot.lives.next_version(GUILD_ID) == 4


async def test_a_stale_ending_asks_nothing(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await bot.lives.insert(GUILD_ID, new_egg(1, discord.utils.utcnow()))

    await post_events(bot, GUILD_ID, [Event(EventKind.DIED)])

    server.house.send.assert_not_awaited()


async def test_the_begin_again_button_can_be_shown_used() -> None:
    view = begin_view(disabled=True)

    (button,) = view.children
    assert isinstance(button, discord.ui.Button)
    assert (button.label, button.custom_id, button.disabled) == (
        "Begin again",
        BEGIN_ID,
        True,
    )
    assert BEGIN_ID == "wisp:begin"


async def test_begin_again_after_farewell_lays_one_coal_egg_halfway_hatched(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "stages", "coal_egg")
    life = await ended_life(bot, Phase.PASSED)
    await known_sharers(bot, server, life)
    await post_events(bot, GUILD_ID, [Event(EventKind.FAREWELL)])
    server.house.send.reset_mock()

    egg = await begin_again(bot, GUILD_ID, discord.utils.utcnow())
    again = await begin_again(bot, GUILD_ID, discord.utils.utcnow())

    assert egg is not None and again is None
    assert (egg.version, egg.phase, egg.from_coal) == (4, Phase.EGG, True)
    assert egg.egg_food == rules.COAL_EGG_FOOD == rules.EGG_FOOD_NEEDED // 2
    (coal,) = server.house.send.await_args_list
    assert said(coal.args[0], Moment.COAL_EGG, version="4")
    assert coal.kwargs["file"].filename == "coal_egg.png"
    assert sends_without_pinging(coal.kwargs)
    assert [old.version for old in await bot.lives.history(GUILD_ID)] == [4, 3]
    for user_id in (NAMED, MEMBER, NAMELESS):
        assert await embers(bot, user_id) == ["WiSP v3's Last Ember"]


async def test_begin_again_gives_embers_an_unannounced_farewell_never_gave(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await ended_life(bot, Phase.PASSED)
    await known_sharers(bot, server, life)

    await begin_again(bot, GUILD_ID, discord.utils.utcnow())

    named, member, nameless, coal = server.house.send.await_args_list
    assert gift_said(named.args[0], "Aria", 3)
    assert gift_said(member.args[0], "Bea", 3)
    assert gift_said(nameless.args[0], f"<@{NAMELESS}>", 3)
    assert said(coal.args[0], Moment.COAL_EGG, version="4")
    assert "file" not in coal.kwargs
    for user_id in (NAMED, MEMBER, NAMELESS):
        assert await embers(bot, user_id) == ["WiSP v3's Last Ember"]


async def test_banned_top_sharer_gets_no_ember(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await ended_life(bot, Phase.PASSED)
    await known_sharers(bot, server, life)
    now = discord.utils.utcnow()
    await bot.players.set_offense(GUILD_ID, MEMBER, 1, now + timedelta(days=1), False)

    await post_events(bot, GUILD_ID, [Event(EventKind.FAREWELL)])

    _farewell, named, nameless, question = [
        call.args[0] for call in server.house.send.await_args_list
    ]
    assert gift_said(named, "Aria", 3)
    assert gift_said(nameless, f"<@{NAMELESS}>", 3)
    assert question == BEGIN_AGAIN
    assert await embers(bot, MEMBER) == []
    assert await embers(bot, FOURTH) == []


async def test_expired_ban_does_not_stop_the_ember(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await ended_life(bot, Phase.PASSED)
    await known_sharers(bot, server, life)
    now = discord.utils.utcnow()
    await bot.players.set_offense(GUILD_ID, MEMBER, 1, now - timedelta(days=1), False)

    await post_events(bot, GUILD_ID, [Event(EventKind.FAREWELL)])

    assert await embers(bot, MEMBER) == ["WiSP v3's Last Ember"]


async def test_neglect_death_gives_no_gifts_and_begins_again_with_a_fresh_egg(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "stages", "coal_egg")
    life = await ended_life(bot, Phase.DEAD)
    await known_sharers(bot, server, life)

    await post_events(bot, GUILD_ID, [Event(EventKind.DIED)])
    egg = await begin_again(bot, GUILD_ID, discord.utils.utcnow())

    died, question, laid = server.house.send.await_args_list
    assert said(died.args[0], Moment.DIED, version="3")
    assert asks_to_begin_again(question)
    assert said(laid.args[0], Moment.NEW_EGG, version="4")
    assert "file" not in laid.kwargs
    assert egg is not None
    assert (egg.version, egg.from_coal, egg.egg_food) == (4, False, 0)
    assert (await current_life(bot)).id == egg.id
    for user_id in (NAMED, MEMBER, NAMELESS, FOURTH):
        assert await embers(bot, user_id) == []


@pytest.mark.parametrize(
    ("phase", "event"),
    [
        (Phase.DEAD, EventKind.DIED),
        (Phase.COLD, EventKind.EGG_COLD),
        (Phase.PASSED, EventKind.FAREWELL),
    ],
)
async def test_every_ending_drops_ill_be_bach_right_before_the_question(
    bot: app.WispBot, server: FakeServer, assets: Path, phase: Phase, event: EventKind
) -> None:
    add_image(assets, "events", "ill_be_bach")
    await ended_life(bot, phase)

    await post_events(bot, GUILD_ID, [Event(event)])

    *_, bach, question = server.house.send.await_args_list
    assert bach.args[0] == ""
    assert bach.kwargs["file"].filename == "ill_be_bach.png"
    assert "view" not in bach.kwargs
    assert sends_without_pinging(bach.kwargs)
    assert asks_to_begin_again(question)


def test_ill_be_bach_picture_is_in_the_assets() -> None:
    assert (art.ASSETS_DIR / "events" / "ill_be_bach.png").is_file()


async def test_first_life_is_a_fresh_egg_without_asking(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    now = discord.utils.utcnow()
    await bot.settings.update(GUILD_ID, launch_at=now)
    await lay_first_egg(bot, GUILD_ID, now)

    egg = await current_life(bot)
    assert (egg.version, egg.phase, egg.from_coal) == (1, Phase.EGG, False)
    (laid,) = server.house.send.await_args_list
    assert said(laid.args[0], Moment.NEW_EGG, version="1")
    assert "file" not in laid.kwargs
    (button,) = laid.kwargs["view"].children
    assert isinstance(button, discord.ui.Button)
    assert button.custom_id == "wisp:poke"


@pytest.mark.parametrize("phase", [Phase.DEAD, Phase.COLD, Phase.PASSED, Phase.EGG])
async def test_the_first_egg_is_only_for_a_server_that_never_had_a_wisp(
    bot: app.WispBot, server: FakeServer, assets: Path, phase: Phase
) -> None:
    life = await ended_life(bot, phase)
    now = discord.utils.utcnow()
    await bot.settings.update(GUILD_ID, launch_at=now)

    await lay_first_egg(bot, GUILD_ID, now)

    assert (await current_life(bot)).id == life.id
    server.house.send.assert_not_awaited()


async def test_begin_on_a_server_that_never_launched_lays_its_named_first_life(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await bot.settings.update(GUILD_ID, first_life_name="Beta")
    test = new_egg(1, discord.utils.utcnow())
    test.is_test, test.phase = True, Phase.COLD
    await bot.lives.insert(GUILD_ID, test)

    egg = await begin_again(bot, GUILD_ID, discord.utils.utcnow())

    assert egg is not None
    assert (egg.version, egg.name, egg.is_test) == (1, "Beta", False)
    assert [life.id for life in await bot.lives.history(GUILD_ID)] == [egg.id]


async def test_a_test_run_never_lays_the_first_real_life(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await bot.settings.update(GUILD_ID, first_life_name="Beta")
    bot.test_runs[GUILD_ID] = MagicMock()

    egg = await begin_again(bot, GUILD_ID, discord.utils.utcnow())

    assert egg is not None and egg.name is None


async def test_a_new_egg_is_announced_with_the_egg_picture(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "stages", "egg")
    add_image(assets, "stages", "coal_egg")
    await ended_life(bot, Phase.DEAD)

    await begin_again(bot, GUILD_ID, discord.utils.utcnow())

    (laid,) = server.house.send.await_args_list
    assert said(laid.args[0], Moment.NEW_EGG, version="4")
    assert laid.kwargs["file"].filename == "egg.png"
    assert sends_without_pinging(laid.kwargs)


@pytest.mark.parametrize("phase", [Phase.DEAD, Phase.COLD, Phase.PASSED])
async def test_the_new_egg_post_has_the_poke_button(
    bot: app.WispBot, server: FakeServer, assets: Path, phase: Phase
) -> None:
    await ended_life(bot, phase)

    await begin_again(bot, GUILD_ID, discord.utils.utcnow())

    (laid,) = server.house.send.await_args_list
    view = laid.kwargs["view"]
    (button,) = view.children
    assert isinstance(button, discord.ui.Button)
    assert (button.label, button.custom_id) == ("Poke WiSP", "wisp:poke")
    assert view.timeout is None


async def test_a_coal_egg_without_its_own_picture_shows_the_egg(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "stages", "egg")
    await ended_life(bot, Phase.PASSED)

    await begin_again(bot, GUILD_ID, discord.utils.utcnow())

    (coal,) = server.house.send.await_args_list
    assert said(coal.args[0], Moment.COAL_EGG, version="4")
    assert coal.kwargs["file"].filename == "egg.png"


@pytest.mark.parametrize(
    ("phase", "stage", "from_coal", "files", "expected"),
    [
        (Phase.EGG, Stage.EGG, False, ["egg", "coal_egg"], "egg.png"),
        (Phase.HATCHING, Stage.EGG, False, ["egg"], "egg.png"),
        (Phase.EGG, Stage.EGG, True, ["egg", "coal_egg"], "coal_egg.png"),
        (Phase.HATCHING, Stage.EGG, True, ["egg"], "egg.png"),
        (Phase.ALIVE, Stage.TEEN, False, ["egg", "teen"], "teen.png"),
        (Phase.ALIVE, Stage.OLD_FOGEY, True, ["old_fogey"], "old_fogey.png"),
        (Phase.ALIVE, Stage.ADULT, False, ["egg", "teen"], None),
        (Phase.EGG, Stage.EGG, True, ["coal_egg"], "coal_egg.png"),
        (Phase.EGG, Stage.EGG, False, [], None),
        (Phase.DEAD, Stage.ADULT, False, ["egg", "adult"], None),
    ],
)
def test_life_image_is_his_current_picture(
    assets: Path,
    phase: Phase,
    stage: Stage,
    from_coal: bool,
    files: list[str],
    expected: str | None,
) -> None:
    for name in files:
        add_image(assets, "stages", name)
    life = new_egg(1, discord.utils.utcnow())
    life.phase = phase
    life.stage = stage
    life.from_coal = from_coal

    image = life_image(life)

    assert (None if image is None else image.name) == expected


async def test_begin_again_leaves_a_living_wisp_alone(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await bot.lives.insert(GUILD_ID, new_egg(1, discord.utils.utcnow()))

    assert await begin_again(bot, GUILD_ID, discord.utils.utcnow()) is None

    assert [old.version for old in await bot.lives.history(GUILD_ID)] == [1]
    server.house.send.assert_not_awaited()


async def test_farewell_with_missing_house_is_logged_once_and_gifts_still_given(
    bot: app.WispBot,
    server: FakeServer,
    assets: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await bot.settings.update(GUILD_ID, house_channel_id=None)
    life = await ended_life(bot, Phase.PASSED)
    await known_sharers(bot, server, life)

    with caplog.at_level(logging.ERROR, logger="wisp"):
        await post_events(bot, GUILD_ID, [Event(EventKind.FAREWELL)])

    assert (await current_life(bot)).version == 3
    assert await embers(bot, NAMED) == ["WiSP v3's Last Ember"]
    server.house.send.assert_not_awaited()
    assert caplog.text.count("Error in posting to WiSP's House") == 1


async def test_grew_old_is_announced_with_its_image(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "stages", "old_fogey")
    life = new_egg(1, discord.utils.utcnow() - timedelta(days=50))
    life.phase = Phase.ALIVE
    life.health = 80.0
    life.stage = Stage.OLD_FOGEY
    life.peak_stage = Stage.ADULT
    await bot.lives.insert(GUILD_ID, life)

    await post_events(bot, GUILD_ID, [Event(EventKind.GREW_OLD, Stage.OLD_FOGEY)])

    post, ask = server.house.send.await_args_list
    assert said(post.args[0], Moment.GREW_OLD)
    assert asks_for_tv(ask.args[0])
    assert post.kwargs["file"].filename == "old_fogey.png"
    assert sends_without_pinging(post.kwargs)


async def test_last_ember_goodbye_uses_ai_then_falls_back(
    bot: app.WispBot, server: FakeServer, assets: Path, ai: AsyncMock
) -> None:
    life = await ended_life(bot, Phase.PASSED)
    await known_sharers(bot, server, life)
    await bot.notes.add(GUILD_ID, NAMED, "plays bass", discord.utils.utcnow())
    outage = AllProvidersFailed([("gemini", "timed out")])
    answers: list[str | AllProvidersFailed] = [
        "thanks for every track, Aria. the ember's yours <note>x</note>",
        outage,
        outage,
    ]
    lock_held: list[bool] = []

    async def answer(_prompt: Prompt) -> str:
        lock_held.append(bot.guild_lock(GUILD_ID).locked())
        result = answers.pop(0)
        if isinstance(result, AllProvidersFailed):
            raise result
        return result

    ai.side_effect = answer

    await post_events(bot, GUILD_ID, [Event(EventKind.FAREWELL)])

    _farewell, named, report, member, nameless, question = [
        call.args[0] for call in server.house.send.await_args_list
    ]
    assert named == (
        "♪ Aria gets WiSP v3's Last Ember\n"
        "thanks for every track, Aria. the ember's yours"
    )
    assert gift_said(member, "Bea", 3)
    assert gift_said(nameless, f"<@{NAMELESS}>", 3)
    assert question == BEGIN_AGAIN
    to_aria, to_bea, _ = [call.args[0] for call in ai.await_args_list]
    assert "WiSP v3" in to_aria.user
    assert "Aria" in to_aria.user and "plays bass" in to_aria.user
    assert "Bea" in to_bea.user and "plays bass" not in to_bea.user
    assert lock_held == [False, False, False]
    assert report == "Error in WiSP's AI voice: AllProvidersFailed: gemini: timed out"


# ---
# Milestone keepsakes
# ---


async def growing_life(
    bot: app.WispBot, *, hatched_by: int | None = None, version: int = 1
) -> Life:
    """A living Wisp, v1 unless `version` says, whose egg `hatched_by` filled."""
    life = new_egg(version, discord.utils.utcnow() - timedelta(days=3))
    life.phase = Phase.ALIVE
    life.health = 80.0
    life.stage = life.peak_stage = Stage.BABY
    life.hatched_by = hatched_by
    return await bot.lives.insert(GUILD_ID, life)


async def interacted(bot: app.WispBot, life: Life, user_id: int, ago: int) -> None:
    """Record an interaction `ago` minutes back."""
    assert life.id is not None
    await bot.activity_log.record_interaction(
        GUILD_ID,
        life.id,
        user_id,
        InteractionKind.PLAY,
        0,
        0,
        discord.utils.utcnow() - timedelta(minutes=ago),
    )


def keepsake_said(text: str, name: str, title: str) -> bool:
    heading, line = text.split("\n")
    return heading == f"♪ {name} gets {title}" and said(
        line, Moment.KEEPSAKE_WON, name=name
    )


async def test_hatching_gives_the_eggshell_to_whoever_filled_the_egg(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "keepsakes", "eggshell")
    life = await growing_life(bot, hatched_by=NAMED)
    life.phase = Phase.HATCHING
    await bot.lives.save(GUILD_ID, life)
    await bot.players.set_name(GUILD_ID, NAMED, "Aria")
    await interacted(bot, life, MEMBER, 1)

    await post_events(bot, GUILD_ID, [Event(EventKind.HATCH_STARTED)])

    cracking, won = server.house.send.await_args_list
    assert said(cracking.args[0], Moment.HATCH_STARTED, version="1")
    assert keepsake_said(won.args[0], "Aria", "WiSP v1's Eggshell")
    assert won.kwargs["file"].filename == "eggshell.png"
    assert sends_without_pinging(won.kwargs)
    assert await embers(bot, NAMED) == ["WiSP v1's Eggshell"]
    assert await embers(bot, MEMBER) == []


async def test_hatch_started_posts_its_animated_picture(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "events", "hatch_started", ".gif")
    life = await growing_life(bot, hatched_by=NAMED)
    life.phase = Phase.HATCHING
    await bot.lives.save(GUILD_ID, life)

    await post_events(bot, GUILD_ID, [Event(EventKind.HATCH_STARTED)])

    cracking = server.house.send.await_args_list[0]
    assert said(cracking.args[0], Moment.HATCH_STARTED, version="1")
    assert cracking.kwargs["file"].filename == "hatch_started.gif"


async def test_an_event_gif_beats_its_png(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "events", "hatch_started")
    add_image(assets, "events", "hatch_started", ".gif")
    life = await growing_life(bot, hatched_by=NAMED)
    life.phase = Phase.HATCHING
    await bot.lives.save(GUILD_ID, life)

    await post_events(bot, GUILD_ID, [Event(EventKind.HATCH_STARTED)])

    assert server.house.send.await_args_list[0].kwargs["file"].filename == (
        "hatch_started.gif"
    )


def add_gif(assets: Path, name: str) -> None:
    add_image(assets, MOOD_GIFS, name, ".gif")


async def lonely_post(
    bot: app.WispBot, server: FakeServer, stage: Stage
) -> tuple[str, dict[str, Any]]:
    """Post a LONELY event for a Wisp of `stage` and return the House post."""
    life = await growing_life(bot)
    life.stage = life.peak_stage = stage
    await bot.lives.save(GUILD_ID, life)
    await post_events(bot, GUILD_ID, [Event(EventKind.LONELY, stage)])
    (post,) = server.house.send.await_args_list
    return post.args[0], post.kwargs


@pytest.mark.parametrize(
    ("stage", "picture"),
    [
        (Stage.BABY, "babycry.gif"),
        (Stage.CHILD, "childcry.gif"),
        (Stage.TEEN, "teencry.gif"),
        (Stage.ADULT, "adultcry.gif"),
        (Stage.ROCKSTAR, "rockstarcry.gif"),
        (Stage.OLD_FOGEY, "oldfogeycry.gif"),
    ],
)
async def test_lonely_post_shows_his_stages_crying_gif_from_the_repo(
    bot: app.WispBot, server: FakeServer, stage: Stage, picture: str
) -> None:
    text, kwargs = await lonely_post(bot, server, stage)

    assert said(text, Moment.LONELY)
    assert kwargs["file"].filename == picture
    assert sends_without_pinging(kwargs)


def test_the_lonely_fallbacks_are_in_the_repo() -> None:
    moments = Path(announce.__file__).resolve().parent.parent / "ASSETS" / "moments"
    for name in rules.LONELY_PICTURES.values():
        assert (moments / name).is_file(), name


async def test_a_crying_gif_wins_over_the_lonely_fallback(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "moments", "grumpy", ".gif")
    add_gif(assets, "childcry")

    _, kwargs = await lonely_post(bot, server, Stage.CHILD)

    assert kwargs["file"].filename == "childcry.gif"


async def test_a_stage_without_a_crying_gif_falls_back(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "moments", "grumpy", ".gif")
    add_gif(assets, "teencry")

    _, kwargs = await lonely_post(bot, server, Stage.CHILD)

    assert kwargs["file"].filename == "grumpy.gif"


HELPER_ROLE = 24
HELP_PING = discord.AllowedMentions(
    everyone=False,
    users=False,
    roles=[discord.Object(HELPER_ROLE)],
    replied_user=False,
).to_dict()


async def test_a_lonely_post_tags_the_helper_role_and_pings_only_it(
    bot: app.WispBot, server: FakeServer
) -> None:
    role = MagicMock(spec=discord.Role, id=HELPER_ROLE)
    server.guild.get_role.side_effect = {HELPER_ROLE: role}.get
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)

    text, kwargs = await lonely_post(bot, server, Stage.TEEN)

    mention, line = text.split(" ", 1)
    assert mention == f"<@&{HELPER_ROLE}>"
    assert said(line, Moment.LONELY)
    assert kwargs["allowed_mentions"].to_dict() == HELP_PING
    assert button_ids(kwargs["view"]) == [POKE_ID, PLAY_ID, "wisp:caretakerpings"]
    switch = kwargs["view"].children[-1]
    assert isinstance(switch, discord.ui.Button)
    assert switch.label == "Caretaker pings on/off"


async def test_a_test_lifes_lonely_post_pings_nobody(
    bot: app.WispBot, server: FakeServer
) -> None:
    role = MagicMock(spec=discord.Role, id=HELPER_ROLE)
    server.guild.get_role.side_effect = {HELPER_ROLE: role}.get
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)
    life = await growing_life(bot)
    life.is_test = True
    await bot.lives.save(GUILD_ID, life)

    await post_events(bot, GUILD_ID, [Event(EventKind.LONELY, Stage.BABY)])

    (post,) = server.house.send.await_args_list
    assert said(post.args[0], Moment.LONELY)
    assert sends_without_pinging(post.kwargs)
    assert button_ids(post.kwargs["view"]) == [POKE_ID, PLAY_ID]


@pytest.mark.parametrize("kind", [EventKind.HUNGRY, EventKind.FADING, EventKind.SICK])
async def test_other_warnings_never_ping_the_helper_role(
    bot: app.WispBot, server: FakeServer, kind: EventKind
) -> None:
    role = MagicMock(spec=discord.Role, id=HELPER_ROLE)
    server.guild.get_role.side_effect = {HELPER_ROLE: role}.get
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)

    text, kwargs = await event_post(bot, server, Event(kind, Stage.TEEN))

    assert "<@&" not in text
    assert sends_without_pinging(kwargs)


def button_ids(view: discord.ui.View) -> list[str | None]:
    """The custom ids of a view's buttons, in order."""
    return [
        child.custom_id
        for child in view.children
        if isinstance(child, discord.ui.Button)
    ]


@pytest.mark.parametrize("kind", [EventKind.HUNGRY, EventKind.FADING])
async def test_a_hungry_post_carries_the_feed_button(
    bot: app.WispBot, server: FakeServer, kind: EventKind
) -> None:
    _text, kwargs = await event_post(bot, server, Event(kind, Stage.TEEN))

    assert button_ids(kwargs["view"]) == [FEED_ID]


async def test_a_post_nothing_answers_has_no_buttons(
    bot: app.WispBot, server: FakeServer
) -> None:
    _text, kwargs = await event_post(bot, server, Event(EventKind.SICK, Stage.TEEN))

    assert "view" not in kwargs


@pytest.mark.parametrize(
    ("drops", "ids"),
    [
        ([Meter.HEALTH], [FEED_ID]),
        ([Meter.WELLBEING], [POKE_ID, PLAY_ID]),
        ([Meter.HEALTH, Meter.WELLBEING], [FEED_ID, POKE_ID, PLAY_ID]),
    ],
)
async def test_a_meter_drop_post_carries_the_buttons_that_fill_it(
    bot: app.WispBot, server: FakeServer, drops: list[Meter], ids: list[str]
) -> None:
    await growing_life(bot)
    events = [
        Event(EventKind.METER_DROP, meter=meter, lost=8, value=42) for meter in drops
    ]

    await post_events(bot, GUILD_ID, events)

    post = server.house.send.await_args
    assert button_ids(post.kwargs["view"]) == ids


async def test_his_tv_wish_carries_the_vault_button(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await growing_life(bot)
    life.stage = life.peak_stage = Stage.CHILD
    await bot.lives.save(GUILD_ID, life)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.CHILD)])

    ask = server.house.send.await_args_list[-1]
    assert asks_for_tv(ask.args[0])
    (button,) = ask.kwargs["view"].children
    assert (button.label, button.custom_id) == ("ViiBR Vault", VAULT_ID)


async def test_a_lonely_post_with_no_picture_at_all_is_text_only(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_gif(assets, "teencry")

    text, kwargs = await lonely_post(bot, server, Stage.ADULT)

    assert said(text, Moment.LONELY)
    assert "file" not in kwargs


@pytest.mark.parametrize(
    ("kind", "moment", "picture"),
    [
        (EventKind.HUNGRY, Moment.HUNGRY, "rockstarannoyed.gif"),
        (EventKind.FADING, Moment.FADING, "rockstarangry.gif"),
    ],
)
async def test_hungry_is_annoyed_and_fading_is_angry(
    bot: app.WispBot,
    server: FakeServer,
    kind: EventKind,
    moment: Moment,
    picture: str,
) -> None:
    text, kwargs = await event_post(bot, server, Event(kind, Stage.ROCKSTAR))

    assert said(text, moment)
    assert kwargs["file"].filename == picture
    assert sends_without_pinging(kwargs)


@pytest.mark.parametrize("kind", [EventKind.HUNGRY, EventKind.FADING])
async def test_hungry_or_fading_without_its_gif_is_text_only(
    bot: app.WispBot, server: FakeServer, assets: Path, kind: EventKind
) -> None:
    add_gif(assets, "adultannoyed")
    add_gif(assets, "adultangry")

    _, kwargs = await event_post(bot, server, Event(kind, Stage.TEEN))

    assert "file" not in kwargs


@pytest.mark.parametrize("kind", [EventKind.HUNGRY, EventKind.FADING])
async def test_hungry_or_fading_with_no_stage_is_text_only(
    bot: app.WispBot, server: FakeServer, kind: EventKind
) -> None:
    _, kwargs = await event_post(bot, server, Event(kind))

    assert "file" not in kwargs


SICK_ART = ("sick_baby", "sick_child", "sick_teen")


async def event_post(
    bot: app.WispBot, server: FakeServer, event: Event
) -> tuple[str, dict[str, Any]]:
    """Post one event for a living Wisp of the event's stage; return the post."""
    life = await growing_life(bot)
    if event.stage is not None:
        life.stage = life.peak_stage = event.stage
    await bot.lives.save(GUILD_ID, life)
    await post_events(bot, GUILD_ID, [event])
    (post,) = server.house.send.await_args_list
    return post.args[0], post.kwargs


@pytest.mark.parametrize(
    ("stage", "picture"),
    [
        (Stage.BABY, "sick_baby.png"),
        (Stage.CHILD, "sick_child.png"),
        (Stage.TEEN, "sick_teen.png"),
    ],
)
async def test_sick_post_shows_his_stage_picture(
    bot: app.WispBot, server: FakeServer, assets: Path, stage: Stage, picture: str
) -> None:
    for name in SICK_ART:
        add_image(assets, "moments", name)

    text, kwargs = await event_post(bot, server, Event(EventKind.SICK, stage))

    assert said(text, Moment.SICK)
    assert kwargs["file"].filename == picture
    assert sends_without_pinging(kwargs)


async def test_a_sick_post_without_its_picture_is_text_only(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "moments", "sick_baby")

    text, kwargs = await event_post(bot, server, Event(EventKind.SICK, Stage.TEEN))

    assert said(text, Moment.SICK)
    assert "file" not in kwargs


def test_the_sick_pictures_are_in_the_repo() -> None:
    moments = Path(announce.__file__).resolve().parent.parent / "ASSETS" / "moments"
    assert set(rules.SICK_PICTURES) == {Stage.BABY, Stage.CHILD, Stage.TEEN}
    for name in rules.SICK_PICTURES.values():
        assert (moments / name).is_file(), name


async def test_recovered_post_shows_him_well_again(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "stages", "child")
    add_image(assets, "moments", "sick_child")

    text, kwargs = await event_post(
        bot, server, Event(EventKind.RECOVERED, Stage.CHILD)
    )

    assert said(text, Moment.RECOVERED)
    assert kwargs["file"].filename == "child.png"


@pytest.mark.parametrize(
    ("stage", "files", "expected"),
    [
        (Stage.BABY, ["stages/baby", "moments/sick_baby"], "sick_baby.png"),
        (Stage.CHILD, ["stages/child", "moments/sick_child"], "sick_child.png"),
        (Stage.TEEN, ["stages/teen", "moments/sick_teen"], "sick_teen.png"),
        (Stage.TEEN, ["stages/teen"], "teen.png"),
        (Stage.ADULT, ["stages/adult", "moments/sick_teen"], "adult.png"),
    ],
)
def test_the_card_picture_is_the_sick_one_while_sick(
    assets: Path, stage: Stage, files: list[str], expected: str
) -> None:
    for path in files:
        folder, name = path.split("/")
        add_image(assets, folder, name)
    life = new_egg(1, discord.utils.utcnow())
    life.phase = Phase.ALIVE
    life.stage = stage
    life.cold_left = rules.SICK_FOR.total_seconds()

    image = life_image(life)

    assert image is not None and image.name == expected
    life.cold_left = 0.0
    assert life_image(life) == assets / "stages" / f"{stage.value}.png"


def test_a_wisp_with_a_cold_shows_the_sick_gif(assets: Path) -> None:
    add_image(assets, "stages", "teen")
    add_image(assets, "moments", "wispsick", ".gif")
    life = new_egg(1, discord.utils.utcnow())
    life.phase = Phase.ALIVE
    life.stage = Stage.TEEN
    life.sniffles_left = rules.SNIFFLES_FOR.total_seconds()

    image = life_image(life)

    assert image is not None and image.name == "wispsick.gif"
    life.sniffles_left = 0.0
    assert life_image(life) == assets / "stages" / "teen.png"


async def test_hatched_keeps_the_baby_picture_first(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "stages", "baby")
    add_image(assets, "events", "hatched", ".gif")
    await growing_life(bot, hatched_by=NAMED)

    await post_events(bot, GUILD_ID, [Event(EventKind.HATCHED)])

    assert server.house.send.await_args_list[0].kwargs["file"].filename == "baby.png"


async def test_keepsake_art_prefers_the_animated_gif(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "keepsakes", "eggshell")
    (assets / "keepsakes" / "eggshell.gif").write_bytes(b"GIF")
    life = await growing_life(bot, hatched_by=NAMED)
    life.phase = Phase.HATCHING
    await bot.lives.save(GUILD_ID, life)

    await post_events(bot, GUILD_ID, [Event(EventKind.HATCH_STARTED)])

    _cracking, won = server.house.send.await_args_list
    assert won.kwargs["file"].filename == "eggshell.gif"


@pytest.mark.parametrize(
    "stage,title",
    [
        (Stage.CHILD, "WiSP v1's First Spark"),
        (Stage.TEEN, "WiSP v1's Teen Spark"),
        (Stage.ADULT, "WiSP v1's Adult Spark"),
        (Stage.ROCKSTAR, "WiSP v1's Guitar Pick"),
    ],
)
async def test_a_stage_up_gives_its_keepsake_to_the_latest_interactor(
    bot: app.WispBot, server: FakeServer, assets: Path, stage: Stage, title: str
) -> None:
    life = await growing_life(bot)
    await interacted(bot, life, NAMED, 30)
    await interacted(bot, life, MEMBER, 2)
    member = MagicMock(spec=discord.Member)
    member.display_name = "Bea"
    server.members[MEMBER] = member

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, stage)])

    grew, won, _ask = server.house.send.await_args_list
    assert said(grew.args[0], Moment.STAGE_UP, stage=stage.value)
    assert keepsake_said(won.args[0], "Bea", title)
    assert "file" not in won.kwargs
    assert sends_without_pinging(won.kwargs)
    assert await embers(bot, MEMBER) == [title]
    assert await embers(bot, NAMED) == []


async def test_growing_old_gives_the_time_piece(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "keepsakes", "time_piece")
    life = await growing_life(bot)
    await interacted(bot, life, NAMELESS, 1)

    await post_events(bot, GUILD_ID, [Event(EventKind.GREW_OLD, Stage.OLD_FOGEY)])

    _old, won, _ask = server.house.send.await_args_list
    title = "WiSP v1's Time Piece"
    assert keepsake_said(won.args[0], f"<@{NAMELESS}>", title)
    assert won.kwargs["file"].filename == "time_piece.png"
    assert await embers(bot, NAMELESS) == [title]


async def kept_tv(bot: app.WispBot, life: Life, stage: Stage | None) -> None:
    assert life.id is not None
    await bot.gifts.record(
        GUILD_ID,
        life.id,
        NAMED,
        "tech_tv",
        True,
        discord.utils.utcnow(),
        stage=stage,
    )


async def test_growing_airs_no_episode_on_its_own(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await growing_life(bot)
    life.stage = life.peak_stage = Stage.CHILD
    await bot.lives.save(GUILD_ID, life)
    await kept_tv(bot, life, Stage.BABY)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.CHILD)])

    texts = [call.args[0] for call in server.house.send.await_args_list]
    assert not any("Now on WiSP's TV" in text for text in texts)


def begs_for(text: str, number: int, show: str) -> bool:
    line, how = text.split("\n")
    return said(line, Moment.EPISODE_WISH) and how == (
        f"♪ WiSP wants episode {number} of {show}. Give him TV Shows with the "
        "ViiBR Vault button to play it."
    )


@pytest.mark.parametrize(
    ("stage", "bought_at", "number", "show"),
    [
        (Stage.CHILD, (Stage.BABY,), 2, "Llama Brain"),
        (Stage.TEEN, (Stage.BABY,), 2, "Llama Brain"),
        (Stage.ADULT, (Stage.BABY, Stage.CHILD, Stage.TEEN), 1, "Zephyrine Show"),
        (Stage.OLD_FOGEY, (Stage.ADULT,), 2, "Zephyrine Show"),
    ],
)
async def test_after_his_first_tv_he_begs_for_his_shows_next_episode(
    bot: app.WispBot,
    server: FakeServer,
    assets: Path,
    stage: Stage,
    bought_at: tuple[Stage, ...],
    number: int,
    show: str,
) -> None:
    add_image(assets, "gifts", f"tech_tv_{stage.value}")
    life = await growing_life(bot)
    life.stage = life.peak_stage = stage
    await bot.lives.save(GUILD_ID, life)
    for each in bought_at:
        await kept_tv(bot, life, each)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, stage)])

    _grew, ask = server.house.send.await_args_list
    assert begs_for(ask.args[0], number, show)
    assert ask.kwargs["file"].filename == f"tech_tv_{stage.value}.png"
    assert sends_without_pinging(ask.kwargs)


async def test_he_asks_for_nothing_once_this_stages_episode_is_bought(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await growing_life(bot)
    life.stage = life.peak_stage = Stage.CHILD
    await bot.lives.save(GUILD_ID, life)
    await kept_tv(bot, life, Stage.CHILD)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.CHILD)])

    (grew,) = server.house.send.await_args_list
    assert said(grew.args[0], Moment.STAGE_UP, stage="child")


@pytest.mark.parametrize("given", ["passed", "no_stage", "other_gift"])
async def test_a_tv_that_bought_no_episode_still_gets_him_asking_for_the_tv(
    bot: app.WispBot, server: FakeServer, assets: Path, given: str
) -> None:
    life = await growing_life(bot)
    assert life.id is not None
    now = discord.utils.utcnow()
    match given:
        case "passed":
            await bot.gifts.record(
                GUILD_ID, life.id, NAMED, "tech_tv", False, now, stage=Stage.BABY
            )
        case "no_stage":
            await kept_tv(bot, life, None)
        case "other_gift":
            await bot.gifts.record(
                GUILD_ID, life.id, NAMED, "tech_arcade", True, now, stage=Stage.BABY
            )

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.CHILD)])

    _grew, ask = server.house.send.await_args_list
    assert asks_for_tv(ask.args[0])


async def test_a_tv_kept_in_an_earlier_life_gets_him_asking_for_the_tv_again(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    earlier = await growing_life(bot)
    await kept_tv(bot, earlier, Stage.BABY)
    await growing_life(bot, version=2)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.CHILD)])

    _grew, ask = server.house.send.await_args_list
    assert asks_for_tv(ask.args[0])


TV_WISH = (
    "♪ WiSP wants TV Shows. Give them to him with the ViiBR Vault "
    "button and he keeps them for sure."
)


def asks_for_tv(text: str) -> bool:
    line, how = text.split("\n")
    return said(line, Moment.TV_WISH) and how == TV_WISH


async def test_a_new_stage_without_his_tv_ends_with_him_asking_for_it(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "gifts", "tech_tv_child")
    life = await growing_life(bot)
    life.stage = life.peak_stage = Stage.CHILD
    await bot.lives.save(GUILD_ID, life)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.CHILD)])

    _grew, ask = server.house.send.await_args_list
    assert asks_for_tv(ask.args[0])
    assert ask.kwargs["file"].filename == "tech_tv_child.png"
    assert sends_without_pinging(ask.kwargs)


async def test_growing_twice_at_once_asks_for_the_tv_once(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await growing_life(bot)

    await post_events(
        bot,
        GUILD_ID,
        [
            Event(EventKind.STAGE_UP, Stage.CHILD),
            Event(EventKind.STAGE_UP, Stage.TEEN),
        ],
    )

    *_grew, ask = server.house.send.await_args_list
    assert server.house.send.await_count == 3
    assert asks_for_tv(ask.args[0])


async def test_a_database_failure_asks_for_no_tv_and_is_reported(
    bot: app.WispBot,
    server: FakeServer,
    assets: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await growing_life(bot)
    monkeypatch.setattr(
        bot.gifts, "kept", AsyncMock(side_effect=pymysql.err.OperationalError(2013))
    )
    report = AsyncMock()
    monkeypatch.setattr(bot, "report_error", report)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.CHILD)])

    assert server.house.send.await_count == 1
    assert [call.args[1] for call in report.await_args_list] == ["asking for WiSP's TV"]


async def test_a_milestone_with_nobody_there_gives_nothing(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await growing_life(bot)

    await post_events(
        bot,
        GUILD_ID,
        [Event(EventKind.HATCH_STARTED), Event(EventKind.STAGE_UP, Stage.CHILD)],
    )

    assert server.house.send.await_count == 3
    for user_id in (NAMED, MEMBER, NAMELESS):
        assert await embers(bot, user_id) == []


async def test_a_banned_member_gets_no_milestone_keepsake(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await growing_life(bot, hatched_by=NAMED)
    await interacted(bot, life, NAMED, 1)
    now = discord.utils.utcnow()
    await bot.players.set_offense(GUILD_ID, NAMED, 1, now + timedelta(days=1), False)

    await post_events(
        bot,
        GUILD_ID,
        [Event(EventKind.HATCH_STARTED), Event(EventKind.STAGE_UP, Stage.CHILD)],
    )

    assert server.house.send.await_count == 3
    assert await embers(bot, NAMED) == []


async def test_a_milestone_keepsake_is_given_once(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await growing_life(bot)
    await interacted(bot, life, NAMED, 1)
    grew = [Event(EventKind.STAGE_UP, Stage.TEEN)]

    await post_events(bot, GUILD_ID, grew)
    await post_events(bot, GUILD_ID, grew)

    assert server.house.send.await_count == 5
    assert await embers(bot, NAMED) == ["WiSP v1's Teen Spark"]


async def test_the_last_ember_carries_its_art_when_it_exists(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    add_image(assets, "keepsakes", "last_ember")
    life = await ended_life(bot, Phase.PASSED)
    await shared(bot, life, {NAMED: 10})

    await post_events(bot, GUILD_ID, [Event(EventKind.FAREWELL)])

    _farewell, ember, _question = server.house.send.await_args_list
    assert ember.kwargs["file"].filename == "last_ember.png"
    assert sends_without_pinging(ember.kwargs)


def lost_connection() -> pymysql.err.OperationalError:
    return pymysql.err.OperationalError(2013, "Lost connection")


async def test_a_failed_keepsake_is_reported_and_later_events_still_post(
    bot: app.WispBot,
    server: FakeServer,
    assets: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    life = await growing_life(bot)
    await interacted(bot, life, NAMED, 1)
    monkeypatch.setattr(bot.keepsakes, "give", AsyncMock(side_effect=lost_connection()))

    await post_events(
        bot,
        GUILD_ID,
        [
            Event(EventKind.STAGE_UP, Stage.CHILD),
            Event(EventKind.GREW_OLD, Stage.OLD_FOGEY),
        ],
    )

    child, report, old, second_report, ask = [
        call.args[0] for call in server.house.send.await_args_list
    ]
    assert asks_for_tv(ask)
    assert said(child, Moment.STAGE_UP, stage="child")
    assert said(old, Moment.GREW_OLD)
    for line in (report, second_report):
        assert line.startswith("Error in giving a keepsake: OperationalError")
    assert all(" gets " not in line for line in (child, old))


async def test_a_failed_keepsake_never_stops_the_question(
    bot: app.WispBot,
    server: FakeServer,
    assets: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    life = await ended_life(bot, Phase.PASSED)
    await shared(bot, life, {NAMED: 10})
    await bot.players.set_name(GUILD_ID, NAMED, "Aria")
    monkeypatch.setattr(bot.notes, "recent", AsyncMock(side_effect=lost_connection()))

    await post_events(bot, GUILD_ID, [Event(EventKind.FAREWELL)])

    farewell, report, question = [
        call.args[0] for call in server.house.send.await_args_list
    ]
    assert said(farewell, Moment.FAREWELL, version="3")
    assert report.startswith("Error in giving a keepsake: OperationalError")
    assert question == BEGIN_AGAIN
    assert await embers(bot, NAMED) == ["WiSP v3's Last Ember"]


# ---
# General chat
# ---


@pytest.mark.parametrize(
    "event,news",
    [
        (Event(EventKind.HATCHED), "hatched"),
        (Event(EventKind.STAGE_UP, Stage.TEEN), "became a teen"),
        (Event(EventKind.STAGE_UP, Stage.ADULT), "became an adult"),
        (Event(EventKind.STAGE_UP, Stage.ROCKSTAR), "became a rockstar"),
        (Event(EventKind.GREW_OLD, Stage.OLD_FOGEY), "became an old fogey"),
    ],
)
def test_general_news_is_myras_line(event: Event, news: str) -> None:
    assert general_news(event) == (
        f"@everyone\n# WiSP just {news} today! Go give him a birthday poke!"
    )


async def test_a_stage_up_is_shared_in_general_chat_with_its_picture(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await bot.settings.update(GUILD_ID, general_channel_id=GENERAL_ID)
    add_image(assets, "stages", "teen")
    await growing_life(bot)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.TEEN)])

    server.general.send.assert_awaited_once()
    call = server.general.send.await_args
    assert call.args == (
        "@everyone\n# WiSP just became a teen today! Go give him a birthday poke!",
    )
    assert call.kwargs["file"].filename == "teen.png"
    mentions = call.kwargs["allowed_mentions"]
    assert (mentions.everyone, mentions.users, mentions.roles) == (True, False, False)
    assert said(
        server.house.send.await_args_list[0].args[0], Moment.STAGE_UP, stage="teen"
    )


async def test_a_test_life_tells_only_the_house_never_general_chat(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, general_channel_id=GENERAL_ID)
    await growing_life(bot)
    bot.test_runs[GUILD_ID] = LifeTestRun(GUILD_ID, MEMBER, "Runner")

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.TEEN)])

    server.general.send.assert_not_awaited()
    assert said(
        server.house.send.await_args_list[0].args[0], Moment.STAGE_UP, stage="teen"
    )


async def test_without_a_general_chat_the_news_stays_in_the_house(
    bot: app.WispBot, server: FakeServer
) -> None:
    await growing_life(bot)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.TEEN)])

    server.general.send.assert_not_awaited()
    server.house.send.assert_awaited()


async def test_other_events_are_not_shared_in_general_chat(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, general_channel_id=GENERAL_ID)
    await growing_life(bot)

    await post_events(
        bot,
        GUILD_ID,
        [Event(EventKind.LONELY, Stage.TEEN), Event(EventKind.SICK, Stage.TEEN)],
    )

    server.general.send.assert_not_awaited()


async def test_a_general_chat_that_cannot_be_seen_is_reported_in_the_house(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, general_channel_id=GENERAL_ID + 1)
    await growing_life(bot)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.TEEN)])

    report, ask = [call.args[0] for call in server.house.send.await_args_list[-2:]]
    assert asks_for_tv(ask)
    assert report.startswith(
        "Error in sharing WiSP's new stage in general chat: LookupError"
    )


async def test_a_failed_general_post_is_reported_and_the_rest_still_happens(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, general_channel_id=GENERAL_ID)
    server.general.send.side_effect = forbidden()
    life = await growing_life(bot)
    await interacted(bot, life, MEMBER, 2)

    await post_events(bot, GUILD_ID, [Event(EventKind.STAGE_UP, Stage.TEEN)])

    texts = [call.args[0] for call in server.house.send.await_args_list]
    assert any(
        text.startswith("Error in sharing WiSP's new stage in general chat: Forbidden")
        for text in texts
    )
    assert await embers(bot, MEMBER) == ["WiSP v1's Teen Spark"]


# ---
# Meter drops
# ---


def health_drop(lost: float = 8.0, value: float = 42.0) -> Event:
    return Event(EventKind.METER_DROP, meter=Meter.HEALTH, lost=lost, value=value)


def wellbeing_drop(lost: float = 10.0, value: float = 40.0) -> Event:
    return Event(EventKind.METER_DROP, meter=Meter.WELLBEING, lost=lost, value=value)


async def test_one_tick_with_two_drops_makes_one_house_post_with_two_lines(
    bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, tracks_channel_id=TRACKS_ID)
    await growing_life(bot)

    await post_events(bot, GUILD_ID, [health_drop(), wellbeing_drop()])

    server.house.send.assert_awaited_once()
    post = server.house.send.await_args
    assert post.args[0] == (
        "♪ WiSP's meters dropped\n"
        "・Health -8 (now 42): nobody fed him a track for 6 hours. "
        f"Drop a track in <#{TRACKS_ID}>.\n"
        "・Wellbeing -10 (now 40): nobody chatted, played or poked him, or gave him "
        "a snack or gift, for 6 hours. Talk to him here or use the buttons below."
    )
    assert sends_without_pinging(post.kwargs)


async def test_the_stretch_lengths_come_from_the_rules(
    bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(announce, "HEALTH_STRETCH", timedelta(hours=9))
    monkeypatch.setattr(announce, "WELLBEING_STRETCH", timedelta(hours=4))
    await growing_life(bot)

    await post_events(bot, GUILD_ID, [health_drop(), wellbeing_drop()])

    health, wellbeing = server.house.send.await_args.args[0].split("\n")[1:]
    assert "track for 9 hours." in health
    assert "snack or gift, for 4 hours." in wellbeing


@pytest.mark.parametrize(
    ("length", "words"),
    [
        (timedelta(hours=6), "6 hours"),
        (timedelta(hours=1), "1 hour"),
        (timedelta(minutes=90), "1 hour 30 minutes"),
        (timedelta(hours=2, minutes=1), "2 hours 1 minute"),
        (timedelta(minutes=45), "45 minutes"),
        (timedelta(minutes=1), "1 minute"),
    ],
)
async def test_a_stretch_is_worded_with_the_right_plural_and_minutes(
    bot: app.WispBot,
    server: FakeServer,
    monkeypatch: pytest.MonkeyPatch,
    length: timedelta,
    words: str,
) -> None:
    monkeypatch.setattr(announce, "HEALTH_STRETCH", length)
    await growing_life(bot)

    await post_events(bot, GUILD_ID, [health_drop()])

    assert f"track for {words}. Drop" in server.house.send.await_args.args[0]


async def test_a_drop_without_channels_set_uses_plain_words(
    bot: app.WispBot, server: FakeServer
) -> None:
    await growing_life(bot)

    await post_events(bot, GUILD_ID, [health_drop(), wellbeing_drop()])

    text = server.house.send.await_args.args[0]
    assert "Drop a track in the track drop." in text
    assert "or use the buttons below." in text


async def test_the_sick_multiplier_shows_in_the_post(
    bot: app.WispBot, server: FakeServer
) -> None:
    await growing_life(bot)

    await post_events(bot, GUILD_ID, [health_drop(lost=12.0, value=38.0)])

    assert "・Health -12 (now 38):" in server.house.send.await_args.args[0]


@pytest.mark.parametrize(
    ("lost", "value", "shown"),
    [
        (7.6, 42.5, "・Health -7 (now 43):"),
        (0.4, 49.6, "・Health -0 (now 50):"),
        (12.0, 38.0, "・Health -12 (now 38):"),
    ],
)
async def test_the_drop_post_rounds_like_the_card(
    bot: app.WispBot, server: FakeServer, lost: float, value: float, shown: str
) -> None:
    await growing_life(bot)

    await post_events(bot, GUILD_ID, [health_drop(lost=lost, value=value)])

    assert shown in server.house.send.await_args.args[0]


async def test_no_drop_means_no_drop_post(bot: app.WispBot, server: FakeServer) -> None:
    await growing_life(bot)

    await post_events(bot, GUILD_ID, [Event(EventKind.HUNGRY)])

    assert not any(
        "meters dropped" in call.args[0] for call in server.house.send.await_args_list
    )


async def test_drops_come_after_the_other_events_of_the_tick(
    bot: app.WispBot, server: FakeServer
) -> None:
    await growing_life(bot)

    await post_events(
        bot, GUILD_ID, [health_drop(), Event(EventKind.HUNGRY), wellbeing_drop()]
    )

    first, second = server.house.send.await_args_list
    assert said(first.args[0], Moment.HUNGRY)
    assert second.args[0].startswith("♪ WiSP's meters dropped\n")


async def test_a_moment_worth_keeping_is_saved_to_his_story(
    bot: app.WispBot, server: FakeServer
) -> None:
    event = Event(EventKind.RECOVERED, Stage.CHILD, member_id=55)

    await event_post(bot, server, event)

    life = await bot.lives.current(GUILD_ID)
    assert life is not None and life.id is not None
    (saved,) = await bot.story.recent(GUILD_ID, life.id)
    assert (saved.kind, saved.stage, saved.member_id) == (
        EntryKind.POX_OVER,
        Stage.CHILD,
        55,
    )


async def test_a_moment_that_cannot_be_saved_is_reported_and_still_announced(
    bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    life = await growing_life(bot)
    life.stage = life.peak_stage = Stage.CHILD
    await bot.lives.save(GUILD_ID, life)
    broken = AsyncMock(side_effect=pymysql.err.OperationalError(2006, "gone"))
    monkeypatch.setattr(bot.story, "add", broken)

    await post_events(bot, GUILD_ID, [Event(EventKind.RECOVERED, Stage.CHILD)])

    report, post = [call.args[0] for call in server.house.send.await_args_list]
    assert report.startswith("Error in saving a moment of WiSP's life")
    assert said(post, Moment.RECOVERED)


# ---
# A new game
# ---


async def test_begin_again_starts_a_new_game_and_keeps_the_hall_of_fame(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    life = await ended_life(bot, Phase.PASSED)
    await known_sharers(bot, server, life)
    now = discord.utils.utcnow()
    await bot.players.activate(GUILD_ID, MEMBER, now, coins=rules.STARTER_COINS)
    await bot.players.add_points(GUILD_ID, MEMBER, 40)
    await bot.players.add_points(GUILD_ID, NAMELESS, 12)
    await bot.activity_log.add_snack(GUILD_ID, MEMBER, "sine", 2)
    await bot.activity_log.add_snack(GUILD_ID, NAMELESS, "sine", 1, won=True)

    egg = await begin_again(bot, GUILD_ID, now)

    assert egg is not None
    member = await bot.players.get(GUILD_ID, MEMBER)
    nameless = await bot.players.get(GUILD_ID, NAMELESS)
    assert member.balance == rules.STARTER_COINS
    assert nameless.balance == 0
    assert (member.lifetime_points, nameless.lifetime_points) == (40, 12)
    assert await bot.activity_log.inventory(GUILD_ID, MEMBER) == {}
    assert await bot.activity_log.inventory(GUILD_ID, NAMELESS) == {}
    assert await embers(bot, MEMBER) == ["WiSP v3's Last Ember"]
    assert egg.id is not None
    assert await bot.players.top_earners(GUILD_ID, egg.id, 10) == []


async def test_a_staff_test_egg_starts_no_new_game(
    bot: app.WispBot, server: FakeServer, assets: Path
) -> None:
    await ended_life(bot, Phase.PASSED)
    await bot.players.add_points(GUILD_ID, MEMBER, 40)
    await bot.activity_log.add_snack(GUILD_ID, MEMBER, "sine", 2)
    bot.test_runs[GUILD_ID] = LifeTestRun(GUILD_ID, MEMBER, "Runner")

    assert await begin_again(bot, GUILD_ID, discord.utils.utcnow()) is not None

    assert (await bot.players.get(GUILD_ID, MEMBER)).balance == 40
    assert await bot.activity_log.inventory(GUILD_ID, MEMBER) == {"sine": 2}
