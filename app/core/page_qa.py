"""A question asked about one result page, with the page's own text as the only context.

The corner panel shows result pages. Making them interactive starts with being able to ask about
the page in front of you, and the failure to avoid is the assistant answering from its own memory
and sounding like it read the page. So the question is built here, with the page's text attached and
an instruction to say plainly when the page does not answer.

Nothing here calls a model: it takes the asker as a function, so a test hands in its own and no
network is touched. An empty question is refused rather than sent.
"""
from __future__ import annotations

MAX_PAGE_CHARS = 6000

PREAMBLE = (
    "Answer the question using only the page below. If the page does not answer it, say that the "
    "page does not say, and do not fill the gap from anything else."
)


class PageQuestionError(RuntimeError):
    """The question cannot be asked as it stands."""


def build_prompt(question: str, page) -> str:
    """The whole prompt: the rule, the page, and the question."""
    text = str(question or "").strip()
    if not text:
        raise PageQuestionError("a question is needed")
    title = str(getattr(page, "title", "") or (page or {}).get("title", "") if page else "")
    body = str(getattr(page, "text", "") or (page or {}).get("text", "") if page else "")
    return (f"{PREAMBLE}\n\nPAGE: {title}\n{body[:MAX_PAGE_CHARS]}\n\nQUESTION: {text}")


def ask(asker, question: str, page) -> dict:
    """Ask one question about one page. The asker is ``(prompt) -> str``."""
    if not callable(asker):
        raise PageQuestionError("there is no model wired for this panel")
    prompt = build_prompt(question, page)
    try:
        answer = asker(prompt)
    except Exception as exc:                            # noqa: BLE001 — a failed ask is an answer
        return {"ok": False, "answer": "", "error": str(exc)[:300], "pending": False}
    if answer is None:
        # The asker took the question and will answer separately (a worker thread). Saying "the
        # model said nothing" here would be wrong: nothing has come back yet.
        return {"ok": True, "answer": "", "error": "", "pending": True}
    answer = str(answer or "").strip()
    if not answer:
        return {"ok": False, "answer": "", "error": "the model said nothing", "pending": False}
    return {"ok": True, "answer": answer, "error": "", "pending": False}
