"""Messages that need neither the guides nor a model.

Emojis and thanks only count when the whole message is that: "gracias, ¿y cuánto
cuesta?" goes on. Asking for a person counts anywhere in the message.
"""

import re

ACKNOWLEDGEMENTS = frozenset(
    "gracias muchas mil ok okey okay vale perfecto genial estupendo entendido "
    "de acuerdo muy bien super grazie mille va bene perfetto".split()
)
ACKNOWLEDGEMENT_REPLY = "¡Gracias a ti! Si necesitas algo más, escríbenos por aquí."

_WORD = re.compile(r"\w+")

_PERSON = r"(una? |alguna )?(persona|human[oa]|alguien|agente|operador[a]?|soporte|b[áa]rbara)\b"
_ASKS_FOR_PERSON = re.compile(
    rf"\b(habl(ar|o|e)|contact(ar|o)|comunicarme|escribir) con {_PERSON}"
    rf"|\b(p[áa]s[ae]|pon|p[óo]n)(me|dme|rme) con {_PERSON}"
    rf"|\bme (atienda|atiende|atender|llame|conteste|responda|ayude) {_PERSON}"
    r"|\bpersona (real|humana|de verdad)\b"
    r"|\b(no|en vez de|en lugar de) (quiero |hablar )*(con )?(un |una )?(bot|robot|m[áa]quina)\b",
    re.IGNORECASE,
)


def has_no_words(text: str) -> bool:
    """Only emojis or punctuation: there is nothing to answer."""
    return not _WORD.search(text)


def asks_for_person(text: str) -> bool:
    """The customer wants a person, not the assistant."""
    return bool(_ASKS_FOR_PERSON.search(text))


def is_acknowledgement(text: str) -> bool:
    """Only words like "gracias" or "vale", and not a question."""
    if "?" in text:
        return False
    words = _WORD.findall(text.lower().replace("ú", "u"))
    return bool(words) and all(word in ACKNOWLEDGEMENTS for word in words)
