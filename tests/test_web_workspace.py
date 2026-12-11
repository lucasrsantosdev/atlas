import sqlite3

import pytest
from fastapi import HTTPException

from atlas.interfaces import web
from atlas.interfaces.workspace_store import WorkspaceStore


@pytest.fixture
def store(tmp_path, monkeypatch):
    instance = WorkspaceStore(tmp_path)
    monkeypatch.setattr(web, "get_workspace_store", lambda: instance)
    return instance


def test_default_project(store):
    assert store.get_project("atlas")["name"] == "ATLAS.IA"


def test_project_persists_after_reopen(store):
    p = web.create_project(web.ProjectCreate(name="SAVOYA"))

    recovered = WorkspaceStore(store.root).get_project(p["id"])
    assert recovered == p


def test_project_notes_persist(store):
    p = web.create_project(web.ProjectCreate(name="Demo"))

    web.update_project(
        p["id"],
        web.ProjectUpdate(metadata={"notes": "Decisao de teste"}),
    )

    recovered = WorkspaceStore(store.root).get_project(p["id"])
    assert recovered["metadata"]["notes"] == "Decisao de teste"


def test_client_workspace_path_is_ignored(store):
    p = web.create_project(
        web.ProjectCreate(name="Demo", workspace="../../private")
    )

    assert p["workspace"] == "workspaces/" + p["id"]


def test_conversation_and_messages_persist(store):
    c = web.create_conversation(web.ConversationCreate(title="Teste"))

    store.append_turn(c["id"], "Pergunta", "Resposta")

    recovered = WorkspaceStore(store.root).get_conversation(c["id"])

    assert recovered["title"] == "Teste"
    assert [m["content"] for m in recovered["messages"]] == [
        "Pergunta", "Resposta"
    ]


def test_message_order_persists(store):
    c = store.create_conversation("atlas", "Teste")

    store.append_turn(c["id"], "A", "B")
    store.append_turn(c["id"], "C", "D")

    recovered = WorkspaceStore(store.root).get_conversation(c["id"])

    assert [m["content"] for m in recovered["messages"]] == [
        "A", "B", "C", "D"
    ]


def test_atomic_message_pair(store):
    c = store.create_conversation("atlas", "Teste")

    with pytest.raises(sqlite3.IntegrityError):
        store.append_turn(c["id"], "Mensagem", "")

    assert store.get_conversation(c["id"])["messages"] == []


def test_unknown_project_rejected(store):
    with pytest.raises(HTTPException) as error:
        web.create_conversation(
            web.ConversationCreate(project_id="unknown")
        )

    assert error.value.status_code == 404


def test_project_with_conversations_not_deleted(store):
    p = store.create_project("Demo")
    store.create_conversation(p["id"], "Teste")

    with pytest.raises(HTTPException) as error:
        web.delete_project(p["id"])

    assert error.value.status_code == 409


def test_default_project_protected(store):
    with pytest.raises(HTTPException) as error:
        web.delete_project("atlas")

    assert error.value.status_code == 409


def test_empty_project_can_be_deleted(store):
    p = store.create_project("Demo")

    assert web.delete_project(p["id"]) == {"deleted": True}

    with pytest.raises(KeyError):
        store.get_project(p["id"])


def test_update_conversation(store):
    c = store.create_conversation("atlas", "Antes")

    updated = web.update_conversation(
        c["id"],
        web.ConversationUpdate(title="Depois", model_id="primary"),
    )

    assert updated["title"] == "Depois"
    assert updated["model_id"] == "primary"


def test_unknown_model_update_rejected(store):
    c = store.create_conversation("atlas", "Teste")

    with pytest.raises(HTTPException) as error:
        web.update_conversation(
            c["id"],
            web.ConversationUpdate(model_id="unknown"),
        )

    assert error.value.status_code == 400
