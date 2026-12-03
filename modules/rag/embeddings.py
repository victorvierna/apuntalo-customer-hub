"""Turns text into vectors for the semantic search (``docs/modules/rag.md``).

The model is ``multilingual-e5-small``, run locally on CPU: customer messages
never leave the machine (``docs/decisions/0002-rag-busqueda-hibrida.md``).

Every vector is normalised (length 1), so the cosine of two texts is just the
dot product of their vectors.
"""

from collections.abc import Sequence
from typing import Protocol

MODEL_NAME = "intfloat/multilingual-e5-small"
MODEL_REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
"""Pinned, so a search can be reproduced: the results depend on the model."""


class Embedder(Protocol):
    """What the semantic search needs. The tests use a fake one."""

    name: str
    """Model and revision, to record which one produced a search."""

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class E5Embedder:
    """``multilingual-e5-small`` through sentence-transformers.

    Loading reads the model from the Hugging Face cache (it is downloaded the
    first time, about 470 MB). If it cannot be loaded, it raises: without
    embeddings the RAG cannot tell whether it has an answer, so the caller must
    hand the conversation off, never answer with words alone (decision 0002).
    """

    name = f"{MODEL_NAME}@{MODEL_REVISION[:7]}"

    def __init__(self) -> None:
        # Imported here so the keyword search works without the dependency.
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(MODEL_NAME, revision=MODEL_REVISION, device="cpu")

    # e5 was trained with these prefixes; without them it finds less.
    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        return self._encode([f"passage: {text}" for text in texts])

    def embed_query(self, text: str) -> list[float]:
        return self._encode([f"query: {text}"])[0]

    def _encode(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return vectors.tolist()
