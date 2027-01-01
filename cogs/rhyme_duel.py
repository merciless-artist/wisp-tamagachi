"""Rhyme Duel: one member and Wisp trade rhymes in the member's room.

A duel starts from /wisp play rhyme, or from the Rhyme Duel button in the
private games menu the Games button in `/wisp menu` opens. It is played in
the member's language: English, Spanish or French. Until they pick one, a
start posts the language picker in their room instead.
"""

import asyncio
import random
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from functools import partial
from typing import TYPE_CHECKING, Final

import discord
from discord import app_commands

from cogs.craving import CravingButton
from cogs.games import (
    ROOM_BUSY,
    check_game,
    craving_live,
    enter_room,
    reward_game,
    send_with_gg,
)
from cogs.groups import play, require_guild
from cogs.players import (
    EXPECTED_FAILURES,
    FROZEN_REASON,
    NOT_ALIVE_REASON,
    blocker_reason,
    bot_of,
    is_frozen,
    maybe_meet,
    member_blocker,
    press,
    report_failure,
    say_privately,
)
from cogs.slots import SlotsButton
from cogs.speech import PLAY_ID, games_button
from cogs.staff import is_known_staff
from cogs.vault import refresh_vault
from db.activity import InteractionKind
from wisp.duel_text import DUEL_TEXT, LANGUAGE_PICKER, DuelText
from wisp.language import LANGUAGE_NAMES, Language
from wisp.life import Life, Phase, mood
from wisp.limits import game_wait_line
from wisp.lines import RHYME_MOMENTS, Moment
from wisp.rhymes import (
    clean_word,
    opening_word,
    rhyme_kind,
    same_word_key,
    score,
    wisp_reply,
)
from wisp.rules import PLAYS_PER_DAY, RHYME_TURN
from wisp.text import (
    MESSAGE_LIMIT,
    SEPARATOR,
    clip,
    count,
    daily_reset,
    frame_of,
    text_length,
)

if TYPE_CHECKING:
    from app import WispBot

_NO_PING: Final = discord.AllowedMentions.none()
_CUT: Final = "..."
_RHYME_DUEL_ID: Final = "wisp:play:rhyme"
_PICK_A_GAME: Final = "♪ Pick a game to play with WiSP."

_BANNED: Final = "♪ WiSP is not dueling with you right now."
_NOT_COUNTED: Final = "♪ This duel didn't count toward his Wellbeing: "
_NO_RHYME: Final = "you didn't score a rhyme."
_LANGUAGE_ID: Final = re.compile(
    r"wisp:rhyme:lang:(?P<user_id>[0-9]+):(?P<lang>en|es|fr)"
)
_NOT_YOURS: Final = "♪ That button is for someone else."

# ---
# The duel
# ---


@dataclass(frozen=True)
class _Outcome:
    """How a duel ended: who got stuck and why, every word said and the score."""

    ending: Moment
    reason: str | None
    chain: list[str]
    points: int


def _bold(word: str) -> str:
    return f"**{word}**"


async def _duel(
    bot: "WispBot",
    thread: discord.Thread,
    user_id: int,
    life: Life,
    rng: random.Random,
    language: Language,
) -> _Outcome:
    """Trade rhymes in `language` until someone is stuck; only the player's
    messages count.

    Wisp opens with a word, then each turn the player must answer with one
    unused word that rhymes with the last one, within RHYME_TURN. A word is
    used when any spelling of it was said. Wisp's lines and the verdicts are
    in `language` too.
    """
    moments = RHYME_MOMENTS[language]
    text = DUEL_TEXT[language]
    chain = [await asyncio.to_thread(opening_word, rng, language=language)]
    points = 0
    opener = bot.lines.pick(moments.start, mood(life), word=_bold(chain[0]))
    await thread.send(
        f"{opener}\n{text.word_line.format(word=_bold(chain[0]))}",
        allowed_mentions=_NO_PING,
    )

    def is_turn(message: discord.Message) -> bool:
        return message.author.id == user_id and message.channel.id == thread.id

    while True:
        try:
            message = await bot.wait_for(
                "message", check=is_turn, timeout=RHYME_TURN.total_seconds()
            )
        except TimeoutError:
            return _Outcome(moments.player_stuck, text.timed_out, chain, points)
        answer = clean_word(message.content, language=language)
        if answer is None:
            return _Outcome(moments.player_stuck, text.not_one_word, chain, points)
        said = {same_word_key(word, language=language) for word in chain}
        if same_word_key(answer, language=language) in said:
            reason = text.already_used.format(answer=answer)
            return _Outcome(moments.player_stuck, reason, chain, points)
        kind = rhyme_kind(chain[-1], answer, language=language)
        if kind is None:
            reason = text.no_rhyme_with.format(answer=answer, word=chain[-1])
            return _Outcome(moments.player_stuck, reason, chain, points)
        chain.append(answer)
        points += score(kind)
        reply = wisp_reply(
            answer, set(chain), life.stage, len(chain) // 2, rng, language=language
        )
        if reply is None:
            return _Outcome(moments.wisp_stuck, None, chain, points)
        chain.append(reply)
        await thread.send(f"♪ {reply}", allowed_mentions=_NO_PING)


def summary_text(
    line: str,
    reason: str | None,
    chain: list[str],
    points: int,
    *,
    text: DuelText,
    divider: str = SEPARATOR,
) -> str:
    """The end of a duel: Wisp's line, `divider`, why it ended, the chain and
    the score line in `text`'s language.

    The oldest words are left out of the chain when it would not fit one message.
    If it still does not fit, the reason is cut short, and as a last resort the
    message itself. The message is measured by `text_length` and never cut
    inside a character.
    """
    reasons = [f"・{reason}"] if reason else []
    score_line = text.score_line.format(points=text.points(points))
    shown = chain
    while True:
        trimmed = "... " if len(shown) < len(chain) else ""
        chain_line = f"・{trimmed}{' ・ '.join(shown)}"
        summary = "\n".join([line, divider, *reasons, chain_line, score_line])
        overflow = text_length(summary) - MESSAGE_LIMIT
        if overflow <= 0:
            return summary
        kept = text_length(reasons[0]) - overflow - len(_CUT) if reasons else 0
        if shown:
            shown = shown[1:]
        elif kept > 0:
            reasons = [clip(reasons[0], kept) + _CUT]
        else:
            return clip(summary, MESSAGE_LIMIT)


# ---
# Before and after
# ---


@dataclass(frozen=True)
class _Played:
    """What a finished duel did: the best score and what to tell the player."""

    new_best: bool
    receipt: str


def _verdict(
    points: int,
    life: Life | None,
    frozen: bool,
    blocked: str | None,
    plays: int,
    now: datetime,
) -> tuple[Life, int] | str:
    """The living life and its id when the duel counts as play, else why not.

    `blocked` is why the player may not feed Wisp, or None when they may.
    """
    if points <= 0:
        return _NO_RHYME
    if life is None or life.id is None or life.phase is not Phase.ALIVE:
        return NOT_ALIVE_REASON
    if frozen:
        return FROZEN_REASON
    if blocked is not None:
        return blocked
    if plays >= PLAYS_PER_DAY:
        played = count(PLAYS_PER_DAY, "counted game")
        return f"you've already played {played} today (resets at {daily_reset(now)})."
    return life, life.id


async def _record_play(
    bot: "WispBot",
    guild_id: int,
    member: discord.User | discord.Member,
    points: int,
) -> _Played:
    """Count the duel as play and keep the score if it is the player's best.

    The play, with its bond, growth, care and Vault point, only counts when the
    player scored a rhyme, Wisp is alive and not frozen, the player can feed
    Wisp and has had fewer than PLAYS_PER_DAY counted games today. The best
    score is always kept. The receipt says what the duel did or exactly why it
    did not count.
    """
    now = discord.utils.utcnow()
    user_id = member.id
    async with bot.guild_lock(guild_id):
        plays = await bot.activity_log.plays_today(guild_id, user_id, now)
        blocker = await member_blocker(bot, guild_id, member, now)
        verdict = _verdict(
            points,
            await bot.lives.current(guild_id),
            await is_frozen(bot, guild_id),
            None if blocker is None else await blocker_reason(bot, guild_id, blocker),
            plays,
            now,
        )
        if isinstance(verdict, str):
            receipt = _NOT_COUNTED + verdict
        else:
            life, life_id = verdict
            reward = await reward_game(
                bot, guild_id, user_id, life, life_id, InteractionKind.PLAY, now
            )
            left = count(PLAYS_PER_DAY - plays - 1, "counted game")
            receipt = (
                f"♪ Your duel counted. {reward.wellbeing}. {reward.coins}. "
                f"{left} left today."
            )
        best = await bot.players.record_rhyme_score(guild_id, user_id, points)
        await bot.beta.mark_active(guild_id, user_id, now)
    return _Played(best, receipt)


async def _close_picker(
    interaction: discord.Interaction,
    picker: discord.Message,
    language: Language,
    thread: discord.Thread,
) -> None:
    """Turn the pressed language picker into a note of the choice, with no
    buttons left; a failure is reported and the duel goes on."""
    try:
        await picker.edit(content=DUEL_TEXT[language].picked, view=None)
    except discord.HTTPException as error:
        await bot_of(interaction).report_error(
            interaction.guild,
            "tidying the Rhyme Duel language picker",
            error,
            where=thread,
        )


async def _host(
    interaction: discord.Interaction,
    guild_id: int,
    chosen: Language | None,
    picker: discord.Message | None,
) -> None:
    """Run one duel for the member, or say why they cannot have one.

    The command, the Rhyme Duel button and the language buttons all come here,
    so all refuse the same way, a freeze, a nap and a room that can't open
    included. A freeze that starts during the duel keeps it from counting
    instead. The duel leaves the room open for the member's next game.

    Only once every check passes is a `chosen` language saved and the pressed
    `picker` closed. With nothing chosen the saved language is used, and a
    member who has none yet gets the language picker in their room instead of
    a duel.
    """
    bot = bot_of(interaction)
    user = interaction.user
    player = await bot.players.get(guild_id, user.id)
    life = await check_game(
        bot,
        guild_id,
        player,
        discord.utils.utcnow(),
        banned=_BANNED,
        things="Rhymes",
    )
    if isinstance(life, str):
        await say_privately(interaction, life)
        return
    thread = await enter_room(interaction)
    if thread is None:
        return
    if chosen is not None:
        await bot.players.set_rhyme_language(guild_id, user.id, chosen)
        if picker is not None:
            await _close_picker(interaction, picker, chosen, thread)
        language = chosen
    elif player.rhyme_language is None:
        await thread.send(
            LANGUAGE_PICKER, view=language_picker(user.id), allowed_mentions=_NO_PING
        )
        pick = f"♪ Pick a language for your Rhyme Duel in {thread.mention}."
        await say_privately(interaction, pick)
        return
    else:
        language = player.rhyme_language
    bot.game_gate.note_start(guild_id, user.id, discord.utils.utcnow())
    started = f"♪ Your Rhyme Duel is on in {thread.mention}."
    await say_privately(interaction, started)
    outcome = await _duel(bot, thread, user.id, life, random.Random(), language)
    line = bot.lines.pick(outcome.ending, mood(life))
    await send_with_gg(
        bot,
        thread,
        life,
        summary_text(
            line,
            outcome.reason,
            outcome.chain,
            outcome.points,
            text=DUEL_TEXT[language],
            divider=frame_of(bot.emoji).divider,
        ),
    )
    played = await _record_play(bot, guild_id, user, outcome.points)
    try:
        await thread.send(played.receipt, allowed_mentions=_NO_PING)
    except discord.HTTPException as error:
        await bot.report_error(
            interaction.guild, "sending a Rhyme Duel receipt", error, where=thread
        )
    if played.new_best:
        await refresh_vault(bot, guild_id)
    await maybe_meet(bot, guild_id, user.id, display_name=user.display_name)


# ---
# Starting a duel
# ---


async def start_duel(
    interaction: discord.Interaction,
    language: Language | None = None,
    picker: discord.Message | None = None,
) -> None:
    """Start a Rhyme Duel; a member's room runs one game at a time, a live
    Wisp's Craving included.

    A member whose last duel began less than their server's `game_gap` ago is
    told how long to wait; staff never wait. A start that is refused or only
    posts the language picker does not count as a duel.

    `language` is one the member just chose, saved once the duel may start,
    and `picker` is the language picker they chose it on.

    The answer is private. It is a new message even when a button was
    pressed, so the duel's receipt is added under it as for the command.
    """
    bot = bot_of(interaction)
    guild_id = require_guild(interaction)
    await interaction.response.defer(ephemeral=True, thinking=True)
    key = (guild_id, interaction.user.id)
    if key in bot.room_games:
        await say_privately(interaction, ROOM_BUSY)
        return
    bot.room_games.add(key)
    try:
        now = discord.utils.utcnow()
        if await craving_live(bot, guild_id, interaction.user.id, now):
            await say_privately(interaction, ROOM_BUSY)
            return
        if not await is_known_staff(bot, interaction.user):
            gap = timedelta(seconds=(await bot.limits(guild_id)).game_gap)
            left = bot.game_gate.wait_left(guild_id, interaction.user.id, now, gap)
            if left is not None:
                await say_privately(interaction, game_wait_line(left))
                return
        await _host(interaction, guild_id, language, picker)
    finally:
        bot.room_games.discard(key)


@play.command(name="rhyme", description="Trade rhymes with WiSP in a Rhyme Duel.")
@app_commands.describe(language="The language to rhyme in.")
@app_commands.choices(
    language=[
        app_commands.Choice(name=LANGUAGE_NAMES[choice], value=choice.value)
        for choice in Language
    ]
)
async def play_rhyme(
    interaction: discord.Interaction["WispBot"],
    language: app_commands.Choice[str] | None = None,
) -> None:
    """Start a Rhyme Duel for the member, in `language` from now on if given."""
    chosen = None if language is None else Language(language.value)
    await start_duel(interaction, chosen)


class RhymeDuelButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(_RHYME_DUEL_ID),
):
    """The Rhyme Duel button in the games menu; it starts a duel like the command.

    Its custom id is fixed, so the button keeps working after the bot restarts.
    """

    def __init__(self) -> None:
        super().__init__(
            discord.ui.Button(
                label="Rhyme Duel",
                style=discord.ButtonStyle.primary,
                custom_id=_RHYME_DUEL_ID,
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "RhymeDuelButton":
        """Rebuild the button after a restart."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Start a Rhyme Duel for whoever pressed it."""
        await press(interaction, "the Rhyme Duel button", start_duel)


# ---
# The language picker
# ---


class RhymeLanguageButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=_LANGUAGE_ID,
):
    """One language on a member's language picker, which only they can press.

    Pressing it starts a duel in that language, saved once the duel may start.
    The member's id and the language are in the custom id, so the button keeps
    working after the bot restarts.
    """

    def __init__(self, user_id: int, language: Language) -> None:
        super().__init__(
            discord.ui.Button(
                label=LANGUAGE_NAMES[language],
                style=discord.ButtonStyle.primary,
                custom_id=f"wisp:rhyme:lang:{user_id}:{language.value}",
            )
        )
        self.user_id = user_id
        self.language = language

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "RhymeLanguageButton":
        """Rebuild the button from the member id and language in its custom id."""
        return cls(int(match["user_id"]), Language(match["lang"]))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        """Turn away anyone but its member; a failure is reported."""
        if interaction.user.id == self.user_id:
            return True
        try:
            await interaction.response.send_message(_NOT_YOURS, ephemeral=True)
        except EXPECTED_FAILURES as error:
            await report_failure(interaction, "the Rhyme Duel language button", error)
        return False

    async def callback(self, interaction: discord.Interaction) -> None:
        """Start a duel in this language for the member."""
        await press(
            interaction,
            "the Rhyme Duel language button",
            partial(start_duel, language=self.language, picker=interaction.message),
        )


def language_picker(user_id: int) -> discord.ui.View:
    """The member's language picker: one button per language, in `Language`
    order."""
    view = discord.ui.View(timeout=None)
    for language in Language:
        view.add_item(RhymeLanguageButton(user_id, language))
    return view


# ---
# The games menu
# ---


async def _offer_games(interaction: discord.Interaction) -> None:
    """Show the presser the games they can play with Wisp, privately.

    The menu is a follow-up sent with `wait`, so discord.py files its view
    under the menu's own message id. Its buttons are persistent and work
    after the view times out; filed under the shared key a direct answer
    gets, the timeout could unregister the Rhyme Duel button for everyone.
    """
    await interaction.response.defer(ephemeral=True, thinking=True)
    view = discord.ui.View(timeout=None)
    view.add_item(RhymeDuelButton())
    view.add_item(CravingButton())
    view.add_item(SlotsButton())
    await interaction.followup.send(
        _PICK_A_GAME, view=view, ephemeral=True, allowed_mentions=_NO_PING, wait=True
    )


class PlayButton(
    discord.ui.DynamicItem[discord.ui.Button["discord.ui.View"]],
    template=re.compile(PLAY_ID),
):
    """The Games button in `/wisp menu`; it opens the games menu privately.

    Its custom id is fixed, so the button keeps working after the bot restarts.
    """

    def __init__(self) -> None:
        super().__init__(games_button())

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Item[discord.ui.View],
        match: re.Match[str],
        /,
    ) -> "PlayButton":
        """Rebuild the button after a restart."""
        return cls()

    async def callback(self, interaction: discord.Interaction) -> None:
        """Open the games menu for whoever pressed it."""
        await press(interaction, "the Games button", _offer_games)


async def setup(bot: "WispBot") -> None:
    """Register the game buttons so they still work after a restart.

    The command joins the shared groups on import.
    """
    bot.add_dynamic_items(PlayButton, RhymeDuelButton, RhymeLanguageButton)
