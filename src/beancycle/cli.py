#!/usr/bin/env python3
"""Generate recurring beancount transactions from cycle definitions."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated

from cyclopts import App, Parameter

from beancycle.cycle_file import POPTAG, PUSHTAG
from beancycle.errors import BeanCycleError
from beancycle.planner import Paths, PlannedTransaction, commit_plan, create_plan

app = App(help="Generate and commit due recurring beancount transactions.")

MAIN_HELP = "Main beancount ledger that includes cycle.bean."
DEF_HELP = "Recurring transaction definition file."
OUT_HELP = "Generated recurring transaction output file."


@app.default
def main(
    *,
    main_file: Annotated[Path, Parameter(name="--main", help=MAIN_HELP)] = Path("main.bean"),
    definition: Annotated[Path, Parameter(name="--def", help=DEF_HELP)] = Path("cycle_def.bean"),
    out: Annotated[Path, Parameter(name="--out", help=OUT_HELP)] = Path("cycle.bean"),
    dry_run: Annotated[bool, Parameter(help="Show the plan without modifying files.")] = False,
) -> None:
    """Plan or commit due recurring transactions."""
    try:
        plan = create_plan(Paths(main=main_file, definition=definition, cycle=out))
        if dry_run:
            _print_plan(plan.transactions)
            return
        committed = commit_plan(plan)
        if committed == 0:
            print("No due recurring transactions.")
        else:
            print(f"Committed {committed} recurring transaction(s).")
    except BeanCycleError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc


@app.command
def init(
    *,
    definition: Annotated[Path, Parameter(name="--def", help=DEF_HELP)] = Path("cycle_def.bean"),
    out: Annotated[Path, Parameter(name="--out", help=OUT_HELP)] = Path("cycle.bean"),
    example: Annotated[bool, Parameter(help="Include example recurring transactions.")] = False,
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


def _print_plan(transactions: list[PlannedTransaction]) -> None:
    if not transactions:
        print("No due recurring transactions.")
        return
    print("Transactions to add:")
    for item in transactions:
        title = f"{item.transaction_date} {item.payee} {item.narration}".strip()
        print(f"\n# {title}")
        print(item.text.rstrip())
        print(f"# advances template to {item.next_template_date}")


def _definition_template(example: bool) -> str:
    header = """; BeanCycle recurring transaction definitions.
; Use standard beancount transactions with flag ! and metadata:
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
"""
    )


if __name__ == "__main__":
    app()
