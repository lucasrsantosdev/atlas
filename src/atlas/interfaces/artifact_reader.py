"""Safe, bounded artifact discovery and direct reads for RAGNES.

This module returns workspace-relative provenance and never follows symlinks.
It does not modify files or grant any tool permissions.
"""
import stat
from itertools import islice
from pathlib import Path, PureWindowsPath
from typing import Any

MAX_INVENTORY_ENTRIES = 200
MAX_INVENTORY_DEPTH = 3
MAX_ARTIFACT_BYTES = 1_000_000
MAX_EXCERPT_LINES = 200
MAX_EXCERPT_CHARS = 20_000
SKIPPED_DIRECTORIES = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".mosaic",
}


def _workspace_root(workspace: str | Path) -> Path:
    try:
        root = Path(workspace).resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ValueError("The active workspace does not exist") from exc
    if not root.is_dir():
        raise ValueError("The active workspace must be a directory")
    return root


ALLOWED_SUFFIXES = {
    ".txt", ".md", ".rst", ".csv", ".json",
    ".yaml", ".yml", ".py", ".sql", ".js",
    ".jsx", ".ts", ".tsx", ".html", ".css",
    ".toml", ".xml",
}

MAX_SCAN_ENTRIES = 2000

SENSITIVE_NAMES = {
    "credentials", "secrets", "passwords",
    "token", "tokens", "id_rsa", "id_ed25519",
    "service_account", "service-account",
}

def _allowed_component(name):
    if not name or name.startswith("."):
        return False

    if name.endswith((".", " ")):
        return False

    if any(ord(char) < 32 for char in name):
        return False

    if ":" in name or PureWindowsPath(name).is_reserved():
        return False

    if name.casefold() in SKIPPED_DIRECTORIES:
        return False

    if Path(name).stem.casefold() in SENSITIVE_NAMES:
        return False

    return True


def _safe_entry(path):
    try:
        info = path.lstat()
    except OSError:
        return False

    if stat.S_ISLNK(info.st_mode):
        return False

    if getattr(info, "st_file_attributes", 0) & 0x400:
        return False

    if stat.S_ISDIR(info.st_mode):
        return True

    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def _resolve_workspace_file(root, relative_path):
    if not isinstance(relative_path, str) or len(relative_path) > 1024:
        raise ValueError("Invalid artifact path")

    if chr(92) in relative_path or chr(0) in relative_path:
        raise ValueError("Invalid artifact path")

    parts = relative_path.split("/")

    if not parts or len(parts) > MAX_INVENTORY_DEPTH:
        raise ValueError("Artifact path exceeds depth limit")

    if not all(_allowed_component(part) for part in parts):
        raise ValueError("Artifact path not allowed")

    if Path(parts[-1]).suffix.casefold() not in ALLOWED_SUFFIXES:
        raise ValueError("Unsupported artifact type")

    current = root

    for part in parts:
        current = current / part

        if not _safe_entry(current):
            raise ValueError("Artifact entry not allowed")

    resolved = current.resolve(strict=True)

    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError("Artifact outside workspace") from exc

    if not resolved.is_file():
        raise ValueError("Regular file required")

    return resolved


def _read_text(path):
    if not _safe_entry(path) or not path.is_file():
        raise ValueError("Artifact entry not allowed")

    with path.open("rb") as stream:
        raw = stream.read(MAX_ARTIFACT_BYTES + 1)

    if len(raw) > MAX_ARTIFACT_BYTES:
        raise ValueError("Artifact exceeds size limit")

    return raw.decode("utf-8-sig")


def list_workspace_artifacts(
    workspace: str | Path,
    *,
    max_entries: int = MAX_INVENTORY_ENTRIES,
    max_depth: int = MAX_INVENTORY_DEPTH,
) -> dict[str, Any]:
    """Return bounded metadata for regular files; file contents are never read."""
    if not 1 <= max_entries <= MAX_INVENTORY_ENTRIES:
        raise ValueError(f"max_entries must be between 1 and {MAX_INVENTORY_ENTRIES}")
    if not 1 <= max_depth <= MAX_INVENTORY_DEPTH:
        raise ValueError(f"max_depth must be between 1 and {MAX_INVENTORY_DEPTH}")

    root = _workspace_root(workspace)
    entries: list[dict[str, Any]] = []
    truncated = False
    remaining = MAX_SCAN_ENTRIES

    def walk(directory: Path, depth: int) -> None:
        nonlocal truncated, remaining

        if remaining <= 0:
            truncated = True
            return
        try:
            children = list(islice(directory.iterdir(), remaining + 1))

            if len(children) > remaining:
                truncated = True
                children = children[:remaining]

            remaining -= len(children)
            children.sort(key=lambda item: item.name.casefold())
        except OSError:
            return
        for child in children:
            if not _safe_entry(child) or not _allowed_component(child.name):
                continue
            if child.is_dir():
                if depth < max_depth and child.name.casefold() not in SKIPPED_DIRECTORIES:
                    walk(child, depth + 1)
                continue
            if not child.is_file() or child.suffix.casefold() not in ALLOWED_SUFFIXES:
                continue
            try:
                relative = child.relative_to(root).as_posix()
                size = child.stat().st_size
            except (OSError, ValueError):
                continue
            if len(entries) >= max_entries:
                truncated = True
                return
            entries.append({
                "path": relative,
                "name": child.name,
                "suffix": child.suffix.lower(),
                "size_bytes": size,
            })

    walk(root, 1)
    return {
        "workspace": ".",
        "entries": entries,
        "count": len(entries),
        "truncated": truncated,
        "max_depth": max_depth,
    }


def read_workspace_excerpt(
    workspace: str | Path,
    relative_path: str,
    *,
    start_line: int = 1,
    max_lines: int = MAX_EXCERPT_LINES,
    max_chars: int = MAX_EXCERPT_CHARS,
) -> dict[str, Any]:
    """Read a bounded UTF-8 excerpt with workspace-relative line provenance."""
    if start_line < 1:
        raise ValueError("start_line must be at least 1")
    if not 1 <= max_lines <= MAX_EXCERPT_LINES:
        raise ValueError(f"max_lines must be between 1 and {MAX_EXCERPT_LINES}")
    if not 1 <= max_chars <= MAX_EXCERPT_CHARS:
        raise ValueError(f"max_chars must be between 1 and {MAX_EXCERPT_CHARS}")

    root = _workspace_root(workspace)
    path = _resolve_workspace_file(root, relative_path)
    if path.stat().st_size > MAX_ARTIFACT_BYTES:
        raise ValueError("Artifact exceeds the direct-read limit")

    try:
        content = _read_text(path)
    except (OSError, UnicodeError) as exc:
        raise ValueError("Artifact must be a readable UTF-8 text file") from exc

    lines = content.splitlines()
    selected = lines[start_line - 1 : start_line - 1 + max_lines]
    excerpt = "\n".join(selected)
    truncated = start_line - 1 + len(selected) < len(lines)
    if len(excerpt) > max_chars:
        excerpt = excerpt[:max_chars]
        truncated = True

    end_line = start_line - 1 + len(selected)
    return {
        "path": path.relative_to(root).as_posix(),
        "start_line": start_line,
        "end_line": end_line,
        "content": excerpt,
        "truncated": truncated,
        "total_lines": len(lines),
        "size_bytes": path.stat().st_size,
    }
