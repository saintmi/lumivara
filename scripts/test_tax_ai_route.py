#!/usr/bin/env python3
"""Route-level tests for consent and public-source-only Gemini processing."""

from __future__ import annotations

import unittest
from datetime import date
from unittest.mock import patch

from fastapi import HTTPException

from api import main


class FakeResult:
    def __init__(self, rows=None):
        self.rows = rows or []

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, rows):
        self.rows = rows

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, query, _params=None):
        if "knowledge.search_documents" in query:
            return FakeResult(self.rows)
        return FakeResult()


class TaxAIRouteTests(unittest.TestCase):
    def setUp(self):
        self.request = main.TaxQuestionRequest(
            question="Bagaimana ketentuan pajak untuk skenario sintetis ini?",
            allow_external_processing=True,
            data_is_synthetic_or_anonymized=True,
        )
        self.claims = {"sub": "synthetic-test-user"}
        self.regulation = {
            "document_id": "00000000-0000-0000-0000-000000000001",
            "title": "Synthetic public regulation",
            "version_no": 1,
            "chunk_no": 1,
            "source": "regulasi",
            "effective_date": date(2026, 1, 1),
            "content": "Synthetic provision; not real tax law.",
        }
        self.internal_sop = {
            **self.regulation,
            "document_id": "00000000-0000-0000-0000-000000000002",
            "title": "Internal confidential SOP",
            "source": "SOP",
            "content": "Confidential internal text must not leave Lumivara.",
        }

    def _patch_identity_and_db(self, rows):
        return (
            patch.object(main, "current_user", return_value={"subject": "synthetic-test-user"}),
            patch.object(
                main,
                "_division_connection",
                return_value=("postgresql://synthetic", "lumivara_supplier_alkes_runtime", "test"),
            ),
            patch.object(main.psycopg, "connect", return_value=FakeConnection(rows)),
        )

    def test_external_processing_requires_explicit_consent(self):
        request = main.TaxQuestionRequest(
            question="Skenario pajak sintetis untuk pengujian?",
            allow_external_processing=False,
            data_is_synthetic_or_anonymized=True,
        )
        with patch.object(main, "current_user", return_value={"subject": "synthetic-test-user"}):
            with patch.object(main.psycopg, "connect") as connect:
                with self.assertRaises(HTTPException) as raised:
                    main.ask_tax_intelligence("supplier_alkes", request, self.claims)
        self.assertEqual(raised.exception.status_code, 422)
        connect.assert_not_called()

    def test_historical_tax_period_abstains_before_retrieval_and_gemini(self):
        request = main.TaxQuestionRequest(
            question="Bagaimana PPh Badan untuk Tahun Pajak 2025?",
            allow_external_processing=True,
            data_is_synthetic_or_anonymized=True,
        )
        with (
            patch.object(main, "current_user", return_value={"subject": "synthetic-test-user"}),
            patch.object(main.psycopg, "connect") as connect,
            patch.object(main, "generate_grounded_tax_answer") as generate,
        ):
            result = main.ask_tax_intelligence("supplier_alkes", request, self.claims)
        self.assertEqual(result["status"], "unsupported_historical_period")
        connect.assert_not_called()
        generate.assert_not_called()

    def test_law_year_is_not_mistaken_for_historical_tax_period(self):
        self.assertFalse(
            main._mentions_historical_tax_period(
                "Apa perubahan UU 7 Tahun 2021?", current_year=2026
            )
        )
        self.assertTrue(
            main._mentions_historical_tax_period(
                "Hitung PPh untuk Masa Pajak Desember 2025?", current_year=2026
            )
        )

    def test_no_public_regulation_means_no_gemini_call(self):
        patches = self._patch_identity_and_db([self.internal_sop])
        with (
            patches[0],
            patches[1],
            patches[2],
            patch.object(main, "generate_grounded_tax_answer") as generate,
        ):
            result = main.ask_tax_intelligence("supplier_alkes", self.request, self.claims)
        self.assertEqual(result["status"], "insufficient_evidence")
        generate.assert_not_called()

    def test_only_public_regulations_are_sent_to_gemini(self):
        patches = self._patch_identity_and_db([self.regulation, self.internal_sop])
        generated = {
            "model": "gemini-3.8-flash",
            "thinking_level": "MEDIUM",
            "answer": "Jawaban sintetis [EVIDENCE 1].",
            "citation_indices": [1],
            "response_id": "synthetic-response",
            "usage": {"total_tokens": 10},
        }
        with (
            patches[0],
            patches[1],
            patches[2],
            patch.object(main, "generate_grounded_tax_answer", return_value=generated) as generate,
        ):
            result = main.ask_tax_intelligence("supplier_alkes", self.request, self.claims)
        evidence = generate.call_args.args[1]
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0]["source"], "regulasi")
        self.assertEqual(result["model"], "gemini-3.8-flash")
        self.assertEqual(len(result["citations"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
