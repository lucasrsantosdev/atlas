from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from atlas.interfaces import web
from atlas.models.runtime import OllamaRuntime, ModelRuntimeError
from atlas.models.runtime import ollama


def test_model_status_online(monkeypatch):
    runtime = OllamaRuntime()

    def names(path):
        if path == "/api/tags":
            return ["qwen2.5:3b", "gemma4:e4b"]
        return ["gemma4:e4b"]

    monkeypatch.setattr(runtime, "_local_model_names", names)

    status = runtime.local_model_status()

    assert status["online"] is True
    assert status["running_verified"] is True
    assert status["running_models"] == ["gemma4:e4b"]
    assert len(status["installed_models"]) == 2


def test_model_status_offline(monkeypatch):
    runtime = OllamaRuntime()

    def fail(path):
        raise ModelRuntimeError("Offline")

    monkeypatch.setattr(runtime, "_local_model_names", fail)

    status = runtime.local_model_status()

    assert status["online"] is False
    assert status["running_models"] == []
    assert status["running_verified"] is False


def test_running_status_failure(monkeypatch):
    runtime = OllamaRuntime()

    def names(path):
        if path == "/api/tags":
            return ["qwen2.5:3b"]
        raise ModelRuntimeError("Unavailable")

    monkeypatch.setattr(runtime, "_local_model_names", names)

    status = runtime.local_model_status()

    assert status["online"] is True
    assert status["running_verified"] is False


def test_native_inventory_parsing(monkeypatch):
    runtime = OllamaRuntime()

    payload = b'{"models":[{"name":"gemma4:e4b"},{"model":"qwen2.5:3b"}]}'

    monkeypatch.setattr(
        ollama,
        "build_opener",
        lambda *a: SimpleNamespace(
            open=lambda *a, **k: BytesIO(payload)
        ),
    )

    assert runtime._local_model_names("/api/tags") == [
        "gemma4:e4b", "qwen2.5:3b"
    ]


def test_remote_status_not_allowed():
    runtime = OllamaRuntime(host="http://example.com")

    with pytest.raises(ModelRuntimeError):
        runtime._local_model_names("/api/tags")


def test_api_model_status(monkeypatch):
    runtime = OllamaRuntime()

    monkeypatch.setattr(
        runtime,
        "_local_model_names",
        lambda path: ["qwen2.5:3b"],
    )

    route = SimpleNamespace(runtime=runtime)

    monkeypatch.setattr(
        web,
        "get_atlas",
        lambda: SimpleNamespace(
            model_router=SimpleNamespace(
                get_route=lambda role: route
            )
        ),
    )

    assert web.models_status()["online"] is True
    assert web.models_status()["running_verified"] is True
    assert web.models_status()["running_models"] == ["qwen2.5:3b"]


def test_model_lookup(monkeypatch):
    monkeypatch.setattr(
        web,
        "models",
        lambda: [{"id": "primary", "enabled": True}],
    )

    assert web.get_model("primary")["enabled"] is True

    with pytest.raises(HTTPException) as error:
        web.get_model("unknown")

    assert error.value.status_code == 404
