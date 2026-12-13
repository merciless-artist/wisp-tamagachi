"""The Music Fest race: its rules, its board and how a turn plays out.

Nothing here touches Discord or the database. A race's whole state is one
`Race`, saved as JSON after every change, so a restart picks it up mid-turn.
Players are Discord user ids; a player's lane is their place in `racers`.
"""

import json
import random
from dataclasses import asdict, dataclass, field
from datetime import timedelta
from enum import StrEnum, auto
from typing import Any, Final

from wisp.language import Language
from wisp.race_text import RaceText
from wisp.rules import (
    RACE_BONUS,
    RACE_BONUS_CHANCE,
    RACE_DEAL_QUIET,
    RACE_DEAL_RAT,
    RACE_DEAL_RATTED,
    RACE_FAST_TURN,
    RACE_FORWARD,
    RACE_GAMBLE_ODDS,
    RACE_LEADER_GAMBLE,
    RACE_LENGTH,
    RACE_MAX_PLAYERS,
    RACE_MAX_TURNS,
    RACE_MINE_SURVIVE_ODDS,
    RACE_MINES,
    RACE_RATS,
    RACE_SABOTAGE_LIMIT,
    RACE_SABOTAGE_NEAR,
    RACE_SAFE_END,
    RACE_SAFE_START,
    RACE_SLOW_TURN,
    RACE_SLOW_TURNS,
    RACE_WAIT_ODDS,
    RACE_WAIT_PRIZE,
)

# ---
# Lanes and the board's pieces
# ---


@dataclass(frozen=True)
class Lane:
    """A player's colors: the circle that fills their lane and its START square."""

    circle: str
    square: str


LANES: Final = (
    Lane("🔴", "🟥"),
    Lane("🟠", "🟧"),
    Lane("🟡", "🟨"),
    Lane("🟢", "🟩"),
    Lane("🔵", "🟦"),
    Lane("🟣", "🟪"),
    Lane("🟤", "🟫"),
    Lane("⚫", "⬛"),
)
EMPTY: Final = "⬜"
HEAD: Final = "🔥"
KNOCKED_OUT: Final = "❌"
_WALL: Final = "▐"
_FLOOR: Final = "┻"
_FLOOR_END: Final = "▌"
_FINISH: Final = "🚩 FINISH 🚩"

# ---
# A race's state
# ---


class Move(StrEnum):
    """The move a player picks for a turn."""

    FORWARD = auto()
    GAMBLE = auto()
    WAIT = auto()


class Choice(StrEnum):
    """What a player says in the snitch deal."""

    QUIET = auto()
    RAT = auto()


@dataclass
class Racer:
    """One player: where they are and what is holding them back.

    `lost_turns` are turns they must sit out; `waiting` means they pressed
    Wait and their 50/50 comes next turn; `sabotaged` counts the times they
    were sabotaged this race. A knocked-out racer is `out`.
    """

    user_id: int
    position: int = 0
    out: bool = False
    lost_turns: int = 0
    waiting: bool = False
    sabotaged: int = 0


@dataclass
class Deal:
    """A snitch deal: the player who found the rat, their pick and both answers."""

    lander: int
    partner: int | None = None
    choices: dict[int, Choice] = field(default_factory=dict)


class EventKind(StrEnum):
    """Something that happened to a player in the turn just played."""

    FORWARD = auto()
    IDLE = auto()
    LOST_TURN = auto()
    GAMBLE_WON = auto()
    GAMBLE_LOST = auto()
    WAITING = auto()
    WAIT_WON = auto()
    WAIT_LOST = auto()
    BONUS = auto()
    SABOTAGED = auto()
    DEAL_QUIET = auto()
    DEAL_RAT = auto()
    DEAL_BOTH_RAT = auto()
    MINE = auto()
    MINE_SURVIVED = auto()
    RAT = auto()
    FINISHED = auto()


@dataclass(frozen=True)
class Event:
    """One line of a turn's news: what happened to `user_id`, with `other_id`."""

    kind: EventKind
    user_id: int
    other_id: int | None = None
    amount: int = 0


@dataclass
class Race:
    """A race's whole state.

    `mines` and `rats` are hidden (lane, row) squares; a rat tile that has
    sprung is moved to `used_rats`. `moves`, the Bonus and the Sabotage are
    for the turn being played; `events` tell what the last turn did.
    `languages` are the racers' languages besides English, fixed when the
    race starts.
    """

    racers: list[Racer]
    mines: list[tuple[int, int]]
    rats: list[tuple[int, int]]
    used_rats: list[tuple[int, int]] = field(default_factory=list)
    turn: int = 0
    moves: dict[int, Move] = field(default_factory=dict)
    bonus_offered: bool = False
    bonus_by: int | None = None
    sabotage_offered: bool = False
    saboteur: int | None = None
    sabotaged: int | None = None
    deal: Deal | None = None
    events: list[Event] = field(default_factory=list)
    languages: list[Language] = field(default_factory=list)


def racer_of(race: Race, user_id: int) -> Racer | None:
    """The player `user_id` in this race, or None."""
    return next((racer for racer in race.racers if racer.user_id == user_id), None)


def lane_of(race: Race, user_id: int) -> Lane:
    """The colors of player `user_id`.

    Raises:
        LookupError: They are not in the race.
    """
    for index, racer in enumerate(race.racers):
        if racer.user_id == user_id:
            return LANES[index]
    raise LookupError(f"Member {user_id} is not in this race")


def in_play(race: Race) -> list[Racer]:
    """The players not knocked out, in lane order."""
    return [racer for racer in race.racers if not racer.out]


def can_move(racer: Racer) -> bool:
    """Whether the player picks a move this turn: in, not sitting out, not waiting."""
    return not racer.out and racer.lost_turns == 0 and not racer.waiting


# ---
# Starting a race and a turn
# ---


def new_race(user_ids: list[int], rng: random.Random) -> Race:
    """A race for `user_ids`, in join order, with its tiles hidden.

    The tiles sit in the players' lanes, never in the first RACE_SAFE_START
    rows or the last RACE_SAFE_END, never two on one square.

    Raises:
        ValueError: There are no players, more than RACE_MAX_PLAYERS, or too
            few squares for the tiles.
    """
    if not user_ids or len(user_ids) > RACE_MAX_PLAYERS:
        raise ValueError(f"A race takes 1 to {RACE_MAX_PLAYERS} players")
    squares = [
        (lane, row)
        for lane in range(len(user_ids))
        for row in range(RACE_SAFE_START + 1, RACE_LENGTH - RACE_SAFE_END + 1)
    ]
    hidden = rng.sample(squares, RACE_MINES + RACE_RATS)
    return Race(
        racers=[Racer(user_id) for user_id in user_ids],
        mines=hidden[:RACE_MINES],
        rats=hidden[RACE_MINES:],
    )


def turn_length(turn: int) -> timedelta:
    """How long turn `turn` (counted from 1) lasts."""
    return RACE_SLOW_TURN if turn <= RACE_SLOW_TURNS else RACE_FAST_TURN


def start_turn(race: Race, rng: random.Random) -> None:
    """Open the next turn: clear its choices and roll for the Bonus.

    Sabotage is offered once anyone in play is RACE_SABOTAGE_NEAR spaces from
    the finish or closer, and the Bonus always comes with it; otherwise the
    Bonus shows up at RACE_BONUS_CHANCE.
    """
    race.turn += 1
    race.moves = {}
    race.bonus_by = None
    race.saboteur = None
    race.sabotaged = None
    race.sabotage_offered = any(
        RACE_LENGTH - racer.position <= RACE_SABOTAGE_NEAR for racer in in_play(race)
    )
    race.bonus_offered = race.sabotage_offered or rng.random() < RACE_BONUS_CHANCE


# ---
# Pressing buttons
# ---


class Refusal(StrEnum):
    """Why a press did nothing."""

    NOT_RACING = auto()
    OUT = auto()
    LOST_TURN = auto()
    WAITING = auto()
    ALREADY = auto()
    NOT_OFFERED = auto()
    TAKEN = auto()
    NOT_YOURS = auto()
    BAD_PICK = auto()


def choose(race: Race, user_id: int, move: Move) -> Refusal | None:
    """Record the player's move for this turn; a Refusal says why not."""
    racer = racer_of(race, user_id)
    if racer is None:
        return Refusal.NOT_RACING
    if racer.out:
        return Refusal.OUT
    if racer.lost_turns:
        return Refusal.LOST_TURN
    if racer.waiting:
        return Refusal.WAITING
    if user_id in race.moves:
        return Refusal.ALREADY
    race.moves[user_id] = move
    return None


def take_bonus(race: Race, user_id: int) -> Refusal | None:
    """Give the player this turn's Bonus if it is still up; a Refusal says why not."""
    racer = racer_of(race, user_id)
    if racer is None:
        return Refusal.NOT_RACING
    if racer.out:
        return Refusal.OUT
    if not race.bonus_offered:
        return Refusal.NOT_OFFERED
    if race.bonus_by is not None:
        return Refusal.TAKEN
    race.bonus_by = user_id
    return None


def sabotage_open(race: Race) -> bool:
    """Whether Sabotage can still be claimed: offered, unclaimed, Bonus untaken."""
    return race.sabotage_offered and race.saboteur is None and race.bonus_by is None


def claim_sabotage(race: Race, user_id: int) -> Refusal | None:
    """Make the player this turn's saboteur; knocked-out players may too."""
    if racer_of(race, user_id) is None:
        return Refusal.NOT_RACING
    if not race.sabotage_offered:
        return Refusal.NOT_OFFERED
    if race.saboteur is not None or race.bonus_by is not None:
        return Refusal.TAKEN
    race.saboteur = user_id
    return None


def sabotage_targets(race: Race, user_id: int) -> list[Racer]:
    """Who the saboteur `user_id` may pick: in play, not them, under the limit."""
    return [
        racer
        for racer in in_play(race)
        if racer.user_id != user_id and racer.sabotaged < RACE_SABOTAGE_LIMIT
    ]


def aim_sabotage(race: Race, user_id: int, target_id: int) -> Refusal | None:
    """The saboteur picks whose moves this turn will not happen."""
    if race.saboteur != user_id:
        return Refusal.NOT_YOURS
    if race.sabotaged is not None:
        return Refusal.ALREADY
    if target_id not in {racer.user_id for racer in sabotage_targets(race, user_id)}:
        return Refusal.BAD_PICK
    race.sabotaged = target_id
    return None


def deal_partners(race: Race) -> list[Racer]:
    """Who the rat tile's finder may pull into the deal: anyone else in play."""
    if race.deal is None:
        return []
    return [racer for racer in in_play(race) if racer.user_id != race.deal.lander]


def pick_partner(race: Race, user_id: int, partner_id: int) -> Refusal | None:
    """The rat tile's finder picks who makes the deal with them."""
    deal = race.deal
    if deal is None:
        return Refusal.NOT_OFFERED
    if deal.lander != user_id:
        return Refusal.NOT_YOURS
    if deal.partner is not None:
        return Refusal.ALREADY
    if partner_id not in {racer.user_id for racer in deal_partners(race)}:
        return Refusal.BAD_PICK
    deal.partner = partner_id
    return None


def answer_deal(race: Race, user_id: int, choice: Choice) -> Refusal | None:
    """Record a deal-maker's Stay quiet or Rat; each answers once."""
    deal = race.deal
    if deal is None or deal.partner is None:
        return Refusal.NOT_OFFERED
    if user_id not in (deal.lander, deal.partner):
        return Refusal.NOT_YOURS
    if user_id in deal.choices:
        return Refusal.ALREADY
    deal.choices[user_id] = choice
    return None


def everyone_chose(race: Race) -> bool:
    """Whether the turn can end early: every move in, the deal and Sabotage done."""
    moved = all(racer.user_id in race.moves for racer in race.racers if can_move(racer))
    deal_done = race.deal is None or (
        race.deal.partner is not None and len(race.deal.choices) == 2
    )
    sabotage_done = race.saboteur is None or race.sabotaged is not None
    return moved and deal_done and sabotage_done


# ---
# Playing a turn
# ---


def _gamble_target(race: Race, racer: Racer) -> int:
    """Where a won Gamble lands: one past the nearest player ahead, or +2 if none."""
    ahead = [
        other.position
        for other in in_play(race)
        if other is not racer and other.position > racer.position
    ]
    return min(ahead) + 1 if ahead else racer.position + RACE_LEADER_GAMBLE


def _own_move(race: Race, racer: Racer, rng: random.Random, events: list[Event]) -> int:
    """How far the player's own move takes them this turn, noting what happened."""
    user_id = racer.user_id
    if racer.lost_turns:
        racer.lost_turns -= 1
        events.append(Event(EventKind.LOST_TURN, user_id))
        return 0
    if racer.waiting:
        racer.waiting = False
        if rng.random() < RACE_WAIT_ODDS:
            events.append(Event(EventKind.WAIT_WON, user_id, amount=RACE_WAIT_PRIZE))
            return RACE_WAIT_PRIZE
        events.append(Event(EventKind.WAIT_LOST, user_id))
        return 0
    move = race.moves.get(user_id)
    if move is Move.FORWARD:
        events.append(Event(EventKind.FORWARD, user_id, amount=RACE_FORWARD))
        return RACE_FORWARD
    if move is Move.WAIT:
        racer.waiting = True
        events.append(Event(EventKind.WAITING, user_id))
        return 0
    if move is Move.GAMBLE:
        if rng.random() < RACE_GAMBLE_ODDS:
            jump = _gamble_target(race, racer) - racer.position
            events.append(Event(EventKind.GAMBLE_WON, user_id, amount=jump))
            return jump
        racer.lost_turns += 1
        events.append(Event(EventKind.GAMBLE_LOST, user_id))
        return 0
    events.append(Event(EventKind.IDLE, user_id))
    return 0


def _settle_deal(race: Race, moves: dict[int, int], events: list[Event]) -> None:
    """Play out the snitch deal, if a partner was picked, and close it.

    An unanswered deal-maker stays quiet. A deal-maker knocked out since gets
    nothing from it.
    """
    deal = race.deal
    race.deal = None
    if deal is None or deal.partner is None:
        return
    lander, partner = deal.lander, deal.partner
    said = {who: deal.choices.get(who, Choice.QUIET) for who in (lander, partner)}
    rats = [who for who in (lander, partner) if said[who] is Choice.RAT]
    if not rats:
        moves[lander] = moves.get(lander, 0) + RACE_DEAL_QUIET
        moves[partner] = moves.get(partner, 0) + RACE_DEAL_QUIET
        events.append(
            Event(EventKind.DEAL_QUIET, lander, partner, amount=RACE_DEAL_QUIET)
        )
    elif len(rats) == 1:
        rat = rats[0]
        ratted = partner if rat == lander else lander
        moves[rat] = moves.get(rat, 0) + RACE_DEAL_RAT
        moves[ratted] = moves.get(ratted, 0) - RACE_DEAL_RATTED
        events.append(Event(EventKind.DEAL_RAT, rat, ratted, amount=RACE_DEAL_RAT))
    else:
        for who in (lander, partner):
            found = racer_of(race, who)
            if found is not None and not found.out:
                found.lost_turns += 1
        events.append(Event(EventKind.DEAL_BOTH_RAT, lander, partner))


def _land(race: Race, racer: Racer, rng: random.Random, events: list[Event]) -> None:
    """Spring the tile the player stopped on: the landmine, or a fresh rat tile.

    On the landmine Wisp flips his coin: heads (RACE_MINE_SURVIVE_ODDS) the
    player stays in, tails they are out. The mine stays on the board either
    way. Only one snitch deal runs at a time; a rat tile found while one is
    set up stays hidden for later.
    """
    lane = race.racers.index(racer)
    square = (lane, racer.position)
    if square in race.mines:
        if rng.random() < RACE_MINE_SURVIVE_ODDS:
            events.append(Event(EventKind.MINE_SURVIVED, racer.user_id))
        else:
            racer.out = True
            events.append(Event(EventKind.MINE, racer.user_id))
    elif square in race.rats and race.deal is None:
        race.rats.remove(square)
        race.used_rats.append(square)
        race.deal = Deal(racer.user_id)
        events.append(Event(EventKind.RAT, racer.user_id))


def play_turn(race: Race, rng: random.Random) -> None:
    """Play out the turn: moves, the Bonus, the deal, Sabotage, then the tiles.

    Sabotage cancels its target's forward steps this turn; a step back from
    the deal still happens. Nobody goes below START or past the finish. The
    turn's news goes in `race.events`, player by player in lane order.
    """
    events: list[Event] = []
    moves = {
        racer.user_id: _own_move(race, racer, rng, events) for racer in in_play(race)
    }
    bonus = racer_of(race, race.bonus_by) if race.bonus_by is not None else None
    if bonus is not None and not bonus.out:
        moves[bonus.user_id] += RACE_BONUS
        events.append(Event(EventKind.BONUS, bonus.user_id, amount=RACE_BONUS))
    _settle_deal(race, moves, events)
    target = racer_of(race, race.sabotaged) if race.sabotaged is not None else None
    if target is not None and not target.out:
        target.sabotaged += 1
        moves[target.user_id] = min(moves.get(target.user_id, 0), 0)
        events.append(Event(EventKind.SABOTAGED, target.user_id))
    for racer in in_play(race):
        step = moves.get(racer.user_id, 0)
        if not step:
            continue
        racer.position = max(0, min(RACE_LENGTH, racer.position + step))
        if racer.position == RACE_LENGTH:
            events.append(Event(EventKind.FINISHED, racer.user_id))
        else:
            _land(race, racer, rng, events)
    order = {racer.user_id: lane for lane, racer in enumerate(race.racers)}
    race.events = sorted(events, key=lambda event: order[event.user_id])


# ---
# Who wins
# ---


def contenders(race: Race) -> list[int]:
    """Who could win now, in lane order; empty while the race goes on.

    Everyone who reached the finish; at RACE_MAX_TURNS without one, everyone
    tied for furthest. Knocked-out players never win.
    """
    playing = in_play(race)
    finished = [racer.user_id for racer in playing if racer.position >= RACE_LENGTH]
    if finished or race.turn < RACE_MAX_TURNS or not playing:
        return finished
    furthest = max(racer.position for racer in playing)
    return [racer.user_id for racer in playing if racer.position == furthest]


@dataclass(frozen=True)
class Flip:
    """One Wisp coin flip in a tiebreak: who had heads, who tails, who won."""

    heads: int
    tails: int
    winner: int


def flip_off(tied: list[int], rng: random.Random) -> tuple[int, list[Flip]]:
    """The winner among `tied` and the flips that found them.

    Two at a time: the first in line takes heads, and the flip's winner goes
    to the back of the line, until one is left.

    Raises:
        ValueError: Nobody is tied.
    """
    if not tied:
        raise ValueError("A tiebreak needs players")
    line = list(tied)
    flips: list[Flip] = []
    while len(line) > 1:
        heads, tails = line.pop(0), line.pop(0)
        winner = heads if rng.random() < 0.5 else tails
        flips.append(Flip(heads, tails, winner))
        line.append(winner)
    return line[0], flips


# ---
# Showing it
# ---


def _cell(racer: Racer, row: int, lane: Lane) -> str:
    """What one lane shows on one row."""
    if row == racer.position:
        return KNOCKED_OUT if racer.out else HEAD
    return lane.circle if row < racer.position else EMPTY


def board(race: Race) -> str:
    """Myra's board: FINISH on top, a row per space, START and the floor."""
    lanes = LANES[: len(race.racers)]
    between = f"{_WALL} "
    rows = [_FINISH]
    for row in range(RACE_LENGTH, 0, -1):
        cells = [_cell(racer, row, lane) for racer, lane in zip(race.racers, lanes)]
        rows.append(f"{_WALL}{between.join(cells)}{_WALL} {row}")
    squares = between.join(lane.square for lane in lanes)
    rows.append(f"{_WALL}{squares}{_WALL} START")
    rows.append(f"{_WALL}{_FLOOR * (len(lanes) * 3)}{_FLOOR_END}")
    return "\n".join(rows)


def tag(race: Race, user_id: int) -> str:
    """A player as the board names them: their circle and their mention."""
    return f"{lane_of(race, user_id).circle} <@{user_id}>"


def describe(race: Race, event: Event, text: RaceText) -> str:
    """One line of a turn's news, in `text`'s language."""
    templates = {
        EventKind.FORWARD: text.moved,
        EventKind.IDLE: text.idle,
        EventKind.LOST_TURN: text.lost_turn,
        EventKind.GAMBLE_WON: text.gamble_won,
        EventKind.GAMBLE_LOST: text.gamble_lost,
        EventKind.WAITING: text.waiting,
        EventKind.WAIT_WON: text.wait_won,
        EventKind.WAIT_LOST: text.wait_lost,
        EventKind.BONUS: text.bonus,
        EventKind.SABOTAGED: text.sabotaged,
        EventKind.DEAL_QUIET: text.deal_quiet,
        EventKind.DEAL_RAT: text.deal_rat,
        EventKind.DEAL_BOTH_RAT: text.deal_both_rat,
        EventKind.MINE: text.mine,
        EventKind.MINE_SURVIVED: text.mine_survived,
        EventKind.RAT: text.rat,
        EventKind.FINISHED: text.finished,
    }
    return templates[event.kind].format(
        who=tag(race, event.user_id),
        other="" if event.other_id is None else tag(race, event.other_id),
        steps=text.spaces(event.amount),
        amount=event.amount,
        back=RACE_DEAL_RATTED,
    )


# ---
# Saving it
# ---


def to_json(race: Race) -> str:
    """The race as JSON, for the races table."""
    data = asdict(race)
    data["moves"] = {str(user_id): move for user_id, move in race.moves.items()}
    if race.deal is not None:
        data["deal"]["choices"] = {
            str(user_id): choice for user_id, choice in race.deal.choices.items()
        }
    return json.dumps(data)


def _square(item: list[int]) -> tuple[int, int]:
    return (int(item[0]), int(item[1]))


def from_json(text: str) -> Race:
    """The race saved by `to_json`; one saved before races had languages is
    English only.

    Raises:
        ValueError: The text is not a saved race.
    """
    try:
        data: dict[str, Any] = json.loads(text)
        deal_data = data["deal"]
        deal = (
            None
            if deal_data is None
            else Deal(
                lander=int(deal_data["lander"]),
                partner=deal_data["partner"],
                choices={
                    int(user_id): Choice(choice)
                    for user_id, choice in deal_data["choices"].items()
                },
            )
        )
        return Race(
            racers=[Racer(**racer) for racer in data["racers"]],
            mines=[_square(item) for item in data["mines"]],
            rats=[_square(item) for item in data["rats"]],
            used_rats=[_square(item) for item in data["used_rats"]],
            turn=int(data["turn"]),
            moves={int(user_id): Move(move) for user_id, move in data["moves"].items()},
            bonus_offered=bool(data["bonus_offered"]),
            bonus_by=data["bonus_by"],
            sabotage_offered=bool(data["sabotage_offered"]),
            saboteur=data["saboteur"],
            sabotaged=data["sabotaged"],
            deal=deal,
            events=[
                Event(
                    kind=EventKind(event["kind"]),
                    user_id=int(event["user_id"]),
                    other_id=event["other_id"],
                    amount=int(event["amount"]),
                )
                for event in data["events"]
            ],
            languages=[Language(code) for code in data.get("languages", [])],
        )
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise ValueError(f"Not a saved race: {error}") from error
