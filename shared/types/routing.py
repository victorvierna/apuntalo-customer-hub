"""What the router receives and decides (``docs/modules/router.md``).

``HandoffReason`` and ``Action`` use the same values as the ``CHECK`` constraints of
``handoffs.reason`` and ``processing_runs.action`` (``database.md``), except
``IGNORE``: that run has no action, only ``outcome = 'stored_only'``.
"""

from dataclasses import dataclass
from enum import StrEnum

from shared.types.messages import Direction
from shared.types.rag import Hit


class Action(StrEnum):
    ANSWER = "answer"
    HANDOFF = "handoff"
    IGNORE = "ignore"
    """Nothing to answer (only emojis)."""


class HandoffReason(StrEnum):
    OUT_OF_FAQ = "out_of_faq"
    """The guides do not answer it, or the model says it does not know."""

    REQUEST = "request"
    """The customer asks for a person."""


@dataclass(frozen=True, slots=True)
class Turn:
    """A previous message of the conversation."""

    direction: Direction
    text: str


@dataclass(frozen=True, slots=True)
class RouteRequest:
    text: str
    """What has to be answered: the texts of the burst, joined in order."""

    history: tuple[Turn, ...] = ()
    """Previous messages of the conversation, oldest first, without ``text``."""


@dataclass(frozen=True, slots=True)
class RouteDecision:
    action: Action
    reply: str | None = None
    """The text to send. Only with ``ANSWER``."""

    handoff_reason: HandoffReason | None = None
    """Only with ``HANDOFF``."""

    hits: tuple[Hit, ...] = ()
    """The guide sections the model was given."""
