from pathlib import Path

import pytest

from beancycle.ledger import load_transactions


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
