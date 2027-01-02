"""The slot machine: a spin for each of a member's first tracks of the day.

A member's first SLOT_SPINS_PER_DAY tracks fed each UTC day earn a spin each.
The Slots button in the games menu (or /wisp play slots) spins, and the
result is posted in the member's room as Myra's gif for it, with what it paid
and a Spin again button while they have spins left. A spin a viibrmusic.com
track earned pays SLOT_VIIBR_MULTIPLIER times as much, rounded up. Winnings
are points, like every other reward.
"""

import random
import re
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Final

import discord

from cogs.assets import ASSETS_DIR
from cogs.games import enter_room
from cogs.groups import play, require_guild
from cogs.pictures import Picture, art_kwargs
from cogs.players import (
    EXPECTED_FAILURES,
    FROZEN_REASON,
    bot_of,
    is_frozen,
    press,
    report_failure,
    say_privately,
)
from cogs.rooms import NOT_JOINED
from wisp.links import TrackKind
from wisp.rules import SLOT_SPINS_PER_DAY, SLOT_VIIBR_MULTIPLIER
from wisp.slots import Result, Spin, payout, spin
from wisp.text import daily_reset

if TYPE_CHECKING:
    from app import WispBot

_NO_PING: Final = discord.AllowedMentions.none()
_SLOTS_ID: Final = "wisp:play:slots"
_AGAIN_TEMPLATE: Final = re.compile(r"wisp:slots:again:(?P<user>\d+)")
SLOT_GIFS: Final = ASSETS_DIR / "slotmachine"
"""The folder under ASSETS with Myra's gif for every slot machine result."""

_BANNED: Final = "♪ WiSP is not letting you near the slot machine right now."
_NO_SPINS: Final = (
    f"♪ Feed WiSP a track to earn a spin. Your first {SLOT_SPINS_PER_DAY} "
    "tracks each day earn one each."
)
_SOMEONE_ELSES: Final = "♪ That's someone else's slot machine."
_RNG: Final = random.Random()


def gif_path(landed: Spin) -> Path:
    """Myra's gif for where a spin landed."""
    return SLOT_GIFS / f"{landed.gif}.gif"


def pay_text(landed: Spin, viibr: bool, points: int) -> str:
    """What a spin paid, with the ViiBR bonus worked out when there was one."""
    if landed.result is Result.LOSS:
        return "no luck this time"
    if not viibr:
        return f"+{points} WC"
    multiplier = float(SLOT_VIIBR_MULTIPLIER)
    return f"+{landed.base_points} WC x{multiplier:g} ViiBR bonus = +{points} WC"


def spins_left_text(earned: int, used: int, now: datetime) -> str:
    """How many spins the member has left today, or how to get more."""
    left = earned - used
    if left > 0:
        return f"{left} spin{'' if left == 1 else 's'} left today."
    if earned < SLOT_SPINS_PER_DAY:
        return "Feed WiSP another track for another spin."
    return f"That's all {SLOT_SPINS_PER_DAY} spins for today. More {daily_reset(now)}."


# ---
# Spinning
# ---


async def _refusal(
    bot: "WispBot", guild_id: int, user_id: int, now: datetime
) -> str | None:
    """Why the member can't spin right now, or None when they can."""
    player = await bot.players.get(guild_id, user_id)
    if player.is_banned(now):
        return _BANNED
    if player.activated_at is None:
        return f"♪ {NOT_JOINED}"
    if await is_frozen(bot, guild_id):
        return f"♪ {FROZEN_REASON}"
    return None


async def _spin(
    interaction: discord.Interaction, guild_id: int, *, from_menu: bool
) -> None:
    """Take one of the member's spins and post it in their room.

    The spins are counted and taken under the guild lock, so two quick presses
    never spend the same spin. `from_menu` tells the member privately where
    the result went; a Spin again press is already in the room.
    """
    bot = bot_of(interaction)
    user = interaction.user
    now = discord.utils.utcnow()
    refusal = await _refusal(bot, guild_id, user.id, now)
    if refusal is not None:
        await say_privately(interaction, refusal)
        return
    room = await enter_room(interaction)
    if room is None:
        return
    async with bot.guild_lock(guild_id):
        tracks = await bot.activity_log.first_tracks_today(
            guild_id, user.id, now, SLOT_SPINS_PER_DAY
        )
        used = await bot.slots.spins_today(guild_id, user.id, now)
        if used >= len(tracks):
            landed = None
        else:
            landed = spin(_RNG)
            viibr = tracks[used] is TrackKind.VIIBR
            points = payout(landed.base_points, viibr)
            await bot.slots.record(guild_id, user.id, landed, viibr, points, now)
            if points:
                await bot.players.add_points(guild_id, user.id, points)
    if landed is None:
        text = (
            _NO_SPINS
            if len(tracks) < SLOT_SPINS_PER_DAY
            else f"♪ {spins_left_text(len(tracks), used, now)}"
        )
        await say_privately(interaction, text)
        return
    text = (
        f"♪ {user.mention} spun the slots ・ {pay_text(landed, viibr, points)}\n"
        f"{spins_left_text(len(tracks), used + 1, now)}"
    )
    view = discord.ui.View(timeout=None)
    if used + 1 < len(tracks):
        view.add_item(SpinAgainButton(user.id))

    async def send(art: discord.File | None) -> discord.Message:
        return await room.send(
            text, view=view, allowed_mentions=_NO_PING, **art_kwargs("file", art)
        )

    await Picture(bot, guild_id, room, "slots", "slot machine").attach(
        gif_path(landed), send
    )
    if from_menu:
        await say_privately(interaction, f"♪ Your spin is in {room.mention}.")


async def start_slots(interaction: discord.Interaction) -> None:
    """Spin from the games menu or the command; the answer is private."""
    guild_id = require_guild(interaction)
    await interaction.response.defer(ephemeral=True, thinking=True)
    await _spin(interaction, guild_id, from_menu=True)


@play.command(name="slots", description="Spin the slot machine with a spin you earned.")
async def play_slots(interaction: discord.Interaction["WispBot"]) -> None:
    """Spin the slot machine for the member."""
    await start_slots(interaction)


# ---
# Buttons
# ---


class SlotsButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(_SLOTS_ID),
):
    """The Slots button in the games menu, and Spin under a track that earned a
    spin in Mealtime; it spins like the command.

    Its custom id is fixed, so the button keeps working after the bot restarts,
    whatever its label.
    """

    def __init__(self, label: str = "Slots") -> None:
        super().__init__(
            discord.ui.Button(
                label=label,
                style=discord.ButtonStyle.primary,
                custom_id=_SLOTS_ID,
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "SlotsButton":
        """Rebuild the button after a restart."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Spin for whoever pressed it."""
        await press(interaction, "the Slots button", start_slots)


class SpinAgainButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=_AGAIN_TEMPLATE,
):
    """The Spin again button under a spin, which only its member may press.

    The member's id is in its custom id, so it keeps working after a restart.
    Pressing it takes the button off that spin before spinning again.
    """

    def __init__(self, user_id: int) -> None:
        super().__init__(
            discord.ui.Button(
                label="Spin again",
                style=discord.ButtonStyle.primary,
                custom_id=f"wisp:slots:again:{user_id}",
            )
        )
        self.user_id = user_id

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "SpinAgainButton":
        """Rebuild the button a press reached."""
        return cls(int(match["user"]))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        """Turn away anyone but the spin's member, privately."""
        if interaction.user.id == self.user_id:
            return True
        try:
            await interaction.response.send_message(_SOMEONE_ELSES, ephemeral=True)
        except EXPECTED_FAILURES as error:
            await report_failure(interaction, "the Spin again button", error)
        return False

    async def callback(self, interaction: discord.Interaction) -> None:
        """Spin again for the member."""

        async def again(pressed: discord.Interaction) -> None:
            guild_id = require_guild(pressed)
            await pressed.response.defer()
            await pressed.edit_original_response(view=None)
            await _spin(pressed, guild_id, from_menu=False)

        await press(interaction, "the Spin again button", again)


async def setup(bot: "WispBot") -> None:
    """Register the slot buttons so they work after a restart.

    The command joins the shared groups on import.
    """
    bot.add_dynamic_items(SlotsButton, SpinAgainButton)
