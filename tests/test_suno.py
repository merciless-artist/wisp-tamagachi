"""Tests for reading what Wisp's Suno tools send back."""

from typing import Any

import pytest

from ai.chain import ProviderError
from ai.suno import _tool_answer

MADE = (
    '{"clip_ids":["db862cee","73a5c248"],"created_at":"2026-12-03T20:02:56Z",'
    '"id":"db862cee","status":"submitted"}'
)
SONG = {
    "clip_ids": ["db862cee", "73a5c248"],
    "created_at": "2026-12-03T20:02:56Z",
    "id": "db862cee",
    "status": "submitted",
}
NOTE = "This may take a minute. Use audio-wait to know when it is ready."


def _texts(*texts: str, is_error: bool = False) -> dict[str, Any]:
    """A tool answer made of these text parts."""
    content = [{"type": "text", "text": text} for text in texts]
    return {"result": {"content": content, "isError": is_error}}


@pytest.mark.parametrize(
    "answer",
    [
        _texts(MADE),
        _texts(MADE, NOTE),
        _texts(MADE + NOTE),
        _texts(MADE + "\n\n" + NOTE),
        _texts(NOTE, MADE),
        {"result": {"structuredContent": SONG, "content": []}},
    ],
    ids=[
        "the song alone",
        "the song, then a note",
        "a note glued on",
        "a note after a blank line",
        "a note first",
        "structured",
    ],
)
def test_the_song_is_read_with_or_without_a_note(answer: dict[str, Any]) -> None:
    assert _tool_answer(answer, "audio-create") == SONG


@pytest.mark.parametrize(
    "answer",
    [
        None,
        {"error": {"code": -32000, "message": "nope"}},
        _texts("Out of credits", is_error=True),
        _texts(NOTE),
        _texts('["not", "an", "object"]'),
        _texts(),
    ],
    ids=["no answer", "an error", "a tool error", "words only", "a list", "nothing"],
)
def test_an_answer_with_no_song_fails(answer: dict[str, Any] | None) -> None:
    with pytest.raises(ProviderError, match="^audio-create: "):
        _tool_answer(answer, "audio-create")
