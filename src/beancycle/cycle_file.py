"""Validation and updates for the managed cycle.bean block."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from beancount.core.data import Transaction
from beancount.parser import parser

from beancycle.entries import (
    EntryIdentity,
    EntryKind,
    SupportedEntry,
    entry_identity,
    supported_entries,
)
from beancycle.errors import BeanCycleError
from beancycle.schedule import period_key

PUSHTAG = "pushtag #beancycle"
POPTAG = "poptag #beancycle"
type DuplicateKey = tuple[EntryIdentity, tuple[int, int, int] | tuple[int, int]]


@dataclass(frozen=True)
class ManagedBlock:
    """Location of the single managed BeanCycle block in cycle.bean."""

    push_start: int
    push_end: int
    pop_start: int
    pop_end: int


@dataclass(frozen=True)
class ManagedEntry:
    """A parsed existing supported entry with its source location."""

    entry: SupportedEntry
    source: str
    line: int


@dataclass(frozen=True)
class DuplicateCandidate:
    """A generated entry candidate with schedule and source location."""

    entry_date: date
    freq: str
    identity: EntryIdentity
    anchor: date
    source: str
    line: int


ManagedTransaction = ManagedEntry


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


def append_entry(content: str, entry_text: str) -> str:
    """Append generated entry text immediately before the managed poptag."""
    block = find_managed_block(content)
    insertion = entry_text
    if not insertion.endswith("\n"):
        insertion += "\n"
    if block.pop_start > 0 and not content[: block.pop_start].endswith("\n\n"):
        insertion = "\n" + insertion
    if not insertion.endswith("\n\n"):
        insertion += "\n"
    return content[: block.pop_start] + insertion + content[block.pop_start :]


append_transaction = append_entry


def managed_entries(content: str, source_name: str = "cycle.bean") -> list[ManagedEntry]:
    """Parse supported entries inside the managed block."""
    block = find_managed_block(content)
    managed_text = content[block.push_end : block.pop_start]
    entries, errors, _options = parser.parse_string(managed_text, "cycle.bean managed block")
    if errors:
        first = errors[0]
        raise BeanCycleError(f"Cannot parse existing cycle.bean managed block: {first.message}")
    line_offset = content.count("\n", 0, block.push_end)
    return [
        ManagedEntry(
            entry=entry,
            source=source_name,
            line=line_offset + _entry_line(entry),
        )
        for entry in supported_entries(entries)
    ]


managed_transactions = managed_entries


def check_duplicates(
    existing: list[ManagedEntry],
    candidates: list[DuplicateCandidate],
    schedules: list[DuplicateCandidate],
) -> None:
    """Check duplicate recurring entries by period and recurring identity."""
    check_existing_duplicates(existing, schedules)
    check_generated_duplicates(existing, candidates)


def check_existing_duplicates(
    existing: list[ManagedEntry],
    schedules: list[DuplicateCandidate],
) -> None:
    """Check existing ledger entries for duplicate recurring periods."""
    existing_by_period: dict[DuplicateKey, list[ManagedEntry]] = {}
    for existing_item in existing:
        value = existing_item.entry
        identity = entry_identity(value)
        for schedule in schedules:
            if identity != schedule.identity:
                continue
            key = (identity, period_key(value.date, schedule.freq, schedule.anchor))
            duplicates = existing_by_period.setdefault(key, [])
            duplicates.append(existing_item)
    duplicate_groups = [items for items in existing_by_period.values() if len(items) > 1]
    if duplicate_groups:
        raise BeanCycleError(
            "Duplicate existing entries in ledger:\n"
            + "\n\n".join(_existing_entry_group(items) for items in duplicate_groups)
        )


def check_generated_duplicates(
    existing: list[ManagedEntry],
    candidates: list[DuplicateCandidate],
) -> None:
    """Check generated candidates against existing and other generated entries."""
    existing_duplicate_messages: list[str] = []
    for existing_item in existing:
        value = existing_item.entry
        identity = entry_identity(value)
        for candidate in candidates:
            if identity != candidate.identity:
                continue
            if period_key(candidate.entry_date, candidate.freq, candidate.anchor) == period_key(
                value.date, candidate.freq, candidate.anchor
            ):
                header = _entry_header(candidate.entry_date, candidate.identity)
                existing_duplicate_messages.append(
                    f"{existing_item.source}:{existing_item.line}: generated entry for "
                    f"{_format_entry_header(header)} "
                    "duplicates an existing ledger entry "
                    f"(generated from {candidate.source}:{candidate.line})."
                )
    if existing_duplicate_messages:
        raise BeanCycleError("\n".join(existing_duplicate_messages))

    seen_candidates: set[DuplicateKey] = set()
    for candidate in candidates:
        key = (
            candidate.identity,
            period_key(candidate.entry_date, candidate.freq, candidate.anchor),
        )
        if key in seen_candidates:
            header = _entry_header(candidate.entry_date, candidate.identity)
            raise BeanCycleError(
                f"{candidate.source}:{candidate.line}: generated entries contain duplicate "
                f"{_format_entry_header(header)}."
            )
        seen_candidates.add(key)


def _existing_entry_location(item: ManagedEntry) -> str:
    value = item.entry
    header = _parsed_entry_header(value)
    return f"{item.source}:{item.line} {header}"


def _existing_entry_group(items: list[ManagedEntry]) -> str:
    return "\n".join(_existing_entry_location(item) for item in items)


def _format_entry_header(header: str) -> str:
    return f"`{header}`"


def _entry_header(entry_date: date, identity: EntryIdentity) -> str:
    match identity.kind, identity.values:
        case EntryKind.TRANSACTION, (payee, narration):
            return f'{entry_date} ! "{_escape_string(payee)}" "{_escape_string(narration)}"'
        case EntryKind.BALANCE, (account, currency):
            return f"{entry_date} balance {account} {currency}"
        case _:
            return f"{entry_date} {identity.kind.value} {' '.join(identity.values)}"


def _parsed_entry_header(entry: SupportedEntry) -> str:
    if isinstance(entry, Transaction):
        return (
            f'{entry.date} {entry.flag} "{_escape_string(entry.payee or "")}" '
            f'"{_escape_string(entry.narration or "")}"'
        )
    return f"{entry.date} balance {entry.account} {entry.amount.currency}"


def _escape_string(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _entry_line(entry: SupportedEntry) -> int:
    line = entry.meta.get("lineno")
    if isinstance(line, int):
        return line
    return 1
