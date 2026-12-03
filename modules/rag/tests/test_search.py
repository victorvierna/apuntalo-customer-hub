import importlib.util
import tempfile
import unittest
from pathlib import Path

from modules.rag.search import GUIDES_DIR, HelpIndex, build_match_query, rrf

from .helpers import FakeEmbedder, GuidesTestCase

HAS_MODEL_LIBRARY = importlib.util.find_spec("sentence_transformers") is not None


class KeywordSearchTest(GuidesTestCase):
    def setUp(self):
        super().setUp()
        self.index = HelpIndex.load(self.guides_dir, strategy="bm25")

    def test_finds_the_section_that_answers(self):
        # Exact words only: "creo" would not match "crear" (no stemming yet).
        [best, *_] = self.index.search("¿Dónde está el botón Nuevo bono en la ficha?")
        self.assertEqual(best.chunk.ref, "ayuda/12-bonos/bonos.md#crear-un-bono")
        self.assertEqual(best.rank, 1)
        self.assertIsNone(best.cosine)

    def test_accents_and_capitals_do_not_matter(self):
        [best, *_] = self.index.search("SESIÓN GASTADA")
        self.assertEqual(best.chunk.ref, "ayuda/12-bonos/bonos.md#una-sesion-gastada-se-puede-devolver")

    def test_section_titles_are_searchable(self):
        refs = [hit.chunk.ref for hit in self.index.search("cifras")]
        self.assertIn("ayuda/13-cobros/cobros.md#que-significan-las-cifras", refs)

    def test_image_descriptions_are_searchable(self):
        refs = [hit.chunk.ref for hit in self.index.search("reembolso")]
        self.assertEqual(refs, ["ayuda/13-cobros/cobros.md#que-significan-las-cifras"])

    def test_link_targets_are_not_searchable(self):
        # "12-bonos" only appears inside a link target of the bonos guide.
        self.assertEqual(self.index.search("12"), [])

    def test_returns_nothing_when_no_guide_matches(self):
        self.assertEqual(self.index.search("horario de verano en Google Calendar"), [])

    def test_a_greeting_alone_matches_nothing(self):
        self.assertEqual(self.index.search("Hola, buenas tardes"), [])
        self.assertEqual(self.index.search(""), [])

    def test_results_are_sorted_and_limited(self):
        hits = self.index.search("bono", k=2)
        self.assertEqual([hit.rank for hit in hits], [1, 2])
        self.assertGreaterEqual(hits[0].score, hits[1].score)
        self.assertGreater(hits[1].score, 0)

    def test_what_the_customer_writes_is_never_read_as_query_syntax(self):
        for text in ['bono"', "bono NOT", "bono*", "NEAR(bono)", "title:bono", "- bono ^", "AND OR"]:
            with self.subTest(text=text):
                self.index.search(text)  # must not raise

    def test_an_empty_folder_is_an_error(self):
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaises(FileNotFoundError):
                HelpIndex.load(Path(empty), strategy="bm25")


class SemanticSearchTest(GuidesTestCase):
    def setUp(self):
        super().setUp()
        self.index = HelpIndex.load(self.guides_dir, strategy="embeddings", embedder=FakeEmbedder())

    def test_ranks_by_cosine(self):
        hits = self.index.search("sesión gastada devolver", k=3)
        self.assertEqual(hits[0].chunk.ref, "ayuda/12-bonos/bonos.md#una-sesion-gastada-se-puede-devolver")
        self.assertEqual([hit.rank for hit in hits], [1, 2, 3])
        self.assertEqual([hit.score for hit in hits], [hit.cosine for hit in hits])
        self.assertGreaterEqual(hits[0].cosine, hits[1].cosine)

    def test_always_ranks_something_except_for_empty_text(self):
        # Deciding "no answer" is min_cosine's job, not the search's.
        self.assertTrue(self.index.search("Hola, buenas tardes"))
        self.assertEqual(self.index.search("   "), [])


class HybridSearchTest(GuidesTestCase):
    def load(self, **options):
        return HelpIndex.load(self.guides_dir, embedder=FakeEmbedder(), **options)

    def test_is_the_default_and_carries_the_cosine(self):
        index = self.load()
        self.assertEqual(index.strategy.name, "hybrid")
        hits = index.search("sesión gastada")
        self.assertEqual(hits[0].chunk.ref, "ayuda/12-bonos/bonos.md#una-sesion-gastada-se-puede-devolver")
        self.assertTrue(all(hit.cosine is not None for hit in hits))
        self.assertEqual([hit.rank for hit in hits], list(range(1, len(hits) + 1)))

    def test_without_threshold_it_never_abstains(self):
        self.assertTrue(self.load().search("Hola, buenas tardes"))

    def test_abstains_when_the_best_cosine_is_below_the_threshold(self):
        index = self.load(min_cosine=0.3)  # values of the fake embedder, not a real threshold
        self.assertEqual(index.search("Google Calendar"), [])
        self.assertTrue(index.search("sesión gastada devolver"))

    def test_a_threshold_needs_embeddings(self):
        with self.assertRaises(ValueError):
            HelpIndex.load(self.guides_dir, strategy="bm25", min_cosine=0.8)

    def test_unknown_strategy_is_an_error(self):
        with self.assertRaises(ValueError):
            self.load(strategy="magic")

    def test_an_embedder_failure_is_not_hidden(self):
        # Without a cosine the RAG cannot abstain, so it must not fall back to BM25.
        embedder = FakeEmbedder()
        index = HelpIndex.load(self.guides_dir, embedder=embedder)
        embedder.embed_query = lambda text: (_ for _ in ()).throw(RuntimeError("model down"))
        with self.assertRaises(RuntimeError):
            index.search("bono")


class RrfTest(unittest.TestCase):
    def test_what_both_lists_put_high_wins(self):
        fused = [ref for ref, _ in rrf([["a", "b", "c"], ["b", "d", "a"]])]
        self.assertEqual(fused[:2], ["b", "a"])
        self.assertEqual(set(fused), {"a", "b", "c", "d"})

    def test_scores(self):
        self.assertEqual(rrf([["a"], ["a"]], k=60), [("a", 2 / 61)])

    def test_ties_keep_the_first_list_first(self):
        self.assertEqual([ref for ref, _ in rrf([["x"], ["y"]])], ["x", "y"])


class BuildMatchQueryTest(unittest.TestCase):
    def test_keeps_meaningful_words_joined_by_or(self):
        self.assertEqual(build_match_query("¿Cómo cancelo una cita?"), '"cancelo" OR "cita"')

    def test_repeated_words_appear_once(self):
        self.assertEqual(build_match_query("bono bono Bono"), '"bono"')


class RealGuidesTest(unittest.TestCase):
    """The real ``data/faqs/`` folder."""

    def test_only_the_guides_are_indexed_never_the_evaluation_set(self):
        index = HelpIndex.load(strategy="bm25")
        self.assertEqual(GUIDES_DIR.name, "ayuda")
        refs = list(index.chunks)
        self.assertGreater(len(refs), 100)
        self.assertTrue(all(ref.startswith("ayuda/") for ref in refs))


@unittest.skipUnless(HAS_MODEL_LIBRARY, "sentence-transformers is not installed (uv sync)")
class RealModelTest(GuidesTestCase):
    """e5-small itself (slow: loads the model, and downloads it the first time)."""

    def test_finds_a_paraphrase_that_shares_no_words(self):
        index = HelpIndex.load(self.guides_dir, strategy="embeddings")
        [best, *_] = index.search("¿Me podéis reponer una clase que ya consumí?")
        self.assertEqual(best.chunk.ref, "ayuda/12-bonos/bonos.md#una-sesion-gastada-se-puede-devolver")
        self.assertLessEqual(best.cosine, 1.0)
