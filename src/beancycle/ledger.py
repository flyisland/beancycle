"""Beancount parser and loader integration."""

from __future__ import annotations

from pathlib import Path

from beancount.loader import load_file
from beancount.parser import parser

from beancycle.errors import BeanCycleError


def validate_ledger(path: Path) -> None:
    """Load and validate a complete beancount ledger."""
    _entries, errors, _options = load_file(str(path))
    if errors:
        first = errors[0]
        raise BeanCycleError(f"Beancount validation failed for {path}: {first}")


def validate_fragment(content: str, source_name: str) -> None:
    """Parse a beancount fragment and raise a user-facing error on failure."""
    _entries, errors, _options = parser.parse_string(content, source_name)
    if errors:
        first = errors[0]
        raise BeanCycleError(
            f"Generated beancount fragment is invalid in {source_name}: {first.message}"
        )
