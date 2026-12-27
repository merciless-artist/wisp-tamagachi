"""Tests for the life loop and the live Status post.

Discord objects are fakes; the repositories are the real ones. The Status
post's first message (the thread's id) shows Wisp's picture, and the card is
its own message under the Wisp Stats title post.
"""

import asyncio
import random
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock
from unittest.mock import call as sent_call

import discord
import pymysql
import pytest
from discord.ext import commands

import app
from cogs import announce, assets, life_loop, pictures
from cogs.announce import BEGIN_AGAIN
from cogs.chores import ChoreButton
from cogs.headers import without_title
from cogs.life_loop import BeginButton, LifeLoop
from cogs.pictures import status_banner
from cogs.staff import staff_check
from cogs.status_card import STATUS_FIRST_LINE, status_buttons
from cogs.studio import HOUSE_PANEL
from db.activity import ActivityRepo, InteractionKind
from db.badges import BadgeRepo
from db.cravings import CravingRepo
from db.database import Database
from db.drawings import DrawingRepo
from db.gifts import GiftRepo
from db.keepsakes import KeepsakeRepo
from db.lives import LifeRepo
from db.lunchbox import WispLunchboxRepo
from db.notes import NoteRepo
from db.players import PlayerRepo
from db.settings import SettingsRepo
from db.story import LifeStoryRepo
from tests.layout import layout_text
from wisp import rules
from wisp.card import CardFacts, render_status, waiting
from wisp.life import Life, Mood, Phase, new_egg
from wisp.lines import LINES, Moment
from wisp.links import Track, TrackKind
from wisp.rules import PAID_SNACKS, SNACKS, Stage
from wisp.text import UNICODE_FRAME, USER_ERROR

GUILD_ID = 100
BADGE_ROLE_ID = 4242
FORUM_ID = 10
HOUSE_ID = 20
STATUS_ID = 60
VAULT_ID = 61
FREE_SNACK_SEED = 2
MEALTIME_ID = 62
CARD_ID = 777
VAULT_POSTED_ID = 9000
VAULT_MESSAGE_ID = 778
RULES_ID = 63
RULES_MESSAGE_ID = 779
HOUSE_URL = f"https://discord.com/channels/{GUILD_ID}/{HOUSE_ID}"
REPOSTED_CARD_ID = 888
TITLE_ID = 889
PANEL_ID = 999
USER_ID = 1
STAFF_ID = 2
OWNER_ID = 3
STAFF_ROLE_ID = 4343
WISP_ID = 5000
WISP = MagicMock(spec=discord.ClientUser, id=WISP_ID)
NOW = datetime(2026, 10, 22, 12, 0, tzinfo=UTC)
LAUNCHED = NOW - timedelta(days=1)
FULL_GAP = rules.MAX_CREDITED_GAP
# 10pm Pacific on the 21st.
NAP_TIME = datetime(2026, 10, 22, 5, 0, tzinfo=UTC)
# Every tick in these tests comes before it, so no tantrum interrupts them.
LATE_TANTRUM = datetime(2026, 10, 22, 23, 59, tzinfo=UTC)
# Without the style's emojis uploaded, the card is plain text.
FRAME = UNICODE_FRAME
WAITING = without_title(waiting(FRAME))

# ---
# Fakes
# ---


class FakeServer:
    """A guild with Wisp's House and the Status and Vault threads."""

    def __init__(self) -> None:
        self.house = MagicMock(spec=discord.TextChannel)
        self.house.send = AsyncMock()
        self.card = MagicMock(spec=discord.Message)
        self.card.id = REPOSTED_CARD_ID
        self.card.pin = AsyncMock()
        self.title = MagicMock(spec=discord.Message)
        self.title.id = TITLE_ID
        self.card_edit: Any = AsyncMock()
        self.starter_edit: Any = AsyncMock()
        self.title_delete: Any = AsyncMock()
        self.status = MagicMock(spec=discord.Thread)
        self.status.id = STATUS_ID
        self.status.parent_id = FORUM_ID
        self.status.archived = False
        self.status.send = AsyncMock(
            side_effect=lambda *args, **kwargs: (
                self.card if args or "view" in kwargs else self.title
            )
        )
        self.partial = MagicMock(spec=discord.PartialMessage)
        self.partial.edit = self.card_edit
        self.partial.delete = self.title_delete
        self.starter = MagicMock(spec=discord.PartialMessage)
        self.starter.edit = self.starter_edit
        self.status.get_partial_message.side_effect = lambda message_id: (
            self.starter if message_id == STATUS_ID else self.partial
        )
        self.vault = MagicMock(spec=discord.Thread)
        self.vault.id = VAULT_ID
        self.vault.parent_id = FORUM_ID
        self.vault.archived = False
        self.vault.send = AsyncMock(
            side_effect=lambda *_, **__: MagicMock(id=VAULT_POSTED_ID, pin=AsyncMock())
        )
        self.vault_card = MagicMock(spec=discord.Message)
        self.vault_card.components = []
        self.vault.fetch_message = AsyncMock(return_value=self.vault_card)
        self.vault.get_partial_message.return_value = MagicMock(
            spec=discord.PartialMessage, delete=AsyncMock()
        )
        self.mealtime = MagicMock(spec=discord.Thread)
        self.mealtime.id = MEALTIME_ID
        self.mealtime.parent_id = FORUM_ID
        self.mealtime.archived = False
        self.mealtime.send = AsyncMock()
        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = GUILD_ID
        channels: dict[int, MagicMock] = {HOUSE_ID: self.house}
        self.guild.get_channel_or_thread.side_effect = channels.get
        self.guild.get_member.return_value = None

    async def fetch_channel(self, channel_id: int) -> MagicMock:
        threads = {
            STATUS_ID: self.status,
            VAULT_ID: self.vault,
            MEALTIME_ID: self.mealtime,
        }
        if channel_id not in threads:
            raise discord.NotFound(MagicMock(status=404), "Unknown Channel")
        return threads[channel_id]


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


def house_reports(server: FakeServer) -> list[str]:
    """The error lines posted in Wisp's House."""
    lines = [str(call.args[0]) for call in server.house.send.await_args_list]
    return [line for line in lines if line.startswith("Error in ")]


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
    wisp_bot.drawings = DrawingRepo(db)
    wisp_bot.wisp_lunchbox = WispLunchboxRepo(db)
    wisp_bot.cravings = CravingRepo(db)
    wisp_bot.owner_id = OWNER_ID
    monkeypatch.setattr(app.WispBot, "user", WISP)
    monkeypatch.setattr(wisp_bot, "get_guild", lambda _id: server.guild)
    monkeypatch.setattr(wisp_bot, "fetch_channel", server.fetch_channel)
    monkeypatch.setattr(
        wisp_bot.share_links, "song_title", AsyncMock(return_value=None)
    )
    yield wisp_bot


@pytest.fixture
def cog(bot: app.WispBot) -> LifeLoop:
    return LifeLoop(bot)


async def configure(
    bot: app.WispBot, *, frozen: bool = False, launch_at: datetime | None = LAUNCHED
) -> None:
    """Set the guild up; it launched before NOW unless `launch_at` says else."""
    await bot.settings.update(
        GUILD_ID,
        launch_at=launch_at,
        house_channel_id=HOUSE_ID,
        studio_forum_id=FORUM_ID,
        status_thread_id=STATUS_ID,
        status_message_id=CARD_ID,
        vault_thread_id=VAULT_ID,
        vault_message_id=VAULT_MESSAGE_ID,
        mealtime_thread_id=MEALTIME_ID,
        frozen=frozen,
    )


async def lay(
    bot: app.WispBot,
    *,
    phase: Phase = Phase.ALIVE,
    health: float = 50.0,
    version: int = 1,
    gap: timedelta = FULL_GAP,
    phase_seconds: float = 0.0,
    stage: Stage = Stage.BABY,
) -> Life:
    """Insert a life whose last tick was `gap` before NOW."""
    life = new_egg(version, NOW - gap)
    life.phase = phase
    life.health = health
    life.phase_seconds = phase_seconds
    life.tantrum_due_at = LATE_TANTRUM
    if phase is Phase.ALIVE:
        life.stage = life.peak_stage = stage
        life.hatched_at = life.stage_started_at = NOW - timedelta(hours=1)
    return await bot.lives.insert(GUILD_ID, life)


async def interact(
    bot: app.WispBot,
    life: Life,
    at: datetime,
    kind: InteractionKind = InteractionKind.PLAY,
    user_id: int = USER_ID,
) -> None:
    assert life.id is not None
    await bot.activity_log.record_interaction(
        GUILD_ID, life.id, user_id, kind, 0, 0, at
    )


async def current_life(bot: app.WispBot) -> Life:
    life = await bot.lives.current(GUILD_ID)
    assert life is not None
    return life


def card_facts(fed: int, viibr: int = 0, suno: int = 0) -> CardFacts:
    """What the live card shows for a guild configured by `configure`."""
    return CardFacts(
        fed_today=fed,
        viibr_tracks=viibr,
        suno_tracks=suno,
        wisp_id=WISP_ID,
        house_id=HOUSE_ID,
        tracks_id=None,
    )


def posted_cards(server: FakeServer) -> list[Any]:
    """The Status post's sends other than error reports, in order.

    Each attached file is closed and shown by its name.
    """
    posted = []
    for sent in server.status.send.await_args_list:
        if sent.args and str(sent.args[0]).startswith("Error in "):
            continue
        kwargs = dict(sent.kwargs)
        for file in kwargs.get("files", []):
            file.close()
        kwargs["files"] = [file.filename for file in kwargs.get("files", [])]
        posted.append(sent_call(*sent.args, **kwargs))
    return posted


def card_text(kwargs: dict[str, Any]) -> str:
    """The text of a card sent or edited as one layout."""
    assert "content" not in kwargs
    return layout_text(kwargs["view"])


def card_buttons(kwargs: dict[str, Any]) -> list[Any]:
    """The buttons in a card layout's rows, in order."""
    return [
        child
        for child in kwargs["view"].walk_children()
        if isinstance(child, (discord.ui.DynamicItem, discord.ui.Button))
    ]


def house_texts(server: FakeServer) -> list[str]:
    return [call.args[0] for call in server.house.send.await_args_list]


def mentions_version(text: str, version: int) -> bool:
    return re.search(rf"(?<!\d){version}(?!\d)", text) is not None


# ---
# First run
# ---


async def test_first_run_lays_egg_v1(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)

    await cog.run_tick(NOW)

    egg = await current_life(bot)
    assert (egg.version, egg.phase, egg.last_tick_at) == (1, Phase.EGG, NOW)
    server.house.send.assert_awaited_once()
    assert mentions_version(house_texts(server)[0], 1)
    assert server.house.send.await_args.kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )
    assert button_ids(server.house.send.await_args.kwargs["view"]) == ["wisp:poke"]
    assert "LIFE STAGE ・ EGG" in card_text(server.card_edit.await_args.kwargs)


async def test_a_server_with_no_launch_time_lays_no_egg(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot, launch_at=None)

    await cog.run_tick(NOW)

    assert await bot.lives.current(GUILD_ID) is None
    server.house.send.assert_not_awaited()


async def test_the_first_egg_waits_for_the_launch_time(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot, launch_at=NOW + timedelta(minutes=3))
    await bot.settings.update(GUILD_ID, first_life_name="Beta")

    await cog.run_tick(NOW)
    assert await bot.lives.current(GUILD_ID) is None

    await cog.run_tick(NOW + timedelta(minutes=5))
    egg = await current_life(bot)
    assert (egg.version, egg.name, egg.label) == (1, "Beta", "1 Beta")
    assert "1 Beta" in house_texts(server)[0]


async def test_the_launch_forgets_staff_test_lives_and_what_they_earned(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot, launch_at=NOW)
    for version in (1, 2):
        test = new_egg(version, NOW - timedelta(days=1))
        test.is_test = True
        test.phase = Phase.DEAD
        await bot.lives.insert(GUILD_ID, test)
    await bot.players.add_points(GUILD_ID, USER_ID, 40)
    await bot.players.add_bond(GUILD_ID, USER_ID, 9)
    await bot.players.record_rhyme_score(GUILD_ID, USER_ID, 12)

    await cog.run_tick(NOW)

    (egg,) = await bot.lives.history(GUILD_ID)
    assert (egg.version, egg.is_test, egg.phase) == (1, False, Phase.EGG)
    player = await bot.players.get(GUILD_ID, USER_ID)
    assert (player.lifetime_points, player.bond, player.best_rhyme_score) == (0, 0, 0)
    assert await bot.players.top_lifetime(GUILD_ID, 10) == []


async def test_a_server_that_launched_never_launches_again(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot, phase=Phase.DEAD)

    await cog.run_tick(NOW)

    (life,) = await bot.lives.history(GUILD_ID)
    assert life.phase is Phase.DEAD


async def test_unconfigured_guilds_are_skipped_silently(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(GUILD_ID, house_channel_id=HOUSE_ID)
    await bot.settings.update(GUILD_ID + 1, status_thread_id=STATUS_ID)

    await cog.run_tick(NOW)

    assert await bot.lives.current(GUILD_ID) is None
    assert await bot.lives.current(GUILD_ID + 1) is None
    server.house.send.assert_not_awaited()
    server.status.send.assert_not_awaited()


# ---
# Wisp's lunchbox
# ---


def viibr_track(ident: int) -> Track:
    uuid = f"00000000-0000-0000-0000-{ident:012d}"
    return Track(
        TrackKind.VIIBR, f"viibr:{uuid}", f"https://viibrmusic.com/songs/{uuid}"
    )


@pytest.mark.parametrize("seed", [1, 2, 3])
async def test_hatching_picks_his_favorite_snack_with_the_cogs_rng(
    cog: LifeLoop, bot: app.WispBot, seed: int
) -> None:
    await configure(bot)
    await lay(
        bot, phase=Phase.HATCHING, phase_seconds=rules.HATCHING_TIME.total_seconds()
    )
    cog.rng = random.Random(seed)

    await cog.run_tick(NOW)

    life = await current_life(bot)
    assert life.phase is Phase.ALIVE
    assert life.favorite_snack == random.Random(seed).choice(PAID_SNACKS).key


async def test_his_favorite_snack_is_never_the_free_one(
    cog: LifeLoop, bot: app.WispBot
) -> None:
    await configure(bot)
    await lay(
        bot, phase=Phase.HATCHING, phase_seconds=rules.HATCHING_TIME.total_seconds()
    )
    cog.rng = random.Random(FREE_SNACK_SEED)

    await cog.run_tick(NOW)

    favorite = (await current_life(bot)).favorite_snack
    assert random.Random(FREE_SNACK_SEED).choice(SNACKS).key == "sinewave"
    assert favorite == random.Random(FREE_SNACK_SEED).choice(PAID_SNACKS).key
    assert all(snack.cost > 0 for snack in PAID_SNACKS)


async def test_only_hatching_picks_a_favorite_snack(
    cog: LifeLoop, bot: app.WispBot
) -> None:
    await configure(bot)
    await lay(bot, phase=Phase.HATCHING)

    await cog.run_tick(NOW)

    assert (await current_life(bot)).favorite_snack is None


async def test_a_living_wisp_keeps_his_favorite_snack(
    cog: LifeLoop, bot: app.WispBot
) -> None:
    await configure(bot)
    life = await lay(bot)
    life.favorite_snack = "cheese"
    await bot.lives.save(GUILD_ID, life)

    await cog.run_tick(NOW)

    assert (await current_life(bot)).favorite_snack == "cheese"


async def test_the_tick_picks_yesterdays_favorite_song_once(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    life = await lay(bot)
    assert life.id is not None
    track = viibr_track(1)
    await bot.activity_log.record_feed(
        GUILD_ID, life.id, USER_ID, track, 5, 9, NOW - timedelta(days=1)
    )

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + rules.TICK_EVERY)
    await LifeLoop(bot).run_tick(NOW + 2 * rules.TICK_EVERY)

    server.mealtime.send.assert_awaited_once()
    (text,) = server.mealtime.send.await_args.args
    assert text.startswith(f"♪ WiSP put <@{USER_ID}>'s track in his lunchbox ・ ")
    assert track.url in text
    (favorite,) = await bot.wisp_lunchbox.favorites(GUILD_ID, 10)
    assert favorite.url == track.url


async def test_an_unconfigured_guild_picks_no_favorite_song(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await bot.settings.update(
        GUILD_ID, house_channel_id=HOUSE_ID, mealtime_thread_id=MEALTIME_ID
    )
    await bot.activity_log.record_feed(
        GUILD_ID, 1, USER_ID, viibr_track(1), 5, 9, NOW - timedelta(days=1)
    )

    await cog.run_tick(NOW)

    assert await bot.wisp_lunchbox.favorites(GUILD_ID, 10) == []
    server.mealtime.send.assert_not_awaited()


def test_the_cog_has_an_injectable_rng(cog: LifeLoop) -> None:
    assert isinstance(cog.rng, random.Random)


# ---
# Status card
# ---


async def test_tick_edits_status_message(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    life = await lay(bot)
    assert life.id is not None
    await interact(bot, life, NOW - timedelta(hours=2), InteractionKind.FEED)
    await interact(bot, life, NOW - timedelta(hours=2), InteractionKind.CHAT)
    for index, kind in enumerate([TrackKind.VIIBR, TrackKind.VIIBR, TrackKind.SUNO]):
        track = Track(kind, f"{kind}:{index}", f"https://example.test/{index}")
        await bot.activity_log.record_feed(
            GUILD_ID, life.id, USER_ID, track, 1, index, NOW - timedelta(hours=1)
        )

    await cog.run_tick(NOW)

    after = await current_life(bot)
    assert after.last_tick_at == NOW
    assert after.health_stretch == FULL_GAP.total_seconds()
    server.status.get_partial_message.assert_any_call(CARD_ID)
    server.card_edit.assert_awaited_once()
    kwargs = server.card_edit.await_args.kwargs
    assert card_text(kwargs) == without_title(
        render_status(after, NOW, card_facts(1, viibr=2, suno=1), bot.emoji, FRAME)
    )
    assert f"<@{WISP_ID}>" in card_text(kwargs)
    assert f"<#{HOUSE_ID}>" in card_text(kwargs)
    assert kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )
    server.status.send.assert_not_awaited()
    server.house.send.assert_not_awaited()


async def configure_rules_post(bot: app.WispBot) -> None:
    await configure(bot)
    await bot.settings.update(
        GUILD_ID, rules_thread_id=RULES_ID, rules_message_id=RULES_MESSAGE_ID
    )


async def test_the_first_tick_after_boot_refreshes_the_rules_post_once(
    cog: LifeLoop, bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    await configure_rules_post(bot)
    await lay(bot)
    refresh = AsyncMock()
    monkeypatch.setattr(life_loop, "refresh_rules", refresh)

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + rules.TICK_EVERY)

    refresh.assert_awaited_once_with(bot, GUILD_ID)


async def test_the_rules_post_is_refreshed_again_on_the_next_utc_day(
    cog: LifeLoop, bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    await configure_rules_post(bot)
    await lay(bot)
    refresh = AsyncMock()
    monkeypatch.setattr(life_loop, "refresh_rules", refresh)
    midnight = NOW.replace(hour=0, minute=0, second=0, microsecond=0)

    await cog.run_tick(NOW)
    await cog.run_tick(midnight + timedelta(days=1) - rules.TICK_EVERY)
    await cog.run_tick(midnight + timedelta(days=1))

    assert refresh.await_count == 2


async def test_a_server_with_no_rules_post_gets_no_refresh(
    cog: LifeLoop, bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    await configure(bot)
    await lay(bot)
    refresh = AsyncMock()
    monkeypatch.setattr(life_loop, "refresh_rules", refresh)

    await cog.run_tick(NOW)

    refresh.assert_not_awaited()


async def test_a_failed_rules_refresh_is_posted_and_the_tick_goes_on(
    cog: LifeLoop,
    bot: app.WispBot,
    server: FakeServer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await configure_rules_post(bot)
    await lay(bot)
    refresh = AsyncMock(side_effect=pymysql.err.OperationalError(2003, "down"))
    monkeypatch.setattr(life_loop, "refresh_rules", refresh)

    await cog.run_tick(NOW)

    (report,) = house_reports(server)
    assert report.startswith(
        "Error in updating the WiSP FAQ rules post: OperationalError"
    )
    server.card_edit.assert_awaited_once()

    await cog.run_tick(NOW + rules.TICK_EVERY)

    refresh.assert_awaited_once()


async def test_fed_today_counts_only_the_current_utc_day(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    life = await lay(bot)
    midnight = NOW.replace(hour=0, minute=0)
    await interact(bot, life, midnight - timedelta(minutes=1), InteractionKind.FEED)
    await interact(bot, life, midnight, InteractionKind.SNACK, user_id=2)
    await interact(bot, life, NOW - timedelta(hours=1), InteractionKind.PLAY, 3)
    await interact(bot, life, NOW - timedelta(hours=1), InteractionKind.CHAT, 4)

    await cog.run_tick(NOW)

    after = await current_life(bot)
    assert card_text(server.card_edit.await_args.kwargs) == without_title(
        render_status(after, NOW, card_facts(1), bot.emoji, FRAME)
    )


async def test_missing_status_message_is_reposted(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    server.card_edit.side_effect = discord.NotFound(
        MagicMock(status=404), "Unknown Message"
    )

    await cog.run_tick(NOW)

    (card,) = posted_cards(server)
    assert card.args == ()
    assert card.kwargs["files"] == []
    assert not card_text(card.kwargs).startswith("# ")
    assert "LIFE STAGE ・ BABY" in card_text(card.kwargs)
    assert card.kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )
    server.card.pin.assert_awaited_once()
    settings = await bot.settings.get(GUILD_ID)
    assert settings.status_title_message_id is None
    assert settings.status_message_id == REPOSTED_CARD_ID
    assert house_reports(server) == []


async def test_a_card_from_before_v3_is_replaced_and_its_title_taken_away(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await bot.settings.update(GUILD_ID, status_title_message_id=TITLE_ID - 1)
    await lay(bot)

    await cog.run_tick(NOW)

    server.card_edit.assert_not_awaited()
    server.status.get_partial_message.assert_any_call(TITLE_ID - 1)
    server.status.get_partial_message.assert_any_call(CARD_ID)
    assert server.title_delete.await_count == 2
    assert len(posted_cards(server)) == 1
    settings = await bot.settings.get(GUILD_ID)
    assert settings.status_title_message_id is None
    assert settings.status_message_id == REPOSTED_CARD_ID

    await cog.run_tick(NOW + FULL_GAP)

    server.card_edit.assert_awaited_once()
    assert len(posted_cards(server)) == 1


async def test_an_old_title_already_gone_is_skipped(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await bot.settings.update(GUILD_ID, status_title_message_id=TITLE_ID - 1)
    await lay(bot)
    server.title_delete.side_effect = discord.NotFound(
        MagicMock(status=404), "Unknown Message"
    )

    await cog.run_tick(NOW)

    assert len(posted_cards(server)) == 1
    assert house_reports(server) == []


async def test_a_card_from_before_the_title_is_brought_over(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    await configure(bot)
    await bot.settings.update(GUILD_ID, status_message_id=STATUS_ID)
    await lay(bot)

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + FULL_GAP)

    first, *_ = server.starter_edit.await_args_list
    assert first.kwargs["content"] == STATUS_FIRST_LINE
    assert first.kwargs["view"] is None
    assert post_pictures(server) == [["baby-status.png"]]
    assert len(posted_cards(server)) == 1
    settings = await bot.settings.get(GUILD_ID)
    assert settings.status_message_id == REPOSTED_CARD_ID
    server.card_edit.assert_awaited_once()
    assert "LIFE STAGE ・ BABY" in card_text(server.card_edit.await_args.kwargs)


async def test_a_new_post_with_no_picture_keeps_a_line_of_text(
    cog: LifeLoop,
    bot: app.WispBot,
    server: FakeServer,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(pictures, "ASSETS_DIR", tmp_path)
    await configure(bot)
    await bot.settings.update(GUILD_ID, status_message_id=STATUS_ID)
    await lay(bot)

    await cog.run_tick(NOW)

    starter = server.starter_edit.await_args.kwargs
    assert (starter["content"], starter["attachments"]) == (STATUS_FIRST_LINE, [])
    assert len(posted_cards(server)) == 1


def banner_path(assets_dir: Path, stage: str) -> Path:
    """Where Myra's Status banner for `stage` lives: `<stage>-status.png`, the
    stage's name run together."""
    name = stage.replace("_", "")
    return assets_dir / "wisp-studio-rooms" / f"{name}-status.png"


def add_banners(assets_dir: Path, *stages: str) -> None:
    """Myra's Status banners, by stage, in a stand-in ASSETS folder."""
    for stage in stages:
        path = banner_path(assets_dir, stage)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"png")


@pytest.mark.parametrize("stage", list(Stage))
def test_a_wisp_shows_his_stages_status_banner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stage: Stage
) -> None:
    monkeypatch.setattr(pictures, "ASSETS_DIR", tmp_path)
    add_banners(tmp_path, *(each.value for each in Stage))
    life = new_egg(1, NOW)
    life.stage = stage

    assert status_banner(life) == banner_path(tmp_path, stage.value)
    assert status_banner(None) == banner_path(tmp_path, "egg")


@pytest.mark.parametrize("stage", list(Stage))
def test_every_stages_status_banner_is_in_the_repo(stage: Stage) -> None:
    life = new_egg(1, NOW)
    life.stage = stage

    assert status_banner(life) is not None


async def test_the_status_banner_is_the_one_header_so_the_card_has_no_title(
    cog: LifeLoop,
    bot: app.WispBot,
    server: FakeServer,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(pictures, "ASSETS_DIR", tmp_path)
    add_banners(tmp_path, "teen")
    await configure(bot)
    await lay(bot, stage=Stage.TEEN)

    await cog.run_tick(NOW)

    assert post_pictures(server) == [["teen-status.png"]]
    assert server.starter_edit.await_args.kwargs["content"] == STATUS_FIRST_LINE
    lines = card_text(server.card_edit.await_args.kwargs).splitlines()
    assert not any(line.startswith("# ") for line in lines)


async def test_before_the_first_egg_the_status_post_shows_the_egg_banner(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    await configure(bot, launch_at=None)

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + FULL_GAP)

    assert await bot.lives.current(GUILD_ID) is None
    assert post_pictures(server) == [["egg-status.png"]]


async def test_edited_status_keeps_its_house_button(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)

    await cog.run_tick(NOW)

    kwargs = server.card_edit.await_args.kwargs
    assert_house_button(kwargs["view"])
    assert kwargs["view"].timeout is None


def test_before_the_house_is_set_the_status_card_has_no_button() -> None:
    assert status_buttons(None) == []


async def test_reposted_status_keeps_its_house_button(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    server.card_edit.side_effect = discord.NotFound(
        MagicMock(status=404), "Unknown Message"
    )

    await cog.run_tick(NOW)

    kwargs = server.status.send.await_args.kwargs
    assert_house_button(kwargs["view"])
    assert kwargs["view"].timeout is None


async def test_card_is_posted_when_none_is_stored(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await bot.settings.update(GUILD_ID, status_message_id=None)
    await lay(bot)

    await cog.run_tick(NOW)

    server.card_edit.assert_not_awaited()
    assert len(posted_cards(server)) == 1
    assert (await bot.settings.get(GUILD_ID)).status_message_id == REPOSTED_CARD_ID


async def test_pin_failure_is_posted_in_the_status_thread_and_the_card_kept(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    server.card_edit.side_effect = discord.NotFound(
        MagicMock(status=404), "Unknown Message"
    )
    server.card.pin.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Permissions"
    )

    await cog.run_tick(NOW)

    assert (await bot.settings.get(GUILD_ID)).status_message_id == REPOSTED_CARD_ID
    assert server.status.send.await_count == 2
    (report,) = server.status.send.await_args.args
    assert report.startswith("Error in pinning the status card: Forbidden")
    assert house_reports(server) == []


async def test_forbidden_card_edit_is_posted_in_the_status_thread(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    server.card_edit.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Access"
    )

    await cog.run_tick(NOW)

    assert (await current_life(bot)).last_tick_at == NOW
    server.status.send.assert_awaited_once()
    (report,) = server.status.send.await_args.args
    assert report.startswith("Error in updating the status card: Forbidden")
    assert server.status.send.await_args.kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )
    assert house_reports(server) == []


async def test_card_failure_goes_to_the_house_when_the_status_thread_is_gone(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await bot.settings.update(GUILD_ID, studio_forum_id=None)
    await lay(bot)

    await cog.run_tick(NOW)

    assert any(
        report.startswith("Error in updating the status card: StudioError")
        for report in house_reports(server)
    )
    server.status.send.assert_not_awaited()


async def test_card_failure_is_reported_once_per_streak(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    forbidden = discord.Forbidden(MagicMock(status=403), "Missing Access")
    server.card_edit.side_effect = forbidden

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + FULL_GAP)
    assert server.status.send.await_count == 1

    server.card_edit.side_effect = None
    await cog.run_tick(NOW + 2 * FULL_GAP)
    server.card_edit.side_effect = forbidden
    await cog.run_tick(NOW + 3 * FULL_GAP)

    assert server.status.send.await_count == 2


# ---
# Status card picture
# ---


@pytest.fixture
def stage_art(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Stage art, and Status banners, with only the egg and the baby."""
    stages = tmp_path / "stages"
    stages.mkdir()
    for name in ("egg", "baby"):
        (stages / f"{name}.png").write_bytes(b"png")
    add_banners(tmp_path, "egg", "baby")
    monkeypatch.setattr(announce, "ASSETS_DIR", tmp_path)
    monkeypatch.setattr(pictures, "ASSETS_DIR", tmp_path)
    monkeypatch.setattr(assets, "ASSETS_DIR", tmp_path)
    return stages


def post_pictures(server: FakeServer) -> list[list[str]]:
    """The pictures put on the Status post's first message by each edit."""
    pictures_shown: list[list[str]] = []
    for edit in server.starter_edit.await_args_list:
        files: list[discord.File] = edit.kwargs["attachments"]
        for file in files:
            file.close()
        pictures_shown.append([file.filename for file in files])
    return pictures_shown


async def with_panel(bot: app.WispBot, server: FakeServer) -> MagicMock:
    """Configure the guild with a Poke Wisp panel in the House."""
    await configure(bot)
    await bot.settings.update(GUILD_ID, house_panel_message_id=PANEL_ID)
    panel = MagicMock(spec=discord.Message)
    panel.id = PANEL_ID
    panel.edit = AsyncMock(return_value=panel)
    server.house.fetch_message = AsyncMock(return_value=panel)
    return panel


def panel_pictures(panel: MagicMock) -> list[list[str]]:
    """The pictures put on the panel by each edit; edits touch nothing else."""
    pictures_shown: list[list[str]] = []
    for call in panel.edit.await_args_list:
        assert set(call.kwargs) == {"attachments"}
        files: list[discord.File] = call.kwargs["attachments"]
        for file in files:
            file.close()
        pictures_shown.append([file.filename for file in files])
    return pictures_shown


async def test_the_panel_switches_to_the_baby_on_hatch_and_skips_unchanged_ticks(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    panel = await with_panel(bot, server)
    almost = rules.HATCHING_TIME - FULL_GAP
    await lay(
        bot,
        phase=Phase.HATCHING,
        gap=timedelta(minutes=1),
        phase_seconds=almost.total_seconds(),
    )

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + timedelta(minutes=2))
    await cog.run_tick(NOW + timedelta(minutes=2) + FULL_GAP)
    await cog.run_tick(NOW + timedelta(minutes=4) + FULL_GAP)

    assert (await current_life(bot)).phase is Phase.ALIVE
    assert panel_pictures(panel) == [["egg.png"], ["baby.png"]]
    assert house_reports(server) == []


async def test_a_restart_puts_the_panel_picture_on_once_more(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    panel = await with_panel(bot, server)

    await cog.run_tick(NOW)
    bot.shown_images.clear()
    await cog.run_tick(NOW + timedelta(minutes=2))
    await cog.run_tick(NOW + timedelta(minutes=4))

    assert panel_pictures(panel) == [["egg.png"], ["egg.png"]]


async def test_a_missing_panel_is_left_alone_by_the_tick(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    await with_panel(bot, server)
    server.house.fetch_message.side_effect = discord.NotFound(
        MagicMock(status=404), "Unknown Message"
    )

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + timedelta(minutes=2))

    assert house_reports(server) == []
    assert (await bot.settings.get(GUILD_ID)).house_panel_message_id == PANEL_ID
    assert all(
        call.args[:1] != (HOUSE_PANEL,) for call in server.house.send.await_args_list
    )


async def test_missing_art_leaves_the_panel_alone(
    cog: LifeLoop,
    bot: app.WispBot,
    server: FakeServer,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(announce, "ASSETS_DIR", tmp_path)
    monkeypatch.setattr(pictures, "ASSETS_DIR", tmp_path)
    panel = await with_panel(bot, server)

    await cog.run_tick(NOW)

    server.house.fetch_message.assert_not_awaited()
    panel.edit.assert_not_awaited()
    assert house_reports(server) == []


async def test_a_refused_panel_picture_falls_back_and_is_reported_once(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    panel = await with_panel(bot, server)
    refused = discord.HTTPException(MagicMock(status=400), "Invalid Form Body")
    panel.edit.side_effect = [refused, panel, refused, panel]

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + timedelta(minutes=2))

    assert panel_pictures(panel) == [["egg.png"], [], ["egg.png"], []]
    (report,) = house_reports(server)
    assert report.startswith(
        "Error in attaching the Poke WiSP panel picture: HTTPException"
    )


async def test_the_status_posts_first_message_has_the_egg_banner(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    await configure(bot)

    await cog.run_tick(NOW)

    assert post_pictures(server) == [["egg-status.png"]]


async def test_the_card_switches_to_the_baby_on_hatch_and_skips_unchanged_ticks(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    await configure(bot)
    almost = rules.HATCHING_TIME - FULL_GAP
    await lay(
        bot,
        phase=Phase.HATCHING,
        gap=timedelta(minutes=1),
        phase_seconds=almost.total_seconds(),
    )

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + timedelta(minutes=2))
    await cog.run_tick(NOW + timedelta(minutes=2) + FULL_GAP)
    await cog.run_tick(NOW + timedelta(minutes=4) + FULL_GAP)

    assert (await current_life(bot)).phase is Phase.ALIVE
    assert post_pictures(server) == [["egg-status.png"], ["baby-status.png"]]


async def test_missing_art_never_breaks_the_card(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    await configure(bot)
    life = await lay(bot)
    life.stage = life.peak_stage = Stage.TEEN
    await bot.lives.save(GUILD_ID, life)

    await cog.run_tick(NOW)

    assert post_pictures(server) == [[]]
    content = card_text(server.card_edit.await_args.kwargs)
    assert "LIFE STAGE ・ TEEN" in content
    assert house_reports(server) == []
    server.status.send.assert_not_awaited()


# ---
# The Vault
# ---


async def test_tick_refreshes_the_vault_after_the_status_card(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    life = await lay(bot)
    await bot.players.add_points(GUILD_ID, USER_ID, 5)
    await interact(bot, life, NOW - timedelta(hours=2))
    order: list[str] = []
    server.card_edit.side_effect = lambda **_: order.append("card")
    vault_send = server.vault.send.side_effect

    def record(*args: Any, **kwargs: Any) -> MagicMock:
        if "view" in kwargs:
            order.append("vault")
        return cast(MagicMock, vault_send(*args, **kwargs))

    server.vault.send.side_effect = record

    await cog.run_tick(NOW)

    assert order == ["card", "vault"]
    board = card_text(server.vault.send.await_args.kwargs)
    assert board.splitlines()[-1] == FRAME.footer
    assert f"<@{USER_ID}>" in board


async def test_vault_failure_is_reported_without_losing_the_card(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    cog._banners_refreshed.add(GUILD_ID)
    server.vault.fetch_message.side_effect = discord.Forbidden(
        MagicMock(status=403), "Missing Access"
    )

    await cog.run_tick(NOW)

    server.card_edit.assert_awaited_once()
    server.vault.send.assert_awaited_once()
    (report,) = server.vault.send.await_args.args
    assert report.startswith("Error in updating the Leaderboard card: Forbidden")


# ---
# Events
# ---


async def test_death_posts_died_then_asks_and_lays_no_egg(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot, health=0.0)

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + rules.TICK_EVERY)

    dead = await current_life(bot)
    assert (dead.version, dead.phase) == (1, Phase.DEAD)
    died, bach, question = house_texts(server)
    assert mentions_version(died, 1)
    assert bach == ""
    assert question == BEGIN_AGAIN
    card = server.card_edit.await_args.kwargs
    assert card_text(card) == WAITING
    assert button_ids(card["view"]) == ["wisp:begin"]


async def test_an_ending_whose_question_never_came_can_still_begin_from_the_card(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    await configure(bot)
    await lay(bot, phase=Phase.PASSED, health=0.0)

    await cog.run_tick(NOW)

    server.house.send.assert_not_awaited()
    waiting = server.card_edit.await_args.kwargs
    assert card_text(waiting) == WAITING
    (button,) = card_buttons(waiting)
    assert isinstance(button, discord.ui.Button)
    assert (button.label, button.custom_id, button.disabled) == (
        "Begin again",
        "wisp:begin",
        False,
    )
    card = waiting_card()

    pressed = await press_begin(bot, server, staff_member(), card)

    egg = await current_life(bot)
    assert (egg.version, egg.from_coal) == (2, True)
    assert private_reply(pressed) == "♪ A new egg is on its way."
    card.edit.assert_not_awaited()
    shown = server.card_edit.await_args.kwargs
    assert "LIFE STAGE ・ EGG" in card_text(shown)
    assert_house_button(shown["view"])


async def test_a_waiting_card_keeps_the_banner_of_his_last_stage(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    await configure(bot)
    await lay(bot, health=0.0)

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + rules.TICK_EVERY)

    waiting, still_waiting = server.card_edit.await_args_list
    for edit in (waiting, still_waiting):
        assert card_text(edit.kwargs) == WAITING
        assert edit.kwargs["attachments"] == []
    assert post_pictures(server) == [["baby-status.png"]]
    assert server.starter_edit.await_args.kwargs["content"] == STATUS_FIRST_LINE


async def test_no_favorite_song_is_picked_while_waiting(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    dead = await lay(bot, phase=Phase.DEAD, health=0.0)
    assert dead.id is not None
    await bot.activity_log.record_feed(
        GUILD_ID, dead.id, USER_ID, viibr_track(1), 5, 9, NOW - timedelta(days=1)
    )

    await cog.run_tick(NOW)

    server.mealtime.send.assert_not_awaited()
    assert await bot.wisp_lunchbox.favorites(GUILD_ID, 10) == []


async def test_a_cold_egg_waits_and_the_next_egg_takes_the_next_version(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    nearly_cold = rules.EGG_WARMTH.total_seconds() - 1
    await lay(bot, phase=Phase.EGG, health=0.0, phase_seconds=nearly_cold)

    await cog.run_tick(NOW)

    cold = await current_life(bot)
    assert (cold.version, cold.phase, cold.ended_at) == (1, Phase.COLD, NOW)
    assert len(house_texts(server)) == 3
    assert await bot.lives.next_version(GUILD_ID) == 2

    await press_begin(bot, server, staff_member())

    egg = await current_life(bot)
    assert (egg.version, egg.phase, egg.from_coal) == (2, Phase.EGG, False)
    assert await bot.lives.next_version(GUILD_ID) == 3


async def test_an_ended_life_waits_through_every_tick(
    cog: LifeLoop,
    bot: app.WispBot,
    server: FakeServer,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await configure(bot)
    add_banners(tmp_path, "egg")
    monkeypatch.setattr(announce, "ASSETS_DIR", tmp_path)
    monkeypatch.setattr(pictures, "ASSETS_DIR", tmp_path)
    await lay(bot, phase=Phase.DEAD, health=0.0)

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + FULL_GAP)
    bot.shown_images.clear()
    await cog.run_tick(NOW + 2 * FULL_GAP)

    assert [life.version for life in await bot.lives.history(GUILD_ID)] == [1]
    server.house.send.assert_not_awaited()
    edits = server.card_edit.await_args_list
    assert [card_text(edit.kwargs) for edit in edits] == [WAITING] * 3
    assert all(button_ids(edit.kwargs["view"]) == ["wisp:begin"] for edit in edits)
    assert post_pictures(server) == [["egg-status.png"], ["egg-status.png"]]
    assert all(edit.kwargs["attachments"] == [] for edit in edits)
    server.vault.send.assert_awaited()


async def test_an_ended_life_at_tick_start_lays_nothing_and_gives_nothing(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    passed = await lay(bot, phase=Phase.PASSED, health=40.0)
    assert passed.id is not None
    track = Track(TrackKind.VIIBR, "track", "https://viibrmusic.com/songs/track")
    await bot.activity_log.record_feed(
        GUILD_ID, passed.id, USER_ID, track, 5, 1, NOW - timedelta(days=1)
    )

    await cog.run_tick(NOW)

    assert (await current_life(bot)).id == passed.id
    server.house.send.assert_not_awaited()
    assert await bot.keepsakes.of(GUILD_ID, USER_ID) == []


async def test_frozen_guild_does_not_drain(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot, frozen=True)
    await lay(bot, health=50.0)

    await cog.run_tick(NOW)

    life = await current_life(bot)
    assert life.health == 50.0
    assert life.phase_seconds == 0.0
    assert life.last_tick_at == NOW
    server.house.send.assert_not_awaited()
    server.card_edit.assert_awaited_once()


# ---
# The childhood cold
# ---


class LowRng(random.Random):
    """An rng whose `uniform` always lands on the low end of its range."""

    def uniform(self, a: float, b: float) -> float:
        return a


async def legacy_child(bot: app.WispBot) -> Life:
    """A Child hatched five days ago, saved before colds existed."""
    life = await lay(bot, health=80.0, stage=Stage.CHILD)
    life.hatched_at = life.stage_started_at = NOW - timedelta(days=5)
    await bot.lives.save(GUILD_ID, life)
    return life


async def test_a_legacy_child_catches_his_cold_on_the_next_tick(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    await configure(bot)
    (stage_art.parent / "moments").mkdir()
    (stage_art.parent / "moments" / "sick_child.png").write_bytes(b"png")
    add_banners(stage_art.parent, "child")
    await legacy_child(bot)
    cog.rng = LowRng()

    await cog.run_tick(NOW)

    life = await current_life(bot)
    assert life.cold_due_at == NOW - timedelta(days=5) + rules.COLD_EARLIEST
    assert life.had_cold
    assert life.cold_left == (rules.SICK_FOR - FULL_GAP).total_seconds()
    sick_lines = set(LINES[(Moment.SICK, Mood.HAPPY)])
    (post,) = [
        call for call in server.house.send.await_args_list if call.args[0] in sick_lines
    ]
    assert post.kwargs["file"].filename == "sick_child.png"
    assert post_pictures(server) == [["child-status.png"]]


async def test_a_frozen_child_gets_his_cold_scheduled_but_not_started(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot, frozen=True)
    await legacy_child(bot)
    cog.rng = LowRng()

    await cog.run_tick(NOW)

    life = await current_life(bot)
    assert life.cold_due_at == NOW - timedelta(days=5) + rules.COLD_EARLIEST
    assert (life.had_cold, life.cold_left) == (False, 0.0)
    server.house.send.assert_not_awaited()


# ---
# Chores
# ---


async def test_the_tick_posts_a_due_nap(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    life = await lay(bot, gap=NOW - NAP_TIME + rules.TICK_EVERY)
    server.house.send.return_value = MagicMock(spec=discord.Message, id=4321)

    await cog.run_tick(NAP_TIME)

    (nap_post,) = [
        call for call in server.house.send.await_args_list if "view" in call.kwargs
    ]
    button, poke = nap_post.kwargs["view"].children
    assert isinstance(button, ChoreButton)
    assert (poke.label, poke.custom_id) == ("Poke WiSP", "wisp:poke")
    assert (button.item.label, button.item.custom_id) == (
        "Lights off",
        f"wisp:chore:nap:{life.id}",
    )
    assert nap_post.kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )
    napping = await current_life(bot)
    assert napping.nap_left > 0
    assert napping.nap_message_id == 4321


async def test_nothing_posts_while_frozen(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot, frozen=True)
    await lay(bot, gap=NOW - NAP_TIME + rules.TICK_EVERY)

    await cog.run_tick(NAP_TIME)

    server.house.send.assert_not_awaited()
    assert (await current_life(bot)).nap_left == 0.0


async def test_he_does_not_go_quiet_while_napping(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    gone_quiet(bot)
    life = await lay(bot, gap=timedelta(minutes=5))
    life.nap_left = rules.NAP_FOR.total_seconds()
    await bot.lives.save(GUILD_ID, life)

    await cog.run_tick(NOW)

    server.house.send.assert_not_awaited()


# ---
# Quiet
# ---


def gone_quiet(bot: app.WispBot, at: datetime = NOW - rules.QUIET_AFTER) -> None:
    """A member last talked in the House or poked Wisp at `at`."""
    bot.talk.stir(GUILD_ID, at)


async def test_quiet_line_once_per_stretch(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    gone_quiet(bot)
    await lay(bot, gap=timedelta(minutes=5))

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + timedelta(minutes=5))
    assert server.house.send.await_count == 1

    gone_quiet(bot, NOW + timedelta(minutes=6))
    await cog.run_tick(NOW + timedelta(minutes=10))
    assert server.house.send.await_count == 1

    await cog.run_tick(NOW + timedelta(minutes=10) + rules.QUIET_AFTER)
    assert server.house.send.await_count == 2
    assert server.house.send.await_args.kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )


@pytest.mark.parametrize(
    ("stage", "picture"),
    [
        (Stage.BABY, "babysleep.gif"),
        (Stage.CHILD, "childsleep.gif"),
        (Stage.TEEN, "teensleep.gif"),
        (Stage.ADULT, "adultsleep.gif"),
    ],
)
async def test_the_quiet_post_shows_his_stages_sleeping_gif(
    cog: LifeLoop,
    bot: app.WispBot,
    server: FakeServer,
    stage: Stage,
    picture: str | None,
) -> None:
    await configure(bot)
    gone_quiet(bot)
    await lay(bot, gap=timedelta(minutes=5), stage=stage)

    await cog.run_tick(NOW)

    (post,) = server.house.send.await_args_list
    shown = post.kwargs["file"].filename if "file" in post.kwargs else None
    assert shown == picture
    (poke,) = post.kwargs["view"].children
    assert (poke.label, poke.custom_id) == ("Poke WiSP", "wisp:poke")


async def test_no_quiet_line_before_the_quiet_time(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    gone_quiet(bot, NOW - rules.QUIET_AFTER + timedelta(seconds=1))

    await cog.run_tick(NOW)

    server.house.send.assert_not_awaited()


async def test_credited_interactions_do_not_keep_the_house_from_going_quiet(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    gone_quiet(bot)
    life = await lay(bot, gap=timedelta(minutes=5))
    await interact(bot, life, NOW - timedelta(minutes=1))

    await cog.run_tick(NOW)

    assert server.house.send.await_count == 1


async def test_after_a_restart_the_quiet_is_counted_from_the_first_tick(
    cog: LifeLoop,
    bot: app.WispBot,
    server: FakeServer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await configure(bot)
    await lay(bot, gap=timedelta(minutes=5))
    quiet: list[datetime] = []
    pick = bot.lines.pick

    def note_quiet(moment: Moment, mood: Mood, **fields: str) -> str:
        if moment is Moment.QUIET:
            quiet.append(now)
        return pick(moment, mood, **fields)

    monkeypatch.setattr(bot.lines, "pick", note_quiet)

    for now in (
        NOW,
        NOW + rules.QUIET_AFTER - timedelta(minutes=5),
        NOW + rules.QUIET_AFTER,
    ):
        await cog.run_tick(now)

    assert quiet == [NOW + rules.QUIET_AFTER]


async def test_no_quiet_line_while_frozen(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot, frozen=True)
    gone_quiet(bot)
    await lay(bot)

    await cog.run_tick(NOW)

    server.house.send.assert_not_awaited()


async def test_no_quiet_line_for_an_egg(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    gone_quiet(bot)
    await lay(bot, phase=Phase.EGG, health=0.0)

    await cog.run_tick(NOW)

    server.house.send.assert_not_awaited()


@pytest.mark.parametrize(
    ("health", "expected"), [(80.0, Mood.HAPPY), (5.0, Mood.HANGRY)]
)
async def test_quiet_line_matches_his_mood(
    cog: LifeLoop,
    bot: app.WispBot,
    server: FakeServer,
    monkeypatch: pytest.MonkeyPatch,
    health: float,
    expected: Mood,
) -> None:
    await configure(bot)
    gone_quiet(bot)
    await lay(bot, health=health, version=3)
    picked: list[tuple[Moment, Mood, dict[str, str]]] = []

    def pick(moment: Moment, mood: Mood, **fields: str) -> str:
        picked.append((moment, mood, fields))
        return "line"

    monkeypatch.setattr(bot.lines, "pick", pick)

    await cog.run_tick(NOW)

    assert [(m, mood) for m, mood, _ in picked if m is Moment.QUIET] == [
        (Moment.QUIET, expected)
    ]


# ---
# Guild isolation
# ---


async def test_failing_guild_is_reported_and_the_next_one_still_ticks(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    broken_id = GUILD_ID - 1
    broken_guild = MagicMock(spec=discord.Guild)
    broken_guild.id = broken_id
    guilds = {broken_id: broken_guild, GUILD_ID: server.guild}
    monkeypatch.setattr(bot, "get_guild", guilds.get)
    for guild_id in guilds:
        await bot.settings.update(
            guild_id,
            house_channel_id=HOUSE_ID,
            studio_forum_id=FORUM_ID,
            status_thread_id=STATUS_ID,
            status_message_id=CARD_ID,
            vault_thread_id=VAULT_ID,
            vault_message_id=VAULT_MESSAGE_ID,
        )
    await lay(bot)
    current = bot.lives.current

    async def current_or_fail(guild_id: int) -> Life | None:
        if guild_id == broken_id:
            raise pymysql.err.OperationalError(2013, "Lost connection")
        return await current(guild_id)

    monkeypatch.setattr(bot.lives, "current", current_or_fail)
    reported: Any = AsyncMock()
    monkeypatch.setattr(bot, "report_error", reported)

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + FULL_GAP)

    assert (await current_life(bot)).last_tick_at == NOW + FULL_GAP
    assert reported.await_count == 2
    for call in reported.await_args_list:
        guild, context, error = call.args
        assert guild is broken_guild
        assert context == "life loop"
        assert isinstance(error, pymysql.err.OperationalError)


async def test_discord_failure_in_one_guild_is_reported_with_that_guild(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    await configure(bot)
    await lay(bot)
    forbidden = discord.Forbidden(MagicMock(status=403), "Missing Access")
    monkeypatch.setattr(life_loop, "post_events", AsyncMock(side_effect=forbidden))
    reported: Any = AsyncMock()
    monkeypatch.setattr(bot, "report_error", reported)

    await cog.run_tick(NOW)

    reported.assert_awaited_once_with(server.guild, "life loop", forbidden)


async def test_guild_the_bot_cannot_see_is_skipped(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    await configure(bot)
    await lay(bot, health=50.0)
    monkeypatch.setattr(bot, "get_guild", lambda _id: None)

    await cog.run_tick(NOW)

    life = await current_life(bot)
    assert life.last_tick_at == NOW - FULL_GAP
    server.house.send.assert_not_awaited()
    server.card_edit.assert_not_awaited()
    server.status.send.assert_not_awaited()


# ---
# The loop
# ---


async def test_loop_error_is_posted_in_every_house_and_loop_continues(
    cog: LifeLoop,
    bot: app.WispBot,
    server: FakeServer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    other = FakeServer()
    other.guild.id = GUILD_ID + 1
    guilds = {GUILD_ID: server.guild, GUILD_ID + 1: other.guild}
    monkeypatch.setattr(bot, "get_guild", guilds.get)
    for guild_id in guilds:
        await bot.settings.update(guild_id, house_channel_id=HOUSE_ID)
    ticks = 0
    recovered = asyncio.Event()

    async def flaky(now: datetime) -> None:
        nonlocal ticks
        ticks += 1
        if ticks == 1:
            raise RuntimeError("database went away")
        recovered.set()

    monkeypatch.setattr(cog, "run_tick", flaky)
    monkeypatch.setattr(bot, "wait_until_ready", AsyncMock())
    monkeypatch.setattr(life_loop, "TICK_EVERY", timedelta(milliseconds=10))
    cog.tick_loop.change_interval(seconds=0.01)

    await cog.cog_load()
    try:
        await asyncio.wait_for(recovered.wait(), timeout=5)
    finally:
        await cog.cog_unload()

    line = "Error in life loop: RuntimeError: database went away"
    for house in (server.house, other.house):
        house.send.assert_awaited_once()
        assert house.send.await_args.args == (line,)
    assert ticks >= 2


async def test_loop_waits_before_restarting_after_an_error(
    cog: LifeLoop, bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    ticks = AsyncMock(side_effect=RuntimeError("bug"))
    monkeypatch.setattr(cog, "run_tick", ticks)
    monkeypatch.setattr(bot, "wait_until_ready", AsyncMock())
    monkeypatch.setattr(bot, "report_error_everywhere", AsyncMock())

    await cog.cog_load()
    await asyncio.sleep(0.2)
    await cog.cog_unload()
    await asyncio.sleep(0.05)

    assert ticks.await_count == 1
    assert not cog.tick_loop.is_running()


async def test_unload_stops_the_loop(
    cog: LifeLoop, bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bot, "wait_until_ready", AsyncMock())
    monkeypatch.setattr(cog, "run_tick", AsyncMock())

    await cog.cog_load()
    assert cog.tick_loop.is_running()
    await cog.cog_unload()
    await asyncio.sleep(0)

    assert not cog.tick_loop.is_running()


def test_the_loop_runs_every_tick_interval(cog: LifeLoop) -> None:
    assert cog.tick_loop.seconds == rules.TICK_EVERY.total_seconds()


async def test_cog_is_registered_and_set_up(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_cog: Any = AsyncMock()
    monkeypatch.setattr(bot, "add_cog", add_cog)
    add_dynamic_items = MagicMock()
    monkeypatch.setattr(bot, "add_dynamic_items", add_dynamic_items)

    await life_loop.setup(bot)

    assert app.EXTENSIONS.index("cogs.chores") < app.EXTENSIONS.index("cogs.life_loop")
    (added,) = add_cog.await_args.args
    assert isinstance(added, LifeLoop)
    add_dynamic_items.assert_called_once_with(BeginButton)


# ---
# Begin again
# ---


def make_member(
    user_id: int = USER_ID,
    *,
    manage_guild: bool = False,
    role_ids: tuple[int, ...] = (),
) -> MagicMock:
    member = MagicMock(spec=discord.Member)
    member.id = user_id
    member.guild = MagicMock(spec=discord.Guild, id=GUILD_ID)
    member.display_name = f"Member{user_id}"
    member.guild_permissions = discord.Permissions(manage_guild=manage_guild)
    roles = []
    for role_id in role_ids:
        role = MagicMock(spec=discord.Role, id=role_id)
        role.is_default.return_value = False
        roles.append(role)
    member.roles = roles
    return member


def staff_member() -> MagicMock:
    return make_member(STAFF_ID, manage_guild=True)


def question_post() -> MagicMock:
    """The House's Do you want to begin again? post, as a pressed button sees it."""
    message = MagicMock(spec=discord.Message)
    message.flags = discord.MessageFlags()
    message.edit = AsyncMock()
    return message


def waiting_card() -> MagicMock:
    """The waiting status card, a Components V2 message, as a pressed button sees it."""
    message = question_post()
    message.flags = discord.MessageFlags(components_v2=True)
    return message


async def press_begin(
    bot: app.WispBot,
    server: FakeServer,
    member: MagicMock,
    question: MagicMock | None = None,
) -> MagicMock:
    """Press the Begin again button as `member`; return the interaction."""
    interaction = MagicMock(spec=discord.Interaction)
    interaction.client = bot
    interaction.guild = server.guild
    interaction.guild_id = GUILD_ID
    interaction.channel = server.house
    interaction.user = member
    interaction.message = question if question is not None else question_post()
    interaction.response = MagicMock()
    interaction.response.is_done.return_value = False

    async def answer(*_args: Any, **_kwargs: Any) -> None:
        interaction.response.is_done.return_value = True

    interaction.response.defer = AsyncMock(side_effect=answer)
    interaction.response.send_message = AsyncMock(side_effect=answer)
    interaction.followup = MagicMock()
    interaction.followup.send = AsyncMock()
    await BeginButton().callback(interaction)
    return interaction


def private_reply(interaction: MagicMock) -> str:
    """The one private answer to a press, checked to ping nobody."""
    interaction.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
    interaction.followup.send.assert_awaited_once()
    kwargs = interaction.followup.send.await_args.kwargs
    assert kwargs["ephemeral"] is True
    assert kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )
    (text,) = interaction.followup.send.await_args.args
    return str(text)


def retired(question: MagicMock) -> bool:
    """Whether a pressed message was edited, each time only to disable Begin again."""
    edits = question.edit.await_args_list
    for edit in edits:
        (button,) = edit.kwargs["view"].children
        if not (
            isinstance(button, discord.ui.Button)
            and (button.custom_id, button.disabled) == ("wisp:begin", True)
        ):
            return False
    return bool(edits)


def assert_house_button(view: discord.ui.LayoutView) -> None:
    """The live status card's only button jumps to Wisp's House."""
    (button,) = card_buttons({"view": view})
    assert isinstance(button, discord.ui.Button)
    assert (button.label, button.url) == ("WiSP's House", HOUSE_URL)
    assert button.style is discord.ButtonStyle.link


def button_ids(view: discord.ui.View | discord.ui.LayoutView) -> list[str | None]:
    """The custom ids of a view's buttons, in its rows too, persistent ones included."""
    ids: list[str | None] = []
    for child in view.walk_children():
        button = child.item if isinstance(child, discord.ui.DynamicItem) else child
        if isinstance(button, discord.ui.Button):
            ids.append(button.custom_id)
    return ids


async def test_a_staff_press_after_a_farewell_lays_the_coal_egg_halfway_hatched(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    panel = await with_panel(bot, server)
    await lay(bot, phase=Phase.PASSED, health=0.0)
    await cog.run_tick(NOW)
    server.card_edit.reset_mock()
    server.starter_edit.reset_mock()
    question = question_post()

    pressed = await press_begin(bot, server, staff_member(), question)

    egg = await current_life(bot)
    assert (egg.version, egg.phase, egg.from_coal) == (2, Phase.EGG, True)
    assert egg.egg_food == rules.COAL_EGG_FOOD == rules.EGG_FOOD_NEEDED // 2
    (laid,) = server.house.send.await_args_list
    assert laid.args[0] in {
        line.format(version="2") for line in LINES[(Moment.COAL_EGG, Mood.HAPPY)]
    }
    assert laid.kwargs["file"].filename == "egg.png"
    assert button_ids(laid.kwargs["view"]) == ["wisp:poke"]
    question.edit.assert_awaited_once()
    used = question.edit.await_args.kwargs["view"]
    (button,) = used.children
    assert isinstance(button, discord.ui.Button)
    assert (button.label, button.custom_id, button.disabled) == (
        "Begin again",
        "wisp:begin",
        True,
    )
    assert private_reply(pressed) == "♪ A new egg is on its way."
    card = server.card_edit.await_args.kwargs
    assert "LIFE STAGE ・ EGG" in card_text(card)
    assert_house_button(card["view"])
    assert post_pictures(server) == []
    assert panel_pictures(panel) == [["egg.png"]]
    assert house_reports(server) == []


async def test_a_staff_press_after_a_death_lays_a_fresh_egg(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot, phase=Phase.DEAD, health=0.0)

    pressed = await press_begin(bot, server, staff_member())

    egg = await current_life(bot)
    assert (egg.version, egg.phase, egg.from_coal, egg.egg_food) == (
        2,
        Phase.EGG,
        False,
        0,
    )
    (laid,) = house_texts(server)
    assert laid in {
        line.format(version="2") for line in LINES[(Moment.NEW_EGG, Mood.HAPPY)]
    }
    assert private_reply(pressed) == "♪ A new egg is on its way."


@pytest.mark.parametrize("kind", ["owner", "staff role"])
async def test_every_kind_of_staff_may_begin_again(
    bot: app.WispBot, server: FakeServer, kind: str
) -> None:
    await configure(bot)
    await lay(bot, phase=Phase.DEAD, health=0.0)
    if kind == "owner":
        member = make_member(OWNER_ID)
    else:
        await bot.settings.add_staff_role(GUILD_ID, STAFF_ROLE_ID)
        member = make_member(role_ids=(STAFF_ROLE_ID,))

    pressed = await press_begin(bot, server, member)

    assert (await current_life(bot)).version == 2
    assert private_reply(pressed) == "♪ A new egg is on its way."


async def test_anyone_else_is_refused_and_nothing_is_laid(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    dead = await lay(bot, phase=Phase.DEAD, health=0.0)
    question = question_post()

    pressed = await press_begin(bot, server, make_member(), question)

    assert private_reply(pressed) == "♪ Only staff can start a new WiSP."
    assert (await current_life(bot)).id == dead.id
    server.house.send.assert_not_awaited()
    question.edit.assert_not_awaited()
    server.card_edit.assert_not_awaited()


async def test_two_staff_pressing_at_once_lay_one_egg(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot, phase=Phase.DEAD, health=0.0)
    question = question_post()

    first, second = await asyncio.gather(
        press_begin(bot, server, staff_member(), question),
        press_begin(bot, server, make_member(OWNER_ID), question),
    )

    assert [life.version for life in await bot.lives.history(GUILD_ID)] == [2, 1]
    assert len(house_texts(server)) == 1
    assert sorted([private_reply(first), private_reply(second)]) == [
        "♪ A new egg is on its way.",
        "♪ WiSP is already here.",
    ]
    assert question.edit.await_count == 2
    assert retired(question)


async def test_a_second_press_finds_wisp_already_here(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot, phase=Phase.COLD, health=0.0)
    question = question_post()
    await press_begin(bot, server, staff_member(), question)

    again = await press_begin(bot, server, staff_member(), question)

    assert private_reply(again) == "♪ WiSP is already here."
    assert [life.version for life in await bot.lives.history(GUILD_ID)] == [2, 1]
    assert len(house_texts(server)) == 1
    assert question.edit.await_count == 2
    assert retired(question)


async def test_a_stale_button_while_he_lives_lays_nothing(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    life = await lay(bot, health=80.0)
    question = question_post()

    pressed = await press_begin(bot, server, staff_member(), question)

    assert private_reply(pressed) == "♪ WiSP is already here."
    assert (await current_life(bot)).id == life.id
    server.house.send.assert_not_awaited()
    question.edit.assert_awaited_once()
    assert retired(question)
    server.card_edit.assert_not_awaited()


async def test_a_question_that_cannot_be_edited_is_reported_and_the_egg_still_comes(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot, phase=Phase.DEAD, health=0.0)
    question = question_post()
    question.edit.side_effect = discord.NotFound(
        MagicMock(status=404), "Unknown Message"
    )

    pressed = await press_begin(bot, server, staff_member(), question)

    assert (await current_life(bot)).version == 2
    (report,) = house_reports(server)
    assert report.startswith("Error in the Begin again button: NotFound")
    assert private_reply(pressed) == "♪ A new egg is on its way."


async def test_a_database_failure_is_reported_where_the_button_was_pressed(
    bot: app.WispBot, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    await configure(bot)
    await lay(bot, phase=Phase.DEAD, health=0.0)
    broken = AsyncMock(side_effect=pymysql.err.OperationalError(2003, "down"))
    monkeypatch.setattr(bot.lives, "current", broken)

    pressed = await press_begin(bot, server, staff_member())

    (report,) = house_reports(server)
    assert report.startswith("Error in the Begin again button: OperationalError")
    pressed.followup.send.assert_awaited_once_with(USER_ERROR, ephemeral=True)


async def test_the_begin_again_button_survives_a_restart(
    bot: app.WispBot, server: FakeServer
) -> None:
    button = BeginButton()
    assert (button.item.label, button.item.custom_id) == ("Begin again", "wisp:begin")
    match = BeginButton.__discord_ui_compiled_template__.fullmatch("wisp:begin")
    assert match is not None
    restored = await BeginButton.from_custom_id(
        MagicMock(spec=discord.Interaction), MagicMock(spec=discord.ui.Button), match
    )
    assert isinstance(restored, BeginButton)
    await configure(bot)
    await lay(bot, phase=Phase.DEAD, health=0.0)

    pressed = await press_begin(bot, server, staff_member())

    assert private_reply(pressed) == "♪ A new egg is on its way."


def staff_context(server: FakeServer, bot: app.WispBot) -> MagicMock:
    """A `!wisp begin` typed by staff in Wisp's House."""
    ctx = MagicMock(spec=commands.Context)
    ctx.bot = bot
    ctx.guild = server.guild
    ctx.channel = server.house
    ctx.author = staff_member()
    return ctx


async def test_typing_begin_lays_the_next_egg(
    bot: app.WispBot, server: FakeServer, stage_art: Path
) -> None:
    await configure(bot)
    await lay(bot, phase=Phase.PASSED, health=0.0)

    await life_loop.begin(staff_context(server, bot))

    egg = await current_life(bot)
    assert (egg.version, egg.phase, egg.from_coal) == (2, Phase.EGG, True)
    laid, answer = house_texts(server)
    assert laid in {
        line.format(version="2") for line in LINES[(Moment.COAL_EGG, Mood.HAPPY)]
    }
    assert answer == "♪ A new egg is on its way."
    card = server.card_edit.await_args.kwargs
    assert_house_button(card["view"])


async def test_typing_begin_while_he_lives_lays_nothing(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    life = await lay(bot, health=80.0)

    await life_loop.begin(staff_context(server, bot))

    assert (await current_life(bot)).id == life.id
    assert house_texts(server) == ["♪ WiSP is already here."]
    server.card_edit.assert_not_awaited()


async def test_begin_is_a_staff_command(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bot, "add_cog", AsyncMock())
    monkeypatch.setattr(bot, "add_dynamic_items", MagicMock())

    await life_loop.setup(bot)

    assert bot.get_command("begin") is life_loop.begin
    member = MagicMock(spec=commands.Context, bot=bot, author=make_member())
    staff = MagicMock(spec=commands.Context, bot=bot, author=staff_member())
    assert not await staff_check(member)
    assert await staff_check(staff)


async def test_a_restart_between_the_egg_and_the_badges_is_healed_on_the_next_tick(
    cog: LifeLoop, bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    ended = new_egg(1, NOW - timedelta(days=3))
    ended.phase = Phase.DEAD
    ended.ended_at = NOW - timedelta(hours=1)
    ended = await bot.lives.insert(GUILD_ID, ended)
    assert ended.id is not None
    await lay(bot, phase=Phase.EGG, version=2)
    await bot.badges.set_role(GUILD_ID, "egg_warmer", BADGE_ROLE_ID)
    await bot.badges.record(GUILD_ID, 1, "egg_warmer", ended.id, 1, NOW)
    role = MagicMock(spec=discord.Role)
    server.guild.get_role.side_effect = {BADGE_ROLE_ID: role}.get
    member = MagicMock(spec=discord.Member)
    member.remove_roles = AsyncMock()
    server.guild.fetch_member = AsyncMock(return_value=member)

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + rules.TICK_EVERY)

    member.remove_roles.assert_awaited_once_with(role, reason="WiSP v1's life ended")
    assert await bot.badges.pending(GUILD_ID) == []
    assert house_reports(server) == []


# ---
# Wisp's Craving
# ---


async def test_each_tick_ends_idle_cravings(
    bot: app.WispBot, cog: LifeLoop, monkeypatch: pytest.MonkeyPatch
) -> None:
    await configure(bot)
    sweep = AsyncMock()
    monkeypatch.setattr(life_loop, "end_idle_cravings", sweep)

    await cog.run_tick(NOW)

    sweep.assert_awaited_once_with(bot, NOW)


async def test_a_craving_sweep_the_database_fails_is_reported_once(
    bot: app.WispBot, cog: LifeLoop, monkeypatch: pytest.MonkeyPatch
) -> None:
    await configure(bot)
    failure = pymysql.err.OperationalError(2013, "Lost connection")
    monkeypatch.setattr(life_loop, "end_idle_cravings", AsyncMock(side_effect=failure))
    reported = AsyncMock()
    monkeypatch.setattr(bot, "report_error_everywhere", reported)

    await cog.run_tick(NOW)

    reported.assert_awaited_once_with("ending idle Cravings", failure)


async def test_banners_are_refreshed_once_a_run_even_before_the_first_egg(
    cog: LifeLoop, bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    refresh = AsyncMock()
    monkeypatch.setattr(life_loop, "refresh_banners", refresh)
    await configure(bot, launch_at=None)

    await cog.run_tick(NOW)
    await cog.run_tick(NOW + FULL_GAP)

    refresh.assert_awaited_once_with(bot, GUILD_ID)
    assert await bot.lives.current(GUILD_ID) is None


async def test_a_failed_banner_refresh_is_reported_and_the_tick_goes_on(
    cog: LifeLoop,
    bot: app.WispBot,
    server: FakeServer,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failure = discord.Forbidden(MagicMock(status=403), "Missing Access")
    monkeypatch.setattr(life_loop, "refresh_banners", AsyncMock(side_effect=failure))
    await configure(bot)

    await cog.run_tick(NOW)

    (report,) = house_reports(server)
    assert report.startswith("Error in updating the Studio's banners: Forbidden")
    server.card_edit.assert_awaited()
