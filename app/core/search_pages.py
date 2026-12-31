"""Turning a search answer into pages the corner screen can show, without inventing structure.

The search tool returns text. The screen wants pages: a title and a body each. The temptation is
to guess structure that is not there - a heading per result, a summary nobody wrote. So this splits
where the text itself splits, keeps the person's query as the title of the first page, and says
plainly when there is nothing to show.
"""
from __future__ import annotations

DEFAULT_MAX_CHARS = 900


class SearchPagesError(RuntimeError):
    """The answer cannot be turned into pages as asked."""


def pages_for(query: str, text: str, *, max_chars: int = DEFAULT_MAX_CHARS) -> list:
    """Pages for one answer: the query, then the text split where it is already split."""
    if not isinstance(max_chars, int) or max_chars < 120:
        raise SearchPagesError("a page holds at least a hundred and twenty characters")
    body = str(text or "").strip()
    if not body:
        return []
    title = str(query or "").strip() or "Results"
    blocks = [block.strip() for block in body.split("\n\n") if block.strip()]
    pages, current = [], ""
    for block in blocks:
        if current and len(current) + len(block) + 2 > max_chars:
            pages.append(current)
            current = block
        else:
            current = f"{current}\n\n{block}".strip() if current else block
    if current:
        pages.append(current)

    out = []
    for index, page in enumerate(pages):
        heading = title if index == 0 else f"{title} — {index + 1}"
        out.append({"title": heading, "text": page, "image": ""})
    return out
