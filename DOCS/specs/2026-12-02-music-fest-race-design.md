# WiSP's Music Fest Race

Designed with Myra on 2026-12-02. Where a rule says "Claude's call", Myra
handed that choice over ("you choose the rest of the game stuff"); every number
is a starting value in `wisp/rules.py`.

## Why

Wisp wants to go to the Music Fest in town tonight, to eat the concert.
Whoever gets him there first wins a song he makes for them. It is a short
group game that pulls his Caretakers together twice a day, and it only runs
when he can actually pay the prize.

## Goals, non-goals, anti-goals

- Goals: a 5-10 minute race (about 13 at the turn limit) for 3-8 players,
  started by Wisp himself, with luck, risk and a little betrayal.
- Non-goals: members starting races; coins, points or bond for racing; a
  leaderboard. Staff get a start command for testing only.
- Anti-goals: spending Suno credits on a race that did not finish; a race that
  dies when the bot restarts or deploys; buttons from an old turn that still
  count; the race burying the House.

## When a race happens

- One race an evening, taking turns (changed 2026-12-03, Myra): a Europe
  evening (18:00-21:00 UTC), then an Americas evening the next day
  (00:00-03:00 UTC, the UTC day after), at a random minute inside the
  window. Every other UTC day from 2026-12-03 runs both windows; the days
  between run none.
- Only when Wisp can make the prize: alive, at **Teen, Adult, Rockstar or Old
  Fogey**, not frozen, Suno signed in with at least `RACE_SONG_CREDITS` left.
  The House and the Caretaker (helper) role must be set. A race that cannot
  run is skipped quietly. Gift songs stay Adult and up; the race prize is its
  own thing.
- Asleep at start time (Claude's call): the start waits for his nap to end if
  that is still inside the window, else the race is skipped.
- Staff: `!wisp race` starts one now with every check but the clock, and it
  is that evening's race: a scheduled race due within 12 hours after it is
  skipped (Claude's call on the 12 hours);
  `!wisp racetest` starts a test race with no checks, one player enough, and
  no song.

## The invite

- In the House main channel: the Caretaker role is pinged, "the race starts"
  with a live Discord countdown, and a **Join** button. The post lists who
  has joined.
- 2 minutes to join. Each joiner gets the next color: 🔴 🟠 🟡 🟢 🔵 🟣 🟤 ⚫
  (lane squares 🟥 🟧 🟨 🟩 🟦 🟪 🟫 ⬛). Up to 8; a 9th is told it is too late,
  the race is full.
- Fewer than 3: the race is called off. Nobody gave Wisp a ride and he misses
  the concert: his stage's cry gif. No song, no credits spent.
- Otherwise every joiner is tagged in the **Races thread**, one lasting
  public thread off the House, made once and reused (`race_thread_id`). The
  race runs there, in one message redrawn every turn.

## The board

Myra's layout: one lane per player, 15 rows, FINISH on top, START at the
bottom with each lane's square, a floor under it. A lane fills with its
circle as the player climbs; 🔥 marks where they are now; ❌ marks a player
the landmine knocked out. This race message is the one place Wisp uses an
embed (Myra's OK, 2026-12-02): the board, last turn's events, the countdown
and a gif.

## A turn

- Turns 1-6 last 1 minute, then 30 seconds. At most 20 turns. A turn also
  ends early once every player who can act has chosen (Claude's call).
- Everyone still in presses one of:
  - **Forward**: +1.
  - **Gamble**: 50/50. Win: land one space ahead of the nearest player in
    front; the leader, with nobody in front, gets +2. Lose: lose next turn.
  - **Wait**: no move now; next turn a 50/50 for +3, which is that turn's
    move.
- No press, no move. A lost turn shows no buttons for that player.
- **Bonus** (+1 on top of your move, first press only; the button then shows
  who got it, locked): on about 1 turn in 3, and always alongside Sabotage.
- **Sabotage**: shows up once anyone is 3 or fewer spaces from the finish,
  and only while the Bonus is still untaken. The first to press it picks a
  player from color buttons; that player's forward moves this turn don't
  happen. Anonymous: the board only says who got sabotaged. Nobody can be
  sabotaged more than twice in a race. Knocked-out players can still
  sabotage.

## Hidden tiles

Each race hides, at random, 1 landmine and 2 rat tiles in the players'
lanes, never in the first 2 rows or the last 3, never sharing a square
(Claude's call). A tile triggers when a player ends a turn on it.

- **Landmine**: knocked out (the landmine gif). They stay to sabotage.
- **Rat tile** (the rat gif): the snitch deal next turn. The lander picks a
  partner (any player still in) from color buttons, then both choose in
  private: both **Stay quiet** +1 each; one **Rat**, the rat +3 and the
  other back 2; both Rat, both lose their next turn. No answer counts as
  Stay quiet; no partner picked, no deal. A rat tile triggers once.

## The end

- The first to reach the finish wins. Several on the same turn, or a tie for
  furthest at the turn limit: a **Wisp coin flip** (Myra's coin art: the
  spinning gif, then heads or tails). Two players get a side each; three or
  more flip two at a time until one is left.
- The winner is posted with Myra's Fest arrival gif. Wisp then makes their
  song through his own Suno account and posts its link (never a file). If
  making it fails, the error is posted in plain text like every other error.
  A retry after a restart reuses the same Suno request, so it is never paid
  twice.

## Languages (approved 2026-12-03)

Members who play Rhyme Duel in Español or Français race in their language
too, next to English. Myra asked for it; the signal is each member's Rhyme
Duel language, which she picked over asking again in the race.

- A race's languages are English plus the Rhyme Duel language of every
  racer who picked Español or Français. They are fixed when joining closes
  and saved with the race, so a restart keeps them.
- The Join button always reads **Join ・ Unirse ・ Rejoindre**: nobody's
  language is known before they join. The rest of the House invite, the
  missed-the-Fest post and the winner shout-out stay English.
- Board buttons are one line (Discord buttons have no second line): English,
  then the race's other languages, such as **Forward ・ Avancer**. A word
  that is the same in two languages shows once.
- In the Races thread every line Wisp writes is English with the race's
  other languages as smaller lines (`-#`) under it: the start ping, the
  board's news and turn lines, the snitch deal ping, the tie flips, the
  winner and the song. The board's footer legend gets a line per language.
  If the board would go over Discord's embed limit, it falls back to
  English alone for that redraw.
- Private answers to a press (Join, moves, Bonus, Sabotage, the deal and
  its Stay quiet and Rat buttons) are in the presser's own language only.
- FINISH, START and the board's title stay as they are. Errors stay
  English. French puts a space before `!`, `?` and `:`, as Rhyme Duel does.
- Claude's calls: the words live in `wisp/race_text.py` as one `RaceText`
  per language, like `wisp/duel_text.py`; members are addressed with tu.

## How it is built (Claude's calls)

- `wisp/race.py`: the rules, the board and the turn resolution, with no
  Discord in it, fully tested.
- `db/races.py` and a `races` table: one row per race with its whole state
  as JSON, so a restart picks a race up mid-turn and every button keeps
  working (persistent custom ids carry the race id and turn).
- `ai/suno.py`: Wisp's Suno MCP client: refreshes his sign-in, reads his
  credits, makes a song and waits for its link.
- `cogs/race.py`: the schedule, the invite, the thread, the turns (its own
  few-second loop), the buttons and the prize.
- Art in `ASSETS/race/` (landmine, rat, sabotage, fest) and
  `ASSETS/coinflip/` (coinflip.gif, heads.png, tails.png).
