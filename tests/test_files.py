from pathlib import Path

from beancycle.files import require_included


def test_require_included_follows_globbed_include(tmp_path: Path) -> None:
    main = tmp_path / "main.bean"
    yearly = tmp_path / "2026"
    yearly.mkdir()
    child = yearly / "ledger.bean"
    cycle = tmp_path / "cycle.bean"

    main.write_text('include "2026/*.bean"\n', encoding="utf-8")
    child.write_text('include "../cycle.bean"\n', encoding="utf-8")
    cycle.write_text("pushtag #beancycle\n\npoptag #beancycle\n", encoding="utf-8")

    require_included(main, cycle)
