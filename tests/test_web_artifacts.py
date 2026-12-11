import os

import pytest
from fastapi import HTTPException

from atlas.interfaces import web
from atlas.interfaces.workspace_store import WorkspaceStore
from atlas.interfaces.project_artifacts import project_directory


@pytest.fixture
def environment(tmp_path, monkeypatch):
    store = WorkspaceStore(tmp_path)
    monkeypatch.setattr(web, "get_workspace_store", lambda: store)

    a = store.create_project("Projeto A")["id"]
    b = store.create_project("Projeto B")["id"]

    root_a = project_directory(store, a)
    root_b = project_directory(store, b)

    (root_a / "documento.txt").write_text(
        "Python ALFA_EXCLUSIVO",
        encoding="utf-8",
    )

    (root_b / "documento.txt").write_text(
        "Python BETA_EXCLUSIVO",
        encoding="utf-8",
    )

    return store, a, b, root_a, root_b


def test_inventory(environment):
    store, a, b, root_a, root_b = environment

    result = web.list_project_artifacts(a)

    assert result["count"] == 1
    assert result["entries"][0]["path"] == "documento.txt"


def test_excerpt(environment):
    store, a, b, root_a, root_b = environment

    result = web.read_project_artifact(a, "documento.txt")

    assert "ALFA_EXCLUSIVO" in result["content"]
    assert result["start_line"] == 1
    assert result["path"] == "documento.txt"


def test_search_project_isolation(environment):
    store, a, b, root_a, root_b = environment

    result = web.search_project_artifacts(a, "Python")

    assert len(result["results"]) == 1
    assert "ALFA_EXCLUSIVO" in str(result)
    assert "BETA_EXCLUSIVO" not in str(result)


def test_sensitive_files_not_listed(environment):
    store, a, b, root_a, root_b = environment

    for name in (".env", "credentials.json", "secret.pem", "binary.exe"):
        (root_a / name).write_text("Private", encoding="utf-8")

    result = web.list_project_artifacts(a)

    assert result["count"] == 1


@pytest.mark.parametrize("path", [
    "../documento.txt",
    "/documento.txt",
    "C:/Windows/documento.txt",
    "documento.txt:stream",
    ".env",
    "credentials.json",
    "folder/../documento.txt",
])
def test_invalid_paths(environment, path):
    store, a, b, root_a, root_b = environment

    with pytest.raises(HTTPException) as error:
        web.read_project_artifact(a, path)

    assert error.value.status_code == 400


def test_missing_project(environment):
    with pytest.raises(HTTPException) as error:
        web.list_project_artifacts("unknown")

    assert error.value.status_code == 404


def test_oversized_artifact(environment):
    store, a, b, root_a, root_b = environment

    (root_a / "large.txt").write_bytes(b"x" * 1_000_001)

    with pytest.raises(HTTPException) as error:
        web.read_project_artifact(a, "large.txt")

    assert error.value.status_code == 400


def test_hardlink_not_readable(environment):
    store, a, b, root_a, root_b = environment

    os.link(root_b / "documento.txt", root_a / "link.txt")

    with pytest.raises(HTTPException) as error:
        web.read_project_artifact(a, "link.txt")

    assert error.value.status_code == 400


def test_symbolic_link_not_readable(environment):
    store, a, b, root_a, root_b = environment

    try:
        (root_a / "link.txt").symlink_to(root_b / "documento.txt")
    except OSError:
        pytest.skip("Symbolic link creation unavailable on this host")

    with pytest.raises(HTTPException) as error:
        web.read_project_artifact(a, "link.txt")

    assert error.value.status_code == 400
