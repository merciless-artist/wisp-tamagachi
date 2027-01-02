"""Table definitions. Every statement is safe to run repeatedly."""

import logging

from db.database import Database

log = logging.getLogger("wisp")

_KEY_LINE_STARTS = ("PRIMARY", "UNIQUE", "INDEX", "KEY")

_DEFINITIONS: dict[str, str] = {
    "settings": """
        guild_id BIGINT NOT NULL,
        tracks_channel_id BIGINT NULL,
        house_channel_id BIGINT NULL,
        studio_forum_id BIGINT NULL,
        status_thread_id BIGINT NULL,
        status_message_id BIGINT NULL,
        mealtime_thread_id BIGINT NULL,
        vault_thread_id BIGINT NULL,
        vault_message_id BIGINT NULL,
        jam_thread_id BIGINT NULL,
        rules_thread_id BIGINT NULL,
        rules_message_id BIGINT NULL,
        faq_message_ids TEXT NULL,
        viibr_meal_points INT NULL,
        suno_meal_points INT NULL,
        frozen BOOL NOT NULL DEFAULT 0,
        lay_eggs BOOL NOT NULL DEFAULT 1,
        house_panel_message_id BIGINT NULL,
        burrito_thread_id BIGINT NULL,
        status_title_message_id BIGINT NULL,
        vault_title_message_id BIGINT NULL,
        general_channel_id BIGINT NULL,
        shop_thread_id BIGINT NULL,
        shop_message_ids TEXT NULL,
        interaction_thread_id BIGINT NULL,
        interaction_message_id BIGINT NULL,
        helper_role_id BIGINT NULL,
        beta_role_id BIGINT NULL,
        waiting_room_channel_id BIGINT NULL,
        beta_button_message_id BIGINT NULL,
        feedback_channel_id BIGINT NULL,
        race_thread_id BIGINT NULL,
        hall_thread_id BIGINT NULL,
        hall_message_id BIGINT NULL,
        hall_title_message_id BIGINT NULL,
        gallery_thread_id BIGINT NULL,
        limits_json TEXT NULL,
        launch_at DATETIME NULL,
        first_life_name VARCHAR(40) NULL,
        polls_channel_id BIGINT NULL,
        PRIMARY KEY (guild_id)
    """,
    "poll_votes": """
        guild_id BIGINT NOT NULL,
        message_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        voted_at DATETIME NOT NULL,
        PRIMARY KEY (guild_id, message_id, user_id)
    """,
    "qualifying_roles": """
        guild_id BIGINT NOT NULL,
        role_id BIGINT NOT NULL,
        PRIMARY KEY (guild_id, role_id)
    """,
    "staff_roles": """
        guild_id BIGINT NOT NULL,
        role_id BIGINT NOT NULL,
        PRIMARY KEY (guild_id, role_id)
    """,
    "lives": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        version INT NOT NULL,
        phase VARCHAR(10) NOT NULL,
        stage VARCHAR(10) NOT NULL,
        care DOUBLE NOT NULL,
        egg_food INT NOT NULL DEFAULT 0,
        growth INT NOT NULL DEFAULT 0,
        laid_at DATETIME NOT NULL,
        hatch_started_at DATETIME NULL,
        hatched_at DATETIME NULL,
        stage_started_at DATETIME NULL,
        ended_at DATETIME NULL,
        last_tick_at DATETIME NOT NULL,
        phase_seconds DOUBLE NOT NULL DEFAULT 0,
        high_happiness_since DATETIME NULL,
        warned VARCHAR(10) NULL,
        hatched_by BIGINT NULL,
        peak_stage VARCHAR(10) NOT NULL,
        from_coal BOOL NOT NULL DEFAULT 0,
        favorite_snack VARCHAR(20) NULL,
        fondness DOUBLE NOT NULL DEFAULT 50,
        lonely_warned BOOL NOT NULL DEFAULT 0,
        cold_due_at DATETIME NULL,
        cold_left DOUBLE NOT NULL DEFAULT 0,
        had_cold BOOL NOT NULL DEFAULT 0,
        mood_meter DOUBLE NOT NULL DEFAULT 50,
        health_stretch DOUBLE NOT NULL DEFAULT 0,
        wellbeing_stretch DOUBLE NOT NULL DEFAULT 0,
        mood_stretch DOUBLE NOT NULL DEFAULT 0,
        sniffles_left DOUBLE NOT NULL DEFAULT 0,
        mess_in DOUBLE NOT NULL DEFAULT 0,
        mess_left DOUBLE NOT NULL DEFAULT 0,
        mess_gap DOUBLE NOT NULL DEFAULT 0,
        mess_message_id BIGINT NULL,
        tantrum_due_at DATETIME NULL,
        tantrum_left DOUBLE NOT NULL DEFAULT 0,
        tantrum_message_id BIGINT NULL,
        spoiled_until DATETIME NULL,
        nap_slot DATETIME NULL,
        nap_left DOUBLE NOT NULL DEFAULT 0,
        lights_left DOUBLE NOT NULL DEFAULT 0,
        nap_message_id BIGINT NULL,
        cranky_until DATETIME NULL,
        woken_left DOUBLE NOT NULL DEFAULT 0,
        frozen_seconds DOUBLE NOT NULL DEFAULT 0,
        is_test BOOL NOT NULL DEFAULT 0,
        name VARCHAR(40) NULL,
        PRIMARY KEY (id),
        UNIQUE KEY uq_guild_version (guild_id, version)
    """,
    "players": """
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        activated_at DATETIME NULL,
        met_at DATETIME NULL,
        name VARCHAR(24) NULL,
        lifetime_points INT NOT NULL DEFAULT 0,
        balance INT NOT NULL DEFAULT 0,
        bond INT NOT NULL DEFAULT 0,
        pickle_stance VARCHAR(4) NULL,
        offenses INT NOT NULL DEFAULT 0,
        banned_until DATETIME NULL,
        banned_forever BOOL NOT NULL DEFAULT 0,
        room_thread_id BIGINT NULL,
        room_pack_message_id BIGINT NULL,
        rhyme_language VARCHAR(2) NULL,
        help_pings_off BOOL NOT NULL DEFAULT 0,
        disclaimer_seen_at DATETIME NULL,
        caretaker_offered_at DATETIME NULL,
        PRIMARY KEY (guild_id, user_id)
    """,
    "feeds": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        life_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        track_key VARCHAR(80) NOT NULL,
        url VARCHAR(255) NOT NULL,
        meal_points INT NOT NULL,
        message_id BIGINT NOT NULL,
        fed_at DATETIME NOT NULL,
        PRIMARY KEY (id),
        UNIQUE KEY uq_life_track (guild_id, life_id, track_key)
    """,
    "interactions": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        life_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        kind VARCHAR(8) NOT NULL,
        bond INT NOT NULL,
        meal_points INT NOT NULL,
        at DATETIME NOT NULL,
        snack VARCHAR(20) NULL,
        PRIMARY KEY (id),
        INDEX idx_guild_user_at (guild_id, user_id, at)
    """,
    "earnings": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        life_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        amount INT NOT NULL,
        PRIMARY KEY (id),
        INDEX idx_guild_life (guild_id, life_id)
    """,
    "inventory": """
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        snack VARCHAR(20) NOT NULL,
        qty INT NOT NULL DEFAULT 0,
        won INT NOT NULL DEFAULT 0,
        PRIMARY KEY (guild_id, user_id, snack)
    """,
    "keepsakes": """
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        kind VARCHAR(20) NOT NULL,
        version INT NOT NULL,
        given_at DATETIME NOT NULL,
        PRIMARY KEY (guild_id, user_id, kind, version)
    """,
    "notes": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        note VARCHAR(200) NOT NULL,
        at DATETIME NOT NULL,
        PRIMARY KEY (id),
        INDEX idx_guild_user_at (guild_id, user_id, at)
    """,
    "life_story": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        life_id BIGINT NOT NULL,
        kind VARCHAR(20) NOT NULL,
        stage VARCHAR(10) NOT NULL,
        member_id BIGINT NULL,
        at DATETIME NOT NULL,
        PRIMARY KEY (id),
        INDEX idx_guild_life_at (guild_id, life_id, at)
    """,
    "favorites": """
        guild_id BIGINT NOT NULL,
        day DATE NOT NULL,
        user_id BIGINT NOT NULL,
        track_key VARCHAR(80) NOT NULL,
        url VARCHAR(255) NOT NULL,
        picked_at DATETIME NOT NULL,
        artist VARCHAR(100) NULL,
        title VARCHAR(200) NULL,
        PRIMARY KEY (guild_id, day)
    """,
    "expression_uses": """
        guild_id BIGINT NOT NULL,
        name VARCHAR(40) NOT NULL,
        uses INT NOT NULL DEFAULT 0,
        PRIMARY KEY (guild_id, name)
    """,
    "gift_attempts": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        life_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        gift VARCHAR(30) NOT NULL,
        kept BOOL NOT NULL,
        at DATETIME NOT NULL,
        PRIMARY KEY (id),
        INDEX idx_guild_life_at (guild_id, life_id, at)
    """,
    "badge_roles": """
        guild_id BIGINT NOT NULL,
        badge VARCHAR(20) NOT NULL,
        role_id BIGINT NOT NULL,
        PRIMARY KEY (guild_id, badge)
    """,
    "badges": """
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        badge VARCHAR(20) NOT NULL,
        life_id BIGINT NOT NULL,
        version INT NOT NULL,
        bought_at DATETIME NOT NULL,
        removed_at DATETIME NULL,
        PRIMARY KEY (guild_id, user_id, badge, life_id),
        INDEX idx_guild_removed (guild_id, removed_at)
    """,
    "magazines": """
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        magazine VARCHAR(20) NOT NULL,
        life_id BIGINT NOT NULL,
        version INT NOT NULL,
        bought_at DATETIME NOT NULL,
        PRIMARY KEY (guild_id, user_id, magazine, life_id)
    """,
    "viibeez": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        card VARCHAR(40) NOT NULL,
        print_no INT NOT NULL,
        owner_id BIGINT NOT NULL,
        got_at DATETIME NOT NULL,
        PRIMARY KEY (id),
        UNIQUE KEY uq_print (guild_id, card, print_no),
        INDEX idx_guild_owner (guild_id, owner_id)
    """,
    "viibeez_starters": """
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        given_at DATETIME NOT NULL,
        PRIMARY KEY (guild_id, user_id)
    """,
    "viibeez_trades": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        from_id BIGINT NOT NULL,
        to_id BIGINT NOT NULL,
        give_id BIGINT NOT NULL,
        want_id BIGINT NOT NULL,
        made_at DATETIME NOT NULL,
        settled_at DATETIME NULL,
        outcome VARCHAR(10) NULL,
        PRIMARY KEY (id)
    """,
    "drawings": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        life_id BIGINT NOT NULL,
        reason VARCHAR(20) NOT NULL,
        message_id BIGINT NOT NULL,
        at DATETIME NOT NULL,
        PRIMARY KEY (id),
        INDEX idx_guild_at (guild_id, at),
        INDEX idx_guild_user (guild_id, user_id)
    """,
    "cravings": """
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        day DATE NOT NULL,
        snack VARCHAR(20) NOT NULL,
        guesses VARCHAR(200) NOT NULL DEFAULT '',
        last_at DATETIME NOT NULL,
        ended_at DATETIME NULL,
        won BOOL NOT NULL DEFAULT 0,
        bought_at DATETIME NULL,
        fed_at DATETIME NULL,
        PRIMARY KEY (guild_id, user_id, day),
        INDEX idx_open (guild_id, ended_at)
    """,
    "moody_phrases": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        stage VARCHAR(10) NOT NULL,
        phrase VARCHAR(300) NOT NULL,
        artist VARCHAR(100) NOT NULL,
        song VARCHAR(100) NOT NULL,
        year SMALLINT NOT NULL,
        added_by BIGINT NOT NULL,
        added_at DATETIME NOT NULL,
        PRIMARY KEY (id),
        INDEX idx_guild_stage (guild_id, stage)
    """,
    "moody_rounds": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        message_id BIGINT NULL,
        phrase_id BIGINT NOT NULL,
        option_1 BIGINT NOT NULL,
        option_2 BIGINT NOT NULL,
        option_3 BIGINT NOT NULL,
        winner_id BIGINT NULL,
        opened_at DATETIME NOT NULL,
        PRIMARY KEY (id),
        INDEX idx_guild_opened (guild_id, opened_at)
    """,
    "moody_guesses": """
        round_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        PRIMARY KEY (round_id, user_id)
    """,
    "data_fixes": """
        name VARCHAR(40) NOT NULL,
        applied_at DATETIME NOT NULL,
        PRIMARY KEY (name)
    """,
    "beta_testers": """
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        joined_at DATETIME NOT NULL,
        PRIMARY KEY (guild_id, user_id)
    """,
    "tester_activity": """
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        last_at DATETIME NOT NULL,
        PRIMARY KEY (guild_id, user_id)
    """,
    "suno_auth": """
        id TINYINT NOT NULL,
        client_id VARCHAR(255) NOT NULL,
        access_token TEXT NOT NULL,
        refresh_token TEXT NOT NULL,
        expires_at DATETIME NOT NULL,
        scope TEXT NOT NULL,
        updated_at DATETIME NOT NULL,
        PRIMARY KEY (id)
    """,
    "races": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        day DATE NULL,
        slot TINYINT NULL,
        phase VARCHAR(10) NOT NULL,
        is_test BOOL NOT NULL DEFAULT 0,
        start_at DATETIME NOT NULL,
        deadline DATETIME NULL,
        invite_message_id BIGINT NULL,
        joined TEXT NOT NULL,
        thread_id BIGINT NULL,
        board_message_id BIGINT NULL,
        state MEDIUMTEXT NULL,
        winner_id BIGINT NULL,
        song VARCHAR(10) NULL,
        song_url VARCHAR(300) NULL,
        note VARCHAR(200) NULL,
        ended_at DATETIME NULL,
        last_call_message_id BIGINT NULL,
        PRIMARY KEY (id),
        UNIQUE KEY uq_guild_slot (guild_id, day, slot),
        INDEX idx_phase (phase)
    """,
    "slot_spins": """
        id BIGINT NOT NULL AUTO_INCREMENT,
        guild_id BIGINT NOT NULL,
        user_id BIGINT NOT NULL,
        result VARCHAR(8) NOT NULL,
        symbol VARCHAR(8) NULL,
        viibr BOOL NOT NULL,
        points INT NOT NULL,
        spun_at DATETIME NOT NULL,
        PRIMARY KEY (id),
        INDEX idx_guild_user_at (guild_id, user_id, spun_at)
    """,
    "site_key": """
        id TINYINT NOT NULL,
        secret CHAR(64) NOT NULL,
        PRIMARY KEY (id)
    """,
}

# Columns added after their table first went live, by table and column name.
# The live tables hold real data, so every new column is listed here as well as
# in its definition: startup adds it to a table that lacks it. Live columns are
# never dropped, so `settings.lay_eggs`, the old eggs switch,
# `settings.burrito_thread_id`, Burrito's old Studio post, and
# `settings.rules_message_id` and `settings.faq_message_ids`, the old WiSP
# FAQ's messages, stay defined though nothing reads them any more.
_ADDED_COLUMNS: dict[str, dict[str, str]] = {
    "players": {
        "best_rhyme_score": "INT NOT NULL DEFAULT 0",
        "room_thread_id": "BIGINT NULL",
        "room_pack_message_id": "BIGINT NULL",
        "rhyme_language": "VARCHAR(2) NULL",
        "help_pings_off": "BOOL NOT NULL DEFAULT 0",
        "disclaimer_seen_at": "DATETIME NULL",
        "caretaker_offered_at": "DATETIME NULL",
    },
    "inventory": {"won": "INT NOT NULL DEFAULT 0"},
    "settings": {
        "faq_message_ids": "TEXT NULL",
        "lay_eggs": "BOOL NOT NULL DEFAULT 1",
        "house_panel_message_id": "BIGINT NULL",
        "burrito_thread_id": "BIGINT NULL",
        "status_title_message_id": "BIGINT NULL",
        "vault_title_message_id": "BIGINT NULL",
        "general_channel_id": "BIGINT NULL",
        "shop_thread_id": "BIGINT NULL",
        "shop_message_ids": "TEXT NULL",
        "interaction_thread_id": "BIGINT NULL",
        "interaction_message_id": "BIGINT NULL",
        "helper_role_id": "BIGINT NULL",
        "beta_role_id": "BIGINT NULL",
        "waiting_room_channel_id": "BIGINT NULL",
        "beta_button_message_id": "BIGINT NULL",
        "feedback_channel_id": "BIGINT NULL",
        "race_thread_id": "BIGINT NULL",
        "hall_thread_id": "BIGINT NULL",
        "hall_message_id": "BIGINT NULL",
        "hall_title_message_id": "BIGINT NULL",
        "gallery_thread_id": "BIGINT NULL",
        "limits_json": "TEXT NULL",
        "launch_at": "DATETIME NULL",
        "first_life_name": "VARCHAR(40) NULL",
        "polls_channel_id": "BIGINT NULL",
    },
    "badges": {"removed_at": "DATETIME NULL"},
    "favorites": {"artist": "VARCHAR(100) NULL", "title": "VARCHAR(200) NULL"},
    "interactions": {"snack": "VARCHAR(20) NULL"},
    "cravings": {"fed_at": "DATETIME NULL"},
    "gift_attempts": {"stage": "VARCHAR(20) NULL"},
    "lives": {
        "fondness": "DOUBLE NOT NULL DEFAULT 50",
        "lonely_warned": "BOOL NOT NULL DEFAULT 0",
        "cold_due_at": "DATETIME NULL",
        "cold_left": "DOUBLE NOT NULL DEFAULT 0",
        "had_cold": "BOOL NOT NULL DEFAULT 0",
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
        "frozen_seconds": "DOUBLE NOT NULL DEFAULT 0",
        "is_test": "BOOL NOT NULL DEFAULT 0",
        "name": "VARCHAR(40) NULL",
    },
    "races": {"last_call_message_id": "BIGINT NULL"},
}

# Indexes added after their table first went live, by table and index name,
# listed here as well as in the definition for the same reason.
_ADDED_INDEXES: dict[str, dict[str, str]] = {
    "badges": {"idx_guild_removed": "guild_id, removed_at"},
}
# Unique keys added after their table first went live, the same way.
_ADDED_UNIQUE_KEYS: dict[str, dict[str, str]] = {
    "feeds": {"uq_life_track": "guild_id, life_id, track_key"},
}
# Indexes dropped after going live, by table. A track fed the server once ever
# until 2026-11-23; since then it feeds each Wisp once, so a new Wisp can eat
# the tracks an earlier one ate.
_DROPPED_INDEXES: dict[str, tuple[str, ...]] = {"feeds": ("uq_guild_track",)}

# Badge keys renamed after going live, old key to new, in the tables that
# store badge keys. Renaming again finds nothing, so startup can repeat it.
_RENAMED_BADGES: dict[str, str] = {"team_wisp": "team_viibr"}
_BADGE_KEY_TABLES: tuple[str, ...] = ("badge_roles", "badges")

# One-time changes to live data, by name, each run once per database and then
# recorded in `data_fixes`. Each `{name}` is the prefixed table of that name.
# rockstar_streak_on_wellbeing: Mood folded into Wellbeing on 2026-11-06, so a
# living Wisp's Rockstar streak, begun on the old Mood meter, starts over.
# tester_activity_from_history: beta testing began on 2026-11-28, so each
# member's last real action with Wisp before then is read from what was
# already stored: interactions other than chats and pokes, fed tracks, gifts,
# Cravings and medicine.
# nami_trades_called_off, nami_cards_removed: the Nami ViiBeeZ card left the set
# on 2026-12-22 (Myra), so open offers naming a Nami copy end as gone, then
# every Nami copy is taken out of its owner's binder.
# xanetis_trades_called_off, xanetis_cards_removed: the same for the Xanetis
# card, which left the set on 2026-12-27 (Myra).
# mezandria_trades_called_off, mezandria_cards_removed: the same for the
# Mezandria card, removed on 2026-12-27 (Myra).
# vanity_shelf_respelled: the Vanity Roles shelf picture said "Pickle Dipolomat"
# until 2027-01-01. A shelf listed twice no longer matches `cogs.shop.SHELVES`,
# so the ViiBR Vault post deletes its old pictures and posts the new ones.
_DATA_FIXES: dict[str, str] = {
    "rockstar_streak_on_wellbeing": (
        "UPDATE {lives} SET high_happiness_since = NULL WHERE ended_at IS NULL"
    ),
    "tester_activity_from_history": (
        "INSERT INTO {tester_activity} (guild_id, user_id, last_at) "
        "SELECT guild_id, user_id, seen FROM ("
        "SELECT guild_id, user_id, MAX(at) AS seen FROM ("
        "SELECT guild_id, user_id, at FROM {interactions} "
        "WHERE kind NOT IN ('chat', 'poke') "
        "UNION ALL SELECT guild_id, user_id, fed_at FROM {feeds} "
        "UNION ALL SELECT guild_id, user_id, at FROM {gift_attempts} "
        "UNION ALL SELECT guild_id, user_id, last_at FROM {cravings} "
        "UNION ALL SELECT guild_id, member_id, at FROM {life_story} "
        "WHERE kind = 'medicine' AND member_id IS NOT NULL"
        ") AS done GROUP BY guild_id, user_id"
        ") AS latest "
        "ON DUPLICATE KEY UPDATE last_at = GREATEST(last_at, latest.seen)"
    ),
    "nami_trades_called_off": (
        "UPDATE {viibeez_trades} SET outcome = 'gone', "
        "settled_at = UTC_TIMESTAMP() WHERE outcome IS NULL AND ("
        "give_id IN (SELECT id FROM {viibeez} WHERE card = 'nami') "
        "OR want_id IN (SELECT id FROM {viibeez} WHERE card = 'nami'))"
    ),
    "nami_cards_removed": "DELETE FROM {viibeez} WHERE card = 'nami'",
    "xanetis_trades_called_off": (
        "UPDATE {viibeez_trades} SET outcome = 'gone', "
        "settled_at = UTC_TIMESTAMP() WHERE outcome IS NULL AND ("
        "give_id IN (SELECT id FROM {viibeez} WHERE card = 'xanetis') "
        "OR want_id IN (SELECT id FROM {viibeez} WHERE card = 'xanetis'))"
    ),
    "xanetis_cards_removed": "DELETE FROM {viibeez} WHERE card = 'xanetis'",
    "mezandria_trades_called_off": (
        "UPDATE {viibeez_trades} SET outcome = 'gone', "
        "settled_at = UTC_TIMESTAMP() WHERE outcome IS NULL AND ("
        "give_id IN (SELECT id FROM {viibeez} WHERE card = 'mezandria') "
        "OR want_id IN (SELECT id FROM {viibeez} WHERE card = 'mezandria'))"
    ),
    "mezandria_cards_removed": "DELETE FROM {viibeez} WHERE card = 'mezandria'",
    "vanity_shelf_respelled": (
        "UPDATE {settings} SET shop_message_ids = JSON_ARRAY_APPEND("
        "shop_message_ids, '$', JSON_EXTRACT(shop_message_ids, '$[0]')) "
        "WHERE JSON_VALID(shop_message_ids)"
    ),
}

TABLES: tuple[str, ...] = tuple(_DEFINITIONS)


class SchemaError(Exception):
    """A table in the database lacks columns the code needs."""


def _defined_columns(name: str) -> set[str]:
    """The column names of a table: the first word of each non-key line."""
    lines = (line.strip() for line in _DEFINITIONS[name].splitlines())
    columns = {
        line.split()[0]
        for line in lines
        if line and not line.upper().startswith(_KEY_LINE_STARTS)
    }
    return columns | set(_ADDED_COLUMNS.get(name, {}))


async def _columns(db: Database, name: str) -> set[str]:
    rows = await db.fetchall(
        "SELECT column_name AS name FROM information_schema.columns "
        "WHERE table_schema = DATABASE() AND table_name = %s",
        (db.t(name),),
    )
    return {row["name"] for row in rows}


async def _indexes(db: Database, name: str) -> set[str]:
    rows = await db.fetchall(
        "SELECT DISTINCT index_name AS name FROM information_schema.statistics "
        "WHERE table_schema = DATABASE() AND table_name = %s",
        (db.t(name),),
    )
    return {row["name"] for row in rows}


async def create_tables(db: Database) -> None:
    """Create every table that does not exist yet, then add missing columns and
    indexes and drop retired ones.

    Columns and indexes that are already there are skipped, so a normal startup
    does not draw a duplicate note from the server. A retired index is dropped
    only after its replacement is in place. Afterwards every table is
    checked against its definition: extra columns are logged as a warning.
    Then rows stored under a renamed badge key move to the new key, and last
    each one-time data fix the database has not had yet runs.

    Raises:
        SchemaError: A table lacks a defined column, so it was built from an
            older schema and must be rebuilt.
    """
    rows = await db.fetchall(
        "SELECT table_name AS name FROM information_schema.tables "
        "WHERE table_schema = DATABASE()"
    )
    existing = {row["name"] for row in rows}
    for name, columns in _DEFINITIONS.items():
        if db.t(name) not in existing:
            await db.execute(
                f"CREATE TABLE {db.t(name)} ({columns}) "
                "ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
            )
    for name, added in _ADDED_COLUMNS.items():
        present = await _columns(db, name)
        for column, definition in added.items():
            if column not in present:
                await db.execute(
                    f"ALTER TABLE {db.t(name)} "
                    f"ADD COLUMN IF NOT EXISTS {column} {definition}"
                )
    await _add_indexes(db, _ADDED_INDEXES, "INDEX")
    await _add_indexes(db, _ADDED_UNIQUE_KEYS, "UNIQUE INDEX")
    for name, dropped in _DROPPED_INDEXES.items():
        present = await _indexes(db, name)
        for index in dropped:
            if index in present:
                await db.execute(f"DROP INDEX {index} ON {db.t(name)}")
    await _check_columns(db)
    await _rename_badges(db)
    await _apply_data_fixes(db)


async def _add_indexes(
    db: Database, added: dict[str, dict[str, str]], kind: str
) -> None:
    """Create each index in `added` that its table lacks, as a `kind`."""
    for name, indexes in added.items():
        present = await _indexes(db, name)
        for index, columns in indexes.items():
            if index not in present:
                await db.execute(
                    f"CREATE {kind} IF NOT EXISTS {index} ON {db.t(name)} ({columns})"
                )


async def _apply_data_fixes(db: Database) -> None:
    """Run each data fix not recorded in `data_fixes`, then record it.

    A fix is recorded only after it ran, so one cut short runs again on the
    next start; each fix is safe to run twice.
    """
    done = await db.fetchall(f"SELECT name FROM {db.t('data_fixes')}")
    applied = {row["name"] for row in done}
    for name, statement in _DATA_FIXES.items():
        if name in applied:
            continue
        await db.execute(statement.format(**{table: db.t(table) for table in TABLES}))
        await db.execute(
            f"INSERT IGNORE INTO {db.t('data_fixes')} (name, applied_at) "
            "VALUES (%s, UTC_TIMESTAMP())",
            (name,),
        )


async def _rename_badges(db: Database) -> None:
    """Move rows stored under a renamed badge key to its new key.

    A row whose new key is already stored is left under the old key rather
    than overwriting it.
    """
    for table in _BADGE_KEY_TABLES:
        for old, new in _RENAMED_BADGES.items():
            await db.execute(
                f"UPDATE IGNORE {db.t(table)} SET badge = %s WHERE badge = %s",
                (new, old),
            )


async def _check_columns(db: Database) -> None:
    for name in _DEFINITIONS:
        defined = _defined_columns(name)
        present = await _columns(db, name)
        if missing := defined - present:
            raise SchemaError(
                f"Table {db.t(name)} is missing columns: {', '.join(sorted(missing))}"
            )
        if extra := present - defined:
            log.warning(
                "Table %s has columns WiSP does not use: %s",
                db.t(name),
                ", ".join(sorted(extra)),
            )
