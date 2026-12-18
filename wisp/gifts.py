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

    `kept` holds the keys of the gifts he kept this life, `passed_today` and
    `kept_today` how many gifts he passed on and kept today, and `stage` the
    stage he is at, which decides what the Vault sells and how a growing gift
    looks. `tv_stages` are the stages he was at each time he kept his
    `WANTED_GIFT` TV Shows this life, one per episode he watched.
    """

    kept: frozenset[str]
    passed_today: int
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
        """Whether the Vault sells this gift now.

        It does at the gift's own stage until he keeps it. TV Shows come back
        for every episode: they are in stock while one is due at his stage
        (`due_episode`).
        """
        if gift.key == WANTED_GIFT:
            return self.due_episode is not None
        at_its_stage = collection_of(gift).stage is self.stage
        return at_its_stage and gift.key not in self.kept

    @property
    def due_episode(self) -> "Episode | None":
        """The episode TV Shows would play now; see `due_episode`."""
        return due_episode(self.stage, self.tv_stages)

    @property
    def collection(self) -> GiftCollection | None:
        """The collection of his stage, or None when it has none of its own."""
        return next(
            (group for group in GIFT_COLLECTIONS if group.stage is self.stage), None
        )

    def on_sale(self) -> list[Gift]:
        """Every gift the Vault sells now, in catalog order."""
        return [
            gift
            for collection in GIFT_COLLECTIONS
            for gift in collection.gifts
            if self.in_stock(gift)
        ]

    def completes(self, gift: Gift) -> bool:
        """Whether keeping this gift would finish its collection.

        TV Shows never do: he watches them, he does not collect them.
        """
        if gift.key == WANTED_GIFT or gift.key in self.kept:
            return False
        return all(
            other.key == gift.key or other.key in self.kept
            for other in collection_of(gift).gifts
        )


def collection_of(gift: Gift) -> GiftCollection:
    """The collection a gift belongs to."""
    return next(group for group in GIFT_COLLECTIONS if group.key == gift.collection)


def like_chance(state: GiftState) -> float:
    """His chance of keeping the next gift on a day he is not full yet.

    Each gift he passed on today makes him `GIFT_LIKE_RISE` more open to the
    next.
    """
    return min(1.0, GIFT_LIKE_CHANCE + GIFT_LIKE_RISE * state.passed_today)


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

    @property
    def plot(self) -> str:
        """What happens in this episode."""
        return self.show.plots[self.number - 1]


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


def watched_episodes(tv_stages: Sequence[Stage]) -> list[Episode]:
    """The episodes he has watched this life, in `TV_SHOWS` order.

    Each of `tv_stages` bought him the next episode of that stage's show.
    """
    return [
        Episode(show, number, link)
        for show in TV_SHOWS
        for number, link in enumerate(
            show.episodes[: sum(stage in show.stages for stage in tv_stages)], 1
        )
    ]


def tv_memory(episodes: Sequence[Episode]) -> str:
    """What he knows of his shows for a prompt, or "" before his first episode."""
    if not episodes:
        return ""
    return "\n".join(
        [
            "Episodes of your shows you have watched on your TV, and all you "
            "know of what happens in them. Talk about them like a fan, and "
            "never make up anything else that happens:",
            *(
                f"- {episode.show.name}, episode {episode.number}: {episode.plot}"
                for episode in episodes
            ),
        ]
    )


def tv_line(episode: Episode) -> str:
    """The House line that says what is on his TV now."""
    return (
        f"♪ Now on WiSP's TV: {episode.show.name}, episode {episode.number}\n"
        f"{episode.link}"
    )
