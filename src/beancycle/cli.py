#!/usr/bin/env python3
"""Generate recurring beancount entries from cycle definitions."""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated

from cyclopts import App, Parameter

from beancycle.cycle_file import POPTAG, PUSHTAG
from beancycle.errors import BeanCycleError
from beancycle.planner import Paths, PlannedEntry, commit_plan, create_plan
from beancycle.schedule import next_date

app = App(help="Generate and commit due recurring beancount entries.")

MAIN_HELP = "Main beancount ledger that includes cycle.bean."
DEF_HELP = "Recurring entry definition file."
OUT_HELP = "Generated recurring entry output file."
PERIOD_END_HELP = (
    "Accounting period end date. Transactions are generated through this date; "
    "balance directives are generated through the following day."
)


@app.default
def main(
    *,
    main_file: Annotated[Path, Parameter(name="--main", help=MAIN_HELP)] = Path("main.bean"),
    definition: Annotated[Path, Parameter(name="--def", help=DEF_HELP)] = Path("cycle_def.bean"),
    out: Annotated[Path, Parameter(name="--out", help=OUT_HELP)] = Path("cycle.bean"),
    period_end: Annotated[
        date | None,
        Parameter(name=("--period-end", "-p"), help=PERIOD_END_HELP),
    ] = None,
    dry_run: Annotated[bool, Parameter(help="Show the plan without modifying files.")] = False,
) -> None:
    """Plan or commit due recurring entries."""
    try:
        plan = create_plan(
            Paths(main=main_file, definition=definition, cycle=out),
            period_end=period_end,
        )
        if dry_run:
            print_plan(
                plan.transactions,
                intro=f"Period end: {plan.period_end}.",
                empty_message=f"No due recurring entries for period ending {plan.period_end}.",
            )
            return
        committed = commit_plan(plan)
        if committed == 0:
            print("No due recurring entries.")
        else:
            noun = "entry" if committed == 1 else "entries"
            print(f"Committed {committed} recurring {noun}.")
    except BeanCycleError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


@app.command
def init(
    *,
    definition: Annotated[Path, Parameter(name="--def", help=DEF_HELP)] = Path("cycle_def.bean"),
    out: Annotated[Path, Parameter(name="--out", help=OUT_HELP)] = Path("cycle.bean"),
    example: Annotated[bool, Parameter(help="Include example recurring entries.")] = False,
) -> None:
    """Create initial cycle_def.bean and cycle.bean files."""
    try:
        for path in (definition, out):
            if path.exists():
                raise BeanCycleError(
                    f"{path} already exists; back it up or choose another path first."
                )
        definition.write_text(_definition_template(example), encoding="utf-8")
        out.write_text(f"{PUSHTAG}\n\n{POPTAG}\n", encoding="utf-8")
        print(f"Created {definition} and {out}.")
        print(f'Add include "{out.name}" to your main.bean ledger before running BeanCycle.')
    except OSError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    except BeanCycleError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


@app.command
def upcoming(
    *,
    main_file: Annotated[Path, Parameter(name="--main", help=MAIN_HELP)] = Path("main.bean"),
    definition: Annotated[Path, Parameter(name="--def", help=DEF_HELP)] = Path("cycle_def.bean"),
    out: Annotated[Path, Parameter(name="--out", help=OUT_HELP)] = Path("cycle.bean"),
    until: Annotated[
        date | None,
        Parameter(help="Show entries for the accounting period ending on this date."),
    ] = None,
    days: Annotated[
        int | None,
        Parameter(help="Show entries for the accounting period ending this many days from today."),
    ] = None,
) -> None:
    """Show recurring entries that would be added for an upcoming period end."""
    try:
        through = upcoming_until(until, days)
        plan = create_plan(
            Paths(main=main_file, definition=definition, cycle=out), period_end=through
        )
        print_plan(
            plan.transactions,
            intro=f"Upcoming period ending {through}.",
            empty_message=f"No recurring entries for period ending {through}.",
        )
    except BeanCycleError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


def print_plan(
    entries: list[PlannedEntry],
    *,
    intro: str | None = None,
    empty_message: str = "No due recurring entries.",
) -> None:
    if intro is not None:
        print(intro)
    if not entries:
        print(empty_message)
        return
    print("Entries to add:")
    for item in sorted(entries, key=lambda value: value.entry_date):
        print()
        print(item.text.rstrip())
        print(f"# advances template to {item.next_template_date}")


def upcoming_until(
    until: date | None,
    days: int | None,
    *,
    today: date | None = None,
) -> date:
    current = today or date.today()
    if until is not None and days is not None:
        raise BeanCycleError("Use either --until or --days, not both.")
    if days is not None:
        if days < 0:
            raise BeanCycleError("--days must be zero or greater.")
        return current + timedelta(days=days)
    if until is not None:
        if until < current:
            raise BeanCycleError("--until must be today or later.")
        return until
    return next_date(current, "m")


def _definition_template(example: bool) -> str:
    header = """; BeanCycle recurring entry definitions.
; Use standard beancount transactions or balance directives with metadata:
;   freq: "w" | "m" | "y"
;   day: "last" | "last-n" for monthly/yearly, or mon/tue/... for weekly
"""
    if not example:
        return header
    return (
        header
        + """
2026-05-05 ! "Example Utility" "Monthly utility bill"
  freq: "m"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:Utilities

2026-12-01 ! "Example Insurance" "Annual policy premium"
  freq: "y"
  day: "last"
  Assets:Bank:Checking     -1200.00 CNY
  Expenses:Insurance

2026-05-31 balance Assets:Bank:Checking 1000.00 CNY
  freq: "m"
"""
    )


if __name__ == "__main__":
    app()
