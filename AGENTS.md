# AGENTS.md - Modern Python Development Guide

**Project Type**: Independent Python application

## Project Setup

**Use uv for project management** - Fast, Rust-based tool for managing Python projects and dependencies.

## Essential Tools

**Ruff** - Single tool for formatting and linting. Replaces Black + flake8.

**pytest** - Standard for testing. Add pytest-randomly and pytest-cov plugins.

**Type hints** - Check with pyright.

## File Structure

```
project/
├── README.md              # Application overview, setup, and usage
├── DESIGN.md              # Product behavior and implementation specification
├── pyproject.toml         # Dependencies and project config
├── src/                  # Application package
│   └── beancycle/
│       ├── __init__.py
│       ├── cli.py        # CLI entry point if the app exposes one
│       ├── planner.py    # Dry-run and commit planning
│       ├── schedule.py   # Recurrence/date calculation
│       ├── ledger.py     # Beancount parsing and validation integration
│       ├── files.py      # Atomic file updates and include traversal
│       └── ...
└── tests/
    ├── fixtures/         # Beancount sample ledgers and cycle files
    │   └── *.bean
    └── test_*.py
```

**README.md content**:

- What the application does
- Setup and development commands
- Core usage examples
- Testing and quality-check commands

## CLI Entry Template

If the application exposes a CLI, use **Cyclopts** for the command surface:

```python
#!/usr/bin/env python3
"""
Application CLI purpose in one line.

Detailed explanation of what the command does, when to use it,
and any important considerations. This appears in --help.
"""

import sys
from pathlib import Path
from datetime import datetime, timezone
from cyclopts import App

app = App(help="Brief application CLI description for help text")


@app.default
def main(
    input_file: Path,
    *,
    output: Path | None = None,
    verbose: bool = False,
) -> None:
    """
    Main command description shown in help.
    
    Args:
        input_file: Input file path description
        output: Output file path (optional)
        verbose: Enable verbose output
    """
    if verbose:
        print(f"Processing {input_file}...")
    
    # Processing logic - explain the approach in comments
    result = process(input_file)
    
    if output:
        output.write_text(result)
        print(f"✓ Saved to {output}")
    else:
        print(result)


def process(input_file: Path) -> str:
    """
    Core processing logic.
    
    Explain the algorithm or approach here:
    1. Step one explanation
    2. Step two explanation
    
    Args:
        input_file: Path to process
        
    Returns:
        Processed result string
    """
    # Implementation with inline comments for complex logic
    data = input_file.read_text()
    
    # Complex logic should have explanation comments
    result = data.upper()  # Simple operations don't need comments
    
    return result


if __name__ == "__main__":
    app()
```

## Documentation Rules

Keep documentation close to the application:

1. **README.md** - Application overview, setup, and common workflows
2. **Module docstring** - Module purpose and usage overview
3. **Function docstrings** - What the function does, args, returns
4. **CLI help text** - Via Cyclopts annotations and help parameters when a CLI exists
5. **Inline comments** - Explain WHY for complex logic, not WHAT

**Example of good comments**:
```python
# Calculate hash to detect duplicates (approach X chosen over Y because...)
hash_value = compute_hash(data)

# NOT this:
# Calculate hash
hash_value = compute_hash(data)
```

## Running the Application

```bash
# Get help if a CLI exists
uv run beancycle --help

# Run the application
uv run beancycle

# Run tests
uv run pytest
```

## Agent Behavior Rules

### CRITICAL: Branch First - Never Work on Main

**ALWAYS create a new branch before any modifications:**

```bash
# For new feature
git checkout -b add-feature-name

# For fixing existing behavior
git checkout -b fix-issue-name

# For updates
git checkout -b update-area-name
```

**Workflow**:
1. Check current branch: `git branch --show-current`
2. If on main → STOP → Create branch first
3. Make changes on the new branch
4. Test thoroughly
5. Run quality checks: `uv run ruff format .`, `uv run ruff check .` and `uv run pyright .`
6. Commit with clear message
7. Push and create PR/MR

**Never**:
- ❌ `git commit` on main branch
- ❌ Modify files without creating branch first
- ❌ Push directly to main

**Always**:
- ✓ Create descriptive branch name
- ✓ One logical change per branch
- ✓ Test before committing
- ✓ Run ruff and pyright after modifications

## Code Patterns

**String formatting** - Use f-strings: `f"Hello {name}"`, never % or .format()

**File paths** - Use pathlib.Path, not string concatenation

**Data objects** - Use Pydantic or @dataclass decorator

**Immutable constants** - Use enum.Enum

**Datetime** - Always use timezone-aware: `datetime.now(timezone.utc)`

**External commands** - Use subprocess.run(), not os.system()

**Directory listing** - Use os.scandir() or Path.iterdir(), not os.listdir()

**Debugging** - Use breakpoint(), not print()

## Application Design

**CLI frameworks** - Typer or Cyclopts for modern apps. argparse for stdlib-only.

**HTTP clients** - Use httpx or aiohttp. Avoid urllib.request and requests.

**Logging** - Use loguru or structlog with structured output. Not print().

**Config** - Environment variables for runtime, TOML files for static config.

**Async** - Use async/await with libraries that support it. Never mix sync I/O in async code.

## Data Formats

**Preferred**:
- JSON for data exchange
- SQLite for databases and app storage
- Parquet for large tabular data
- TOML for configuration

**Avoid**:
- CSV (use SQLite or Parquet instead)
- YAML (use TOML or JSON)
- INI (use TOML)

**CSV handling** - If required, use DuckDB, not csv module.

## Distribution

Package the application as a wheel with entry points in `pyproject.toml`.
Users can install with `pipx install` or `uv tool install` if the app exposes a CLI.

**Example pyproject.toml entry points**:
```toml
[project.scripts]
beancycle = "beancycle.cli:app"
```

## Security

**Requirements files** - Always include hashes. Set `generate-hashes = true` in pyproject.toml

## Key Dependencies

- **uv** - Project and dependency management
- **ruff** - Formatting and linting
- **pytest** + pytest-randomly + pytest-cov - Testing
- **pyright** - Type checking
- **cyclopts** - CLI framework (modern, type-hint based)
- **rich** - Beautiful terminal output (optional)
- **httpx** - HTTP client if needed
- **pydantic** - Data validation if needed

## Application Development Tips

**Keep boundaries clear** - Separate CLI, domain logic, storage, and integration code.

**Shared utilities** - Put reusable helpers inside the application package.

**Consistent CLI style** - Use clear command and option patterns via Cyclopts when a CLI exists.

**Self-documenting** - All usage info in --help, all logic explained in docstrings/comments.

**Testing application logic**:
```python
# tests/test_processing.py
import pytest
from pathlib import Path
from beancycle.processing import process

def test_process():
    # Test the core logic directly where possible
    input_path = Path("test_input.txt")
    input_path.write_text("test data")
    
    result = process(input_path)
    assert result == "expected output"
    
    input_path.unlink()
```

**README.md maintenance**:
- Keep setup, usage, and development commands current
- Document user-facing workflows, not internal implementation trivia

## Quick Commands

```bash
# FIRST: Check you're not on main!
git branch --show-current

# If on main, create branch:
git checkout -b add-feature-name

# Create new project
uv init beancycle
cd beancycle

# Add dependencies
uv add cyclopts rich

# Run the app CLI
uv run beancycle --help

# Test the application
uv run pytest

# Commit (on your branch!)
git add .
git commit -m "Add feature: brief description"
```

## Sharing Dependencies

Add to `pyproject.toml`:
```toml
[project]
dependencies = [
    "cyclopts",
    "rich",       # Better terminal output
    "httpx",      # If the app needs HTTP
]

[tool.uv]
dev-dependencies = [
    "pytest",
    "pytest-randomly",
    "ruff",
    "pyright",
]
```

## Anti-Patterns to Avoid

❌ Working directly on main branch
❌ Making changes without creating branch first
❌ Using system Python
❌ Manual virtual environment management
❌ String formatting with % or .format()
❌ Naive datetime objects without timezones
❌ Using print() for logging in production code
❌ CSV for new projects
❌ YAML for configuration
❌ os.listdir() instead of os.scandir()
❌ Synchronous I/O in async code
❌ Requirements without hashes
❌ Creating fragmented per-feature README files when code docs or the main README fit better
❌ Putting documentation outside of code
❌ Using Typer instead of Cyclopts for new CLI surfaces
