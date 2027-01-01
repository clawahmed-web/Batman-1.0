"""The backend the private mode's turns run on: a model on this machine, and nothing else.

The studio screen asked for a reply from a backend nobody ever handed it, so the send button did
nothing at all - no answer, no error, no line in the log. This is the backend it gets.

Two rules decide what happens here, and both already have their own tests:

* ``core.model_router`` chooses which model answers, and a private task may only be answered by a
  model that runs on this machine. When none does, the answer is a refusal with the reason, never
  a quiet trip to the network;
* ``core.adult_mode_provider`` refuses a cloud backend without recorded consent, so even a caller
  that gets past the router cannot leave the machine by accident.

Nothing here invents an answer: a model that returns nothing, or a client that fails, comes back
as an error on the result, so the story keeps only turns that actually happened.
"""
from __future__ import annotations

from core import adult_mode_provider as provider
from core import model_router as router

#: What a local model is assumed to hold. It is only ever used when a task states a token need,
#: and the private turns do not, so this never decides an answer - it keeps the router honest
#: about a number nobody measured.
ASSUMED_CONTEXT = 8192

#: Roughly four characters to a token. An estimate, said as one, and only used for the same
#: context check as above.
CHARS_PER_TOKEN = 4


class LocalModelBackend:
    """A backend that talks to the model configured on this machine."""

    descriptor = provider.ProviderDescriptor(
        name="this machine", local=True, requires_download=False,
        license="whatever is installed on this machine")

    def __init__(self, client=None, model_name: str = "", provider_name: str = ""):
        #: A callable ``(prompt, model=...) -> str``. The real one is ``core.llm_client``; tests
        #: hand in their own so nothing here needs a model to be running.
        self._client = client
        self._model_name = model_name
        self._provider_name = provider_name
        self.cancelled = False

    # -- what it is ---------------------------------------------------------

    def models(self) -> list:
        """The model on this machine, described the way the router decides on."""
        name, provider_name = self._settings()
        return [router.Model(name=name, provider=provider_name, where=router.LOCAL,
                             cost_per_1k=0.0, context=ASSUMED_CONTEXT,
                             abilities=frozenset({"tools", "chat"}))]

    def _settings(self) -> tuple:
        if self._model_name:
            return self._model_name, (self._provider_name or "local")
        from core import llm_client
        _url, model = llm_client.get_llm_settings()
        return model, llm_client.get_llm_provider()

    def _ask(self, prompt: str, model: str) -> str:
        if self._client is not None:
            return self._client(prompt, model=model)
        from core import llm_client
        return llm_client.call_llm_text(prompt, model=model)

    # -- what it does -------------------------------------------------------

    def cancel(self) -> None:
        self.cancelled = True

    def complete(self, request) -> provider.ProviderResult:
        if not isinstance(request, provider.ProviderRequest):
            raise provider.ProviderError("The engine only accepts a ProviderRequest")
        if self.cancelled:
            return provider.ProviderResult(finish_reason="cancelled", error="cancelled")
        need = router.Need(kind=router.PRIVATE,
                           tokens=len(request.text) // CHARS_PER_TOKEN)
        models = self.models()
        if not models:
            return provider.ProviderResult(
                finish_reason="refused",
                error="there is no model on this machine to answer with, and a private turn "
                      "never leaves it")
        try:
            chosen = router.choose(models, need)
        except router.RoutingError as exc:
            # The rule this module exists for: no local model, no answer. Never a cloud one.
            return provider.ProviderResult(finish_reason="refused", error=str(exc))
        try:
            text = self._ask(request.text, chosen["model"])
        except Exception as exc:                        # noqa: BLE001 — a failed call is a result
            return provider.ProviderResult(finish_reason="error", error=str(exc)[:300])
        text = (text or "").strip()
        if not text:
            return provider.ProviderResult(
                finish_reason="empty", error="the model on this machine returned nothing")
        return provider.ProviderResult(text=text, tokens=len(text.split()), finish_reason="stop")


def backend(client=None, model_name: str = "", provider_name: str = "") -> LocalModelBackend:
    """A fresh backend for one screen. Cheap: nothing is started or downloaded here."""
    return LocalModelBackend(client=client, model_name=model_name, provider_name=provider_name)
