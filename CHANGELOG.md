# Changelog

## Unreleased

## 0.3.0 - 2026-05-01

### Added

- Added `--period-end` / `-p` to the main command to select the accounting
  period end date explicitly.
- Dry-run output now prints the period end before the generated entry plan.

### Changed

- BeanCycle now plans around an accounting period end: transactions are
  generated through the period end, while balance directives are generated
  through the following day to match beancount's balance-at-start-of-day
  semantics.
- Updated upcoming previews and documentation to use period-end terminology.

## 0.2.0 - 2026-04-30

### Added

- Added the `beancycle upcoming` command to preview recurring transactions
  through a date range without modifying files.
- Added `--until` and `--days` range controls for upcoming previews, with a
  one-calendar-month default.

### Changed

- Upcoming and dry-run previews now sort generated transactions by transaction
  date and print the preview range before transaction blocks.
- Dry-run planning now validates generated transactions in the context of the
  full beancount ledger, so missing accounts in `cycle_def.bean` are reported
  before committing files.
- Duplicate detection now checks recurring transactions across the full ledger,
  reports all duplicate groups, and uses current-directory-relative source paths
  where possible.
- Beancount parser and validation errors now report all returned errors with
  `file:line - message` locations.

### Fixed

- Generated transaction validation errors now point back to the source
  `cycle_def.bean` template location instead of the internal `<string>` source.
- Existing duplicate checks now run even when no new transactions are due.

## 0.1.0 - 2026-04-30

### Added

- Implemented the `beancycle` CLI for planning and committing recurring beancount
  transactions from `cycle_def.bean` into the managed `cycle.bean` block.
- Added `beancycle init` to create starter `cycle_def.bean` and `cycle.bean`
  files, with an optional example definition.
- Added recurrence handling for weekly, monthly, and yearly templates, including
  `day` overrides for weekdays and end-of-month scheduling.
- Added safety checks for managed block structure, duplicate generated
  transactions, generated fragments, and full ledger validation.

### Changed

- Dry-run output now prints the beancount transaction blocks directly, without a
  redundant summary heading above each transaction.
- Duplicate transaction errors now include `file:line` locations and show the
  transaction as a backtick-delimited beancount header.
- Updated the design specification to document glob include traversal, duplicate
  error formatting, and dry-run output behavior.

### Fixed

- Include traversal now supports beancount glob includes such as
  `include "2026/*.bean"` when checking that `main.bean` includes `cycle.bean`.
