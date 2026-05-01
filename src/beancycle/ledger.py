"""Beancount parser and loader integration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from beancount.loader import _load, load_file  # pyright: ignore[reportPrivateUsage]
from beancount.parser import parser

from beancycle.cycle_file import ManagedEntry
from beancycle.entries import SupportedEntry, supported_entries
from beancycle.errors import BeanCycleError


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
    _entries, errors, _options = load_file(str(path))
    if errors:
        raise BeanCycleError(
            f"Beancount validation failed for {path}:\n{_format_beancount_errors(errors)}"
        )

    content = "\n\n".join(item.content.rstrip() for item in generated) + "\n"
    _generated_entries, generated_errors, _generated_options = _load(
        [(str(path.resolve()), True), (content, False)],
        None,
        None,
        None,
    )
    if generated_errors:
        remapped_errors = _with_generated_error_sources(generated_errors, generated)
        raise BeanCycleError(
            "Generated beancount entries are invalid against "
            f"{path}:\n{_format_beancount_errors(remapped_errors)}"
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


def _with_generated_error_sources(
    errors: list[Any],
    sources: list[GeneratedEntry],
) -> list[Any]:
    return [_with_generated_error_source(error, sources) for error in errors]


def _with_generated_error_source(error: Any, sources: list[GeneratedEntry]) -> Any:
    source = getattr(error, "source", None)
    if not isinstance(source, dict):
        return error

    source_values = cast(dict[str, object], source)
    filename = source_values.get("filename")
    line = source_values.get("lineno")
    if filename != "<string>" or not isinstance(line, int):
        return error

    generated_source = _generated_source_for_line(line, sources)
    if generated_source is None:
        return error

    entry, entry_start_line = generated_source
    updated_source = dict(source_values)
    updated_source["filename"] = entry.source
    updated_source["lineno"] = entry.line + line - entry_start_line
    if hasattr(error, "_replace"):
        return error._replace(source=updated_source)
    return error


def _generated_source_for_line(
    line: int,
    sources: list[GeneratedEntry],
) -> tuple[GeneratedEntry, int] | None:
    entry_start_line = 1
    for source in sources:
        line_count = source.content.rstrip().count("\n") + 1
        if entry_start_line <= line < entry_start_line + line_count:
            return source, entry_start_line
        entry_start_line += line_count + 1
    return None
