from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from atlas.core.app import Atlas
from atlas.memory import SessionMemory
from atlas.interfaces import web
from atlas.interfaces.workspace_store import WorkspaceStore
from atlas.interfaces.project_context import (
    ProjectContextStore,
    MemoryCreate,
    MemoryUpdate,
    AgentConfigUpdate,
    AgentSkill,
)


@pytest.fixture
def environment(tmp_path, monkeypatch):
    store = WorkspaceStore(tmp_path)
    monkeypatch.setattr(web, "get_workspace_store", lambda: store)
    a = store.create_project("Projeto A")["id"]
    b = store.create_project("Projeto B")["id"]
    return store, a, b


def remember(project_id, value="Python arquitetura"):
    return web.create_memory(
        MemoryCreate(
            project_id=project_id,
            type="project_state",
            key="stack",
            value=value,
            source="user",
        )
    )


def test_memory_persists(environment):
    store, a, b = environment
    memory = remember(a)
    reopened = ProjectContextStore(WorkspaceStore(store.root))
    assert reopened.get_memory(memory["id"]) == memory


def test_memory_project_isolation(environment):
    store, a, b = environment
    remember(a, "Python ALFA_EXCLUSIVO")
    remember(b, "Python BETA_EXCLUSIVO")

    assert len(web.list_memories(a)) == 1
    assert len(web.list_memories(b)) == 1

    context = ProjectContextStore(store).build_context(a, "Python")
    assert "ALFA_EXCLUSIVO" in context
    assert "BETA_EXCLUSIVO" not in context


def test_memory_update(environment):
    store, a, b = environment
    memory = remember(a)
    updated = web.update_memory(
        memory["id"], MemoryUpdate(value="Nova arquitetura")
    )
    assert updated["value"] == "Nova arquitetura"
    assert updated["project_id"] == a


def test_memory_scope_cannot_change(environment):
    store, a, b = environment
    memory = remember(a)

    with pytest.raises(HTTPException) as error:
        web.update_memory(
            memory["id"], MemoryUpdate(project_id=b)
        )

    assert error.value.status_code == 400


def test_deleted_memory_not_retrieved(environment):
    store, a, b = environment
    memory = remember(a)
    assert web.delete_memory(memory["id"]) == {"deleted": True}
    assert web.list_memories(a) == []


def test_unknown_project_rejected(environment):
    with pytest.raises(HTTPException) as error:
        remember("unknown")
    assert error.value.status_code == 404


def test_invalid_memory_type_rejected(environment):
    store, a, b = environment

    with pytest.raises(ValidationError):
        MemoryCreate(
            project_id=a,
            type="invalid",
            key="stack",
            value="Python",
            source="user",
        )


def test_config_persistence_and_scope(environment):
    store, a, b = environment

    web.save_agent_config(
        a,
        AgentConfigUpdate(
            instructions="Use respostas tecnicas",
            skills=[
                AgentSkill(name="SQL", content="Use CTEs"),
                AgentSkill(
                    name="Disabled",
                    content="MARCADOR_DESATIVADO",
                    enabled=False,
                ),
            ],
        ),
    )

    reopened = ProjectContextStore(WorkspaceStore(store.root))
    config = reopened.get_config(a)
    assert len(config["skills"]) == 2
    assert reopened.get_config(b)["skills"] == []

    context = reopened.build_context(a, "SQL")
    assert "Use CTEs" in context
    assert "MARCADOR_DESATIVADO" not in context


def test_duplicate_skill_rejected(environment):
    store, a, b = environment

    with pytest.raises(HTTPException) as error:
        web.save_agent_config(
            a,
            AgentConfigUpdate(
                skills=[
                    AgentSkill(name="SQL"),
                    AgentSkill(name="sql"),
                ],
            ),
        )

    assert error.value.status_code == 400


def test_core_receives_only_active_project_context(environment, monkeypatch):
    store, a, b = environment
    prompts = []

    class Router:
        def generate(self, prompt, **kwargs):
            prompts.append(prompt)
            return SimpleNamespace(response="Resposta")

    atlas = Atlas.__new__(Atlas)
    atlas.identity_context = "Atlas"
    atlas.model_router = Router()
    atlas.session_memory = SessionMemory()

    monkeypatch.setattr(web, "get_atlas", lambda: atlas)

    remember(a, "Python MARCADOR_ALFA")
    remember(b, "Python MARCADOR_BETA")

    conv_a = web.create_conversation(
        web.ConversationCreate(project_id=a)
    )
    conv_b = web.create_conversation(
        web.ConversationCreate(project_id=b)
    )

    web.chat(conv_a["id"], web.ChatMessage(content="Python"))
    web.chat(conv_b["id"], web.ChatMessage(content="Python"))

    assert "MARCADOR_ALFA" in prompts[0]
    assert "MARCADOR_BETA" not in prompts[0]
    assert "MARCADOR_BETA" in prompts[1]
    assert "MARCADOR_ALFA" not in prompts[1]

    assert web.get_messages(conv_a["id"])[0]["content"] == "Python"
    assert len(atlas.session_memory) == 0
