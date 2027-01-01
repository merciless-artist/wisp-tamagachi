"""Storage for ViiBeeZ cards: every printed copy, the free starters and trades.

Each copy a member gets is printed with the next number for its card on that
server, so a copy is one of a kind ("Toot #3") and its owner is on record.
Cards belong to the member, not to a Wisp life. Call the writers under the
guild lock, so two copies never get one number and a trade never races.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

import pymysql
from pymysql.constants import ER

from db.database import Database, Row, from_db_time, to_db_time


@dataclass(frozen=True)
class Copy:
    """One printed card: its id, which card, its print number and its owner."""

    id: int
    card: str
    print_no: int
    owner_id: int


class Outcome(StrEnum):
    """How a trade offer ended."""

    DONE = "done"
    DECLINED = "declined"
    GONE = "gone"
    FAILED = "failed"


@dataclass(frozen=True)
class Trade:
    """A card-for-card offer: `from_id` gives `give_id` for `to_id`'s `want_id`."""

    id: int
    from_id: int
    to_id: int
    give_id: int
    want_id: int
    made_at: datetime
    outcome: Outcome | None


def _copy(row: Row) -> Copy:
    return Copy(row["id"], row["card"], row["print_no"], row["owner_id"])


class ViiBeeRepo:
    """Reads and writes the ViiBeeZ cards members own and trade."""

    def __init__(self, db: Database) -> None:
        self._db = db

    async def give(self, guild_id: int, user_id: int, card: str, at: datetime) -> Copy:
        """Print the next copy of `card` on the server for the member."""
        table = self._db.t("viibeez")
        row = await self._db.fetchone(
            f"SELECT COALESCE(MAX(print_no), 0) + 1 AS next FROM {table} "
            "WHERE guild_id = %s AND card = %s",
            (guild_id, card),
        )
        assert row is not None
        number = int(row["next"])
        copy_id = await self._db.insert(
            f"INSERT INTO {table} (guild_id, card, print_no, owner_id, got_at) "
            "VALUES (%s, %s, %s, %s, %s)",
            (guild_id, card, number, user_id, to_db_time(at)),
        )
        return Copy(copy_id, card, number, user_id)

    async def claim_starter(self, guild_id: int, user_id: int, at: datetime) -> bool:
        """Mark the member's free first card as given; False when it was already."""
        try:
            await self._db.insert(
                f"INSERT INTO {self._db.t('viibeez_starters')} "
                "(guild_id, user_id, given_at) VALUES (%s, %s, %s)",
                (guild_id, user_id, to_db_time(at)),
            )
        except pymysql.err.IntegrityError as error:
            if error.args[0] != ER.DUP_ENTRY:
                raise
            return False
        return True

    async def of(self, guild_id: int, user_id: int) -> list[Copy]:
        """Every copy the member owns now, by card and then print number."""
        rows = await self._db.fetchall(
            f"SELECT id, card, print_no, owner_id FROM {self._db.t('viibeez')} "
            "WHERE guild_id = %s AND owner_id = %s ORDER BY card, print_no",
            (guild_id, user_id),
        )
        return [_copy(row) for row in rows]

    async def every(self, guild_id: int) -> list[Copy]:
        """Every copy on the server, whoever owns it, by card and print number."""
        rows = await self._db.fetchall(
            f"SELECT id, card, print_no, owner_id FROM {self._db.t('viibeez')} "
            "WHERE guild_id = %s ORDER BY card, print_no",
            (guild_id,),
        )
        return [_copy(row) for row in rows]

    async def printed_for_since(
        self, guild_id: int, user_id: int, since: datetime
    ) -> bool:
        """Whether a copy was printed for the member after `since`.

        Trades do not change the answer: a copy's first owner is whoever gave it
        in its first finished trade, or its owner now when it was never traded.
        """
        row = await self._db.fetchone(
            f"SELECT 1 FROM {self._db.t('viibeez')} AS card "
            "WHERE card.guild_id = %s AND card.got_at > %s AND COALESCE(("
            "SELECT IF(trade.give_id = card.id, trade.from_id, trade.to_id) "
            f"FROM {self._db.t('viibeez_trades')} AS trade "
            "WHERE trade.guild_id = card.guild_id AND trade.outcome = %s "
            "AND card.id IN (trade.give_id, trade.want_id) "
            "ORDER BY trade.settled_at, trade.id LIMIT 1"
            "), card.owner_id) = %s LIMIT 1",
            (guild_id, to_db_time(since), Outcome.DONE.value, user_id),
        )
        return row is not None

    async def last_offer_from(self, guild_id: int, from_id: int) -> datetime | None:
        """When `from_id` last made a trade offer, or None if never."""
        row = await self._db.fetchone(
            f"SELECT MAX(made_at) AS last FROM {self._db.t('viibeez_trades')} "
            "WHERE guild_id = %s AND from_id = %s",
            (guild_id, from_id),
        )
        last = None if row is None else row["last"]
        return None if last is None else from_db_time(last)

    async def call_off_from(self, guild_id: int, from_id: int, at: datetime) -> None:
        """End every open offer `from_id` made as GONE."""
        await self._db.execute(
            f"UPDATE {self._db.t('viibeez_trades')} SET outcome = %s, settled_at = %s "
            "WHERE guild_id = %s AND from_id = %s AND outcome IS NULL",
            (Outcome.GONE.value, to_db_time(at), guild_id, from_id),
        )

    async def get(self, guild_id: int, copy_id: int) -> Copy | None:
        """One copy on the server by its id, or None."""
        row = await self._db.fetchone(
            f"SELECT id, card, print_no, owner_id FROM {self._db.t('viibeez')} "
            "WHERE guild_id = %s AND id = %s",
            (guild_id, copy_id),
        )
        return None if row is None else _copy(row)

    async def offer(
        self,
        guild_id: int,
        from_id: int,
        to_id: int,
        give_id: int,
        want_id: int,
        at: datetime,
    ) -> int:
        """Record a trade offer and return its id."""
        return await self._db.insert(
            f"INSERT INTO {self._db.t('viibeez_trades')} "
            "(guild_id, from_id, to_id, give_id, want_id, made_at) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (guild_id, from_id, to_id, give_id, want_id, to_db_time(at)),
        )

    async def trade(self, guild_id: int, trade_id: int) -> Trade | None:
        """One trade offer by its id, or None."""
        row = await self._db.fetchone(
            "SELECT id, from_id, to_id, give_id, want_id, made_at, outcome "
            f"FROM {self._db.t('viibeez_trades')} WHERE guild_id = %s AND id = %s",
            (guild_id, trade_id),
        )
        if row is None:
            return None
        outcome = row["outcome"]
        return Trade(
            row["id"],
            row["from_id"],
            row["to_id"],
            row["give_id"],
            row["want_id"],
            from_db_time(row["made_at"]),
            None if outcome is None else Outcome(outcome),
        )

    async def settle(
        self, guild_id: int, trade_id: int, outcome: Outcome, at: datetime
    ) -> bool:
        """End an open offer with `outcome`; False when it had already ended."""
        changed = await self._db.execute(
            f"UPDATE {self._db.t('viibeez_trades')} SET outcome = %s, settled_at = %s "
            "WHERE guild_id = %s AND id = %s AND outcome IS NULL",
            (outcome.value, to_db_time(at), guild_id, trade_id),
        )
        return changed == 1

    async def complete(self, guild_id: int, trade: Trade, at: datetime) -> bool:
        """Swap the two copies' owners and mark the open offer done, in one step.

        False, with nothing changed, when either copy has moved since the offer
        or the offer has already ended. The swap and the outcome are one
        statement, so a trade is never swapped but left open, or the reverse.
        """
        give = await self.get(guild_id, trade.give_id)
        want = await self.get(guild_id, trade.want_id)
        if give is None or want is None:
            return False
        if give.owner_id != trade.from_id or want.owner_id != trade.to_id:
            return False
        changed = await self._db.execute(
            f"UPDATE {self._db.t('viibeez')} AS card "
            f"JOIN {self._db.t('viibeez_trades')} AS trade "
            "ON trade.guild_id = card.guild_id "
            "AND card.id IN (trade.give_id, trade.want_id) "
            "SET card.owner_id = CASE card.id "
            "WHEN trade.give_id THEN trade.to_id ELSE trade.from_id END, "
            "trade.outcome = %s, trade.settled_at = %s "
            "WHERE trade.guild_id = %s AND trade.id = %s AND trade.outcome IS NULL",
            (Outcome.DONE.value, to_db_time(at), guild_id, trade.id),
        )
        return changed > 0
