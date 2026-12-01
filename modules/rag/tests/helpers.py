"""Small made-up guides, so the tests do not depend on the real help texts."""

import math
import tempfile
import unittest
import zlib
from pathlib import Path

from modules.rag.search import _WORD, _fold

BONOS = """\
# Bonos de sesiones

Un bono reúne varias sesiones de un servicio para un cliente.

## Crear un bono

1. Abre **Clientes** y elige la ficha.
2. Pulsa **Nuevo bono** y guarda.

## Preguntas frecuentes

### ¿Una sesión gastada se puede devolver?
Sí, desde los movimientos del [bono](../12-bonos/bonos.md).

### ¿Caduca el bono?
Depende de la fecha de caducidad que pongas al crearlo.
"""

COBROS = """\
# Cobros a clientes

## Qué significan las cifras

| Cifra | Qué es |
|---|---|
| Cobrado online | Pagos completados |
| Neto online | Cobrado menos devuelto |

![Pantalla de reembolso con el importe devuelto](../imagenes/pago.png)

## Preguntas frecuentes

### ¿Caduca el bono?
Esta pregunta repite título a propósito: su ref no debe chocar.

### ¿Caduca el bono?
Y esta también.
"""

README = "# Ayuda\n\n- [Bonos](12-bonos/bonos.md)\n- [Cobros](13-cobros/cobros.md)\n"


class GuidesTestCase(unittest.TestCase):
    """Writes the guides to ``<tmp>/ayuda/`` as they sit in ``data/faqs/``."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.guides_dir = Path(tmp.name) / "ayuda"
        self.write("12-bonos/bonos.md", BONOS)
        self.write("13-cobros/cobros.md", COBROS)
        self.write("README.md", README)

    def write(self, relative: str, text: str) -> None:
        path = self.guides_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


class FakeEmbedder:
    """Stands in for e5 so the tests need no model: each word goes to one of
    ``DIM`` slots (by a fixed hash), and the vector is normalised. Texts that
    share words get a high cosine; texts that share none, 0."""

    name = "fake"
    DIM = 64

    def embed_passages(self, texts):
        return [self._vector(text) for text in texts]

    def embed_query(self, text):
        return self._vector(text)

    def _vector(self, text):
        vector = [0.0] * self.DIM
        for word in _WORD.findall(_fold(text.lower())):
            vector[zlib.crc32(word.encode()) % self.DIM] += 1.0
        norm = math.sqrt(sum(x * x for x in vector)) or 1.0
        return [x / norm for x in vector]
