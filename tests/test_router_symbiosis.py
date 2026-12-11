from types import SimpleNamespace

import pytest

from atlas.models import ModelRouter, ModelRouterError, ModelRequest
from atlas.models.runtime import (
    GenerationResult,
    ModelRuntime,
    ModelRuntimeError,
    OllamaRuntime,
    RuntimeHealth,
)

from atlas.knowledge.enterprise import Principal
from atlas.knowledge.multidomain import MultiDomainKnowledge


class FakeRuntime(ModelRuntime):
    def __init__(self, response="OK", fail=False):
        self.response = response
        self.fail = fail
        self.calls = 0
        self.requests = []

    @property
    def provider(self):
        return "fake"

    def health(self):
        return RuntimeHealth(True, "fake", "ready")

    def generate(self, model, prompt, *, system_prompt=None):
        self.calls += 1

        if self.fail:
            raise ModelRuntimeError("Simulated failure")

        return GenerationResult(model, self.response, "fake")

    def generate_request(self, model, request):
        self.requests.append(request)
        return super().generate_request(model, request)


def register(router, role, runtime, **kwargs):
    router.register(
        role=role,
        model_name=role,
        runtime=runtime,
        **kwargs,
    )


def test_default_request_is_local():
    assert ModelRequest("Atlas").privacy == "local_only"


def test_capability_selection():
    router = ModelRouter()
    fast = FakeRuntime()
    code = FakeRuntime()

    register(
        router, "fast", fast,
        local=True, capabilities={"fast"}
    )
    register(
        router, "code", code,
        local=True, capabilities={"code"}
    )

    result = router.generate_request(
        ModelRequest("Python", capabilities=frozenset({"code"}))
    )

    assert result.model == "code"
    assert fast.calls == 0


def test_preferred_model_over_priority():
    router = ModelRouter()

    register(router, "primary", FakeRuntime(), local=True, priority=1)
    register(router, "enterprise", FakeRuntime(), local=True, priority=100)

    result = router.generate_request(
        ModelRequest("Atlas", preferred_role="enterprise")
    )

    assert result.model == "enterprise"


def test_local_fallback():
    router = ModelRouter(retries=0)
    primary = FakeRuntime(fail=True)
    backup = FakeRuntime()

    register(router, "primary", primary, local=True, priority=1)
    register(router, "backup", backup, local=True, priority=2)

    result = router.generate_request(ModelRequest("Atlas"))

    assert result.model == "backup"
    assert primary.calls == 1
    assert backup.calls == 1


@pytest.mark.parametrize(
    "privacy", ["local_only", "local_preferred"]
)
def test_private_requests_never_use_external_route(privacy):
    router = ModelRouter(retries=0)
    remote = FakeRuntime()

    register(router, "local", FakeRuntime(fail=True), local=True)
    register(router, "remote", remote, local=False)

    with pytest.raises(ModelRuntimeError):
        router.generate_request(
            ModelRequest("Private data", privacy=privacy)
        )

    assert remote.calls == 0


def test_explicit_external_route():
    router = ModelRouter()
    remote = FakeRuntime()

    register(router, "remote", remote, local=False)

    result = router.generate_request(
        ModelRequest("Public data", privacy="external_allowed")
    )

    assert result.model == "remote"


def test_unknown_runtime_not_local_by_default():
    router = ModelRouter()
    runtime = FakeRuntime()

    register(router, "unknown", runtime)

    with pytest.raises(ModelRuntimeError):
        router.generate_request(ModelRequest("Private data"))

    assert runtime.calls == 0


def test_invalid_privacy_rejected():
    router = ModelRouter()

    with pytest.raises(ValueError):
        router.generate_request(ModelRequest("Atlas", privacy="typo"))


def test_structured_response_fallback():
    router = ModelRouter(retries=0)

    register(
        router, "invalid", FakeRuntime("not json"),
        local=True, priority=1
    )
    register(
        router, "valid", FakeRuntime('{"ok": true}'),
        local=True, priority=2
    )

    result = router.generate_request(
        ModelRequest("JSON", structured=True)
    )

    assert result.model == "valid"


def test_circuit_breaker():
    now = [100.0]

    router = ModelRouter(
        retries=0,
        circuit_failures=1,
        circuit_cooldown=30,
        clock=lambda: now[0],
    )

    primary = FakeRuntime(fail=True)
    backup = FakeRuntime()

    register(router, "primary", primary, local=True, priority=1)
    register(router, "backup", backup, local=True, priority=2)

    assert router.generate_request(ModelRequest("Atlas")).model == "backup"
    assert router.generate_request(ModelRequest("Atlas")).model == "backup"
    assert primary.calls == 1

    now[0] = 131.0
    primary.fail = False

    assert router.generate_request(ModelRequest("Atlas")).model == "primary"
    assert primary.calls == 2


def test_retry_limit():
    router = ModelRouter(retries=1, circuit_failures=10)
    runtime = FakeRuntime(fail=True)

    register(router, "primary", runtime, local=True)

    with pytest.raises(ModelRuntimeError):
        router.generate_request(ModelRequest("Atlas"))

    assert runtime.calls == 2


def test_timeout_budget_forwarded():
    router = ModelRouter(clock=lambda: 100.0)
    runtime = FakeRuntime()

    register(router, "primary", runtime, local=True)

    router.generate_request(
        ModelRequest("Atlas", timeout_seconds=5)
    )

    assert runtime.requests[0].timeout_seconds == 5


def test_remote_ollama_cannot_be_local():
    router = ModelRouter()
    runtime = OllamaRuntime(host="http://192.0.2.1:11434")

    with pytest.raises(ModelRouterError):
        register(router, "remote", runtime, local=True)


def test_local_ollama_endpoint():
    runtime = OllamaRuntime(host="http://localhost:11434")

    assert runtime.is_local
    assert runtime.local_endpoint() == "http://127.0.0.1:11434"


def test_enterprise_rag_generation(tmp_path):
    class Embeddings:
        model = "test"

        def embed(self, texts):
            return [[1.0, 0.0] for _ in texts]

    knowledge = MultiDomainKnowledge(
        tmp_path / "enterprise.db",
        Embeddings(),
    )

    principal = Principal(
        tenant="atlas-test",
        domains=frozenset({"industrial"}),
        roles=frozenset({"reader", "ingest"}),
        user="tester",
    )

    knowledge.ingest(
        principal,
        "industrial",
        "manual.txt",
        b"Motor Atlas: teste documental.",
        roles=("reader",),
    )

    router = ModelRouter()
    runtime = FakeRuntime("Motor Atlas [1]")

    register(router, "primary", runtime, local=True)

    core = SimpleNamespace(
        model_router=router,
        identity_context="Atlas identity",
    )

    answer = knowledge.answer(
        principal, "industrial", "motor", core
    )

    assert answer["citations"]
    assert answer["domain"] == "industrial"
    assert runtime.requests[0].privacy == "local_only"
    assert "Atlas identity" in runtime.requests[0].system_prompt


def test_legacy_generation_preserved():
    router = ModelRouter()
    runtime = FakeRuntime()

    register(router, "primary", runtime)

    assert router.generate("Atlas").response == "OK"
    assert router.status().ready
