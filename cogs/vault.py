"""The Leaderboard post: the top lists, Wisp's versions, /wisp board and joining."""

import functools
import re
from datetime import datetime
from typing import TYPE_CHECKING, Final

import discord

from cogs.channels import where_of
from cogs.groups import MENU, require_guild, wisp
from cogs.headers import (
    HeadedCard,
    repost_headed_in_thread,
    send_framed,
)
from cogs.help_pings import HelpPingsButton, board_toggle
from cogs.players import bot_of, press, say_privately
from cogs.rooms import RoomError, open_room
from cogs.snacks import vault_buttons
from cogs.speech import JOIN_ID, care_view, join_button
from cogs.studio import HALL_LINE, LEADERBOARD_LINE
from wisp.bond import tier_for
from wisp.disclaimer import DISCLAIMER
from wisp.life import Life, Phase, age_days
from wisp.rules import LEADERBOARD_SIZE, RHYME_LEADERBOARD_SIZE, STARTER_COINS
from wisp.text import (
    LAYOUT_TEXT_LIMIT,
    Frame,
    count,
    fit,
    frame_of,
    with_emoji,
)
from wisp.voice import MINI_COIN_EMOJI

if TYPE_CHECKING:
    from app import WispBot

_TITLE: Final = "Leaderboard"
_CARD: Final = HeadedCard(
    title_attr="vault_title_message_id",
    card_attr="vault_message_id",
    label="Leaderboard card",
    post=LEADERBOARD_LINE.removeprefix("♪ "),
    pinned=False,
)
_HALL_TITLE: Final = "Hall of Fame"
_HALL_CARD: Final = HeadedCard(
    title_attr="hall_title_message_id",
    card_attr="hall_message_id",
    label="Hall of Fame card",
    post=HALL_LINE.removeprefix("♪ "),
    pinned=False,
)
_NO_PING: Final = discord.AllowedMentions.none()
_ALREADY_JOINED: Final = "♪ You've already joined. Pick a button to play with him."

# ---
# Leaderboard
# ---


def _intro(frame: Frame, private: bool) -> str:
    """The card's line under its title, in `frame`.

    The posted card says where to shop the Vault; the private one answering
    `/wisp board` has the buttons under it.
    """
    shop = (
        "Shop or open your Snack Pack with the buttons below."
        if private
        else f"Shop the Vault with the button in {MENU}."
    )
    return frame.note(shop)


def version_line(life: Life, now: datetime) -> str:
    """Describe one of Wisp's versions in a single line, starting `v{n} ・ `."""
    prefix = f"v{life.label} ・ "
    match life.phase:
        case Phase.EGG:
            return prefix + (
                "still an egg ・ from coal" if life.from_coal else "still an egg"
            )
        case Phase.HATCHING:
            return prefix + "hatching now"
        case Phase.ALIVE:
            days = count(age_days(life, now), "day")
            return prefix + f"going strong ・ {days} ・ {life.stage.label}"
        case Phase.COLD:
            return prefix + "never hatched"
        case Phase.PASSED | Phase.DEAD:
            days = count(age_days(life, life.ended_at or now), "day")
            facts = [
                (
                    f"lived a full life ・ {days}"
                    if life.phase is Phase.PASSED
                    else f"went out after {days}"
                ),
                f"peak: {life.peak_stage.label}",
            ]
            if life.hatched_by is not None:
                facts.append(f"hatched by <@{life.hatched_by}>")
            return prefix + " ・ ".join(facts)


def _wc(amount: int) -> str:
    """An amount of wisp coins as the boards show it: `12 WC`."""
    return f"{amount} WC"


async def render_leaderboard(
    bot: "WispBot", guild_id: int, now: datetime, *, private: bool = False
) -> str:
    """Build the Leaderboard card in WiSP's Favorites style: this game's top
    ten, top rhymers, then every version but staff test lives.

    Each life is a fresh game, so the top ten counts only the wisp coins
    earned in the current life, from everything that pays them. The all time
    totals are the Hall of Fame's (`render_hall_of_fame`). The history is
    trimmed from the oldest end so the text fits one layout message; the
    footer line always closes it. `private` is the copy `/wisp board` sends,
    whose intro points at its own buttons.
    """
    frame = frame_of(bot.emoji)
    history = await bot.lives.history(guild_id)
    current_id = history[0].id if history else None
    this_life = (
        await bot.players.top_earners(guild_id, current_id, LEADERBOARD_SIZE)
        if current_id is not None
        else []
    )
    this_life_lines = [
        frame.item(f"{place}. <@{user_id}> ・ {_wc(earned)}")
        for place, (user_id, earned) in enumerate(this_life, start=1)
    ] or [frame.item("Nobody has earned WC yet")]
    rhymers = await bot.players.top_rhyme(guild_id, RHYME_LEADERBOARD_SIZE)
    rhyme_lines = [
        frame.item(
            f"{place}. <@{player.user_id}> ・ {count(player.best_rhyme_score, 'point')}"
        )
        for place, player in enumerate(rhymers, start=1)
    ] or [frame.item("Nobody has dueled him yet")]
    head = [
        frame.title(_TITLE),
        _intro(frame, private),
        frame.heading("This life", 0),
        *this_life_lines,
        frame.heading("Rhyme Duel", 1),
        *rhyme_lines,
        frame.heading("Versions", 2),
    ]
    versions = [
        frame.item(version_line(life, now)) for life in history if not life.is_test
    ] or [frame.item("None yet")]
    return fit(head, versions, [frame.footer], LAYOUT_TEXT_LIMIT)


async def render_hall_of_fame(bot: "WispBot", guild_id: int) -> str:
    """Build the Hall of Fame card: the all time top earners, kept across lives.

    It counts every wisp coin a member has earned with every Wisp; spending
    never lowers it, and a new game does not reset it.
    """
    frame = frame_of(bot.emoji)
    all_time = await bot.players.top_lifetime(guild_id, LEADERBOARD_SIZE)
    lines = [
        frame.item(
            f"{place}. <@{player.user_id}> ・ {_wc(player.lifetime_points)}"
            f" ・ {tier_for(player.bond)}"
        )
        for place, player in enumerate(all_time, start=1)
    ] or [frame.item("Nobody has earned WC yet")]
    head = [
        frame.title(_HALL_TITLE),
        frame.note("Every WC earned with every WiSP. It never resets."),
        frame.heading("All time", 0),
        *lines,
    ]
    return fit(head, [], [frame.footer], LAYOUT_TEXT_LIMIT)


async def refresh_vault(bot: "WispBot", guild_id: int) -> None:
    """Repost the Leaderboard and Hall of Fame cards at the bottom of their
    threads where their text changed."""
    text = await render_leaderboard(bot, guild_id, discord.utils.utcnow())
    await repost_headed_in_thread(bot, guild_id, "vault_thread_id", text, _CARD)
    settings = await bot.settings.get(guild_id)
    if settings.hall_thread_id is not None:
        hall = await render_hall_of_fame(bot, guild_id)
        await repost_headed_in_thread(bot, guild_id, "hall_thread_id", hall, _HALL_CARD)


# ---
# Joining
# ---


async def _activate(
    bot: "WispBot", guild_id: int, user_id: int, now: datetime
) -> str | None:
    """Join the member in and return their welcome, or None if they had joined.

    Joining gives them `STARTER_COINS`; the welcome says so, with the AI
    disclaimer when they have not seen it yet.
    """
    if not await bot.players.activate(guild_id, user_id, now, coins=STARTER_COINS):
        return None
    coins = with_emoji(bot.emoji(MINI_COIN_EMOJI), f"{STARTER_COINS} WC")
    welcome = f"♪ You're on WiSP's radar now. Here's {coins} to start."
    if await bot.players.see_disclaimer(guild_id, user_id, now):
        welcome = f"{welcome}\n\n{DISCLAIMER}"
    return welcome


async def _ensure_room(interaction: discord.Interaction) -> None:
    """Make sure the member has their room; one that cannot be made is reported."""
    if interaction.guild is None:
        return
    try:
        await open_room(bot_of(interaction), interaction.guild, interaction.user)
    except (RoomError, discord.HTTPException) as error:
        await bot_of(interaction).report_error(
            interaction.guild, "making a room", error, where=where_of(interaction)
        )


async def _join(interaction: discord.Interaction) -> None:
    """Join the presser in, privately, with the care buttons to go on with."""
    guild_id = require_guild(interaction)
    await interaction.response.defer(ephemeral=True, thinking=True)
    welcome = await _activate(
        bot_of(interaction), guild_id, interaction.user.id, discord.utils.utcnow()
    )
    await say_privately(interaction, welcome or _ALREADY_JOINED, view=care_view())
    await _ensure_room(interaction)


class JoinWispButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(JOIN_ID),
):
    """The Join WiSP button, which joins its presser in as /wisp board does.

    Its custom id is fixed, so the button keeps working after the bot restarts.
    """

    def __init__(self) -> None:
        super().__init__(join_button())

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "JoinWispButton":
        """Rebuild the button after a restart."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Join in whoever pressed it."""
        await press(interaction, "the Join WiSP button", _join)


# ---
# Commands
# ---


@wisp.command(name="board", description="See the leaderboard and WiSP's versions.")
async def wisp_board(interaction: discord.Interaction["WispBot"]) -> None:
    """Show the Vault card to the member who asked, and join them in on first use.

    The first run also gives them `STARTER_COINS` and tells them so, with
    the AI disclaimer when they have not seen it yet. Every
    run makes sure they have their room. A room that cannot be made is
    reported and tried again next time; the board still shows. The board's
    buttons end with the help pings button when `board_toggle` shows one.
    """
    bot = interaction.client
    guild_id = require_guild(interaction)
    await interaction.response.defer(ephemeral=True)
    now = discord.utils.utcnow()
    welcome = await _activate(bot, guild_id, interaction.user.id, now)
    if welcome is not None:
        await say_privately(interaction, welcome)
    buttons = vault_buttons()
    if interaction.guild is not None and isinstance(interaction.user, discord.Member):
        holds = await board_toggle(bot, interaction.guild, interaction.user)
        if holds is not None:
            buttons[-1].append(HelpPingsButton(holds))
    await _ensure_room(interaction)
    await send_framed(
        functools.partial(interaction.followup.send, ephemeral=True),
        await render_leaderboard(bot, guild_id, now, private=True),
        buttons,
        allowed_mentions=_NO_PING,
        wait=True,
    )


async def setup(bot: "WispBot") -> None:
    """Register the Join WiSP button so it works after a restart.

    The command joins the shared group on import.
    """
    bot.add_dynamic_items(JoinWispButton)
