"""Validation and updates for the managed cycle.bean block."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from beancount.core.data import Transaction
from beancount.parser import parser

from beancycle.errors import BeanCycleError
from beancycle.schedule import period_key

PUSHTAG = "pushtag #beancycle"
POPTAG = "poptag #beancycle"


@dataclass(frozen=True)
class ManagedBlock:
    """Location of the single managed BeanCycle block in cycle.bean."""

    push_start: int
    push_end: int
    pop_start: int
    pop_end: int


@dataclass(frozen=True)
class ManagedTransaction:
    """A parsed existing transaction with its source location."""

    transaction: Transaction
    source: str
    line: int


@dataclass(frozen=True)
class DuplicateCandidate:
    """A generated transaction candidate with schedule and source location."""

    transaction_date: date
    freq: str
    payee: str
    narration: str
    anchor: date
    source: str
    line: int


def find_managed_block(content: str) -> ManagedBlock:
    """Find and validate the one managed ``#beancycle`` block."""
    lines = content.splitlines(keepends=True)
    offset = 0
    push: tuple[int, int] | None = None
    pop: tuple[int, int] | None = None
    inside = False
    for line in lines:
        stripped = line.strip()
        start = offset
        end = offset + len(line)
        offset = end
        if stripped == PUSHTAG:
            if push is not None:
                raise BeanCycleError(
                    "cycle.bean must contain exactly one pushtag #beancycle block."
                )
            if inside:
                raise BeanCycleError("Nested #beancycle managed blocks are not allowed.")
            push = (start, end)
            inside = True
        elif stripped == POPTAG:
            if pop is not None:
                raise BeanCycleError("cycle.bean must contain exactly one poptag #beancycle block.")
            if not inside:
                raise BeanCycleError("cycle.bean has poptag #beancycle before pushtag #beancycle.")
            pop = (start, end)
            inside = False
    if push is None and pop is None:
        raise BeanCycleError("cycle.bean must contain a pushtag/poptag #beancycle managed block.")
    if push is None:
        raise BeanCycleError("cycle.bean has poptag #beancycle but no pushtag #beancycle.")
    if pop is None:
        raise BeanCycleError("cycle.bean has pushtag #beancycle but no poptag #beancycle.")
    if push[0] > pop[0]:
        raise BeanCycleError("cycle.bean has an invalid #beancycle block order.")
    return ManagedBlock(push_start=push[0], push_end=push[1], pop_start=pop[0], pop_end=pop[1])


def append_transaction(content: str, transaction_text: str) -> str:
    """Append generated transaction text immediately before the managed poptag."""
    block = find_managed_block(content)
    insertion = transaction_text
    if not insertion.endswith("\n"):
        insertion += "\n"
    if block.pop_start > 0 and not content[: block.pop_start].endswith("\n\n"):
        insertion = "\n" + insertion
    if not insertion.endswith("\n\n"):
        insertion += "\n"
    return content[: block.pop_start] + insertion + content[block.pop_start :]


def managed_transactions(content: str, source_name: str = "cycle.bean") -> list[ManagedTransaction]:
    """Parse transactions inside the managed block."""
    block = find_managed_block(content)
    managed_text = content[block.push_end : block.pop_start]
    entries, errors, _options = parser.parse_string(managed_text, "cycle.bean managed block")
    if errors:
        first = errors[0]
        raise BeanCycleError(f"Cannot parse existing cycle.bean managed block: {first.message}")
    line_offset = content.count("\n", 0, block.push_end)
    return [
        ManagedTransaction(
            transaction=entry,
            source=source_name,
            line=line_offset + _entry_line(entry),
        )
        for entry in entries
        if isinstance(entry, Transaction)
    ]


def check_duplicates(
    existing: list[ManagedTransaction],
    candidates: list[DuplicateCandidate],
    schedules: list[DuplicateCandidate],
) -> None:
    """Check duplicate recurring transactions by period, payee, and narration."""
    check_existing_duplicates(existing, schedules)
    check_generated_duplicates(existing, candidates)


def check_existing_duplicates(
    existing: list[ManagedTransaction],
    schedules: list[DuplicateCandidate],
) -> None:
    """Check existing ledger transactions for duplicate recurring periods."""
    existing_by_period: dict[
        tuple[str, str, tuple[int, int, int] | tuple[int, int]], list[ManagedTransaction]
    ] = {}
    for existing_item in existing:
        value = existing_item.transaction
        for schedule in schedules:
            if (value.payee or "") != schedule.payee or value.narration != schedule.narration:
                continue
            key = (
                schedule.payee,
                schedule.narration,
                period_key(value.date, schedule.freq, schedule.anchor),
            )
            duplicates = existing_by_period.setdefault(key, [])
            duplicates.append(existing_item)
    duplicate_groups = [items for items in existing_by_period.values() if len(items) > 1]
    if duplicate_groups:
        raise BeanCycleError(
            "Duplicate existing transactions in ledger:\n"
            + "\n\n".join(_existing_transaction_group(items) for items in duplicate_groups)
        )


def check_generated_duplicates(
    existing: list[ManagedTransaction],
    candidates: list[DuplicateCandidate],
) -> None:
    """Check generated candidates against existing and other generated transactions."""
    for existing_item in existing:
        value = existing_item.transaction
        for candidate in candidates:
            if (value.payee or "") != candidate.payee or value.narration != candidate.narration:
                continue
            if period_key(
                candidate.transaction_date, candidate.freq, candidate.anchor
            ) == period_key(value.date, candidate.freq, candidate.anchor):
                header = _transaction_header(
                    candidate.transaction_date, candidate.payee, candidate.narration
                )
                raise BeanCycleError(
                    f"{existing_item.source}:{existing_item.line}: generated transaction for "
                    f"{_format_transaction_header(header)} "
                    "duplicates an existing ledger transaction "
                    f"(generated from {candidate.source}:{candidate.line})."
                )

    seen_candidates: set[tuple[str, str, tuple[int, int, int] | tuple[int, int]]] = set()
    for candidate in candidates:
        key = (
            candidate.payee,
            candidate.narration,
            period_key(candidate.transaction_date, candidate.freq, candidate.anchor),
        )
        if key in seen_candidates:
            header = _transaction_header(
                candidate.transaction_date, candidate.payee, candidate.narration
            )
            raise BeanCycleError(
                f"{candidate.source}:{candidate.line}: generated transactions contain duplicate "
                f"{_format_transaction_header(header)}."
            )
        seen_candidates.add(key)


def _existing_transaction_location(item: ManagedTransaction) -> str:
    value = item.transaction
    header = _transaction_header_with_flag(
        value.date,
        str(value.flag),
        value.payee or "",
        value.narration or "",
    )
    return f"{item.source}:{item.line} {header}"


def _existing_transaction_group(items: list[ManagedTransaction]) -> str:
    return "\n".join(_existing_transaction_location(item) for item in items)


def _format_transaction_header(header: str) -> str:
    return f"`{header}`"


def _transaction_header(transaction_date: date, payee: str, narration: str) -> str:
    return f'{transaction_date} ! "{_escape_string(payee)}" "{_escape_string(narration)}"'


def _transaction_header_with_flag(
    transaction_date: date,
    flag: str,
    payee: str,
    narration: str,
) -> str:
    return f'{transaction_date} {flag} "{_escape_string(payee)}" "{_escape_string(narration)}"'


def _escape_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _entry_line(entry: Transaction) -> int:
    line = entry.meta.get("lineno")
    if isinstance(line, int):
        return line
    return 1
