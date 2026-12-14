import unittest
from unittest.mock import patch

from indexer import Index, chunks
from rag import answer, candidates, select


class TestManual(unittest.TestCase):
    def test_page_coverage_and_unique_ids(self):
        rows = list(chunks())
        self.assertEqual({m["page"] for _, _, m in rows}, set(range(1, 51)))
        self.assertEqual(len(rows), len({ident for ident, _, _ in rows}))
        self.assertFalse(any("Confidential Assessment" in text for _, text, _ in rows))

    def test_reload_does_not_embed_documents(self):
        index = Index()
        with patch("indexer.embed", side_effect=AssertionError("re-embedding")):
            reopened = Index()
            self.assertTrue(reopened.reused)
            self.assertEqual(index.collection.count(), reopened.collection.count())

    def test_missing(self):
        self.assertEqual(answer("  "), {"answer": "[not found]", "sources": []})

    def test_untrusted_generation(self):
        for value in ("oops", '{"id": -1}', '{"id": 2}', '{"id": 0}', '{"id": true}'):
            with patch("rag.ollama", return_value={"message": {"content": value}}):
                self.assertIsNone(select("Question", [{"heading": "title", "span": "sample"}]))

    def test_changed_count(self):
        record = {"id": "sample", "heading": "Signals", "text": "3 red flashes", "similarity": .99}
        self.assertEqual(candidates("seven red flashes", [record]), [])

    def test_generalization(self):
        for question, expected, page in [
            ("What does solid green mean?", "3D Fix", 12),
            ("What voltage triggers critical auto-land?", "3.30", 29),
            ("What is the price of a replacement camera?", "[not found]", None),
        ]:
            with self.subTest(question=question):
                result = answer(question)
                self.assertIn(expected, result["answer"])
                self.assertEqual(result["sources"], [page] if page else [])


if __name__ == "__main__":
    unittest.main()
