import unittest

from modules.router import Router
from modules.router.prompt import SYSTEM_PROMPT
from modules.router.rules import ACKNOWLEDGEMENT_REPLY
from shared.types.messages import Direction
from shared.types.rag import Chunk, Hit
from shared.types.routing import Action, HandoffReason, RouteRequest, Turn


class FakeSearch:
    """Returns the sections given for each question and remembers what was asked."""

    def __init__(self, results=None, default=("bonos.md",)):
        self.results = results or {}
        self.default = default
        self.asked = []

    def search(self, question, k):
        self.asked.append(question)
        refs = self.results.get(question, self.default)[:k]
        return [
            Hit(Chunk(ref, ref, f"Título {ref}", f"Texto {ref}"), 1.0, rank, 0.8)
            for rank, ref in enumerate(refs, start=1)
        ]


class FakeModel:
    def __init__(self, reply="Abre Clientes.\n\nCONFIANZA: 1"):
        self.reply = reply
        self.calls = []

    def generate(self, system, text):
        self.calls.append((system, text))
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def route(text, reply="Abre Clientes.\n\nCONFIANZA: 1", history=(), search=None):
    model = FakeModel(reply)
    decision = Router(search or FakeSearch(), model).route(RouteRequest(text, history))
    return decision, model


class AnswerOrHandoffTest(unittest.TestCase):
    def test_answers_with_the_guide_sections(self):
        decision, model = route("¿Cómo creo un bono?")
        self.assertEqual(decision.action, Action.ANSWER)
        self.assertEqual(decision.reply, "Abre Clientes.")
        self.assertEqual([hit.chunk.ref for hit in decision.hits], ["bonos.md"])
        system, text = model.calls[0]
        self.assertEqual(system, SYSTEM_PROMPT)
        # Same format as in the benchmarks when there is no history.
        self.assertEqual(
            text, "Fragmentos:\n[1] Título bonos.md\nTexto bonos.md\n\nPregunta: ¿Cómo creo un bono?"
        )

    def test_hands_off_when_the_model_does_not_know(self):
        for reply in (
            "NO_LO_SE",
            "NO_LO_SE. No puedo darte 3 meses gratis.",
            "**NO_LO_SE**\n\nCONFIANZA: 0",
            "No tengo información sobre PayPal.",
            "Quizá sí. NO_LO_SE",
            "CONFIANZA: 1",
            "",
        ):
            with self.subTest(reply=reply):
                decision, _ = route("¿Aceptáis PayPal?", reply)
                self.assertEqual(decision.action, Action.HANDOFF)
                self.assertEqual(decision.handoff_reason, HandoffReason.OUT_OF_FAQ)
                self.assertIsNone(decision.reply)

    def test_hands_off_without_calling_the_model_when_the_guides_have_nothing(self):
        decision, model = route("¿Vendéis pan?", search=FakeSearch(default=()))
        self.assertEqual(decision.action, Action.HANDOFF)
        self.assertEqual(model.calls, [])

    def test_the_confidence_never_reaches_the_customer(self):
        for reply in ("De nada. CONFIANZA: 1", "De nada.\n\n**CONFIANZA: 0,9**", "De nada.\nconfianza: 1.0"):
            with self.subTest(reply=reply):
                self.assertEqual(route("¿Me ayudas?", reply)[0].reply, "De nada.")

    def test_the_reply_has_no_markdown_bold(self):
        self.assertEqual(route("¿Dónde?", "Abre **Clientes**.")[0].reply, "Abre Clientes.")

    def test_a_model_failure_reaches_the_caller(self):
        with self.assertRaises(OSError):
            route("¿Cómo creo un bono?", OSError("server down"))


class RulesTest(unittest.TestCase):
    def test_only_emojis_are_ignored(self):
        for text in ("👍", "❤️❤️", "…"):
            with self.subTest(text=text):
                decision, model = route(text)
                self.assertEqual(decision.action, Action.IGNORE)
                self.assertEqual(model.calls, [])

    def test_thanks_get_a_fixed_reply(self):
        for text in ("gracias!", "Vale, perfecto", "muchas gracias 😊", "OK"):
            with self.subTest(text=text):
                decision, model = route(text)
                self.assertEqual(decision.reply, ACKNOWLEDGEMENT_REPLY)
                self.assertEqual(model.calls, [])

    def test_asking_for_a_person_goes_straight_to_a_person(self):
        for text in (
            "puedo hablar con una persona",
            "con una persona en vez de con un bot",
            "Quiero hablar con alguien por favor",
            "no quiero hablar con un bot",
            "pásame con un humano",
            "¿me puede atender una persona real?",
        ):
            with self.subTest(text=text):
                decision, model = route(text)
                self.assertEqual(decision.action, Action.HANDOFF)
                self.assertEqual(decision.handoff_reason, HandoffReason.REQUEST)
                self.assertEqual(model.calls, [])

    def test_mentioning_a_person_is_not_asking_for_one(self):
        for text in (
            "¿Puedo pasar una cita a otra persona?",
            "Una persona no asistió y le cobré la garantía",
            "¿Puedo dejar que alguien vea solo una agenda?",
        ):
            with self.subTest(text=text):
                self.assertEqual(len(route(text)[1].calls), 1)

    def test_the_rules_need_the_whole_message(self):
        for text in ("Gracias, ¿y cuánto cuesta?", "vale pero no me deja", "¿vale?", "hola"):
            with self.subTest(text=text):
                self.assertEqual(len(route(text)[1].calls), 1)


class HistoryTest(unittest.TestCase):
    HISTORY = (
        Turn(Direction.IN, "¿Puedo importar contactos?"),
        Turn(Direction.OUT, "Sí, desde Google."),
    )

    def test_the_model_reads_the_previous_conversation(self):
        _, model = route("¿y eso dónde está?", history=self.HISTORY)
        self.assertIn(
            "Conversación anterior:\nCliente: ¿Puedo importar contactos?\n"
            "Apúntalo: Sí, desde Google.\n\nPregunta: ¿y eso dónde está?",
            model.calls[0][1],
        )

    def test_searches_alone_and_with_the_previous_customer_message(self):
        alone, in_context = "¿y eso dónde está?", "¿Puedo importar contactos?\n¿y eso dónde está?"
        search = FakeSearch({alone: ("a", "b", "c"), in_context: ("contactos", "b", "d")})
        decision, _ = route(alone, history=self.HISTORY, search=search)
        self.assertEqual(search.asked, [alone, in_context])
        # "b" is in both searches, so it goes first.
        self.assertEqual([hit.chunk.ref for hit in decision.hits], ["b", "a", "contactos"])
        self.assertEqual([hit.rank for hit in decision.hits], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
