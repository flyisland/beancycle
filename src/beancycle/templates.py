"""Parsing helpers for cycle definition entry templates."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import cast

from beancount.core.data import Balance, Transaction
from beancount.parser import parser

from beancycle.entries import EntryIdentity, SupportedEntry, entry_identity, supported_entries
from beancycle.errors import BeanCycleError

ENTRY_START_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\s+(?:[*!](?=\s)|balance(?=\s))")
DIRECTIVE_START_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\s+\S")
ENTRY_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")


@dataclass(frozen=True)
class Template:
    """A recurring entry template and its original text block."""

    index: int
    start: int
    end: int
    start_line: int
    text: str
    entry: SupportedEntry
    freq: str
    day: str | None
    identity: EntryIdentity

    @property
    def date(self) -> date:
        """Return the template entry date."""
        return self.entry.date

    @property
    def payee(self) -> str:
        """Return the transaction payee or an empty string."""
        if isinstance(self.entry, Transaction):
            return self.entry.payee or ""
        return ""

    @property
    def narration(self) -> str:
        """Return the transaction narration."""
        if isinstance(self.entry, Transaction):
            return self.entry.narration or ""
        return ""


def parse_templates(content: str, source_name: str = "cycle_def.bean") -> list[Template]:
    """Parse cycle definition content into recurring entry templates."""
    blocks = _entry_blocks(content)
    templates: list[Template] = []
    for index, (start, end) in enumerate(blocks):
        text = content[start:end]
        start_line = content.count("\n", 0, start) + 1
        entry = _parse_single_entry(
            text,
            source_name,
            start_line=start_line,
        )
        freq_value = entry.meta.get("freq")
        if not isinstance(freq_value, str):
            raise BeanCycleError(
                f"Template entry dated {entry.date} is missing string metadata freq."
            )
        day_value = entry.meta.get("day")
        if day_value is not None and not isinstance(day_value, str):
            raise BeanCycleError(f"Template entry dated {entry.date} has non-string metadata day.")
        if isinstance(entry, Balance) and not entry.amount.currency:
            raise BeanCycleError(
                f"Balance template dated {entry.date} is missing a balance currency."
            )
        templates.append(
            Template(
                index=index,
                start=start,
                end=end,
                start_line=start_line,
                text=text,
                entry=entry,
                freq=freq_value,
                day=day_value,
                identity=entry_identity(entry),
            )
        )
    return templates


def replace_block_date(block: str, new_date: date) -> str:
    """Return an entry block with only the first-line date replaced."""
    return ENTRY_DATE_RE.sub(new_date.isoformat(), block, count=1)


def replace_template_dates(content: str, replacements: dict[int, date]) -> str:
    """Replace template entry dates by template index."""
    templates = parse_templates(content)
    pieces: list[str] = []
    cursor = 0
    for template in templates:
        pieces.append(content[cursor : template.start])
        block = content[template.start : template.end]
        if template.index in replacements:
            block = replace_block_date(block, replacements[template.index])
        pieces.append(block)
        cursor = template.end
    pieces.append(content[cursor:])
    return "".join(pieces)


def _entry_blocks(content: str) -> list[tuple[int, int]]:
    lines = content.splitlines(keepends=True)
    offsets: list[int] = []
    offset = 0
    for line in lines:
        offsets.append(offset)
        offset += len(line)

    start_indexes = [
        index for index, line in enumerate(lines) if ENTRY_START_RE.match(line) is not None
    ]
    blocks: list[tuple[int, int]] = []
    for start_index in start_indexes:
        start = offsets[start_index]
        end = len(content)
        for candidate_index, line in enumerate(lines):
            if candidate_index <= start_index:
                continue
            if DIRECTIVE_START_RE.match(line) is not None:
                end = offsets[candidate_index]
                break
        blocks.append((start, end))
    return blocks


def _parse_single_entry(text: str, source_name: str, *, start_line: int) -> SupportedEntry:
    entries, errors, _options = parser.parse_string(text, source_name)
    if errors:
        messages = "\n".join(_format_parse_error(error, start_line) for error in errors)
        raise BeanCycleError(f"Cannot parse template entry:\n{messages}")
    supported = supported_entries(entries)
    if len(supported) != 1:
        raise BeanCycleError(
            "Each cycle definition block must contain exactly one transaction or balance."
        )
    return supported[0]


def _format_parse_error(error: object, start_line: int) -> str:
    source = getattr(error, "source", None)
    message = getattr(error, "message", str(error))
    if isinstance(source, dict):
        source_values = cast(dict[str, object], source)
        filename = source_values.get("filename")
        line = source_values.get("lineno")
        if isinstance(filename, str) and isinstance(line, int):
            return f"- {filename}:{start_line + line - 1} - {message}"
    return f"- {message}"
