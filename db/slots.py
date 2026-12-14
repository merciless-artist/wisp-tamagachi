"""Storage for slot machine spins."""

from datetime import datetime

from db.activity import utc_day
from db.database import Database, to_db_time
from wisp.slots import Spin


class SlotRepo:
    """Reads and writes each member's slot machine spins."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def record(
        self,
        guild_id: int,
        user_id: int,
        landed: Spin,
        viibr: bool,
        points: int,
        at: datetime,
    ) -> None:
        """Record a spin, whether a viibrmusic.com track earned it, and its pay."""
        await self._db.insert(
            f"INSERT INTO {self._db.t('slot_spins')} (guild_id, user_id, result, "
            "symbol, viibr, points, spun_at) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                guild_id,
                user_id,
                landed.result.value,
                None if landed.symbol is None else landed.symbol.value,
                viibr,
                points,
                to_db_time(at),
            ),
        )

    async def spins_today(self, guild_id: int, user_id: int, now: datetime) -> int:
        """Spins the member has taken on the UTC day of `now`."""
        start, end = utc_day(now)
        row = await self._db.fetchone(
            f"SELECT COUNT(*) AS spins FROM {self._db.t('slot_spins')} "
            "WHERE guild_id = %s AND user_id = %s AND spun_at >= %s AND spun_at < %s",
            (guild_id, user_id, start, end),
        )
        assert row is not None
        return int(row["spins"])
