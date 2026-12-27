"""Backward-compatible entry point for the single Odoo outbox worker."""

from __future__ import annotations

import sys

from scripts.odoo_outbox_worker import main


if __name__ == "__main__":
    sys.exit(main())
