"""Tests for ViiBeeZ: the cards, packs, the binder, showing a card and trading.

Discord objects are fakes; the repositories are the real ones.
"""

import asyncio
import random
from collections import Counter
from collections.abc import Iterator
from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pymysql
import pytest

import app
from cogs import viibeez
from cogs.viibeez import (
    BinderLayout,
    TradeButton,
    binder_text,
    card_art,
    card_choices,
    copy_name,
    rare_text,
    wisp_offer_text,
    wisp_plays,
    wisp_swaps,
)
from db.database import Database
from db.players import PlayerRepo
from db.settings import SettingsRepo
from db.viibeez import Copy, Outcome, ViiBeeRepo
from wisp.rules import (
    CARD_PACK_COST,
    CARD_RARE_CHANCE,
    CARD_ULTRA_CHANCE,
    CARD_WISP_OFFER_EVERY,
    CARD_WISP_PACK_EVERY,
    CARDS_PER_PACK,
)
from wisp.viibeez import (
    COMMONS,
    RARES,
    ULTRAS,
    VIIBEE_BY_KEY,
    VIIBEEZ,
    ViiBee,
    pull,
    starter,
)

GUILD_ID = 100
USER_ID = 1
OTHER_ID = 2
QUALIFYING_ROLE = 7
NO_PING = discord.AllowedMentions.none().to_dict()
TOOT = VIIBEE_BY_KEY["toot"]
LANG = VIIBEE_BY_KEY["lang"]
SPOCK = VIIBEE_BY_KEY["spock"]

# ---
# The cards
# ---


def test_every_card_has_its_picture_and_its_own_key_and_name() -> None:
    assert len(VIIBEEZ) == 122
    assert len({card.key for card in VIIBEEZ}) == len(VIIBEEZ)
    assert len({card.name for card in VIIBEEZ}) == len(VIIBEEZ)
    for card in VIIBEEZ:
        assert card_art(card).is_file(), card.key


def test_the_rares_are_the_special_editions() -> None:
    assert {card.key for card in RARES} == {
        "amber_ivey",
        "cheese_vixen",
        "cobras_pup",
        "evil_stink_monster",
        "fiona_milele",
        "frank",
        "hee",
        "herbie",
        "lemon",
        "lilfoggyx",
        "llama_brain",
        "lili",
        "ode",
        "sydney",
        "toot",
        "weirdo",
        "wispenator",
        "xirbaf",
        "zorgon",
    }


def test_the_ultra_rares_are_the_mashups() -> None:
    assert {card.key for card in ULTRAS} == {
        "foggy_cat",
        "super_stara_lang",
        "pegasus",
        "tyrayxo",
    }
    assert not any(card.rare for card in ULTRAS)


def test_a_pack_is_mostly_commons_with_doubles() -> None:
    rng = random.Random(3)
    cards = [card for _ in range(4000) for card in pull(rng)]
    rare = sum(card.rare for card in cards) / len(cards)
    assert abs(rare - CARD_RARE_CHANCE) < 0.02
    ultra = sum(card.ultra for card in cards) / len(cards)
    assert abs(ultra - CARD_ULTRA_CHANCE) < 0.005
    assert len(pull(rng)) == CARDS_PER_PACK
    assert max(Counter(cards).values()) > 1


def test_the_starter_is_always_common() -> None:
    rng = random.Random(5)
    assert all(not starter(rng).rare and not starter(rng).ultra for _ in range(500))


def test_card_choices_match_what_is_typed_rares_first() -> None:
    copies = [
        Copy(1, "spock", 2, USER_ID),
        Copy(2, "toot", 4, USER_ID),
        Copy(3, "lang", 1, USER_ID),
        Copy(4, "spock", 1, USER_ID),
    ]
    assert [choice.name for choice in card_choices(copies, "")] == [
        "Toot #4",
        "Lang #1",
        "Spock #1",
        "Spock #2",
    ]
    assert [choice.value for choice in card_choices(copies, "SPO")] == ["4", "1"]
    many = [Copy(index, "lang", index, USER_ID) for index in range(1, 40)]
    assert len(card_choices(many, "lang")) == 25


def test_rare_text_names_the_card() -> None:
    assert rare_text(USER_ID, Copy(1, "toot", 3, USER_ID)) == (
        f"♪ <@{USER_ID}> pulled a rare ViiBeeZ card: Toot #3!"
    )


def test_rare_text_shouts_for_an_ultra_rare() -> None:
    assert rare_text(USER_ID, Copy(1, "tyrayxo", 1, USER_ID)) == (
        f"♪ <@{USER_ID}> pulled an ULTRA RARE ViiBeeZ card: Tyrayxo #1! "
        "There's nothing else like it!"
    )


# ---
# Fakes
# ---


@pytest.fixture
def guild() -> MagicMock:
    fake = MagicMock(spec=discord.Guild)
    fake.id = GUILD_ID
    fake.get_role.return_value = None
    return fake


@pytest.fixture
def bot(
    db: Database, guild: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> Iterator[app.WispBot]:
    wisp_bot = app.WispBot()
    wisp_bot.settings = SettingsRepo(db)
    wisp_bot.players = PlayerRepo(db)
    wisp_bot.viibeez = ViiBeeRepo(db)
    monkeypatch.setattr(wisp_bot, "get_guild", lambda _id: guild)
    monkeypatch.setattr(wisp_bot, "report_error", AsyncMock())
    yield wisp_bot


@pytest.fixture(autouse=True)
async def configured(bot: app.WispBot) -> None:
    await bot.settings.add_role(GUILD_ID, QUALIFYING_ROLE)
    for user_id in (USER_ID, OTHER_ID):
        await bot.players.activate(GUILD_ID, user_id, discord.utils.utcnow())


@pytest.fixture(autouse=True)
def house(monkeypatch: pytest.MonkeyPatch) -> AsyncMock:
    """What is posted in the House, which answers with a post that has a link."""
    posted = MagicMock(spec=discord.Message)
    posted.jump_url = "https://discord.com/channels/100/20/9"
    fake = AsyncMock(return_value=posted)
    monkeypatch.setattr(viibeez, "post_in_house", fake)
    return fake


@pytest.fixture(autouse=True)
def pulls(monkeypatch: pytest.MonkeyPatch) -> list[list[ViiBee]]:
    """The next packs' cards and the next starter, in order; set before opening."""
    queue: list[list[ViiBee]] = []
    monkeypatch.setattr(viibeez, "pull", lambda _rng: queue.pop(0))
    monkeypatch.setattr(viibeez, "starter", lambda _rng: SPOCK)
    return queue


def member(user_id: int = USER_ID) -> MagicMock:
    fake = MagicMock(spec=discord.Member)
    fake.id = user_id
    fake.bot = False
    fake.display_name = f"Member{user_id}"
    fake.mention = f"<@{user_id}>"
    fake.roles = [MagicMock(spec=discord.Role, id=QUALIFYING_ROLE)]
    return fake


def make_interaction(bot: app.WispBot, guild: MagicMock, user_id: int = USER_ID) -> Any:
    interaction = MagicMock(spec=discord.Interaction)
    interaction.client = bot
    interaction.guild = guild
    interaction.guild_id = GUILD_ID
    interaction.channel = MagicMock(spec=discord.Thread)
    interaction.user = member(user_id)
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


def private_texts(interaction: Any) -> list[str]:
    texts = []
    for call in interaction.followup.send.await_args_list:
        assert call.kwargs["ephemeral"] is True
        assert call.kwargs["allowed_mentions"].to_dict() == NO_PING
        if call.args:
            texts.append(str(call.args[0]))
    return texts


async def balance(bot: app.WispBot, user_id: int = USER_ID) -> int:
    return (await bot.players.get(GUILD_ID, user_id)).balance


async def held(bot: app.WispBot, user_id: int = USER_ID) -> list[str]:
    return [copy_name(copy) for copy in await bot.viibeez.of(GUILD_ID, user_id)]


# ---
# Storage
# ---


async def test_each_copy_gets_the_next_number_for_its_card(bot: app.WispBot) -> None:
    now = discord.utils.utcnow()
    first = await bot.viibeez.give(GUILD_ID, USER_ID, "toot", now)
    second = await bot.viibeez.give(GUILD_ID, OTHER_ID, "toot", now)
    other = await bot.viibeez.give(GUILD_ID, USER_ID, "lang", now)
    elsewhere = await bot.viibeez.give(GUILD_ID + 1, USER_ID, "toot", now)
    assert [first.print_no, second.print_no, other.print_no] == [1, 2, 1]
    assert elsewhere.print_no == 1
    assert await held(bot) == ["Lang #1", "Toot #1"]
    assert await bot.viibeez.get(GUILD_ID, second.id) == second


async def test_the_starter_is_claimed_once(bot: app.WispBot) -> None:
    now = discord.utils.utcnow()
    assert await bot.viibeez.claim_starter(GUILD_ID, USER_ID, now) is True
    assert await bot.viibeez.claim_starter(GUILD_ID, USER_ID, now) is False


# ---
# The binder
# ---


async def test_the_first_binder_hands_over_a_free_card(
    bot: app.WispBot, guild: MagicMock
) -> None:
    interaction = make_interaction(bot, guild)
    await viibeez.open_binder(interaction)
    assert await held(bot) == ["Spock #1"]
    binder, picture = interaction.followup.send.await_args_list
    assert isinstance(binder.kwargs["view"], BinderLayout)
    assert picture.args[0] == "♪ WiSP gave you your first ViiBeeZ card: Spock #1!"
    assert [file.filename for file in picture.kwargs["files"]] == ["spock.jpg"]

    again = make_interaction(bot, guild)
    await viibeez.open_binder(again)
    assert await held(bot) == ["Spock #1"]
    assert len(again.followup.send.await_args_list) == 1


def test_the_binder_lists_rares_then_cards_with_doubles(bot: app.WispBot) -> None:
    copies = [
        Copy(1, "lang", 3, USER_ID),
        Copy(2, "lang", 17, USER_ID),
        Copy(3, "toot", 1, USER_ID),
        Copy(4, "a_cat", 2, USER_ID),
    ]
    text = binder_text(bot, USER_ID, copies, 45)
    assert "3 of 122 cards ・ 4 in all" in text
    assert text.index("Toot #1") < text.index("A_Cat #2") < text.index("Lang x2")
    assert " ・Lang x2 ・ #3, #17" in text
    assert text.count("**VIIBEEZ**") == 1
    assert "ULTRA RARE" not in text


def test_the_binder_lists_ultra_rares_first(bot: app.WispBot) -> None:
    copies = [Copy(1, "toot", 1, USER_ID), Copy(2, "foggy_cat", 1, USER_ID)]
    text = binder_text(bot, USER_ID, copies, 0)
    assert text.index("**ULTRA RARE**") < text.index("Foggy Cat #1")
    assert text.index("Foggy Cat #1") < text.index("Toot #1")


# ---
# Packs
# ---


async def test_a_pack_costs_coins_and_prints_its_cards(
    bot: app.WispBot, guild: MagicMock, pulls: list[list[ViiBee]], house: AsyncMock
) -> None:
    await bot.players.add_points(GUILD_ID, USER_ID, CARD_PACK_COST + 5)
    pulls.append([LANG, LANG, TOOT])
    interaction = make_interaction(bot, guild)
    await viibeez.open_pack(interaction)
    assert await balance(bot) == 5
    assert await held(bot) == ["Lang #1", "Lang #2", "Toot #1"]
    interaction.edit_original_response.assert_awaited_once()
    (sent,) = interaction.followup.send.await_args_list
    assert sent.args[0] == "♪ You opened a pack: Lang #1, Lang #2, Toot #1 (rare!)"
    assert [file.filename for file in sent.kwargs["files"]] == [
        "lang.jpg",
        "lang.jpg",
        "toot.jpg",
    ]
    (rare,) = house.await_args_list
    assert rare.args[2] == f"♪ <@{USER_ID}> pulled a rare ViiBeeZ card: Toot #1!"
    assert rare.kwargs["image"] == card_art(TOOT)


async def test_a_pack_short_of_coins_takes_nothing(
    bot: app.WispBot, guild: MagicMock, pulls: list[list[ViiBee]], house: AsyncMock
) -> None:
    await bot.players.add_points(GUILD_ID, USER_ID, CARD_PACK_COST - 1)
    pulls.append([LANG, LANG, TOOT])
    interaction = make_interaction(bot, guild)
    await viibeez.open_pack(interaction)
    assert await balance(bot) == CARD_PACK_COST - 1
    assert await held(bot) == []
    assert private_texts(interaction) == [
        f"♪ A pack costs {CARD_PACK_COST} WC and you have {CARD_PACK_COST - 1}."
    ]
    house.assert_not_awaited()


# ---
# Showing a card off
# ---


async def test_a_member_shows_off_only_their_own_card(
    bot: app.WispBot, guild: MagicMock
) -> None:
    now = discord.utils.utcnow()
    mine = await bot.viibeez.give(GUILD_ID, USER_ID, "toot", now)
    theirs = await bot.viibeez.give(GUILD_ID, OTHER_ID, "lang", now)
    interaction = make_interaction(bot, guild)
    await viibeez.show_card(interaction, str(mine.id))
    shown = interaction.response.send_message.await_args
    assert shown.args[0] == f"♪ <@{USER_ID}> shows off Toot #1."
    assert shown.kwargs["file"].filename == "toot.jpg"
    assert shown.kwargs["allowed_mentions"].to_dict() == NO_PING

    refused = make_interaction(bot, guild)
    await viibeez.show_card(refused, str(theirs.id))
    refused.response.send_message.assert_awaited_once_with(
        viibeez._NO_CARD, ephemeral=True
    )


# ---
# Trading
# ---


async def offer(bot: app.WispBot, guild: MagicMock) -> tuple[Copy, Copy, int]:
    now = discord.utils.utcnow()
    mine = await bot.viibeez.give(GUILD_ID, USER_ID, "toot", now)
    theirs = await bot.viibeez.give(GUILD_ID, OTHER_ID, "lang", now)
    interaction = make_interaction(bot, guild)
    await viibeez.offer_trade(
        interaction, member(OTHER_ID), str(mine.id), str(theirs.id)
    )
    assert private_texts(interaction) == [
        "♪ Your offer is up in https://discord.com/channels/100/20/9"
    ]
    return mine, theirs, 1


async def test_an_offer_is_posted_in_the_house_pinging_who_was_asked(
    bot: app.WispBot, guild: MagicMock, house: AsyncMock
) -> None:
    await offer(bot, guild)
    (posted,) = house.await_args_list
    assert posted.args[2] == (
        f"♪ <@{OTHER_ID}>, <@{USER_ID}> wants to trade you **Toot #1** "
        "for your **Lang #1**."
    )
    assert posted.kwargs["ping"] == OTHER_ID
    accept, decline = posted.kwargs["view"].children
    assert isinstance(accept, TradeButton) and accept.accept
    assert isinstance(decline, TradeButton) and not decline.accept


async def test_accepting_swaps_the_cards(bot: app.WispBot, guild: MagicMock) -> None:
    _, _, trade_id = await offer(bot, guild)
    pressed = make_interaction(bot, guild, OTHER_ID)
    await viibeez.answer_trade(pressed, trade_id, accept=True)
    assert await held(bot) == ["Lang #1"]
    assert await held(bot, OTHER_ID) == ["Toot #1"]
    edited = pressed.edit_original_response.await_args.kwargs
    assert edited["content"] == (
        f"♪ Traded! <@{USER_ID}> and <@{OTHER_ID}> swapped Toot #1 for Lang #1."
    )
    assert edited["view"] is None
    assert edited["allowed_mentions"].to_dict() == NO_PING
    trade = await bot.viibeez.trade(GUILD_ID, trade_id)
    assert trade is not None and trade.outcome is Outcome.DONE

    late = make_interaction(bot, guild, OTHER_ID)
    await viibeez.answer_trade(late, trade_id, accept=True)
    assert private_texts(late) == [viibeez._OVER]


async def test_only_the_member_asked_can_accept(
    bot: app.WispBot, guild: MagicMock
) -> None:
    _, _, trade_id = await offer(bot, guild)
    own = make_interaction(bot, guild, USER_ID)
    await viibeez.answer_trade(own, trade_id, accept=True)
    assert private_texts(own) == [viibeez._NOT_FOR_YOU]
    stranger = make_interaction(bot, guild, 3)
    await viibeez.answer_trade(stranger, trade_id, accept=False)
    assert private_texts(stranger) == [viibeez._NOT_IN_IT]
    assert await held(bot) == ["Toot #1"]


async def test_either_member_can_decline(bot: app.WispBot, guild: MagicMock) -> None:
    _, _, trade_id = await offer(bot, guild)
    pressed = make_interaction(bot, guild, USER_ID)
    await viibeez.answer_trade(pressed, trade_id, accept=False)
    assert await held(bot) == ["Toot #1"]
    text = pressed.edit_original_response.await_args.kwargs["content"]
    assert text.startswith("♪ No trade:")


async def test_an_offer_whose_card_moved_is_off(
    bot: app.WispBot, guild: MagicMock
) -> None:
    mine, theirs, trade_id = await offer(bot, guild)
    trade = await bot.viibeez.trade(GUILD_ID, trade_id)
    assert trade is not None
    again = await bot.viibeez.offer(
        GUILD_ID, USER_ID, OTHER_ID, mine.id, theirs.id, trade.made_at
    )
    first = make_interaction(bot, guild, OTHER_ID)
    await viibeez.answer_trade(first, again, accept=True)
    pressed = make_interaction(bot, guild, OTHER_ID)
    await viibeez.answer_trade(pressed, trade_id, accept=True)
    text = pressed.edit_original_response.await_args.kwargs["content"]
    assert "This trade is off" in text
    assert await held(bot) == ["Lang #1"]


async def test_an_offer_needs_cards_each_member_holds(
    bot: app.WispBot, guild: MagicMock, house: AsyncMock
) -> None:
    now = discord.utils.utcnow()
    mine = await bot.viibeez.give(GUILD_ID, USER_ID, "toot", now)
    theirs = await bot.viibeez.give(GUILD_ID, OTHER_ID, "lang", now)
    cases = [
        (member(USER_ID), str(mine.id), str(theirs.id), viibeez._NOT_YOURSELF),
        (member(OTHER_ID), str(theirs.id), str(theirs.id), viibeez._NO_CARD),
        (member(OTHER_ID), str(mine.id), str(mine.id), viibeez._NOT_THEIRS),
        (member(OTHER_ID), "toot", str(theirs.id), viibeez._NO_CARD),
    ]
    for other, give, want, refusal in cases:
        interaction = make_interaction(bot, guild)
        await viibeez.offer_trade(interaction, other, give, want)
        assert private_texts(interaction) == [refusal]
    house.assert_not_awaited()


async def test_a_finished_trade_never_swaps_again(
    bot: app.WispBot, guild: MagicMock
) -> None:
    _, _, trade_id = await offer(bot, guild)
    trade = await bot.viibeez.trade(GUILD_ID, trade_id)
    assert trade is not None
    now = discord.utils.utcnow()
    assert await bot.viibeez.complete(GUILD_ID, trade, now) is True
    assert await held(bot) == ["Lang #1"]
    assert await bot.viibeez.complete(GUILD_ID, trade, now) is False
    assert await held(bot) == ["Lang #1"]
    done = await bot.viibeez.trade(GUILD_ID, trade_id)
    assert done is not None and done.outcome is Outcome.DONE


def test_the_trade_button_comes_back_after_a_restart() -> None:
    button = TradeButton("decline", 42)
    assert button.item.custom_id == "wisp:trade:decline:42"
    match = viibeez._TRADE_TEMPLATE.fullmatch(button.item.custom_id)
    assert match is not None and match["trade"] == "42"


def test_commons_rares_and_ultras_cover_every_card() -> None:
    assert len(COMMONS) + len(RARES) + len(ULTRAS) == len(VIIBEEZ)


# ---
# WiSP collects too
# ---

WISP_ID = 999


def test_wisp_swaps_are_fair() -> None:
    copies = [
        Copy(1, "lang", 1, WISP_ID),
        Copy(2, "toot", 1, WISP_ID),
        Copy(3, "spock", 1, USER_ID),
        Copy(4, "lemon", 1, USER_ID),
        Copy(5, "lang", 2, OTHER_ID),
    ]
    swaps = {(give.card, want.card) for give, want in wisp_swaps(copies, WISP_ID)}
    # Common for common, rare for rare, never a card he has or they have.
    assert swaps == {("lang", "spock"), ("toot", "lemon")}


async def test_wisp_opens_a_pack_a_week_and_offers_a_trade_a_day(
    bot: app.WispBot, pulls: list[list[ViiBee]], house: AsyncMock
) -> None:
    now = discord.utils.utcnow()
    await bot.viibeez.give(GUILD_ID, USER_ID, "spock", now)
    pulls.append([VIIBEE_BY_KEY["lang"]])
    await wisp_plays(bot, GUILD_ID, WISP_ID, now, random.Random(1))
    assert [copy_name(c) for c in await bot.viibeez.of(GUILD_ID, WISP_ID)] == [
        "Lang #1"
    ]
    house.assert_awaited_once()
    call = house.await_args
    assert call is not None
    text = call.args[2]
    assert text == wisp_offer_text(
        USER_ID, Copy(0, "lang", 1, WISP_ID), Copy(0, "spock", 1, USER_ID)
    )
    assert call.kwargs["ping"] == USER_ID

    # Not due again an hour later: no pack, no offer.
    later = now + CARD_WISP_OFFER_EVERY / 24
    await wisp_plays(bot, GUILD_ID, WISP_ID, later, random.Random(1))
    assert house.await_count == 1
    assert len(await bot.viibeez.of(GUILD_ID, WISP_ID)) == 1

    # A week on: a new pack, and the old open offer is called off.
    pulls.append([VIIBEE_BY_KEY["nix"]])
    week = now + CARD_WISP_PACK_EVERY
    await wisp_plays(bot, GUILD_ID, WISP_ID, week, random.Random(1))
    assert len(await bot.viibeez.of(GUILD_ID, WISP_ID)) == 2
    assert house.await_count == 2
    first = await bot.viibeez.trade(GUILD_ID, 1)
    assert first is not None and first.outcome is Outcome.GONE


async def test_accepting_wisps_offer_swaps_the_cards(
    bot: app.WispBot, guild: MagicMock, pulls: list[list[ViiBee]]
) -> None:
    now = discord.utils.utcnow()
    await bot.viibeez.give(GUILD_ID, USER_ID, "spock", now)
    pulls.append([VIIBEE_BY_KEY["lang"]])
    await wisp_plays(bot, GUILD_ID, WISP_ID, now, random.Random(1))
    pressed = make_interaction(bot, guild, USER_ID)
    await viibeez.answer_trade(pressed, 1, accept=True)
    assert await held(bot) == ["Lang #1"]
    assert [copy_name(c) for c in await bot.viibeez.of(GUILD_ID, WISP_ID)] == [
        "Spock #1"
    ]


async def test_wisps_pack_day_does_not_move_when_he_trades(
    bot: app.WispBot, guild: MagicMock, pulls: list[list[ViiBee]]
) -> None:
    now = discord.utils.utcnow()
    pulls.append([VIIBEE_BY_KEY["lang"]])
    await wisp_plays(bot, GUILD_ID, WISP_ID, now, random.Random(1))

    # He swaps his only pulled card for one printed three days later.
    swapped = now + timedelta(days=3)
    await bot.viibeez.give(GUILD_ID, USER_ID, "spock", swapped)
    await wisp_plays(bot, GUILD_ID, WISP_ID, swapped, random.Random(1))
    await viibeez.answer_trade(make_interaction(bot, guild, USER_ID), 1, accept=True)
    assert await held(bot, WISP_ID) == ["Spock #1"]

    pulls.append([VIIBEE_BY_KEY["nix"]])
    week = now + CARD_WISP_PACK_EVERY
    await wisp_plays(bot, GUILD_ID, WISP_ID, week - timedelta(hours=1), random.Random())
    assert await held(bot, WISP_ID) == ["Spock #1"]
    await wisp_plays(bot, GUILD_ID, WISP_ID, week, random.Random())
    assert await held(bot, WISP_ID) == ["Nix #1", "Spock #1"]


async def test_a_frozen_wisp_does_not_collect(
    bot: app.WispBot, pulls: list[list[ViiBee]], house: AsyncMock
) -> None:
    await bot.settings.update(GUILD_ID, frozen=True)
    await wisp_plays(bot, GUILD_ID, WISP_ID, discord.utils.utcnow(), random.Random())
    assert await bot.viibeez.of(GUILD_ID, WISP_ID) == []
    house.assert_not_awaited()


async def test_collecting_goes_on_after_the_database_was_down(
    bot: app.WispBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(viibeez, "CARD_WISP_CHECK_EVERY", timedelta(0))
    monkeypatch.setattr(bot, "wait_until_ready", AsyncMock())
    reported = AsyncMock()
    monkeypatch.setattr(bot, "report_error_everywhere", reported)
    down = pymysql.err.OperationalError(2003, "down")
    cog = viibeez.WispCollects(bot)
    run = AsyncMock(side_effect=[down, None])
    monkeypatch.setattr(cog, "run", run)

    await cog.cog_load()
    await asyncio.sleep(0.1)
    running = cog.collect_loop.is_running()
    await cog.cog_unload()
    await asyncio.sleep(0)

    reported.assert_awaited_once_with("WiSP's ViiBeeZ", down)
    assert run.await_count == 2
    assert running
