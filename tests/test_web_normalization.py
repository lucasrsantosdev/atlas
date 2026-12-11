from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from atlas.core.app import Atlas
from atlas.interfaces import web


def test_core_current_host_time():
    captured = {}
    sentinel = object()

    def generate(prompt, **kwargs):
        captured.update(kwargs)
        return sentinel

    atlas = SimpleNamespace(
        identity_context="Atlas official identity",
        model_router=SimpleNamespace(generate=generate),
    )

    before = datetime.now().astimezone().replace(microsecond=0)
    result = Atlas.generate(atlas, "Qual a data de hoje?")
    after = datetime.now().astimezone()

    assert result is sentinel

    system = captured["system_prompt"]

    assert "Atlas official identity" in system

    value = system.split(
        "Data e hora atuais do computador: ", 1
    )[1].splitlines()[0].removesuffix(".")

    observed = datetime.fromisoformat(value)

    assert observed.tzinfo is not None
    assert before <= observed <= after


def test_model_metadata(monkeypatch):
    route = SimpleNamespace(
        model_name="qwen2.5:3b",
        runtime=SimpleNamespace(provider="ollama"),
    )

    router = SimpleNamespace(get_route=lambda role: route)

    monkeypatch.setattr(
        web, "get_atlas",
        lambda: SimpleNamespace(model_router=router),
    )

    model = web.models()[0]

    assert model["id"] == "primary"
    assert model["enabled"] is True
    assert model["model_name"] == "qwen2.5:3b"
    assert model["provider"] == "ollama"


def test_no_router(monkeypatch):
    monkeypatch.setattr(
        web, "get_atlas",
        lambda: SimpleNamespace(model_router=None),
    )

    assert web.models() == []


def test_conversation_model(monkeypatch, tmp_path):
    store = web.WorkspaceStore(tmp_path)
    monkeypatch.setattr(web, "get_workspace_store", lambda: store)

    conversation = web.create_conversation(
        web.ConversationCreate(
            title="Regression",
            model_id="primary",
        )
    )

    assert conversation["model_id"] == "primary"


def test_reject_unknown_model():
    with pytest.raises(HTTPException) as error:
        web.create_conversation(
            web.ConversationCreate(model_id="unknown")
        )

    assert error.value.status_code == 400
