from datetime import date
from pathlib import Path

import pytest

from beancycle.cli import main, print_plan, upcoming_until
from beancycle.errors import BeanCycleError
from beancycle.planner import PlannedTransaction


def write_cli_ledger(tmp_path: Path) -> tuple[Path, Path, Path]:
    main_file = tmp_path / "main.bean"
    definition = tmp_path / "cycle_def.bean"
    cycle = tmp_path / "cycle.bean"
    main_file.write_text(
        "\n".join(
            [
                'option "operating_currency" "CNY"',
                "2026-01-01 open Assets:Bank:Checking CNY",
                "2026-01-01 open Expenses:Living:Utilities CNY",
                'include "cycle.bean"',
                "",
            ]
        ),
        encoding="utf-8",
    )
    definition.write_text(
        """2026-04-30 ! "Example Utility" "Monthly utility bill"
  freq: "m"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:Utilities
""",
        encoding="utf-8",
    )
    cycle.write_text("pushtag #beancycle\n\npoptag #beancycle\n", encoding="utf-8")
    return main_file, definition, cycle


def test_print_plan_omits_redundant_summary_heading(capsys: pytest.CaptureFixture[str]) -> None:
    print_plan(
        [
            PlannedTransaction(
                template_index=0,
                transaction_date=date(2026, 4, 28),
                next_template_date=date(2026, 5, 28),
                payee="Example Employer",
                narration="Monthly payroll",
                text='2026-04-28 ! "Example Employer" "Monthly payroll"\n'
                "  Assets:Bank:Checking  1 CNY",
            )
        ]
    )

    output = capsys.readouterr().out
    assert "# 2026-04-28 Example Employer Monthly payroll" not in output
    assert '2026-04-28 ! "Example Employer" "Monthly payroll"' in output
    assert "# advances template to 2026-05-28" in output


def test_print_plan_accepts_custom_empty_message(capsys: pytest.CaptureFixture[str]) -> None:
    print_plan([], empty_message="No recurring entries for period ending 2026-05-30.")

    assert capsys.readouterr().out == "No recurring entries for period ending 2026-05-30.\n"


def test_print_plan_accepts_intro(capsys: pytest.CaptureFixture[str]) -> None:
    print_plan(
        [
            PlannedTransaction(
                template_index=0,
                transaction_date=date(2026, 5, 20),
                next_template_date=date(2026, 6, 20),
                payee="Example",
                narration="Monthly bill",
                text='2026-05-20 ! "Example" "Monthly bill"\n  Assets:Bank:Checking  1 CNY',
            )
        ],
        intro="Upcoming period ending 2026-05-30.",
    )

    output = capsys.readouterr().out
    assert output.startswith("Upcoming period ending 2026-05-30.\nEntries to add:")


def test_print_plan_sorts_transactions_by_date(capsys: pytest.CaptureFixture[str]) -> None:
    print_plan(
        [
            PlannedTransaction(
                template_index=0,
                transaction_date=date(2026, 6, 5),
                next_template_date=date(2026, 7, 5),
                payee="Second",
                narration="Later",
                text='2026-06-05 ! "Second" "Later"\n  Assets:Bank:Checking  1 CNY',
            ),
            PlannedTransaction(
                template_index=1,
                transaction_date=date(2026, 5, 20),
                next_template_date=date(2026, 6, 20),
                payee="First",
                narration="Earlier",
                text='2026-05-20 ! "First" "Earlier"\n  Assets:Bank:Checking  1 CNY',
            ),
        ]
    )

    output = capsys.readouterr().out
    assert output.index('2026-05-20 ! "First" "Earlier"') < output.index(
        '2026-06-05 ! "Second" "Later"'
    )


def test_dry_run_prints_period_end(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    main_file, definition, cycle = write_cli_ledger(tmp_path)

    main(
        main_file=main_file,
        definition=definition,
        out=cycle,
        period_end=date(2026, 4, 30),
        dry_run=True,
    )

    output = capsys.readouterr().out
    assert output.startswith("Period end: 2026-04-30.\nEntries to add:")


def test_upcoming_until_defaults_to_one_calendar_month() -> None:
    assert upcoming_until(None, None, today=date(2026, 1, 31)) == date(2026, 2, 28)


def test_upcoming_until_accepts_days() -> None:
    assert upcoming_until(None, 45, today=date(2026, 4, 30)) == date(2026, 6, 14)


def test_upcoming_until_rejects_conflicting_range_options() -> None:
    with pytest.raises(BeanCycleError, match="Use either --until or --days"):
        upcoming_until(date(2026, 5, 30), 30, today=date(2026, 4, 30))


def test_upcoming_until_rejects_past_until_date() -> None:
    with pytest.raises(BeanCycleError, match="--until must be today or later"):
        upcoming_until(date(2026, 4, 29), None, today=date(2026, 4, 30))
