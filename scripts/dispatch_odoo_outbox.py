# ruff: noqa: I001
"""Backward-compatible entry point for the single Odoo outbox worker."""

from scripts.odoo_outbox_worker import main


if __name__ == "__main__":
    raise SystemExit(main())
