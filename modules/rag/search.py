"""Searches the help guides (``docs/modules/rag.md``).

Usage::

    index = HelpIndex.load()             # reads data/faqs/ayuda/, hybrid search
    hits = index.search("¿Cómo creo un bono?")

Three interchangeable strategies, all with the same ``search(question, limit)``:

- ``bm25``: by words (SQLite FTS5).
- ``embeddings``: by meaning (cosine of ``multilingual-e5-small`` vectors).
- ``hybrid``: both, merged by position with RRF. The one in use
  (``docs/decisions/0002-rag-busqueda-hibrida.md``).

``[]`` means "nothing in the guides": the assistant must not answer (``AGENTS.md``).
"""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from modules.rag.chunker import load_guides, plain_text
from modules.rag.embeddings import E5Embedder, Embedder
from shared.db import faq_index
from shared.types.rag import Chunk, Hit

REPO_ROOT = Path(__file__).resolve().parents[2]
GUIDES_DIR = REPO_ROOT / "data" / "faqs" / "ayuda"
"""Only this folder is indexed. ``data/faqs/evaluacion-ayuda/`` holds the
expected answers of the evaluation and must never be searchable."""

DEFAULT_K = 5
STRATEGIES = ("bm25", "embeddings", "hybrid")
DEFAULT_STRATEGY = "hybrid"

RRF_K = 60
"""The usual RRF constant, the one evaluated in decision 0002."""
RRF_DEPTH = 50
"""Results taken from each strategy before merging, as evaluated in decision 0002."""

_WORD = re.compile(r"\w+")

# Words that say nothing about the topic. Compared without accents ("como"
# covers "cómo"). BM25 already gives little weight to common words; removing
# these also stops a question made only of them from matching everything.
STOPWORDS = frozenset(
    """
    a al algo algun alguna algunas alguno algunos ante antes aqui asi aun cada
    como con contra cual cuales cuando cuanta cuantas cuanto cuantos de del desde
    donde durante e el ella ellas ellos en entre era eres es esa esas ese eso esos
    esta estan estas este esto estos estoy fue ha han has hay he hola la las le les
    lo los me mi mis mucho muy mas ni no nos nosotros o os otra otro para pero poco
    por porque que quien se sea segun ser si sin sobre son su sus tambien te ti tu
    tus un una unas uno unos usted ustedes vosotros y ya yo gracias favor buenas
    buenos dias tardes noches
    """.split()
)


class SearchStrategy(Protocol):
    """A way of searching the guides. Returns at most ``limit`` hits, best first."""

    name: str

    def search(self, question: str, limit: int) -> list[Hit]: ...


class KeywordSearch:
    """BM25 over SQLite FTS5: matches words. ``score`` is BM25, ``cosine`` is None."""

    name = "bm25"

    def __init__(self, chunks: Sequence[Chunk]):
        self._chunks = {chunk.ref: chunk for chunk in chunks}
        self._conn = faq_index.create_index()
        faq_index.add_chunks(
            self._conn,
            ((c.ref, c.title, plain_text(c.text)) for c in chunks),
        )

    def search(self, question: str, limit: int) -> list[Hit]:
        match = build_match_query(question)
        if not match or limit <= 0:
            return []
        rows = faq_index.search(self._conn, match, limit)
        return [
            Hit(chunk=self._chunks[ref], score=score, rank=rank)
            for rank, (ref, score) in enumerate(rows, start=1)
        ]


class SemanticSearch:
    """Cosine between the question and each section: matches meaning.

    Always ranks every section (there are a few hundred), so it never returns
    ``[]`` by itself: deciding there is no answer is the threshold's job.
    ``score`` and ``cosine`` are the same number.
    """

    name = "embeddings"

    def __init__(self, chunks: Sequence[Chunk], embedder: Embedder):
        self._chunks = list(chunks)
        self._embedder = embedder
        # Title and text, so a section is found by what its heading asks too.
        self._vectors = embedder.embed_passages(
            [f"{c.title}\n{plain_text(c.text)}" for c in self._chunks]
        )

    def search(self, question: str, limit: int) -> list[Hit]:
        if not question.strip() or limit <= 0:
            return []
        query = self._embedder.embed_query(question)
        cosines = [sum(q * v for q, v in zip(query, vector)) for vector in self._vectors]
        best = sorted(zip(self._chunks, cosines), key=lambda pair: (-pair[1], pair[0].ref))
        return [
            Hit(chunk=chunk, score=cosine, rank=rank, cosine=cosine)
            for rank, (chunk, cosine) in enumerate(best[:limit], start=1)
        ]


class HybridSearch:
    """BM25 and embeddings, merged with RRF (Reciprocal Rank Fusion).

    Each section adds ``1 / (RRF_K + position)`` for every list it appears in,
    within the first ``RRF_DEPTH`` of each. What both put near the top wins.
    ``score`` is that RRF sum (only good for ordering); ``cosine`` is the
    section's cosine, used for the "no answer" threshold.
    """

    name = "hybrid"

    def __init__(self, keyword: KeywordSearch, semantic: SemanticSearch, total: int):
        self._keyword = keyword
        self._semantic = semantic
        self._total = total

    def search(self, question: str, limit: int) -> list[Hit]:
        if limit <= 0:
            return []
        keyword_hits = self._keyword.search(question, RRF_DEPTH)
        # Every section, so each fused hit has its cosine; only the top
        # RRF_DEPTH count for the fusion.
        semantic_hits = self._semantic.search(question, self._total)
        chunks = {hit.chunk.ref: hit.chunk for hit in semantic_hits + keyword_hits}
        cosines = {hit.chunk.ref: hit.cosine for hit in semantic_hits}
        fused = rrf(
            [
                [hit.chunk.ref for hit in keyword_hits],
                [hit.chunk.ref for hit in semantic_hits[:RRF_DEPTH]],
            ]
        )
        return [
            Hit(chunk=chunks[ref], score=score, rank=rank, cosine=cosines.get(ref))
            for rank, (ref, score) in enumerate(fused[:limit], start=1)
        ]


def rrf(rankings: Sequence[Sequence[str]], k: int = RRF_K) -> list[tuple[str, float]]:
    """Merges ranked lists of refs. Returns ``(ref, score)``, best first.

    Ties keep the order in which refs first appear (the first list wins), as
    in the evaluation of decision 0002.
    """
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for position, ref in enumerate(ranking, start=1):
            scores[ref] += 1 / (k + position)
    return sorted(scores.items(), key=lambda pair: -pair[1])


class HelpIndex:
    """The guides, split into sections and indexed in memory.

    ``min_cosine``: if the best hit's cosine is below it, ``search`` returns
    ``[]`` (the assistant hands off). ``None`` = no threshold yet: its value has
    to be set with real messages (decision 0002), not guessed.
    """

    def __init__(
        self,
        chunks: list[Chunk],
        strategy: str = DEFAULT_STRATEGY,
        embedder: Embedder | None = None,
        min_cosine: float | None = None,
    ):
        if strategy not in STRATEGIES:
            raise ValueError(f"Unknown strategy {strategy!r}; use one of {STRATEGIES}.")
        if min_cosine is not None and strategy == "bm25":
            raise ValueError("min_cosine needs embeddings; bm25 has no cosine.")
        self.chunks = {chunk.ref: chunk for chunk in chunks}
        if len(self.chunks) != len(chunks):
            raise ValueError("Two chunks share the same ref.")
        self.min_cosine = min_cosine
        self.embedder = None if strategy == "bm25" else embedder or E5Embedder()
        """The embedding model in use (``None`` with ``bm25``): results depend on it."""
        self.strategy = self._build(strategy, chunks, self.embedder)

    @staticmethod
    def _build(strategy: str, chunks: list[Chunk], embedder: Embedder | None) -> SearchStrategy:
        if strategy == "bm25":
            return KeywordSearch(chunks)
        semantic = SemanticSearch(chunks, embedder)
        if strategy == "embeddings":
            return semantic
        return HybridSearch(KeywordSearch(chunks), semantic, total=len(chunks))

    @classmethod
    def load(cls, guides_dir: Path = GUIDES_DIR, **options) -> "HelpIndex":
        """Reads the guides. ``options`` are those of ``HelpIndex``."""
        chunks = load_guides(guides_dir)
        if not chunks:
            raise FileNotFoundError(f"No guides found in {guides_dir}.")
        return cls(chunks, **options)

    def search(self, question: str, k: int = DEFAULT_K) -> list[Hit]:
        """The ``k`` most relevant sections, best first. ``[]`` if there is no answer."""
        hits = self.strategy.search(question, k)
        if self.min_cosine is not None and hits and hits[0].cosine < self.min_cosine:
            return []
        return hits


def build_match_query(question: str) -> str:
    """Turns free text into an FTS5 query: its meaningful words joined by OR.

    OR, not FTS5's default AND: a short, informal DM rarely shares every word
    with a guide. Each word is quoted, so whatever the customer writes ("NOT",
    ``*``, ``"``, ``:``) is searched as text and never read as FTS5 syntax.
    """
    terms: list[str] = []
    for word in _WORD.findall(question.lower()):
        if word.replace("_", "") == "" or _fold(word) in STOPWORDS:
            continue
        if word not in terms:
            terms.append(word)
    return " OR ".join(f'"{term}"' for term in terms)


def _fold(word: str) -> str:
    return unicodedata.normalize("NFKD", word).encode("ascii", "ignore").decode()
