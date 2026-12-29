"""Try the router from the terminal, as a conversation. Nothing is stored or sent
to any customer::

    uv run python -m modules.router
"""

from modules.models.gohan import Gohan
from modules.rag.search import HelpIndex
from shared.types.messages import Direction
from shared.types.routing import Action, RouteRequest, Turn

from .router import Router


def main() -> None:
    print("Cargando las guías…")
    router = Router(HelpIndex.load(), Gohan())
    history: list[Turn] = []
    print("Escribe como si fueras un cliente (línea vacía para salir).")
    while text := input("\nCliente: ").strip():
        decision = router.route(RouteRequest(text, tuple(history)))
        history.append(Turn(Direction.IN, text))
        if decision.action is Action.ANSWER:
            print(f"Apúntalo: {decision.reply}")
            history.append(Turn(Direction.OUT, decision.reply))
        elif decision.action is Action.IGNORE:
            print("(no se contesta)")
        else:
            print(f"→ Bárbara ({decision.handoff_reason})")
        print("   guías:", ", ".join(hit.chunk.ref for hit in decision.hits) or "ninguna")


if __name__ == "__main__":
    main()
