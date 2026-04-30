import pytest

from beancycle.cycle_file import append_transaction, find_managed_block
from beancycle.errors import BeanCycleError


def test_find_managed_block_requires_single_complete_block() -> None:
    content = 'option "title" "x"\n\npushtag #beancycle\n\npoptag #beancycle\n'
    block = find_managed_block(content)
    assert block.push_start > 0
    assert block.pop_start > block.push_start


def test_find_managed_block_rejects_missing_poptag() -> None:
    with pytest.raises(BeanCycleError):
        find_managed_block("pushtag #beancycle\n")


def test_append_transaction_before_poptag() -> None:
    content = "pushtag #beancycle\n\npoptag #beancycle\n"
    updated = append_transaction(content, '2026-05-05 ! "Payee" "Narration"\n')
    assert '2026-05-05 ! "Payee" "Narration"' in updated
    assert updated.index("2026-05-05") < updated.index("poptag #beancycle")
