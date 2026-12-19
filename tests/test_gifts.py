"""Tests for gifts: the catalog, the roll, the Vault select and the lunchbox.

Discord objects are fakes; the repositories are the real ones.
"""

import random
from collections.abc import AsyncIterator, Iterable, Iterator
from datetime import timedelta
from pathlib import Path
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

import app
from cogs import assets as art
from cogs import gifts, snacks
from cogs.assets import asset_image
from cogs.gifts import Gifts
from cogs.wisp_lunchbox import lunchbox_text
from db.activity import ActivityRepo, InteractionKind
from db.badges import BadgeRepo
from db.beta import BetaRepo
from db.database import Database
from db.drawings import DrawingRepo
from db.gifts import GiftAttempt, GiftRepo
from db.lives import LifeRepo
from db.lunchbox import WispLunchboxRepo
from db.magazines import MagazineRepo
from db.players import PlayerRepo
from db.settings import SettingsRepo
from db.story import LifeStoryRepo
from tests.layout import (
    STYLE_EMOJIS,
    assert_is_a_menu,
    layout_selects,
    layout_text,
)
from tests.layout import section as menu_section
from tests.layout import turn_page, vault_opened
from wisp import rules
from wisp.gifts import (
    GiftState,
    Outcome,
    decide,
    due_episode,
    like_chance,
    named,
    tv_line,
    tv_memory,
    watched_episodes,
    with_article,
)
from wisp.life import Life, Mood, Phase, new_egg
from wisp.lines import Moment
from wisp.rules import GIFT_BY_KEY, GIFT_COLLECTIONS, Stage
from wisp.text import (
    LAYOUT_TEXT_LIMIT,
    UNICODE_FRAME,
    Frame,
    frame_of,
    text_length,
)
from wisp.voice import DrawReason

GUILD_ID = 100
FORUM_ID = 10
HOUSE_ID = 20
USER_ID = 1
OTHER_USER_ID = 2
NEWCOMER_ID = 3
QUALIFYING_ROLE = 7
HELPER_ROLE = 8
POSTED_ID = 9
WISP_ID = 11
NO_PING = discord.AllowedMentions.none().to_dict()
PING_GIVER = {"parse": [], "users": [USER_ID]}
PING_GIVER_AND_HELPERS = {"parse": [], "users": [USER_ID], "roles": [HELPER_ROLE]}
ASSETS = Path(__file__).resolve().parent.parent / "ASSETS"
KEEP = 0.0
PASS = 0.99
BOOK = GIFT_BY_KEY["book_red"]
GIVE = "Give WiSP a gift"
LONG_EMOJI = "<a:" + "e" * 23 + ":" + "1" * 19 + ">"
# Without the style's emojis uploaded, every menu is plain text.
FRAME = UNICODE_FRAME
DOLLS_HEADING = f"{FRAME.heading('Alien Dolls', 0)} ・ 15 WC each"
TV_HEADING = f"{FRAME.heading('TV Shows', 1)} ・ 15 WC"
GAMBLE = FRAME.note("ᵗʰᵉˢᵉ ᵃʳᵉ ᵃ ᵍᵃᵐᵇˡᵉ... ʰᵉ ᵐⁱᵍʰᵗ ⁿᵒᵗ ʷᵃⁿᵗ ⁱᵗ ᵗʰᵃᵗ ᵈᵃʸ")

# ---
# Fakes
# ---


class FixedRandom(random.Random):
    """A random source whose every roll is the same number."""

    def __init__(self, roll: float) -> None:
        super().__init__()
        self.roll = roll
        self.rolls = 0

    def random(self) -> float:
        self.rolls += 1
        return self.roll


async def _listed(messages: Iterable[MagicMock]) -> AsyncIterator[MagicMock]:
    for message in messages:
        yield message


def house_message(house: MagicMock, message_id: int, content: str = "") -> MagicMock:
    """A message of Wisp's in the House, which can be pinned and unpinned."""
    message = MagicMock(spec=discord.Message)
    message.id = message_id
    message.content = content
    message.channel = house
    message.author.id = WISP_ID
    message.pin = AsyncMock()
    message.unpin = AsyncMock()
    return message


class FakeServer:
    """A guild with Wisp's House.

    `pinned` are the House's pinned messages; `posted` is what every House
    post returns.
    """

    def __init__(self) -> None:
        self.house = MagicMock(spec=discord.TextChannel)
        self.posted = house_message(self.house, POSTED_ID)
        self.house.send = AsyncMock(return_value=self.posted)
        self.pinned: list[MagicMock] = []
        self.house.pins.side_effect = lambda **_: _listed(self.pinned)
        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = GUILD_ID
        self.guild.get_channel_or_thread.side_effect = {HOUSE_ID: self.house}.get


@pytest.fixture
def server() -> FakeServer:
    return FakeServer()


@pytest.fixture
def cog(bot: app.WispBot) -> Gifts:
    gifts_cog = Gifts(bot)
    gifts_cog.rng = FixedRandom(KEEP)
    return gifts_cog


@pytest.fixture
def bot(
    db: Database, server: FakeServer, monkeypatch: pytest.MonkeyPatch
) -> Iterator[app.WispBot]:
    wisp_bot = app.WispBot()
    wisp_bot.settings = SettingsRepo(db)
    wisp_bot.beta = BetaRepo(db)
    wisp_bot.lives = LifeRepo(db)
    wisp_bot.story = LifeStoryRepo(db)
    wisp_bot.players = PlayerRepo(db)
    wisp_bot.activity_log = ActivityRepo(db)
    wisp_bot.gifts = GiftRepo(db)
    wisp_bot.drawings = DrawingRepo(db)
    wisp_bot.badges = BadgeRepo(db)
    wisp_bot.magazines = MagazineRepo(db)
    wisp_bot.wisp_lunchbox = WispLunchboxRepo(db)
    monkeypatch.setattr(wisp_bot, "get_guild", lambda _id: server.guild)
    yield wisp_bot


@pytest.fixture(autouse=True)
def drawing(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    made = AsyncMock()
    monkeypatch.setattr(snacks, "draw_for", made)
    return made


@pytest.fixture(autouse=True)
async def configured(
    bot: app.WispBot, cog: Gifts, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        bot, "get_cog", lambda name: cog if name == Gifts.__cog_name__ else None
    )
    monkeypatch.setattr(snacks, "maybe_meet", AsyncMock())
    await bot.settings.update(
        GUILD_ID, house_channel_id=HOUSE_ID, studio_forum_id=FORUM_ID
    )
    await bot.settings.add_role(GUILD_ID, QUALIFYING_ROLE)
    for user_id in (USER_ID, OTHER_USER_ID):
        await bot.players.activate(GUILD_ID, user_id, discord.utils.utcnow())
        await bot.players.add_points(GUILD_ID, user_id, 100)


def make_interaction(
    bot: app.WispBot,
    user_id: int = USER_ID,
    roles: tuple[int, ...] = (QUALIFYING_ROLE,),
) -> MagicMock:
    interaction = MagicMock(spec=discord.Interaction)
    interaction.client = bot
    interaction.guild = MagicMock(spec=discord.Guild)
    interaction.guild_id = GUILD_ID
    interaction.channel = MagicMock(spec=discord.Thread)
    interaction.user = MagicMock(spec=discord.Member)
    interaction.user.id = user_id
    interaction.user.display_name = f"Member{user_id}"
    interaction.user.roles = [
        MagicMock(spec=discord.Role, id=role_id) for role_id in roles
    ]
    interaction.response = MagicMock()
    interaction.response.is_done.return_value = False

    async def answer(*_args: Any, **_kwargs: Any) -> None:
        interaction.response.is_done.return_value = True

    interaction.response.defer = AsyncMock(side_effect=answer)
    interaction.response.send_message = AsyncMock(side_effect=answer)
    interaction.edit_original_response = AsyncMock()
    interaction.followup = MagicMock()
    interaction.followup.send = AsyncMock()
    return interaction


def give_emojis(bot: app.WispBot, *names: str) -> None:
    bot.emojis_by_name = {
        name: cast(discord.Emoji, discord.PartialEmoji(name=name, id=index))
        for index, name in enumerate(names, start=1)
    }


def emoji_text(name: str, index: int) -> str:
    return f"<:{name}:{index}>"


async def lay(
    bot: app.WispBot,
    phase: Phase = Phase.ALIVE,
    health: float = 50.0,
    version: int = 1,
    stage: Stage = Stage.BABY,
) -> Life:
    life = new_egg(version, discord.utils.utcnow() - timedelta(days=2))
    life.phase = phase
    life.health = health
    if phase is Phase.ALIVE:
        life.stage = life.peak_stage = stage
        life.hatched_at = life.stage_started_at = discord.utils.utcnow()
    return await bot.lives.insert(GUILD_ID, life)


def gave(gift: str, earlier_gifts: int = 0) -> str:
    """The receipt line for a gift given after `earlier_gifts` others today."""
    now = rules.WELLBEING_START + (earlier_gifts + 1) * rules.WELLBEING_PER_GIFT
    return (
        f"♪ You gave WiSP {gift}. "
        f"Wellbeing +{rules.WELLBEING_PER_GIFT} (now {now:.0f})."
    )


def posted(user_id: int, gift: str, bond: int = 0, earlier_gifts: int = 0) -> str:
    """The head of a gift's post in the House."""
    now = rules.WELLBEING_START + (earlier_gifts + 1) * rules.WELLBEING_PER_GIFT
    kept = f" ・ bond +{bond}" if bond else ""
    return (
        f"♪ <@{user_id}> gave WiSP {gift} ・ "
        f"Wellbeing +{rules.WELLBEING_PER_GIFT} (now {now:.0f}){kept}"
    )


async def current_life(bot: app.WispBot) -> Life:
    life = await bot.lives.current(GUILD_ID)
    assert life is not None
    return life


async def open_vault(
    bot: app.WispBot, user_id: int = USER_ID
) -> tuple[str, list[discord.ui.Select[Any]]]:
    """The Vault's This Stage page, opened from its front page."""
    interaction = make_interaction(bot, user_id)
    command: Any = snacks.wisp_vault
    await command.callback(interaction)
    front = vault_opened(interaction.followup.send)
    page = await turn_page(front, "This Stage", make_interaction(bot, user_id))
    return layout_text(page), layout_selects(page)


def gift_select(selects: list[discord.ui.Select[Any]]) -> discord.ui.Select[Any]:
    (select,) = [select for select in selects if select.placeholder == GIVE]
    return select


def shown(interaction: MagicMock) -> tuple[str, list[discord.ui.Select[Any]]]:
    """The Vault as an interaction last showed it: its text and its selects."""
    call = interaction.edit_original_response.await_args
    assert call.kwargs["allowed_mentions"].to_dict() == NO_PING
    assert "content" not in call.kwargs
    view = call.kwargs["view"]
    return layout_text(view), layout_selects(view)


async def open_select(
    bot: app.WispBot, user_id: int = USER_ID
) -> discord.ui.Select[Any]:
    """The gift select of the Vault, opened now."""
    _, selects = await open_vault(bot, user_id)
    return gift_select(selects)


async def offered(bot: app.WispBot, user_id: int = USER_ID) -> list[str]:
    """Every gift the Vault offers now."""
    _, selects = await open_vault(bot, user_id)
    return [option.value for select in selects for option in select.options]


async def give(
    bot: app.WispBot,
    key: str,
    user_id: int = USER_ID,
    roles: tuple[int, ...] = (QUALIFYING_ROLE,),
    select: discord.ui.Select[Any] | None = None,
) -> MagicMock:
    """Give a gift through the Vault's select, opened now unless one is given."""
    if select is None:
        select = await open_select(bot, user_id)
    select._values = [key]
    interaction = make_interaction(bot, user_id, roles)
    await select.callback(interaction)
    return interaction


def edited(interaction: MagicMock) -> str:
    text, _ = shown(interaction)
    return text


@pytest.fixture
def no_bounce(monkeypatch: pytest.MonkeyPatch) -> None:
    """Leave out Baby's happy gif, for tests that count the House's posts."""
    monkeypatch.setattr(gifts, "gift_kept_gif", lambda _stage: None)


def house_post(
    server: FakeServer, pinged: dict[str, Any] = PING_GIVER
) -> tuple[str, dict[str, Any]]:
    """The one House post about a gift, checked to ping only `pinged`."""
    server.house.send.assert_awaited_once()
    call = server.house.send.await_args
    assert call.kwargs["allowed_mentions"].to_dict() == pinged
    return cast(str, call.args[0]), call.kwargs


def say(bot: app.WispBot) -> MagicMock:
    bot.lines = MagicMock()
    bot.lines.pick.side_effect = lambda moment, *_args, **_fields: f"[{moment}]"
    return cast(MagicMock, bot.lines.pick)


async def balance(bot: app.WispBot, user_id: int = USER_ID) -> int:
    return (await bot.players.get(GUILD_ID, user_id)).balance


async def bond(bot: app.WispBot, user_id: int = USER_ID) -> int:
    return (await bot.players.get(GUILD_ID, user_id)).bond


async def kept_keys(bot: app.WispBot) -> list[str]:
    life = await current_life(bot)
    assert life.id is not None
    return [attempt.gift for attempt in await bot.gifts.kept(GUILD_ID, life.id)]


def collection(key: str) -> rules.GiftCollection:
    return next(group for group in GIFT_COLLECTIONS if group.key == key)


# ---
# The catalog
# ---


def test_each_stage_has_its_collection_and_tv_shows_are_always_sold() -> None:
    assert [
        (group.name, group.stage, [gift.key for gift in group.gifts])
        for group in GIFT_COLLECTIONS
    ] == [
        (
            "Alien Dolls",
            Stage.BABY,
            ["alien_blue", "alien_green", "alien_purple", "alien_yellow"],
        ),
        (
            "Tamagotchis",
            Stage.CHILD,
            ["tama_hawaikotchi", "tama_mimitchi", "tama_nano", "tama_welcotchi"],
        ),
        (
            "Games",
            Stage.TEEN,
            [
                "tetris_handheld",
                "tech_arcade",
                "teen_dontwakethedragon",
                "tech_margydont",
            ],
        ),
        ("Books", Stage.ADULT, ["book_blue", "book_green", "book_orange", "book_red"]),
        ("Pastimes", Stage.OLD_FOGEY, ["old_bingo", "old_crossword", "old_newspaper"]),
        ("TV Shows", None, ["tech_tv"]),
    ]
    assert len(GIFT_BY_KEY) == 20


@pytest.mark.parametrize(
    ("key", "title"),
    [
        ("alien_blue", "Blue Alien Doll"),
        ("book_red", "Red Book"),
        ("tama_hawaikotchi", "Hawaikotchi"),
        ("tama_mimitchi", "Mimitchi"),
        ("tama_nano", "Tamagotchi Nano"),
        ("tama_welcotchi", "Welcotchi"),
        ("tetris_handheld", "Tetris Handheld"),
        ("tech_arcade", "Arcade"),
        ("teen_dontwakethedragon", "Don't Wake the Dragon Game"),
        ("tech_margydont", "Margy Don't Game"),
        ("old_bingo", "Bingo Card"),
        ("old_crossword", "Crossword"),
        ("old_newspaper", "ViiBR Times"),
        ("tech_tv", "TV Shows"),
    ],
)
def test_a_gift_reads_with_its_collection(key: str, title: str) -> None:
    assert GIFT_BY_KEY[key].title == title


@pytest.mark.parametrize("stage", [stage for stage in Stage if stage is not Stage.EGG])
def test_every_gift_has_its_emoji_name_and_art(stage: Stage) -> None:
    for group in GIFT_COLLECTIONS:
        for gift in group.gifts:
            look = f"{gift.key}_{stage.value}" if gift.grows else gift.key
            assert gift.collection == group.key
            assert gift.look(stage) == look
            assert gift.emoji_name(stage) == f"gift_{look}"
            assert len(gift.emoji_name(stage)) <= 32, look
            assert rules.GIFT_BY_LOOK[look] is gift
            assert asset_image(ASSETS / "gifts", look) is not None, look


def test_only_the_tv_grows_and_each_stage_has_one_show_episode() -> None:
    assert [gift.key for gift in GIFT_BY_KEY.values() if gift.grows] == ["tech_tv"]
    shown = [stage for show in rules.TV_SHOWS for stage in show.stages]
    assert sorted(shown) == sorted(set(Stage) - {Stage.EGG})
    assert len(shown) == len(set(shown))
    assert GIFT_BY_KEY["tech_tv"].look(Stage.OLD_FOGEY) == "tech_tv_old_fogey"
    for show in rules.TV_SHOWS:
        assert len(show.episodes) == len(show.stages)
        assert len(show.plots) == len(show.episodes)


LLAMA, ZEPHYRINE = rules.TV_SHOWS


def test_he_has_watched_the_episodes_his_tv_shows_bought() -> None:
    watched = watched_episodes((Stage.BABY, Stage.TEEN, Stage.ADULT))
    assert [(episode.show, episode.number) for episode in watched] == [
        (LLAMA, 1),
        (LLAMA, 2),
        (ZEPHYRINE, 1),
    ]
    assert watched[1].link == LLAMA.episodes[1]
    assert watched[1].plot == LLAMA.plots[1]
    assert watched_episodes(()) == []


def test_he_knows_only_what_happens_in_the_episodes_he_watched() -> None:
    assert tv_memory([]) == ""
    memory = tv_memory(watched_episodes((Stage.BABY,)))
    assert memory.startswith("Episodes of your shows you have watched")
    assert f"- Llama Brain, episode 1: {LLAMA.plots[0]}" in memory
    assert LLAMA.plots[1] not in memory
    assert "Zephyrine" not in memory


@pytest.mark.parametrize(
    ("stage", "bought_at", "show", "number"),
    [
        (Stage.BABY, (), LLAMA, 1),
        (Stage.CHILD, (Stage.BABY,), LLAMA, 2),
        (Stage.TEEN, (Stage.BABY, Stage.CHILD), LLAMA, 3),
        (Stage.CHILD, (), LLAMA, 1),
        (Stage.TEEN, (Stage.BABY,), LLAMA, 2),
        (Stage.ADULT, (Stage.BABY, Stage.CHILD, Stage.TEEN), ZEPHYRINE, 1),
        (Stage.ADULT, (), ZEPHYRINE, 1),
        (Stage.ROCKSTAR, (Stage.ADULT,), ZEPHYRINE, 2),
        (Stage.OLD_FOGEY, (Stage.ADULT, Stage.ROCKSTAR), ZEPHYRINE, 3),
        (Stage.OLD_FOGEY, (Stage.ADULT,), ZEPHYRINE, 2),
        (Stage.OLD_FOGEY, (Stage.TEEN,), ZEPHYRINE, 1),
    ],
)
def test_tv_shows_buy_the_next_episode_of_his_stages_show(
    stage: Stage, bought_at: tuple[Stage, ...], show: rules.TvShow, number: int
) -> None:
    episode = due_episode(stage, bought_at)

    assert episode is not None
    assert (episode.show, episode.number) == (show, number)
    assert episode.link == show.episodes[number - 1]


@pytest.mark.parametrize(
    ("stage", "bought_at"),
    [
        (Stage.EGG, ()),
        (Stage.CHILD, (Stage.CHILD,)),
        (Stage.OLD_FOGEY, (Stage.ADULT, Stage.OLD_FOGEY)),
    ],
)
def test_no_episode_is_due_as_an_egg_or_twice_in_a_stage(
    stage: Stage, bought_at: tuple[Stage, ...]
) -> None:
    assert due_episode(stage, bought_at) is None


def test_no_episode_is_due_after_the_shows_last_one() -> None:
    assert due_episode(Stage.TEEN, (Stage.BABY, Stage.BABY, Stage.CHILD)) is None


def tv_state(stage: Stage, bought_at: tuple[Stage, ...]) -> GiftState:
    kept = frozenset({"tech_tv"}) if bought_at else frozenset()
    return GiftState(kept, 0, 0, stage, bought_at)


def test_tv_shows_stay_in_the_vault_while_an_episode_is_due() -> None:
    tv = GIFT_BY_KEY["tech_tv"]

    assert tv_state(Stage.BABY, ()).in_stock(tv)
    assert not tv_state(Stage.BABY, (Stage.BABY,)).in_stock(tv)
    assert tv_state(Stage.CHILD, (Stage.BABY,)).in_stock(tv)


@pytest.mark.parametrize("bought_at", [(), (Stage.BABY,)])
def test_tv_shows_never_finish_a_collection(bought_at: tuple[Stage, ...]) -> None:
    assert not tv_state(Stage.CHILD, bought_at).completes(GIFT_BY_KEY["tech_tv"])


def test_the_tv_line_names_the_show_and_episode_over_its_link() -> None:
    episode = due_episode(Stage.CHILD, (Stage.BABY,))
    assert episode is not None

    assert tv_line(episode) == (
        "♪ Now on WiSP's TV: Llama Brain, episode 2\n"
        "https://www.youtube.com/watch?v=rpJkTXWM-dI"
    )


def test_the_catalog_fits_discord_and_the_database() -> None:
    for group in GIFT_COLLECTIONS:
        assert len(group.gifts) <= 25, group.key
        assert len(group.name) <= 100, group.key
        for gift in group.gifts:
            assert len(gift.key) <= 30, gift.key
            assert len(gift.name) <= 100, gift.key
            assert len(gift.title) <= 100, gift.key


def test_gift_numbers_are_the_starting_values() -> None:
    assert rules.GIFT_COST == 15
    assert rules.GIFT_LIKE_CHANCE == pytest.approx(1 / 2)
    assert rules.GIFT_LIKE_RISE == pytest.approx(1 / 4)
    assert rules.GIFTS_KEPT_PER_DAY == 2
    assert rules.BOND_PER_KEPT_GIFT == 5
    assert rules.COLLECTION_BOND_BONUS == 25


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Orange Book", "an Orange Book"),
        ("Blue Alien Doll", "a Blue Alien Doll"),
        ("Amethyst", "an Amethyst"),
        ("Ruby", "a Ruby"),
        ("Hawaikotchi", "a Hawaikotchi"),
        ("I Block", "an I Block"),
        ("L Block", "an L Block"),
        ("S Block", "an S Block"),
        ("T Block", "a T Block"),
        ("Z Block", "a Z Block"),
        ("Tech Toy", "a Tech Toy"),
        ("Arcade", "an Arcade"),
        ("TV", "a TV"),
    ],
)
def test_a_gift_gets_the_right_article(title: str, expected: str) -> None:
    assert with_article(title) == expected


@pytest.mark.parametrize(
    ("key", "expected"),
    [("book_red", "a Red Book"), ("tech_arcade", "an Arcade"), ("tech_tv", "TV Shows")],
)
def test_a_plural_gift_is_named_with_no_article(key: str, expected: str) -> None:
    assert named(GIFT_BY_KEY[key]) == expected
    assert GIFT_BY_KEY[key].plural is (key == "tech_tv")


# ---
# The roll and the stock
# ---


def test_the_roll_keeps_under_the_like_chance() -> None:
    state = GiftState(frozenset(), 0, 0, Stage.ADULT)

    assert (
        decide(state, BOOK, FixedRandom(rules.GIFT_LIKE_CHANCE - 0.01)) is Outcome.KEPT
    )
    assert decide(state, BOOK, FixedRandom(rules.GIFT_LIKE_CHANCE)) is Outcome.PASSED


@pytest.mark.parametrize(("passed_today", "chance"), [(0, 1 / 2), (1, 3 / 4), (2, 1.0)])
def test_each_gift_he_passes_on_makes_him_more_open(
    passed_today: int, chance: float
) -> None:
    state = GiftState(frozenset(), passed_today, 0, Stage.ADULT)

    assert like_chance(state) == pytest.approx(chance)
    assert decide(state, BOOK, FixedRandom(chance - 0.01)) is Outcome.KEPT


def test_after_two_passed_gifts_the_next_is_always_kept() -> None:
    state = GiftState(frozenset(), 2, 0, Stage.ADULT)

    assert decide(state, BOOK, FixedRandom(PASS)) is Outcome.KEPT
    assert like_chance(GiftState(frozenset(), 3, 0, Stage.ADULT)) == 1.0


def test_after_one_kept_gift_he_still_rolls_for_another() -> None:
    rng = FixedRandom(KEEP)

    assert decide(GiftState(frozenset(), 0, 1, Stage.ADULT), BOOK, rng) is Outcome.KEPT
    assert rng.rolls == 1


def test_after_his_kept_gifts_for_the_day_he_is_full_without_rolling() -> None:
    rng = FixedRandom(KEEP)
    full = GiftState(frozenset(), 0, rules.GIFTS_KEPT_PER_DAY, Stage.ADULT)

    assert decide(full, BOOK, rng) is Outcome.FULL
    assert rng.rolls == 0


def test_the_wanted_gift_is_kept_without_a_roll_even_when_full() -> None:
    rng = FixedRandom(PASS)
    full = GiftState(frozenset(), 0, rules.GIFTS_KEPT_PER_DAY, Stage.BABY)

    assert decide(full, GIFT_BY_KEY[rules.WANTED_GIFT], rng) is Outcome.KEPT
    assert rng.rolls == 0


@pytest.mark.parametrize(
    ("stage", "key"),
    [
        (Stage.BABY, "aliens"),
        (Stage.CHILD, "tamagotchis"),
        (Stage.TEEN, "games"),
        (Stage.ADULT, "books"),
        (Stage.ROCKSTAR, None),
        (Stage.OLD_FOGEY, "pastimes"),
    ],
)
def test_the_vault_sells_the_gifts_of_his_stage_and_tv_shows(
    stage: Stage, key: str | None
) -> None:
    state = GiftState(frozenset(), 0, 0, stage)
    own = None if key is None else collection(key)

    assert state.collection is own
    assert state.on_sale() == [
        *(() if own is None else own.gifts),
        GIFT_BY_KEY["tech_tv"],
    ]


def test_the_state_knows_stock_and_completion() -> None:
    aliens = collection("aliens")
    kept = frozenset(gift.key for gift in aliens.gifts[:3])
    state = GiftState(kept, 0, 0, Stage.BABY)

    assert not state.in_stock(aliens.gifts[0])
    assert state.in_stock(aliens.gifts[3])
    assert state.completes(aliens.gifts[3])
    assert not state.completes(aliens.gifts[0])
    assert not state.in_stock(collection("books").gifts[0])


# ---
# Storage
# ---


async def test_attempts_are_kept_per_life_and_per_day(db: Database) -> None:
    repo = GiftRepo(db)
    now = discord.utils.utcnow()
    yesterday = now - timedelta(days=1)
    await repo.record(GUILD_ID, 1, USER_ID, "alien_blue", True, yesterday)
    await repo.record(GUILD_ID, 1, OTHER_USER_ID, "book_red", False, now)
    await repo.record(GUILD_ID, 1, USER_ID, "book_blue", True, now)
    await repo.record(GUILD_ID, 2, USER_ID, "tama_nano", True, now)

    kept = await repo.kept(GUILD_ID, 1)
    today = await repo.today(GUILD_ID, 1, now)

    assert [(attempt.gift, attempt.user_id) for attempt in kept] == [
        ("alien_blue", USER_ID),
        ("book_blue", USER_ID),
    ]
    assert [(attempt.gift, attempt.kept) for attempt in today] == [
        ("book_red", False),
        ("book_blue", True),
    ]
    assert isinstance(kept[0], GiftAttempt)


# ---
# Giving a gift
# ---


async def test_a_kept_gift_leaves_the_vault_and_gives_bond_and_growth(
    bot: app.WispBot,
    server: FakeServer,
    db: Database,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(art, "ASSETS_DIR", tmp_path)
    await lay(bot)
    pick = say(bot)

    interaction = await give(bot, "alien_blue")

    assert await balance(bot) == 100 - rules.GIFT_COST
    assert await bond(bot) == rules.BOND_PER_KEPT_GIFT
    assert (await current_life(bot)).growth == rules.GROWTH_PER_BOND_MOMENT
    assert await kept_keys(bot) == ["alien_blue"]
    rows = await db.fetchall(
        f"SELECT kind, bond, meal_points FROM {db.t('interactions')}"
    )
    assert rows == [
        {"kind": "gift", "bond": rules.BOND_PER_KEPT_GIFT, "meal_points": 0}
    ]
    text, kwargs = house_post(server)
    bond_gained = rules.BOND_PER_KEPT_GIFT
    head = posted(USER_ID, "a Blue Alien Doll", bond_gained)
    assert text == f"{head}\n[gift_kept]"
    assert "file" not in kwargs
    pick.assert_called_once_with(
        Moment.GIFT_KEPT, Mood.HAPPY, name="Member1", gift="Blue Alien Doll"
    )
    reply = edited(interaction)
    assert reply.startswith(
        f"{gave('a Blue Alien Doll')}\n♪ WiSP kept your Blue Alien Doll"
    )
    assert FRAME.note(f"wisp coins: {100 - rules.GIFT_COST}") in reply.splitlines()
    assert "alien_blue" not in await offered(bot)


async def test_a_kept_gift_brings_its_art_when_it_exists(
    bot: app.WispBot,
    server: FakeServer,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "gifts").mkdir()
    (tmp_path / "gifts" / "book_orange.png").write_bytes(b"PNG")
    monkeypatch.setattr(art, "ASSETS_DIR", tmp_path)
    await lay(bot, stage=Stage.ADULT)
    say(bot)

    await give(bot, "book_orange")

    text, kwargs = house_post(server)
    head = posted(USER_ID, "an Orange Book", rules.BOND_PER_KEPT_GIFT)
    assert text.startswith(f"{head}\n")
    attached = kwargs["file"]
    assert isinstance(attached, discord.File)
    assert attached.filename == "book_orange.png"


async def test_baby_bounces_in_a_post_of_his_own_after_a_gift_he_kept(
    bot: app.WispBot, server: FakeServer
) -> None:
    await lay(bot, stage=Stage.BABY)
    say(bot)

    await give(bot, rules.WANTED_GIFT)

    about, bounce = server.house.send.await_args_list
    assert about.args[0].startswith(f"♪ <@{USER_ID}> gave WiSP TV Shows")
    assert bounce.args == ("",)
    assert bounce.kwargs["file"].filename == "babybounce2.gif"
    assert bounce.kwargs["allowed_mentions"].to_dict() == {"parse": []}


async def test_a_stage_with_no_happy_gift_gif_posts_once(
    bot: app.WispBot, server: FakeServer
) -> None:
    await lay(bot, stage=Stage.ADULT)
    say(bot)

    await give(bot, "book_orange")

    server.house.send.assert_awaited_once()


async def test_a_passed_gift_stays_in_stock_and_still_costs(
    bot: app.WispBot, server: FakeServer, cog: Gifts
) -> None:
    await lay(bot, stage=Stage.CHILD)
    cog.rng = FixedRandom(PASS)
    say(bot)

    interaction = await give(bot, "tama_mimitchi")

    assert await balance(bot) == 100 - rules.GIFT_COST
    assert await bond(bot) == 0
    assert (await current_life(bot)).growth == 0
    assert await kept_keys(bot) == []
    assert "tama_mimitchi" in await offered(bot)
    text, kwargs = house_post(server)
    head = posted(USER_ID, "a Mimitchi")
    assert text == f"{head}\n[gift_passed]\n♪ It's back in the ViiBR Vault."
    assert "file" not in kwargs
    assert edited(interaction).startswith(
        f"{gave('a Mimitchi')}\n"
        "♪ WiSP passed on your Mimitchi. It's back in the Vault."
    )
    now = discord.utils.utcnow()
    assert await bot.activity_log.people_since(GUILD_ID, now - timedelta(hours=1))


@pytest.mark.parametrize(
    ("roll", "moment"), [(KEEP, Moment.GIFT_ASLEEP), (PASS, Moment.GIFT_PASSED)]
)
async def test_a_gift_kept_while_he_naps_gets_a_sleepy_line(
    bot: app.WispBot, server: FakeServer, cog: Gifts, roll: float, moment: Moment
) -> None:
    """A passed-on gift keeps its own line, which says it went back."""
    life = await lay(bot)
    life.nap_left = 1800.0
    await bot.lives.save(GUILD_ID, life)
    cog.rng = FixedRandom(roll)
    pick = say(bot)

    await give(bot, "alien_blue")

    text, _kwargs = house_post(server)
    head, said = text.split("\n")[:2]
    assert head.startswith(f"♪ <@{USER_ID}> gave WiSP a Blue Alien Doll ・ Wellbeing")
    assert said == f"[{moment}]"
    pick.assert_called_once_with(
        moment, Mood.HAPPY, name="Member1", gift="Blue Alien Doll"
    )


@pytest.mark.parametrize("roll", [KEEP, PASS])
async def test_every_gift_bought_adds_eight_wellbeing_and_ends_its_stretch(
    bot: app.WispBot, cog: Gifts, roll: float
) -> None:
    life = await lay(bot)
    life.wellbeing_stretch = 5400.0
    await bot.lives.save(GUILD_ID, life)
    cog.rng = FixedRandom(roll)
    say(bot)

    await give(bot, "alien_blue")
    after = await current_life(bot)
    assert after.wellbeing == rules.WELLBEING_START + rules.WELLBEING_PER_GIFT == 58.0
    assert after.wellbeing_stretch == 0.0

    cog.rng = FixedRandom(KEEP)
    await give(bot, "alien_green", OTHER_USER_ID)
    await give(bot, "alien_purple", OTHER_USER_ID)

    expected_kept = (
        ["alien_blue", "alien_green"]
        if roll == KEEP
        else ["alien_green", "alien_purple"]
    )
    assert await kept_keys(bot) == expected_kept
    expected = rules.WELLBEING_START + 3 * rules.WELLBEING_PER_GIFT
    assert (await current_life(bot)).wellbeing == expected


@pytest.mark.parametrize("roll", [KEEP, PASS])
async def test_every_gift_given_counts_as_beta_testing(
    bot: app.WispBot, cog: Gifts, roll: float
) -> None:
    await lay(bot)
    cog.rng = FixedRandom(roll)
    say(bot)

    await give(bot, "alien_blue")

    assert USER_ID in await bot.beta.last_active(GUILD_ID)


async def test_a_refused_gift_adds_no_care(bot: app.WispBot) -> None:
    await lay(bot)
    await bot.players.spend(GUILD_ID, USER_ID, 100 - rules.GIFT_COST + 1)
    say(bot)

    await give(bot, "alien_blue")

    assert (await current_life(bot)).wellbeing == rules.WELLBEING_START
    assert await bot.beta.last_active(GUILD_ID) == {}


@pytest.mark.usefixtures("no_bounce")
async def test_his_gifts_can_be_given_many_times_a_day(
    bot: app.WispBot, server: FakeServer, cog: Gifts
) -> None:
    await lay(bot)
    say(bot)
    cog.rng = FixedRandom(PASS)

    for key in ("alien_blue", "alien_blue", "alien_green"):
        await give(bot, key)

    assert await balance(bot) == 100 - 3 * rules.GIFT_COST
    assert await kept_keys(bot) == ["alien_green"]
    assert server.house.send.await_count == 3


async def test_a_gift_from_another_stage_is_refused_and_costs_nothing(
    bot: app.WispBot, server: FakeServer
) -> None:
    """As when he grows while a member has the Vault open."""
    life = await lay(bot)
    select = await open_select(bot)
    life.stage = Stage.CHILD
    await bot.lives.save(GUILD_ID, life)

    interaction = await give(bot, "alien_blue", select=select)

    text, selects = shown(interaction)
    assert text.startswith("♪ Alien Dolls are for when WiSP is a Baby.\n")
    assert "tama_nano" in [option.value for option in gift_select(selects).options]
    assert await balance(bot) == 100
    server.house.send.assert_not_awaited()


@pytest.mark.usefixtures("no_bounce")
async def test_a_gift_he_kept_meanwhile_is_refused(
    bot: app.WispBot, server: FakeServer
) -> None:
    await lay(bot)
    select = await open_select(bot, OTHER_USER_ID)
    await give(bot, "alien_blue")

    interaction = await give(bot, "alien_blue", OTHER_USER_ID, select=select)

    text, _ = shown(interaction)
    assert text.startswith("♪ WiSP already has the Blue Alien Doll.\n")
    assert await balance(bot, OTHER_USER_ID) == 100
    assert server.house.send.await_count == 1


async def test_after_two_kept_gifts_he_is_full_for_the_day(
    bot: app.WispBot, server: FakeServer, cog: Gifts
) -> None:
    await lay(bot)
    say(bot)
    await give(bot, "alien_blue")
    await give(bot, "alien_green")

    interaction = await give(bot, "alien_purple", OTHER_USER_ID)

    assert await balance(bot, OTHER_USER_ID) == 100 - rules.GIFT_COST
    assert await bond(bot, OTHER_USER_ID) == 0
    assert await kept_keys(bot) == ["alien_blue", "alien_green"]
    call = server.house.send.await_args
    head = posted(OTHER_USER_ID, "a Purple Alien Doll", earlier_gifts=2)
    assert call.args[0] == f"{head}\n[gift_full]\n♪ It's back in the ViiBR Vault."
    assert call.kwargs["allowed_mentions"].to_dict() == {
        "parse": [],
        "users": [OTHER_USER_ID],
    }
    assert edited(interaction).startswith(
        f"{gave('a Purple Alien Doll', 2)}\n♪ WiSP already kept his gifts for today. "
        "Your Purple Alien Doll is back in the Vault."
    )
    assert cast(FixedRandom, cog.rng).rolls == 2


async def test_he_keeps_another_gift_the_next_day(bot: app.WispBot, cog: Gifts) -> None:
    life = await lay(bot)
    assert life.id is not None
    yesterday = discord.utils.utcnow() - timedelta(days=1)
    await bot.gifts.record(GUILD_ID, life.id, USER_ID, "alien_blue", True, yesterday)

    await give(bot, "alien_green")

    assert await kept_keys(bot) == ["alien_blue", "alien_green"]


async def test_the_fourth_item_completes_the_collection_with_a_bonus(
    bot: app.WispBot, server: FakeServer
) -> None:
    life = await lay(bot, stage=Stage.ADULT)
    assert life.id is not None
    yesterday = discord.utils.utcnow() - timedelta(days=1)
    for key in ("book_blue", "book_green", "book_orange"):
        await bot.gifts.record(GUILD_ID, life.id, OTHER_USER_ID, key, True, yesterday)
    pick = say(bot)

    interaction = await give(bot, "book_red")

    assert await bond(bot) == rules.BOND_PER_KEPT_GIFT + rules.COLLECTION_BOND_BONUS
    text, _ = house_post(server)
    gained = rules.BOND_PER_KEPT_GIFT + rules.COLLECTION_BOND_BONUS
    head = posted(USER_ID, "a Red Book", gained)
    assert text == f"{head}\n[gift_kept]\n[collection_done]"
    pick.assert_any_call(
        Moment.COLLECTION_DONE, Mood.HAPPY, name="Member1", collection="Books"
    )
    assert "Books" in edited(interaction)
    vault_text, _ = await open_vault(bot)
    assert FRAME.item("He has all 4 gifts!") in vault_text


async def test_a_new_life_restocks_the_vault(bot: app.WispBot) -> None:
    old = await lay(bot)
    assert old.id is not None
    dolls = [gift.key for gift in collection("aliens").gifts]
    for key in dolls:
        await bot.gifts.record(
            GUILD_ID, old.id, USER_ID, key, True, discord.utils.utcnow()
        )
    await lay(bot, version=2)

    assert await offered(bot) == [*dolls, "tech_tv"]


async def test_short_points_are_refused_and_nothing_is_recorded(
    bot: app.WispBot, server: FakeServer, db: Database
) -> None:
    await lay(bot)
    await bot.players.spend(GUILD_ID, USER_ID, 100 - rules.GIFT_COST + 1)
    say(bot)

    interaction = await give(bot, "alien_blue")

    assert await balance(bot) == rules.GIFT_COST - 1
    assert (
        f"[not_enough_points]\n♪ That costs {rules.GIFT_COST} WC "
        f"and you have {rules.GIFT_COST - 1}."
    ) in edited(interaction)
    assert await db.fetchall(f"SELECT id FROM {db.t('gift_attempts')}") == []
    assert await db.fetchall(f"SELECT id FROM {db.t('interactions')}") == []
    server.house.send.assert_not_awaited()


async def test_a_ban_after_opening_the_vault_refuses_the_gift(
    bot: app.WispBot, server: FakeServer
) -> None:
    await lay(bot)
    select = await open_select(bot)
    await bot.players.set_offense(GUILD_ID, USER_ID, 3, None, True)

    interaction = await give(bot, "alien_blue", select=select)

    assert "not taking snacks or gifts" in edited(interaction)
    assert await balance(bot) == 100
    server.house.send.assert_not_awaited()


async def test_members_who_cannot_feed_cannot_give(
    bot: app.WispBot, server: FakeServer
) -> None:
    await lay(bot)

    interaction = await give(bot, "alien_blue", roles=())

    assert edited(interaction).startswith(
        "♪ WiSP can't take that from you: you don't have a role that can feed "
        f"WiSP: <@&{QUALIFYING_ROLE}>."
    )
    assert await balance(bot) == 100
    server.house.send.assert_not_awaited()


@pytest.mark.parametrize(
    ("phase", "reason"),
    [
        (Phase.EGG, "♪ WiSP isn't hatched yet. Gifts have to wait until he is."),
        (Phase.HATCHING, "♪ WiSP isn't hatched yet. Gifts have to wait until he is."),
        (Phase.DEAD, "♪ WiSP isn't alive right now, so gifts have to wait."),
    ],
)
async def test_wisp_must_be_alive_for_gifts(
    bot: app.WispBot, server: FakeServer, phase: Phase, reason: str
) -> None:
    await lay(bot)
    select = await open_select(bot)
    await lay(bot, phase=phase, health=0.0, version=2)

    interaction = await give(bot, "alien_blue", select=select)

    assert edited(interaction).startswith(reason)
    assert await balance(bot) == 100
    server.house.send.assert_not_awaited()


async def test_a_gift_while_frozen_says_he_is_frozen(
    bot: app.WispBot, server: FakeServer
) -> None:
    await lay(bot)
    select = await open_select(bot)
    await bot.settings.update(GUILD_ID, frozen=True)

    interaction = await give(bot, "alien_blue", select=select)

    assert edited(interaction).startswith(
        "♪ WiSP is frozen right now, so nothing can change until staff unfreeze him."
    )
    assert await balance(bot) == 100
    server.house.send.assert_not_awaited()


async def test_a_hangry_wisp_reacts_hangry(bot: app.WispBot) -> None:
    await lay(bot, health=5.0)
    pick = say(bot)

    await give(bot, "alien_blue")

    pick.assert_called_once_with(
        Moment.GIFT_KEPT, Mood.HANGRY, name="Member1", gift="Blue Alien Doll"
    )


async def test_the_chosen_name_is_used(bot: app.WispBot) -> None:
    await lay(bot)
    await bot.players.set_name(GUILD_ID, USER_ID, "Zed")
    pick = say(bot)

    await give(bot, "alien_blue")

    assert pick.call_args.kwargs["name"] == "Zed"


async def test_giving_lets_wisp_meet_the_member(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    await lay(bot)
    meeting = AsyncMock()
    monkeypatch.setattr(snacks, "maybe_meet", meeting)

    await give(bot, "alien_blue")

    meeting.assert_awaited_once_with(bot, GUILD_ID, USER_ID, display_name="Member1")


async def test_a_kept_gift_has_wisp_draw_the_giver_a_picture(
    bot: app.WispBot, drawing: AsyncMock
) -> None:
    await lay(bot)

    interaction = await give(bot, "alien_blue")

    drawing.assert_awaited_once()
    assert drawing.await_args is not None
    args = drawing.await_args.args
    assert args[:4] == (bot, GUILD_ID, interaction.user, DrawReason.GIFT)


async def test_a_gift_he_passes_on_draws_nothing(
    bot: app.WispBot, cog: Gifts, drawing: AsyncMock
) -> None:
    await lay(bot)
    cog.rng = FixedRandom(PASS)

    await give(bot, "alien_blue")

    drawing.assert_not_awaited()


async def test_a_gift_from_a_member_who_cannot_feed_him_draws_nothing(
    bot: app.WispBot, drawing: AsyncMock
) -> None:
    await lay(bot)

    await give(bot, "alien_blue", roles=())

    drawing.assert_not_awaited()


# ---
# The Vault
# ---


async def test_this_stage_lists_his_stages_gifts_then_tv_shows(
    bot: app.WispBot,
) -> None:
    await lay(bot)
    give_emojis(bot, "gift_alien_blue", "gift_alien_green", "gift_tech_tv_baby")

    text, selects = await open_vault(bot)

    assert text.splitlines() == [
        FRAME.title("This Stage"),
        FRAME.note("wisp coins: 100"),
        FRAME.note("WiSP is a Baby right now"),
        DOLLS_HEADING,
        GAMBLE,
        FRAME.item(f"{emoji_text('gift_alien_blue', 1)} Blue Alien Doll"),
        FRAME.item(f"{emoji_text('gift_alien_green', 2)} Green Alien Doll"),
        FRAME.item("Purple Alien Doll"),
        FRAME.item("Yellow Alien Doll"),
        TV_HEADING,
        FRAME.item(
            f"{emoji_text('gift_tech_tv_baby', 3)} "
            "Episode 1 of Llama Brain. He always keeps it"
        ),
        FRAME.footer,
    ]
    assert_is_a_menu(text, FRAME, "This Stage")
    (select,) = selects
    assert select.placeholder == GIVE
    assert [(option.label, option.value) for option in select.options] == [
        ("Blue Alien Doll", "alien_blue"),
        ("Green Alien Doll", "alien_green"),
        ("Purple Alien Doll", "alien_purple"),
        ("Yellow Alien Doll", "alien_yellow"),
        ("TV Shows", "tech_tv"),
    ]
    assert {option.description for option in select.options} == {"15 WC"}
    assert str(select.options[0].emoji) == emoji_text("gift_alien_blue", 1)


async def test_a_rockstars_page_points_to_the_merch_table(bot: app.WispBot) -> None:
    await lay(bot, stage=Stage.ROCKSTAR)

    text, _ = await open_vault(bot)

    assert "His magazine covers are on the Merch Table" in text
    assert "Alien" not in text and "Books" not in text
    assert await offered(bot) == ["tech_tv"]


async def gift_command(bot: app.WispBot, user_id: int = USER_ID) -> MagicMock:
    interaction = make_interaction(bot, user_id)
    command: Any = snacks.wisp_gift
    await command.callback(interaction)
    return interaction


async def test_wisp_gift_opens_this_stage_privately(bot: app.WispBot) -> None:
    await lay(bot)

    interaction = await gift_command(bot)

    interaction.response.defer.assert_awaited_once_with(ephemeral=True, thinking=True)
    call = interaction.followup.send.await_args
    assert call.kwargs["ephemeral"] is True
    assert call.kwargs["wait"] is True
    assert call.kwargs["allowed_mentions"].to_dict() == NO_PING
    page = vault_opened(interaction.followup.send)
    assert (layout_text(page), [s.placeholder for s in layout_selects(page)]) == (
        (await open_vault(bot))[0],
        [GIVE],
    )


async def test_a_gift_given_through_wisp_gift_goes_through(
    bot: app.WispBot, server: FakeServer
) -> None:
    await lay(bot)
    view = (await gift_command(bot)).followup.send.await_args.kwargs["view"]

    await give(bot, "alien_blue", select=gift_select(layout_selects(view)))

    assert await balance(bot) == 100 - rules.GIFT_COST
    life = await current_life(bot)
    assert life.id is not None
    given = await bot.gifts.today(GUILD_ID, life.id, discord.utils.utcnow())
    assert [attempt.gift for attempt in given] == ["alien_blue"]
    server.house.send.assert_awaited()


async def test_a_banned_member_is_turned_away_from_wisp_gift(
    bot: app.WispBot,
) -> None:
    await lay(bot)
    await bot.players.set_offense(GUILD_ID, USER_ID, 3, None, True)

    interaction = await gift_command(bot)

    interaction.followup.send.assert_awaited_once()
    call = interaction.followup.send.await_args
    assert call.args == ("♪ WiSP is not taking snacks or gifts from you right now.",)
    assert "view" not in call.kwargs


async def test_kept_gifts_leave_the_list(bot: app.WispBot) -> None:
    life = await lay(bot)
    assert life.id is not None
    now = discord.utils.utcnow()
    await bot.gifts.record(GUILD_ID, life.id, USER_ID, "alien_blue", True, now)
    await bot.gifts.record(GUILD_ID, life.id, USER_ID, "alien_green", False, now)

    text, _ = await open_vault(bot)

    assert "Blue Alien Doll" not in text
    assert FRAME.item("Green Alien Doll") in text.splitlines()
    assert await offered(bot) == [
        "alien_green",
        "alien_purple",
        "alien_yellow",
        "tech_tv",
    ]


async def test_the_vault_warns_once_he_kept_his_gifts_for_the_day(
    bot: app.WispBot,
) -> None:
    life = await lay(bot)
    assert life.id is not None
    now = discord.utils.utcnow()
    await bot.gifts.record(GUILD_ID, life.id, USER_ID, "alien_blue", True, now)

    one_kept, _ = await open_vault(bot)
    await bot.gifts.record(GUILD_ID, life.id, USER_ID, "alien_green", True, now)
    text, _ = await open_vault(bot)

    assert "WiSP already picked his" not in one_kept
    lines = text.splitlines()
    heading = lines.index(DOLLS_HEADING)
    kept_today = FRAME.note(
        "WiSP already picked his treasures today. "
        "Anything you give him goes back to the Vault."
    )
    warned = [GAMBLE, kept_today]
    assert lines[heading + 1 : heading + 1 + len(warned)] == warned
    assert "alien_purple" in await offered(bot)


async def test_no_warning_before_he_keeps_a_gift_today(bot: app.WispBot) -> None:
    life = await lay(bot)
    assert life.id is not None
    now = discord.utils.utcnow()
    await bot.gifts.record(GUILD_ID, life.id, USER_ID, "alien_blue", False, now)
    yesterday = now - timedelta(days=1)
    await bot.gifts.record(GUILD_ID, life.id, USER_ID, "alien_green", True, yesterday)

    text, _ = await open_vault(bot)

    assert "treasure" not in text


async def test_with_nothing_to_give_there_is_no_gift_select(
    bot: app.WispBot,
) -> None:
    life = await lay(bot)
    assert life.id is not None
    for key in (*(gift.key for gift in collection("aliens").gifts), "tech_tv"):
        await bot.gifts.record(
            GUILD_ID,
            life.id,
            USER_ID,
            key,
            True,
            discord.utils.utcnow() - timedelta(days=1),
            stage=Stage.BABY,
        )

    text, selects = await open_vault(bot)

    assert selects == []
    assert FRAME.item("He has all 4 gifts!") in text.splitlines()
    assert "He watched this stage's episode. The next is for when he grows" in text


@pytest.mark.parametrize("phase", [None, Phase.EGG, Phase.DEAD])
async def test_before_he_hatches_the_vault_says_gifts_wait(
    bot: app.WispBot, phase: Phase | None
) -> None:
    if phase is not None:
        await lay(bot, phase=phase, health=0.0)

    text, selects = await open_vault(bot)

    assert text.splitlines()[2:] == [
        FRAME.heading("Gifts", 0),
        FRAME.item("He takes gifts once he has hatched"),
        FRAME.footer,
    ]
    assert selects == []


# ---
# Wisp's lunchbox
# ---


def favorite_gifts(text: str) -> str:
    """The lunchbox's FAVORITE GIFTS line, just above the footer."""
    return text.splitlines()[-2]


# ---
# The cog
# ---


def test_the_gifts_cog_has_an_injectable_rng(bot: app.WispBot) -> None:
    assert isinstance(Gifts(bot).rng, random.Random)


async def test_the_gifts_cog_is_loaded(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_cog: Any = AsyncMock()
    monkeypatch.setattr(bot, "add_cog", add_cog)

    await gifts.setup(bot)

    assert "cogs.gifts" in app.EXTENSIONS
    (added,) = add_cog.await_args.args
    assert isinstance(added, Gifts)


def test_the_bot_has_the_gift_repo() -> None:
    assert isinstance(app.WispBot().gifts, GiftRepo)


def test_a_gift_is_its_own_kind_of_interaction() -> None:
    assert InteractionKind.GIFT.value == "gift"


# ---
# Bigger collections and the worst case
# ---


async def test_the_last_game_completes_games(
    bot: app.WispBot,
    server: FakeServer,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    (tmp_path / "gifts").mkdir()
    (tmp_path / "gifts" / "tech_arcade.gif").write_bytes(b"GIF")
    monkeypatch.setattr(art, "ASSETS_DIR", tmp_path)
    life = await lay(bot, stage=Stage.TEEN)
    assert life.id is not None
    yesterday = discord.utils.utcnow() - timedelta(days=1)
    for key in ("tetris_handheld", "teen_dontwakethedragon", "tech_margydont"):
        await bot.gifts.record(
            GUILD_ID, life.id, OTHER_USER_ID, key, True, yesterday, stage=Stage.TEEN
        )
    say(bot)

    interaction = await give(bot, "tech_arcade")

    bonus = rules.BOND_PER_KEPT_GIFT + rules.COLLECTION_BOND_BONUS
    assert await bond(bot) == bonus
    assert edited(interaction).startswith(
        f"{gave('an Arcade')}\n"
        f"♪ WiSP kept your Arcade ・ bond +{bonus} ・ Games complete"
    )
    text, kwargs = house_post(server)
    head = posted(USER_ID, "an Arcade", bonus)
    assert text == f"{head}\n[gift_kept]\n[collection_done]"
    assert kwargs["file"].filename == "tech_arcade.gif"
    vault_text, _ = await open_vault(bot)
    assert FRAME.item("He has all 4 gifts!") in vault_text
    lunchbox = await lunchbox_text(bot, GUILD_ID)
    assert favorite_gifts(lunchbox) == "### ・" + "・".join(
        GIFT_BY_KEY[key].name
        for key in (
            "tetris_handheld",
            "teen_dontwakethedragon",
            "tech_margydont",
            "tech_arcade",
        )
    )


@pytest.mark.parametrize(
    ("stage", "show", "link"),
    [
        (Stage.BABY, "Llama Brain", "https://www.youtube.com/watch?v=U1jUICPWMYU"),
        (Stage.TEEN, "Llama Brain", "https://www.youtube.com/watch?v=U1jUICPWMYU"),
        (
            Stage.OLD_FOGEY,
            "Zephyrine Show",
            "https://www.youtube.com/watch?v=51X9Rdz2PWk",
        ),
    ],
)
async def test_a_kept_tv_shows_his_stages_tv_and_its_shows_first_episode(
    bot: app.WispBot,
    server: FakeServer,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    stage: Stage,
    show: str,
    link: str,
) -> None:
    (tmp_path / "gifts").mkdir()
    (tmp_path / "gifts" / f"tech_tv_{stage.value}.png").write_bytes(b"PNG")
    monkeypatch.setattr(art, "ASSETS_DIR", tmp_path)
    await lay(bot, stage=stage)
    say(bot)

    await give(bot, "tech_tv")

    text, kwargs = house_post(server)
    assert text == (
        f"{posted(USER_ID, 'TV Shows', rules.BOND_PER_KEPT_GIFT)}\n[episode_kept]\n"
        f"♪ Now on WiSP's TV: {show}, episode 1\n{link}"
    )
    assert kwargs["file"].filename == f"tech_tv_{stage.value}.png"
    assert "view" not in kwargs
    server.posted.pin.assert_awaited_once()
    life = await current_life(bot)
    assert life.id is not None
    (kept,) = await bot.gifts.kept(GUILD_ID, life.id)
    assert kept.stage is stage


@pytest.mark.usefixtures("no_bounce")
async def test_a_kept_tv_tags_the_helper_role_on_its_first_episode(
    bot: app.WispBot, server: FakeServer
) -> None:
    role = MagicMock(spec=discord.Role, id=HELPER_ROLE)
    server.guild.get_role.side_effect = {HELPER_ROLE: role}.get
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)
    await lay(bot, stage=Stage.BABY)
    say(bot)

    await give(bot, "tech_tv")

    text, kwargs = house_post(server, PING_GIVER_AND_HELPERS)
    assert text.endswith(
        f"<@&{HELPER_ROLE}> ♪ Now on WiSP's TV: Llama Brain, episode 1\n"
        "https://www.youtube.com/watch?v=U1jUICPWMYU"
    )
    (switch,) = kwargs["view"].children
    assert isinstance(switch, discord.ui.Button)
    assert switch.custom_id == "wisp:caretakerpings"


async def test_a_gift_that_is_not_his_tv_is_not_pinned(
    bot: app.WispBot, server: FakeServer
) -> None:
    await lay(bot, stage=Stage.ADULT)
    say(bot)

    await give(bot, BOOK.key)

    house_post(server)
    server.posted.pin.assert_not_awaited()


async def watched(bot: app.WispBot, *stages: Stage) -> None:
    """Record a TV Shows kept yesterday at each of `stages`, one per episode."""
    life = await current_life(bot)
    assert life.id is not None
    yesterday = discord.utils.utcnow() - timedelta(days=1)
    for stage in stages:
        await bot.gifts.record(
            GUILD_ID, life.id, OTHER_USER_ID, "tech_tv", True, yesterday, stage=stage
        )


async def test_another_tv_shows_at_his_next_stage_plays_the_next_episode(
    bot: app.WispBot, server: FakeServer
) -> None:
    await lay(bot, stage=Stage.CHILD)
    await watched(bot, Stage.BABY)
    say(bot)

    await give(bot, "tech_tv")

    text, _kwargs = house_post(server)
    assert text == (
        f"{posted(USER_ID, 'TV Shows', rules.BOND_PER_KEPT_GIFT)}\n[episode_kept]\n"
        "♪ Now on WiSP's TV: Llama Brain, episode 2\n"
        "https://www.youtube.com/watch?v=rpJkTXWM-dI"
    )
    server.posted.pin.assert_awaited_once()
    assert await bond(bot) == rules.BOND_PER_KEPT_GIFT


async def test_a_second_tv_shows_in_one_stage_is_refused_and_costs_nothing(
    bot: app.WispBot, server: FakeServer
) -> None:
    await lay(bot, stage=Stage.CHILD)
    select = await open_select(bot)
    await watched(bot, Stage.CHILD)

    interaction = await give(bot, "tech_tv", select=select)

    text, _selects = shown(interaction)
    assert text.startswith(
        "♪ WiSP already watched this stage's episode. "
        "The next one is for when he grows.\n"
    )
    assert await balance(bot) == 100
    server.house.send.assert_not_awaited()


async def test_tv_shows_leave_the_vault_once_this_stages_episode_is_bought(
    bot: app.WispBot,
) -> None:
    await lay(bot, stage=Stage.CHILD)
    await watched(bot, Stage.BABY)
    assert "tech_tv" in await offered(bot)

    await watched(bot, Stage.CHILD)

    assert "tech_tv" not in await offered(bot)


async def test_the_episode_post_is_pinned_in_place_of_an_older_one(
    bot: app.WispBot, server: FakeServer
) -> None:
    link = "https://www.youtube.com/watch?v=U1jUICPWMYU"
    older = house_message(server.house, 1, f"♪ Now on WiSP's TV: Llama Brain\n{link}")
    other = house_message(server.house, 2, "♪ Now on WiSP's TV: something else")
    someone_elses = house_message(server.house, 3, link)
    someone_elses.author.id = WISP_ID + 1
    server.pinned = [older, other, someone_elses]
    await lay(bot)
    say(bot)

    await give(bot, "tech_tv")

    server.posted.pin.assert_awaited_once()
    older.unpin.assert_awaited_once()
    other.unpin.assert_not_awaited()
    someone_elses.unpin.assert_not_awaited()


@pytest.mark.usefixtures("no_bounce")
async def test_a_failed_pin_is_reported_and_the_episode_stays_posted(
    bot: app.WispBot, server: FakeServer
) -> None:
    refused = discord.Forbidden(MagicMock(status=403), "Missing Permissions")
    server.posted.pin.side_effect = refused
    bot.report_error = AsyncMock()  # type: ignore[method-assign]
    await lay(bot)
    say(bot)

    await give(bot, "tech_tv")

    text, _kwargs = house_post(server)
    assert "♪ Now on WiSP's TV: Llama Brain, episode 1" in text
    bot.report_error.assert_awaited_once_with(
        server.guild, "pinning the episode on WiSP's TV", refused
    )


@pytest.mark.usefixtures("no_bounce")
async def test_a_test_life_episode_tags_nobody_and_is_not_pinned(
    bot: app.WispBot, server: FakeServer
) -> None:
    role = MagicMock(spec=discord.Role, id=HELPER_ROLE)
    server.guild.get_role.side_effect = {HELPER_ROLE: role}.get
    await bot.settings.update(GUILD_ID, helper_role_id=HELPER_ROLE)
    life = await lay(bot)
    life.is_test = True
    await bot.lives.save(GUILD_ID, life)
    say(bot)

    await give(bot, "tech_tv")

    text, _kwargs = house_post(server)
    assert "<@&" not in text
    server.posted.pin.assert_not_awaited()


async def test_the_tv_he_asks_for_is_kept_on_a_bad_roll_and_a_full_day(
    bot: app.WispBot, cog: Gifts, server: FakeServer
) -> None:
    life = await lay(bot, stage=Stage.ROCKSTAR)
    assert life.id is not None
    now = discord.utils.utcnow()
    for key in ("book_red", "alien_blue")[: rules.GIFTS_KEPT_PER_DAY]:
        await bot.gifts.record(GUILD_ID, life.id, OTHER_USER_ID, key, True, now)
    rng = FixedRandom(PASS)
    cog.rng = rng
    say(bot)

    await give(bot, "tech_tv")

    text, _ = house_post(server)
    assert text == (
        f"{posted(USER_ID, 'TV Shows', rules.BOND_PER_KEPT_GIFT)}\n[episode_kept]\n"
        "♪ Now on WiSP's TV: Zephyrine Show, episode 1\n"
        "https://www.youtube.com/watch?v=51X9Rdz2PWk"
    )
    assert rng.rolls == 0


async def test_the_vault_and_lunchbox_show_the_tv_for_his_stage(
    bot: app.WispBot,
) -> None:
    life = await lay(bot, stage=Stage.ROCKSTAR)
    assert life.id is not None
    give_emojis(bot, "gift_tech_tv_baby", "gift_tech_tv_rockstar")

    text, _ = await open_vault(bot)

    rockstar_tv = emoji_text("gift_tech_tv_rockstar", 2)
    playing = "Episode 1 of Zephyrine Show. He always keeps it"
    assert FRAME.item(f"{rockstar_tv} {playing}") in text.splitlines()
    assert "gift_tech_tv_baby" not in text
    (tv,) = (await open_select(bot)).options
    assert str(tv.emoji) == rockstar_tv
    yesterday = discord.utils.utcnow() - timedelta(days=1)
    await bot.gifts.record(GUILD_ID, life.id, USER_ID, "tech_tv", True, yesterday)
    lunchbox = await lunchbox_text(bot, GUILD_ID)
    assert favorite_gifts(lunchbox) == f"### ・{bot.emoji('gift_tech_tv_rockstar')}"
    assert "gift_tech_tv_baby" not in lunchbox


async def test_retired_tech_toys_kept_before_are_left_out(bot: app.WispBot) -> None:
    life = await lay(bot, stage=Stage.TEEN)
    assert life.id is not None
    yesterday = discord.utils.utcnow() - timedelta(days=1)
    for key in ("tetris_handheld", "tetris_i", "tetris_z", "tech_game_controller"):
        await bot.gifts.record(GUILD_ID, life.id, USER_ID, key, True, yesterday)

    lunchbox = await lunchbox_text(bot, GUILD_ID)

    assert favorite_gifts(lunchbox) == "### ・" + GIFT_BY_KEY["tetris_handheld"].name
    assert "Game Controller" not in lunchbox
    assert await offered(bot) == [
        "tech_arcade",
        "teen_dontwakethedragon",
        "tech_margydont",
        "tech_tv",
    ]


async def test_retired_collections_kept_before_are_left_out(
    bot: app.WispBot,
) -> None:
    life = await lay(bot)
    assert life.id is not None
    yesterday = discord.utils.utcnow() - timedelta(days=1)
    for key in ("alien_blue", "card_keepcalm", "jewel_ruby", "liner_bird"):
        await bot.gifts.record(GUILD_ID, life.id, USER_ID, key, True, yesterday)

    lunchbox = await lunchbox_text(bot, GUILD_ID)
    vault_text, _ = await open_vault(bot)

    assert favorite_gifts(lunchbox) == "### ・" + GIFT_BY_KEY["alien_blue"].name
    for gone in ("Affirmation", "Keep Calm", "Jewel", "Ruby", "Liner"):
        assert gone not in lunchbox
        assert gone not in vault_text


def long_emojis(bot: app.WispBot, monkeypatch: pytest.MonkeyPatch) -> Frame:
    """Every emoji shows as 47 characters of text, but the style's own.

    The style's emojis have fixed names, so they show as their names with the
    longest id, animated; the frame they make is returned.
    """
    assert len(LONG_EMOJI) == 47

    def emoji(name: str) -> str:
        return f"<a:{name}:{'9' * 19}>" if name in STYLE_EMOJIS else LONG_EMOJI

    monkeypatch.setattr(bot, "emoji", emoji)
    return frame_of(emoji)


@pytest.mark.parametrize("stage", [stage for stage in Stage if stage is not Stage.EGG])
async def test_this_stage_fits_with_long_emojis_under_a_note(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch, stage: Stage
) -> None:
    await lay(bot, stage=stage)
    frame = long_emojis(bot, monkeypatch)
    say(bot)

    opened, _ = await open_vault(bot)
    given = edited(await give(bot, "tech_tv"))

    assert_is_a_menu(opened, frame, "This Stage")
    assert given.startswith(f"{gave('TV Shows')}\n♪ WiSP kept your TV Shows")
    assert given.splitlines()[-1] == frame.footer
    for text in (opened, given):
        assert text_length(text) <= LAYOUT_TEXT_LIMIT


async def front_page(bot: app.WispBot) -> list[str]:
    """The lines of the Vault's front page."""
    interaction = make_interaction(bot)
    command: Any = snacks.wisp_vault
    await command.callback(interaction)
    return layout_text(vault_opened(interaction.followup.send)).splitlines()


async def test_the_front_page_says_what_he_wants_and_what_each_section_sells(
    bot: app.WispBot,
) -> None:
    life = await lay(bot)
    life.sniffles_left = 60.0
    await bot.lives.save(GUILD_ID, life)

    assert await front_page(bot) == [
        FRAME.title("ViiBR Vault"),
        FRAME.note("wisp coins: 100"),
        FRAME.heading("WiSP wants", 0),
        FRAME.item("Medicine for his cold! It's at the Snack Bar"),
        FRAME.item(
            "He's begging for episode 1 of Llama Brain! TV Shows are in This Stage"
        ),
        FRAME.item("Alien Dolls! 4 to go, in This Stage"),
        FRAME.heading("Snack Bar", 1),
        FRAME.item("Snacks, and medicine for his cold"),
        FRAME.heading("Merch Table", 2),
        FRAME.item("Badges"),
        FRAME.heading("This Stage", 3),
        FRAME.item("Alien Dolls and TV Shows"),
        FRAME.footer,
    ]


async def test_a_rockstars_front_page_names_his_covers(bot: app.WispBot) -> None:
    await lay(bot, stage=Stage.ROCKSTAR)
    await watched(bot, Stage.ROCKSTAR)

    lines = await front_page(bot)

    assert menu_section(lines, FRAME.heading("WiSP wants", 0)) == [
        FRAME.item("Nothing special right now. A snack is always nice")
    ]
    assert FRAME.item("Badges and his magazine covers") in lines
    assert FRAME.item("TV Shows") in lines


async def test_before_he_hatches_the_front_page_says_gifts_wait(
    bot: app.WispBot,
) -> None:
    await lay(bot, phase=Phase.EGG)

    assert menu_section(await front_page(bot), FRAME.heading("WiSP wants", 0)) == [
        FRAME.item("He takes gifts once he has hatched")
    ]
