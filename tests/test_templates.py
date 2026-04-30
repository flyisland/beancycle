from datetime import date

import pytest

from beancycle.entries import EntryKind
from beancycle.errors import BeanCycleError
from beancycle.templates import parse_templates, replace_block_date


def test_parse_templates_reports_all_parser_errors() -> None:
    content = """; cycle definitions

2026-04-05 ! "Example Utility" "Monthly utility bill"
  freq: "m"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:xxx
"""

    with pytest.raises(BeanCycleError) as exc_info:
        parse_templates(content, "cycle_def.bean")

    message = str(exc_info.value)
    assert "Cannot parse template entry:" in message
    assert "cycle_def.bean:6" in message
    assert "syntax error" in message
    assert "Invalid token: 'xxx'" in message


def test_parse_templates_accepts_balance_template() -> None:
    templates = parse_templates(
        """2026-03-22 balance Liabilities:CreditCard:Example -100.00 CNY
  freq: "m"
""",
    )

    template = templates[0]
    assert template.date.isoformat() == "2026-03-22"
    assert template.freq == "m"
    assert template.identity.kind is EntryKind.BALANCE
    assert template.identity.values == ("Liabilities:CreditCard:Example", "CNY")


def test_parse_templates_accepts_balance_day_metadata() -> None:
    templates = parse_templates(
        """2026-03-22 balance Assets:Bank:Checking 0.00 CNY
  freq: "m"
  day: "last"
""",
    )

    assert templates[0].day == "last"


def test_parse_templates_rejects_balance_without_freq() -> None:
    with pytest.raises(BeanCycleError, match="missing string metadata freq"):
        parse_templates("2026-03-22 balance Assets:Bank:Checking 0.00 CNY\n")


def test_replace_block_date_preserves_transaction_line_remainder() -> None:
    block = '2026-05-05 ! "Example" "Bill"\n  freq: "m"\n'

    assert replace_block_date(block, date(2026, 6, 5)).startswith('2026-06-05 ! "Example" "Bill"')


def test_replace_block_date_preserves_balance_line_remainder() -> None:
    block = '2026-03-22 balance Assets:Bank:Checking 0.00 CNY\n  freq: "m"\n'

    assert replace_block_date(block, date(2026, 4, 22)).startswith(
        "2026-04-22 balance Assets:Bank:Checking 0.00 CNY"
    )
