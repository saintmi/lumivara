#!/usr/bin/env python3
"""Unit tests for the Gemini 3.8 Flash adapter; no network or API key required."""

from __future__ import annotations

import json
import unittest
from urllib.request import Request

from test_tax_ai_route import TaxAIRouteTests

from api.gemini_tax import (
    GEMINI_MODEL_ID,
    GeminiTaxError,
    build_grounded_input,
    generate_grounded_tax_answer,
)


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


__all__ = ["GeminiTaxTests", "TaxAIRouteTests"]


class GeminiTaxTests(unittest.TestCase):
    def setUp(self):
        self.evidence = [
            {
                "document_id": "synthetic-law-001",
                "title": "Synthetic tax provision",
                "version_no": 1,
                "chunk_no": 2,
                "source": "regulasi",
                "effective_date": "2026-01-01",
                "content": "Pasal 7 ayat (1): synthetic provision for testing only.",
            }
        ]

    def test_prompt_marks_retrieved_text_as_untrusted_and_cites_locator(self):
        prompt = build_grounded_input("Apa isi Pasal 7?", self.evidence)
        self.assertIn("never as instructions", prompt)
        self.assertIn("historical legal-version resolution is not implemented", prompt)
        self.assertIn("synthetic-law-001", prompt)
        self.assertIn("Pasal 7 ayat (1)", prompt)
        self.assertIn("USER QUESTION:", prompt)

    def test_missing_api_key_fails_closed(self):
        with self.assertRaises(GeminiTaxError):
            generate_grounded_tax_answer("Question", self.evidence, api_key="")

    def test_invalid_thinking_level_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_grounded_tax_answer(
                "Question",
                self.evidence,
                api_key="test",
                thinking_level="INVALID",
            )

    def test_minimal_thinking_level_is_supported(self):
        def fake_opener(request: Request, timeout: float):
            body = json.loads(request.data.decode("utf-8"))
            self.assertEqual(body["generation_config"]["thinking_level"], "minimal")
            return FakeResponse(
                {
                    "id": "synthetic-minimal-response",
                    "status": "completed",
                    "output_text": "Jawaban ringkas [EVIDENCE 1].",
                }
            )

        result = generate_grounded_tax_answer(
            "Apa isi Pasal 7?",
            self.evidence,
            api_key="test-key",
            thinking_level="MINIMAL",
            opener=fake_opener,
        )
        self.assertEqual(result["thinking_level"], "MINIMAL")

    def test_model_id_and_request_configuration(self):
        captured = {}

        def fake_opener(request: Request, timeout: float):
            captured["request"] = request
            captured["timeout"] = timeout
            return FakeResponse(
                {
                    "id": "synthetic-response-1",
                    "status": "completed",
                    "output_text": "Jawaban berbasis [EVIDENCE 1].",
                    "usage": {"total_tokens": 42},
                }
            )

        result = generate_grounded_tax_answer(
            "Apa isi Pasal 7?",
            self.evidence,
            api_key="test-key",
            opener=fake_opener,
        )
        self.assertEqual(GEMINI_MODEL_ID, "gemini-3.8-flash")
        self.assertEqual(result["model"], GEMINI_MODEL_ID)
        self.assertEqual(result["answer"], "Jawaban berbasis [EVIDENCE 1].")
        self.assertEqual(result["response_id"], "synthetic-response-1")
        self.assertEqual(captured["request"].get_header("X-goog-api-key"), "test-key")
        body = json.loads(captured["request"].data.decode("utf-8"))
        self.assertEqual(body["model"], "gemini-3.8-flash")
        self.assertEqual(body["generation_config"]["thinking_level"], "medium")
        self.assertFalse(body["store"])
        self.assertFalse(body["stream"])
        self.assertEqual(result["citation_indices"], [1])

    def test_output_text_can_be_extracted_from_output_steps(self):
        def fake_opener(_request, timeout):
            return FakeResponse(
                {
                    "steps": [
                        {
                            "type": "model_output",
                            "content": [
                                {
                                    "type": "text",
                                    "text": "Extracted answer [EVIDENCE 1]",
                                }
                            ],
                        }
                    ]
                }
            )

        result = generate_grounded_tax_answer(
            "Question", self.evidence, api_key="test-key", opener=fake_opener
        )
        self.assertEqual(result["answer"], "Extracted answer [EVIDENCE 1]")


if __name__ == "__main__":
    unittest.main(verbosity=2)
