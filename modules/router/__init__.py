"""Router: decides who answers a message (``docs/modules/router.md``).

Usage::

    from modules.models.gohan import Gohan
    from modules.rag.search import HelpIndex
    from modules.router import Router
    from shared.types.routing import RouteRequest

    router = Router(HelpIndex.load(), Gohan())
    decision = router.route(RouteRequest("¿Cómo creo un bono?"))
"""

from .router import Router

__all__ = ["Router"]
