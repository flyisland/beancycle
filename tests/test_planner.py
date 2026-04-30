from datetime import date
from pathlib import Path

import pytest

from beancycle.errors import BeanCycleError
from beancycle.planner import Paths, commit_plan, create_plan


def write_ledger(tmp_path: Path, *, include_cycle: bool = True) -> Paths:
    main = tmp_path / "main.bean"
    cycle_def = tmp_path / "cycle_def.bean"
    cycle = tmp_path / "cycle.bean"
    main.write_text(
        "\n".join(
            [
                'option "operating_currency" "CNY"',
                "2026-01-01 open Assets:Bank:Checking CNY",
                "2026-01-01 open Expenses:Living:Utilities CNY",
                'include "cycle.bean"' if include_cycle else "",
                "",
            ]
        ),
        encoding="utf-8",
    )
    cycle_def.write_text(
        """2026-05-05 ! "Example Utility" "Monthly utility bill"
  freq: "m"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:Utilities
""",
        encoding="utf-8",
    )
    cycle.write_text("pushtag #beancycle\n\npoptag #beancycle\n", encoding="utf-8")
    return Paths(main=main, definition=cycle_def, cycle=cycle)


def test_create_plan_generates_due_transactions(tmp_path: Path) -> None:
    paths = write_ledger(tmp_path)
    plan = create_plan(paths, today=date(2026, 7, 4))

    assert [item.transaction_date for item in plan.transactions] == [
        date(2026, 5, 5),
        date(2026, 6, 5),
    ]
    assert plan.final_template_dates == {0: date(2026, 7, 5)}
    assert "2026-06-05" in plan.planned_cycle
    assert "2026-07-05" in plan.planned_definition


def test_create_plan_requires_main_to_include_cycle(tmp_path: Path) -> None:
    paths = write_ledger(tmp_path, include_cycle=False)

    with pytest.raises(BeanCycleError):
        create_plan(paths, today=date(2026, 5, 6))


def test_create_plan_accepts_globbed_include_path(tmp_path: Path) -> None:
    paths = write_ledger(tmp_path, include_cycle=False)
    year_dir = tmp_path / "2026"
    year_dir.mkdir()
    (year_dir / "generated.bean").write_text('include "../cycle.bean"\n', encoding="utf-8")
    paths.main.write_text(
        "\n".join(
            [
                'option "operating_currency" "CNY"',
                "2026-01-01 open Assets:Bank:Checking CNY",
                "2026-01-01 open Expenses:Living:Utilities CNY",
                'include "2026/*.bean"',
                "",
            ]
        ),
        encoding="utf-8",
    )

    plan = create_plan(paths, today=date(2026, 5, 6))

    assert [item.transaction_date for item in plan.transactions] == [date(2026, 5, 5)]


def test_commit_plan_writes_cycle_and_advances_definition(tmp_path: Path) -> None:
    paths = write_ledger(tmp_path)
    plan = create_plan(paths, today=date(2026, 5, 6))

    committed = commit_plan(plan)

    assert committed == 1
    assert "2026-05-05" in paths.cycle.read_text(encoding="utf-8")
    assert "2026-06-05" in paths.definition.read_text(encoding="utf-8")


def test_create_plan_rejects_generated_transaction_with_unknown_account(tmp_path: Path) -> None:
    paths = write_ledger(tmp_path)
    paths.definition.write_text(
        """; definitions

2026-05-05 ! "Example Utility" "Monthly utility bill"
  freq: "m"
  Assets:Bank:Missing         -30.00 CNY
  Expenses:Living:Utilities
""",
        encoding="utf-8",
    )

    with pytest.raises(BeanCycleError) as exc_info:
        create_plan(paths, today=date(2026, 5, 6))

    message = str(exc_info.value)
    assert "Generated beancount entries are invalid against" in message
    assert f"{paths.definition}:3" in message
    assert "./<string>" not in message
    assert "Assets:Bank:Missing" in message


def test_duplicate_existing_transaction_fails_plan(tmp_path: Path) -> None:
    paths = write_ledger(tmp_path)
    paths.cycle.write_text(
        """pushtag #beancycle

2026-05-05 ! "Example Utility" "Monthly utility bill"
  freq: "m"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:Utilities

poptag #beancycle
""",
        encoding="utf-8",
    )

    with pytest.raises(BeanCycleError) as exc_info:
        create_plan(paths, today=date(2026, 5, 6))
    message = str(exc_info.value)
    assert f"{paths.cycle}:3" in message
    assert f"{paths.definition}:1" in message
    assert '`2026-05-05 ! "Example Utility" "Monthly utility bill"`' in message
    assert '"Example Utility" / "Monthly utility bill" on 2026-05-05' not in message


def test_duplicate_existing_transaction_fails_plan_without_due_candidates(tmp_path: Path) -> None:
    paths = write_ledger(tmp_path)
    paths.cycle.write_text(
        """pushtag #beancycle

2026-04-05 * "Example Utility" "Monthly utility bill"
  freq: "m"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:Utilities

2026-04-06 * "Example Utility" "Monthly utility bill"
  Assets:Bank:Checking        -31.00 CNY
  Expenses:Living:Utilities

poptag #beancycle
""",
        encoding="utf-8",
    )

    with pytest.raises(BeanCycleError) as exc_info:
        create_plan(paths, today=date(2026, 4, 30))

    message = str(exc_info.value)
    assert "Duplicate existing transactions in ledger:" in message
    assert f'{paths.cycle}:3 2026-04-05 * "Example Utility" "Monthly utility bill"' in message
    assert f"{paths.cycle}:8" in message
    assert f'{paths.cycle}:8 2026-04-06 * "Example Utility" "Monthly utility bill"' in message


def test_duplicate_existing_transactions_reports_all_groups(tmp_path: Path) -> None:
    paths = write_ledger(tmp_path)
    paths.cycle.write_text(
        """pushtag #beancycle

2026-04-05 * "Example Utility" "Monthly utility bill"
  freq: "m"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:Utilities

2026-04-06 * "Example Utility" "Monthly utility bill"
  Assets:Bank:Checking        -31.00 CNY
  Expenses:Living:Utilities

poptag #beancycle
""",
        encoding="utf-8",
    )
    paths.definition.write_text(
        paths.definition.read_text(encoding="utf-8")
        + """
2026-05-10 ! "Example Rent" "Monthly rent"
  freq: "m"
  Assets:Bank:Checking       -1000.00 CNY
  Expenses:Living:Utilities
""",
        encoding="utf-8",
    )
    paths.main.write_text(
        paths.main.read_text(encoding="utf-8")
        + """
2026-04-10 * "Example Rent" "Monthly rent"
  Assets:Bank:Checking       -1000.00 CNY
  Expenses:Living:Utilities

2026-04-11 * "Example Rent" "Monthly rent"
  Assets:Bank:Checking       -1001.00 CNY
  Expenses:Living:Utilities
""",
        encoding="utf-8",
    )

    with pytest.raises(BeanCycleError) as exc_info:
        create_plan(paths, today=date(2026, 4, 30))

    message = str(exc_info.value)
    assert f'{paths.cycle}:3 2026-04-05 * "Example Utility" "Monthly utility bill"' in message
    assert f'{paths.cycle}:8 2026-04-06 * "Example Utility" "Monthly utility bill"' in message
    assert f'{paths.main}:6 2026-04-10 * "Example Rent" "Monthly rent"' in message
    assert f'{paths.main}:10 2026-04-11 * "Example Rent" "Monthly rent"' in message


def test_manual_transaction_in_main_fails_generated_duplicate_check(tmp_path: Path) -> None:
    paths = write_ledger(tmp_path)
    paths.main.write_text(
        "\n".join(
            [
                'option "operating_currency" "CNY"',
                "2026-01-01 open Assets:Bank:Checking CNY",
                "2026-01-01 open Expenses:Living:Utilities CNY",
                '2026-05-05 * "Example Utility" "Monthly utility bill"',
                "  Assets:Bank:Checking        -30.00 CNY",
                "  Expenses:Living:Utilities",
                'include "cycle.bean"',
                "",
            ]
        ),
        encoding="utf-8",
    )

    with pytest.raises(BeanCycleError) as exc_info:
        create_plan(paths, today=date(2026, 5, 6))

    message = str(exc_info.value)
    assert f"{paths.main}:4" in message
    assert "duplicates an existing ledger transaction" in message
    assert f"(generated from {paths.definition}:1)" in message
