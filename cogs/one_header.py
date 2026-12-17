"""The one-header rule, enforced on every page Wisp builds.

A page's header is its title line (`# `, from `Frame.title`). A page built
from pieces could end up with two; `one_header` keeps the first and makes any
later one a section heading (`## `), so no member ever sees two headers.
"""

import discord


def _demote(lines: list[str], seen: bool) -> bool:
    """Make every title line after the first a section heading, in place.

    `seen` says whether a title came before these lines; returns whether one
    has now.
    """
    for index, line in enumerate(lines):
        if line.startswith("# "):
            if seen:
                lines[index] = "#" + line
            seen = True
    return seen


def one_title(text: str) -> str:
    """`text` with only its first title line (`# `) left a title."""
    lines = text.split("\n")
    _demote(lines, False)
    return "\n".join(lines)


def one_header(view: discord.ui.LayoutView) -> discord.ui.LayoutView:
    """Keep only the first title line across all of `view`'s text; return it."""
    seen = False
    for child in view.walk_children():
        if isinstance(child, discord.ui.TextDisplay):
            lines = child.content.split("\n")
            seen = _demote(lines, seen)
            child.content = "\n".join(lines)
    return view
