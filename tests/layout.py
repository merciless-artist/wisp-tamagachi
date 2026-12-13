"""Reading Wisp's layouts the way a member sees them, for the tests."""

from typing import Any

import discord

from wisp.text import (
    FOOTER_BAR,
    FOOTER_MIC,
    SECTION_ICONS,
    TITLE_BAR,
    UNICODE_FRAME,
    Frame,
)

# Every app emoji WiSP's Favorites style is made of, each once.
STYLE_EMOJIS = tuple(
    dict.fromkeys((*TITLE_BAR, *FOOTER_BAR, FOOTER_MIC, *SECTION_ICONS))
)
# The v3 frame's emojis, which no menu draws any more.
_OLD_FRAME = ("header_edge", "rest_bar", "header2", "header3", ":clef:")


def assert_is_a_menu(text: str, frame: Frame, title: str | None = None) -> None:
    """WiSP's Favorites style holds.

    The text has exactly one title line, its first, which is that of `title`
    when given. It closes with the footer line, has no empty line and none of
    the v3 frame's edge and bar emojis.
    """
    lines = text.split("\n")
    assert [line for line in lines if line.startswith("# ")] == lines[:1], text
    if title is not None:
        assert lines[0] == frame.title(title)
    assert lines[-1] == frame.footer
    for line in lines:
        assert line, text
        assert not any(old in line for old in _OLD_FRAME), line


def section(lines: list[str], heading: str, frame: Frame = UNICODE_FRAME) -> list[str]:
    """The lines under the `heading` line, up to the next heading or the footer."""
    start = lines.index(heading) + 1
    end = next(
        (
            index
            for index in range(start, len(lines))
            if lines[index].startswith("## ") or lines[index] == frame.footer
        ),
        len(lines),
    )
    return lines[start:end]


def layout_text(view: discord.ui.LayoutView) -> str:
    """The layout's text displays joined in order, one line apart."""
    return "\n".join(
        child.content
        for child in view.walk_children()
        if isinstance(child, discord.ui.TextDisplay)
    )


def layout_selects(view: discord.ui.LayoutView) -> list[discord.ui.Select[Any]]:
    """The layout's selects in order."""
    return [
        child for child in view.walk_children() if isinstance(child, discord.ui.Select)
    ]


def layout_buttons(view: discord.ui.LayoutView) -> list[discord.ui.Button[Any]]:
    """The layout's plain buttons in order."""
    return [
        child for child in view.walk_children() if isinstance(child, discord.ui.Button)
    ]


def vault_opened(send: Any) -> discord.ui.LayoutView:
    """The Vault page that `send`, a mocked follow-up send, sent: one message."""
    (call,) = send.await_args_list
    view = call.kwargs["view"]
    assert isinstance(view, discord.ui.LayoutView)
    return view


async def turn_page(
    view: discord.ui.LayoutView, label: str, interaction: Any
) -> discord.ui.LayoutView:
    """Press the Vault's `label` button as `interaction`; the page it turns to."""
    (button,) = [button for button in layout_buttons(view) if button.label == label]
    await button.callback(interaction)
    call = interaction.edit_original_response.await_args
    assert call.kwargs["allowed_mentions"].to_dict() == {"parse": []}
    page = call.kwargs["view"]
    assert isinstance(page, discord.ui.LayoutView)
    return page


def layout_order(view: discord.ui.LayoutView) -> list[str]:
    """Each top-level piece: "text", the placeholder of the select in a row, or
    the labels of a row's buttons, split by " | "."""
    order = []
    for child in view.children:
        if isinstance(child, discord.ui.TextDisplay):
            order.append("text")
        elif isinstance(child, discord.ui.ActionRow):
            if isinstance(child.children[0], discord.ui.Select):
                order.append(child.children[0].placeholder or "")
                continue
            labels = [getattr(button, "label", None) for button in child.children]
            order.append(" | ".join(str(label) for label in labels))
    return order
