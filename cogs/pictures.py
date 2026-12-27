"""Wisp's own picture and attaching it to a message that keeps showing him.

The status card and the House's Poke Wisp panel both show Wisp as he is now
and share the fallback for a picture Discord refuses.
"""

import random
import re
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import discord

from cogs.assets import (
    ASSETS_DIR,
    BANNERS,
    MoodGif,
    moment_image,
    mood_image,
    stage_name,
)
from wisp.life import (
    Life,
    Mood,
    Phase,
    Sickness,
    has_sniffles,
    is_sick,
    mood,
    sickness,
)
from wisp.rules import (
    COLD_PICTURES,
    MOOD_TALK_PICTURE_CHANCE,
    POX_PICTURES,
    SICK_PICTURES,
    SICK_TALK_PICTURE_CHANCE,
    SNIFFLES_PICTURE,
    Stage,
)
from wisp.voice import Feeling, feelings_of

if TYPE_CHECKING:
    from app import WispBot

_LAUGH: Final = re.compile(
    r"\b(?:lo+l(?:ol)*|lmf?ao+|a?(?:ha){2,}[ha]*|(?:he){2,}h?)\b"
    r"|(?<![\w*])\*(?=\S)[^*\n]*\b(?:laugh|giggl|chuckl|cackl|snicker)\w*"
    r"[^*\n]*(?<=\S)\*",
    re.IGNORECASE,
)
"""Words and action text that laugh: "lol", "hahaha", "*giggles*"."""
_FACE: Final = re.compile(r"<a?:(wisp_\w+):\d+>")
"""One of his app emojis as posted, with its name."""
_FACE_MOODS: Final = {
    "wisp_lol": MoodGif.LOL,
    "wisp_rofl": MoodGif.LOL,
    "wisp_skeptical": MoodGif.CONFUSED,
    "wisp_meh": MoodGif.SUS,
    "wisp_wink": MoodGif.COCKY,
    "wisp_happy": MoodGif.HAPPY,
    "wisp_yawn": MoodGif.SLEEPY,
    "wisp_sleepy": MoodGif.SLEEPY,
    "wisp_shocked": MoodGif.SURPRISED,
}
"""The mood gif each of his faces brings, as Myra matched them."""
_ANGRY_FEELINGS: Final = frozenset({Feeling.STARVING, Feeling.TANTRUM})
_ANNOYED_FEELINGS: Final = frozenset({Feeling.CRANKY, Feeling.MESS})


def life_image(life: Life) -> Path | None:
    """Return the existing picture of Wisp as he is now, or None.

    An egg, hatching or not, is the egg picture; an egg from coal is the coal
    egg's own picture when it exists. A living Wisp is his stage's picture,
    or while he is sick his stage's sick picture when there is one, or with a
    cold the cold's picture when it exists. A life that is over has none.
    """
    stages = ASSETS_DIR / "stages"
    candidates: list[Path] = []
    match life.phase:
        case Phase.EGG | Phase.HATCHING:
            if life.from_coal:
                candidates.append(stages / "coal_egg.png")
            candidates.append(stages / "egg.png")
        case Phase.ALIVE:
            if is_sick(life) and (sick := sick_image(life.stage)) is not None:
                return sick
            if has_sniffles(life) and (cold := moment_image(SNIFFLES_PICTURE)):
                return cold
            candidates.append(stages / f"{life.stage.value}.png")
    return next((path for path in candidates if path.is_file()), None)


def status_banner(life: Life | None) -> Path | None:
    """Myra's Status banner for `life`'s stage, the Status post's one picture.

    The banners are `<stage>-status.png` with the stage's name run together
    (`oldfogey-status.png`). An egg, from coal or not, shows the egg's, and so
    does a server with no life yet; a life that is over keeps the banner of
    the stage it ended at. None when the file is missing.
    """
    stage = Stage.EGG if life is None else life.stage
    path = ASSETS_DIR / BANNERS / f"{stage_name(stage)}-status.png"
    return path if path.is_file() else None


def sick_image(stage: Stage) -> Path | None:
    """The stage's sick picture when it exists, or None."""
    name = SICK_PICTURES.get(stage)
    return None if name is None else moment_image(name)


def sick_talk_image(life: Life, rng: random.Random) -> Path | None:
    """One existing picture for his reply while he is sick, or None.

    Monster Pox wins over a cold. It is picked at random from the sickness's
    pool, skipping any file that is missing; None when he is not sick or the
    pool has nothing on disk.
    """
    match sickness(life):
        case Sickness.POX:
            names = POX_PICTURES[life.stage]
        case Sickness.COLD:
            names = COLD_PICTURES
        case None:
            return None
    found = [path for name in names if (path := moment_image(name)) is not None]
    return rng.choice(found) if found else None


def face_mood(text: str) -> MoodGif | None:
    """The mood gif of the first face in `text` that has one, or None."""
    return next(
        (
            _FACE_MOODS[name]
            for name in (match[1] for match in _FACE.finditer(text))
            if name in _FACE_MOODS
        ),
        None,
    )


def talk_mood(life: Life, text: str, now: datetime, heard: str = "") -> MoodGif | None:
    """The mood gif that fits what he feels at `now` and says in `text`, or None.

    Starving or an unscolded tantrum is angry; else cranky or an open mess is
    annoyed; else lonely (hangry hiding it or not) cries; else lol when `text`
    laughs or wears one of his laughing faces, or when the member laughed in
    `heard` and he laughs along; else the mood of the face he wears.
    """
    face = face_mood(text)
    feelings = feelings_of(life, now)
    if feelings & _ANGRY_FEELINGS:
        return MoodGif.ANGRY
    if feelings & _ANNOYED_FEELINGS:
        return MoodGif.ANNOYED
    if Feeling.LONELY in feelings or mood(life) is Mood.LONELY:
        return MoodGif.CRY
    if _LAUGH.search(text) or face is MoodGif.LOL or _LAUGH.search(heard):
        return MoodGif.LOL
    return face


def talk_image(
    life: Life, text: str, now: datetime, rng: random.Random, heard: str = ""
) -> Path | None:
    """The picture for his answer `text` to a mention or a poke, or None.

    `heard` is what the member said to him, empty for a poke.

    While he is sick it is a sick picture with SICK_TALK_PICTURE_CHANCE and
    otherwise none, never a mood gif. A living Wisp who is not sick shows the
    mood gif of `talk_mood` with MOOD_TALK_PICTURE_CHANCE, when his stage has
    one on disk. A laughing face he chose himself always brings the lol gif.
    Several moods only have gifs for some stages (Myra's Teen and Adult
    ones), so for the others a face brings none.
    """
    if sickness(life) is not None:
        if rng.random() >= SICK_TALK_PICTURE_CHANCE:
            return None
        return sick_talk_image(life, rng)
    if life.phase is not Phase.ALIVE:
        return None
    feeling = talk_mood(life, text, now, heard)
    if feeling is None:
        return None
    chose = feeling is MoodGif.LOL and face_mood(text) is MoodGif.LOL
    if not chose and rng.random() >= MOOD_TALK_PICTURE_CHANCE:
        return None
    return mood_image(life.stage, feeling, rng)


def art_kwargs(field: str, art: discord.File | None) -> dict[str, Any]:
    """The keyword that attaches `art`: "attachments" for an edit, "file" to send."""
    if art is None:
        return {}
    return {field: [art] if field == "attachments" else art}


class Picture:
    """Attaches a display's picture, falling back to no picture when refused."""

    def __init__(
        self,
        bot: "WispBot",
        guild_id: int,
        where: discord.abc.Messageable | None,
        message_attr: str,
        label: str,
    ) -> None:
        self._bot = bot
        self._guild_id = guild_id
        self._where = where
        self._key = (guild_id, f"{message_attr} picture")
        self._label = label

    async def attach(
        self,
        image: Path | None,
        send: Callable[[discord.File | None], Awaitable[discord.Message]],
    ) -> tuple[discord.Message, str | None]:
        """Send with `image` attached; return the message and the picture's name.

        The name is None when no picture was attached.

        A refused picture is sent again without it, then reported in `where`
        once per streak. A missing message (NotFound) is raised for the caller.
        """
        if image is None:
            return await send(None), None
        art = discord.File(image)
        try:
            message = await send(art)
        except discord.NotFound:
            raise
        except discord.HTTPException as error:
            message = await send(None)
            if self._key not in self._bot.failing_displays:
                self._bot.failing_displays.add(self._key)
                await self._bot.report_error(
                    self._bot.get_guild(self._guild_id),
                    f"attaching the {self._label} picture",
                    error,
                    where=self._where,
                )
            return message, None
        finally:
            art.close()
        self._bot.failing_displays.discard(self._key)
        return message, image.name
