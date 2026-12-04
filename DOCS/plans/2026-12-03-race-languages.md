# Race Languages Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Music Fest race speaks Español and Français next to English for racers whose Rhyme Duel language is one of those.

**Architecture:** Every race word moves into `wisp/race_text.py` (`RaceText` per `Language`, like `wisp/duel_text.py`). The race's extra languages are saved in the `Race` JSON when joining closes. Thread text is built by one helper that writes English and adds `-#` lines; private answers use the presser's `RaceText`.

**Tech Stack:** Python 3.12, discord.py 2.x, pytest on `wisptest_` tables.

**Spec:** `DOCS/specs/2026-12-02-music-fest-race-design.md`, section "Languages".

## Global Constraints

- No Unicode emoji in canned lines (the board's lane circles and FINISH flags are game pieces, unchanged).
- No `—`, `–`, non-breaking or narrow spaces; French has a plain space before `!`, `?`, `:`.
- Button labels are one line, 80 characters at most.
- Thread messages stay under 2,000 characters; the board embed's description under 4,096.
- Discord IDs only; House posts stay English.

## Review Focus

1. A race saved before this change (no `languages` key) must load as English only.
2. Eight racers, both extra languages, a busy turn: the embed must still fit (falls back to English).
3. A presser who never played Rhyme Duel (`rhyme_language` None) gets English.
4. A label word that is the same in two languages (`Sabotage`, `Bonus +3`) shows once.
5. Every `RaceText` takes exactly the placeholders English takes, so a format call never raises `KeyError`.

---

### Task 1: `wisp/race_text.py`

**Files:** Create `wisp/race_text.py`; Test `tests/test_race_text.py`.

**Interfaces (Produces):**
- `RaceText` frozen dataclass, every word field a `str` format template; `spaces(amount: int) -> str`.
- `RACE_TEXT: Final[dict[Language, RaceText]]`.
- `label(languages: Sequence[Language], word: Callable[[RaceText], str]) -> str`: English then each language, ` ・ ` between, duplicates dropped.
- `in_languages(languages: Sequence[Language], line: Callable[[RaceText], str]) -> str`: the English line, then every line of each other language prefixed `-# `.
- `JOIN_LABEL: Final[str]` = `"Join ・ Unirse ・ Rejoindre"`.

- [ ] Tests: every language has English's placeholders per field; line rules (as `test_duel_text_follows_the_line_rules`, newline allowed only in `deal_rules` and `legend`); French spacing; `label([Language.FR], ...)` gives `"Forward ・ Avancer"`, `label([ES, FR], sabotage)` gives `"Sabotage ・ Sabotaje"`; every label of both languages at most 80; `in_languages([], ...)` is the English line alone; a two-line French text gets `-# ` on each line; English text equals today's strings.
- [ ] Implement; run `pytest tests/test_race_text.py`.

### Task 2: `Race.languages` and `describe` in each language

**Files:** Modify `wisp/race.py`; Test `tests/test_race.py`.

**Interfaces:** `Race.languages: list[Language]` (default empty); `describe(race: Race, event: Event, text: RaceText) -> str`; `from_json` reads `data.get("languages", [])`.

- [ ] Tests: round trip keeps `[Language.FR]`; JSON with the key removed loads with `[]`; `describe` in French for FORWARD with 1 and 2 spaces and DEAL_RAT.
- [ ] Implement; run `pytest tests/test_race.py`.

### Task 3: the cog speaks the race's languages

**Files:** Modify `cogs/race.py`; Test `tests/test_race_cog.py`.

**Interfaces:** `race_languages(bot, guild_id, user_ids) -> list[Language]` (extra languages, enum order); `board_embed(...)` and `_turn_lines(...)` read `race.languages`; `apply_press(..., text: RaceText)`; `_turn_view` labels via `label`; private deal buttons in the presser's language; `_presser_text(bot, guild_id, user_id) -> RaceText`.

- [ ] Tests: `race_languages` on real players (one FR, one unset, one ES, one FR) gives `[ES, FR]`; `_turn_view` labels for `[FR]`; `apply_press` with French text answers French; `board_embed` for 8 racers, both languages and every event kind fits 4,096 (falls back to English when the full one does not).
- [ ] Implement; run the race tests.

### Task 4: ship

- [ ] black, isort, flake8, mypy --strict; full pytest in the background.
- [ ] CHANGELOG entry; FAQ line if the FAQ mentions race buttons.
- [ ] Commit by explicit paths, push to main, small changelog note pinging Myra.
