"""Tests for the Music Fest race's rules, board and turns, with no Discord."""

import json
import random

import pytest

from wisp.language import Language
from wisp.race import (
    EMPTY,
    HEAD,
    KNOCKED_OUT,
    LANES,
    Choice,
    Deal,
    Event,
    EventKind,
    Move,
    Race,
    Racer,
    Refusal,
    aim_sabotage,
    answer_deal,
    board,
    can_move,
    choose,
    claim_sabotage,
    contenders,
    describe,
    everyone_chose,
    flip_off,
    from_json,
    new_race,
    pick_partner,
    play_turn,
    racer_of,
    sabotage_open,
    sabotage_targets,
    start_turn,
    take_bonus,
    to_json,
    turn_length,
)
from wisp.race_text import RACE_TEXT
from wisp.rules import (
    RACE_FAST_TURN,
    RACE_LENGTH,
    RACE_MAX_PLAYERS,
    RACE_MAX_TURNS,
    RACE_MINE_SURVIVE_ODDS,
    RACE_MINES,
    RACE_RATS,
    RACE_SABOTAGE_LIMIT,
    RACE_SAFE_END,
    RACE_SAFE_START,
    RACE_SLOW_TURN,
    RACE_SLOW_TURNS,
)

A, B, C = 1, 2, 3
WIN, LOSE = 0.0, 0.99


class Scripted(random.Random):
    """A random source whose `random()` answers come from a list, in order."""

    def __init__(self, *answers: float) -> None:
        super().__init__(0)
        self._answers = list(answers)

    def random(self) -> float:
        return self._answers.pop(0)


def _race(*positions: int) -> Race:
    """Players A, B, C... at `positions`, no tiles, turn 1 open."""
    racers = [Racer(user_id, position) for user_id, position in enumerate(positions, 1)]
    return Race(racers=racers, mines=[], rats=[], turn=1)


def _kinds(race: Race) -> list[tuple[EventKind, int]]:
    return [(event.kind, event.user_id) for event in race.events]


# ---
# Starting
# ---


def test_new_race_hides_tiles_in_the_lanes_away_from_both_ends() -> None:
    race = new_race([A, B, C], random.Random(5))
    hidden = race.mines + race.rats
    assert [racer.user_id for racer in race.racers] == [A, B, C]
    assert len(race.mines) == RACE_MINES and len(race.rats) == RACE_RATS
    assert len(set(hidden)) == len(hidden)
    for lane, row in hidden:
        assert 0 <= lane < 3
        assert RACE_SAFE_START < row <= RACE_LENGTH - RACE_SAFE_END


@pytest.mark.parametrize("count", [0, RACE_MAX_PLAYERS + 1])
def test_new_race_refuses_a_bad_number_of_players(count: int) -> None:
    with pytest.raises(ValueError):
        new_race(list(range(1, count + 1)), random.Random(1))


def test_turns_speed_up_after_the_slow_ones() -> None:
    assert turn_length(1) == RACE_SLOW_TURN
    assert turn_length(RACE_SLOW_TURNS) == RACE_SLOW_TURN
    assert turn_length(RACE_SLOW_TURNS + 1) == RACE_FAST_TURN


@pytest.mark.parametrize(("roll", "offered"), [(0.1, True), (0.9, False)])
def test_the_bonus_shows_up_at_random(roll: float, offered: bool) -> None:
    race = _race(0, 0, 0)
    race.turn = 0
    start_turn(race, Scripted(roll))
    assert race.turn == 1
    assert race.bonus_offered is offered
    assert not race.sabotage_offered


def test_sabotage_and_the_bonus_show_up_near_the_finish() -> None:
    race = _race(RACE_LENGTH - 3, 0, 0)
    start_turn(race, Scripted(LOSE))
    assert race.sabotage_offered and race.bonus_offered


def test_a_new_turn_clears_the_last_ones_choices() -> None:
    race = _race(0, 0, 0)
    race.moves = {A: Move.FORWARD}
    for name, who in (("bonus_by", A), ("saboteur", B), ("sabotaged", C)):
        setattr(race, name, who)
    start_turn(race, Scripted(LOSE))
    assert race.moves == {}
    assert (race.bonus_by, race.saboteur, race.sabotaged) == (None, None, None)


# ---
# Pressing
# ---


def test_each_player_picks_one_move_a_turn() -> None:
    race = _race(0, 0, 0)
    assert choose(race, A, Move.FORWARD) is None
    assert choose(race, A, Move.GAMBLE) is Refusal.ALREADY
    assert choose(race, 99, Move.FORWARD) is Refusal.NOT_RACING
    assert race.moves == {A: Move.FORWARD}


@pytest.mark.parametrize(
    ("racer", "refusal"),
    [
        (Racer(A, out=True), Refusal.OUT),
        (Racer(A, lost_turns=1), Refusal.LOST_TURN),
        (Racer(A, waiting=True), Refusal.WAITING),
    ],
)
def test_players_who_cannot_move_are_told_why(racer: Racer, refusal: Refusal) -> None:
    race = Race(racers=[racer, Racer(B)], mines=[], rats=[], turn=1)
    assert not can_move(racer)
    assert choose(race, A, Move.FORWARD) is refusal


def test_the_bonus_goes_to_the_first_press_only() -> None:
    race = _race(0, 0, 0)
    assert take_bonus(race, A) is Refusal.NOT_OFFERED
    race.bonus_offered = True
    assert take_bonus(race, A) is None
    assert take_bonus(race, B) is Refusal.TAKEN
    assert race.bonus_by == A


def test_sabotage_closes_once_the_bonus_is_taken() -> None:
    race = _race(RACE_LENGTH - 2, 0, 0)
    race.bonus_offered = race.sabotage_offered = True
    assert sabotage_open(race)
    take_bonus(race, B)
    assert not sabotage_open(race)
    assert claim_sabotage(race, C) is Refusal.TAKEN


def test_a_knocked_out_player_can_still_sabotage() -> None:
    race = _race(RACE_LENGTH - 2, 0, 0)
    race.racers[2].out = True
    race.bonus_offered = race.sabotage_offered = True
    assert claim_sabotage(race, C) is None
    assert claim_sabotage(race, B) is Refusal.TAKEN
    assert aim_sabotage(race, B, A) is Refusal.NOT_YOURS
    assert aim_sabotage(race, C, A) is None
    assert aim_sabotage(race, C, B) is Refusal.ALREADY


def test_nobody_is_sabotaged_past_the_limit_or_by_themselves() -> None:
    race = _race(0, 0, 0)
    race.racers[1].sabotaged = RACE_SABOTAGE_LIMIT
    race.racers[2].out = True
    assert [racer.user_id for racer in sabotage_targets(race, A)] == []
    assert [racer.user_id for racer in sabotage_targets(race, B)] == [A]


def test_the_rat_finder_picks_a_partner_then_both_answer() -> None:
    race = _race(0, 0, 0)
    race.deal = Deal(A)
    assert answer_deal(race, A, Choice.RAT) is Refusal.NOT_OFFERED
    assert pick_partner(race, B, C) is Refusal.NOT_YOURS
    assert pick_partner(race, A, A) is Refusal.BAD_PICK
    assert pick_partner(race, A, C) is None
    assert pick_partner(race, A, B) is Refusal.ALREADY
    assert answer_deal(race, B, Choice.RAT) is Refusal.NOT_YOURS
    assert answer_deal(race, C, Choice.RAT) is None
    assert answer_deal(race, C, Choice.QUIET) is Refusal.ALREADY


def test_a_turn_ends_early_only_once_everything_is_in() -> None:
    race = _race(0, 0, 0)
    race.racers[2].lost_turns = 1
    choose(race, A, Move.FORWARD)
    assert not everyone_chose(race)
    choose(race, B, Move.WAIT)
    assert everyone_chose(race)
    race.deal = Deal(A, partner=B, choices={A: Choice.QUIET})
    assert not everyone_chose(race)
    answer_deal(race, B, Choice.QUIET)
    race.saboteur = A
    assert not everyone_chose(race)
    race.sabotaged = B
    assert everyone_chose(race)


# ---
# Playing a turn
# ---


def test_forward_moves_and_no_press_stays() -> None:
    race = _race(0, 0, 0)
    choose(race, A, Move.FORWARD)
    play_turn(race, Scripted())
    assert [racer.position for racer in race.racers] == [1, 0, 0]
    assert _kinds(race) == [
        (EventKind.FORWARD, A),
        (EventKind.IDLE, B),
        (EventKind.IDLE, C),
    ]


def test_a_won_gamble_lands_just_past_the_nearest_player_ahead() -> None:
    race = _race(1, 4, 6)
    choose(race, A, Move.GAMBLE)
    play_turn(race, Scripted(WIN))
    assert racer_of(race, A) == Racer(A, 5)


def test_the_leaders_won_gamble_is_two_spaces() -> None:
    race = _race(6, 4, 1)
    choose(race, A, Move.GAMBLE)
    play_turn(race, Scripted(WIN))
    assert racer_of(race, A) == Racer(A, 8)


def test_a_lost_gamble_costs_the_next_turn() -> None:
    race = _race(2, 0, 0)
    choose(race, A, Move.GAMBLE)
    play_turn(race, Scripted(LOSE))
    racer = racer_of(race, A)
    assert racer is not None and racer.position == 2 and racer.lost_turns == 1
    start_turn(race, Scripted(LOSE))
    assert choose(race, A, Move.FORWARD) is Refusal.LOST_TURN
    play_turn(race, Scripted())
    assert (EventKind.LOST_TURN, A) in _kinds(race)
    assert racer.lost_turns == 0


@pytest.mark.parametrize(("roll", "position"), [(WIN, 3), (LOSE, 0)])
def test_wait_rolls_for_three_on_the_next_turn(roll: float, position: int) -> None:
    race = _race(0, 0, 0)
    choose(race, A, Move.WAIT)
    play_turn(race, Scripted())
    racer = racer_of(race, A)
    assert racer is not None and racer.waiting
    start_turn(race, Scripted(LOSE))
    play_turn(race, Scripted(roll))
    assert racer.position == position and not racer.waiting


def test_the_bonus_adds_one_on_top_of_the_move() -> None:
    race = _race(0, 0, 0)
    race.bonus_offered = True
    choose(race, A, Move.FORWARD)
    take_bonus(race, A)
    play_turn(race, Scripted())
    assert racer_of(race, A) == Racer(A, 2)


def test_sabotage_cancels_the_targets_forward_steps() -> None:
    race = _race(RACE_LENGTH - 2, 0, 0)
    race.bonus_offered = race.sabotage_offered = True
    choose(race, A, Move.FORWARD)
    claim_sabotage(race, B)
    aim_sabotage(race, B, A)
    play_turn(race, Scripted())
    racer = racer_of(race, A)
    assert racer is not None and racer.position == RACE_LENGTH - 2
    assert racer.sabotaged == 1
    assert (EventKind.SABOTAGED, A) in _kinds(race)


@pytest.mark.parametrize(
    ("said_a", "said_b", "positions", "lost"),
    [
        (None, None, (6, 6), (0, 0)),
        (Choice.QUIET, Choice.QUIET, (6, 6), (0, 0)),
        (Choice.RAT, Choice.QUIET, (8, 3), (0, 0)),
        (Choice.QUIET, Choice.RAT, (3, 8), (0, 0)),
        (Choice.RAT, Choice.RAT, (5, 5), (1, 1)),
    ],
)
def test_the_snitch_deal_pays_out(
    said_a: Choice | None,
    said_b: Choice | None,
    positions: tuple[int, int],
    lost: tuple[int, int],
) -> None:
    race = _race(5, 5, 0)
    race.deal = Deal(A, partner=B)
    for who, said in ((A, said_a), (B, said_b)):
        if said is not None:
            answer_deal(race, who, said)
    play_turn(race, Scripted())
    assert (race.racers[0].position, race.racers[1].position) == positions
    assert (race.racers[0].lost_turns, race.racers[1].lost_turns) == lost
    assert race.deal is None


def test_a_deal_without_a_partner_just_closes() -> None:
    race = _race(5, 5, 0)
    race.deal = Deal(A)
    play_turn(race, Scripted())
    assert race.deal is None
    assert [racer.position for racer in race.racers] == [5, 5, 0]


def test_tails_on_the_landmine_knocks_a_player_out() -> None:
    race = _race(3, 0, 0)
    race.mines = [(0, 4)]
    choose(race, A, Move.FORWARD)
    play_turn(race, Scripted(RACE_MINE_SURVIVE_ODDS))
    racer = racer_of(race, A)
    assert racer is not None and racer.out
    assert (EventKind.MINE, A) in _kinds(race)
    assert race.mines == [(0, 4)]


def test_heads_on_the_landmine_keeps_a_player_in() -> None:
    race = _race(3, 0, 0)
    race.mines = [(0, 4)]
    choose(race, A, Move.FORWARD)
    play_turn(race, Scripted(RACE_MINE_SURVIVE_ODDS - 0.01))
    racer = racer_of(race, A)
    assert racer is not None and not racer.out
    assert racer.position == 4
    assert (EventKind.MINE_SURVIVED, A) in _kinds(race)
    assert (EventKind.MINE, A) not in _kinds(race)
    assert race.mines == [(0, 4)]


def test_a_rat_tile_sets_up_one_deal_and_springs_once() -> None:
    race = _race(3, 3, 0)
    race.rats = [(0, 4), (1, 4)]
    choose(race, A, Move.FORWARD)
    choose(race, B, Move.FORWARD)
    play_turn(race, Scripted())
    assert race.deal == Deal(A)
    assert race.used_rats == [(0, 4)]
    assert race.rats == [(1, 4)]


def test_nobody_passes_the_finish_or_drops_below_start() -> None:
    race = _race(RACE_LENGTH - 1, 1, 0)
    race.bonus_offered = True
    choose(race, A, Move.FORWARD)
    take_bonus(race, A)
    race.deal = Deal(B, partner=C, choices={B: Choice.QUIET, C: Choice.RAT})
    play_turn(race, Scripted())
    assert race.racers[0].position == RACE_LENGTH
    assert race.racers[1].position == 0
    assert (EventKind.FINISHED, A) in _kinds(race)


# ---
# Winning
# ---


def test_whoever_reaches_the_finish_contends() -> None:
    race = _race(RACE_LENGTH, RACE_LENGTH, 3)
    assert contenders(race) == [A, B]


def test_the_race_goes_on_before_the_turn_limit() -> None:
    assert contenders(_race(9, 9, 3)) == []


def test_at_the_turn_limit_the_furthest_still_in_contend() -> None:
    race = _race(9, 9, 12)
    race.turn = RACE_MAX_TURNS
    race.racers[2].out = True
    assert contenders(race) == [A, B]


def test_two_tied_players_flip_once() -> None:
    winner, flips = flip_off([A, B], Scripted(LOSE))
    assert winner == B
    assert [(flip.heads, flip.tails, flip.winner) for flip in flips] == [(A, B, B)]


def test_three_tied_players_flip_two_at_a_time() -> None:
    winner, flips = flip_off([A, B, C], Scripted(WIN, WIN))
    assert winner == C
    assert [(flip.heads, flip.tails) for flip in flips] == [(A, B), (C, A)]


def test_a_tiebreak_needs_players() -> None:
    with pytest.raises(ValueError):
        flip_off([], Scripted())


# ---
# Showing and saving
# ---


def test_the_board_fills_each_lane_up_to_its_head() -> None:
    race = _race(2, 0, 5)
    race.racers[2].out = True
    rows = board(race).splitlines()
    assert rows[0] == "🚩 FINISH 🚩"
    assert len(rows) == RACE_LENGTH + 3
    row_one, row_two, row_five = rows[RACE_LENGTH], rows[RACE_LENGTH - 1], rows[-7]
    assert row_one == f"▐{LANES[0].circle}▐ {EMPTY}▐ {LANES[2].circle}▐ 1"
    assert row_two == f"▐{HEAD}▐ {EMPTY}▐ {LANES[2].circle}▐ 2"
    assert row_five.startswith(f"▐{EMPTY}▐ {EMPTY}▐ {KNOCKED_OUT}▐ 5")
    assert (
        rows[-2] == f"▐{LANES[0].square}▐ {LANES[1].square}▐ {LANES[2].square}▐ START"
    )


def test_the_news_names_players_by_color_and_mention() -> None:
    race = _race(0, 0, 0)
    race.deal = Deal(A, partner=B, choices={A: Choice.RAT, B: Choice.QUIET})
    play_turn(race, Scripted())
    rat = next(event for event in race.events if event.kind is EventKind.DEAL_RAT)
    assert describe(race, rat, RACE_TEXT[Language.EN]) == (
        f"{LANES[0].circle} <@{A}> ratted out {LANES[1].circle} <@{B}>! +3 for the "
        f"rat, {LANES[1].circle} <@{B}> goes back 2"
    )


@pytest.mark.parametrize(
    ("language", "amount", "line"),
    [
        (Language.EN, 1, "moved 1 space"),
        (Language.EN, 2, "moved 2 spaces"),
        (Language.ES, 1, "avanzó 1 casilla"),
        (Language.ES, 2, "avanzó 2 casillas"),
        (Language.FR, 1, "avance de 1 case"),
        (Language.FR, 2, "avance de 2 cases"),
    ],
)
def test_the_news_is_written_in_each_language(
    language: Language, amount: int, line: str
) -> None:
    race = _race(0, 0, 0)
    forward = Event(EventKind.FORWARD, A, amount=amount)
    who = f"{LANES[0].circle} <@{A}>"
    assert describe(race, forward, RACE_TEXT[language]) == f"{who} {line}"


def test_a_race_survives_saving() -> None:
    race = new_race([A, B, C], random.Random(3))
    race.turn = 4
    race.moves = {A: Move.GAMBLE}
    race.bonus_offered, race.bonus_by = True, B
    race.deal = Deal(C, partner=A, choices={C: Choice.RAT})
    assert from_json(to_json(race)) == race
    play_turn(race, Scripted(WIN))
    assert race.events
    assert from_json(to_json(race)) == race


def test_a_race_keeps_its_languages() -> None:
    race = new_race([A, B], random.Random(3))
    race.languages = [Language.ES, Language.FR]
    assert from_json(to_json(race)).languages == [Language.ES, Language.FR]


def test_a_race_saved_before_languages_is_english_only() -> None:
    data = json.loads(to_json(new_race([A, B], random.Random(3))))
    del data["languages"]
    assert from_json(json.dumps(data)).languages == []


def test_unreadable_saves_are_refused() -> None:
    with pytest.raises(ValueError):
        from_json("{}")
