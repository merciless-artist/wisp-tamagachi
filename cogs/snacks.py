"""The ViiBR Vault, Snack Packs and the Feed button: snacks and gifts for Wisp."""

import asyncio
import contextlib
import functools
import re
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import aiohttp
import discord

from cogs.announce import post_in_house, remember, say_in_house
from cogs.assets import ASSETS_DIR, moment_image
from cogs.badges import (
    badge_offers,
    badge_options,
    badge_pack_lines,
    badge_role,
    badge_section,
)
from cogs.channels import where_of
from cogs.conversation import PokeButton
from cogs.drawings import draw_for
from cogs.gifts import (
    announce_gift,
    gift_note,
    gift_options,
    gift_rng,
    give_gift,
    stage_lines,
    todays_gifts,
    wishes,
)
from cogs.groups import MENU, require_guild, wisp
from cogs.headers import send_framed
from cogs.magazines import (
    cover_art,
    magazine_options,
    magazine_pack_lines,
    magazine_section,
    magazines_owned,
    on_the_shelf,
)
from cogs.menus import ClosedMenu, ClosedPage, Lasting, menu_id, page_id
from cogs.one_header import one_header
from cogs.players import (
    EXPECTED_FAILURES,
    NOT_TAKING,
    Blocker,
    Refusal,
    bot_of,
    check_member,
    maybe_meet,
    member_blocker,
    no_wisp_text,
    press,
    refusal_text,
    report_failure,
    require_unfrozen,
    say_privately,
    too_poor_text,
)
from cogs.rooms import RoomError, open_room
from db.activity import InteractionKind
from db.keepsakes import Keepsake
from db.players import Player
from wisp.bond import (
    PickleStance,
    casual_bond_grant,
    meal_grant,
    tier_for,
)
from wisp.chores import is_napping
from wisp.gifts import Outcome
from wisp.life import (
    Life,
    Meter,
    Mood,
    Phase,
    add_growth,
    change_meter,
    cure_sniffles,
    has_sniffles,
    is_over,
    mood,
)
from wisp.lines import Moment
from wisp.rules import (
    BADGE_BY_KEY,
    BOND_PER_SNACK,
    DAILY_SNACK_CAP,
    FANCY_SNACK_COST,
    GIFT_BY_KEY,
    MAGAZINE_BY_KEY,
    MAGAZINE_COST,
    MEDICINE_COST,
    MEDICINE_EMOJI,
    MEDICINE_PICTURE,
    MEDICINE_POINTS,
    PAID_SNACKS,
    SNACK_BY_KEY,
    SNACKS,
    WELLBEING_PER_SNACK,
    Badge,
    Gift,
    Magazine,
    Snack,
)
from wisp.story import Entry, EntryKind
from wisp.text import (
    LAYOUT_TEXT_LIMIT,
    Frame,
    daily_reset,
    frame_of,
    meter_receipt,
    text_length,
    with_emoji,
)
from wisp.voice import COIN_EMOJI, MINI_COIN_EMOJI, DrawReason

if TYPE_CHECKING:
    from app import WispBot

_NO_PING: Final = discord.AllowedMentions.none()
_FEED_ID: Final = "wisp:feed"
_VAULT_ID: Final = "wisp:vault"
_SNACK_PACK_ID: Final = "wisp:snackpack"

_NO_SNACKS: Final = (
    f"♪ You have no snacks. Buy some at the Snack Bar: press ViiBR Vault in {MENU}."
)
_SINE_USED: Final = "♪ You've had today's free Sine Wave. A new one comes tomorrow."
_NO_WISP: Final = "♪ There's no Wisp to wear a badge for right now."
_NO_COLD: Final = "♪ Wisp doesn't have a cold right now."
_BADGE_NOT_READY: Final = (
    "♪ That badge isn't ready yet. Staff can set it up with !wisp setup."
)
_SHELF_EMPTY: Final = "♪ The magazines are gone from the shelf."
_NONE_YET: Final = "none yet"
_NOTHING_SAVED: Final = "nothing saved yet"
_VAULT_TITLE: Final = "ViiBR Vault"
_PACK_TITLE: Final = "Snack Pack"
_SNACK_BAR: Final = "Snack Bar"
_MERCH_TABLE: Final = "Merch Table"
_THIS_STAGE: Final = "This Stage"
_VAULT_CONTEXT: Final = "the ViiBR Vault menu"
_ROLE_REASON: Final = "Bought in the ViiBR Vault"
_ROLE_FAILURES: Final = (
    discord.HTTPException,
    aiohttp.ClientError,
    OSError,
    TimeoutError,
)

_FREE: Final = next(snack for snack in SNACKS if snack.cost == 0)
_MENU: Final = PAID_SNACKS
_PICKLES: Final = "pickles"
_MOMENTS: Final = {
    "spicywave": Moment.SPICY,
    "juicewave": Moment.JUICE,
    _PICKLES: Moment.PICKLE_HEDGE,
}
_CONTRARY: Final = {
    PickleStance.LOVE: (Moment.PICKLE_HATE, "eat_pickles_hate.gif"),
    PickleStance.HATE: (Moment.PICKLE_LOVE, "eat_pickles_love.gif"),
}

_SnackChoice = Callable[[discord.Interaction, Snack], Awaitable[None]]
_GiftChoice = Callable[[discord.Interaction, Gift], Awaitable[None]]
_BadgeChoice = Callable[[discord.Interaction, Badge], Awaitable[None]]
_MagazineChoice = Callable[[discord.Interaction, Magazine], Awaitable[None]]

# ---
# Shared pieces
# ---


def _wellbeing_gain() -> str:
    return f"wellbeing +{WELLBEING_PER_SNACK}"


def _coins(bot: "WispBot", text: str) -> str:
    """`text` after the small wisp coin, when it is uploaded."""
    return with_emoji(bot.emoji(MINI_COIN_EMOJI), text)


def _option(
    bot: "WispBot", snack: Snack, label: str, description: str
) -> discord.SelectOption:
    return discord.SelectOption(
        label=label,
        value=snack.key,
        description=description,
        emoji=bot.emojis_by_name.get(snack.emoji_name),
    )


async def _is_banned(bot: "WispBot", guild_id: int, user_id: int) -> bool:
    player = await bot.players.get(guild_id, user_id)
    return player.is_banned(discord.utils.utcnow())


async def _admit(interaction: discord.Interaction, *, feeding: bool = False) -> bool:
    """Acknowledge an interaction privately; False, after saying why, if turned away.

    Banned members are always turned away. When `feeding`, so are members who
    cannot feed Wisp.
    """
    await interaction.response.defer(ephemeral=True, thinking=True)
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    now = discord.utils.utcnow()
    if feeding:
        blocker = await member_blocker(bot, guild_id, interaction.user, now)
    else:
        banned = await _is_banned(bot, guild_id, interaction.user.id)
        blocker = Blocker.BANNED if banned else None
    if blocker is not None:
        await say_privately(interaction, await refusal_text(bot, guild_id, blocker))
        return False
    return True


class SnackSelect(discord.ui.Select[Any]):
    """A select of snacks that hands the chosen one to its handler."""

    def __init__(
        self,
        options: list[discord.SelectOption],
        placeholder: str,
        on_choice: _SnackChoice,
        slot: str,
    ) -> None:
        super().__init__(
            placeholder=placeholder, options=options, custom_id=menu_id(slot)
        )
        self._on_choice = on_choice

    async def callback(self, interaction: discord.Interaction) -> None:
        """Pass the chosen snack on."""
        await self._on_choice(interaction, SNACK_BY_KEY[self.values[0]])


class GiftSelect(discord.ui.Select[Any]):
    """The Vault's select of the gifts on sale now; hands the chosen one on."""

    def __init__(
        self, options: list[discord.SelectOption], on_choice: _GiftChoice
    ) -> None:
        super().__init__(
            placeholder="Give Wisp a gift", options=options, custom_id=menu_id("gifts")
        )
        self._on_choice = on_choice

    async def callback(self, interaction: discord.Interaction) -> None:
        """Pass the chosen gift on."""
        await self._on_choice(interaction, GIFT_BY_KEY[self.values[0]])


class BadgeSelect(discord.ui.Select[Any]):
    """The Vault's select of badges the member can get now; hands one on."""

    def __init__(
        self, options: list[discord.SelectOption], on_choice: _BadgeChoice
    ) -> None:
        super().__init__(
            placeholder="Get a badge", options=options, custom_id=menu_id("badges")
        )
        self._on_choice = on_choice

    async def callback(self, interaction: discord.Interaction) -> None:
        """Pass the chosen badge on."""
        await self._on_choice(interaction, BADGE_BY_KEY[self.values[0]])


class MagazineSelect(discord.ui.Select[Any]):
    """The Vault's select of magazines the member can buy now; hands one on."""

    def __init__(
        self, options: list[discord.SelectOption], on_choice: _MagazineChoice
    ) -> None:
        super().__init__(
            placeholder="Get a magazine",
            options=options,
            custom_id=menu_id("magazines"),
        )
        self._on_choice = on_choice

    async def callback(self, interaction: discord.Interaction) -> None:
        """Pass the chosen magazine on."""
        await self._on_choice(interaction, MAGAZINE_BY_KEY[self.values[0]])


class MedicineSelect(discord.ui.Select[Any]):
    """The Vault's select with the one medicine, shown while Wisp has a cold."""

    def __init__(self, bot: "WispBot") -> None:
        super().__init__(
            placeholder="Give Wisp medicine",
            custom_id=menu_id("medicine"),
            options=[
                discord.SelectOption(
                    label="Medicine",
                    value="medicine",
                    description=f"{MEDICINE_COST} WC ・ cures his cold",
                    emoji=bot.emojis_by_name.get(MEDICINE_EMOJI),
                )
            ],
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        """Give Wisp his medicine."""
        await give_medicine(interaction)


class Menu(Lasting, discord.ui.View):
    """An ephemeral menu of selects; a failure is reported as `context`.

    It never times out; see `cogs.menus` for a press after a restart.
    """

    def __init__(self, context: str, *selects: discord.ui.Select[Any]) -> None:
        super().__init__(timeout=None)
        self._context = context
        for select in selects:
            self.add_item(select)

    async def on_error(
        self,
        interaction: discord.Interaction,
        error: Exception,
        item: discord.ui.Item[Any],
    ) -> None:
        """Report a failure and tell the member."""
        await report_failure(interaction, self._context, error)


# ---
# Buying
# ---


@dataclass(frozen=True)
class _VaultPiece:
    """A run of the Vault's lines and the menus shown under it."""

    lines: Sequence[str]
    selects: Sequence[discord.ui.Select[Any]] = ()


class VaultLayout(Lasting, discord.ui.LayoutView):
    """One page of the Vault as a Components V2 message, with no container.

    The Vault is one private message that turns its pages in place: the front
    page, whose buttons open the sections, and a page for each section. Each
    piece's lines are one text display, followed by an action row for each of
    its menus. `buttons` are one row at the bottom. A failure is reported as
    the ViiBR Vault menu. It never times out; see `cogs.menus` for a press
    after a restart.
    """

    def __init__(
        self,
        pieces: Sequence[_VaultPiece],
        buttons: Sequence[discord.ui.Button[Any]] = (),
    ) -> None:
        super().__init__(timeout=None)
        for piece in pieces:
            self.add_item(discord.ui.TextDisplay("\n".join(piece.lines)))
            for select in piece.selects:
                self.add_item(discord.ui.ActionRow(select))
        if buttons:
            self.add_item(discord.ui.ActionRow(*buttons))
        one_header(self)

    async def on_error(
        self,
        interaction: discord.Interaction,
        error: Exception,
        item: discord.ui.Item[Any],
    ) -> None:
        """Report a failure and tell the member."""
        await report_failure(interaction, _VAULT_CONTEXT, error)


VaultPage = Callable[["WispBot", int, int, str | None], Awaitable[VaultLayout]]
"""Builds one page of the Vault for a guild and member, under an optional note."""


class PageButton(discord.ui.Button[Any]):
    """A Vault button that turns the message to `page`, such as Snack Bar."""

    def __init__(
        self,
        label: str,
        slot: str,
        page: VaultPage,
        style: discord.ButtonStyle = discord.ButtonStyle.primary,
    ) -> None:
        super().__init__(label=label, style=style, custom_id=page_id(slot))
        self._page = page

    async def callback(self, interaction: discord.Interaction) -> None:
        """Show the page in place of the one the button is on."""
        await interaction.response.defer()
        await _confirm(
            interaction,
            self._page,
            None,
            f"opening {self.label} in the ViiBR Vault",
            tell_member=True,
        )


def _page(
    bot: "WispBot",
    title: str,
    balance: int,
    note: str | None,
    sections: Sequence[_VaultPiece],
    buttons: Sequence[discord.ui.Button[Any]],
) -> VaultLayout:
    """One page: `note`, `title` and the member's wisp coins, `sections`, the
    footer, then `buttons`.

    The title line is the page's only header, so it always names the page.
    """
    frame = frame_of(bot.emoji)
    coins = with_emoji(bot.emoji(COIN_EMOJI), str(balance))
    return VaultLayout(
        [
            *([_VaultPiece([note])] if note else []),
            _VaultPiece([frame.title(title), frame.note(f"wisp coins: {coins}")]),
            *sections,
            _VaultPiece([frame.footer]),
        ],
        buttons,
    )


def _back() -> PageButton:
    """The button under every section, back to the front page."""
    return PageButton(
        "Back to the Vault", "front", _front_page, discord.ButtonStyle.secondary
    )


async def _front_page(
    bot: "WispBot", guild_id: int, user_id: int, note: str | None = None
) -> VaultLayout:
    """What Wisp wants right now, then the sections, each with its button."""
    frame = frame_of(bot.emoji)
    player = await bot.players.get(guild_id, user_id)
    life = await bot.lives.current(guild_id)
    gifts = await todays_gifts(bot, guild_id, discord.utils.utcnow())
    sick = life is not None and has_sniffles(life)
    star = life is not None and on_the_shelf(life)
    shelves = {
        _SNACK_BAR: "Snacks, and medicine for his cold" if sick else "Snacks",
        _MERCH_TABLE: "Badges and his magazine covers" if star else "Badges",
        _THIS_STAGE: (
            "TV Shows"
            if gifts is None or gifts.collection is None
            else f"{gifts.collection.name} and TV Shows"
        ),
    }
    lines = [frame.heading("Wisp wants", 0), *wishes(frame, life, gifts)]
    for place, (name, sold) in enumerate(shelves.items(), start=1):
        lines += [frame.heading(name, place), frame.item(sold)]
    buttons = [
        PageButton(_SNACK_BAR, "snackbar", _snack_bar),
        PageButton(_MERCH_TABLE, "merch", _merch_table),
        PageButton(_THIS_STAGE, "stage", _this_stage),
    ]
    return _page(bot, _VAULT_TITLE, player.balance, note, [_VaultPiece(lines)], buttons)


async def _snack_bar(
    bot: "WispBot", guild_id: int, user_id: int, note: str | None = None
) -> VaultLayout:
    """The snacks and their menu, then the medicine while Wisp has a cold."""
    frame = frame_of(bot.emoji)
    player = await bot.players.get(guild_id, user_id)
    life = await bot.lives.current(guild_id)

    def line(snack: Snack, price: str) -> str:
        name = with_emoji(bot.emoji(snack.emoji_name), snack.name)
        return frame.item(f"{name} ・ {price}")

    free = f"Free once a day ・ WiSP eats it now ・ {_wellbeing_gain()}"
    options = [
        _option(bot, _FREE, _FREE.name, free),
        *(
            _option(bot, snack, snack.name, f"{snack.cost} WC ・ {_wellbeing_gain()}")
            for snack in _MENU
        ),
    ]
    snacks = [
        frame.heading("Snacks", 0),
        line(_FREE, "free once a day"),
        *(line(snack, _coins(bot, f"{snack.cost} WC")) for snack in _MENU),
    ]
    sections = [
        _VaultPiece(snacks, [SnackSelect(options, "Get a snack", get_snack, "snacks")])
    ]
    if life is not None and has_sniffles(life):
        cure = with_emoji(bot.emoji(MEDICINE_EMOJI), "cures his cold")
        price = _coins(bot, f"{MEDICINE_COST} WC")
        medicine = [frame.heading("Medicine", 1), frame.item(f"{cure} ・ {price}")]
        sections.append(_VaultPiece(medicine, [MedicineSelect(bot)]))
    return _page(bot, _SNACK_BAR, player.balance, note, sections, [_back()])


async def _merch_table(
    bot: "WispBot", guild_id: int, user_id: int, note: str | None = None
) -> VaultLayout:
    """The badges, then the magazine covers while Wisp is a Rockstar.

    Each has its menu while there is one the member can get now.
    """
    frame = frame_of(bot.emoji)
    player = await bot.players.get(guild_id, user_id)
    offers = await badge_offers(bot, guild_id, user_id, player.bond)
    badges = badge_options(bot, offers)
    sections = [
        _VaultPiece(
            badge_section(bot, frame, offers, 0),
            [BadgeSelect(badges, get_badge)] if badges else [],
        )
    ]
    owned = await magazines_owned(bot, guild_id, user_id)
    if owned is not None:
        covers = magazine_options(owned)
        sections.append(
            _VaultPiece(
                magazine_section(bot, frame, owned, 1),
                [MagazineSelect(covers, get_magazine)] if covers else [],
            )
        )
    return _page(bot, _MERCH_TABLE, player.balance, note, sections, [_back()])


async def _this_stage(
    bot: "WispBot", guild_id: int, user_id: int, note: str | None = None
) -> VaultLayout:
    """The gifts for the stage Wisp is at and his TV Shows, with their menu."""
    frame = frame_of(bot.emoji)
    player = await bot.players.get(guild_id, user_id)
    life = await bot.lives.current(guild_id)
    gifts = await todays_gifts(bot, guild_id, discord.utils.utcnow())
    options = gift_options(bot, gifts)
    section = _VaultPiece(
        stage_lines(bot, frame, life, gifts),
        [GiftSelect(options, give_from_vault)] if options else [],
    )
    return _page(bot, _THIS_STAGE, player.balance, note, [section], [_back()])


async def _confirm(
    interaction: discord.Interaction,
    page: VaultPage,
    note: str | None,
    context: str,
    *,
    tell_member: bool = False,
) -> None:
    """Show the Vault's `page` in place of the one pressed, under `note`.

    A failure is reported as `context` and never reaches the caller, so
    whatever follows the confirmation, such as announcing a gift, still
    happens. With `tell_member`, the member is also told it failed, for when
    nothing else would answer them.
    """
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    try:
        vault = await page(bot, guild_id, interaction.user.id, note)
        await interaction.edit_original_response(view=vault, allowed_mentions=_NO_PING)
    except EXPECTED_FAILURES as error:
        if tell_member:
            await report_failure(interaction, context, error)
            return
        await bot.report_error(
            interaction.guild, context, error, where=where_of(interaction)
        )


def _pack_snack(bot: "WispBot", frame: Frame, snack: Snack, extra: str) -> str:
    """A Snack Pack item: the snack's emoji when uploaded, its name, then `extra`."""
    return frame.item(f"{with_emoji(bot.emoji(snack.emoji_name), snack.name)} {extra}")


def _pack_keepsake(bot: "WispBot", frame: Frame, keepsake: Keepsake) -> str:
    """A Snack Pack item: "Wisp v3's" and the keepsake's emoji, else its title."""
    emoji = bot.emoji(f"keepsake_{keepsake.kind.value}")
    return frame.item(
        f"Wisp v{keepsake.version}'s {emoji}" if emoji else keepsake.title
    )


async def _snack_pack_text(bot: "WispBot", guild_id: int, user_id: int) -> str:
    """The member's Snack Pack in WiSP's Favorites style: balance, snacks,
    keepsakes, badges and any magazines.

    Keepsakes, badges and magazines are listed newest life first; the
    Magazines section is there only when the member has bought one. When they
    do not all fit in one layout message, each is cut short with how many
    more there are: the magazines get at most a quarter of the room, the
    badges at most half of the rest, and each any room the ones before leave
    over.
    """
    frame = frame_of(bot.emoji)
    player = await bot.players.get(guild_id, user_id)
    owned = await bot.activity_log.inventory(guild_id, user_id)
    free_left = not await bot.activity_log.free_snack_used_today(
        guild_id, user_id, discord.utils.utcnow()
    )
    snacks = [
        _pack_snack(bot, frame, snack, f"x{owned[snack.key]}")
        for snack in _MENU
        if snack.key in owned
    ]
    if free_left:
        snacks.append(_pack_snack(bot, frame, _FREE, "free today"))
    balance = _coins(bot, f"{player.balance} WC (wisp coins)")
    drawings = await bot.drawings.count_for(guild_id, user_id)
    head = [
        frame.title(_PACK_TITLE),
        frame.note(f"<@{user_id}> snack pack"),
        frame.note(balance),
        frame.note(f"Drawings from Wisp: {drawings}"),
        frame.heading("Snacks", 0),
        *(snacks or [frame.item(_NOTHING_SAVED)]),
        frame.heading("Keepsakes", 1),
    ]
    nothing = [frame.item(_NONE_YET)]
    held = await bot.keepsakes.of(guild_id, user_id)
    newest_life_first = sorted(held, key=lambda keepsake: -keepsake.version)
    keepsakes = [
        _pack_keepsake(bot, frame, keepsake) for keepsake in newest_life_first
    ] or nothing
    badges = (
        badge_pack_lines(bot, frame, await bot.badges.of(guild_id, user_id)) or nothing
    )
    covers = magazine_pack_lines(frame, await bot.magazines.of(guild_id, user_id))
    between = [frame.heading("Badges", 2)]
    shelf = [frame.heading("Magazines", 3)] if covers else []
    tail = [frame.footer]
    framing = "\n".join([*head, *between, *shelf, *tail])
    room = LAYOUT_TEXT_LIMIT - text_length(framing) - 3
    cover_room = min(_length(covers), room // 4)
    badge_room = min(_length(badges), (room - cover_room) // 2)
    kept = _shown(frame, keepsakes, room - badge_room - cover_room)
    worn = _shown(frame, badges, room - _length(kept) - cover_room)
    read = _shown(frame, covers, room - _length(kept) - _length(worn))
    return "\n".join([*head, *kept, *between, *worn, *shelf, *read, *tail])


def _length(lines: list[str]) -> int:
    """How long `lines` are joined one per line, counted by `text_length`."""
    return text_length("\n".join(lines))


def _shown(frame: Frame, lines: list[str], room: int) -> list[str]:
    """As many of `lines` as fit in `room`, then an item of `frame` saying how
    many more.

    The room is counted by `text_length`.
    """
    if _length(lines) <= room:
        return lines
    for shown in range(len(lines) - 1, -1, -1):
        cut = [*lines[:shown], frame.item(f"and {len(lines) - shown} more")]
        if _length(cut) <= room:
            return cut
    return [frame.item(f"and {len(lines)} more")]


async def get_snack(interaction: discord.Interaction, snack: Snack) -> None:
    """Take the Snack Bar's choice: the free snack is fed to Wisp, others bought."""
    if snack == _FREE:
        await _feed_from_vault(interaction, snack)
    else:
        await buy_snack(interaction, snack)


async def _feed_from_vault(interaction: discord.Interaction, snack: Snack) -> None:
    """Feed Wisp the snack and say so on the Snack Bar, or say why he can't eat."""
    user = interaction.user
    await interaction.response.defer()
    try:
        await _serve(interaction, snack)
    except Refusal as refusal:
        await say_privately(interaction, str(refusal))
        return
    await _confirm(
        interaction,
        _snack_bar,
        f"♪ You fed WiSP {snack.name}.",
        "confirming the free snack (Wisp ate it)",
    )
    await maybe_meet(
        bot_of(interaction),
        require_guild(interaction),
        user.id,
        display_name=user.display_name,
    )


async def buy_snack(interaction: discord.Interaction, snack: Snack) -> None:
    """Spend the member's points on a snack, or say why they cannot.

    The interaction is acknowledged first so slow storage cannot make the
    purchase look failed after it went through. If the confirmation itself
    fails, the error posted says the purchase went through.
    """
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    user = interaction.user
    await interaction.response.defer()
    player = await bot.players.get(guild_id, user.id)
    if player.is_banned(discord.utils.utcnow()):
        await say_privately(interaction, NOT_TAKING)
    elif not await bot.players.spend(guild_id, user.id, snack.cost):
        line = bot.lines.pick(
            Moment.NOT_ENOUGH_POINTS,
            Mood.HAPPY,
            name=player.name or user.display_name,
        )
        await say_privately(
            interaction, too_poor_text(bot, line, snack.cost, player.balance)
        )
    else:
        await bot.activity_log.add_snack(guild_id, user.id, snack.key)
        await _confirm(
            interaction,
            _snack_bar,
            f"♪ Bought {snack.name} for {snack.cost} WC.",
            "confirming a snack purchase (the purchase went through)",
        )
        await _note_craving_bought(bot, guild_id, user.id, snack)


async def _note_craving_bought(
    bot: "WispBot", guild_id: int, user_id: int, snack: Snack
) -> None:
    """Note it once when the member buys the snack he craved, on the day they lost."""
    now = discord.utils.utcnow()
    craving = await bot.cravings.lost_today(guild_id, user_id, snack.key, now)
    if craving is None:
        return
    if await bot.cravings.mark_bought(guild_id, user_id, craving.day, now):
        await bot.notes.add(
            guild_id,
            user_id,
            f"they lost my Craving but bought me the {snack.name} anyway",
            now,
        )


async def get_badge(interaction: discord.Interaction, badge: Badge) -> None:
    """Spend the member's points on a badge and give them its role.

    The purchase is made under the guild lock; the role is given after it. If
    the role cannot be given, the purchase is undone in full and the failure
    is reported where it happened. A badge that went through is announced in
    Wisp's House.
    """
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    user = interaction.user
    guild = interaction.guild
    await interaction.response.defer()
    if not isinstance(user, discord.Member) or guild is None:
        await _confirm(
            interaction,
            _merch_table,
            await refusal_text(bot, guild_id, Blocker.NO_ROLE),
            "showing a refused badge",
        )
        return
    role = await badge_role(bot, guild, badge)
    if role is None:
        await _confirm(
            interaction, _merch_table, _BADGE_NOT_READY, "showing a badge not ready"
        )
        return
    try:
        async with bot.guild_lock(guild_id):
            life, player = await _take_badge(
                bot, guild_id, user, badge, discord.utils.utcnow()
            )
    except Refusal as refusal:
        await _confirm(
            interaction, _merch_table, str(refusal), "showing a refused badge"
        )
        return
    try:
        await user.add_roles(role, reason=_ROLE_REASON)
    except _ROLE_FAILURES as error:
        async with bot.guild_lock(guild_id):
            await _return_badge(bot, guild_id, user.id, badge, life)
        await bot.report_error(
            guild,
            f"giving the {badge.name} badge role",
            error,
            where=where_of(interaction),
        )
        await _confirm(
            interaction,
            _merch_table,
            f"♪ Your {badge.name} badge didn't go through. Your WC are back.",
            "showing a badge that did not go through",
        )
        return
    await _confirm(
        interaction,
        _merch_table,
        f"♪ You got the {badge.name} badge ・ bond +{badge.bond}",
        "confirming a badge (the badge went through)",
    )
    name = player.name or user.display_name
    line = bot.lines.pick(Moment.BADGE_BOUGHT, mood(life), name=name)
    await post_in_house(bot, guild_id, f"♪ {name} {badge.phrase}\n{line}")


async def _take_badge(
    bot: "WispBot",
    guild_id: int,
    member: discord.Member,
    badge: Badge,
    now: datetime,
) -> tuple[Life, Player]:
    """Sell the member a badge for the current life. Call this under the guild lock.

    Its bond is outside the daily casual bond cap. The member's purchases of
    the badge for earlier lives are marked done, since they keep the role.
    Returns the life it was bought for and the buyer.

    Raises:
        Refusal: The member is banned or cannot feed Wisp, is below the badge's
            bond tier, already has it this life or is short of points, or there
            is no Wisp to wear it for. Nothing is spent then.
    """
    player = await check_member(bot, guild_id, member, now)
    if badge.needs_tier is not None and tier_for(player.bond) != badge.needs_tier:
        raise Refusal(f"♪ The {badge.name} badge is only for {badge.needs_tier}s.")
    life = await bot.lives.current(guild_id)
    if life is None or life.id is None or is_over(life):
        raise Refusal(_NO_WISP)
    if badge.key in await bot.badges.owned(guild_id, member.id, life.id):
        raise Refusal(_already_have(badge, life))
    if not await bot.players.spend(guild_id, member.id, badge.cost):
        name = player.name or member.display_name
        line = bot.lines.pick(Moment.NOT_ENOUGH_POINTS, mood(life), name=name)
        raise Refusal(too_poor_text(bot, line, badge.cost, player.balance))
    if not await bot.badges.record(
        guild_id, member.id, badge.key, life.id, life.version, now
    ):
        await bot.players.refund(guild_id, member.id, badge.cost)
        raise Refusal(_already_have(badge, life))
    await bot.badges.retire_older(guild_id, member.id, badge.key, life.id, now)
    await bot.players.add_bond(guild_id, member.id, badge.bond)
    return life, player


def _already_have(badge: Badge, life: Life) -> str:
    return f"♪ You already have the {badge.name} badge for Wisp v{life.version}."


async def _return_badge(
    bot: "WispBot", guild_id: int, user_id: int, badge: Badge, life: Life
) -> None:
    """Undo a badge sale whose role could not be given: points, record and bond."""
    assert life.id is not None
    await bot.players.refund(guild_id, user_id, badge.cost)
    await bot.badges.forget(guild_id, user_id, badge.key, life.id)
    await bot.players.add_bond(guild_id, user_id, -badge.bond)


async def get_magazine(interaction: discord.Interaction, magazine: Magazine) -> None:
    """Spend the member's points on a magazine cover, then send them its picture.

    The purchase is made under the guild lock. The Vault is shown again under
    the result, or under the reason it was refused; the picture follows only
    to the buyer. A picture that cannot be sent is reported where it happened,
    and the purchase stands. Its file is closed once sent or failed.
    """
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    await interaction.response.defer()
    try:
        async with bot.guild_lock(guild_id):
            await _take_magazine(
                bot, guild_id, interaction.user, magazine, discord.utils.utcnow()
            )
    except Refusal as refusal:
        await _confirm(
            interaction, _merch_table, str(refusal), "showing a refused magazine"
        )
        return
    await _confirm(
        interaction,
        _merch_table,
        f"♪ You got the {magazine.name}.",
        "confirming a magazine (the purchase went through)",
    )
    try:
        cover = discord.File(cover_art(magazine))
        try:
            await interaction.followup.send(file=cover, ephemeral=True)
        finally:
            cover.close()
    except (discord.HTTPException, OSError) as error:
        await report_failure(
            interaction,
            f"sending the {magazine.name} picture (the purchase went through)",
            error,
        )


async def _take_magazine(
    bot: "WispBot",
    guild_id: int,
    member: discord.User | discord.Member,
    magazine: Magazine,
    now: datetime,
) -> None:
    """Sell the member a magazine for the current life. Call this under the guild lock.

    Raises:
        Refusal: The member is banned or cannot feed Wisp, Wisp is not a living
            Rockstar, the member already has this cover this life or is short
            of points. Nothing is spent then.
    """
    player = await check_member(bot, guild_id, member, now)
    life = await bot.lives.current(guild_id)
    if life is None or life.id is None or not on_the_shelf(life):
        raise Refusal(_SHELF_EMPTY)
    if magazine.key in await bot.magazines.owned(guild_id, member.id, life.id):
        raise Refusal(_already_own(magazine, life))
    if not await bot.players.spend(guild_id, member.id, MAGAZINE_COST):
        name = player.name or member.display_name
        line = bot.lines.pick(Moment.NOT_ENOUGH_POINTS, mood(life), name=name)
        raise Refusal(too_poor_text(bot, line, MAGAZINE_COST, player.balance))
    if not await bot.magazines.record(
        guild_id, member.id, magazine.key, life.id, life.version, now
    ):
        await bot.players.refund(guild_id, member.id, MAGAZINE_COST)
        raise Refusal(_already_own(magazine, life))


def _already_own(magazine: Magazine, life: Life) -> str:
    return f"♪ You already have the {magazine.name} for Wisp v{life.version}."


async def give_medicine(interaction: discord.Interaction) -> None:
    """Spend the member's points on Wisp's medicine, which cures his cold.

    The Vault is shown again under the result, or under the reason it was
    refused. A cure is announced in his House, pinging nobody, with a sleepy
    line while he naps. If the confirmation fails, the error posted says the
    medicine went through.
    """
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    user = interaction.user
    await interaction.response.defer()
    try:
        async with bot.guild_lock(guild_id):
            life, player = await _take_medicine(
                bot, guild_id, user, discord.utils.utcnow()
            )
    except Refusal as refusal:
        await _confirm(
            interaction, _snack_bar, str(refusal), "showing refused medicine"
        )
        return
    await _confirm(
        interaction,
        _snack_bar,
        f"♪ You gave Wisp his medicine ・ +{MEDICINE_POINTS} WC",
        "confirming medicine (the medicine went through)",
    )
    given = Entry(EntryKind.MEDICINE, life.stage, user.id, discord.utils.utcnow())
    await remember(bot, guild_id, life.id, [given])
    await announce_medicine(bot, guild_id, life, player.name or user.display_name)


async def announce_medicine(
    bot: "WispBot", guild_id: int, life: Life, name: str
) -> None:
    """Say in his House that `name` gave Wisp his medicine, with its picture.

    His line is a sleepy one while he naps. Nobody is pinged.
    """
    await say_in_house(
        bot,
        guild_id,
        Moment.MEDICINE_ASLEEP if is_napping(life) else Moment.MEDICINE,
        life,
        name=name,
        image=moment_image(MEDICINE_PICTURE),
    )


async def _take_medicine(
    bot: "WispBot",
    guild_id: int,
    member: discord.User | discord.Member,
    now: datetime,
) -> tuple[Life, Player]:
    """Sell the member medicine and cure Wisp. Call this under the guild lock.

    Returns the cured life and the buyer.

    Raises:
        Refusal: The member is banned or cannot feed Wisp, Wisp is not alive
            with a cold, or the member is short of points. Nothing is spent
            then.
    """
    await require_unfrozen(bot, guild_id)
    player = await check_member(bot, guild_id, member, now)
    life = await bot.lives.current(guild_id)
    if life is None or life.phase is not Phase.ALIVE:
        raise Refusal(no_wisp_text(life, "Doses of medicine"))
    if not has_sniffles(life):
        raise Refusal(_NO_COLD)
    if not await bot.players.spend(guild_id, member.id, MEDICINE_COST):
        name = player.name or member.display_name
        line = bot.lines.pick(Moment.NOT_ENOUGH_POINTS, mood(life), name=name)
        raise Refusal(too_poor_text(bot, line, MEDICINE_COST, player.balance))
    cure_sniffles(life)
    await bot.lives.save(guild_id, life)
    await bot.players.add_points(guild_id, member.id, MEDICINE_POINTS)
    await bot.beta.mark_active(guild_id, member.id, now)
    return life, player


async def give_from_vault(interaction: discord.Interaction, gift: Gift) -> None:
    """Spend the member's points on a gift for Wisp, then show what he did with it.

    The reply shows the Vault again under the result, or under the reason the
    gift was refused. A given gift is announced in his House. If the
    confirmation fails, the error posted says the gift went through.
    """
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    user = interaction.user
    await interaction.response.defer()
    try:
        async with bot.guild_lock(guild_id):
            given = await give_gift(
                bot, gift_rng(bot), guild_id, user, gift, discord.utils.utcnow()
            )
    except Refusal as refusal:
        await _confirm(interaction, _this_stage, str(refusal), "showing a refused gift")
        return
    await _confirm(
        interaction,
        _this_stage,
        gift_note(given),
        "confirming a gift (the gift went through)",
    )
    await announce_gift(bot, guild_id, given, given.player.name or user.display_name)
    await maybe_meet(bot, guild_id, user.id, display_name=user.display_name)
    if given.outcome is Outcome.KEPT:
        await draw_for(bot, guild_id, user, DrawReason.GIFT, discord.utils.utcnow())


# ---
# The Vault and Snack Packs
# ---


async def _open_vault(interaction: discord.Interaction) -> None:
    """Show the Vault's front page, only to the member."""
    await _open_page(interaction, _front_page)


async def _open_page(interaction: discord.Interaction, page: VaultPage) -> None:
    """Show a page of the Vault with its menus to buy from, only to the member.

    Every private menu is a follow-up sent with `wait`, so discord.py files its
    view under the menu's own message id, never under the key it shares with
    the persistent buttons.
    """
    if not await _admit(interaction):
        return
    guild_id = require_guild(interaction)
    layout = await page(bot_of(interaction), guild_id, interaction.user.id, None)
    await interaction.followup.send(
        view=layout, ephemeral=True, allowed_mentions=_NO_PING, wait=True
    )


async def _open_snack_pack(interaction: discord.Interaction) -> None:
    """Show the member's own snacks and keepsakes, with a button to the shop.

    It is one Components V2 message: the Snack Pack, then the Shop the Vault
    button. The copy pinned in the member's room is then
    redrawn.
    """
    if not await _admit(interaction):
        return
    bot = bot_of(interaction)
    await send_framed(
        functools.partial(interaction.followup.send, ephemeral=True),
        await _snack_pack_text(bot, require_guild(interaction), interaction.user.id),
        [[ShopButton()]],
        allowed_mentions=_NO_PING,
        wait=True,
    )
    if interaction.guild is not None:
        await show_pack_in_room(
            bot, interaction.guild, interaction.user, where=where_of(interaction)
        )


async def show_pack_in_room(
    bot: "WispBot",
    guild: discord.Guild,
    member: discord.abc.User,
    *,
    where: discord.abc.Messageable | None = None,
) -> None:
    """Post the member's Snack Pack in their room, pinned, in place of the last one.

    The new pack is posted and stored before the old one is deleted, so the
    room is never left without one. A member who has not joined with /wisp
    board has no room, so nothing is posted. A failure is reported in `where`
    (Wisp's House without one), never raised; a pack whose pin failed is
    still kept.
    """
    if (await bot.players.get(guild.id, member.id)).activated_at is None:
        return
    try:
        room = await open_room(bot, guild, member)
        async with bot.room_locks.setdefault((guild.id, member.id), asyncio.Lock()):
            player = await bot.players.get(guild.id, member.id)
            posted = await send_framed(
                room.send,
                await _snack_pack_text(bot, guild.id, member.id),
                [[ShopButton()]],
                allowed_mentions=_NO_PING,
            )
            await bot.players.set_room_pack(guild.id, member.id, posted.id)
            if player.room_pack_message_id is not None:
                with contextlib.suppress(discord.NotFound):
                    await room.get_partial_message(player.room_pack_message_id).delete()
            await posted.pin()
    except (RoomError, discord.HTTPException) as error:
        await bot.report_error(
            guild, "showing the Snack Pack in a room", error, where=where
        )


@wisp.command(
    name="vault", description="Buy snacks and gifts for Wisp in the ViiBR Vault."
)
async def wisp_vault(interaction: discord.Interaction["WispBot"]) -> None:
    """Show the Vault's front page, only to the member."""
    await _open_vault(interaction)


@wisp.command(name="gift", description="Give Wisp a gift from the ViiBR Vault.")
async def wisp_gift(interaction: discord.Interaction["WispBot"]) -> None:
    """Show the Vault's This Stage page, only to the member."""
    await _open_page(interaction, _this_stage)


@wisp.command(name="snackpack", description="See your snacks and keepsakes.")
async def wisp_snackpack(interaction: discord.Interaction["WispBot"]) -> None:
    """Show the member's own Snack Pack, only to them."""
    await _open_snack_pack(interaction)


@wisp.command(name="feed", description="Feed Wisp a snack from your Snack Pack.")
async def wisp_feed(interaction: discord.Interaction["WispBot"]) -> None:
    """Offer the member their snacks to feed Wisp, as the Feed WiSP button does."""
    await _offer_snacks(interaction)


class ShopButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(_VAULT_ID),
):
    """The Shop the Vault button, which opens the shop for whoever presses it.

    `/wisp menu` shows it as ViiBR Vault. Its custom id is fixed, so the
    button keeps working after the bot restarts, whatever its label.
    """

    def __init__(self, label: str = "Shop the Vault") -> None:
        super().__init__(
            discord.ui.Button(
                label=label,
                style=discord.ButtonStyle.primary,
                custom_id=_VAULT_ID,
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "ShopButton":
        """Rebuild the button after a restart."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Open the Vault shop privately."""
        await press(interaction, "the Vault shop button", _open_vault)


class SnackPackButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(_SNACK_PACK_ID),
):
    """The Open my Snack Pack button, which shows the presser their own Snack Pack.

    `/wisp menu` shows it as Snack Pack. Its custom id is fixed, so the
    button keeps working after the bot restarts, whatever its label.
    """

    def __init__(self, label: str = "Open my Snack Pack") -> None:
        super().__init__(
            discord.ui.Button(
                label=label,
                style=discord.ButtonStyle.secondary,
                custom_id=_SNACK_PACK_ID,
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "SnackPackButton":
        """Rebuild the button after a restart."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Open the presser's own Snack Pack privately."""
        await press(interaction, "the Snack Pack button", _open_snack_pack)


def vault_buttons() -> list[list[discord.ui.Item[Any]]]:
    """The one row of the shop and Snack Pack buttons under the leaderboard."""
    return [[ShopButton(), SnackPackButton()]]


# ---
# Feeding
# ---


@dataclass(frozen=True)
class _Meal:
    """A snack Wisp has eaten: his life and the feeder.

    `won` is a snack the member won for him; `bought` is the snack they
    bought him after losing that day's Craving for it.
    """

    life: Life
    player: Player
    wellbeing_before: float
    won: bool
    bought: bool


async def _eat(
    bot: "WispBot",
    guild_id: int,
    member: discord.User | discord.Member,
    snack: Snack,
    now: datetime,
) -> _Meal:
    """Take the snack and apply it to Wisp. Call this under the guild lock.

    Raises:
        Refusal: The member is banned or cannot feed Wisp, Wisp is not alive,
            the free snack is used up for today, the member has reached
            their daily snack limit (tracks have their own) or has none of
            this snack. Nothing is taken then.
    """
    log = bot.activity_log
    user_id = member.id
    await require_unfrozen(bot, guild_id)
    player = await check_member(bot, guild_id, member, now)
    life = await bot.lives.current(guild_id)
    if life is None or life.id is None or life.phase is not Phase.ALIVE:
        raise Refusal(no_wisp_text(life, "Snacks"))
    if snack == _FREE and await log.free_snack_used_today(guild_id, user_id, now):
        raise Refusal(_SINE_USED)
    eaten = await log.snack_points_today(guild_id, user_id, now)
    points = meal_grant(eaten, snack.meal, DAILY_SNACK_CAP)
    if points == 0:
        raise Refusal(full_text(now))
    won = bought = False
    if snack == _FREE:
        kind = InteractionKind.FREE_SNACK
    elif await log.take_won_snack(guild_id, user_id, snack.key):
        kind = InteractionKind.SNACK
        won = True
    elif await log.take_snack(guild_id, user_id, snack.key):
        kind = InteractionKind.SNACK
        bought = await bot.cravings.feed_bought(guild_id, user_id, snack.key, now)
    else:
        raise Refusal(f"♪ You're out of {snack.name}.")
    bond = casual_bond_grant(
        await log.casual_bond_today(guild_id, user_id, now), BOND_PER_SNACK
    )
    before = life.wellbeing
    change_meter(life, Meter.WELLBEING, WELLBEING_PER_SNACK, ends_stretch=True)
    add_growth(life, snack.growth)
    if bond:
        await bot.players.add_bond(guild_id, user_id, bond)
    await log.record_interaction(
        guild_id, life.id, user_id, kind, bond, points, now, snack=snack.key
    )
    await bot.lives.save(guild_id, life)
    await bot.beta.mark_active(guild_id, user_id, now)
    return _Meal(life, player, before, won, bought)


def full_text(now: datetime) -> str:
    """Why Wisp takes no more snacks from a member today; tracks still feed him."""
    return (
        "♪ Wisp is full of snacks from you today. Your tracks still feed him. "
        f"Snacks reset at {daily_reset(now)}."
    )


def _moment(snack: Snack) -> Moment:
    if snack.key in _MOMENTS:
        return _MOMENTS[snack.key]
    return Moment.SNACK_FANCY if snack.cost >= FANCY_SNACK_COST else Moment.SNACK


def _reaction(
    snack: Snack,
    stance: PickleStance | None,
    favorite: str | None,
    *,
    won: bool = False,
    bought: bool = False,
) -> tuple[Moment, str]:
    """The moment Wisp reacts with and the name of his eating GIF.

    A snack the member won for him always gets its own line, even in his
    sleep, then the craved snack they bought him after losing, then his
    favorite snack. Otherwise pickles go the other way from the member's
    stance; every other snack ignores it.
    """
    if won:
        return Moment.SNACK_WON, snack.gif_name
    if bought:
        return Moment.SNACK_CRAVING_BOUGHT, snack.gif_name
    if snack.key == favorite:
        return Moment.SNACK_FAVORITE, snack.gif_name
    if snack.key == _PICKLES and stance is not None:
        return _CONTRARY[stance]
    return _moment(snack), snack.gif_name


def _eating_gif(gif_name: str) -> Path | None:
    """The GIF of Wisp eating, when the art is on disk."""
    path = ASSETS_DIR / "eating" / gif_name
    return path if path.is_file() else None


async def _feed(interaction: discord.Interaction, snack: Snack) -> None:
    """Feed Wisp the snack chosen from the snack menu, then close the menu."""
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    user = interaction.user
    await interaction.response.defer()
    try:
        await _serve(interaction, snack)
    except Refusal as refusal:
        await interaction.edit_original_response(
            content=str(refusal), view=None, allowed_mentions=_NO_PING
        )
        return
    with contextlib.suppress(discord.HTTPException):
        await interaction.delete_original_response()
    await maybe_meet(bot, guild_id, user.id, display_name=user.display_name)


async def _serve(interaction: discord.Interaction, snack: Snack) -> None:
    """Have Wisp eat the member's snack and show it in his House.

    While he naps he eats in his sleep, and his line is a sleepy one, unless
    it is a snack the member won for him or the craved one they bought him.

    Raises:
        Refusal: He can't eat it, as `_eat` says; nothing is taken or posted.
    """
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    user = interaction.user
    async with bot.guild_lock(guild_id):
        meal = await _eat(bot, guild_id, user, snack, discord.utils.utcnow())
    emoji = bot.emoji(snack.emoji_name)
    wellbeing = meter_receipt("Wellbeing", meal.wellbeing_before, meal.life.wellbeing)
    moment, gif_name = _reaction(
        snack,
        meal.player.pickle_stance,
        meal.life.favorite_snack,
        won=meal.won,
        bought=meal.bought,
    )
    if is_napping(meal.life) and not (meal.won or meal.bought):
        moment = Moment.SNACK_ASLEEP
    await say_in_house(
        bot,
        guild_id,
        moment,
        meal.life,
        name=meal.player.name or user.display_name,
        snack=snack.name,
        prefix=(
            f"♪ <@{user.id}> fed Wisp {snack.name} ・ {wellbeing}\n"
            f"{f'{emoji} ' if emoji else ''}"
        ),
        image=_eating_gif(gif_name),
    )


async def _feed_menu(bot: "WispBot", guild_id: int, user_id: int) -> Menu | None:
    """A menu of what the member can feed Wisp now, or None when nothing."""
    owned = await bot.activity_log.inventory(guild_id, user_id)
    options = [
        _option(bot, snack, f"{snack.name} x{owned[snack.key]}", _wellbeing_gain())
        for snack in _MENU
        if snack.key in owned
    ]
    if not await bot.activity_log.free_snack_used_today(
        guild_id, user_id, discord.utils.utcnow()
    ):
        free = _option(bot, _FREE, f"{_FREE.name} (free today)", _wellbeing_gain())
        options.insert(0, free)
    if not options:
        return None
    return Menu("the snack menu", SnackSelect(options, "Pick a snack", _feed, "feed"))


async def _offer_snacks(interaction: discord.Interaction) -> None:
    """Show the member what they can feed Wisp, or say they have nothing."""
    if not await _admit(interaction, feeding=True):
        return
    menu = await _feed_menu(
        bot_of(interaction), require_guild(interaction), interaction.user.id
    )
    if menu is None:
        await say_privately(interaction, _NO_SNACKS)
        return
    await interaction.followup.send(
        "♪ What should Wisp eat?",
        view=menu,
        ephemeral=True,
        allowed_mentions=_NO_PING,
        wait=True,
    )


class FeedButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(_FEED_ID),
):
    """The Feed WiSP button in `/wisp menu`, for every member who can
    feed Wisp.

    Its custom id is fixed, so the button keeps working after the bot restarts.
    """

    def __init__(self) -> None:
        super().__init__(
            discord.ui.Button(
                label="Feed WiSP",
                style=discord.ButtonStyle.success,
                custom_id=_FEED_ID,
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "FeedButton":
        """Rebuild the button after a restart."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Offer the snacks the member can feed Wisp right now."""
        await press(interaction, "the Feed WiSP button", _offer_snacks)


async def setup(bot: "WispBot") -> None:
    """Register the persistent buttons so they still work after a restart.

    `ClosedMenu` answers a press on a menu sent before the restart.
    """
    bot.add_dynamic_items(
        FeedButton, PokeButton, ShopButton, SnackPackButton, ClosedMenu, ClosedPage
    )
