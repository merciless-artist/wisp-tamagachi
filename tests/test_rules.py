"""Sanity checks on the rule tables."""

from datetime import UTC, datetime, timedelta

import pytest

from wisp.chores import _awake_windows
from wisp.links import TrackKind
from wisp.rules import (
    BADGE_BY_KEY,
    BADGES,
    BOND_TIERS,
    CHORE_POINTS,
    COLD_PICTURES,
    CRAVING_GUESSES,
    CRAVING_TIMEOUT,
    FAREWELL_AT_DAY,
    LIGHTS_WINDOW,
    MEAL_POINTS,
    NAP_FOR,
    OLD_FOGEY_AT_DAY,
    POX_PICTURES,
    POX_TALK_PICTURES,
    RHYME_SKILL,
    RHYME_SURE_TURNS,
    ROOM_ARCHIVE_MINUTES,
    SICK_PICTURES,
    SNACKS,
    STAGE_MIN_TIME,
    STAGE_RULES,
    THREAD_NAME_MAX,
    Chore,
    Stage,
    badge_name,
)


def test_snack_keys_are_unique() -> None:
    keys = [snack.key for snack in SNACKS]
    assert len(keys) == len(set(keys))


def test_snack_asset_names_follow_the_key() -> None:
    snack = next(snack for snack in SNACKS if snack.key == "viibrwave")
    assert snack.emoji_name == "snack_viibrwave"
    assert snack.gif_name == "eat_viibrwave.gif"


def test_only_the_daily_snack_is_free() -> None:
    assert [snack.key for snack in SNACKS if snack.cost == 0] == ["sinewave"]


def test_stage_requirements_rise_with_each_stage() -> None:
    ordered = [STAGE_RULES[stage] for stage in (Stage.CHILD, Stage.TEEN, Stage.ADULT)]
    for lower, higher in zip(ordered, ordered[1:]):
        assert lower.growth < higher.growth
        assert lower.share < higher.share
        assert lower.by_day < higher.by_day


def test_every_wisp_is_adult_before_old_age_and_gone_by_day_30() -> None:
    assert STAGE_RULES[Stage.ADULT].by_day < OLD_FOGEY_AT_DAY < FAREWELL_AT_DAY
    assert FAREWELL_AT_DAY == 30
    assert STAGE_MIN_TIME == timedelta(days=3)


def test_every_track_kind_has_meal_points() -> None:
    assert set(MEAL_POINTS) == set(TrackKind)


def test_every_chore_earns_points() -> None:
    assert set(CHORE_POINTS) == set(Chore)
    assert all(points > 0 for points in CHORE_POINTS.values())


def test_the_lights_must_go_off_before_the_nap_ends() -> None:
    assert LIGHTS_WINDOW < NAP_FOR


def test_every_utc_day_has_awake_time_for_a_tantrum() -> None:
    day = datetime(2026, 11, 2, tzinfo=UTC)
    windows = _awake_windows(day)
    assert windows
    assert sum((end - begin for begin, end in windows), timedelta()) > timedelta()


def test_stage_labels() -> None:
    assert [stage.label for stage in Stage] == [
        "Egg",
        "Baby",
        "Child",
        "Teen",
        "Adult",
        "Rockstar",
        "Old Fogey",
    ]


def test_every_hatched_stage_has_a_rhyme_skill_and_sure_turns() -> None:
    assert set(RHYME_SKILL) == set(Stage) - {Stage.EGG}
    assert set(RHYME_SURE_TURNS) == set(RHYME_SKILL)


def test_the_badge_catalog() -> None:
    assert [
        (badge.key, badge.name, badge.cost, badge.bond, badge.needs_tier)
        for badge in BADGES
    ] == [
        ("pickle_diplomat", "Pickle Diplomat", 25, 5, None),
        ("flame_keeper", "Flame Keeper", 100, 15, None),
        ("team_viibr", "Team ViiBR", 175, 25, None),
        ("bandmate", "Bandmate", 250, 25, "Bandmate"),
    ]
    assert {badge.key: badge.phrase for badge in BADGES} == {
        "pickle_diplomat": "is now a Pickle Diplomat",
        "flame_keeper": "is now a Flame Keeper",
        "team_viibr": "joined Team ViiBR",
        "bandmate": "is now one of WiSP's Bandmates",
    }
    assert BOND_TIERS[-1][0] == "Bandmate"
    assert BADGE_BY_KEY["team_viibr"].emoji_name == "badge_team_viibr"
    assert all(len(badge.key) <= 20 for badge in BADGES)


@pytest.mark.parametrize(
    ("key", "name"),
    [
        ("team_viibr", "Team ViiBR"),
        ("egg_warmer", "Egg Warmer"),
        ("viibr_roadie", "ViiBR Roadie"),
        ("some_old_badge", "Some Old Badge"),
    ],
)
def test_a_badge_no_longer_sold_still_has_a_readable_name(key: str, name: str) -> None:
    assert badge_name(key) == name


@pytest.mark.parametrize("stage", list(Stage))
def test_the_pox_pool_is_his_sick_pictures_and_the_sneeze(stage: Stage) -> None:
    expected = (
        *((SICK_PICTURES[stage],) if stage in SICK_PICTURES else ()),
        *((POX_TALK_PICTURES[stage],) if stage in POX_TALK_PICTURES else ()),
        "sneeze.gif",
    )
    assert POX_PICTURES[stage] == expected


@pytest.mark.parametrize(
    ("stage", "pool"),
    [
        (Stage.BABY, ("sick_baby.png", "sneeze.gif")),
        (Stage.CHILD, ("sick_child.png", "childpox.png", "sneeze.gif")),
        (Stage.TEEN, ("sick_teen.png", "teenpox.png", "sneeze.gif")),
        (Stage.ADULT, ("sneeze.gif",)),
    ],
)
def test_child_and_teen_have_an_extra_pox_picture(
    stage: Stage, pool: tuple[str, ...]
) -> None:
    assert POX_PICTURES[stage] == pool


def test_the_cold_pool_is_the_cold_picture_and_the_sneeze() -> None:
    assert COLD_PICTURES == ("wispsick.gif", "sneeze.gif")


def test_craving_numbers() -> None:
    assert CRAVING_GUESSES == 3
    assert CRAVING_TIMEOUT == timedelta(minutes=5)


def test_rooms_fit_what_discord_allows() -> None:
    assert ROOM_ARCHIVE_MINUTES in (60, 1440, 4320, 10080)
    assert THREAD_NAME_MAX == 100
