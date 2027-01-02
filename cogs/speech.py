"""Wisp's AI voice in Discord: the provider chain, outages and talk in his House."""

import logging
import random
from collections import deque
from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Final

import discord

from ai.chain import AllProvidersFailed
from ai.prompt import Prompt
from wisp.rules import (
    CONTEXT_LINES,
    POKE_STREAK_GAP,
    TALK_COOLDOWN,
    Stage,
)
from wisp.voice import (
    STAGE_DANCES,
    STAGE_FACES,
    ChatLine,
    Reply,
    echoes,
    parse_reply,
)

if TYPE_CHECKING:
    from app import WispBot

log = logging.getLogger("wisp")

POKE_ID: Final = "wisp:poke"
FEED_ID: Final = "wisp:feed"
VAULT_ID: Final = "wisp:vault"
CARDS_ID: Final = "wisp:cards"
PLAY_ID: Final = "wisp:play"
JOIN_ID: Final = "wisp:join"
MENU_ID: Final = "wisp:menu"
VAULT_LABEL: Final = "ViiBR Vault"
_OUTAGE_STREAK: Final = "ai"
_CONTEXT: Final = "WiSP's AI voice"
# Tries for a line that doesn't just parrot the chat back.
_ECHO_TRIES: Final = 2

# ---
# Asking the AI
# ---


def expressions(bot: "WispBot", stage: Stage) -> list[str]:
    """Myra's faces for hatched Wisp at `stage`, in order, where uploaded."""
    return [name for name in STAGE_FACES.get(stage, ()) if name in bot.emojis_by_name]


def dances(bot: "WispBot", stage: Stage) -> list[str]:
    """Myra's dance emojis for Wisp at `stage`, in order, where uploaded."""
    return [name for name in STAGE_DANCES.get(stage, ()) if name in bot.emojis_by_name]


async def ai_reply(
    bot: "WispBot",
    guild: discord.Guild | None,
    prompt: Prompt,
    heard: Sequence[str] = (),
    *,
    light: bool = False,
) -> Reply | None:
    """Ask Wisp's AI voice for a line, cleaned for posting.

    A `light` line, such as a poke's reaction or a chime-in, asks the chain's
    light providers first (see `AIChain.order`).

    A line that only parrots one of the `heard` lines back (see
    `wisp.voice.echoes`) is asked for once more, then dropped.
    Returns None when every provider failed or no words were left after
    cleaning. An outage is reported in Wisp's House once per streak per guild,
    and the next answer ends the streak.
    """
    for _ in range(_ECHO_TRIES):
        try:
            raw = await (
                bot.ai.complete(prompt, light=True)
                if light
                else bot.ai.complete(prompt)
            )
        except AllProvidersFailed as error:
            await _report_outage(bot, guild, error)
            return None
        if guild is not None:
            bot.failing_displays.discard((guild.id, _OUTAGE_STREAK))
        reply = parse_reply(raw, bot.emoji)
        if not reply.text:
            return None
        if not echoes(reply.text, heard):
            return reply
        log.warning("Dropped an AI line that parroted the chat: %r", reply.text)
    return None


async def _report_outage(
    bot: "WispBot", guild: discord.Guild | None, error: AllProvidersFailed
) -> None:
    """Report that the AI voice is down, unless this guild's streak was reported."""
    if guild is not None:
        key = (guild.id, _OUTAGE_STREAK)
        if key in bot.failing_displays:
            return
        bot.failing_displays.add(key)
    await bot.report_error(guild, _CONTEXT, error)


# ---
# Talk in the House
# ---


class HouseTalk:
    """What Wisp keeps in memory about talk in each guild's House.

    Mentions and pokes share one TALK_COOLDOWN per member, so neither can be
    used to get round the other. `rng` rolls how he takes each poke.
    """

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng if rng is not None else random.Random()
        self._chat: dict[int, deque[ChatLine]] = {}
        self._answered_at: dict[tuple[int, int], datetime] = {}
        self._stirred_at: dict[int, datetime] = {}
        self._pokes: dict[tuple[int, int], tuple[datetime, int]] = {}

    def hear(self, guild_id: int, line: ChatLine) -> tuple[ChatLine, ...]:
        """Add a line to the House's recent chat; return the lines before it."""
        chat = self._chat.setdefault(guild_id, deque(maxlen=CONTEXT_LINES))
        earlier = tuple(chat)
        chat.append(line)
        return earlier

    def chat(self, guild_id: int) -> tuple[ChatLine, ...]:
        """The House's recent chat, oldest first."""
        return tuple(self._chat.get(guild_id, ()))

    def stir(self, guild_id: int, now: datetime) -> None:
        """Note that a member said something in the House or poked Wisp."""
        self._stirred_at[guild_id] = now

    def quiet_for(self, guild_id: int, now: datetime) -> timedelta | None:
        """How long since a member last stirred the House; None if none has."""
        stirred = self._stirred_at.get(guild_id)
        return None if stirred is None else now - stirred

    def take_turn(self, guild_id: int, user_id: int, now: datetime) -> bool:
        """Claim an answer for the member; False within TALK_COOLDOWN of the last."""
        key = (guild_id, user_id)
        last = self._answered_at.get(key)
        if last is not None and now - last < TALK_COOLDOWN:
            return False
        self._answered_at[key] = now
        return True

    def poke(self, guild_id: int, user_id: int, now: datetime) -> int:
        """Count the member's poke; return how many they have made in a row.

        A poke within POKE_STREAK_GAP of the member's last one adds to their
        streak; a later one starts a new streak at 1.
        """
        key = (guild_id, user_id)
        last = self._pokes.get(key)
        streak = last[1] + 1 if last and now - last[0] < POKE_STREAK_GAP else 1
        self._pokes[key] = (now, streak)
        return streak


def poke_button(label: str = "Poke WiSP") -> "discord.ui.Button[discord.ui.View]":
    """The Poke Wisp button. Presses reach `PokeButton` by its custom id."""
    return discord.ui.Button(
        label=label, style=discord.ButtonStyle.secondary, custom_id=POKE_ID
    )


def feed_button() -> "discord.ui.Button[discord.ui.View]":
    """The Feed WiSP button. Presses reach `FeedButton` by its custom id."""
    return discord.ui.Button(
        label="Feed WiSP", style=discord.ButtonStyle.success, custom_id=FEED_ID
    )


def vault_button(
    label: str = "Shop the Vault",
) -> "discord.ui.Button[discord.ui.View]":
    """The Vault button. Presses reach `ShopButton` by its custom id."""
    return discord.ui.Button(
        label=label, style=discord.ButtonStyle.primary, custom_id=VAULT_ID
    )


def games_button() -> "discord.ui.Button[discord.ui.View]":
    """The Games button. Presses reach `PlayButton` by its custom id."""
    return discord.ui.Button(
        label="Games", style=discord.ButtonStyle.primary, custom_id=PLAY_ID
    )


def join_button() -> "discord.ui.Button[discord.ui.View]":
    """The Join WiSP button. Presses reach `JoinWispButton` by its custom id."""
    return discord.ui.Button(
        label="Join WiSP", style=discord.ButtonStyle.success, custom_id=JOIN_ID
    )


def menu_button() -> "discord.ui.Button[discord.ui.View]":
    """The Everything else button. Presses reach `MenuButton` by its custom id."""
    return discord.ui.Button(
        label="Everything else",
        style=discord.ButtonStyle.secondary,
        custom_id=MENU_ID,
    )


def house_view(*buttons: "discord.ui.Button[discord.ui.View]") -> discord.ui.View:
    """A view of `buttons` in one row, for a post in Wisp's House.

    Their custom ids are fixed, so they keep working after a restart.
    """
    view = discord.ui.View(timeout=None)
    for button in buttons:
        view.add_item(button)
    return view


def poke_view() -> discord.ui.View:
    """A view with just the Poke Wisp button, for posts in Wisp's House."""
    return house_view(poke_button())


def care_view() -> discord.ui.View:
    """Every way to look after him at once: feed, poke, the Vault and games,
    then the whole menu."""
    return house_view(
        feed_button(),
        poke_button(),
        vault_button(VAULT_LABEL),
        games_button(),
        menu_button(),
    )
