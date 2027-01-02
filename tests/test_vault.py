"""Tests for the ViiBR Vault card: the leaderboard, version lines and its buttons.

Discord objects are fakes; the repositories are the real ones.
"""

import asyncio
import re
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest
from discord import app_commands

import app
from cogs import groups, vault
from cogs.headers import without_title
from cogs.snacks import ShopButton, SnackPackButton
from cogs.speech import FEED_ID
from cogs.studio import LEADERBOARD_LINE
from cogs.vault import (
    refresh_vault,
    render_hall_of_fame,
    render_leaderboard,
    version_line,
)
from db.activity import ActivityRepo
from db.database import Database
from db.lives import LifeRepo
from db.players import PlayerRepo
from db.settings import SettingsRepo
from db.story import LifeStoryRepo
from tests.layout import assert_is_a_menu, layout_text
from tests.layout import section as menu_section
from wisp.disclaimer import DISCLAIMER
from wisp.life import Life, Phase, new_egg
from wisp.links import Track, TrackKind
from wisp.rules import STARTER_COINS, Stage
from wisp.text import LAYOUT_TEXT_LIMIT, UNICODE_FRAME, Frame, frame_of, text_length

GUILD_ID = 100
FORUM_ID = 10
HOUSE_ID = 20
VAULT_ID = 61
VAULT_MESSAGE_ID = 778
VAULT_TITLE_ID = 777
POSTED_ID = 779
FIRST_USER = 1
SECOND_USER = 2
LONG_ID = 10**17
NOW = datetime(2026, 10, 22, 12, 0, tzinfo=UTC)
# Without the style's emojis uploaded, every menu is plain text.
FRAME = UNICODE_FRAME
INTRO = [
    FRAME.title("Leaderboard"),
    FRAME.note("Shop the Vault with the button in `/wisp menu`."),
]
PLACES = {"This life": 0, "Rhyme Duel": 1, "Versions": 2}
# The longest emoji markup Discord makes, for every emoji of the style.
LONG_EMOJI_ID = "9" * 19


def text_display(content: str) -> discord.TextDisplay:
    return discord.TextDisplay({"type": 10, "content": content})


# ---
# Fakes
# ---


class FakeServer:
    """A guild with Wisp's House and the Vault thread."""

    def __init__(self) -> None:
        self.house = MagicMock(spec=discord.TextChannel)
        self.house.send = AsyncMock()
        self.old_card_exists = True
        self.fail_card = False
        self.vault = MagicMock(spec=discord.Thread)
        self.vault.id = VAULT_ID
        self.vault.parent_id = FORUM_ID
        self.vault.archived = False
        self.posted: list[MagicMock] = []
        self.vault.send = AsyncMock(side_effect=self.send)
        self.starter = MagicMock(spec=discord.Message)
        self.starter.attachments = ["vault.png"]
        self.starter.edit = AsyncMock()
        self.old_card = MagicMock(spec=discord.Message)
        self.old_card.components = []
        self.vault.fetch_message = AsyncMock(side_effect=self.fetch_message)
        self.deleted: list[int] = []
        self.delete_errors: dict[int, discord.HTTPException] = {}
        self.vault.get_partial_message.side_effect = self.partial
        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = GUILD_ID
        channels: dict[int, MagicMock] = {HOUSE_ID: self.house}
        self.guild.get_channel_or_thread.side_effect = channels.get

    def shows(self, text: str) -> None:
        """Make the stored card a posted layout showing `text`."""
        self.old_card.components = [text_display(text)]

    def send(self, *args: Any, **kwargs: Any) -> MagicMock:
        view = kwargs.get("view")
        if self.fail_card and view is not None:
            raise discord.Forbidden(MagicMock(status=403), "Missing Permissions")
        sent = MagicMock(id=POSTED_ID, pin=AsyncMock())
        sent.components = (
            [text_display(layout_text(view))]
            if isinstance(view, discord.ui.LayoutView)
            else []
        )
        sent.delete = AsyncMock(side_effect=lambda: self.deleted.append(sent.id))
        self.posted.append(sent)
        return sent

    async def fetch_message(self, message_id: int) -> MagicMock:
        if message_id == VAULT_ID:
            return self.starter
        if message_id == VAULT_MESSAGE_ID and self.old_card_exists:
            return self.old_card
        for sent in self.posted:
            if sent.id == message_id:
                return sent
        raise discord.NotFound(MagicMock(status=404), "Unknown Message")

    def partial(self, message_id: int) -> MagicMock:
        async def delete() -> None:
            if message_id in self.delete_errors:
                raise self.delete_errors[message_id]
            self.deleted.append(message_id)

        return MagicMock(spec=discord.PartialMessage, delete=delete)

    async def fetch_channel(self, channel_id: int) -> MagicMock:
        if channel_id != VAULT_ID:
            raise discord.NotFound(MagicMock(status=404), "Unknown Channel")
        return self.vault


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
    monkeypatch.setattr(wisp_bot, "get_guild", lambda _id: server.guild)
    monkeypatch.setattr(wisp_bot, "fetch_channel", server.fetch_channel)
    yield wisp_bot


async def configure(bot: app.WispBot) -> None:
    await bot.settings.update(
        GUILD_ID,
        house_channel_id=HOUSE_ID,
        studio_forum_id=FORUM_ID,
        vault_thread_id=VAULT_ID,
        vault_message_id=VAULT_MESSAGE_ID,
        vault_title_message_id=VAULT_TITLE_ID,
    )


def make_interaction(bot: app.WispBot, user_id: int = FIRST_USER) -> MagicMock:
    interaction = MagicMock(spec=discord.Interaction)
    interaction.client = bot
    interaction.guild = MagicMock(spec=discord.Guild)
    interaction.guild.id = GUILD_ID
    interaction.guild_id = GUILD_ID
    interaction.user = MagicMock(spec=discord.Member)
    interaction.user.id = user_id
    interaction.response = MagicMock()
    interaction.response.defer = AsyncMock()
    interaction.followup = MagicMock()
    interaction.followup.send = AsyncMock()
    return interaction


async def run(command: Any, *args: Any) -> None:
    await command.callback(*args)


def followups(interaction: MagicMock) -> list[str]:
    """Texts sent as ephemeral follow-ups that cannot ping anyone.

    The board is a layout with no header picture and is read as its text.
    """
    sent = []
    for call in interaction.followup.send.await_args_list:
        assert call.kwargs["ephemeral"] is True
        assert call.kwargs["allowed_mentions"].to_dict() == (
            discord.AllowedMentions.none().to_dict()
        )
        view = call.kwargs.get("view")
        if isinstance(view, discord.ui.LayoutView):
            assert "files" not in call.kwargs
            sent.append(layout_text(view))
        else:
            sent.append(call.args[0])
    return sent


def make_life(
    version: int,
    phase: Phase,
    *,
    hatched_ago: timedelta | None = None,
    lived: timedelta | None = None,
    peak: Stage = Stage.BABY,
    hatched_by: int | None = None,
    from_coal: bool = False,
) -> Life:
    life = new_egg(version, NOW - timedelta(days=90))
    life.phase = phase
    life.peak_stage = peak
    life.stage = peak if phase is Phase.ALIVE else Stage.EGG
    life.hatched_by = hatched_by
    life.from_coal = from_coal
    life.health = 50.0
    if hatched_ago is not None:
        life.hatched_at = NOW - hatched_ago
        if lived is not None:
            life.ended_at = life.hatched_at + lived
    return life


async def lay(bot: app.WispBot) -> Life:
    life = make_life(1, Phase.ALIVE, hatched_ago=timedelta(hours=1))
    life.hatched_at = discord.utils.utcnow() - timedelta(hours=1)
    return await bot.lives.insert(GUILD_ID, life)


async def feed_points(
    bot: app.WispBot, life: Life, user_id: int, points: int, key: str
) -> None:
    assert life.id is not None
    track = Track(TrackKind.SUNO, key, f"https://suno.com/song/{key}")
    await bot.activity_log.record_feed(
        GUILD_ID, life.id, user_id, track, points, 1, NOW
    )
    await bot.players.add_points(GUILD_ID, user_id, points)


# ---
# Activation and the board command
# ---


async def test_board_activates_once(bot: app.WispBot) -> None:
    await lay(bot)

    first = make_interaction(bot)
    await run(vault.wisp_board, first)
    activated = (await bot.players.get(GUILD_ID, FIRST_USER)).activated_at
    assert activated is not None
    first.response.defer.assert_awaited_once_with(ephemeral=True)
    radar, board = followups(first)
    assert "radar" in radar and f"{STARTER_COINS} WC to start" in radar
    assert radar.endswith(f"\n\n{DISCLAIMER}")
    assert board.startswith(INTRO[0])
    assert (await bot.players.get(GUILD_ID, FIRST_USER)).balance == STARTER_COINS

    second = make_interaction(bot)
    await run(vault.wisp_board, second)
    (board_only,) = followups(second)
    assert board_only.startswith(INTRO[0])
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert (player.activated_at, player.balance) == (activated, STARTER_COINS)


async def test_the_join_button_joins_once_and_offers_the_care_buttons(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    room = AsyncMock()
    monkeypatch.setattr(vault, "open_room", room)
    first, second = make_interaction(bot), make_interaction(bot)

    await vault.JoinWispButton().callback(first)
    await vault.JoinWispButton().callback(second)

    (welcome,) = followups(first)
    assert f"{STARTER_COINS} WC to start" in welcome and DISCLAIMER in welcome
    assert followups(second) == [
        "♪ You've already joined. Pick a button to play with him."
    ]
    for pressed in (first, second):
        assert pressed.followup.send.await_args.kwargs["wait"] is True
        view = pressed.followup.send.await_args.kwargs["view"]
        assert FEED_ID in [child.custom_id for child in view.children]
    assert room.await_count == 2
    player = await bot.players.get(GUILD_ID, FIRST_USER)
    assert player.activated_at is not None
    assert player.balance == STARTER_COINS


async def test_board_skips_a_disclaimer_already_seen(bot: app.WispBot) -> None:
    await lay(bot)
    await bot.players.see_disclaimer(GUILD_ID, FIRST_USER, discord.utils.utcnow())

    first = make_interaction(bot)
    await run(vault.wisp_board, first)

    radar, _ = followups(first)
    assert DISCLAIMER not in radar


async def test_board_puts_the_buttons_on_the_leaderboard_only(
    bot: app.WispBot,
) -> None:
    await lay(bot)
    interaction = make_interaction(bot)

    await run(vault.wisp_board, interaction)

    radar_call, board_call = interaction.followup.send.await_args_list
    assert "view" not in radar_call.kwargs
    *_, row = board_call.kwargs["view"].children
    assert isinstance(row, discord.ui.ActionRow)
    shop, snack_pack = row.children
    assert isinstance(shop, ShopButton)
    assert isinstance(snack_pack, SnackPackButton)


async def test_board_works_before_any_life_exists(bot: app.WispBot) -> None:
    interaction = make_interaction(bot)

    await run(vault.wisp_board, interaction)

    assert "Nobody" in followups(interaction)[-1]


async def test_board_is_one_layout_with_no_header_picture(bot: app.WispBot) -> None:
    await lay(bot)
    interaction = make_interaction(bot)
    await bot.players.activate(GUILD_ID, FIRST_USER, NOW)

    await run(vault.wisp_board, interaction)

    (board_call,) = interaction.followup.send.await_args_list
    assert board_call.args == ()
    assert "files" not in board_call.kwargs
    board, _ = board_call.kwargs["view"].children
    assert isinstance(board, discord.ui.TextDisplay)
    assert board.content.splitlines()[-1] == FRAME.footer


# ---
# Version lines
# ---


@pytest.mark.parametrize(
    ("life", "expected"),
    [
        pytest.param(make_life(1, Phase.EGG), "v1 ・ still an egg", id="egg"),
        pytest.param(
            make_life(1, Phase.EGG, from_coal=True),
            "v1 ・ still an egg ・ from coal",
            id="coal-egg",
        ),
        pytest.param(make_life(1, Phase.HATCHING), "v1 ・ hatching now", id="hatching"),
        pytest.param(
            make_life(
                1, Phase.ALIVE, hatched_ago=timedelta(days=12, hours=1), peak=Stage.TEEN
            ),
            "v1 ・ going strong ・ 12 days ・ Teen",
            id="alive",
        ),
        pytest.param(
            make_life(
                1, Phase.ALIVE, hatched_ago=timedelta(days=1), peak=Stage.OLD_FOGEY
            ),
            "v1 ・ going strong ・ 1 day ・ Old Fogey",
            id="alive-old-fogey",
        ),
        pytest.param(
            make_life(
                1,
                Phase.PASSED,
                hatched_ago=timedelta(days=60),
                lived=timedelta(days=45, hours=2),
                peak=Stage.OLD_FOGEY,
                hatched_by=SECOND_USER,
            ),
            "v1 ・ lived a full life ・ 45 days ・ peak: Old Fogey"
            f" ・ hatched by <@{SECOND_USER}>",
            id="passed",
        ),
        pytest.param(
            make_life(
                1,
                Phase.PASSED,
                hatched_ago=timedelta(days=60),
                lived=timedelta(days=45),
                peak=Stage.OLD_FOGEY,
            ),
            "v1 ・ lived a full life ・ 45 days ・ peak: Old Fogey",
            id="passed-no-hatcher",
        ),
        pytest.param(
            make_life(
                1,
                Phase.DEAD,
                hatched_ago=timedelta(days=40),
                lived=timedelta(days=18, hours=3),
                peak=Stage.ROCKSTAR,
                hatched_by=SECOND_USER,
            ),
            "v1 ・ went out after 18 days ・ peak: Rockstar"
            f" ・ hatched by <@{SECOND_USER}>",
            id="dead",
        ),
        pytest.param(
            make_life(
                1,
                Phase.DEAD,
                hatched_ago=timedelta(days=5),
                lived=timedelta(days=1),
                peak=Stage.BABY,
            ),
            "v1 ・ went out after 1 day ・ peak: Baby",
            id="dead-no-hatcher",
        ),
        pytest.param(make_life(1, Phase.COLD), "v1 ・ never hatched", id="cold"),
    ],
)
def test_version_lines(life: Life, expected: str) -> None:
    assert version_line(life, NOW) == expected


async def test_leaderboard_lists_versions_newest_first(bot: app.WispBot) -> None:
    await bot.lives.insert(
        GUILD_ID,
        make_life(
            1,
            Phase.DEAD,
            hatched_ago=timedelta(days=40),
            lived=timedelta(days=18, hours=3),
            peak=Stage.TEEN,
            hatched_by=SECOND_USER,
        ),
    )
    await bot.lives.insert(GUILD_ID, make_life(2, Phase.COLD))
    await bot.lives.insert(
        GUILD_ID,
        make_life(3, Phase.ALIVE, hatched_ago=timedelta(days=12, hours=1)),
    )

    text = await render_leaderboard(bot, GUILD_ID, NOW)

    assert section(text, "Versions") == [
        " ・v3 ・ going strong ・ 12 days ・ Baby",
        " ・v2 ・ never hatched",
        f" ・v1 ・ went out after 18 days ・ peak: Teen ・ hatched by <@{SECOND_USER}>",
    ]


async def test_leaderboard_versions_leave_out_staff_test_lives(
    bot: app.WispBot,
) -> None:
    test = make_life(1, Phase.DEAD, hatched_ago=timedelta(days=3))
    test.is_test = True
    await bot.lives.insert(GUILD_ID, test)
    await bot.lives.insert(GUILD_ID, make_life(2, Phase.COLD))

    text = await render_leaderboard(bot, GUILD_ID, NOW)

    assert section(text, "Versions") == [" ・v2 ・ never hatched"]


async def test_a_test_life_alone_leaves_no_versions(bot: app.WispBot) -> None:
    test = make_life(1, Phase.ALIVE, hatched_ago=timedelta(hours=1))
    test.is_test = True
    await bot.lives.insert(GUILD_ID, test)

    text = await render_leaderboard(bot, GUILD_ID, NOW)

    assert section(text, "Versions") == [" ・None yet"]


# ---
# Leaderboard
# ---


def section(text: str, name: str, frame: Frame = FRAME) -> list[str]:
    """The lines under one section heading, up to the next heading or the footer."""
    return menu_section(text.splitlines(), frame.heading(name, PLACES[name]), frame)


async def test_leaderboard_is_in_the_favorites_style(bot: app.WispBot) -> None:
    text = await render_leaderboard(bot, GUILD_ID, NOW)

    lines = text.splitlines()
    assert lines[:2] == INTRO
    assert lines[-1] == FRAME.footer
    assert_is_a_menu(text, FRAME, "Leaderboard")


async def test_leaderboard_has_myras_bars_and_icons_once_uploaded(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(bot, "emoji", lambda name: f"<:{name}:1>")
    frame = frame_of(bot.emoji)

    text = await render_leaderboard(bot, GUILD_ID, NOW)

    lines = text.splitlines()
    bar = "<:headerbarright:1><:wisp_waveform:1><:headerbarleft:1>"
    assert lines[0] == f"# {bar} **LEADERBOARD** {bar}"
    assert lines[-1] == frame.footer
    assert [line for line in lines if line.startswith("## ")] == [
        "## <:boing_bass:1> **THIS LIFE**",
        "## <:wisp_play:1> **RHYME DUEL**",
        "## <:wisp_pause:1> **VERSIONS**",
    ]
    assert_is_a_menu(text, frame, "Leaderboard")


async def test_leaderboard_counts_every_wc_earned_this_life(
    bot: app.WispBot,
) -> None:
    old = await bot.lives.insert(GUILD_ID, make_life(1, Phase.DEAD))
    await feed_points(bot, old, SECOND_USER, 50, "old")
    life = await bot.lives.insert(
        GUILD_ID, make_life(2, Phase.ALIVE, hatched_ago=timedelta(days=1))
    )
    await feed_points(bot, life, FIRST_USER, 1, "aaaa")
    await feed_points(bot, life, SECOND_USER, 5, "bbbb")
    await bot.players.add_points(GUILD_ID, FIRST_USER, 6)

    text = await render_leaderboard(bot, GUILD_ID, NOW)

    assert section(text, "This life") == [
        f" ・1. <@{FIRST_USER}> ・ 7 WC",
        f" ・2. <@{SECOND_USER}> ・ 5 WC",
    ]
    assert "All time" not in text


async def test_spending_and_strips_on_the_leaderboard(bot: app.WispBot) -> None:
    await lay(bot)
    await bot.players.add_points(GUILD_ID, FIRST_USER, 10)
    await bot.players.add_points(GUILD_ID, SECOND_USER, 4)
    assert await bot.players.spend(GUILD_ID, FIRST_USER, 9)
    await bot.players.strip_points(GUILD_ID, SECOND_USER, 4)

    text = await render_leaderboard(bot, GUILD_ID, NOW)

    assert section(text, "This life") == [f" ・1. <@{FIRST_USER}> ・ 10 WC"]


async def test_hall_of_fame_ranks_all_time(bot: app.WispBot) -> None:
    old = await bot.lives.insert(GUILD_ID, make_life(1, Phase.DEAD))
    await feed_points(bot, old, FIRST_USER, 200, "old")
    life = await bot.lives.insert(
        GUILD_ID, make_life(2, Phase.ALIVE, hatched_ago=timedelta(days=1))
    )
    await feed_points(bot, life, FIRST_USER, 1, "aaaa")
    await feed_points(bot, life, SECOND_USER, 5, "bbbb")
    await bot.players.add_bond(GUILD_ID, FIRST_USER, 150)

    text = await render_hall_of_fame(bot, GUILD_ID)

    lines = text.splitlines()
    assert lines[0] == FRAME.title("Hall of Fame")
    assert lines[-1] == FRAME.footer
    assert_is_a_menu(text, FRAME, "Hall of Fame")
    assert lines[3:5] == [
        f" ・1. <@{FIRST_USER}> ・ 201 WC ・ Friend",
        f" ・2. <@{SECOND_USER}> ・ 5 WC ・ New face",
    ]


async def test_hall_of_fame_is_tidy_when_empty(bot: app.WispBot) -> None:
    text = await render_hall_of_fame(bot, GUILD_ID)

    assert text.splitlines() == [
        FRAME.title("Hall of Fame"),
        FRAME.note("Every WC earned with every WiSP. It never resets."),
        "## **ALL TIME**",
        " ・Nobody has earned WC yet",
        "### ・https://viibrmusic.com",
    ]


async def test_leaderboard_shows_top_rhyme_scores(bot: app.WispBot) -> None:
    await lay(bot)
    for offset, best in enumerate([4, 12, 7, 9, 2, 15]):
        await bot.players.record_rhyme_score(GUILD_ID, 10 + offset, best)
    await bot.players.record_rhyme_score(GUILD_ID, FIRST_USER, 1)

    text = await render_leaderboard(bot, GUILD_ID, NOW)

    assert section(text, "Rhyme Duel") == [
        " ・1. <@15> ・ 15 points",
        " ・2. <@11> ・ 12 points",
        " ・3. <@13> ・ 9 points",
        " ・4. <@12> ・ 7 points",
        " ・5. <@10> ・ 4 points",
    ]
    assert section(text, "Versions")[0].startswith(" ・v1 ・ going strong")


async def test_leaderboard_is_empty_but_tidy_for_a_new_server(
    bot: app.WispBot,
) -> None:
    text = await render_leaderboard(bot, GUILD_ID, NOW)

    assert text.splitlines() == [
        *INTRO,
        "## **THIS LIFE**",
        " ・Nobody has earned WC yet",
        "## **RHYME DUEL**",
        " ・Nobody has dueled him yet",
        "## **VERSIONS**",
        " ・None yet",
        "### ・https://viibrmusic.com",
    ]


async def test_leaderboard_uses_no_unicode_emoji(bot: app.WispBot) -> None:
    life = await lay(bot)
    await feed_points(bot, life, FIRST_USER, 3, "cccc")

    text = await render_leaderboard(bot, GUILD_ID, NOW)

    assert "・" in text
    assert not re.search("[🀀-🿿☀-♩♫-➿️]", text)


async def test_leaderboard_fits_one_message(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    life = await bot.lives.insert(
        GUILD_ID, make_life(61, Phase.ALIVE, hatched_ago=timedelta(days=3))
    )
    for offset in range(10):
        member = LONG_ID + offset
        await feed_points(bot, life, member, 100 + offset, f"track{offset}")
        await bot.players.add_bond(GUILD_ID, member, 400)
        await bot.players.record_rhyme_score(GUILD_ID, member, 1000 + offset)
    history = [life] + [
        make_life(
            version,
            Phase.DEAD,
            hatched_ago=timedelta(days=90),
            lived=timedelta(days=18),
            peak=Stage.ROCKSTAR,
            hatched_by=LONG_ID,
        )
        for version in range(60, 0, -1)
    ]
    monkeypatch.setattr(bot.lives, "history", AsyncMock(return_value=history))
    monkeypatch.setattr(bot, "emoji", lambda name: f"<a:{name}:{LONG_EMOJI_ID}>")
    frame = frame_of(bot.emoji)

    text = await render_leaderboard(bot, GUILD_ID, NOW)

    assert text_length(text) <= LAYOUT_TEXT_LIMIT
    lines = text.splitlines()
    assert lines[0] == frame.title("Leaderboard")
    assert lines[-1] == frame.footer
    assert_is_a_menu(text, frame, "Leaderboard")
    assert sum(line.startswith(" ・") and ". <@" in line for line in lines) == 15
    version_lines = section(text, "Versions", frame)
    assert 0 < len(version_lines) < len(history)
    assert version_lines[0].startswith(" ・v61 ・ going strong")
    assert version_lines[1].startswith(" ・v60 ・")
    expected = [f" ・v{n} ・" for n in range(61, 61 - len(version_lines), -1)]
    assert [line[: len(prefix)] for line, prefix in zip(version_lines, expected)] == (
        expected
    )
    assert all(line.endswith(f"hatched by <@{LONG_ID}>") for line in version_lines[1:])


# ---
# The card
# ---


async def current_text(bot: app.WispBot) -> str:
    """The Leaderboard card as posted: with no title line, under its banner."""
    return without_title(
        await render_leaderboard(bot, GUILD_ID, discord.utils.utcnow())
    )


async def test_unchanged_text_posts_nothing(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    server.shows(await current_text(bot))

    await refresh_vault(bot, GUILD_ID)

    server.vault.fetch_message.assert_awaited_once_with(VAULT_MESSAGE_ID)
    server.vault.send.assert_not_awaited()
    assert server.deleted == []
    settings = await bot.settings.get(GUILD_ID)
    assert settings.vault_message_id == VAULT_MESSAGE_ID
    assert settings.vault_title_message_id == VAULT_TITLE_ID


def card_text(call: Any) -> str:
    """The text of a card posted as one layout with no header picture."""
    assert call.args == ()
    assert "files" not in call.kwargs
    return layout_text(call.kwargs["view"])


async def test_changed_text_posts_one_new_card_and_deletes_the_old_pair(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    server.shows("an older board")

    await refresh_vault(bot, GUILD_ID)

    (card,) = server.vault.send.await_args_list
    board = card_text(card)
    assert not board.startswith("# ")
    assert " ・v1 ・ going strong" in board
    (text,) = card.kwargs["view"].children
    assert isinstance(text, discord.ui.TextDisplay)
    assert card.kwargs["allowed_mentions"].to_dict() == (
        discord.AllowedMentions.none().to_dict()
    )
    settings = await bot.settings.get(GUILD_ID)
    assert settings.vault_message_id == POSTED_ID
    assert settings.vault_title_message_id is None
    assert sorted(server.deleted) == [VAULT_TITLE_ID, VAULT_MESSAGE_ID]
    server.house.send.assert_not_awaited()


async def test_a_card_from_before_v3_is_replaced_once(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    server.old_card.content = await current_text(bot)

    await refresh_vault(bot, GUILD_ID)

    assert server.vault.send.await_count == 1
    server.shows(await current_text(bot))
    await bot.settings.update(GUILD_ID, vault_message_id=VAULT_MESSAGE_ID)

    await refresh_vault(bot, GUILD_ID)

    assert server.vault.send.await_count == 1


async def test_a_deleted_old_card_is_fine(bot: app.WispBot, server: FakeServer) -> None:
    await configure(bot)
    await lay(bot)
    server.old_card_exists = False
    server.delete_errors[VAULT_TITLE_ID] = discord.NotFound(
        MagicMock(status=404), "Unknown Message"
    )
    server.delete_errors[VAULT_MESSAGE_ID] = discord.NotFound(
        MagicMock(status=404), "Unknown Message"
    )

    await refresh_vault(bot, GUILD_ID)

    assert server.vault.send.await_count == 1
    assert (await bot.settings.get(GUILD_ID)).vault_message_id == POSTED_ID


async def test_a_failed_delete_of_the_old_card_is_reported_in_the_thread(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    server.shows("an older board")
    server.delete_errors[VAULT_MESSAGE_ID] = discord.Forbidden(
        MagicMock(status=403), "Missing Permissions"
    )

    await refresh_vault(bot, GUILD_ID)

    assert (await bot.settings.get(GUILD_ID)).vault_message_id == POSTED_ID
    assert server.deleted == [VAULT_TITLE_ID]
    (report,) = server.vault.send.await_args.args
    assert report.startswith("Error in deleting the old Leaderboard card: Forbidden")


async def test_the_new_card_is_not_pinned_and_the_first_post_left_alone(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    server.shows("an older board")

    await refresh_vault(bot, GUILD_ID)

    (card,) = server.posted
    card.pin.assert_not_awaited()
    server.starter.edit.assert_not_awaited()


async def test_two_refreshes_at_once_leave_one_new_card(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    server.shows("an older board")

    await asyncio.gather(refresh_vault(bot, GUILD_ID), refresh_vault(bot, GUILD_ID))

    assert len(server.posted) == 1
    assert sorted(server.deleted) == [VAULT_TITLE_ID, VAULT_MESSAGE_ID]
    settings = await bot.settings.get(GUILD_ID)
    assert settings.vault_message_id == POSTED_ID
    assert settings.vault_title_message_id is None


async def test_a_card_that_fails_to_post_keeps_the_old_one(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await lay(bot)
    server.shows("an older board")
    server.fail_card = True

    await refresh_vault(bot, GUILD_ID)

    (report,) = server.vault.send.await_args.args
    assert report.startswith("Error in updating the Leaderboard card: Forbidden")
    assert server.deleted == []
    settings = await bot.settings.get(GUILD_ID)
    assert settings.vault_message_id == VAULT_MESSAGE_ID


async def test_a_card_in_the_first_post_is_brought_over(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await bot.settings.update(GUILD_ID, vault_message_id=VAULT_ID)
    await lay(bot)

    await refresh_vault(bot, GUILD_ID)

    server.vault.fetch_message.assert_awaited_once_with(VAULT_ID)
    starter = server.starter.edit.await_args.kwargs
    assert starter["content"] is None
    assert starter["view"] is None
    assert server.deleted == [VAULT_TITLE_ID]
    (card,) = server.vault.send.await_args_list
    assert card_text(card).splitlines()[-1] == FRAME.footer
    assert (await bot.settings.get(GUILD_ID)).vault_message_id == POSTED_ID


async def test_a_first_post_with_no_picture_keeps_its_name(
    bot: app.WispBot, server: FakeServer
) -> None:
    await configure(bot)
    await bot.settings.update(
        GUILD_ID, vault_message_id=VAULT_ID, vault_title_message_id=None
    )
    server.starter.attachments = []
    await lay(bot)

    await refresh_vault(bot, GUILD_ID)

    assert server.starter.edit.await_args.kwargs["content"] == LEADERBOARD_LINE
    assert server.deleted == []


async def test_no_stored_card_posts_one(bot: app.WispBot, server: FakeServer) -> None:
    await configure(bot)
    await bot.settings.update(
        GUILD_ID, vault_message_id=None, vault_title_message_id=None
    )
    await lay(bot)

    await refresh_vault(bot, GUILD_ID)

    assert server.vault.send.await_count == 1
    assert server.deleted == []
    assert (await bot.settings.get(GUILD_ID)).vault_message_id == POSTED_ID


async def test_the_private_board_points_at_its_own_buttons(
    bot: app.WispBot,
) -> None:
    await lay(bot)

    text = await render_leaderboard(bot, GUILD_ID, NOW, private=True)

    assert " Shop or open your Snack Pack with the buttons below." in text
    assert "Status post" not in text


async def test_the_intro_says_where_to_shop(bot: app.WispBot) -> None:
    await lay(bot)

    text = await current_text(bot)

    assert " Shop the Vault with the button" in text
    assert "Snack Pack" not in text


def test_board_command_hangs_off_the_wisp_group() -> None:
    assert groups.wisp.get_command("board") is vault.wisp_board
    assert isinstance(vault.wisp_board, app_commands.Command)


def test_vault_loads_right_after_the_snacks() -> None:
    assert app.EXTENSIONS.index("cogs.vault") == (
        app.EXTENSIONS.index("cogs.snacks") + 1
    )
