import logging
from datetime import UTC, datetime

import pymysql
import pytest

from cogs.shop import SHELVES
from db import schema
from db.database import Database
from db.lives import LifeRepo
from db.schema import TABLES, SchemaError, create_tables
from db.settings import SettingsRepo
from wisp.life import new_egg


async def test_create_tables_is_idempotent(db: Database) -> None:
    await create_tables(db)
    await create_tables(db)
    expected = {db.t(name) for name in TABLES}
    rows = await db.fetchall("SHOW TABLES")
    present = {next(iter(row.values())) for row in rows}
    assert expected <= present
    assert len(expected) == len(TABLES)


async def test_create_tables_adds_columns_missing_from_older_tables(
    db: Database,
) -> None:
    players = db.t("players")
    await db.execute(f"ALTER TABLE {players} DROP COLUMN best_rhyme_score")

    await create_tables(db)

    columns = await db.fetchall(f"SHOW COLUMNS FROM {players}")
    assert "best_rhyme_score" in {column["Field"] for column in columns}
    await db.execute(f"INSERT INTO {players} (guild_id, user_id) VALUES (1, 1)")
    row = await db.fetchone(f"SELECT best_rhyme_score FROM {players}")
    assert row == {"best_rhyme_score": 0}


async def test_create_tables_adds_the_faq_column_to_a_live_settings_table(
    db: Database, caplog: pytest.LogCaptureFixture
) -> None:
    settings = db.t("settings")
    await db.execute(
        f"INSERT INTO {settings} (guild_id, house_channel_id) VALUES (1, 5)"
    )
    await db.execute(f"ALTER TABLE {settings} DROP COLUMN faq_message_ids")
    try:
        with caplog.at_level(logging.WARNING, logger="wisp"):
            await create_tables(db)

        columns = await db.fetchall(f"SHOW COLUMNS FROM {settings}")
        assert "faq_message_ids" in {column["Field"] for column in columns}
        row = await db.fetchone(
            f"SELECT house_channel_id, faq_message_ids FROM {settings}"
        )
        assert row == {"house_channel_id": 5, "faq_message_ids": None}
        assert caplog.records == []
    finally:
        restored = await db.fetchall(f"SHOW COLUMNS FROM {settings}")
        if "faq_message_ids" not in {column["Field"] for column in restored}:
            await db.execute(
                f"ALTER TABLE {settings} ADD COLUMN faq_message_ids TEXT NULL"
            )


async def test_create_tables_adds_removed_at_to_a_live_badges_table(
    db: Database,
) -> None:
    badges = db.t("badges")
    await db.execute(f"ALTER TABLE {badges} DROP COLUMN removed_at")
    try:
        await create_tables(db)

        columns = await db.fetchall(f"SHOW COLUMNS FROM {badges}")
        assert "removed_at" in {column["Field"] for column in columns}
    finally:
        restored = await db.fetchall(f"SHOW COLUMNS FROM {badges}")
        if "removed_at" not in {column["Field"] for column in restored}:
            await db.execute(
                f"ALTER TABLE {badges} ADD COLUMN removed_at DATETIME NULL"
            )


async def test_create_tables_adds_the_removal_index_to_a_live_badges_table(
    db: Database,
) -> None:
    badges = db.t("badges")
    await db.execute(f"DROP INDEX idx_guild_removed ON {badges}")

    await create_tables(db)

    rows = await db.fetchall(f"SHOW INDEX FROM {badges}")
    assert "idx_guild_removed" in {row["Key_name"] for row in rows}


async def test_create_tables_adds_lay_eggs_to_a_live_settings_table(
    db: Database,
) -> None:
    settings = db.t("settings")
    await db.execute(f"INSERT INTO {settings} (guild_id) VALUES (1)")
    await db.execute(f"ALTER TABLE {settings} DROP COLUMN lay_eggs")
    try:
        await create_tables(db)

        row = await db.fetchone(f"SELECT lay_eggs FROM {settings}")
        assert row == {"lay_eggs": 1}
    finally:
        restored = await db.fetchall(f"SHOW COLUMNS FROM {settings}")
        if "lay_eggs" not in {column["Field"] for column in restored}:
            await db.execute(
                f"ALTER TABLE {settings} ADD COLUMN lay_eggs BOOL NOT NULL DEFAULT 1"
            )


async def test_create_tables_adds_the_house_panel_to_a_live_settings_table(
    db: Database,
) -> None:
    settings = db.t("settings")
    await db.execute(f"INSERT INTO {settings} (guild_id) VALUES (1)")
    await db.execute(f"ALTER TABLE {settings} DROP COLUMN house_panel_message_id")
    try:
        await create_tables(db)

        row = await db.fetchone(f"SELECT house_panel_message_id FROM {settings}")
        assert row == {"house_panel_message_id": None}
    finally:
        restored = await db.fetchall(f"SHOW COLUMNS FROM {settings}")
        if "house_panel_message_id" not in {column["Field"] for column in restored}:
            await db.execute(
                f"ALTER TABLE {settings} ADD COLUMN house_panel_message_id BIGINT NULL"
            )


async def test_create_tables_adds_burritos_post_to_a_live_settings_table(
    db: Database,
) -> None:
    settings = db.t("settings")
    await db.execute(f"INSERT INTO {settings} (guild_id) VALUES (1)")
    await db.execute(f"ALTER TABLE {settings} DROP COLUMN burrito_thread_id")
    try:
        await create_tables(db)

        row = await db.fetchone(f"SELECT burrito_thread_id FROM {settings}")
        assert row == {"burrito_thread_id": None}
    finally:
        restored = await db.fetchall(f"SHOW COLUMNS FROM {settings}")
        if "burrito_thread_id" not in {column["Field"] for column in restored}:
            await db.execute(
                f"ALTER TABLE {settings} ADD COLUMN burrito_thread_id BIGINT NULL"
            )


def test_the_care_columns_are_defined_and_added_to_live_tables() -> None:
    definition = schema._DEFINITIONS["lives"]
    defined = {line.split()[0] for line in definition.splitlines() if line.strip()}
    added = schema._ADDED_COLUMNS["lives"]
    care = {
        "fondness": "DOUBLE NOT NULL DEFAULT 50",
        "lonely_warned": "BOOL NOT NULL DEFAULT 0",
    }
    assert set(care) <= defined
    assert care.items() <= added.items()
    for column, column_type in care.items():
        assert f"{column} {column_type}," in definition


async def test_create_tables_adds_care_to_a_live_lives_table(db: Database) -> None:
    lives = db.t("lives")
    await LifeRepo(db).insert(1, new_egg(1, datetime(2026, 10, 26, tzinfo=UTC)))
    await db.execute(
        f"ALTER TABLE {lives} DROP COLUMN fondness, DROP COLUMN lonely_warned"
    )
    try:
        await create_tables(db)

        row = await db.fetchone(f"SELECT fondness, lonely_warned FROM {lives}")
        assert row == {"fondness": 50.0, "lonely_warned": 0}
    finally:
        restored = await db.fetchall(f"SHOW COLUMNS FROM {lives}")
        present = {column["Field"] for column in restored}
        for column, column_type in schema._ADDED_COLUMNS["lives"].items():
            if column not in present:
                await db.execute(
                    f"ALTER TABLE {lives} ADD COLUMN {column} {column_type}"
                )


COLD_COLUMNS = {
    "cold_due_at": "DATETIME NULL",
    "cold_left": "DOUBLE NOT NULL DEFAULT 0",
    "had_cold": "BOOL NOT NULL DEFAULT 0",
}


def test_the_cold_columns_are_defined_and_added_to_live_tables() -> None:
    definition = schema._DEFINITIONS["lives"]
    added = schema._ADDED_COLUMNS["lives"]
    assert COLD_COLUMNS.items() <= added.items()
    for column, column_type in COLD_COLUMNS.items():
        assert f"{column} {column_type}," in definition


async def test_create_tables_adds_the_cold_to_a_live_lives_table(
    db: Database,
) -> None:
    lives = db.t("lives")
    await LifeRepo(db).insert(1, new_egg(1, datetime(2026, 10, 26, tzinfo=UTC)))
    await db.execute(
        f"ALTER TABLE {lives} "
        + ", ".join(f"DROP COLUMN {column}" for column in COLD_COLUMNS)
    )
    try:
        await create_tables(db)

        row = await db.fetchone(f"SELECT {', '.join(COLD_COLUMNS)} FROM {lives}")
        assert row == {"cold_due_at": None, "cold_left": 0.0, "had_cold": 0}
        life = await LifeRepo(db).current(1)
        assert life is not None
        assert (life.cold_due_at, life.cold_left, life.had_cold) == (None, 0.0, False)
    finally:
        restored = await db.fetchall(f"SHOW COLUMNS FROM {lives}")
        present = {column["Field"] for column in restored}
        for column, column_type in schema._ADDED_COLUMNS["lives"].items():
            if column not in present:
                await db.execute(
                    f"ALTER TABLE {lives} ADD COLUMN {column} {column_type}"
                )


async def test_the_team_wisp_badge_becomes_team_viibr_and_renaming_repeats_safely(
    db: Database,
) -> None:
    roles = db.t("badge_roles")
    bought = db.t("badges")
    await db.execute(
        f"INSERT INTO {roles} (guild_id, badge, role_id) VALUES "
        "(1, 'team_wisp', 11), (1, 'flame_keeper', 12), "
        "(2, 'team_wisp', 21), (2, 'team_viibr', 22)"
    )
    await db.execute(
        f"INSERT INTO {bought} (guild_id, user_id, badge, life_id, version, "
        "bought_at) VALUES (1, 5, 'team_wisp', 3, 3, UTC_TIMESTAMP())"
    )

    for _ in range(2):
        await create_tables(db)

    rows = await db.fetchall(
        f"SELECT guild_id, badge, role_id FROM {roles} ORDER BY guild_id, role_id"
    )
    assert [(row["guild_id"], row["badge"], row["role_id"]) for row in rows] == [
        (1, "team_viibr", 11),
        (1, "flame_keeper", 12),
        (2, "team_wisp", 21),
        (2, "team_viibr", 22),
    ]
    assert await db.fetchall(f"SELECT badge FROM {bought}") == [{"badge": "team_viibr"}]


async def test_a_living_wisps_mood_streak_is_cleared_once_for_wellbeing(
    db: Database,
) -> None:
    repo = LifeRepo(db)
    started = datetime(2026, 11, 1, tzinfo=UTC)
    living = new_egg(1, started)
    living.high_mood_since = started
    await repo.insert(1, living)
    ended = new_egg(1, started)
    ended.high_mood_since = started
    ended.ended_at = started
    await repo.insert(2, ended)

    await create_tables(db)

    first = await repo.current(1)
    assert first is not None and first.high_mood_since is None
    gone = await repo.current(2)
    assert gone is not None and gone.high_mood_since == started

    first.high_mood_since = started
    await repo.save(1, first)
    await create_tables(db)

    again = await repo.current(1)
    assert again is not None and again.high_mood_since == started
    assert await db.fetchall(
        f"SELECT name FROM {db.t('data_fixes')} ORDER BY name"
    ) == [
        {"name": "mezandria_cards_removed"},
        {"name": "mezandria_trades_called_off"},
        {"name": "nami_cards_removed"},
        {"name": "nami_trades_called_off"},
        {"name": "rockstar_streak_on_wellbeing"},
        {"name": "tester_activity_from_history"},
        {"name": "vanity_shelf_respelled"},
        {"name": "xanetis_cards_removed"},
        {"name": "xanetis_trades_called_off"},
    ]


async def test_removed_cards_leave_binders_and_their_open_offers_end(
    db: Database,
) -> None:
    cards = db.t("viibeez")
    trades = db.t("viibeez_trades")
    await db.execute(f"DELETE FROM {db.t('data_fixes')}")
    await db.execute(
        f"INSERT INTO {cards} (id, guild_id, card, print_no, owner_id, got_at) "
        "VALUES (1, 1, 'nami', 1, 5, UTC_TIMESTAMP()), "
        "(2, 1, 'toot', 1, 6, UTC_TIMESTAMP()), "
        "(3, 1, 'lang', 1, 5, UTC_TIMESTAMP()), "
        "(4, 1, 'xanetis', 1, 6, UTC_TIMESTAMP()), "
        "(5, 1, 'mezandria', 1, 6, UTC_TIMESTAMP())"
    )
    await db.execute(
        f"INSERT INTO {trades} (id, guild_id, from_id, to_id, give_id, want_id, "
        "made_at) VALUES (1, 1, 5, 6, 1, 2, UTC_TIMESTAMP()), "
        "(2, 1, 5, 6, 3, 2, UTC_TIMESTAMP()), "
        "(3, 1, 5, 6, 3, 4, UTC_TIMESTAMP()), "
        "(4, 1, 5, 6, 3, 5, UTC_TIMESTAMP())"
    )

    await create_tables(db)

    left = await db.fetchall(f"SELECT card FROM {cards} ORDER BY id")
    assert left == [{"card": "toot"}, {"card": "lang"}]
    ended = await db.fetchall(f"SELECT id, outcome FROM {trades} ORDER BY id")
    assert ended == [
        {"id": 1, "outcome": "gone"},
        {"id": 2, "outcome": None},
        {"id": 3, "outcome": "gone"},
        {"id": 4, "outcome": "gone"},
    ]


async def test_the_vault_shelves_are_posted_again_once_for_the_respelled_picture(
    db: Database,
) -> None:
    shelves = tuple(range(1588606396704886827, 1588606396704886827 + len(SHELVES)))
    await SettingsRepo(db).update(1, shop_message_ids=shelves)
    await SettingsRepo(db).update(2, shop_message_ids=None)
    await db.execute(f"DELETE FROM {db.t('data_fixes')}")

    await create_tables(db)
    await create_tables(db)

    stored = (await SettingsRepo(db).get(1)).shop_message_ids
    assert stored == (*shelves, shelves[0])
    assert len(stored) != len(SHELVES)
    assert (await SettingsRepo(db).get(2)).shop_message_ids is None


async def test_create_tables_adds_staff_roles_beside_live_tables(
    db: Database,
) -> None:
    settings = db.t("settings")
    staff_roles = db.t("staff_roles")
    await db.execute(f"INSERT INTO {settings} (guild_id) VALUES (1)")
    await db.execute(f"DROP TABLE {staff_roles}")

    await create_tables(db)

    assert await db.fetchone(f"SELECT guild_id FROM {settings}") == {"guild_id": 1}
    await db.execute(f"INSERT INTO {staff_roles} (guild_id, role_id) VALUES (1, 2)")
    with pytest.raises(pymysql.err.IntegrityError):
        await db.execute(f"INSERT INTO {staff_roles} (guild_id, role_id) VALUES (1, 2)")


async def test_create_tables_adds_magazines_beside_live_tables(db: Database) -> None:
    settings = db.t("settings")
    bought = db.t("magazines")
    await db.execute(f"INSERT INTO {settings} (guild_id) VALUES (1)")
    await db.execute(f"DROP TABLE {bought}")

    await create_tables(db)

    assert await db.fetchone(f"SELECT guild_id FROM {settings}") == {"guild_id": 1}
    insert = (
        f"INSERT INTO {bought} "
        "(guild_id, user_id, magazine, life_id, version, bought_at) "
        "VALUES (1, 2, 'viibrations', %s, %s, '2026-10-27 12:00:00')"
    )
    await db.execute(insert, (3, 3))
    await db.execute(insert, (4, 4))
    with pytest.raises(pymysql.err.IntegrityError):
        await db.execute(insert, (3, 3))


_FEED = (
    "INSERT INTO {feeds} "
    "(guild_id, life_id, user_id, track_key, url, meal_points, message_id, "
    "fed_at) VALUES (1, %s, 1, 'suno:a', 'u', 1, 1, UTC_TIMESTAMP())"
)


async def test_track_key_is_unique_per_life(db: Database) -> None:
    insert = _FEED.format(feeds=db.t("feeds"))
    await db.insert(insert, (1,))
    await db.insert(insert, (2,))
    with pytest.raises(pymysql.err.IntegrityError):
        await db.insert(insert, (1,))


async def test_a_live_feeds_table_moves_to_one_feed_per_life(db: Database) -> None:
    feeds = db.t("feeds")
    await db.execute(f"DROP INDEX uq_life_track ON {feeds}")
    await db.execute(
        f"CREATE UNIQUE INDEX uq_guild_track ON {feeds} (guild_id, track_key)"
    )
    await db.insert(_FEED.format(feeds=feeds), (1,))

    await create_tables(db)
    await create_tables(db)

    rows = await db.fetchall(f"SHOW INDEX FROM {feeds}")
    names = {row["Key_name"] for row in rows}
    assert "uq_life_track" in names
    assert "uq_guild_track" not in names
    await db.insert(_FEED.format(feeds=feeds), (2,))
    with pytest.raises(pymysql.err.IntegrityError):
        await db.insert(_FEED.format(feeds=feeds), (1,))


async def test_matching_tables_pass_the_column_check(
    db: Database, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="wisp"):
        await create_tables(db)

    assert caplog.records == []


async def test_a_table_missing_a_column_refuses_to_start(db: Database) -> None:
    notes = db.t("notes")
    await db.execute(f"ALTER TABLE {notes} DROP COLUMN note")
    try:
        with pytest.raises(SchemaError, match=rf"{notes}.*\bnote\b"):
            await create_tables(db)
    finally:
        await db.execute(f"DROP TABLE {notes}")
        await create_tables(db)

    columns = await db.fetchall(f"SHOW COLUMNS FROM {notes}")
    assert "note" in {column["Field"] for column in columns}


async def test_an_extra_column_is_only_a_warning(
    db: Database, caplog: pytest.LogCaptureFixture
) -> None:
    notes = db.t("notes")
    await db.execute(f"ALTER TABLE {notes} ADD COLUMN leftover INT NULL")
    try:
        with caplog.at_level(logging.WARNING, logger="wisp"):
            await create_tables(db)
    finally:
        await db.execute(f"ALTER TABLE {notes} DROP COLUMN leftover")

    assert any(
        record.levelno == logging.WARNING
        and notes in record.getMessage()
        and "leftover" in record.getMessage()
        for record in caplog.records
    )


METERS_AND_CHORES_COLUMNS = {
    "mood_meter": "DOUBLE NOT NULL DEFAULT 50",
    "health_stretch": "DOUBLE NOT NULL DEFAULT 0",
    "wellbeing_stretch": "DOUBLE NOT NULL DEFAULT 0",
    "mood_stretch": "DOUBLE NOT NULL DEFAULT 0",
    "sniffles_left": "DOUBLE NOT NULL DEFAULT 0",
    "mess_in": "DOUBLE NOT NULL DEFAULT 0",
    "mess_left": "DOUBLE NOT NULL DEFAULT 0",
    "mess_gap": "DOUBLE NOT NULL DEFAULT 0",
    "mess_message_id": "BIGINT NULL",
    "tantrum_due_at": "DATETIME NULL",
    "tantrum_left": "DOUBLE NOT NULL DEFAULT 0",
    "tantrum_message_id": "BIGINT NULL",
    "spoiled_until": "DATETIME NULL",
    "nap_slot": "DATETIME NULL",
    "nap_left": "DOUBLE NOT NULL DEFAULT 0",
    "lights_left": "DOUBLE NOT NULL DEFAULT 0",
    "nap_message_id": "BIGINT NULL",
    "cranky_until": "DATETIME NULL",
    "woken_left": "DOUBLE NOT NULL DEFAULT 0",
}


def test_the_meters_and_chores_columns_are_defined_and_added_to_live_tables() -> None:
    definition = schema._DEFINITIONS["lives"]
    added = schema._ADDED_COLUMNS["lives"]
    defined = schema._defined_columns("lives")
    for column, column_type in METERS_AND_CHORES_COLUMNS.items():
        assert column in defined
        assert added[column] == column_type
        assert f"{column} {column_type}," in definition


def test_the_frozen_seconds_column_is_defined_and_added_to_live_tables() -> None:
    column_type = "DOUBLE NOT NULL DEFAULT 0"
    assert schema._ADDED_COLUMNS["lives"]["frozen_seconds"] == column_type
    assert f"frozen_seconds {column_type}," in schema._DEFINITIONS["lives"]


async def test_create_tables_adds_frozen_seconds_to_a_live_lives_table(
    db: Database,
) -> None:
    lives = db.t("lives")
    await LifeRepo(db).insert(1, new_egg(1, datetime(2026, 11, 2, tzinfo=UTC)))
    await db.execute(f"ALTER TABLE {lives} DROP COLUMN frozen_seconds")
    try:
        await create_tables(db)

        life = await LifeRepo(db).current(1)
        assert life is not None
        assert life.frozen_seconds == 0.0
    finally:
        present = {
            column["Field"]
            for column in await db.fetchall(f"SHOW COLUMNS FROM {lives}")
        }
        if "frozen_seconds" not in present:
            await db.execute(
                f"ALTER TABLE {lives} ADD COLUMN frozen_seconds "
                "DOUBLE NOT NULL DEFAULT 0"
            )


async def test_create_tables_adds_meters_and_chores_to_a_live_lives_table(
    db: Database,
) -> None:
    lives = db.t("lives")
    await LifeRepo(db).insert(1, new_egg(1, datetime(2026, 11, 2, tzinfo=UTC)))
    await db.execute(
        f"ALTER TABLE {lives} "
        + ", ".join(f"DROP COLUMN {column}" for column in METERS_AND_CHORES_COLUMNS)
    )
    try:
        await create_tables(db)

        present = {
            column["Field"]
            for column in await db.fetchall(f"SHOW COLUMNS FROM {lives}")
        }
        assert set(METERS_AND_CHORES_COLUMNS) <= present
        life = await LifeRepo(db).current(1)
        assert life is not None
        assert life.wellbeing_stretch == 0
        assert life.nap_left == 0
        assert life.woken_left == 0
        assert life.mess_message_id is None
    finally:
        restored = await db.fetchall(f"SHOW COLUMNS FROM {lives}")
        present = {column["Field"] for column in restored}
        for column, column_type in schema._ADDED_COLUMNS["lives"].items():
            if column not in present:
                await db.execute(
                    f"ALTER TABLE {lives} ADD COLUMN {column} {column_type}"
                )


async def test_create_tables_adds_room_columns_to_a_live_players_table(
    db: Database,
) -> None:
    players = db.t("players")
    await db.execute(f"INSERT INTO {players} (guild_id, user_id) VALUES (1, 1)")
    await db.execute(
        f"ALTER TABLE {players} "
        "DROP COLUMN room_thread_id, DROP COLUMN room_pack_message_id"
    )
    try:
        await create_tables(db)

        row = await db.fetchone(
            f"SELECT room_thread_id, room_pack_message_id FROM {players}"
        )
        assert row == {"room_thread_id": None, "room_pack_message_id": None}
    finally:
        present = {
            column["Field"]
            for column in await db.fetchall(f"SHOW COLUMNS FROM {players}")
        }
        for column, column_type in schema._ADDED_COLUMNS["players"].items():
            if column not in present:
                await db.execute(
                    f"ALTER TABLE {players} ADD COLUMN {column} {column_type}"
                )


async def test_create_tables_adds_rhyme_language_to_a_live_players_table(
    db: Database,
) -> None:
    players = db.t("players")
    await db.execute(f"INSERT INTO {players} (guild_id, user_id) VALUES (1, 1)")
    await db.execute(f"ALTER TABLE {players} DROP COLUMN rhyme_language")
    try:
        await create_tables(db)
        await create_tables(db)

        row = await db.fetchone(f"SELECT rhyme_language FROM {players}")
        assert row == {"rhyme_language": None}
    finally:
        present = {
            column["Field"]
            for column in await db.fetchall(f"SHOW COLUMNS FROM {players}")
        }
        if "rhyme_language" not in present:
            await db.execute(
                f"ALTER TABLE {players} ADD COLUMN rhyme_language "
                f"{schema._ADDED_COLUMNS['players']['rhyme_language']}"
            )


async def test_create_tables_adds_won_to_a_live_inventory_table(
    db: Database,
) -> None:
    inventory = db.t("inventory")
    await db.execute(
        f"INSERT INTO {inventory} (guild_id, user_id, snack, qty) "
        "VALUES (1, 1, 'cheese', 2)"
    )
    await db.execute(f"ALTER TABLE {inventory} DROP COLUMN won")
    try:
        await create_tables(db)

        row = await db.fetchone(f"SELECT qty, won FROM {inventory}")
        assert row == {"qty": 2, "won": 0}
    finally:
        present = {
            column["Field"]
            for column in await db.fetchall(f"SHOW COLUMNS FROM {inventory}")
        }
        if "won" not in present:
            await db.execute(
                f"ALTER TABLE {inventory} ADD COLUMN won INT NOT NULL DEFAULT 0"
            )


async def test_create_tables_adds_cravings_beside_live_tables(db: Database) -> None:
    settings = db.t("settings")
    cravings = db.t("cravings")
    await db.execute(f"INSERT INTO {settings} (guild_id) VALUES (1)")
    await db.execute(f"DROP TABLE {cravings}")

    await create_tables(db)

    assert await db.fetchone(f"SELECT guild_id FROM {settings}") == {"guild_id": 1}
    insert = (
        f"INSERT INTO {cravings} (guild_id, user_id, day, snack, last_at) "
        "VALUES (1, 2, %s, 'cheese', '2026-11-23 12:00:00')"
    )
    await db.execute(insert, ("2026-11-23",))
    await db.execute(insert, ("2026-11-24",))
    with pytest.raises(pymysql.err.IntegrityError):
        await db.execute(insert, ("2026-11-23",))
    row = await db.fetchone(
        f"SELECT guesses, ended_at, won, bought_at FROM {cravings} LIMIT 1"
    )
    assert row == {"guesses": "", "ended_at": None, "won": 0, "bought_at": None}


@pytest.mark.parametrize(
    ("table", "column", "insert"),
    [
        (
            "favorites",
            "title",
            "(guild_id, day, user_id, track_key, url, picked_at) "
            "VALUES (1, '2026-11-22', 2, 'viibr:x', 'https://viibrmusic.com/s/x', "
            "'2026-11-23 00:05:00')",
        ),
        (
            "interactions",
            "snack",
            "(guild_id, life_id, user_id, kind, bond, meal_points, at) "
            "VALUES (1, 1, 2, 'snack', 1, 8, '2026-11-23 12:00:00')",
        ),
        (
            "cravings",
            "fed_at",
            "(guild_id, user_id, day, snack, last_at) "
            "VALUES (1, 2, '2026-11-23', 'cheese', '2026-11-23 12:00:00')",
        ),
    ],
)
async def test_create_tables_adds_lunchbox_columns_to_live_tables(
    db: Database, table: str, column: str, insert: str
) -> None:
    name = db.t(table)
    await db.execute(f"INSERT INTO {name} {insert}")
    await db.execute(f"ALTER TABLE {name} DROP COLUMN {column}")
    try:
        await create_tables(db)
        await create_tables(db)

        row = await db.fetchone(f"SELECT user_id, {column} FROM {name}")
        assert row == {"user_id": 2, column: None}
    finally:
        present = {
            field["Field"] for field in await db.fetchall(f"SHOW COLUMNS FROM {name}")
        }
        if column not in present:
            definition = schema._ADDED_COLUMNS[table][column]
            await db.execute(f"ALTER TABLE {name} ADD COLUMN {column} {definition}")
