"""Gifts from the ViiBR Vault: the roll, Wisp's reaction and the Vault's gift list.

Buying a gift is giving it: there is no inventory. Whether he keeps it is a
gamble, decided by the Gifts cog's random source.
"""

import random
from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Final

import discord
from discord.ext import commands

from cogs.announce import post_in_house
from cogs.assets import gift_art, gift_kept_gif
from cogs.players import (
    Refusal,
    check_member,
    no_wisp_text,
    require_unfrozen,
    too_poor_text,
)
from cogs.studio import help_ping_role, with_caretaker_pings
from db.activity import InteractionKind
from db.gifts import tv_stages
from db.players import Player
from wisp.chores import is_napping
from wisp.gifts import (
    Episode,
    GiftState,
    Outcome,
    collection_of,
    decide,
    named,
    tv_line,
    with_article,
)
from wisp.life import (
    Life,
    Meter,
    Phase,
    add_growth,
    change_meter,
    has_sniffles,
    mood,
)
from wisp.lines import Moment
from wisp.rules import (
    BOND_PER_KEPT_GIFT,
    COLLECTION_BOND_BONUS,
    GIFT_BY_KEY,
    GIFT_COST,
    GROWTH_PER_BOND_MOMENT,
    WANTED_GIFT,
    WELLBEING_PER_GIFT,
    Gift,
    GiftCollection,
)
from wisp.text import Frame, count, meter_receipt, with_emoji
from wisp.voice import MINI_COIN_EMOJI

if TYPE_CHECKING:
    from app import WispBot

_BACK_IN_VAULT: Final = "♪ It's back in the ViiBR Vault."
_GAMBLE: Final = "ᵗʰᵉˢᵉ ᵃʳᵉ ᵃ ᵍᵃᵐᵇˡᵉ... ʰᵉ ᵐⁱᵍʰᵗ ⁿᵒᵗ ʷᵃⁿᵗ ⁱᵗ ᵗʰᵃᵗ ᵈᵃʸ"
_KEPT_TODAY: Final = (
    "WiSP already picked his treasures today. "
    "Anything you give him goes back to the Vault."
)
_HATCH_FIRST: Final = "He takes gifts once he has hatched"
_WATCHED: Final = "He watched this stage's episode. The next is for when he grows"
_COVERS: Final = "He's a star now! His magazine covers are on the Merch Table"
_CONTENT: Final = "Nothing special right now. A snack is always nice"
_PIN_TV_CONTEXT: Final = "pinning the episode on WiSP's TV"
_MOMENTS: Final = {
    Outcome.KEPT: Moment.GIFT_KEPT,
    Outcome.PASSED: Moment.GIFT_PASSED,
    Outcome.FULL: Moment.GIFT_FULL,
}

# ---
# The cog
# ---


class Gifts(commands.Cog):
    """Holds `rng`, the random source that decides whether Wisp keeps a gift."""

    def __init__(self, bot: "WispBot") -> None:
        self.bot = bot
        self.rng = random.Random()


def gift_rng(bot: "WispBot") -> random.Random:
    """The Gifts cog's random source.

    Raises:
        LookupError: The Gifts cog is not loaded.
    """
    cog = bot.get_cog(Gifts.__cog_name__)
    if not isinstance(cog, Gifts):
        raise LookupError("the Gifts cog is not loaded")
    return cog.rng


# ---
# Stock
# ---


def _living_id(life: Life | None) -> int | None:
    """The id of a living Wisp's life, or None when he is not alive."""
    if life is None or life.phase is not Phase.ALIVE:
        return None
    return life.id


async def _state(
    bot: "WispBot", guild_id: int, life: Life, life_id: int, now: datetime
) -> GiftState:
    kept = await bot.gifts.kept(guild_id, life_id)
    today = await bot.gifts.today(guild_id, life_id, now)
    return GiftState(
        frozenset(attempt.gift for attempt in kept),
        sum(not attempt.kept for attempt in today),
        sum(attempt.kept for attempt in today),
        life.stage,
        tv_stages(kept),
    )


async def todays_gifts(
    bot: "WispBot", guild_id: int, now: datetime
) -> GiftState | None:
    """The current life's gifts on the UTC day of `now`; None unless he is alive."""
    life = await bot.lives.current(guild_id)
    life_id = _living_id(life)
    if life is None or life_id is None:
        return None
    return await _state(bot, guild_id, life, life_id, now)


def wishes(frame: Frame, life: Life | None, state: GiftState | None) -> list[str]:
    """What Wisp wants right now, for the Vault's front page, each with the
    section that sells it.

    First medicine for a cold, then his show's next episode, then what his
    stage's collection still misses.
    """
    if life is None or state is None:
        return [frame.item(_HATCH_FIRST)]
    wanted = []
    if has_sniffles(life):
        wanted.append("Medicine for his cold! It's at the Snack Bar")
    if (episode := state.due_episode) is not None:
        wanted.append(
            f"He's begging for episode {episode.number} of {episode.show.name}! "
            "TV Shows are in This Stage"
        )
    collection = state.collection
    missing = [] if collection is None else _missing(state, collection)
    if collection is not None and missing:
        wanted.append(f"{collection.name}! {len(missing)} to go, in This Stage")
    return [frame.item(wish) for wish in wanted or [_CONTENT]]


def _missing(state: GiftState, collection: GiftCollection) -> list[Gift]:
    """The gifts of `collection` the Vault still sells."""
    return [gift for gift in collection.gifts if state.in_stock(gift)]


def stage_lines(
    bot: "WispBot", frame: Frame, life: Life | None, state: GiftState | None
) -> list[str]:
    """The Vault's This Stage lines in `frame`: the gifts of the stage he is at,
    one a line, then his TV Shows.

    Once he has kept all his gifts today, a line says so before anyone pays.
    """
    if life is None or state is None:
        return [frame.heading("Gifts", 0), frame.item(_HATCH_FIRST)]
    price = with_emoji(bot.emoji(MINI_COIN_EMOJI), f"{GIFT_COST} WC")
    lines = [frame.note(f"WiSP is {with_article(life.stage.label)} right now")]
    if (collection := state.collection) is None:
        lines.append(frame.note(_COVERS))
    else:
        lines.append(f"{frame.heading(collection.name, 0)} ・ {price} each")
        lines.append(frame.note(_GAMBLE))
        if state.is_full:
            lines.append(frame.note(_KEPT_TODAY))
        lines += [
            frame.item(with_emoji(bot.emoji(state.emoji_name(gift)), gift.title))
            for gift in _missing(state, collection)
        ] or [frame.item(f"He has all {count(len(collection.gifts), 'gift')}!")]
    tv = GIFT_BY_KEY[WANTED_GIFT]
    lines.append(f"{frame.heading(tv.title, 1)} ・ {price}")
    episode = state.due_episode
    playing = (
        _WATCHED
        if episode is None
        else f"Episode {episode.number} of {episode.show.name}. He always keeps it"
    )
    lines.append(frame.item(with_emoji(bot.emoji(state.emoji_name(tv)), playing)))
    return lines


def gift_options(bot: "WispBot", state: GiftState | None) -> list[discord.SelectOption]:
    """A select option for every gift that can be given now."""
    if state is None:
        return []
    return [
        discord.SelectOption(
            label=gift.title,
            value=gift.key,
            description=f"{GIFT_COST} WC",
            emoji=bot.emojis_by_name.get(state.emoji_name(gift)),
        )
        for gift in state.on_sale()
    ]


# ---
# Giving
# ---


@dataclass(frozen=True)
class GiftGiven:
    """A gift Wisp was given: what he did with it, his life, the giver and bond.

    `episode` is the one a kept TV Shows plays, else None.
    """

    gift: Gift
    outcome: Outcome
    completed: bool
    life: Life
    player: Player
    bond: int
    wellbeing_before: float
    episode: Episode | None = None


def _not_on_sale(state: GiftState, gift: Gift) -> str:
    """Why `gift` is not in the Vault now."""
    if gift.key == WANTED_GIFT:
        return (
            "♪ WiSP already watched this stage's episode. "
            "The next one is for when he grows."
        )
    collection = collection_of(gift)
    if gift.key in state.kept or collection.stage is None:
        return f"♪ WiSP already has the {gift.title}."
    return (
        f"♪ {collection.name} are for when WiSP is "
        f"{with_article(collection.stage.label)}."
    )


async def give_gift(
    bot: "WispBot",
    rng: random.Random,
    guild_id: int,
    member: discord.User | discord.Member,
    gift: Gift,
    now: datetime,
) -> GiftGiven:
    """Spend the member's points on a gift and let Wisp decide on it.

    Call this under the guild lock. He always keeps the `WANTED_GIFT` he
    asks for. Otherwise he passes when he already kept all
    GIFTS_KEPT_PER_DAY gifts today, and `rng` decides the rest. A kept gift
    gives bond outside the daily cap, a bond moment's growth, and the
    collection bonus when it finishes its collection. Every attempt counts
    as an interaction, fills his Wellbeing and ends its stretch, since its
    points are spent whatever he does with the gift.

    Raises:
        Refusal: The member is banned, cannot feed Wisp or is short of points,
            Wisp is not alive, he already has the gift, or it belongs to
            another of his stages. Nothing is spent then.
    """
    await require_unfrozen(bot, guild_id)
    player = await check_member(bot, guild_id, member, now)
    life = await bot.lives.current(guild_id)
    life_id = _living_id(life)
    if life is None or life_id is None:
        raise Refusal(no_wisp_text(life, "Gifts"))
    state = await _state(bot, guild_id, life, life_id, now)
    if not state.in_stock(gift):
        raise Refusal(_not_on_sale(state, gift))
    if not await bot.players.spend(guild_id, member.id, GIFT_COST):
        name = player.name or member.display_name
        line = bot.lines.pick(Moment.NOT_ENOUGH_POINTS, mood(life), name=name)
        raise Refusal(too_poor_text(bot, line, GIFT_COST, player.balance))
    outcome = decide(state, gift, rng)
    kept = outcome is Outcome.KEPT
    completed = kept and state.completes(gift)
    episode = state.due_episode if kept and gift.key == WANTED_GIFT else None
    bond = BOND_PER_KEPT_GIFT + (COLLECTION_BOND_BONUS if completed else 0)
    await bot.gifts.record(
        guild_id, life_id, member.id, gift.key, kept, now, stage=life.stage
    )
    await bot.activity_log.record_interaction(
        guild_id,
        life_id,
        member.id,
        InteractionKind.GIFT,
        BOND_PER_KEPT_GIFT if kept else 0,
        0,
        now,
    )
    before = life.wellbeing
    change_meter(life, Meter.WELLBEING, WELLBEING_PER_GIFT, ends_stretch=True)
    if kept:
        await bot.players.add_bond(guild_id, member.id, bond)
        add_growth(life, GROWTH_PER_BOND_MOMENT)
    await bot.lives.save(guild_id, life)
    await bot.beta.mark_active(guild_id, member.id, now)
    return GiftGiven(
        gift, outcome, completed, life, player, bond if kept else 0, before, episode
    )


def gift_note(given: GiftGiven) -> str:
    """What the gift did and what Wisp did with it, for the member who gave it."""
    title = given.gift.title
    gave = (
        f"♪ You gave WiSP {named(given.gift)}. "
        f"{meter_receipt('Wellbeing', given.wellbeing_before, given.life.wellbeing)}."
    )
    if given.outcome is Outcome.FULL:
        return (
            f"{gave}\n♪ WiSP already kept his gifts for today. "
            f"Your {title} is back in the Vault."
        )
    if given.outcome is Outcome.PASSED:
        return f"{gave}\n♪ WiSP passed on your {title}. It's back in the Vault."
    kept = f"{gave}\n♪ WiSP kept your {title} ・ bond +{given.bond}"
    if given.completed:
        return f"{kept} ・ {collection_of(given.gift).name} complete"
    return kept


async def announce_gift(
    bot: "WispBot", guild_id: int, given: GiftGiven, name: str
) -> None:
    """Tell Wisp's House about a gift, with its picture when he kept it.

    The post tags and pings the giver, so they see how Wisp took it, and says
    what the gift did for the whole House to see. A gift
    he keeps while he naps gets a sleepy line; one he passes on keeps its own
    line, so the post never says he hugged a gift that went back. Kept TV
    Shows show his stage's TV and play the episode they bought, with his
    fan's reaction: the post tags the helper role, with the Caretaker pings
    switch under it, and is pinned. A gift he keeps while awake is followed by
    his stage's happy gif (`GIFT_KEPT_GIFS`) in a post of its own.
    """
    feeling = mood(given.life)
    title = given.gift.title
    giver = given.player.user_id
    kept = given.outcome is Outcome.KEPT
    asleep = kept and is_napping(given.life)
    episode = given.episode
    wellbeing = meter_receipt("Wellbeing", given.wellbeing_before, given.life.wellbeing)
    bond = f" ・ bond +{given.bond}" if kept else ""
    if episode is not None and not asleep:
        reaction = bot.lines.pick(Moment.EPISODE_KEPT, feeling, name=name)
    else:
        moment = Moment.GIFT_ASLEEP if asleep else _MOMENTS[given.outcome]
        reaction = bot.lines.pick(moment, feeling, name=name, gift=title)
    lines = [
        f"♪ <@{giver}> gave WiSP {named(given.gift)} ・ {wellbeing}{bond}",
        reaction,
    ]
    if given.completed:
        collection = collection_of(given.gift).name
        lines.append(
            bot.lines.pick(
                Moment.COLLECTION_DONE, feeling, name=name, collection=collection
            )
        )
    stage = given.life.stage
    role_id = None
    if episode is not None:
        role_id = await help_ping_role(bot, guild_id, given.life)
        lines.append(_episode_line(episode, role_id))
    if not kept:
        lines.append(_BACK_IN_VAULT)
    posted = await post_in_house(
        bot,
        guild_id,
        "\n".join(lines),
        image=gift_art(given.gift, stage) if kept else None,
        view=None if role_id is None else with_caretaker_pings(),
        ping=giver,
        ping_role=role_id,
    )
    if posted is not None and episode is not None:
        await _pin_episode(bot, guild_id, given.life, posted, episode)
    happy = gift_kept_gif(stage) if kept and not asleep else None
    if posted is not None and happy is not None:
        await post_in_house(bot, guild_id, "", image=happy)


def _episode_line(episode: Episode, role_id: int | None) -> str:
    """The TV line, tagging the helper role first when there is one.

    The Caretakers are tagged so they can watch it before the TV quiz.
    """
    line = tv_line(episode)
    return line if role_id is None else f"<@&{role_id}> {line}"


async def _pin_episode(
    bot: "WispBot",
    guild_id: int,
    life: Life,
    posted: discord.Message,
    episode: Episode,
) -> None:
    """Pin the TV post, so members can find the episode to watch it later.

    Each episode keeps one pin: Wisp's older pinned post of the same episode,
    from an earlier life, is unpinned. A staff test life pins nothing, so it
    never takes a real episode's pin. A failure is reported, never raised.
    """
    if life.is_test:
        return
    try:
        async for old in posted.channel.pins(limit=None):
            if (
                old.id != posted.id
                and old.author.id == posted.author.id
                and episode.link in old.content
            ):
                await old.unpin()
        await posted.pin()
    except discord.HTTPException as error:
        await bot.report_error(bot.get_guild(guild_id), _PIN_TV_CONTEXT, error)


async def setup(bot: "WispBot") -> None:
    """Load the Gifts cog."""
    await bot.add_cog(Gifts(bot))
