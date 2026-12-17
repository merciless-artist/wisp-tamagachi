"""Tests for the framed menus: the title line is every menu's only header."""

import re
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

from cogs.headers import framed_layout, layout_text, send_framed
from cogs.one_header import one_header, one_title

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


# ---
# Any page, however it is built, shows one title
# ---


def _cog_sources() -> list[Path]:
    return sorted(COGS.glob("*.py"))


@pytest.mark.parametrize("source", _cog_sources(), ids=lambda path: path.stem)
def test_every_layout_goes_through_the_one_header_rule(source: Path) -> None:
    code = source.read_text(encoding="utf-8")

    builds_a_layout = "LayoutView(" in code or "(discord.ui.LayoutView)" in code
    if source.stem in ("headers", "one_header") or not builds_a_layout:
        return
    assert "one_header(" in code, (
        f"{source.name} builds a layout without one_header(), so a page "
        "built there could show two titles"
    )


@pytest.mark.parametrize("source", _cog_sources(), ids=lambda path: path.stem)
def test_no_embed_header_is_added_to_a_page(source: Path) -> None:
    code = source.read_text(encoding="utf-8")

    assert "set_author(" not in code, f"{source.name} gives an embed an author line"
    assert not re.search(
        r"discord\.Embed\([^)]*\btitle=", code
    ), f"{source.name} gives an embed a title, a second header over its text"


@pytest.mark.parametrize("source", _cog_sources(), ids=lambda path: path.stem)
def test_banners_are_only_on_the_studio_posts_first_messages(source: Path) -> None:
    code = source.read_text(encoding="utf-8")

    if source.stem in ("assets", "studio", "pictures"):
        return
    assert (
        "BANNERS" not in code and "wisp-studio-rooms" not in code
    ), f"{source.name} uses a Studio banner, a picture title, on a page"


def test_one_title_makes_every_later_title_a_heading() -> None:
    text = "# first\n## a section\n# second\nplain\n# third"

    assert one_title(text) == "# first\n## a section\n## second\nplain\n## third"


async def test_one_header_keeps_one_title_across_a_layouts_texts() -> None:
    layout = discord.ui.LayoutView()
    layout.add_item(discord.ui.TextDisplay("a note"))
    layout.add_item(discord.ui.TextDisplay("# the page\nline"))
    layout.add_item(discord.ui.TextDisplay("# a piece's own title"))

    texts = [
        child.content
        for child in one_header(layout).walk_children()
        if isinstance(child, discord.ui.TextDisplay)
    ]

    assert texts == ["a note", "# the page\nline", "## a piece's own title"]


async def test_a_framed_page_with_two_title_lines_shows_one() -> None:
    layout = framed_layout("# one\nline\n# two")

    (text,) = layout.children
    assert isinstance(text, discord.ui.TextDisplay)
    assert text.content == "# one\nline\n## two"
