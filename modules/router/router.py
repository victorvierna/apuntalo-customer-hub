"""Decides whether the assistant answers a message or a person does.

First version (``docs/modules/router.md``): a few rules take the obvious messages.
For the rest, the RAG finds the guide sections, the model answers with them and, if
it does not know, the message is handed off.
"""

from typing import Protocol

from modules.observability import get_logger, span
from modules.rag.search import rrf
from shared.types.messages import Direction
from shared.types.rag import Hit
from shared.types.routing import Action, HandoffReason, RouteDecision, RouteRequest

from .prompt import SYSTEM_PROMPT, build_input, read_reply
from .rules import ACKNOWLEDGEMENT_REPLY, asks_for_person, has_no_words, is_acknowledgement

log = get_logger(__name__)

SECTIONS = 3
"""Guide sections given to the model, as in the benchmarks."""


class Search(Protocol):
    def search(self, question: str, k: int) -> list[Hit]: ...


class Model(Protocol):
    def generate(self, system: str, text: str) -> str: ...


class Router:
    def __init__(self, search: Search, model: Model):
        self._search = search
        self._model = model

    def route(self, request: RouteRequest) -> RouteDecision:
        """Does not catch model errors: whoever calls decides whether to retry."""
        if has_no_words(request.text):
            return RouteDecision(Action.IGNORE)
        if asks_for_person(request.text):
            log.info("customer asked for a person")
            return RouteDecision(Action.HANDOFF, handoff_reason=HandoffReason.REQUEST)
        if is_acknowledgement(request.text):
            return RouteDecision(Action.ANSWER, reply=ACKNOWLEDGEMENT_REPLY)
        with span("router.route"):
            hits = self._find(request)
            reply = None
            if hits:
                reply = read_reply(self._model.generate(SYSTEM_PROMPT, build_input(request, hits)))
        if reply is None:
            log.info("message handed off")
            return RouteDecision(
                Action.HANDOFF, handoff_reason=HandoffReason.OUT_OF_FAQ, hits=tuple(hits)
            )
        log.info("message answered")
        return RouteDecision(Action.ANSWER, reply=reply, hits=tuple(hits))

    def _find(self, request: RouteRequest) -> list[Hit]:
        """Searches the message and, if the customer had written before, also the
        message with the previous one, for questions like "¿y eso dónde está?"."""
        alone = self._search.search(request.text, SECTIONS)
        previous = [turn.text for turn in request.history if turn.direction is Direction.IN]
        if not previous:
            return alone
        in_context = self._search.search(f"{previous[-1]}\n{request.text}", SECTIONS)
        by_ref = {hit.chunk.ref: hit for hit in in_context + alone}
        merged = rrf([[hit.chunk.ref for hit in alone], [hit.chunk.ref for hit in in_context]])
        return [
            Hit(by_ref[ref].chunk, score, rank, by_ref[ref].cosine)
            for rank, (ref, score) in enumerate(merged[:SECTIONS], start=1)
        ]
