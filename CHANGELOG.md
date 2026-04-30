# Changelog

## Unreleased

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
