"""Storage for the Music Fest races: one row per race, its state as JSON."""

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum, auto
from typing import Any, Final

from db.database import Database, Row, from_db_time, to_db_time


class RacePhase(StrEnum):
    """Where a race is.

    PLANNED waits for its start time; JOINING has the invite up; RACING runs
    turns in the Races thread; FINISHING has a winner still being announced.
    DONE, CANCELED (too few joined) and SKIPPED (it could not run) are over.
    """

    PLANNED = auto()
    JOINING = auto()
    RACING = auto()
    FINISHING = auto()
    DONE = auto()
    CANCELED = auto()
    SKIPPED = auto()


LIVE_PHASES: Final = (RacePhase.JOINING, RacePhase.RACING, RacePhase.FINISHING)


class Song(StrEnum):
    """Where the winner's song is: being made, posted, or it failed."""

    MAKING = auto()
    POSTED = auto()
    FAILED = auto()


@dataclass(frozen=True)
class RaceRow:
    """One race as stored.

    `day` and `slot` name a scheduled race's UTC day and window; staff races
    have neither. `deadline` is when joining or the current turn ends.
    `joined` are the members who pressed Join, in order. `state` is the
    race's JSON once it is running. `last_call_message_id` is the House
    post pinging the Caretakers once more just before joining ends.
    """

    id: int
    guild_id: int
    day: date | None
    slot: int | None
    phase: RacePhase
    is_test: bool
    start_at: datetime
    deadline: datetime | None
    invite_message_id: int | None
    joined: tuple[int, ...]
    thread_id: int | None
    board_message_id: int | None
    state: str | None
    winner_id: int | None
    song: Song | None
    song_url: str | None
    note: str | None
    ended_at: datetime | None
    last_call_message_id: int | None


_COLUMNS: Final = (
    "id, guild_id, day, slot, phase, is_test, start_at, deadline, "
    "invite_message_id, joined, thread_id, board_message_id, state, winner_id, "
    "song, song_url, note, ended_at, last_call_message_id"
)
_UPDATABLE: Final = frozenset(
    {
        "phase",
        "deadline",
        "invite_message_id",
        "joined",
        "thread_id",
        "board_message_id",
        "state",
        "winner_id",
        "song",
        "song_url",
        "note",
        "ended_at",
        "start_at",
        "last_call_message_id",
    }
)
_TIMES: Final = frozenset({"deadline", "ended_at", "start_at"})


def _from_row(row: Row) -> RaceRow:
    joined: str = row["joined"]
    return RaceRow(
        id=row["id"],
        guild_id=row["guild_id"],
        day=row["day"],
        slot=row["slot"],
        phase=RacePhase(row["phase"]),
        is_test=bool(row["is_test"]),
        start_at=from_db_time(row["start_at"]),
        deadline=from_db_time(row["deadline"]),
        invite_message_id=row["invite_message_id"],
        joined=tuple(int(user_id) for user_id in joined.split(",")) if joined else (),
        thread_id=row["thread_id"],
        board_message_id=row["board_message_id"],
        state=row["state"],
        winner_id=row["winner_id"],
        song=None if row["song"] is None else Song(row["song"]),
        song_url=row["song_url"],
        note=row["note"],
        ended_at=from_db_time(row["ended_at"]),
        last_call_message_id=row["last_call_message_id"],
    )


def _to_column(name: str, value: Any) -> Any:
    """A value as its column stores it."""
    if name in _TIMES:
        return to_db_time(value)
    if name == "joined":
        return ",".join(str(user_id) for user_id in value)
    return value


class RaceRepo:
    """Reads and writes races."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def plan(
        self,
        guild_id: int,
        day: date,
        slot: int,
        start_at: datetime,
        phase: RacePhase = RacePhase.PLANNED,
        note: str | None = None,
    ) -> bool:
        """Plan the race for a UTC day's window; False if it was planned already."""
        changed = await self._db.execute(
            f"INSERT IGNORE INTO {self._db.t('races')} "
            "(guild_id, day, slot, phase, start_at, joined, note) "
            "VALUES (%s, %s, %s, %s, %s, '', %s)",
            (guild_id, day, slot, phase.value, to_db_time(start_at), note),
        )
        return changed == 1

    async def start_now(self, guild_id: int, now: datetime, *, is_test: bool) -> int:
        """A staff race starting now, outside the schedule; returns its id."""
        return await self._db.insert(
            f"INSERT INTO {self._db.t('races')} "
            "(guild_id, phase, is_test, start_at, joined) VALUES (%s, %s, %s, %s, '')",
            (guild_id, RacePhase.PLANNED.value, is_test, to_db_time(now)),
        )

    async def update(self, race_id: int, **values: Any) -> None:
        """Set the named columns of one race.

        Raises:
            ValueError: A name is not a column that changes.
        """
        unknown = set(values) - _UPDATABLE
        if unknown:
            raise ValueError(f"Unknown race columns: {', '.join(sorted(unknown))}")
        assignments = ", ".join(f"{column} = %s" for column in values)
        await self._db.execute(
            f"UPDATE {self._db.t('races')} SET {assignments} WHERE id = %s",
            (*(_to_column(name, value) for name, value in values.items()), race_id),
        )

    async def get(self, race_id: int) -> RaceRow | None:
        """The race with this id, or None."""
        row = await self._db.fetchone(
            f"SELECT {_COLUMNS} FROM {self._db.t('races')} WHERE id = %s",
            (race_id,),
        )
        return None if row is None else _from_row(row)

    async def unfinished(self) -> list[RaceRow]:
        """Every race, in any server, that is planned or still going, oldest first."""
        phases = (RacePhase.PLANNED, *LIVE_PHASES)
        marks = ", ".join(["%s"] * len(phases))
        rows = await self._db.fetchall(
            f"SELECT {_COLUMNS} FROM {self._db.t('races')} "
            f"WHERE phase IN ({marks}) ORDER BY start_at, id",
            tuple(phase.value for phase in phases),
        )
        return [_from_row(row) for row in rows]

    async def live_in(self, guild_id: int) -> RaceRow | None:
        """The server's race that is joining, running or finishing, if any."""
        marks = ", ".join(["%s"] * len(LIVE_PHASES))
        row = await self._db.fetchone(
            f"SELECT {_COLUMNS} FROM {self._db.t('races')} "
            f"WHERE guild_id = %s AND phase IN ({marks}) ORDER BY id LIMIT 1",
            (guild_id, *(phase.value for phase in LIVE_PHASES)),
        )
        return None if row is None else _from_row(row)

    async def last_staff_start(self, guild_id: int) -> datetime | None:
        """When the server's latest real staff race started, if one ever did.

        Test races don't count, nor races skipped or called off.
        """
        row = await self._db.fetchone(
            f"SELECT MAX(start_at) AS start_at FROM {self._db.t('races')} "
            "WHERE guild_id = %s AND day IS NULL AND NOT is_test "
            "AND phase NOT IN (%s, %s)",
            (guild_id, RacePhase.SKIPPED.value, RacePhase.CANCELED.value),
        )
        return None if row is None else from_db_time(row["start_at"])

    async def songs_making(self) -> list[RaceRow]:
        """Every finished race whose winner's song is still being made."""
        rows = await self._db.fetchall(
            f"SELECT {_COLUMNS} FROM {self._db.t('races')} "
            "WHERE phase = %s AND song = %s ORDER BY id",
            (RacePhase.DONE.value, Song.MAKING.value),
        )
        return [_from_row(row) for row in rows]
