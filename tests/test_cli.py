from datetime import date
from types import SimpleNamespace

import pytest

from beancycle.cli import app, print_plan, upcoming_until
from beancycle.entries import EntryKind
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
    print_plan([], empty_message="No recurring entries through 2026-05-30.")

    assert capsys.readouterr().out == "No recurring entries through 2026-05-30.\n"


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
        intro="Upcoming through 2026-05-30.",
    )

    output = capsys.readouterr().out
    assert output.startswith("Upcoming through 2026-05-30.\nEntries to add:")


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


def test_balance_only_short_option_filters_default_command(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    seen_entry_kinds: set[EntryKind] | None = None

    def fake_create_plan(*args: object, entry_kinds: set[EntryKind] | None = None) -> object:
        nonlocal seen_entry_kinds
        seen_entry_kinds = entry_kinds
        return SimpleNamespace(transactions=[])

    monkeypatch.setattr("beancycle.cli.create_plan", fake_create_plan)

    app(["-B", "--dry-run"], exit_on_error=False, result_action="return_none")

    assert seen_entry_kinds == {EntryKind.BALANCE}
    assert capsys.readouterr().out == "No due recurring entries.\n"


def test_balance_only_long_option_filters_default_command(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_entry_kinds: set[EntryKind] | None = None

    def fake_create_plan(*args: object, entry_kinds: set[EntryKind] | None = None) -> object:
        nonlocal seen_entry_kinds
        seen_entry_kinds = entry_kinds
        return SimpleNamespace(transactions=[])

    def fake_commit_plan(plan: object) -> int:
        return 0

    monkeypatch.setattr("beancycle.cli.create_plan", fake_create_plan)
    monkeypatch.setattr("beancycle.cli.commit_plan", fake_commit_plan)

    app(["--balance-only"], exit_on_error=False, result_action="return_none")

    assert seen_entry_kinds == {EntryKind.BALANCE}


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
