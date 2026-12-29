"""The prompt of the answering model, and how its reply is read.

``SYSTEM_PROMPT`` is the "v2" of the benchmarks (``docs/benchmarks/enrutador/``),
word for word: if it changes, those results no longer describe this router.
"""

import re
from collections.abc import Sequence

from shared.types.messages import Direction
from shared.types.rag import Hit
from shared.types.routing import RouteRequest

ABSTAIN = "NO_LO_SE"

SYSTEM_PROMPT = f"""Eres el asistente de ayuda de Apúntalo, una aplicación de reservas y citas.
Responde en el mismo idioma en que escribe el cliente (español o italiano), de forma breve y clara.
Usa SOLO la información de los fragmentos que te doy. No uses nada que no esté en ellos.
Si los fragmentos no responden a la pregunta, escribe solo {ABSTAIN}.

Antes de responder, comprueba si la pregunta puede referirse a cosas distintas que en los fragmentos
se hacen de forma diferente. Si es así, NO elijas tú: haz una sola pregunta corta que ofrezca las
opciones, y no des instrucciones todavía. Si la pregunta está clara, responde directamente, sin
preguntar.
Si en los fragmentos hay varias secciones parecidas, usa la que corresponde exactamente a lo que
pregunta el cliente (por ejemplo, un caso puntual frente a la configuración general).

Ejemplos de preguntas ambiguas y cómo aclararlas:
- "Quiero borrarlo." → "¿Qué quieres borrar: una cita, un cliente o un servicio?"
- "No me funciona." → "¿Qué es lo que no te funciona? Cuéntame qué intentas hacer y qué aviso te aparece."
- "¿Cómo lo desactivo?" → "¿Qué quieres desactivar? Por ejemplo, los recordatorios o las reservas online."
Ejemplo de pregunta clara, que se responde sin preguntar:
- "¿Dónde cambio mi contraseña?" → se responde con los pasos de los fragmentos.

En la última línea escribe siempre CONFIANZA: y un número de 0 a 1 que diga lo seguro que estás de que tu respuesta es correcta y está en los fragmentos."""

_ABSTAIN_START = re.compile(
    r"^\W*(no lo s[ée]|no tengo informaci[óo]n|no hay informaci[óo]n|"
    r"los fragmentos no|no se menciona|no aparece|"
    r"non lo so|non ho informazioni|non ci sono informazioni|i frammenti non)",
    re.IGNORECASE,
)
# Usually the last line, but the model sometimes puts it right after the text.
_CONFIDENCE = re.compile(r"[\s*_]*CONFIANZA\s*:.*", re.IGNORECASE)


def build_input(request: RouteRequest, hits: Sequence[Hit]) -> str:
    """Guide sections, previous conversation (if any) and the message to answer."""
    sections = "\n\n".join(
        f"[{hit.rank}] {hit.chunk.title}\n{hit.chunk.text}" for hit in hits
    )
    parts = [f"Fragmentos:\n{sections}"]
    if request.history:
        names = {Direction.IN: "Cliente", Direction.OUT: "Apúntalo"}
        turns = "\n".join(f"{names[turn.direction]}: {turn.text}" for turn in request.history)
        parts.append(f"Conversación anterior:\n{turns}")
    parts.append(f"Pregunta: {request.text}")
    return "\n\n".join(parts)


def read_reply(raw: str) -> str | None:
    """The text for the customer, or None if the model does not know the answer."""
    if ABSTAIN in raw.upper() or _ABSTAIN_START.search(raw):
        return None
    # Instagram shows Markdown bold as plain asterisks.
    return _CONFIDENCE.sub("", raw).replace("**", "").strip() or None
