"""Planning and committing recurring beancount entries."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from beancycle.cycle_file import (
    DuplicateCandidate,
    append_entry,
    check_duplicates,
    find_managed_block,
)
from beancycle.entries import EntryIdentity, EntryKind, entry_kind
from beancycle.errors import BeanCycleError
from beancycle.files import atomic_write, read_text, require_included
from beancycle.ledger import (
    GeneratedEntry,
    load_entries,
    validate_fragment,
    validate_generated_entries,
    validate_ledger,
)
from beancycle.schedule import next_date, validate_schedule
from beancycle.templates import (
    Template,
    parse_templates,
    replace_block_date,
    replace_template_dates,
)


@dataclass(frozen=True)
class Paths:
    """Input and output paths for a BeanCycle run."""

    main: Path
    definition: Path
    cycle: Path


@dataclass(frozen=True)
class PlannedEntry:
    """One supported entry BeanCycle plans to add."""

    template_index: int
    entry_date: date
    next_template_date: date
    kind: EntryKind
    identity: EntryIdentity
    text: str
    source_line: int = 1

    @property
    def transaction_date(self) -> date:
        """Compatibility alias for older transaction-oriented callers."""
        return self.entry_date


def PlannedTransaction(
    *,
    template_index: int,
    transaction_date: date,
    next_template_date: date,
    payee: str,
    narration: str,
    text: str,
    source_line: int = 1,
) -> PlannedEntry:
    """Compatibility constructor for older transaction-oriented callers."""
    return PlannedEntry(
        template_index=template_index,
        entry_date=transaction_date,
        next_template_date=next_template_date,
        kind=EntryKind.TRANSACTION,
        identity=EntryIdentity(kind=EntryKind.TRANSACTION, values=(payee, narration)),
        text=text,
        source_line=source_line,
    )


@dataclass(frozen=True)
class Plan:
    """A complete dry-run or commit plan."""

    paths: Paths
    period_end: date
    entries: list[PlannedEntry]
    final_template_dates: dict[int, date]
    original_definition: str
    original_cycle: str
    planned_definition: str
    planned_cycle: str

    @property
    def today(self) -> date:
        """Compatibility alias for older date-oriented callers."""
        return self.period_end

    @property
    def transactions(self) -> list[PlannedEntry]:
        """Compatibility alias for older transaction-oriented callers."""
        return self.entries


def create_plan(
    paths: Paths,
    period_end: date | None = None,
    *,
    today: date | None = None,
) -> Plan:
    """Create and validate a BeanCycle execution plan."""
    if period_end is not None and today is not None:
        raise BeanCycleError("Use either period_end or today, not both.")
    run_date = period_end or today or date.today()
    require_included(paths.main, paths.cycle)
    definition_content = read_text(paths.definition)
    cycle_content = read_text(paths.cycle)
    find_managed_block(cycle_content)

    templates = parse_templates(definition_content, str(paths.definition))
    planned = _planned_entries(templates, run_date)
    planned.sort(key=lambda item: item.entry_date)
    schedules = _duplicate_schedules(templates, definition_content, paths.definition)
    candidates = _duplicate_candidates(planned, templates, definition_content, paths.definition)
    check_duplicates(load_entries(paths.main), candidates, schedules)

    generated_fragment = "\n\n".join(item.text.rstrip() for item in planned)
    if generated_fragment:
        validate_fragment(generated_fragment + "\n", "generated cycle entries")
        validate_generated_entries(
            paths.main,
            [
                GeneratedEntry(
                    content=item.text,
                    source=str(paths.definition),
                    line=item.source_line,
                )
                for item in planned
            ],
        )
    final_dates = {item.template_index: item.next_template_date for item in planned}
    planned_definition = replace_template_dates(definition_content, final_dates)
    validate_fragment(planned_definition, str(paths.definition))
    planned_cycle = cycle_content
    for item in planned:
        planned_cycle = append_entry(planned_cycle, item.text)
    validate_ledger(paths.main)

    return Plan(
        paths=paths,
        period_end=run_date,
        entries=planned,
        final_template_dates=final_dates,
        original_definition=definition_content,
        original_cycle=cycle_content,
        planned_definition=planned_definition,
        planned_cycle=planned_cycle,
    )


def commit_plan(plan: Plan) -> int:
    """Commit a validated plan transaction by transaction."""
    committed = 0
    definition_baseline = plan.original_definition
    cycle_baseline = plan.original_cycle
    per_template_dates: dict[int, date] = {}
    for item in plan.entries:
        current_definition = read_text(plan.paths.definition)
        current_cycle = read_text(plan.paths.cycle)
        if current_definition != definition_baseline or current_cycle != cycle_baseline:
            raise BeanCycleError(
                "Input files changed after planning; aborting without further writes."
            )

        before_definition = current_definition
        before_cycle = current_cycle
        per_template_dates[item.template_index] = item.next_template_date
        next_definition = replace_template_dates(current_definition, per_template_dates)
        next_cycle = append_entry(current_cycle, item.text)
        try:
            atomic_write(plan.paths.cycle, next_cycle)
            atomic_write(plan.paths.definition, next_definition)
            validate_ledger(plan.paths.main)
        except Exception as exc:
            atomic_write(plan.paths.cycle, before_cycle)
            atomic_write(plan.paths.definition, before_definition)
            if isinstance(exc, BeanCycleError):
                raise
            raise BeanCycleError(f"Commit failed and was restored: {exc}") from exc
        definition_baseline = next_definition
        cycle_baseline = next_cycle
        committed += 1
    return committed


def _planned_entries(templates: list[Template], period_end: date) -> list[PlannedEntry]:
    planned: list[PlannedEntry] = []
    for template in templates:
        validate_schedule(template.freq, template.day)
        kind = entry_kind(template.entry)
        cutoff = period_end + timedelta(days=1) if kind is EntryKind.BALANCE else period_end
        current = template.date
        while current <= cutoff:
            following = next_date(current, template.freq, template.day)
            planned.append(
                PlannedEntry(
                    template_index=template.index,
                    entry_date=current,
                    next_template_date=following,
                    kind=kind,
                    identity=template.identity,
                    text=replace_block_date(template.text, current),
                    source_line=template.start_line,
                )
            )
            current = following
    return planned


def _duplicate_schedules(
    templates: list[Template],
    definition_content: str,
    definition_path: Path,
) -> list[DuplicateCandidate]:
    return [
        DuplicateCandidate(
            entry_date=template.date,
            freq=template.freq,
            identity=template.identity,
            anchor=template.date,
            source=str(definition_path),
            line=_line_number(definition_content, template.start),
        )
        for template in templates
    ]


def _duplicate_candidates(
    planned: list[PlannedEntry],
    templates: list[Template],
    definition_content: str,
    definition_path: Path,
) -> list[DuplicateCandidate]:
    return [
        DuplicateCandidate(
            entry_date=item.entry_date,
            freq=template.freq,
            identity=template.identity,
            anchor=template.date,
            source=str(definition_path),
            line=_line_number(definition_content, template.start),
        )
        for item in planned
        for template in templates
        if template.index == item.template_index
    ]


def _line_number(content: str, offset: int) -> int:
    return content.count("\n", 0, offset) + 1
