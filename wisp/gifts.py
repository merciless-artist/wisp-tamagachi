"""Gifts for Wisp: what the Vault has in stock and whether he keeps one.

Pure game logic. Nothing here touches the database, Discord or the clock.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum, auto

from wisp.rules import (
    GIFT_COLLECTIONS,
    GIFT_LIKE_CHANCE,
    GIFT_LIKE_RISE,
    GIFTS_KEPT_PER_DAY,
    TV_SHOWS,
    WANTED_GIFT,
    Gift,
    GiftCollection,
    Stage,
    TvShow,
)

_VOWELS = frozenset("AEIOUaeiou")
# Letters whose names start with a vowel sound: "an L Block", "an S Block".
_VOWEL_LETTERS = frozenset("AEFHILMNORSX")


class Outcome(StrEnum):
    """What Wisp does with a gift."""

    KEPT = auto()
    PASSED = auto()
    FULL = auto()


@dataclass(frozen=True)
class GiftState:
    """The gifts of one life on one UTC day.

    `kept` holds the keys of the gifts he kept this life, `given_today` the keys
    of the collections someone gave from today, `kept_today` how many gifts
    he kept today, and `stage` the stage he is at, which a growing gift's
    look follows. `tv_stages` are the stages he was at each time he kept his
    `WANTED_GIFT` TV Shows this life, one per episode he watched.
    """

    kept: frozenset[str]
    given_today: frozenset[str]
    kept_today: int
    stage: Stage
    tv_stages: tuple[Stage, ...] = ()

    @property
    def is_full(self) -> bool:
        """Whether he kept all GIFTS_KEPT_PER_DAY gifts today."""
        return self.kept_today >= GIFTS_KEPT_PER_DAY

    def emoji_name(self, gift: Gift) -> str:
        """Name of the app emoji that shows `gift` now."""
        return gift.emoji_name(self.stage)

    def in_stock(self, gift: Gift) -> bool:
        """Whether the Vault still has this gift: he has not kept it this life.

        TV Shows come back for every episode: they are in stock while one is
        due at his stage (`due_episode`).
        """
        if gift.key == WANTED_GIFT:
            return self.due_episode is not None
        return gift.key not in self.kept

    @property
    def due_episode(self) -> "Episode | None":
        """The episode TV Shows would play now; see `due_episode`."""
        return due_episode(self.stage, self.tv_stages)

    def is_open(self, collection: GiftCollection) -> bool:
        """Whether nobody has given from this collection today."""
        return collection.key not in self.given_today

    def can_give(self, gift: Gift) -> bool:
        """Whether a member can give this gift now."""
        return self.in_stock(gift) and self.is_open(collection_of(gift))

    def offered_from(self, collection: GiftCollection) -> list[Gift]:
        """The collection's gifts that can be given now, in catalog order."""
        return [gift for gift in collection.gifts if self.can_give(gift)]

    def completes(self, gift: Gift) -> bool:
        """Whether keeping this gift would finish its collection.

        Only a gift he has not kept yet can: a second TV Shows finishes nothing.
        """
        if gift.key in self.kept:
            return False
        collection = collection_of(gift)
        return all(
            other.key == gift.key or other.key in self.kept
            for other in collection.gifts
        )


def collection_of(gift: Gift) -> GiftCollection:
    """The collection a gift belongs to."""
    return next(group for group in GIFT_COLLECTIONS if group.key == gift.collection)


def like_chance(state: GiftState) -> float:
    """His chance of keeping the next gift on a day he is not full yet.

    Every gift given today, one per collection, was kept or passed on; each
    one passed on makes him `GIFT_LIKE_RISE` more open to the next.
    """
    passed_today = len(state.given_today) - state.kept_today
    return min(1.0, GIFT_LIKE_CHANCE + GIFT_LIKE_RISE * passed_today)


def decide(state: GiftState, gift: Gift, rng: random.Random) -> Outcome:
    """Whether he keeps `gift`: full once he kept enough today, else a roll.

    The `WANTED_GIFT` he asks for at each stage is always kept, full or not.
    """
    if gift.key == WANTED_GIFT:
        return Outcome.KEPT
    if state.is_full:
        return Outcome.FULL
    return Outcome.KEPT if rng.random() < like_chance(state) else Outcome.PASSED


def with_article(title: str) -> str:
    """`title` after "a", or "an" before a vowel sound.

    A first word that is a single letter is read as the letter's name, so it
    is "an L Block" but "a T Block".
    """
    first = title.split(" ", 1)[0]
    vowels = _VOWEL_LETTERS if len(first) == 1 else _VOWELS
    return f"an {title}" if first[:1] in vowels else f"a {title}"


def named(gift: Gift) -> str:
    """One gift as messages name it after "gave Wisp".

    "a Red Book" or "an Arcade"; a plural title stands alone, as "TV Shows".
    """
    return gift.title if gift.plural else with_article(gift.title)


@dataclass(frozen=True)
class Episode:
    """One episode on Wisp's TV: its show, its number from 1 and its link."""

    show: TvShow
    number: int
    link: str


def show_at(stage: Stage) -> TvShow | None:
    """The show his TV plays at `stage`, or None as an egg."""
    return next((show for show in TV_SHOWS if stage in show.stages), None)


def due_episode(stage: Stage, tv_stages: Sequence[Stage]) -> Episode | None:
    """The episode TV Shows bought now would play, or None when none is due.

    He watches one episode a stage, each bought with TV Shows: `tv_stages`
    are the stages he bought them at. The show is his stage's, and the
    episode is the next one of it he has not seen, so a stage nobody bought
    one at skips no episode. None as an egg, once this stage's episode was
    bought, or after the show's last episode.
    """
    show = show_at(stage)
    if show is None or stage in tv_stages:
        return None
    seen = sum(each in show.stages for each in tv_stages)
    if seen >= len(show.episodes):
        return None
    return Episode(show, seen + 1, show.episodes[seen])


def tv_line(episode: Episode) -> str:
    """The House line that says what is on his TV now."""
    return (
        f"♪ Now on Wisp's TV: {episode.show.name}, episode {episode.number}\n"
        f"{episode.link}"
    )
