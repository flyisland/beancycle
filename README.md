# BeanCycle

BeanCycle is a CLI tool for
[beancount](https://github.com/beancount/beancount) users who manage recurring
entries such as monthly bills, weekly transfers, annual premiums, or periodic
balance assertions.

Define each recurring transaction or balance once in `cycle_def.bean` using
normal beancount syntax plus `freq` metadata. BeanCycle plans around an
accounting period end date: transactions are generated through that date, while
balance directives are generated through the following day because a beancount
balance verifies the account state just before midnight at the start of its
own date. BeanCycle validates the ledger with beancount's Python API, appends
generated entries to `cycle.bean`, and advances the definition file to the next
scheduled date.

## Setup

Install as a CLI tool:

```bash
uv tool install beancycle
```

Or install from a local checkout for development:

```bash
uv sync
```

## Usage

Initialize the two BeanCycle-managed files:

```bash
uv run beancycle init
```

For an example definition file:

```bash
uv run beancycle init --example
```

Add the generated cycle file to your main ledger:

```beancount
include "cycle.bean"
```

Preview due entries without changing files:

```bash
uv run beancycle --main main.bean --def cycle_def.bean --out cycle.bean --dry-run
```

Preview entries for an explicit accounting period end:

```bash
uv run beancycle --period-end 2026-04-30 --dry-run
uv run beancycle -p 2026-04-30 --dry-run
```

Show entries that would be added for the period ending next month:

```bash
uv run beancycle upcoming
```

Choose a specific upcoming period end:

```bash
uv run beancycle upcoming --until 2026-05-30
uv run beancycle upcoming --days 45
```

Commit due entries:

```bash
uv run beancycle --main main.bean --def cycle_def.bean --out cycle.bean
```

All options default to `main.bean`, `cycle_def.bean`, and `cycle.bean`, so in a
standard layout this is enough. If `--period-end` is omitted, it defaults to
today:

```bash
uv run beancycle --dry-run
uv run beancycle
```

## Definition Syntax

Use standard beancount transactions with flag `!`, or standard `balance`
directives, with metadata:

- `freq: "w"` for weekly recurrence
- `freq: "m"` for monthly recurrence
- `freq: "y"` for yearly recurrence
- optional `day` override:
  - weekly: `mon`, `tue`, `wed`, `thu`, `fri`, `sat`, `sun`
  - monthly/yearly: `last` or `last-n`

Example:

```beancount
2026-05-05 ! "Example Utility" "Monthly utility bill"
  freq: "m"
  Assets:Bank:Checking        -30.00 CNY
  Expenses:Living:Utilities

2026-12-01 ! "Example Insurance" "Annual policy premium"
  freq: "y"
  day: "last"
  Assets:Bank:Checking     -1200.00 CNY
  Expenses:Insurance

2026-05-31 balance Assets:Bank:Checking 1000.00 CNY
  freq: "m"
```

Generated entries are appended inside the single managed block in
`cycle.bean`:

```beancount
pushtag #beancycle

poptag #beancycle
```

BeanCycle requires exactly one complete managed block and will not rewrite or
repair malformed `cycle.bean` files automatically.

## Safety Model

Dry-run and real execution share the same plan phase. BeanCycle checks that
`main.bean` includes `cycle.bean`, validates the current full ledger, validates
generated fragments, rejects duplicate transactions across the loaded ledger for
BeanCycle-managed schedules, rejects duplicate balances by account/currency
across the loaded ledger for BeanCycle-managed schedules, and only then commits
changes.

Transaction identity is `payee + narration + period`. Balance identity is
`account + currency + period`; the balance amount is not part of duplicate
identity, so updating the expected amount in `cycle_def.bean` does not create a
new recurring balance.

During a real run, entries are committed one at a time. Each commit uses
temporary-file replacement for `cycle.bean` and `cycle_def.bean`, reloads the
real ledger after writing, and restores that entry's file changes if final
validation fails.

## Development

```bash
uv run pytest
uv run ruff format .
uv run ruff check .
uv run pyright .
```

## License

BeanCycle is distributed under the MIT License.
