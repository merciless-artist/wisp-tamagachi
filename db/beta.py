"""Storage for beta testing: who joined and when each member last tested Wisp."""

from datetime import datetime

from db.database import Database, from_db_time, to_db_time


class BetaRepo:
    """Reads and writes the beta testers and their last real action with Wisp.

    A real action is anything that does something to Wisp, a post in the bug
    reports and feedback channel or a vote in a poll; looking and chatting
    are not.
    """

    def __init__(self, db: Database) -> None:
        self._db = db

    async def mark_active(self, guild_id: int, user_id: int, at: datetime) -> None:
        """Record that the member tested Wisp at `at`; an earlier `at` than the
        one stored changes nothing."""
        moment = to_db_time(at)
        await self._db.execute(
            f"INSERT INTO {self._db.t('tester_activity')} "
            "(guild_id, user_id, last_at) VALUES (%s, %s, %s) "
            "ON DUPLICATE KEY UPDATE last_at = GREATEST(last_at, %s)",
            (guild_id, user_id, moment, moment),
        )

    async def last_active(self, guild_id: int) -> dict[int, datetime]:
        """When each member last tested Wisp in the guild, by member id."""
        rows = await self._db.fetchall(
            f"SELECT user_id, last_at FROM {self._db.t('tester_activity')} "
            "WHERE guild_id = %s",
            (guild_id,),
        )
        return {int(row["user_id"]): from_db_time(row["last_at"]) for row in rows}

    async def join(self, guild_id: int, user_id: int, at: datetime) -> None:
        """Record that the member joined beta testing at `at`.

        Joining again starts their time over from `at`.
        """
        moment = to_db_time(at)
        await self._db.execute(
            f"INSERT INTO {self._db.t('beta_testers')} "
            "(guild_id, user_id, joined_at) VALUES (%s, %s, %s) "
            "ON DUPLICATE KEY UPDATE joined_at = %s",
            (guild_id, user_id, moment, moment),
        )

    async def joined(self, guild_id: int) -> dict[int, datetime]:
        """When each beta tester in the guild joined, by member id."""
        rows = await self._db.fetchall(
            f"SELECT user_id, joined_at FROM {self._db.t('beta_testers')} "
            "WHERE guild_id = %s",
            (guild_id,),
        )
        return {int(row["user_id"]): from_db_time(row["joined_at"]) for row in rows}

    async def leave(self, guild_id: int, user_id: int) -> None:
        """Forget that the member is a beta tester; their activity is kept."""
        await self._db.execute(
            f"DELETE FROM {self._db.t('beta_testers')} "
            "WHERE guild_id = %s AND user_id = %s",
            (guild_id, user_id),
        )

    async def candidates(self, guild_id: int) -> set[int]:
        """Every member who may hold the beta role: testers, anyone who tested
        Wisp and every player, by id."""
        rows = await self._db.fetchall(
            f"SELECT user_id FROM {self._db.t('beta_testers')} WHERE guild_id = %s "
            f"UNION SELECT user_id FROM {self._db.t('tester_activity')} "
            "WHERE guild_id = %s "
            f"UNION SELECT user_id FROM {self._db.t('players')} WHERE guild_id = %s",
            (guild_id, guild_id, guild_id),
        )
        return {int(row["user_id"]) for row in rows}
