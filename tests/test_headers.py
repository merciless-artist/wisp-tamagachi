"""Tests for the framed menus: the title line is every menu's only header."""

from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

from cogs.headers import layout_text, send_framed

COGS = Path(__file__).parents[1] / "cogs"


def posted(components: list[Any]) -> MagicMock:
    message = MagicMock(spec=discord.Message)
    message.components = components
    return message


def text_display(content: str) -> discord.TextDisplay:
    return discord.TextDisplay({"type": 10, "content": content})


def test_layout_text_reads_a_posted_layouts_text_displays_in_order() -> None:
    message = posted([MagicMock(), text_display("one"), text_display("two")])

    assert layout_text(message) == "one\ntwo"


def test_a_message_from_before_v3_reads_as_no_text() -> None:
    assert layout_text(posted([])) == ""


# ---
# One header per menu
# ---


@pytest.mark.parametrize(
    "source", sorted(COGS.glob("*.py")), ids=lambda path: path.stem
)
def test_no_menu_puts_a_header_picture_over_its_title_line(source: Path) -> None:
    code = source.read_text(encoding="utf-8")

    for picture in ("MediaGallery", "_title.png"):
        assert picture not in code, (
            f"{source.name} uses {picture}. A menu's title line is its only header: "
            "see 'One header per menu' in the house style v4 spec, DOCS/specs"
        )


async def test_send_framed_sends_only_the_text() -> None:
    send = AsyncMock()

    await send_framed(send, "the text", allowed_mentions=None)

    call = send.await_args
    assert call is not None and call.args == ()
    assert set(call.kwargs) == {"view", "allowed_mentions"}
    view = call.kwargs["view"]
    assert isinstance(view, discord.ui.LayoutView)
    (text,) = view.children
    assert isinstance(text, discord.ui.TextDisplay) and text.content == "the text"
    assert view.timeout is None


async def test_send_framed_puts_each_row_of_buttons_under_the_text() -> None:
    send = AsyncMock()
    first: list[discord.ui.Button[Any]] = [
        discord.ui.Button(label="a"),
        discord.ui.Button(label="b"),
    ]
    second: list[discord.ui.Button[Any]] = [discord.ui.Button(label="c")]

    sent = await send_framed(send, "the text", [first, second])

    assert sent is send.return_value
    call = send.await_args
    assert call is not None
    text, *rows = call.kwargs["view"].children
    assert isinstance(text, discord.ui.TextDisplay)
    assert all(isinstance(row, discord.ui.ActionRow) for row in rows)
    assert [[button.label for button in row.children] for row in rows] == [
        ["a", "b"],
        ["c"],
    ]
