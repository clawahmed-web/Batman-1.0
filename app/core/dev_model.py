"""The model the loop asks, wired to the one the app already has.

The loop takes a callable that turns a prompt into an answer. This is that callable, made
from the app's own model client, so nothing new has to be configured and the same model the
assistant uses is the one writing the change.

The rules:

* the client is asked for text and nothing else - no tools, no file access, no side effects;
  the model writes a proposal and the engine decides what to do with it;
* if the model cannot be reached the call fails loudly, and the loop turns that into "not
  sure" rather than a patch;
* the answer is handed back as it came. It is not trimmed into shape or repaired here: a
  proposal that does not parse is refused by the loop, not fixed by a helper.
"""
from __future__ import annotations

SYSTEM = (
    "You are fixing a bug in a Python project. Answer with JSON only, in the shape you are "
    "given. Keep every change small. If you cannot make the change safely, say you are not "
    "confident and explain why."
)


class ModelUnavailable(RuntimeError):
    """The app's model cannot be reached right now."""


def make_ask(call=None, system: str = SYSTEM):
    """Build the callable the loop expects, from the app's model client."""
    if call is None:
        def call(prompt: str, system: str | None = None) -> str:
            from core import llm_client

            return llm_client.call_llm_text(prompt, system=system)

    def ask(prompt: str) -> str:
        if not str(prompt or "").strip():
            raise ModelUnavailable("there is nothing to ask the model")
        try:
            answer = call(prompt, system=system)
        except Exception as exc:
            raise ModelUnavailable(f"the model did not answer: {type(exc).__name__}: {exc}") from exc
        if not str(answer or "").strip():
            raise ModelUnavailable("the model answered with nothing")
        return answer

    return ask
