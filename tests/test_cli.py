from datetime import date

import pytest

from beancycle.cli import print_plan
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
