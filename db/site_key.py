"""Storage for the key WiSP shows the ViiBeeZ card site to prove who he is."""

import secrets

from db.database import Database


class SiteKeyRepo:
    """Keeps WiSP's one key, which he makes up himself the first time."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def get(self) -> str:
        """The key, 64 hex digits, the same one every time."""
        await self._db.execute(
            f"INSERT IGNORE INTO {self._db.t('site_key')} (id, secret) VALUES (1, %s)",
            (secrets.token_hex(32),),
        )
        row = await self._db.fetchone(
            f"SELECT secret FROM {self._db.t('site_key')} WHERE id = 1"
        )
        assert row is not None
        return str(row["secret"])
