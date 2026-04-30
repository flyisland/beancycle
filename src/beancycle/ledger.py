"""Beancount parser and loader integration."""

from __future__ import annotations

from pathlib import Path

from beancount.core.data import Transaction
from beancount.loader import load_file
from beancount.parser import parser

from beancycle.cycle_file import ManagedTransaction
from beancycle.errors import BeanCycleError


def validate_ledger(path: Path) -> None:
    """Load and validate a complete beancount ledger."""
    _entries, errors, _options = load_file(str(path))
    if errors:
        first = errors[0]
        raise BeanCycleError(f"Beancount validation failed for {path}: {first}")


def load_transactions(path: Path) -> list[ManagedTransaction]:
    """Load all transactions from a complete beancount ledger."""
    entries, _errors, _options = load_file(str(path))
    return [
        ManagedTransaction(
            transaction=entry,
            source=_entry_source(entry, path),
            line=_entry_line(entry),
        )
        for entry in entries
        if isinstance(entry, Transaction)
    ]


def validate_fragment(content: str, source_name: str) -> None:
    """Parse a beancount fragment and raise a user-facing error on failure."""
    _entries, errors, _options = parser.parse_string(content, source_name)
    if errors:
        first = errors[0]
        raise BeanCycleError(
            f"Generated beancount fragment is invalid in {source_name}: {first.message}"
        )


def _entry_source(entry: Transaction, fallback: Path) -> str:
    filename = entry.meta.get("filename")
    if isinstance(filename, str):
        return _display_path(Path(filename))
    return _display_path(fallback)


def _display_path(path: Path) -> str:
    try:
        relative = path.resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        return str(path)
    return f"./{relative.as_posix()}"


def _entry_line(entry: Transaction) -> int:
    line = entry.meta.get("lineno")
    if isinstance(line, int):
        return line
    return 1
