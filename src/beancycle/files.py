"""File handling helpers for include traversal and atomic writes."""

from __future__ import annotations

import os
import re
import tempfile
from glob import glob, has_magic
from pathlib import Path

from beancycle.errors import BeanCycleError

INCLUDE_RE = re.compile(r'^\s*include\s+"([^"]+)"\s*(?:;.*)?$')


def read_text(path: Path) -> str:
    """Read UTF-8 text from a required file."""
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise BeanCycleError(f"Required file does not exist: {path}") from exc
    except OSError as exc:
        raise BeanCycleError(f"Cannot read {path}: {exc}") from exc


def require_included(main_file: Path, target_file: Path) -> None:
    """Ensure ``main_file`` directly or indirectly includes ``target_file``."""
    main = main_file.resolve()
    target = target_file.resolve()
    visited: set[Path] = set()

    def visit(path: Path) -> bool:
        path = path.resolve()
        if path in visited:
            return False
        visited.add(path)
        text = read_text(path)
        for line in text.splitlines():
            match = INCLUDE_RE.match(line)
            if match is None:
                continue
            include_paths = _included_paths(path.parent, match.group(1))
            if target in include_paths:
                return True
            for include_path in include_paths:
                if visit(include_path):
                    return True
        return False

    if main == target:
        return
    if not visit(main):
        raise BeanCycleError(
            f'{main_file} must include "{target_file.name}" before BeanCycle can write.'
        )


def _included_paths(parent: Path, include: str) -> list[Path]:
    """Resolve a beancount include path, including glob patterns."""
    include_path = Path(include)
    base = include_path if include_path.is_absolute() else parent / include_path
    if not has_magic(str(include_path)):
        resolved = base.resolve()
        if not resolved.exists():
            raise BeanCycleError(f"Included file does not exist: {resolved}")
        return [resolved]

    matches = [Path(match).resolve() for match in glob(str(base), recursive=True)]
    if not matches:
        raise BeanCycleError(f"Included file pattern does not match any files: {base}")
    return sorted(matches)


def atomic_write(path: Path, content: str) -> None:
    """Replace a file with UTF-8 content using a temporary file and rename."""
    path = path.resolve()
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except OSError as exc:
        try:
            tmp_path.unlink(missing_ok=True)
        finally:
            raise BeanCycleError(f"Cannot write {path}: {exc}") from exc
