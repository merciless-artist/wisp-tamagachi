"""Storage for the poll votes that earned wisp coins."""

from datetime import datetime

import pymysql
from pymysql.constants import ER

from db.database import Database, to_db_time


class PollRepo:
    """Remembers which member was paid for which poll."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def count_vote(
        self, guild_id: int, message_id: int, user_id: int, at: datetime
    ) -> bool:
        """Note the member's vote in a poll; False when they already had one."""
        try:
            await self._db.insert(
                f"INSERT INTO {self._db.t('poll_votes')} "
                "(guild_id, message_id, user_id, voted_at) VALUES (%s, %s, %s, %s)",
                (guild_id, message_id, user_id, to_db_time(at)),
            )
        except pymysql.err.IntegrityError as error:
            if error.args[0] != ER.DUP_ENTRY:
                raise
            return False
        return True
