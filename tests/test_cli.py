from datetime import date

import pytest

from beancycle.cli import print_plan, upcoming_until
from beancycle.errors import BeanCycleError
from beancycle.planner import PlannedTransaction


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
