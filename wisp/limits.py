"""Rate limits: how often members get his AI, press his buttons and start games.

Everything here lives in memory, so a restart starts every count again. The
numbers come from `wisp.rules`; staff can change the AI ones and the game gap
per server (`Limits`, saved by `!wisp limits`). Staff are never limited.
"""

import json
import logging
import random
from collections import deque
from collections.abc import Mapping
from dataclasses import asdict, dataclass, fields, replace
from datetime import date, datetime, timedelta
from enum import Enum, auto
from typing import Final

from wisp import rules

log = logging.getLogger("wisp")

# ---
# The numbers
# ---


@dataclass(frozen=True)
class Limits:
    """One server's limits; every field is a whole number of at least 1."""

    member_day: int = rules.AI_PER_MEMBER_DAY
    server_day: int = rules.AI_PER_SERVER_DAY
    server_minute: int = rules.AI_PER_SERVER_MINUTE
    member_minute: int = rules.AI_PER_MEMBER_MINUTE
    chat_chars: int = rules.CHAT_INPUT_CHARS
    game_gap: int = int(rules.GAME_GAP.total_seconds())


# What staff type for each limit, and what it means.
LIMIT_NAMES: Final[Mapping[str, tuple[str, str]]] = {
    "member-day": ("member_day", "AI answers one member gets a day"),
    "server-day": ("server_day", "AI answers the whole server gets a day"),
    "server-minute": ("server_minute", "AI answers the whole server gets a minute"),
    "member-minute": ("member_minute", "AI answers one member gets a minute"),
    "chat-chars": ("chat_chars", "characters of a message his AI reads"),
    "game-gap": ("game_gap", "seconds between one member's Rhyme Duels"),
}


def limits_from_json(text: str | None) -> Limits:
    """A server's saved limits; anything unreadable is left at its default."""
    if not text:
        return Limits()
    try:
        saved = json.loads(text)
    except ValueError:
        log.error("Unreadable saved limits, using the defaults: %r", text)
        return Limits()
    if not isinstance(saved, dict):
        return Limits()
    known = {field.name for field in fields(Limits)}
    chosen = {
        name: value
        for name, value in saved.items()
        if name in known and isinstance(value, int) and 1 <= value <= rules.LIMIT_MAX
    }
    return replace(Limits(), **chosen)


def limits_to_json(limits: Limits) -> str | None:
    """The limits that differ from the defaults, as saved; None when none do."""
    default = asdict(Limits())
    changed = {
        name: value for name, value in asdict(limits).items() if value != default[name]
    }
    return json.dumps(changed, sort_keys=True) if changed else None


# ---
# His AI
# ---


class Verdict(Enum):
    """Whether an AI answer may be had, and if not, which limit is in the way."""

    OK = auto()
    MEMBER_DAY = auto()
    SERVER_DAY = auto()
    MEMBER_MINUTE = auto()
    SERVER_MINUTE = auto()

    @property
    def for_today(self) -> bool:
        """Whether this limit lasts until the UTC day ends."""
        return self in (Verdict.MEMBER_DAY, Verdict.SERVER_DAY)


class AIGate:
    """Counts each server's AI answers, by UTC day and by the minute.

    A member is None for answers nobody asked for, such as his chime-ins: they
    count toward the server's limits and are held back only by them.
    """

    def __init__(self) -> None:
        self._day: dict[int, date] = {}
        self._server: dict[int, int] = {}
        self._members: dict[tuple[int, int], int] = {}
        self._server_recent: dict[int, deque[datetime]] = {}
        self._member_recent: dict[tuple[int, int], deque[datetime]] = {}
        self._told_today: set[tuple[int, int]] = set()
        self._nudged_at: dict[tuple[int, int], datetime] = {}

    def _roll(self, guild_id: int, now: datetime) -> None:
        """Start the guild's day counts again once the UTC day has changed."""
        if self._day.get(guild_id) == now.date():
            return
        self._day[guild_id] = now.date()
        self._server[guild_id] = 0
        for key in [key for key in self._members if key[0] == guild_id]:
            del self._members[key]
        self._told_today = {key for key in self._told_today if key[0] != guild_id}

    @staticmethod
    def _within_minute(recent: deque[datetime], now: datetime) -> int:
        while recent and now - recent[0] >= rules.AI_MINUTE:
            recent.popleft()
        return len(recent)

    def verdict(
        self,
        guild_id: int,
        user_id: int | None,
        now: datetime,
        limits: Limits,
        *,
        staff: bool = False,
    ) -> Verdict:
        """Whether an AI answer may be had now; nothing is counted."""
        self._roll(guild_id, now)
        if staff:
            return Verdict.OK
        if user_id is not None:
            key = (guild_id, user_id)
            if self._members.get(key, 0) >= limits.member_day:
                return Verdict.MEMBER_DAY
        if self._server.get(guild_id, 0) >= limits.server_day:
            return Verdict.SERVER_DAY
        if user_id is not None:
            recent = self._member_recent.setdefault((guild_id, user_id), deque())
            if self._within_minute(recent, now) >= limits.member_minute:
                return Verdict.MEMBER_MINUTE
        server_recent = self._server_recent.setdefault(guild_id, deque())
        if self._within_minute(server_recent, now) >= limits.server_minute:
            return Verdict.SERVER_MINUTE
        return Verdict.OK

    def spend(self, guild_id: int, user_id: int | None, now: datetime) -> None:
        """Count one AI answer."""
        self._roll(guild_id, now)
        self._server[guild_id] = self._server.get(guild_id, 0) + 1
        self._server_recent.setdefault(guild_id, deque()).append(now)
        if user_id is not None:
            key = (guild_id, user_id)
            self._members[key] = self._members.get(key, 0) + 1
            self._member_recent.setdefault(key, deque()).append(now)

    def claim(
        self,
        guild_id: int,
        user_id: int | None,
        now: datetime,
        limits: Limits,
        *,
        staff: bool = False,
    ) -> Verdict:
        """Count an AI answer if one may be had; return the verdict either way."""
        found = self.verdict(guild_id, user_id, now, limits, staff=staff)
        if found is Verdict.OK:
            self.spend(guild_id, user_id, now)
        return found

    def should_tell(
        self, guild_id: int, user_id: int, found: Verdict, now: datetime
    ) -> bool:
        """Whether to tell the member about `found`, noting that they were told.

        A limit for today is told once a UTC day; any other at most once per
        NUDGE_GAP, so the notes never become spam of their own.
        """
        key = (guild_id, user_id)
        if found.for_today:
            self._roll(guild_id, now)
            if key in self._told_today:
                return False
            self._told_today.add(key)
            return True
        last = self._nudged_at.get(key)
        if last is not None and now - last < rules.NUDGE_GAP:
            return False
        self._nudged_at[key] = now
        return True

    def nudge_due(self, guild_id: int, user_id: int, now: datetime) -> bool:
        """Whether a "slow down" note may go to the member now, noting it if so."""
        return self.should_tell(guild_id, user_id, Verdict.MEMBER_MINUTE, now)

    def used_today(self, guild_id: int, now: datetime) -> int:
        """How many AI answers the server has had today."""
        self._roll(guild_id, now)
        return self._server.get(guild_id, 0)

    def member_today(self, guild_id: int, user_id: int, now: datetime) -> int:
        """How many AI answers one member has had today."""
        self._roll(guild_id, now)
        return self._members.get((guild_id, user_id), 0)

    def busiest(
        self, guild_id: int, now: datetime, count: int = 5
    ) -> list[tuple[int, int]]:
        """The members with the most AI answers today, as (user id, answers)."""
        self._roll(guild_id, now)
        found = [
            (key[1], used) for key, used in self._members.items() if key[0] == guild_id
        ]
        return sorted(found, key=lambda pair: (-pair[1], pair[0]))[:count]


# ---
# Buttons and games
# ---


class PressGate:
    """Holds back a member pressing the same button over and over.

    The same button inside BUTTON_GAP, or more than BUTTON_BURST presses of any
    of his buttons inside BUTTON_WINDOW, is held back.
    """

    def __init__(self) -> None:
        self._last: dict[tuple[int, str], datetime] = {}
        self._recent: dict[int, deque[datetime]] = {}
        self._nudged_at: dict[int, datetime] = {}

    def allow(self, user_id: int, custom_id: str, now: datetime) -> bool:
        """Whether the press goes through; a press that goes through is noted."""
        last = self._last.get((user_id, custom_id))
        if last is not None and now - last < rules.BUTTON_GAP:
            return False
        recent = self._recent.setdefault(user_id, deque())
        while recent and now - recent[0] >= rules.BUTTON_WINDOW:
            recent.popleft()
        if len(recent) >= rules.BUTTON_BURST:
            return False
        recent.append(now)
        self._last[(user_id, custom_id)] = now
        if len(self._last) > rules.PRESSES_KEPT:
            self._forget(now)
        return True

    def nudge_due(self, user_id: int, now: datetime) -> bool:
        """Whether to tell a held-back member to ease up, noting it if so."""
        last = self._nudged_at.get(user_id)
        if last is not None and now - last < rules.BUTTON_WINDOW:
            return False
        self._nudged_at[user_id] = now
        return True

    def _forget(self, now: datetime) -> None:
        """Drop presses too old to matter, so the record cannot grow forever."""
        self._last = {
            key: at for key, at in self._last.items() if now - at < rules.BUTTON_GAP
        }
        for recent in self._recent.values():
            while recent and now - recent[0] >= rules.BUTTON_WINDOW:
                recent.popleft()
        self._recent = {user: dq for user, dq in self._recent.items() if dq}
        self._nudged_at = {
            user: at
            for user, at in self._nudged_at.items()
            if now - at < rules.BUTTON_WINDOW
        }


class GameGate:
    """Spaces out one member's game starts."""

    def __init__(self) -> None:
        self._started: dict[tuple[int, int], datetime] = {}

    def wait_left(
        self, guild_id: int, user_id: int, now: datetime, gap: timedelta
    ) -> timedelta | None:
        """How long the member must still wait, or None if they may start."""
        last = self._started.get((guild_id, user_id))
        if last is not None and now - last < gap:
            return gap - (now - last)
        return None

    def note_start(self, guild_id: int, user_id: int, now: datetime) -> None:
        """Note that the member's game began, so their next one waits."""
        self._started[(guild_id, user_id)] = now


# ---
# What he says
# ---

# When a member, or the whole server, has had all his AI for today.
TIRED_LINES: Final = (
    "*yaaawn* I've talked so much with you today my voice is all used up... "
    "come find me tomorrow, ok?",
    "ok I'm officially talked out. my brain needs to recharge. "
    "come back tomorrow and I'm all yours again!",
    "*flops over* no more words left in me today... tomorrow! " "we'll talk tomorrow!",
    "I'm sooo sleepy from all this chatting. I gotta rest my voice, "
    "catch me tomorrow",
    "my battery is at like 1%, I need to recharge overnight. "
    "talk tomorrow, promise!",
)
TIRED_EGG_LINES: Final = (
    "♪ The egg has wobbled itself out for today. It'll be ready to listen "
    "again tomorrow.",
    "♪ The egg goes very, very still. It's resting until tomorrow.",
)
EGG_SLOW_LINE: Final = (
    "♪ The egg is still wobbling from the last one. Give it a minute."
)
# When everyone is talking to him at once.
BUSY_LINES: Final = (
    "whoa whoa, everyone's talking at once! give me a minute to catch up",
    "hold on hold on, my head is spinning from all this chatter. "
    "try me again in a minute!",
    "too many voices!! give me a sec and ask me again",
)
# When one member is going too fast.
SLOW_LINES: Final = (
    "slow down slow down! I can only answer so fast. one at a time!",
    "hey easy, let me breathe. give me a minute and talk to me again",
    "you're going too fast for me! try again in a minute",
)
BUTTON_NUDGE: Final = "♪ Easy there! Give the buttons a second to catch up."


def game_wait_line(left: timedelta) -> str:
    """Tell a member how long until they can start another game."""
    seconds = max(1, round(left.total_seconds()))
    unit = "second" if seconds == 1 else "seconds"
    return f"♪ WiSP needs a breather between games. Try again in {seconds} {unit}."


def limit_line(found: Verdict, rng: random.Random, *, egg: bool = False) -> str:
    """What he says when `found` holds back his AI answer."""
    if found.for_today:
        return rng.choice(TIRED_EGG_LINES if egg else TIRED_LINES)
    if egg:
        return EGG_SLOW_LINE
    if found is Verdict.SERVER_MINUTE:
        return rng.choice(BUSY_LINES)
    return rng.choice(SLOW_LINES)
