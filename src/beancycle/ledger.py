"""Beancount parser and loader integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from beancount.core.data import Balance, Transaction
from beancount.loader import load_file, load_string  # pyright: ignore[reportUnknownVariableType]
from beancount.ops import validation
from beancount.parser import parser

from beancycle.cycle_file import ManagedEntry
from beancycle.entries import SupportedEntry, supported_entries
from beancycle.errors import BeanCycleError

LoadString = Callable[[str], tuple[list[Any], list[Any], Any]]
ValidateEntries = Callable[[list[Any], Any], list[Any]]


@dataclass(frozen=True)
class GeneratedEntry:
    """Generated beancount text with its source template location."""

    content: str
    source: str
    line: int


def validate_ledger(path: Path) -> None:
    """Load and validate a complete beancount ledger."""
    _entries, errors, _options = load_file(str(path))
    if errors:
        raise BeanCycleError(
            f"Beancount validation failed for {path}:\n{_format_beancount_errors(errors)}"
        )


def validate_generated_entries(path: Path, generated: list[GeneratedEntry]) -> None:
    """Validate generated entries in the context of a complete beancount ledger."""
    entries, errors, options = load_file(str(path))
    if errors:
        raise BeanCycleError(
            f"Beancount validation failed for {path}:\n{_format_beancount_errors(errors)}"
        )

    content = "\n\n".join(item.content.rstrip() for item in generated) + "\n"
    load_generated = cast(LoadString, load_string)
    generated_entries, generated_errors, _generated_options = load_generated(content)
    meaningful_errors = [
        error
        for error in generated_errors
        if "Invalid reference to unknown account" not in str(error)
    ]
    if meaningful_errors:
        raise BeanCycleError(
            "Generated beancount entries are invalid in "
            f"generated cycle entries:\n{_format_beancount_errors(meaningful_errors)}"
        )

    generated_entries = _with_generated_sources(generated_entries, generated)
    validation_module = cast(Any, validation)
    validate_entries = cast(ValidateEntries, validation_module.validate)
    validation_errors = validate_entries([*entries, *generated_entries], options)
    if validation_errors:
        raise BeanCycleError(
            "Generated beancount entries are invalid against "
            f"{path}:\n{_format_beancount_errors(validation_errors)}"
        )


def load_entries(path: Path) -> list[ManagedEntry]:
    """Load all supported entries from a complete beancount ledger."""
    entries, errors, _options = load_file(str(path))
    if errors:
        raise BeanCycleError(
            f"Beancount validation failed for {path}:\n{_format_beancount_errors(errors)}"
        )
    return [
        ManagedEntry(
            entry=entry,
            source=_entry_source(entry, path),
            line=_entry_line(entry),
        )
        for entry in supported_entries(entries)
    ]


load_transactions = load_entries


def validate_fragment(content: str, source_name: str) -> None:
    """Parse a beancount fragment and raise a user-facing error on failure."""
    _entries, errors, _options = parser.parse_string(content, source_name)
    if errors:
        first = errors[0]
        raise BeanCycleError(
            f"Generated beancount fragment is invalid in {source_name}: {first.message}"
        )


def _entry_source(entry: SupportedEntry, fallback: Path) -> str:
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


def _entry_line(entry: SupportedEntry) -> int:
    line = entry.meta.get("lineno")
    if isinstance(line, int):
        return line
    return 1


def _format_beancount_errors(errors: list[Any]) -> str:
    return "\n".join(f"- {_format_beancount_error(error)}" for error in errors)


def _format_beancount_error(error: object) -> str:
    source = getattr(error, "source", None)
    message = getattr(error, "message", str(error))
    if isinstance(source, dict):
        source_values = cast(dict[str, object], source)
        filename = source_values.get("filename")
        line = source_values.get("lineno")
        if isinstance(filename, str) and isinstance(line, int):
            return f"{_display_path(Path(filename))}:{line} - {message}"
    return str(message)


def _with_generated_sources(entries: list[Any], sources: list[GeneratedEntry]) -> list[Any]:
    source_by_entry = iter(sources)
    updated: list[Any] = []
    for entry in entries:
        if isinstance(entry, (Transaction, Balance)):
            source = next(source_by_entry)
            updated.append(_with_generated_source(entry, source))
        else:
            updated.append(entry)
    return updated


def _with_generated_source(entry: SupportedEntry, source: GeneratedEntry) -> SupportedEntry:
    if isinstance(entry, Transaction):
        return _with_transaction_source(entry, source)
    return _with_simple_entry_source(entry, source)


def _with_transaction_source(transaction: Transaction, source: GeneratedEntry) -> Transaction:
    original_line = transaction.meta.get("lineno")
    if not isinstance(original_line, int):
        original_line = 1

    meta = dict(transaction.meta)
    meta["filename"] = source.source
    meta["lineno"] = source.line
    postings = [
        posting._replace(meta=_with_posting_source(posting.meta, source, original_line))
        for posting in transaction.postings
    ]
    return transaction._replace(meta=meta, postings=postings)


def _with_simple_entry_source(entry: Balance, source: GeneratedEntry) -> Balance:
    meta = dict(entry.meta)
    meta["filename"] = source.source
    meta["lineno"] = source.line
    return entry._replace(meta=meta)


def _with_posting_source(
    meta: dict[str, Any] | None,
    source: GeneratedEntry,
    original_entry_line: int,
) -> dict[str, Any] | None:
    if meta is None:
        return meta
    updated = dict(meta)
    posting_line = updated.get("lineno")
    updated["filename"] = source.source
    if isinstance(posting_line, int):
        updated["lineno"] = source.line + posting_line - original_entry_line
    return updated
