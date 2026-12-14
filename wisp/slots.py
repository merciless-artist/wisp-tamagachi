"""The slot machine: what a spin lands on and what it pays.

Nothing here touches Discord or the database. Myra drew a gif for every
result, each landing on its symbols with the base points written in, so a
spin picks a result and the gif shows it.
"""

import math
import random
from dataclasses import dataclass
from enum import StrEnum, auto
from typing import Final

from wisp.rules import (
    SLOT_LOSS_WEIGHT,
    SLOT_PAYOUTS,
    SLOT_VIIBR_MULTIPLIER,
    SLOT_WILD_WEIGHTS,
    SLOT_WIN_WEIGHTS,
    SlotSymbol,
)

LOSS_GIFS: Final = tuple(f"losses/loss-{number}" for number in range(1, 9))
"""Myra's losing spins under ASSETS/slotmachine, one picked at random."""
_WIN_GIFS: Final = {
    symbol: (
        "wins/jackpot-V" if symbol is SlotSymbol.VIIBR else f"wins/win-{symbol.value}"
    )
    for symbol in SlotSymbol
}
_WILD_GIFS: Final = {
    SlotSymbol.NOU: "wins/wild-1",
    SlotSymbol.NOTE: "wins/wild-2",
    SlotSymbol.HELMET: "wins/wild-3",
    SlotSymbol.CD: "wins/wild-4",
}
"""The wild wins Myra drew: a bomb turning into the third symbol."""


class Result(StrEnum):
    """How a spin ended."""

    LOSS = auto()
    WIN = auto()
    WILD = auto()
    JACKPOT = auto()


@dataclass(frozen=True)
class Spin:
    """Where a spin landed: its result, the matched symbol and its gif.

    `gif` is the path under ASSETS/slotmachine without ".gif". A loss has no
    symbol.
    """

    result: Result
    symbol: SlotSymbol | None
    gif: str

    @property
    def base_points(self) -> int:
        """The points the gif shows, before any ViiBR bonus."""
        return 0 if self.symbol is None else SLOT_PAYOUTS[self.symbol]


def _outcomes() -> list[tuple[Spin | None, int]]:
    """Every result with its weight; None is a loss, whose gif is picked later."""
    outcomes: list[tuple[Spin | None, int]] = [(None, SLOT_LOSS_WEIGHT)]
    for symbol, weight in SLOT_WIN_WEIGHTS.items():
        result = Result.JACKPOT if symbol is SlotSymbol.VIIBR else Result.WIN
        outcomes.append((Spin(result, symbol, _WIN_GIFS[symbol]), weight))
    for symbol, weight in SLOT_WILD_WEIGHTS.items():
        if symbol is SlotSymbol.VIIBR:
            raise ValueError("The bomb is never wild for the jackpot")
        outcomes.append((Spin(Result.WILD, symbol, _WILD_GIFS[symbol]), weight))
    return outcomes


OUTCOMES: Final = _outcomes()


def spin(rng: random.Random) -> Spin:
    """Spin the reels once."""
    spins, weights = zip(*OUTCOMES)
    landed: Spin | None = rng.choices(spins, weights=weights)[0]
    if landed is None:
        return Spin(Result.LOSS, None, rng.choice(LOSS_GIFS))
    return landed


def payout(base: int, viibr: bool) -> int:
    """What a spin pays: `base`, times SLOT_VIIBR_MULTIPLIER rounded up for a
    spin a viibrmusic.com track earned."""
    if not viibr:
        return base
    return math.ceil(base * SLOT_VIIBR_MULTIPLIER)
