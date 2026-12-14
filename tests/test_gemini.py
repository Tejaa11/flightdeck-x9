"""Offline API contract tests. No credentials, original PDF or Ollama required."""
import importlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import httpx

import indexer
import models
import rag


class GeminiTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "PROVIDER": "gemini", "GEMINI_API_KEY": "dummy-test-value",
            "GOOGLE_API_KEY": "", "ALLOW_CLOUD_DOCUMENTS": "yes",
            "GEMINI_CHAT_MODEL": "gemini-3.1-flash-lite", "OLLAMA_PORT": "invalid",
        })
        self.env.start()
        self.addCleanup(self.restore)
        importlib.reload(models)
        importlib.reload(indexer)
        self.calls = []
        client = patch("models.httpx.post", side_effect=self.fake_api)
        self.post = client.start()
        self.addCleanup(client.stop)

    def restore(self):
        self.env.stop()
        importlib.reload(models)
        importlib.reload(indexer)

    def fake_api(self, url, *, json, headers, **kwargs):
        self.assertTrue(url.startswith("https://generativelanguage.googleapis.com/v1beta/models/"))
        self.assertEqual(headers, {"x-goog-api-key": "dummy-test-value"})
        self.assertFalse(kwargs["follow_redirects"])
        self.assertNotIn("dummy-test-value", url + str(json))
        self.calls.append(json)
        if url.endswith("gemini-embedding-2:batchEmbedContents"):
            for item in json["requests"]:
                self.assertEqual(item["model"], "models/gemini-embedding-2")
                self.assertEqual(item["outputDimensionality"], 768)
            return httpx.Response(200, json={"embeddings": [
                {"values": [1.] + [0.] * 767} for _ in json["requests"]
            ]})
        self.assertTrue(url.endswith("gemini-3.1-flash-lite:generateContent"))
        self.assertEqual(json["generationConfig"]["responseMimeType"], "application/json")
        self.assertIn("id", json["generationConfig"]["responseJsonSchema"]["required"])
        return httpx.Response(200, json={"candidates": [
            {"content": {"parts": [{"text": '{"id":1}'}]}}
        ]})

    def test_full_pipeline_and_resume(self):
        rows = [(str(i), "The status indicator is purple.", {"page": 7, "heading": "Signals"})
                for i in range(17)]
        def interrupt(url, **kwargs):
            if len(self.calls) == 1:
                return httpx.Response(429)
            return self.fake_api(url, **kwargs)

        with tempfile.TemporaryDirectory() as path, patch("indexer.verify"), \
                patch("indexer.chunks", return_value=rows):
            self.post.side_effect = interrupt
            with self.assertRaisesRegex(RuntimeError, "429"):
                indexer.Index(path)
            self.post.side_effect = self.fake_api
            index = indexer.Index(path)
            self.assertEqual([len(batch["requests"]) for batch in self.calls], [16, 1])
            self.assertTrue(indexer.Index(path).reused)
            self.assertEqual(len(self.calls), 2)
            self.assertEqual(self.calls[0]["requests"][0]["content"]["parts"][0]["text"],
                             "title: Signals | text: The status indicator is purple.")
            with patch("rag.database", return_value=index):
                self.assertEqual(rag.answer("What color is the status indicator?"),
                                 {"answer": rows[0][1], "sources": [7]})
            query = self.calls[2]["requests"][0]["content"]["parts"][0]["text"]
            self.assertTrue(query.startswith("task: question answering | query: "))
            payload = json.loads(self.calls[3]["contents"][0]["parts"][0]["text"])
            self.assertEqual(payload["passages"][0]["evidence"], rows[0][1])

    def test_missing_key_never_calls_cloud_or_ollama(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            with self.assertRaisesRegex(RuntimeError, "GEMINI_API_KEY"):
                models.embed(["test"])
        self.post.assert_not_called()

    def test_no_secret_in_error(self):
        self.post.side_effect = None
        self.post.return_value = httpx.Response(403, text="dummy-test-value")
        with self.assertRaisesRegex(RuntimeError, "403") as error:
            models.embed(["test"])
        self.assertNotIn("dummy-test-value", str(error.exception))

    def test_invalid_vectors(self):
        self.post.side_effect = None
        self.post.return_value = httpx.Response(200, json={"embeddings": [{"values": [1.]}]})
        with self.assertRaisesRegex(RuntimeError, "768"):
            models.embed(["test"])

    def test_invalid_choice_cannot_invent_text(self):
        self.post.side_effect = None
        self.post.return_value = httpx.Response(200, json={"candidates": [
            {"content": {"parts": [{"text": '{"id":99}'}]}}
        ]})
        self.assertIsNone(rag.select("Question", [{"heading": "Title", "span": "Sample."}]))


if __name__ == "__main__":
    unittest.main()
