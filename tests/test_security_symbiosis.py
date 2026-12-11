import json

from concurrent.futures import ThreadPoolExecutor

import pytest

from atlas.security import (
    AuditLog,
    Permission,
    PolicyEngine,
    RiskLevel,
)
from atlas.tools import ToolManifest, ToolRegistry


def setup_strict():

    calls = []

    policy = PolicyEngine(
        {Permission.WRITE_FILE, Permission.READ_FILE},
        strict_approvals=True,
    )

    registry = ToolRegistry(policy)

    registry.register(
        ToolManifest(
            "write",
            "Simulated write",
            Permission.WRITE_FILE,
            RiskLevel.HIGH,
            True,
        ),
        lambda value: calls.append(value) or value,
    )

    return policy, registry, calls


def approve(policy, value="test"):
    return policy.issue_approval(
        Permission.WRITE_FILE,
        "write",
        arguments={"value": value},
    )


def test_deny_by_default():
    policy = PolicyEngine()
    assert not policy.evaluate(Permission.NETWORK).allowed


def test_strict_boolean_cannot_bypass_token():
    _, registry, calls = setup_strict()

    assert not registry.execute(
        "write", confirmed=True, value="test"
    ).success

    assert calls == []


def test_single_use_approval():

    policy, registry, calls = setup_strict()
    token = approve(policy)

    assert registry.execute(
        "write", approval_token=token, value="test"
    ).success

    assert not registry.execute(
        "write", approval_token=token, value="test"
    ).success

    assert calls == ["test"]


def test_approval_bound_to_arguments():

    policy, registry, calls = setup_strict()
    token = approve(policy, "original")

    assert not registry.execute(
        "write", approval_token=token, value="changed"
    ).success

    assert calls == []

    assert registry.execute(
        "write", approval_token=token, value="original"
    ).success

    assert calls == ["original"]


def test_approval_scope_and_permission():

    policy, _, _ = setup_strict()
    token = approve(policy)

    assert not policy.consume_approval(
        token,
        Permission.WRITE_FILE,
        "another_tool",
        arguments={"value": "test"},
    )

    assert not policy.consume_approval(
        token,
        Permission.READ_FILE,
        "write",
        arguments={"value": "test"},
    )

    assert policy.consume_approval(
        token,
        Permission.WRITE_FILE,
        "write",
        arguments={"value": "test"},
    )


def test_expired_approval():

    now = [100.0]

    policy = PolicyEngine(
        {Permission.WRITE_FILE},
        clock=lambda: now[0],
    )

    token = policy.issue_approval(
        Permission.WRITE_FILE,
        "write",
        ttl_seconds=10,
    )

    now[0] = 110.0

    assert not policy.consume_approval(
        token, Permission.WRITE_FILE, "write"
    )


def test_wildcard_scope_rejected():

    policy, _, _ = setup_strict()

    with pytest.raises(ValueError):
        policy.issue_approval(
            Permission.WRITE_FILE, "*"
        )


@pytest.mark.parametrize(
    "ttl", [0, -1, 301, True, float("nan")]
)
def test_invalid_approval_lifetime(ttl):

    policy, _, _ = setup_strict()

    with pytest.raises(ValueError):
        policy.issue_approval(
            Permission.WRITE_FILE,
            "write",
            ttl_seconds=ttl,
        )


def test_permission_cannot_be_approved_if_denied():

    with pytest.raises(PermissionError):
        PolicyEngine().issue_approval(
            Permission.WRITE_FILE, "write"
        )


def test_revoked_permission_blocks_approval():

    policy, registry, calls = setup_strict()
    token = approve(policy)

    policy.allowed.remove(Permission.WRITE_FILE)

    assert not registry.execute(
        "write", approval_token=token, value="test"
    ).success

    assert calls == []


def test_concurrent_token_consumption():

    policy, _, _ = setup_strict()
    token = approve(policy)

    def consume(_):
        return policy.consume_approval(
            token,
            Permission.WRITE_FILE,
            "write",
            arguments={"value": "test"},
        )

    with ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(consume, range(16)))

    assert sum(results) == 1


def test_strict_low_risk_side_effect_requires_token():

    policy, registry, calls = setup_strict()

    registry.register(
        ToolManifest(
            "low_write",
            "Side effect",
            Permission.WRITE_FILE,
            RiskLevel.LOW,
            True,
        ),
        lambda: calls.append("executed"),
    )

    assert not registry.execute(
        "low_write", confirmed=True
    ).success

    assert calls == []

    token = policy.issue_approval(
        Permission.WRITE_FILE,
        "low_write",
    )

    assert registry.execute(
        "low_write", approval_token=token
    ).success


def test_duplicate_tool_rejected():

    _, registry, _ = setup_strict()

    with pytest.raises(ValueError):
        registry.register(
            ToolManifest(
                "write",
                "Duplicate",
                Permission.WRITE_FILE,
            ),
            lambda: None,
        )


def test_empty_host_and_process_allowlists_deny():

    policy = PolicyEngine({
        Permission.NETWORK,
        Permission.EXECUTE_PROCESS,
    })

    assert not policy.host_allowed("localhost")
    assert not policy.process_allowed("python")


def test_explicit_host_and_process_allowlists():

    policy = PolicyEngine(
        {Permission.NETWORK, Permission.EXECUTE_PROCESS},
        network_hosts={"localhost"},
        processes={"python"},
    )

    assert policy.host_allowed("localhost")
    assert policy.process_allowed("python")

    assert not policy.host_allowed("example.invalid")
    assert not policy.process_allowed("other")


def test_audit_reopen_preserves_chain(tmp_path):

    path = tmp_path / "audit.jsonl"

    audit = AuditLog(path)
    first = audit.record(event="one")

    reopened = AuditLog(path)
    second = reopened.record(event="two")

    assert second["previous_hash"] == first["hash"]
    assert second["seq"] == 2
    assert reopened.verify()
    assert reopened.verify_file()


def test_audit_tampering_detected(tmp_path):

    path = tmp_path / "audit.jsonl"

    audit = AuditLog(path)
    audit.record(event="one")

    row = json.loads(path.read_text(encoding="utf-8"))
    row["event"] = "changed"

    path.write_text(
        json.dumps(row) + "\n",
        encoding="utf-8",
    )

    assert not audit.verify_file()

    with pytest.raises(ValueError):
        AuditLog(path)


def test_audit_truncation_detected_in_running_instance(tmp_path):

    path = tmp_path / "audit.jsonl"

    audit = AuditLog(path)
    audit.record(event="one")
    audit.record(event="two")

    first = path.read_text(encoding="utf-8").splitlines()[0]

    path.write_text(
        first + "\n",
        encoding="utf-8",
    )

    assert not audit.verify_file()


def test_audit_excludes_tokens_and_argument_values():

    policy, registry, _ = setup_strict()

    value = "synthetic-private-value"
    token = approve(policy, value)

    assert registry.execute(
        "write", approval_token=token, value=value
    ).success

    serialized = json.dumps(policy.audit.events)

    assert token not in serialized
    assert value not in serialized
    assert policy.audit.verify()


def test_strict_errors_do_not_expose_private_details():

    policy, registry, _ = setup_strict()

    def fail():
        raise RuntimeError("synthetic-secret")

    registry.register(
        ToolManifest(
            "read", "Read", Permission.READ_FILE
        ),
        fail,
    )

    result = registry.execute("read")

    assert not result.success
    assert "synthetic-secret" not in result.output
    assert "synthetic-secret" not in json.dumps(
        policy.audit.events
    )


def test_legacy_boolean_compatibility():

    policy = PolicyEngine({Permission.WRITE_FILE})
    registry = ToolRegistry(policy)

    registry.register(
        ToolManifest(
            "write",
            "Legacy",
            Permission.WRITE_FILE,
            RiskLevel.HIGH,
            True,
        ),
        lambda: "ok",
    )

    assert registry.execute(
        "write", confirmed=True
    ).success
