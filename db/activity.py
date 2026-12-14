"""Storage for feeds, interactions, snack inventory and the daily counts."""

from datetime import UTC, datetime, timedelta
from enum import StrEnum

import pymysql
from pymysql.constants import ER

from db.database import Database, to_db_time
from wisp.links import Track, TrackKind


class InteractionKind(StrEnum):
    """What a member did with Wisp.

    FEED and GIFT are not casual play. CHAT is a credited mention and POKE a
    credited poke; neither is caring for him.
    """

    FEED = "feed"
    SNACK = "snack"
    FREE_SNACK = "free"
    PLAY = "play"
    GIFT = "gift"
    CHAT = "chat"
    POKE = "poke"
    CRAVING = "craving"


_CASUAL = (
    InteractionKind.SNACK,
    InteractionKind.FREE_SNACK,
    InteractionKind.PLAY,
    InteractionKind.CRAVING,
)
_TALK = (InteractionKind.CHAT, InteractionKind.POKE)
_SNACKS = (InteractionKind.SNACK, InteractionKind.FREE_SNACK)
_FEEDING = (InteractionKind.FEED, *_SNACKS)


def utc_day(now: datetime) -> tuple[datetime, datetime]:
    """The naive UTC bounds [midnight, next midnight) of the day containing `now`."""
    start = now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    return to_db_time(start), to_db_time(start + timedelta(days=1))


class ActivityRepo:
    """Reads and writes everything members do with Wisp."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def record_feed(
        self,
        guild_id: int,
        life_id: int,
        user_id: int,
        track: Track,
        meal_points: int,
        message_id: int,
        at: datetime,
    ) -> bool:
        """Record a track feed; False when this life already ate that track."""
        try:
            await self._db.insert(
                f"INSERT INTO {self._db.t('feeds')} (guild_id, life_id, user_id, "
                "track_key, url, meal_points, message_id, fed_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    guild_id,
                    life_id,
                    user_id,
                    track.key,
                    track.url,
                    meal_points,
                    message_id,
                    to_db_time(at),
                ),
            )
        except pymysql.err.IntegrityError as error:
            if error.args[0] != ER.DUP_ENTRY:
                raise
            return False
        return True

    async def record_interaction(
        self,
        guild_id: int,
        life_id: int,
        user_id: int,
        kind: InteractionKind,
        bond: int,
        meal_points: int,
        at: datetime,
        snack: str | None = None,
    ) -> None:
        """Record something a member did with Wisp and what it earned.

        `snack` is the key of the snack he ate, for a snack.
        """
        await self._db.insert(
            f"INSERT INTO {self._db.t('interactions')} (guild_id, life_id, user_id, "
            "kind, bond, meal_points, at, snack) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (
                guild_id,
                life_id,
                user_id,
                kind.value,
                bond,
                meal_points,
                to_db_time(at),
                snack,
            ),
        )

    async def track_points_today(
        self, guild_id: int, user_id: int, now: datetime
    ) -> int:
        """Meal points the member has fed Wisp in tracks on the UTC day of `now`."""
        return await self._sum_today(
            "meal_points", (InteractionKind.FEED,), guild_id, user_id, now
        )

    async def snack_points_today(
        self, guild_id: int, user_id: int, now: datetime
    ) -> int:
        """Meal points the member has given Wisp in snacks on the UTC day of `now`."""
        return await self._sum_today("meal_points", _SNACKS, guild_id, user_id, now)

    async def casual_bond_today(
        self, guild_id: int, user_id: int, now: datetime
    ) -> int:
        """Bond earned from snacks, play and Cravings on the UTC day of `now`."""
        return await self._sum_today("bond", _CASUAL, guild_id, user_id, now)

    async def distinct_days(self, guild_id: int, user_id: int) -> int:
        """Number of different UTC days the member has interacted with Wisp."""
        row = await self._db.fetchone(
            f"SELECT COUNT(DISTINCT DATE(at)) AS days "
            f"FROM {self._db.t('interactions')} WHERE guild_id = %s AND user_id = %s",
            (guild_id, user_id),
        )
        assert row is not None
        return int(row["days"])

    async def people_since(self, guild_id: int, since: datetime) -> int:
        """Number of different members who cared for Wisp since `since`.

        These are the people he saw, from whom growing up takes a share of
        caretakers; chatting and poking are not caring, as for `caretakers`.
        """
        row = await self._db.fetchone(
            f"SELECT COUNT(DISTINCT user_id) AS people FROM "
            f"{self._db.t('interactions')} WHERE guild_id = %s AND at >= %s "
            "AND kind NOT IN (%s, %s)",
            (guild_id, to_db_time(since), *(kind.value for kind in _TALK)),
        )
        assert row is not None
        return int(row["people"])

    async def feeders_since(self, guild_id: int, since: datetime) -> int:
        """Number of different members who fed Wisp or gave a snack since `since`."""
        return await self._people_since(_FEEDING, guild_id, since)

    async def track_feeders_since(self, guild_id: int, since: datetime) -> int:
        """Number of different members who fed Wisp a track since `since`."""
        return await self._people_since((InteractionKind.FEED,), guild_id, since)

    async def _people_since(
        self, kinds: tuple[InteractionKind, ...], guild_id: int, since: datetime
    ) -> int:
        marks = ", ".join(["%s"] * len(kinds))
        row = await self._db.fetchone(
            f"SELECT COUNT(DISTINCT user_id) AS people FROM "
            f"{self._db.t('interactions')} WHERE guild_id = %s AND at >= %s "
            f"AND kind IN ({marks})",
            (guild_id, to_db_time(since), *(kind.value for kind in kinds)),
        )
        assert row is not None
        return int(row["people"])

    async def members_since(
        self, guild_id: int, since: datetime, kinds: tuple[InteractionKind, ...]
    ) -> list[int]:
        """The members who did any of `kinds` with Wisp since `since`, by id."""
        marks = ", ".join(["%s"] * len(kinds))
        rows = await self._db.fetchall(
            f"SELECT DISTINCT user_id FROM {self._db.t('interactions')} "
            f"WHERE guild_id = %s AND at >= %s AND kind IN ({marks}) "
            "ORDER BY user_id",
            (guild_id, to_db_time(since), *(kind.value for kind in kinds)),
        )
        return [int(row["user_id"]) for row in rows]

    async def top_track_feeders(self, guild_id: int, now: datetime) -> list[int]:
        """The members who fed tracks on the UTC day before `now`, most first.

        A tie goes to whoever fed first.
        """
        start, end = utc_day(now - timedelta(days=1))
        rows = await self._db.fetchall(
            f"SELECT user_id FROM {self._db.t('feeds')} "
            "WHERE guild_id = %s AND fed_at >= %s AND fed_at < %s "
            "GROUP BY user_id ORDER BY COUNT(*) DESC, MIN(id)",
            (guild_id, start, end),
        )
        return [int(row["user_id"]) for row in rows]

    async def track_feeder_ids(self, guild_id: int) -> set[int]:
        """The members who ever fed Wisp a track in the server, any life."""
        rows = await self._db.fetchall(
            f"SELECT DISTINCT user_id FROM {self._db.t('feeds')} WHERE guild_id = %s",
            (guild_id,),
        )
        return {int(row["user_id"]) for row in rows}

    async def has_fed_a_track(self, guild_id: int, user_id: int) -> bool:
        """Whether the member ever fed Wisp a track in the server, any life."""
        row = await self._db.fetchone(
            f"SELECT 1 AS fed FROM {self._db.t('feeds')} "
            "WHERE guild_id = %s AND user_id = %s LIMIT 1",
            (guild_id, user_id),
        )
        return row is not None

    async def caretakers(self, guild_id: int, life_id: int, since: datetime) -> int:
        """Number of different members who cared for one life since `since`.

        Chatting and poking are not caring.
        """
        row = await self._db.fetchone(
            f"SELECT COUNT(DISTINCT user_id) AS people FROM "
            f"{self._db.t('interactions')} "
            "WHERE guild_id = %s AND life_id = %s AND at >= %s "
            "AND kind NOT IN (%s, %s)",
            (guild_id, life_id, to_db_time(since), *(kind.value for kind in _TALK)),
        )
        assert row is not None
        return int(row["people"])

    async def latest_interactor(self, guild_id: int, life_id: int) -> int | None:
        """The member who last cared for one life in any way, or None.

        Chatting and poking are not caring.
        """
        row = await self._db.fetchone(
            f"SELECT user_id FROM {self._db.t('interactions')} "
            "WHERE guild_id = %s AND life_id = %s AND kind NOT IN (%s, %s) "
            "ORDER BY at DESC, id DESC LIMIT 1",
            (guild_id, life_id, *(kind.value for kind in _TALK)),
        )
        return None if row is None else int(row["user_id"])

    async def most_eaten_snack(self, guild_id: int, life_id: int) -> str | None:
        """The key of the snack one life ate most, or None before his first snack.

        A tie goes to the snack he ate first. Snacks eaten before snacks were
        recorded by key are not counted.
        """
        row = await self._db.fetchone(
            f"SELECT snack FROM {self._db.t('interactions')} "
            "WHERE guild_id = %s AND life_id = %s AND snack IS NOT NULL "
            "GROUP BY snack ORDER BY COUNT(*) DESC, MIN(id) LIMIT 1",
            (guild_id, life_id),
        )
        return None if row is None else str(row["snack"])

    async def top_this_life(
        self, guild_id: int, life_id: int, limit: int
    ) -> list[tuple[int, int]]:
        """Return (user_id, meal points fed) for one life, biggest feeders first."""
        rows = await self._db.fetchall(
            f"SELECT user_id, SUM(meal_points) AS points FROM {self._db.t('feeds')} "
            "WHERE guild_id = %s AND life_id = %s GROUP BY user_id "
            "ORDER BY points DESC, user_id LIMIT %s",
            (guild_id, life_id, limit),
        )
        return [(row["user_id"], int(row["points"])) for row in rows]

    async def fed_this_life(self, guild_id: int, life_id: int, user_id: int) -> int:
        """Meal points one member has fed one life, zero when they fed none."""
        row = await self._db.fetchone(
            f"SELECT COALESCE(SUM(meal_points), 0) AS points FROM "
            f"{self._db.t('feeds')} "
            "WHERE guild_id = %s AND life_id = %s AND user_id = %s",
            (guild_id, life_id, user_id),
        )
        assert row is not None
        return int(row["points"])

    async def inventory(self, guild_id: int, user_id: int) -> dict[str, int]:
        """Return the snacks the member owns, keyed by snack, never zero."""
        rows = await self._db.fetchall(
            f"SELECT snack, qty FROM {self._db.t('inventory')} "
            "WHERE guild_id = %s AND user_id = %s AND qty > 0",
            (guild_id, user_id),
        )
        return {row["snack"]: row["qty"] for row in rows}

    async def empty_snack_packs(self, guild_id: int) -> None:
        """Empty every member's Snack Pack, bought and won snacks alike."""
        await self._db.execute(
            f"DELETE FROM {self._db.t('inventory')} WHERE guild_id = %s",
            (guild_id,),
        )

    async def add_snack(
        self,
        guild_id: int,
        user_id: int,
        snack: str,
        quantity: int = 1,
        *,
        won: bool = False,
    ) -> None:
        """Add snacks to the member's inventory; `won` marks them won for Wisp."""
        won_quantity = quantity if won else 0
        await self._db.execute(
            f"INSERT INTO {self._db.t('inventory')} "
            "(guild_id, user_id, snack, qty, won) VALUES (%s, %s, %s, %s, %s) "
            "ON DUPLICATE KEY UPDATE qty = qty + %s, won = won + %s",
            (guild_id, user_id, snack, quantity, won_quantity, quantity, won_quantity),
        )

    async def take_snack(self, guild_id: int, user_id: int, snack: str) -> bool:
        """Take one snack from the inventory; False when the member has none.

        The won count never ends up above what is left.
        """
        changed = await self._db.execute(
            f"UPDATE {self._db.t('inventory')} "
            "SET won = LEAST(won, qty - 1), qty = qty - 1 "
            "WHERE guild_id = %s AND user_id = %s AND snack = %s AND qty > 0",
            (guild_id, user_id, snack),
        )
        return changed == 1

    async def take_won_snack(self, guild_id: int, user_id: int, snack: str) -> bool:
        """Take one won snack from the inventory; False when none is held."""
        changed = await self._db.execute(
            f"UPDATE {self._db.t('inventory')} SET qty = qty - 1, won = won - 1 "
            "WHERE guild_id = %s AND user_id = %s AND snack = %s "
            "AND won > 0 AND qty > 0",
            (guild_id, user_id, snack),
        )
        return changed == 1

    async def free_snack_used_today(
        self, guild_id: int, user_id: int, now: datetime
    ) -> bool:
        """Whether the member has had today's free snack on the UTC day of `now`."""
        return bool(
            await self._count_today(InteractionKind.FREE_SNACK, guild_id, user_id, now)
        )

    async def chats_today(self, guild_id: int, user_id: int, now: datetime) -> int:
        """Credited mentions the member has made on the UTC day of `now`."""
        return await self._count_today(InteractionKind.CHAT, guild_id, user_id, now)

    async def pokes_today(self, guild_id: int, user_id: int, now: datetime) -> int:
        """Credited pokes the member has made on the UTC day of `now`."""
        return await self._count_today(InteractionKind.POKE, guild_id, user_id, now)

    async def tracks_today(self, guild_id: int, now: datetime) -> tuple[int, int]:
        """Return (ViiBR, Suno) tracks fed on the UTC day of `now`."""
        start, end = utc_day(now)
        row = await self._db.fetchone(
            "SELECT COALESCE(SUM(track_key LIKE %s), 0) AS viibr, "
            "COALESCE(SUM(track_key LIKE %s), 0) AS suno "
            f"FROM {self._db.t('feeds')} "
            "WHERE guild_id = %s AND fed_at >= %s AND fed_at < %s",
            (f"{TrackKind.VIIBR}:%", f"{TrackKind.SUNO}:%", guild_id, start, end),
        )
        assert row is not None
        return int(row["viibr"]), int(row["suno"])

    async def tracks_fed_today(self, guild_id: int, user_id: int, now: datetime) -> int:
        """Tracks the member has fed Wisp on the UTC day of `now`."""
        start, end = utc_day(now)
        row = await self._db.fetchone(
            f"SELECT COUNT(*) AS tracks FROM {self._db.t('feeds')} "
            "WHERE guild_id = %s AND user_id = %s AND fed_at >= %s AND fed_at < %s",
            (guild_id, user_id, start, end),
        )
        assert row is not None
        return int(row["tracks"])

    async def first_tracks_today(
        self, guild_id: int, user_id: int, now: datetime, limit: int
    ) -> list[TrackKind]:
        """The kinds of the member's first `limit` tracks fed on the UTC day of
        `now`, in the order they were fed."""
        start, end = utc_day(now)
        rows = await self._db.fetchall(
            f"SELECT track_key FROM {self._db.t('feeds')} "
            "WHERE guild_id = %s AND user_id = %s AND fed_at >= %s AND fed_at < %s "
            "ORDER BY fed_at, id LIMIT %s",
            (guild_id, user_id, start, end, limit),
        )
        return [TrackKind(str(row["track_key"]).split(":", 1)[0]) for row in rows]

    async def plays_today(self, guild_id: int, user_id: int, now: datetime) -> int:
        """Games the member has played with Wisp on the UTC day of `now`."""
        return await self._count_today(InteractionKind.PLAY, guild_id, user_id, now)

    async def _count_today(
        self, kind: InteractionKind, guild_id: int, user_id: int, now: datetime
    ) -> int:
        start, end = utc_day(now)
        row = await self._db.fetchone(
            f"SELECT COUNT(*) AS times FROM {self._db.t('interactions')} "
            "WHERE guild_id = %s AND user_id = %s AND kind = %s "
            "AND at >= %s AND at < %s",
            (guild_id, user_id, kind.value, start, end),
        )
        assert row is not None
        return int(row["times"])

    async def _sum_today(
        self,
        column: str,
        kinds: tuple[InteractionKind, ...],
        guild_id: int,
        user_id: int,
        now: datetime,
    ) -> int:
        start, end = utc_day(now)
        marks = ", ".join(["%s"] * len(kinds))
        row = await self._db.fetchone(
            f"SELECT COALESCE(SUM({column}), 0) AS total FROM "
            f"{self._db.t('interactions')} WHERE guild_id = %s AND user_id = %s "
            f"AND at >= %s AND at < %s AND kind IN ({marks})",
            (guild_id, user_id, start, end, *(kind.value for kind in kinds)),
        )
        assert row is not None
        return int(row["total"])
