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


def managed_transactions(content: str) -> list[Transaction]:
    """Parse transactions inside the managed block."""
    block = find_managed_block(content)
    managed_text = content[block.push_end : block.pop_start]
    entries, errors, _options = parser.parse_string(managed_text, "cycle.bean managed block")
    if errors:
        first = errors[0]
        raise BeanCycleError(f"Cannot parse existing cycle.bean managed block: {first.message}")
    return [entry for entry in entries if isinstance(entry, Transaction)]


def check_duplicates(
    existing: list[Transaction],
    candidates: list[tuple[date, str, str, str, date]],
) -> None:
    """Check duplicate recurring transactions by period, payee, and narration."""
    seen_existing: set[tuple[str, str, tuple[int, int, int] | tuple[int, int]]] = set()
    for value in existing:
        for candidate_date, freq, payee, narration, anchor in candidates:
            if (value.payee or "") != payee or value.narration != narration:
                continue
            key = (payee, narration, period_key(value.date, freq, anchor))
            if key in seen_existing:
                raise BeanCycleError(
                    f'Duplicate existing transaction for "{payee}" / "{narration}" '
                    f"near {value.date}."
                )
            seen_existing.add(key)
            if period_key(candidate_date, freq, anchor) == period_key(value.date, freq, anchor):
                raise BeanCycleError(
                    f'Generated transaction for "{payee}" / "{narration}" on {candidate_date} '
                    "duplicates an existing cycle.bean transaction."
                )

    seen_candidates: set[tuple[str, str, tuple[int, int, int] | tuple[int, int]]] = set()
    for candidate_date, freq, payee, narration, anchor in candidates:
        key = (payee, narration, period_key(candidate_date, freq, anchor))
        if key in seen_candidates:
            raise BeanCycleError(
                f'Generated transactions contain duplicate "{payee}" / "{narration}" '
                f"for period containing {candidate_date}."
            )
        seen_candidates.add(key)
