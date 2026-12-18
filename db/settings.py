"""Per-guild settings: channels, threads, roles, food values and freeze."""

import json
import logging
from dataclasses import dataclass, fields
from datetime import datetime
from typing import Any

from db.database import Database, from_db_time, to_db_time
from wisp import rules
from wisp.links import TrackKind

log = logging.getLogger("wisp")


@dataclass(frozen=True)
class Settings:
    """One guild's settings row. The guild id is the repository key, not a field.

    It is frozen, so the copy the repository caches can be shared safely.
    `faq_message_ids` are the Wisp FAQ's section posts, in order; the column
    holds them as a JSON list. `house_panel_message_id` is the pinned Poke
    Wisp panel in Wisp's House. `status_title_message_id` is the Wisp Stats
    title post above the status card; the card is `status_message_id`, and
    the Status post's first message shows only Wisp's picture.
    `vault_title_message_id` is the Leaderboard title post above the Vault
    card, `vault_message_id`.
    `general_channel_id` is the server's general chat, where Wisp shares
    each new stage; None keeps the news in his House. `shop_thread_id` is
    the ViiBR Vault post in the Studio and `shop_message_ids` its pictures, in
    order; the column holds them as a JSON list. `interaction_thread_id` is
    the old Interaction post, kept only until setup closes it (`/wisp menu`
    replaced it).
    `helper_role_id` is the role pinged by the House posts that need a
    member's help: a mess, a tantrum and lights off.
    `beta_role_id` is the Beta Testers role, None while beta testing is
    closed. `waiting_room_channel_id` is where the Join beta testing post is,
    `beta_button_message_id` that post, and `feedback_channel_id` the bug
    reports and feedback channel, where posting counts as testing.
    `polls_channel_id` is the channel whose polls pay a first vote, None for
    none.
    `race_thread_id` is the Races thread off the House, where the Music Fest
    races run; Wisp makes it the first time a race needs it.
    `hall_thread_id` is the Hall of Fame post in the Studio and
    `hall_message_id` its card; `hall_title_message_id` is never set, since
    the post began after cards lost their title posts.
    `gallery_thread_id` is the Gallery post in the Studio, where every
    drawing he makes is hung.
    `limits_json` holds the limits staff changed with `!wisp limits`, as
    `wisp.limits.limits_to_json` writes them; None keeps every default.
    `launch_at` is when a server that has never had a real Wisp lays its
    first egg by itself; None means only staff's `!wisp begin` lays it, so
    Wisp can be set up quietly ahead of a launch. `first_life_name` is the
    name that first real life gets, such as "Beta".
    """

    tracks_channel_id: int | None = None
    house_channel_id: int | None = None
    studio_forum_id: int | None = None
    status_thread_id: int | None = None
    status_message_id: int | None = None
    mealtime_thread_id: int | None = None
    vault_thread_id: int | None = None
    vault_message_id: int | None = None
    jam_thread_id: int | None = None
    rules_thread_id: int | None = None
    rules_message_id: int | None = None
    faq_message_ids: tuple[int, ...] | None = None
    viibr_meal_points: int | None = None
    suno_meal_points: int | None = None
    frozen: bool = False
    house_panel_message_id: int | None = None
    status_title_message_id: int | None = None
    vault_title_message_id: int | None = None
    general_channel_id: int | None = None
    shop_thread_id: int | None = None
    shop_message_ids: tuple[int, ...] | None = None
    interaction_thread_id: int | None = None
    helper_role_id: int | None = None
    beta_role_id: int | None = None
    waiting_room_channel_id: int | None = None
    beta_button_message_id: int | None = None
    feedback_channel_id: int | None = None
    race_thread_id: int | None = None
    hall_thread_id: int | None = None
    hall_message_id: int | None = None
    hall_title_message_id: int | None = None
    gallery_thread_id: int | None = None
    limits_json: str | None = None
    launch_at: datetime | None = None
    first_life_name: str | None = None
    polls_channel_id: int | None = None


_COLUMNS = tuple(field.name for field in fields(Settings))
_ID_LISTS = frozenset({"faq_message_ids", "shop_message_ids"})
_FEEDING_ROLES = "qualifying_roles"
_STAFF_ROLES = "staff_roles"
_ROLE_TABLES = (_FEEDING_ROLES, _STAFF_ROLES)


def _to_column(name: str, value: Any) -> Any:
    """A settings value as its column stores it."""
    if name in _ID_LISTS and value is not None:
        return json.dumps(list(value))
    if isinstance(value, datetime):
        return to_db_time(value)
    return value


def _id_list(guild_id: int, name: str, value: str | None) -> tuple[int, ...] | None:
    """A stored id list, or None when there is none or it cannot be read.

    An unreadable list is logged and read as None, so the next setup posts
    what it belongs to again.
    """
    if value is None:
        return None
    try:
        return tuple(int(item) for item in json.loads(value))
    except (ValueError, TypeError):
        log.error(
            "Guild %d has an unreadable %s, read as none: %r", guild_id, name, value
        )
        return None


def _from_row(guild_id: int, row: dict[str, Any]) -> Settings:
    """Settings from a database row."""
    values: dict[str, Any] = {
        name: _id_list(guild_id, name, value) if name in _ID_LISTS else value
        for name, value in row.items()
    }
    values["launch_at"] = from_db_time(row["launch_at"])
    return Settings(**{**values, "frozen": bool(row["frozen"])})


def meal_points(settings: Settings) -> dict[TrackKind, int]:
    """The meal points each kind of track feeds: staff's value, else the rules'."""
    chosen = {
        TrackKind.VIIBR: settings.viibr_meal_points,
        TrackKind.SUNO: settings.suno_meal_points,
    }
    return {
        kind: default if (value := chosen[kind]) is None else value
        for kind, default in rules.MEAL_POINTS.items()
    }


class SettingsRepo:
    """Reads and writes guild settings, the qualifying roles and the staff roles.

    All three are cached in this process after the first read, since nearly
    every guild message needs them, and every write here refreshes its guild.
    There is one bot process, so nothing else changes them behind the cache. A
    read that overlaps a write is not cached, so it cannot bring back an old
    value.
    """

    def __init__(self, db: Database) -> None:
        self._db = db
        self._settings: dict[int, Settings] = {}
        self._role_sets: dict[tuple[str, int], frozenset[int]] = {}
        self._writes: dict[int, int] = {}

    async def get(self, guild_id: int) -> Settings:
        """Return a guild's settings, or the defaults when it has no row yet."""
        cached = self._settings.get(guild_id)
        if cached is not None:
            return cached
        writes = self._writes.get(guild_id, 0)
        settings = await self._read(guild_id)
        if self._writes.get(guild_id, 0) == writes:
            self._settings[guild_id] = settings
        return settings

    async def _read(self, guild_id: int) -> Settings:
        row = await self._db.fetchone(
            f"SELECT {', '.join(_COLUMNS)} FROM {self._db.t('settings')} "
            "WHERE guild_id = %s",
            (guild_id,),
        )
        if row is None:
            return Settings()
        return _from_row(guild_id, row)

    async def update(self, guild_id: int, **values: Any) -> None:
        """Set the named settings; None clears a channel or thread."""
        unknown = set(values) - set(_COLUMNS)
        if unknown:
            raise ValueError(f"Unknown settings: {', '.join(sorted(unknown))}")
        if not values:
            return
        await self._ensure(guild_id)
        assignments = ", ".join(f"{column} = %s" for column in values)
        await self._db.execute(
            f"UPDATE {self._db.t('settings')} SET {assignments} WHERE guild_id = %s",
            (*(_to_column(name, value) for name, value in values.items()), guild_id),
        )
        self._forget(guild_id)

    async def roles(self, guild_id: int) -> frozenset[int]:
        """Return the role ids that qualify a member to feed Wisp."""
        return await self._role_ids(_FEEDING_ROLES, guild_id)

    async def add_role(self, guild_id: int, role_id: int) -> None:
        """Add a qualifying role; adding it twice changes nothing."""
        await self._add_role_id(_FEEDING_ROLES, guild_id, role_id)

    async def remove_role(self, guild_id: int, role_id: int) -> None:
        """Remove a qualifying role."""
        await self._remove_role_id(_FEEDING_ROLES, guild_id, role_id)

    async def staff_roles(self, guild_id: int) -> frozenset[int]:
        """Return the role ids whose members may use the staff commands."""
        return await self._role_ids(_STAFF_ROLES, guild_id)

    async def add_staff_role(self, guild_id: int, role_id: int) -> None:
        """Add a staff role; adding it twice changes nothing."""
        await self._add_role_id(_STAFF_ROLES, guild_id, role_id)

    async def remove_staff_role(self, guild_id: int, role_id: int) -> None:
        """Remove a staff role."""
        await self._remove_role_id(_STAFF_ROLES, guild_id, role_id)

    async def _role_ids(self, table: str, guild_id: int) -> frozenset[int]:
        cached = self._role_sets.get((table, guild_id))
        if cached is not None:
            return cached
        writes = self._writes.get(guild_id, 0)
        rows = await self._db.fetchall(
            f"SELECT role_id FROM {self._db.t(table)} WHERE guild_id = %s",
            (guild_id,),
        )
        role_ids = frozenset(row["role_id"] for row in rows)
        if self._writes.get(guild_id, 0) == writes:
            self._role_sets[(table, guild_id)] = role_ids
        return role_ids

    async def _add_role_id(self, table: str, guild_id: int, role_id: int) -> None:
        await self._db.execute(
            f"INSERT INTO {self._db.t(table)} (guild_id, role_id) "
            "VALUES (%s, %s) ON DUPLICATE KEY UPDATE role_id = role_id",
            (guild_id, role_id),
        )
        self._forget(guild_id)

    async def _remove_role_id(self, table: str, guild_id: int, role_id: int) -> None:
        await self._db.execute(
            f"DELETE FROM {self._db.t(table)} WHERE guild_id = %s AND role_id = %s",
            (guild_id, role_id),
        )
        self._forget(guild_id)

    async def guilds(self) -> list[int]:
        """Return every guild that has settings, in id order."""
        rows = await self._db.fetchall(
            f"SELECT guild_id FROM {self._db.t('settings')} ORDER BY guild_id"
        )
        return [row["guild_id"] for row in rows]

    def _forget(self, guild_id: int) -> None:
        """Drop a guild's cached settings and role lists after a write."""
        self._writes[guild_id] = self._writes.get(guild_id, 0) + 1
        self._settings.pop(guild_id, None)
        for table in _ROLE_TABLES:
            self._role_sets.pop((table, guild_id), None)

    async def _ensure(self, guild_id: int) -> None:
        await self._db.execute(
            f"INSERT INTO {self._db.t('settings')} (guild_id) VALUES (%s) "
            "ON DUPLICATE KEY UPDATE guild_id = guild_id",
            (guild_id,),
        )
