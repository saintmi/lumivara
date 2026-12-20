# ruff: noqa: I001

"""Fail-closed registry for official, workflow-specific Indonesian tax fixtures.

This module intentionally does not contain synthetic Coretax templates or an
exporter. A workflow becomes exportable only after its official fixture has
been installed, hashed, and approved by a tax practitioner.
"""

import hashlib
from pathlib import Path
from urllib.parse import urlparse

import frappe

OFFICIAL_HOST_SUFFIXES = (".pajak.go.id",)
REQUIRED_FIELDS = {
    "source_url",
    "retrieved_on",
    "schema_version",
    "fixture_path",
    "sha256",
    "approved_by",
    "practitioner_approved",
}


class OfficialTaxFormatUnavailable(frappe.ValidationError):
    """Raised when no verified official format exists for a tax workflow."""


def _fail(message):
    frappe.throw(frappe._(message), OfficialTaxFormatUnavailable)


def _is_official_source(url):
    parsed = urlparse(url or "")
    hostname = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and (
        hostname == "pajak.go.id"
        or any(hostname.endswith(suffix) for suffix in OFFICIAL_HOST_SUFFIXES)
    )


def get_verified_official_format(workflow, schema_version):
    """Return verified fixture metadata or fail closed.

    Configuration shape:
      frappe.conf.lumivara_tax_official_formats = {
        "VAT Output": {
          "2026.12": {
            "source_url": "https://...pajak.go.id/...",
            "retrieved_on": "2026-12-20",
            "schema_version": "2026.12",
            "fixture_path": "official-fixture.xlsx",
            "sha256": "<64 lowercase hex chars>",
            "approved_by": "tax.practitioner@example.test",
            "practitioner_approved": True
          }
        }
      }

    The file is read only from the current site's private/files directory.
    This function verifies provenance and bytes; it does not interpret or
    generate a DJP/Coretax document.
    """
    configured = frappe.conf.get("lumivara_tax_official_formats") or {}
    workflow_formats = configured.get(workflow) or {}
    record = workflow_formats.get(schema_version)

    if not isinstance(record, dict) or not REQUIRED_FIELDS.issubset(record):
        _fail("No complete official tax format is registered for this workflow and schema version.")

    if record.get("schema_version") != schema_version:
        _fail("The registered tax fixture schema version does not match the requested version.")

    if not _is_official_source(record.get("source_url")):
        _fail(
            "The registered tax fixture must cite an HTTPS source on an official pajak.go.id domain."
        )

    if not record.get("practitioner_approved") or not str(record.get("approved_by") or "").strip():
        _fail("A tax practitioner must approve the official fixture before export is enabled.")

    expected_hash = str(record.get("sha256") or "").lower()
    if len(expected_hash) != 64 or any(char not in "0123456789abcdef" for char in expected_hash):
        _fail("The official tax fixture must have a valid SHA-256 checksum.")

    relative_path = Path(str(record.get("fixture_path") or ""))
    if relative_path.is_absolute() or ".." in relative_path.parts:
        _fail(
            "The official tax fixture path must be relative to the site's private files directory."
        )

    private_root = Path(frappe.get_site_path("private", "files")).resolve()
    fixture_path = (private_root / relative_path).resolve()
    if private_root not in fixture_path.parents or not fixture_path.is_file():
        _fail("The registered official tax fixture is missing from private files.")

    actual_hash = hashlib.sha256(fixture_path.read_bytes()).hexdigest()
    if actual_hash != expected_hash:
        _fail("The official tax fixture checksum does not match the registered SHA-256.")

    return {
        "workflow": workflow,
        "schema_version": schema_version,
        "source_url": record["source_url"],
        "retrieved_on": record["retrieved_on"],
        "fixture_path": str(fixture_path),
        "sha256": actual_hash,
        "approved_by": record["approved_by"],
    }
