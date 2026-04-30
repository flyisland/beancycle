import pytest

from beancycle.errors import BeanCycleError
from beancycle.templates import parse_templates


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
    assert "Cannot parse template transaction:" in message
    assert "cycle_def.bean:6" in message
    assert "syntax error" in message
    assert "Invalid token: 'xxx'" in message
