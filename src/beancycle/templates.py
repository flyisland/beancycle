"""Parsing helpers for cycle definition transaction templates."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import cast

from beancount.core.data import Transaction
from beancount.parser import parser

from beancycle.errors import BeanCycleError

TRANSACTION_START_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\s+([*!])(?=\s)")
DIRECTIVE_START_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\s+\S")


@dataclass(frozen=True)
class Template:
    """A recurring transaction template and its original text block."""

    index: int
    start: int
    end: int
    start_line: int
    text: str
    transaction: Transaction
    freq: str
    day: str | None

    @property
    def date(self) -> date:
        """Return the template transaction date."""
        return self.transaction.date

    @property
    def payee(self) -> str:
        """Return the transaction payee or an empty string."""
        return self.transaction.payee or ""

    @property
    def narration(self) -> str:
        """Return the transaction narration."""
        return self.transaction.narration or ""


def parse_templates(content: str, source_name: str = "cycle_def.bean") -> list[Template]:
    """Parse cycle definition content into recurring transaction templates."""
    blocks = _transaction_blocks(content)
    templates: list[Template] = []
    for index, (start, end) in enumerate(blocks):
        text = content[start:end]
        start_line = content.count("\n", 0, start) + 1
        transaction = _parse_single_transaction(
            text,
            source_name,
            start_line=start_line,
        )
        freq_value = transaction.meta.get("freq")
        if not isinstance(freq_value, str):
            raise BeanCycleError(
                f"Template dated {transaction.date} is missing string metadata freq."
            )
        day_value = transaction.meta.get("day")
        if day_value is not None and not isinstance(day_value, str):
            raise BeanCycleError(f"Template dated {transaction.date} has non-string metadata day.")
        templates.append(
            Template(
                index=index,
                start=start,
                end=end,
                start_line=start_line,
                text=text,
                transaction=transaction,
                freq=freq_value,
                day=day_value,
            )
        )
    return templates


def replace_block_date(block: str, new_date: date) -> str:
    """Return a transaction block with only the first-line date replaced."""
    return TRANSACTION_START_RE.sub(new_date.isoformat() + r" \2", block, count=1)


def replace_template_dates(content: str, replacements: dict[int, date]) -> str:
    """Replace template transaction dates by template index."""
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


def _transaction_blocks(content: str) -> list[tuple[int, int]]:
    lines = content.splitlines(keepends=True)
    offsets: list[int] = []
    offset = 0
    for line in lines:
        offsets.append(offset)
        offset += len(line)

    start_indexes = [
        index for index, line in enumerate(lines) if TRANSACTION_START_RE.match(line) is not None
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


def _parse_single_transaction(text: str, source_name: str, *, start_line: int) -> Transaction:
    entries, errors, _options = parser.parse_string(text, source_name)
    if errors:
        messages = "\n".join(_format_parse_error(error, start_line) for error in errors)
        raise BeanCycleError(f"Cannot parse template transaction:\n{messages}")
    transactions = [entry for entry in entries if isinstance(entry, Transaction)]
    if len(transactions) != 1:
        raise BeanCycleError("Each cycle definition block must contain exactly one transaction.")
    return transactions[0]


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
