"""No secrets or network calls are needed for these tests."""
import json
import os
import unittest
from unittest.mock import patch

import app
import models
from free_mode import local_vector, public_keywords
from assess import QUESTIONS, matches
from rag import answer


class FreeModeTests(unittest.TestCase):
    def test_vectors_stay_local(self):
        with patch.object(models, "PROVIDER", "gemini_free"), patch("models._post") as post:
            values = models.embed(["sample words", "other words"])
            self.assertEqual(len(values[0]), 2048)
            self.assertEqual(values[0], local_vector("sample words"))
            self.assertNotEqual(values[0], values[1])
            post.assert_not_called()

    def test_google_key_precedence(self):
        with patch.object(models, "PROVIDER", "gemini_free"), patch.dict(os.environ, {
            "GOOGLE_API_KEY": "first", "GEMINI_API_KEY": "second"
        }):
            self.assertEqual(models.api_key(), "first")
            os.environ["GOOGLE_API_KEY"] = ""
            self.assertEqual(models.api_key(), "second")

    def test_cloud_documents_require_opt_in(self):
        with patch.object(models, "PROVIDER", "gemini"), patch.dict(os.environ, {
            "GOOGLE_API_KEY": "dummy", "ALLOW_CLOUD_DOCUMENTS": "no"
        }), patch("models._post") as post:
            with self.assertRaisesRegex(RuntimeError, "ALLOW_CLOUD_DOCUMENTS"):
                models.embed(["synthetic passage"])
            post.assert_not_called()

    def test_public_terms_cannot_inject_unrelated_words(self):
        demo = "Which colors are visible in a rainbow?"
        reply = {"candidates": [{"content": {"parts": [
            {"text": json.dumps({"keywords": ["colors", "rainbow", "unrelated"]})}
        ]}}]}
        with patch.object(models, "PROVIDER", "gemini_free"), patch(
                "models._gemini", return_value=reply) as send:
            self.assertEqual(public_keywords(demo), ["colors", "rainbow"])
            self.assertEqual(send.call_args.args[2]["contents"],
                             [{"role": "user", "parts": [{"text": demo}]}])

    def test_assessment_cannot_enable_public_keywords(self):
        with patch.object(app, "PROVIDER", "gemini_free"), patch("free_mode.public_keywords") as send:
            for q in QUESTIONS:
                self.assertIsNone(app.keywords_for(q.upper(), True))
            self.assertIsNone(app.keywords_for("Any private query", False))
            send.assert_not_called()

    @unittest.skipUnless(models.PROVIDER == "gemini_free", "Run with PROVIDER=gemini_free")
    def test_all_five_without_model_network(self):
        with patch("models._post", side_effect=AssertionError("No network for assessment")):
            for i, question in enumerate(QUESTIONS):
                self.assertTrue(matches(i, answer(question)))
