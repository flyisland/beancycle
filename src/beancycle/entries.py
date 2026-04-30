"""Shared models and identity helpers for recurring beancount entries."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from beancount.core.data import Balance, Transaction


class EntryKind(Enum):
    """Supported recurring beancount directive kinds."""

    TRANSACTION = "transaction"
    BALANCE = "balance"


@dataclass(frozen=True)
class EntryIdentity:
    """Stable recurring-entry identity used for idempotency checks."""

    kind: EntryKind
    values: tuple[str, ...]


type SupportedEntry = Transaction | Balance
SUPPORTED_ENTRY_TYPES = (Transaction, Balance)


def entry_identity(entry: SupportedEntry) -> EntryIdentity:
    """Return the recurring identity for a supported beancount entry."""
    if isinstance(entry, Transaction):
        return EntryIdentity(
            kind=EntryKind.TRANSACTION,
            values=(entry.payee or "", entry.narration or ""),
        )
    amount = entry.amount
    return EntryIdentity(kind=EntryKind.BALANCE, values=(entry.account, amount.currency))


def entry_kind(entry: SupportedEntry) -> EntryKind:
    """Return the supported kind for a beancount entry."""
    if isinstance(entry, Transaction):
        return EntryKind.TRANSACTION
    return EntryKind.BALANCE


def supported_entries(entries: Sequence[object]) -> list[SupportedEntry]:
    """Filter arbitrary parsed entries down to supported recurring entries."""
    return [entry for entry in entries if isinstance(entry, SUPPORTED_ENTRY_TYPES)]
