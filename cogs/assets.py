"""Wisp's artwork: where it lives on disk and how a picture is found."""

import random
import re
from collections.abc import Sequence
from enum import StrEnum, auto
from pathlib import Path
from typing import Final

from wisp.rules import (
    CLEANED_GIFS,
    EMOJI_MAX_BYTES,
    GIFT_BY_LOOK,
    GIFT_KEPT_GIFS,
    Gift,
    Stage,
)

ASSETS_DIR: Final = Path(__file__).resolve().parent.parent / "ASSETS"
BANNERS: Final = "wisp-studio-rooms"
"""The folder under ASSETS with Myra's banner for each Studio post."""
MOOD_GIFS: Final = "wispmoods/gifs"
"""The folder under ASSETS with Myra's mood gifs, `<stage><mood>.gif`.

A gif for several stages names them all with dashes: `teen-adulthappy.gif`.
"""
WAKE_VIDEOS: Final = "wakeups"
"""The folder under ASSETS with Myra's poked-awake videos, `<stage>poke.mp4`."""
_WAKE_KIND: Final = "poke"
NAP_GIFS: Final = "naps"
"""The folder under ASSETS with Myra's gifs of him asleep, `<stage>sleep.gif`."""
_NAP_KIND: Final = "sleep"
_ART_FORMATS: Final = (".gif", ".png")


class MoodGif(StrEnum):
    """A feeling Myra drew a gif of Wisp showing, for each stage."""

    ANGRY = auto()
    ANNOYED = auto()
    LOL = auto()
    CRY = auto()
    CONFUSED = auto()
    SUS = auto()
    COCKY = auto()
    HAPPY = auto()
    SLEEPY = auto()
    SURPRISED = auto()
    GG = auto()


_ALSO_SHOWN: Final = {MoodGif.ANNOYED: (MoodGif.SUS,)}
"""Moods whose gifs also show for another: a sus look is annoyed too."""


def stage_name(stage: Stage) -> str:
    """The stage's name run together, as Myra's file names have it (`oldfogey`)."""
    return stage.value.replace("_", "")


def asset_image(folder: Path, name: str) -> Path | None:
    """The picture called `name` in `folder`: an animated GIF, else a PNG, else None."""
    return next(
        (
            path
            for suffix in _ART_FORMATS
            if (path := folder / f"{name}{suffix}").is_file()
        ),
        None,
    )


def stage_art(stage: Stage) -> Path | None:
    """The PNG of Wisp at `stage` in ASSETS/stages when it exists, else None."""
    path = ASSETS_DIR / "stages" / f"{stage.value}.png"
    return path if path.is_file() else None


def gift_art(gift: Gift, stage: Stage) -> Path | None:
    """The gift's picture in ASSETS/gifts while Wisp is at `stage`, else None."""
    return asset_image(ASSETS_DIR / "gifts", gift.look(stage))


def gift_emoji_art() -> dict[str, Path]:
    """The pictures in ASSETS/gifts small enough to be emojis, by emoji name."""
    return {
        f"gift_{look}": path
        for look in GIFT_BY_LOOK
        if (path := asset_image(ASSETS_DIR / "gifts", look)) is not None
        and path.stat().st_size <= EMOJI_MAX_BYTES
    }


def cleaned_gif(stage: Stage) -> Path | None:
    """His happy gif after a cleanup at `stage` (`CLEANED_GIFS`), else None."""
    name = CLEANED_GIFS.get(stage)
    if name is None:
        return None
    path = ASSETS_DIR / MOOD_GIFS / name
    return path if path.is_file() else None


def gift_kept_gif(stage: Stage) -> Path | None:
    """His happy gif after a gift he kept at `stage` (`GIFT_KEPT_GIFS`), else None."""
    name = GIFT_KEPT_GIFS.get(stage)
    if name is None:
        return None
    path = ASSETS_DIR / MOOD_GIFS / name
    return path if path.is_file() else None


def moment_image(name: str) -> Path | None:
    """The picture called `name` in ASSETS/moments when it exists, else None."""
    path = ASSETS_DIR / "moments" / name
    return path if path.is_file() else None


def nap_image(stage: Stage) -> Path | None:
    """Myra's gif of Wisp at `stage` asleep in his lamp bed, or None.

    Named as `_stage_file` says (`teensleep.gif`), picked at random when a
    stage has several.
    """
    return _stage_file(NAP_GIFS, ".gif", stage, [_NAP_KIND], random.Random())


def _stage_file(
    folder: str, suffix: str, stage: Stage, kinds: Sequence[str], rng: random.Random
) -> Path | None:
    """One file in ASSETS/`folder` of Wisp at `stage` showing one of `kinds`.

    The options are `<stage><kind><suffix>`, the same for a file naming
    several stages with dashes (`teen-adulthappy.gif`), and their numbered
    variants (`teenlol2.gif`), picked at random; None when there are none.
    A new one is used as soon as it is on disk.
    """
    kind_part = "|".join(re.escape(kind) for kind in kinds)
    stage_part = re.escape(stage_name(stage))
    variant = re.compile(rf"(?:[a-z]+-)*{stage_part}(?:-[a-z]+)*(?:{kind_part})\d*")
    found = sorted(
        path
        for path in (ASSETS_DIR / folder).glob(f"*{suffix}")
        if path.is_file() and variant.fullmatch(path.stem)
    )
    return rng.choice(found) if found else None


def mood_image(stage: Stage, mood: MoodGif, rng: random.Random) -> Path | None:
    """One of Myra's gifs of Wisp at `stage` showing `mood`, at random, or None.

    Named as `_stage_file` says (`teenannoyed.gif`); the gifs of the moods
    `_ALSO_SHOWN` with `mood` count too.
    """
    moods = [shown.value for shown in (mood, *_ALSO_SHOWN.get(mood, ()))]
    return _stage_file(MOOD_GIFS, ".gif", stage, moods, rng)


def wake_video(stage: Stage, rng: random.Random) -> Path | None:
    """One of Myra's videos of Wisp at `stage` poked awake in his lamp, or None.

    Named as `_stage_file` says (`teenpoke.mp4`); they carry sound, so they
    go out as videos, never gifs.
    """
    return _stage_file(WAKE_VIDEOS, ".mp4", stage, [_WAKE_KIND], rng)
