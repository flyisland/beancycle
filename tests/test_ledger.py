from pathlib import Path

import pytest

from beancycle.errors import BeanCycleError
from beancycle.ledger import load_transactions, validate_ledger


def test_load_transactions_displays_sources_relative_to_cwd(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    main = tmp_path / "main.bean"
    child = tmp_path / "child.bean"
    main.write_text(
        "\n".join(
            [
                'option "operating_currency" "CNY"',
                "2026-01-01 open Assets:Cash CNY",
                "2026-01-01 open Equity:Opening-Balances CNY",
                'include "child.bean"',
                "",
            ]
        ),
        encoding="utf-8",
    )
    child.write_text(
        "\n".join(
            [
                '2026-05-05 * "Payee" "Narration"',
                "  Assets:Cash                 1.00 CNY",
                "  Equity:Opening-Balances",
                "",
            ]
        ),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    transactions = load_transactions(main)

    assert [item.source for item in transactions] == ["./child.bean"]
    assert [item.line for item in transactions] == [1]


def test_validate_ledger_reports_all_errors_with_source_locations(tmp_path: Path) -> None:
    main = tmp_path / "main.bean"
    journal = tmp_path / "journal.bean"
    main.write_text(
        "\n".join(
            [
                'option "operating_currency" "CNY"',
                "2026-01-01 open Assets:Bank:Checking CNY",
                'include "journal.bean"',
                "",
            ]
        ),
        encoding="utf-8",
    )
    journal.write_text(
        """2026-04-05 ! "Example Utility" "Monthly utility bill"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:xxx
""",
        encoding="utf-8",
    )

    with pytest.raises(BeanCycleError) as exc_info:
        validate_ledger(main)

    message = str(exc_info.value)
    assert f"{journal}:3 - syntax error" in message
    assert f"{journal}:3 - Invalid token: 'xxx'" in message
    assert "ParserSyntaxError(source=" not in message


def test_validate_ledger_displays_error_sources_relative_to_cwd(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    main = tmp_path / "main.bean"
    journal = tmp_path / "journal.bean"
    main.write_text(
        "\n".join(
            [
                'option "operating_currency" "CNY"',
                "2026-01-01 open Assets:Bank:Checking CNY",
                'include "journal.bean"',
                "",
            ]
        ),
        encoding="utf-8",
    )
    journal.write_text(
        """2026-04-05 ! "Example Utility" "Monthly utility bill"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:xxx
""",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)

    with pytest.raises(BeanCycleError) as exc_info:
        validate_ledger(main)

    message = str(exc_info.value)
    assert "./journal.bean:3 - syntax error" in message
    assert "./journal.bean:3 - Invalid token: 'xxx'" in message
    assert str(journal) not in message
