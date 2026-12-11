"""Read-only artifact access within managed local workspaces."""

from uuid import UUID

from atlas.interfaces.artifact_reader import (
    _safe_entry,
    list_workspace_artifacts,
    read_workspace_excerpt,
)
from atlas.interfaces.artifact_search import search_workspace_artifacts


def project_directory(store, project_id):
    project = store.get_project(project_id)
    pid = project["id"]

    if pid != "atlas":
        try:
            if str(UUID(pid)) != pid:
                raise ValueError("Invalid project identifier")
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("Invalid project identifier") from exc

    root = store.root

    if not _safe_entry(root) or not root.is_dir():
        raise ValueError("Invalid workspace root")

    base = root / "workspaces"
    target = base / pid

    for directory in (base, target):
        directory.mkdir(exist_ok=True)

        if not _safe_entry(directory) or not directory.is_dir():
            raise ValueError("Linked directories are not allowed")

    resolved = target.resolve(strict=True)

    if resolved.parent != base.resolve(strict=True):
        raise ValueError("Workspace outside managed root")

    return resolved


def inventory(store, project_id):
    return list_workspace_artifacts(
        project_directory(store, project_id)
    )


def excerpt(store, project_id, path, start_line=1, max_lines=200):
    return read_workspace_excerpt(
        project_directory(store, project_id),
        path,
        start_line=start_line,
        max_lines=max_lines,
    )


def search_files(store, project_id, query, max_results=10):
    if not isinstance(query, str) or not query.strip() or len(query) > 2000:
        raise ValueError("Invalid search query")

    return search_workspace_artifacts(
        project_directory(store, project_id),
        query,
        max_results=max_results,
    )
