"""ViiBeeZ: collecting and trading the cards of WiSP's favorite creators.

WiSP collects too: a free pack every CARD_WISP_PACK_EVERY, and every
CARD_WISP_OFFER_EVERY he offers one member a same-rarity swap for a card he
lacks, in the House, with the same Accept and Decline buttons.

The ViiBeeZ button in `/wisp menu` (or `/wisp cards`) opens the member's
binder, only to them. The first time, WiSP hands them a free common card. A
pack costs CARD_PACK_COST wisp coins and holds CARDS_PER_PACK random cards;
doubles happen, and are what members trade. Every copy is printed with its
own number ("Toot #3"), so only WiSP's records say who owns it: `/wisp card`
shows one off where the member is, and `/wisp trade` offers one card for
another member's card in the House, which only that member can accept. A
rare pull is announced in the House. Cards belong to the member for good,
across every life.
"""

import asyncio
import random
import re
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import discord
import pymysql
from discord import app_commands
from discord.ext import commands, tasks

from cogs.announce import post_in_house
from cogs.assets import ASSETS_DIR
from cogs.groups import require_guild, wisp
from cogs.menus import Lasting, page_id
from cogs.one_header import one_header
from cogs.players import (
    Refusal,
    bot_of,
    check_member,
    press,
    report_failure,
    say_privately,
)
from db.viibeez import Copy, Outcome, Trade
from wisp.rules import (
    CARD_PACK_COST,
    CARD_WISP_CHECK_EVERY,
    CARD_WISP_OFFER_EVERY,
    CARD_WISP_PACK_EVERY,
    CARDS_PER_PACK,
)
from wisp.text import LAYOUT_TEXT_LIMIT, fit, frame_of, with_emoji
from wisp.viibeez import VIIBEE_BY_KEY, VIIBEEZ, ViiBee, pull, starter
from wisp.voice import COIN_EMOJI, MINI_COIN_EMOJI

if TYPE_CHECKING:
    from app import WispBot

VIIBEEZ_ART: Final = ASSETS_DIR / "viibeez"
_NO_PING: Final = discord.AllowedMentions.none()
_CARDS_ID: Final = "wisp:cards"
_TRADE_TEMPLATE: Final = re.compile(
    r"wisp:trade:(?P<answer>accept|decline):(?P<trade>\d+)"
)
_BINDER_CONTEXT: Final = "the ViiBeeZ binder"
_COLLECT_CONTEXT: Final = "WiSP's ViiBeeZ"
_TITLE: Final = "ViiBeeZ"
_BANNED: Final = "♪ WiSP is keeping his ViiBeeZ to himself around you right now."
_NO_CARD: Final = "♪ That isn't one of your cards. Pick one from the list."
_NOT_THEIRS: Final = "♪ That isn't one of their cards. Pick one from the list."
_NOT_YOURSELF: Final = "♪ You can't trade with yourself."
_NOT_A_BOT: Final = "♪ Bots don't collect ViiBeeZ."
_NOT_FOR_YOU: Final = "♪ That trade isn't yours to accept."
_NOT_IN_IT: Final = "♪ That trade isn't yours."
_OVER: Final = "♪ That trade is already over."
_NO_HOUSE: Final = "♪ I couldn't post your offer in WiSP's House. Try again later."
_RNG: Final = random.Random()


def card_art(card: ViiBee) -> Path:
    """Where the card's picture is on disk."""
    return VIIBEEZ_ART / f"{card.key}.jpg"


def copy_name(copy: Copy) -> str:
    """A copy as members read it: "Toot #3"."""
    return f"{VIIBEE_BY_KEY[copy.card].name} #{copy.print_no}"


def _is_rare(copy: Copy) -> bool:
    return VIIBEE_BY_KEY[copy.card].rare


def _is_ultra(copy: Copy) -> bool:
    return VIIBEE_BY_KEY[copy.card].ultra


def _is_special(copy: Copy) -> bool:
    """Rare or ultra rare: announced in the House and listed first."""
    return _is_rare(copy) or _is_ultra(copy)


def _tag(copy: Copy) -> str:
    """A pulled copy's name, marked when it is rare or ultra rare."""
    if _is_ultra(copy):
        return f"{copy_name(copy)} (ULTRA RARE!)"
    if _is_rare(copy):
        return f"{copy_name(copy)} (rare!)"
    return copy_name(copy)


# ---
# The binder
# ---


def _card_lines(copies: Sequence[Copy]) -> list[str]:
    """One line per card held, A to Z: its name, then each copy's number.

    A double reads "Lang x2 ・ #3, #17".
    """
    numbers: dict[str, list[int]] = {}
    for copy in copies:
        numbers.setdefault(copy.card, []).append(copy.print_no)
    lines = []
    for key in sorted(numbers, key=lambda key: VIIBEE_BY_KEY[key].name.lower()):
        held = numbers[key]
        prints = ", ".join(f"#{number}" for number in sorted(held))
        name = VIIBEE_BY_KEY[key].name
        lines.append(
            f"{name} x{len(held)} ・ {prints}" if len(held) > 1 else f"{name} {prints}"
        )
    return lines


def binder_text(
    bot: "WispBot", user_id: int, copies: Sequence[Copy], balance: int
) -> str:
    """The member's binder: how many cards, their wisp coins, then the ultra
    rares, the rares and the rest, each with its numbers. Cards that do not fit
    are left off the end.
    """
    frame = frame_of(bot.emoji)
    ultras = [copy for copy in copies if _is_ultra(copy)]
    rares = [copy for copy in copies if _is_rare(copy)]
    commons = [copy for copy in copies if not _is_special(copy)]
    held = len({copy.card for copy in copies})
    coins = with_emoji(bot.emoji(COIN_EMOJI), str(balance))
    price = with_emoji(bot.emoji(MINI_COIN_EMOJI), f"{CARD_PACK_COST} WC")
    head = [
        frame.title(_TITLE),
        frame.note(f"<@{user_id}> binder"),
        frame.note(f"{held} of {len(VIIBEEZ)} cards ・ {len(copies)} in all"),
        frame.note(f"wisp coins: {coins}"),
        frame.note(f"A pack is {CARDS_PER_PACK} cards for {price}."),
        frame.note("Show one off with /wisp card. Swap one with /wisp trade."),
    ]
    ultra_lines = [frame.item(line) for line in _card_lines(ultras)]
    rare_lines = [frame.item(line) for line in _card_lines(rares)]
    common_lines = [frame.item(line) for line in _card_lines(commons)]
    nothing = [frame.item("none yet")]
    body = [
        *([frame.heading("Ultra rare", 2), *ultra_lines] if ultra_lines else []),
        frame.heading("Rare", 0),
        *(rare_lines or nothing),
        frame.heading("Cards", 1),
        *(common_lines or nothing),
    ]
    return fit(head, body, [frame.footer], LAYOUT_TEXT_LIMIT)


class BinderLayout(Lasting, discord.ui.LayoutView):
    """The member's binder as one private Components V2 message.

    Its text, then the Open a pack button. A failure is reported as the
    binder. It never times out; see `cogs.menus` for a press after a restart.
    """

    def __init__(self, text: str) -> None:
        super().__init__(timeout=None)
        self.add_item(discord.ui.TextDisplay(text))
        self.add_item(discord.ui.ActionRow(PackButton()))
        one_header(self)

    async def on_error(
        self,
        interaction: discord.Interaction,
        error: Exception,
        item: discord.ui.Item[Any],
    ) -> None:
        """Report a failure and tell the member."""
        await report_failure(interaction, _BINDER_CONTEXT, error)


async def _binder(bot: "WispBot", guild_id: int, user_id: int) -> BinderLayout:
    copies = await bot.viibeez.of(guild_id, user_id)
    player = await bot.players.get(guild_id, user_id)
    return BinderLayout(binder_text(bot, user_id, copies, player.balance))


async def _send_cards(
    interaction: discord.Interaction, text: str, cards: Sequence[ViiBee]
) -> None:
    """Send the member `text` with each card's picture, only to them."""
    files = [discord.File(card_art(card)) for card in cards]
    try:
        await interaction.followup.send(
            text, files=files, ephemeral=True, allowed_mentions=_NO_PING
        )
    finally:
        for file in files:
            file.close()


async def open_binder(interaction: discord.Interaction) -> None:
    """Show the member their binder, giving their free first card the first time."""
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    user = interaction.user
    await interaction.response.defer(ephemeral=True, thinking=True)
    now = discord.utils.utcnow()
    player = await bot.players.get(guild_id, user.id)
    if player.is_banned(now):
        await say_privately(interaction, _BANNED)
        return
    first: Copy | None = None
    async with bot.guild_lock(guild_id):
        if await bot.viibeez.claim_starter(guild_id, user.id, now):
            first = await bot.viibeez.give(guild_id, user.id, starter(_RNG).key, now)
    await interaction.followup.send(
        view=await _binder(bot, guild_id, user.id),
        ephemeral=True,
        allowed_mentions=_NO_PING,
    )
    if first is not None:
        await _send_cards(
            interaction,
            f"♪ WiSP gave you your first ViiBeeZ card: {copy_name(first)}!",
            [VIIBEE_BY_KEY[first.card]],
        )


# ---
# Packs
# ---


async def _buy_pack(
    bot: "WispBot",
    guild_id: int,
    member: discord.User | discord.Member,
    now: datetime,
) -> list[Copy]:
    """Sell the member a pack and print its cards. Call under the guild lock.

    Raises:
        Refusal: The member is banned or cannot feed WiSP, or is short of wisp
            coins. Nothing is spent then.
    """
    player = await check_member(bot, guild_id, member, now)
    if not await bot.players.spend(guild_id, member.id, CARD_PACK_COST):
        price = with_emoji(bot.emoji(MINI_COIN_EMOJI), f"{CARD_PACK_COST} WC")
        raise Refusal(f"♪ A pack costs {price} and you have {player.balance}.")
    return [
        await bot.viibeez.give(guild_id, member.id, card.key, now)
        for card in pull(_RNG)
    ]


def rare_text(member_id: int, copy: Copy) -> str:
    """WiSP's House post for a rare or ultra rare pull."""
    if _is_ultra(copy):
        return (
            f"♪ <@{member_id}> pulled an ULTRA RARE ViiBeeZ card: "
            f"{copy_name(copy)}! There's nothing else like it!"
        )
    return f"♪ <@{member_id}> pulled a rare ViiBeeZ card: {copy_name(copy)}!"


async def open_pack(interaction: discord.Interaction) -> None:
    """Buy a pack from the binder, show it in place, then send the cards.

    Each rare or ultra rare pulled is announced in the House with its picture,
    pinging nobody.
    """
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    user = interaction.user
    await interaction.response.defer()
    try:
        async with bot.guild_lock(guild_id):
            pulled = await _buy_pack(bot, guild_id, user, discord.utils.utcnow())
    except Refusal as refusal:
        await say_privately(interaction, str(refusal))
        return
    await interaction.edit_original_response(
        view=await _binder(bot, guild_id, user.id), allowed_mentions=_NO_PING
    )
    names = ", ".join(_tag(copy) for copy in pulled)
    await _send_cards(
        interaction,
        f"♪ You opened a pack: {names}",
        [VIIBEE_BY_KEY[copy.card] for copy in pulled],
    )
    for copy in pulled:
        if _is_special(copy):
            await post_in_house(
                bot,
                guild_id,
                rare_text(user.id, copy),
                image=card_art(VIIBEE_BY_KEY[copy.card]),
            )


class PackButton(discord.ui.Button[Any]):
    """The binder's Open a pack button."""

    def __init__(self) -> None:
        super().__init__(
            label=f"Open a pack ({CARD_PACK_COST} WC)",
            style=discord.ButtonStyle.primary,
            custom_id=page_id("viibeezpack"),
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        """Buy and open a pack for the member."""
        await open_pack(interaction)


# ---
# Choosing a card
# ---


def card_choices(copies: Sequence[Copy], typed: str) -> list[app_commands.Choice[str]]:
    """Up to 25 of `copies` whose name holds `typed`, as "Toot #3" choices.

    Ultra rares come first, then rares, then A to Z, then by number.
    """
    wanted = typed.strip().lower()
    matching = [copy for copy in copies if wanted in copy_name(copy).lower()]
    matching.sort(
        key=lambda copy: (
            not _is_ultra(copy),
            not _is_rare(copy),
            VIIBEE_BY_KEY[copy.card].name.lower(),
            copy.print_no,
        )
    )
    return [
        app_commands.Choice(name=copy_name(copy), value=str(copy.id))
        for copy in matching[:25]
    ]


async def _own_choices(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    return card_choices(await bot.viibeez.of(guild_id, interaction.user.id), current)


async def _their_choices(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    member = getattr(interaction.namespace, "member", None)
    if member is None:
        return []
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    return card_choices(await bot.viibeez.of(guild_id, member.id), current)


async def _held(
    bot: "WispBot", guild_id: int, owner_id: int, chosen: str
) -> Copy | None:
    """The copy `chosen` names when `owner_id` holds it, else None."""
    if not chosen.isdigit():
        return None
    copy = await bot.viibeez.get(guild_id, int(chosen))
    if copy is None or copy.owner_id != owner_id:
        return None
    return copy


# ---
# Showing a card off
# ---


@wisp.command(name="card", description="Show off one of your ViiBeeZ cards.")
@app_commands.describe(card="The card to show")
@app_commands.autocomplete(card=_own_choices)
async def wisp_card(interaction: discord.Interaction["WispBot"], card: str) -> None:
    """Show off one of the member's cards."""
    await show_card(interaction, card)


async def show_card(interaction: discord.Interaction, card: str) -> None:
    """Post the member's `card` where they are, with its picture and number."""
    guild_id = require_guild(interaction)
    copy = await _held(bot_of(interaction), guild_id, interaction.user.id, card)
    if copy is None:
        await interaction.response.send_message(_NO_CARD, ephemeral=True)
        return
    picture = discord.File(card_art(VIIBEE_BY_KEY[copy.card]))
    try:
        await interaction.response.send_message(
            f"♪ <@{interaction.user.id}> shows off {copy_name(copy)}.",
            file=picture,
            allowed_mentions=_NO_PING,
        )
    finally:
        picture.close()


@wisp.command(name="cards", description="Open your ViiBeeZ binder.")
async def wisp_cards(interaction: discord.Interaction["WispBot"]) -> None:
    """Open the member's binder, as the ViiBeeZ button does."""
    await open_binder(interaction)


# ---
# Trading
# ---


def offer_text(trade: Trade, give: Copy, want: Copy) -> str:
    """The House post of an offer, which pings the member asked."""
    return (
        f"♪ <@{trade.to_id}>, <@{trade.from_id}> wants to trade you "
        f"**{copy_name(give)}** for your **{copy_name(want)}**."
    )


def offer_view(trade_id: int) -> discord.ui.View:
    """The Accept and Decline buttons under an offer."""
    view = discord.ui.View(timeout=None)
    view.add_item(TradeButton("accept", trade_id))
    view.add_item(TradeButton("decline", trade_id))
    return view


@wisp.command(name="trade", description="Offer one of your ViiBeeZ for someone's card.")
@app_commands.describe(
    member="Who to trade with",
    give="Your card to give",
    want="Their card you want",
)
@app_commands.autocomplete(give=_own_choices, want=_their_choices)
async def wisp_trade(
    interaction: discord.Interaction["WispBot"],
    member: discord.Member,
    give: str,
    want: str,
) -> None:
    """Offer one of the member's cards for one of `member`'s."""
    await offer_trade(interaction, member, give, want)


async def offer_trade(
    interaction: discord.Interaction, member: discord.Member, give: str, want: str
) -> None:
    """Post a card-for-card offer in the House for `member` to accept or decline."""
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    user = interaction.user
    await interaction.response.defer(ephemeral=True, thinking=True)
    if member.bot:
        await say_privately(interaction, _NOT_A_BOT)
        return
    if member.id == user.id:
        await say_privately(interaction, _NOT_YOURSELF)
        return
    if (await bot.players.get(guild_id, user.id)).is_banned(discord.utils.utcnow()):
        await say_privately(interaction, _BANNED)
        return
    mine = await _held(bot, guild_id, user.id, give)
    if mine is None:
        await say_privately(interaction, _NO_CARD)
        return
    theirs = await _held(bot, guild_id, member.id, want)
    if theirs is None:
        await say_privately(interaction, _NOT_THEIRS)
        return
    now = discord.utils.utcnow()
    trade_id = await bot.viibeez.offer(
        guild_id, user.id, member.id, mine.id, theirs.id, now
    )
    trade = Trade(trade_id, user.id, member.id, mine.id, theirs.id, now, None)
    posted = await post_in_house(
        bot,
        guild_id,
        offer_text(trade, mine, theirs),
        view=offer_view(trade_id),
        ping=member.id,
    )
    if posted is None:
        await bot.viibeez.settle(guild_id, trade_id, Outcome.FAILED, now)
        await say_privately(interaction, _NO_HOUSE)
        return
    await say_privately(interaction, f"♪ Your offer is up in {posted.jump_url}")


async def answer_trade(
    interaction: discord.Interaction, trade_id: int, accept: bool
) -> None:
    """Settle an offer from its button, and say how it ended on the offer itself.

    Only the member asked can accept; either member can decline, which also
    takes the offer back. An offer whose cards have moved since is called off.
    """
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    user_id = interaction.user.id
    await interaction.response.defer()
    async with bot.guild_lock(guild_id):
        trade = await bot.viibeez.trade(guild_id, trade_id)
        if trade is None or trade.outcome is not None:
            text = None
            refusal = _OVER
        elif user_id not in (trade.from_id, trade.to_id):
            text = None
            refusal = _NOT_IN_IT
        elif accept and user_id != trade.to_id:
            text = None
            refusal = _NOT_FOR_YOU
        else:
            refusal = None
            text = await _settle(bot, guild_id, trade, accept)
    if refusal is not None:
        await say_privately(interaction, refusal)
        return
    await interaction.edit_original_response(
        content=text, view=None, allowed_mentions=_NO_PING
    )


async def _settle(bot: "WispBot", guild_id: int, trade: Trade, accept: bool) -> str:
    """End the open `trade` and return its offer's new text. Under the guild lock."""
    now = discord.utils.utcnow()
    give = await bot.viibeez.get(guild_id, trade.give_id)
    want = await bot.viibeez.get(guild_id, trade.want_id)
    names = (
        f"{copy_name(give)} for {copy_name(want)}"
        if give is not None and want is not None
        else "those cards"
    )
    if not accept:
        await bot.viibeez.settle(guild_id, trade.id, Outcome.DECLINED, now)
        return f"♪ No trade: <@{trade.from_id}> and <@{trade.to_id}> kept {names}."
    if not await bot.viibeez.complete(guild_id, trade, now):
        await bot.viibeez.settle(guild_id, trade.id, Outcome.GONE, now)
        return f"♪ This trade is off: {names} changed hands since it was offered."
    return f"♪ Traded! <@{trade.from_id}> and <@{trade.to_id}> swapped {names}."


class TradeButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=_TRADE_TEMPLATE,
):
    """Accept or Decline under a trade offer in the House.

    The offer's id is in its custom id, so it keeps working after a restart.
    """

    def __init__(self, answer: str, trade_id: int) -> None:
        accept = answer == "accept"
        super().__init__(
            discord.ui.Button(
                label="Accept" if accept else "Decline",
                style=(
                    discord.ButtonStyle.success
                    if accept
                    else discord.ButtonStyle.secondary
                ),
                custom_id=f"wisp:trade:{answer}:{trade_id}",
            )
        )
        self.accept = accept
        self.trade_id = trade_id

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "TradeButton":
        """Rebuild the button a press reached."""
        return cls(match["answer"], int(match["trade"]))

    async def callback(self, interaction: discord.Interaction) -> None:
        """Accept or decline the offer for whoever pressed it."""

        async def answer(pressed: discord.Interaction) -> None:
            await answer_trade(pressed, self.trade_id, self.accept)

        await press(interaction, "a ViiBeeZ trade button", answer)


# ---
# The menu button
# ---


class ViiBeeZButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(_CARDS_ID),
):
    """The ViiBeeZ button in `/wisp menu`, which opens the presser's binder.

    Its custom id is fixed, so the button keeps working after the bot restarts.
    """

    def __init__(self) -> None:
        super().__init__(
            discord.ui.Button(
                label="ViiBeeZ",
                style=discord.ButtonStyle.primary,
                custom_id=_CARDS_ID,
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "ViiBeeZButton":
        """Rebuild the button after a restart."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Open the presser's binder privately."""
        await press(interaction, "the ViiBeeZ button", open_binder)


# ---
# WiSP collects too
# ---


def _tier(copy: Copy) -> int:
    """0 common, 1 rare, 2 ultra rare: WiSP only swaps within a tier."""
    return 2 if _is_ultra(copy) else 1 if _is_rare(copy) else 0


def wisp_swaps(copies: Sequence[Copy], wisp_id: int) -> list[tuple[Copy, Copy]]:
    """Every fair swap WiSP could offer, as (his copy, the member's copy).

    He asks only for a card he lacks, and gives one of the same rarity that the
    member lacks, so nobody is short-changed and nobody gets a double.
    """
    held: dict[int, set[str]] = {}
    for copy in copies:
        held.setdefault(copy.owner_id, set()).add(copy.card)
    mine = [copy for copy in copies if copy.owner_id == wisp_id]
    wanted = held.get(wisp_id, set())
    return [
        (give, want)
        for want in copies
        if want.owner_id != wisp_id and want.card not in wanted
        for give in mine
        if _tier(give) == _tier(want) and give.card not in held[want.owner_id]
    ]


def wisp_offer_text(member_id: int, give: Copy, want: Copy) -> str:
    """WiSP's own offer in the House, pinging the member he asks."""
    return (
        f"♪ <@{member_id}>, I'll trade you my **{copy_name(give)}** "
        f"for your **{copy_name(want)}**! Deal?"
    )


async def wisp_plays(
    bot: "WispBot", guild_id: int, wisp_id: int, now: datetime, rng: random.Random
) -> None:
    """Open WiSP's weekly pack and make his daily offer when either is due.

    Nothing happens while he is frozen. A new offer calls off his last one if
    it is still open, and one the House could not show is marked failed.
    """
    if (await bot.settings.get(guild_id)).frozen:
        return
    async with bot.guild_lock(guild_id):
        week_ago = now - CARD_WISP_PACK_EVERY
        if not await bot.viibeez.printed_for_since(guild_id, wisp_id, week_ago):
            for card in pull(rng):
                await bot.viibeez.give(guild_id, wisp_id, card.key, now)
        made = await bot.viibeez.last_offer_from(guild_id, wisp_id)
        if made is not None and now - made < CARD_WISP_OFFER_EVERY:
            return
        swaps = wisp_swaps(await bot.viibeez.every(guild_id), wisp_id)
        rng.shuffle(swaps)
        for give, want in swaps:
            if not (await bot.players.get(guild_id, want.owner_id)).is_banned(now):
                break
        else:
            return
        await bot.viibeez.call_off_from(guild_id, wisp_id, now)
        trade_id = await bot.viibeez.offer(
            guild_id, wisp_id, want.owner_id, give.id, want.id, now
        )
    posted = await post_in_house(
        bot,
        guild_id,
        wisp_offer_text(want.owner_id, give, want),
        view=offer_view(trade_id),
        ping=want.owner_id,
    )
    if posted is None:
        await bot.viibeez.settle(guild_id, trade_id, Outcome.FAILED, now)


class WispCollects(commands.Cog):
    """Checks every CARD_WISP_CHECK_EVERY whether WiSP's pack or offer is due."""

    def __init__(self, bot: "WispBot") -> None:
        self.bot = bot
        self.rng = random.Random()

    async def cog_load(self) -> None:
        """Start looking."""
        self.collect_loop.start()

    async def cog_unload(self) -> None:
        """Stop looking."""
        self.collect_loop.cancel()

    @tasks.loop(seconds=CARD_WISP_CHECK_EVERY.total_seconds())
    async def collect_loop(self) -> None:
        await self.run(discord.utils.utcnow())

    @collect_loop.before_loop
    async def _before_collect_loop(self) -> None:
        await self.bot.wait_until_ready()

    @collect_loop.error
    async def _on_collect_loop_error(self, error: BaseException) -> None:
        await self.bot.report_error_everywhere(_COLLECT_CONTEXT, error)
        await asyncio.sleep(CARD_WISP_CHECK_EVERY.total_seconds())
        self.collect_loop.restart()

    async def run(self, now: datetime) -> None:
        """Let WiSP play on every server; one failing server never stops the rest."""
        if self.bot.user is None:
            return
        for guild_id in await self.bot.settings.guilds():
            if guild_id in self.bot.test_runs:
                continue
            try:
                await wisp_plays(self.bot, guild_id, self.bot.user.id, now, self.rng)
            except (pymysql.err.Error, discord.HTTPException) as error:
                await self.bot.report_error(
                    self.bot.get_guild(guild_id), _COLLECT_CONTEXT, error
                )


async def setup(bot: "WispBot") -> None:
    """Register the ViiBeeZ and trade buttons so they work after a restart, and
    let WiSP collect. The commands join the shared group on import.
    """
    bot.add_dynamic_items(ViiBeeZButton, TradeButton)
    await bot.add_cog(WispCollects(bot))
