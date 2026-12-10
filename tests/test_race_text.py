"""Tests for the Music Fest race's words in each language."""

import dataclasses
import re
import unicodedata
from string import Formatter

import pytest

from wisp.language import Language
from wisp.race_text import (
    JOIN_LABEL,
    RACE_TEXT,
    START_LABEL,
    RaceText,
    every_language,
    in_languages,
    label,
    text_for,
)
from wisp.rules import RACE_BONUS

_MULTILINE: frozenset[str] = frozenset({"deal_rules"})
_BUTTONS: tuple[str, ...] = (
    "join",
    "forward",
    "gamble",
    "wait",
    "bonus_button",
    "bonus_taken",
    "sabotage",
    "snitch_deal",
    "stay_quiet",
    "rat_button",
)
_LABEL_LIMIT = 80


def placeholders(text: str) -> set[str]:
    return {field for _, field, _, _ in Formatter().parse(text) if field is not None}


def texts(race_text: RaceText) -> dict[str, str]:
    return {
        field.name: getattr(race_text, field.name)
        for field in dataclasses.fields(race_text)
    }


# ---
# The words
# ---


@pytest.mark.parametrize("language", [Language.ES, Language.FR])
def test_every_language_takes_the_fields_english_takes(language: Language) -> None:
    english = texts(RACE_TEXT[Language.EN])
    assert {name: placeholders(text) for name, text in english.items()} == {
        name: placeholders(text) for name, text in texts(RACE_TEXT[language]).items()
    }


@pytest.mark.parametrize("language", list(Language))
def test_race_text_follows_the_line_rules(language: Language) -> None:
    for name, text in texts(RACE_TEXT[language]).items():
        assert text.strip() == text and text, name
        assert "—" not in text and "–" not in text, name
        assert " " not in text and " " not in text, name
        assert "‍" not in text and "️" not in text, name
        assert name in _MULTILINE or "\n" not in text, name
        for char in text:
            assert char == "♪" or unicodedata.category(char) != "So", name


def test_french_race_text_spaces_before_its_marks() -> None:
    for name, text in texts(RACE_TEXT[Language.FR]).items():
        assert not re.search(r"[^ ][!?:]", text), name


def test_english_race_text_reads_as_it_always_has() -> None:
    en = RACE_TEXT[Language.EN]
    assert en.racing.format(tags="T") == (
        "♪ T you're racing! Pick your move on the board."
    )
    assert en.turn_header.format(turn=3, turns=20, when="W") == (
        "Turn 3 of 20 ・ everyone picks a move ・ ends W"
    )
    assert en.deal_ping.format(partner="P", who="W", button=en.snitch_deal) == (
        "♪ P, W pulled you into a snitch deal! Press **Snitch deal** on the board "
        "before the turn ends."
    )
    assert (en.spaces(1), en.spaces(2)) == ("1 space", "2 spaces")


@pytest.mark.parametrize(
    ("language", "expected"),
    [(None, Language.EN), (Language.FR, Language.FR), (Language.ES, Language.ES)],
)
def test_a_member_with_no_language_gets_english(
    language: Language | None, expected: Language
) -> None:
    assert text_for(language) is RACE_TEXT[expected]


# ---
# Buttons
# ---


def test_join_reads_in_all_three_languages() -> None:
    assert JOIN_LABEL == "Join ・ Unirse ・ Rejoindre"


def test_start_now_reads_in_all_three_languages() -> None:
    assert START_LABEL == "Start now ・ Empezar ya ・ Commencer"


@pytest.mark.parametrize(
    ("languages", "word", "expected"),
    [
        ([], "forward", "Forward"),
        ([Language.FR], "forward", "Forward ・ Avancer"),
        ([Language.FR, Language.ES], "forward", "Forward ・ Avanzar ・ Avancer"),
        ([Language.ES, Language.FR], "sabotage", "Sabotage ・ Sabotaje"),
        ([Language.FR], "sabotage", "Sabotage"),
        ([Language.ES, Language.ES], "wait", "Wait ・ Esperar"),
    ],
)
def test_a_label_shows_each_word_once(
    languages: list[Language], word: str, expected: str
) -> None:
    assert label(languages, lambda text: getattr(text, word)) == expected


@pytest.mark.parametrize("word", _BUTTONS)
def test_every_label_fits_a_button(word: str) -> None:
    every = [Language.ES, Language.FR]
    text = label(every, lambda each: getattr(each, word).format(bonus=RACE_BONUS))
    assert len(text) <= _LABEL_LIMIT, text


# ---
# Lines in the thread
# ---


def test_an_english_race_writes_english_alone() -> None:
    assert in_languages([], lambda text: text.join) == "Join"
    assert every_language([Language.EN], lambda text: text.join) == ["Join"]


def test_the_other_languages_go_under_english_as_small_lines() -> None:
    line = in_languages(
        [Language.FR, Language.ES], lambda text: text.tie.format(tags="T")
    )
    assert line == (
        "♪ It's a tie between T! Wisp flips his coin.\n"
        "-# ♪ ¡Empate entre T! Wisp lanza su moneda.\n"
        "-# ♪ Égalité entre T ! Wisp lance sa pièce."
    )


def test_every_line_of_a_long_text_is_made_small() -> None:
    line = in_languages([Language.FR], lambda text: text.deal_rules)
    lines = line.split("\n")
    english, french = lines[:4], lines[4:]
    assert english[0].startswith("・Both stay quiet")
    assert not any(part.startswith("-#") for part in english)
    assert len(french) == 4
    assert all(part.startswith("-# ・") for part in french)
