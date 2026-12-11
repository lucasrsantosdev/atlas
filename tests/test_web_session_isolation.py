from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from atlas.core.app import Atlas
from atlas.interfaces import web
from atlas.memory import SessionMemory, ConversationRole
from atlas.models.router import ModelRouterError


@pytest.fixture
def environment(monkeypatch, tmp_path):
    prompts = []

    class Router:
        def generate(self, prompt, **kwargs):
            prompts.append(prompt)
            return SimpleNamespace(response="Resposta de teste")

    atlas = Atlas.__new__(Atlas)
    atlas.identity_context = "Atlas"
    atlas.model_router = Router()
    atlas.session_memory = SessionMemory()

    store = web.WorkspaceStore(tmp_path)
    monkeypatch.setattr(web, "get_workspace_store", lambda: store)
    monkeypatch.setattr(web, "get_atlas", lambda: atlas)

    return atlas, prompts


def new_conversation():
    return web.create_conversation(
        web.ConversationCreate(model_id="primary")
    )["id"]


def send(cid, text):
    return web.chat(
        cid,
        web.ChatMessage(content=text),
    )


def test_two_conversations_isolated(environment):
    atlas, prompts = environment

    a = new_conversation()
    b = new_conversation()

    send(a, "MARCADOR_EXCLUSIVO_A")
    send(b, "MARCADOR_EXCLUSIVO_B")
    send(a, "CONTINUACAO_A")

    assert "MARCADOR_EXCLUSIVO_A" not in prompts[1]
    assert "MARCADOR_EXCLUSIVO_A" in prompts[2]
    assert "MARCADOR_EXCLUSIVO_B" not in prompts[2]

    assert len(web.get_messages(a)) == 4
    assert len(web.get_messages(b)) == 2
    assert len(atlas.session_memory) == 0


def test_explicit_empty_session_not_global(environment):
    atlas, prompts = environment

    atlas.session_memory.add(
        role=ConversationRole.USER,
        content="CONTEXTO_GLOBAL",
    )

    isolated = SessionMemory()

    atlas.process_message(
        "Mensagem isolada",
        session_memory=isolated,
    )

    assert "CONTEXTO_GLOBAL" not in prompts[-1]
    assert len(isolated) == 2
    assert len(atlas.session_memory) == 1


def test_default_cli_session_preserved(environment):
    atlas, prompts = environment

    atlas.process_message("PRIMEIRO_TURNO")
    atlas.process_message("SEGUNDO_TURNO")

    assert "PRIMEIRO_TURNO" in prompts[-1]
    assert len(atlas.session_memory) == 4


def test_failed_generation_does_not_save_turn(environment):
    atlas, _ = environment
    cid = new_conversation()

    def fail(*args, **kwargs):
        raise ModelRouterError("Falha simulada")

    atlas.model_router.generate = fail

    with pytest.raises(ModelRouterError):
        send(cid, "Mensagem que falhou")

    assert web.get_messages(cid) == []
    assert len(atlas.session_memory) == 0


def test_empty_generation_does_not_save_turn(environment):
    atlas, _ = environment
    cid = new_conversation()

    atlas.model_router.generate = lambda *a, **k: SimpleNamespace(
        response=" "
    )

    with pytest.raises(ModelRouterError):
        send(cid, "Mensagem de teste")

    assert web.get_messages(cid) == []
    assert len(atlas.session_memory) == 0


def test_missing_conversation(environment):
    with pytest.raises(HTTPException) as exc:
        send("unknown", "Mensagem")

    assert exc.value.status_code == 404


def test_conversation_snapshot(environment):
    cid = new_conversation()
    send(cid, "Mensagem")

    snapshot = web.get_conversation(cid)
    snapshot["messages"].clear()

    assert len(web.get_messages(cid)) == 2
    assert web.get_messages(cid)[0]["created_at"]
