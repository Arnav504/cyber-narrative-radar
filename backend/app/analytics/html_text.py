"""Plain-text cleanup for HTML-laden RSS and feed snippets.

RSS summaries often arrive as markup (``<div>``, ``<li>``, ``&nbsp;``).
TF-IDF would otherwise treat tag names as narrative keywords. This helper
uses only the stdlib so clustering stays dependency-light and deterministic.
"""

from __future__ import annotations

import html
import re

_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_SCRIPT_STYLE_RE = re.compile(
    r"<(script|style)\b[^>]*>.*?</\1>",
    re.IGNORECASE | re.DOTALL,
)
_TAG_RE = re.compile(r"<[^>]+>", re.DOTALL)
_WS_RE = re.compile(r"\s+")


def to_plain_text(value: str | None) -> str:
    """Strip tags, unescape entities, and collapse whitespace.

    ``&nbsp;`` becomes a normal space. Tag names such as ``td``, ``li``, and
    ``div`` are removed so they cannot become cluster keywords. Plain text
    with no markup is returned unchanged aside from whitespace collapsing.
    """
    if not value:
        return ""

    text = str(value)
    # Feeds sometimes double-encode entities (``&amp;nbsp;``). Two passes
    # covers that without looping on already-plain text.
    for _ in range(2):
        unescaped = html.unescape(text)
        if unescaped == text:
            break
        text = unescaped

    text = text.replace("\xa0", " ").replace("\u200b", "")
    text = _COMMENT_RE.sub(" ", text)
    text = _SCRIPT_STYLE_RE.sub(" ", text)
    text = _TAG_RE.sub(" ", text)
    return _WS_RE.sub(" ", text).strip()
