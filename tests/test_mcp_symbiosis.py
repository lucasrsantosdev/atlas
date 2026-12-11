import pytest

from atlas.integrations.mcp import (
    MCPClient, MCPServer, MCPToolAdapter, InProcessTransport
)
from atlas.security import Permission, PolicyEngine
from atlas.tools import ToolManifest, ToolRegistry


@pytest.fixture
def setup():
    calls = []

    def echo(text):
        calls.append(text)
        return text

    def other(text):
        calls.append("other:" + text)
        return text

    client = MCPClient()
    client.register_server(
        MCPServer("demo", tools={"echo": echo, "other": other})
    )

    registry = ToolRegistry(
        PolicyEngine({Permission.NETWORK})
    )

    return client, registry, calls


def install(client, registry):
    return MCPToolAdapter(client).install(
        registry, allowed_tools=("demo.echo",)
    )


def test_default_allowlist_empty(setup):
    client, registry, calls = setup

    assert MCPToolAdapter(client).install(registry) == ()
    assert registry.manifests() == ()
    assert calls == []


def test_explicit_allowlist(setup):
    client, registry, calls = setup

    assert install(client, registry) == ("mcp.demo.echo",)

    assert not registry.execute(
        "mcp.demo.other", confirmed=True, text="test"
    ).success

    assert calls == []


def test_mcp_confirmation_required(setup):
    client, registry, calls = setup
    install(client, registry)

    assert not registry.execute(
        "mcp.demo.echo", text="test"
    ).success

    assert calls == []


@pytest.mark.parametrize("confirmation", [1, "yes", "true"])
def test_nonboolean_confirmation_rejected(setup, confirmation):
    client, registry, calls = setup
    install(client, registry)

    assert not registry.execute(
        "mcp.demo.echo", confirmed=confirmation, text="test"
    ).success

    assert calls == []


def test_authorized_local_execution(setup):
    client, registry, calls = setup
    install(client, registry)

    result = registry.execute(
        "mcp.demo.echo", confirmed=True, text="Atlas"
    )

    assert result.success
    assert result.output == "Atlas"
    assert calls == ["Atlas"]


def test_policy_denies_even_with_confirmation(setup):
    client, _, calls = setup
    registry = ToolRegistry(PolicyEngine())

    install(client, registry)

    assert not registry.execute(
        "mcp.demo.echo", confirmed=True, text="Atlas"
    ).success

    assert calls == []


def test_destination_override_rejected(setup):
    client, registry, calls = setup
    install(client, registry)

    result = registry.execute(
        "mcp.demo.echo",
        confirmed=True,
        text="Atlas",
        _q="demo.other",
    )

    assert not result.success
    assert calls == []


def test_duplicate_server_rejected(setup):
    client, _, _ = setup

    with pytest.raises(ValueError):
        client.register_server(MCPServer("demo"))


def test_registry_collision_rejected(setup):
    client, registry, _ = setup
    install(client, registry)

    with pytest.raises(ValueError):
        install(client, registry)


def test_unknown_tool_preflight(setup):
    client, registry, _ = setup

    with pytest.raises(ValueError):
        MCPToolAdapter(client).install(
            registry,
            allowed_tools=("demo.echo", "demo.missing"),
        )

    assert registry.manifests() == ()


def test_disconnect_and_reconnect(setup):
    client, registry, calls = setup
    install(client, registry)

    client.disconnect("demo")

    assert not registry.execute(
        "mcp.demo.echo", confirmed=True, text="offline"
    ).success

    assert calls == []

    assert client.reconnect("demo")

    assert registry.execute(
        "mcp.demo.echo", confirmed=True, text="online"
    ).success

    assert calls == ["online"]


def test_changed_tool_binding_rejected(setup):
    client, registry, calls = setup
    install(client, registry)

    server, transport, original = client.local_binding(
        "demo.echo"
    )

    transport.tools["echo"] = lambda text: calls.append("changed")

    assert client.reconnect("demo")

    assert not registry.execute(
        "mcp.demo.echo", confirmed=True, text="test"
    ).success

    assert calls == []


def test_external_transport_blocked_before_initialization():
    class External:
        started = False

        def initialize(self):
            self.started = True
            raise AssertionError("Must not initialize")

    transport = External()
    client = MCPClient()

    with pytest.raises(PermissionError):
        client.register_server(
            MCPServer("external", transport=transport)
        )

    assert not transport.started
    assert client.health() == {}


def test_schema_validation():
    calls = []

    def count(value):
        calls.append(value)
        return value

    count.input_schema = {
        "type": "object",
        "properties": {
            "value": {"type": "integer"}
        },
        "required": ["value"],
        "additionalProperties": False,
    }

    client = MCPClient()
    client.register_server(
        MCPServer("demo", tools={"count": count})
    )

    registry = ToolRegistry(
        PolicyEngine({Permission.NETWORK})
    )

    MCPToolAdapter(client).install(
        registry, allowed_tools=("demo.count",)
    )

    for kwargs in (
        {},
        {"value": True},
        {"value": "1"},
        {"value": 1, "extra": 2},
    ):
        assert not registry.execute(
            "mcp.demo.count", confirmed=True, **kwargs
        ).success

    assert calls == []

    assert registry.execute(
        "mcp.demo.count", confirmed=True, value=7
    ).success

    assert calls == [7]


def test_unsupported_schema_fails_closed():
    def echo(text):
        return text

    echo.input_schema = {
        "type": "object",
        "properties": {
            "text": {"type": "string", "pattern": "^a"}
        },
    }

    client = MCPClient()
    client.register_server(
        MCPServer("demo", tools={"echo": echo})
    )

    registry = ToolRegistry(
        PolicyEngine({Permission.NETWORK})
    )

    with pytest.raises(ValueError):
        install(client, registry)

    assert registry.manifests() == ()


def test_unregister_blocks_execution(setup):
    client, registry, calls = setup
    install(client, registry)

    client.unregister_server("demo")

    assert not registry.execute(
        "mcp.demo.echo", confirmed=True, text="test"
    ).success

    assert calls == []
