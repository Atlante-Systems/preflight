"""Shared text formatting for human-readable reports."""

from __future__ import annotations

SEVERITY_ROWS = ("CRITICAL", "WARNING", "INFO", "OK")


def clean_cell(value: object) -> str:
    """Keep text safe for Markdown tables and single report lines."""
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")
