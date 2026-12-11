import secrets

import pytest

from atlas.security.enterprise_accounts import (
    Accounts,
    principal_from_session,
)
from atlas.security.audit_release import AuditedAccounts
from atlas.knowledge.multidomain import MultiDomainKnowledge


PASSWORD = "Synthetic-test-password-123"


@pytest.fixture
def accounts(tmp_path):
    store = Accounts(tmp_path / "accounts.db")

    store.create(
        "empresa-a", "alice", PASSWORD,
        {"industrial"}, {"reader", "ingest"},
    )

    return store


def test_authenticated_identity(accounts):
    token = accounts.login(
        "empresa-a", "alice", PASSWORD
    )

    principal = principal_from_session(accounts, token)

    assert principal.tenant == "empresa-a"
    assert principal.user == "alice"
    assert principal.domains == frozenset({"industrial"})
    assert principal.roles == frozenset({"reader", "ingest"})


def test_duplicate_account_rejected(accounts):
    with pytest.raises(ValueError):
        accounts.create(
            "empresa-a", "alice", PASSWORD,
            {"industrial"}, {"reader"},
        )


def test_same_username_in_distinct_tenants(accounts):
    accounts.create(
        "empresa-b", "alice", PASSWORD,
        {"industrial"}, {"reader"},
    )

    token = accounts.login(
        "empresa-b", "alice", PASSWORD
    )

    principal = principal_from_session(accounts, token)

    assert principal.tenant == "empresa-b"
    assert principal.roles == frozenset({"reader"})


@pytest.mark.parametrize(
    "tenant,user,password",
    [
        ("empresa-a", "alice", "wrong-password"),
        ("empresa-b", "alice", PASSWORD),
        ("empresa-a", "unknown", PASSWORD),
        ("empresa-a", "alice", None),
    ],
)
def test_invalid_credentials(accounts, tenant, user, password):
    with pytest.raises(PermissionError):
        accounts.login(tenant, user, password)


def test_unknown_role_rejected(accounts):
    with pytest.raises(ValueError):
        accounts.create(
            "empresa-a", "bob", PASSWORD,
            {"industrial"}, {"superuser"},
        )


def test_unknown_domain_rejected(accounts):
    with pytest.raises(ValueError):
        accounts.create(
            "empresa-a", "bob", PASSWORD,
            {"unknown-domain"}, {"reader"},
        )


def test_invalid_account_identity(accounts):
    with pytest.raises(ValueError):
        accounts.create(
            " ", "bob", PASSWORD,
            {"industrial"}, {"reader"},
        )


def test_password_and_session_not_stored_in_plaintext(accounts):
    token = accounts.login(
        "empresa-a", "alice", PASSWORD
    )

    with accounts.db() as conn:
        stored_password = conn.execute(
            "SELECT password FROM users"
        ).fetchone()[0]

        stored_token = conn.execute(
            "SELECT token FROM sessions"
        ).fetchone()[0]

    assert stored_password != PASSWORD
    assert stored_token != token
    assert stored_token == accounts.token_hash(token)


def test_session_revocation(accounts):
    token = accounts.login(
        "empresa-a", "alice", PASSWORD
    )

    accounts.revoke(token)

    with pytest.raises(PermissionError):
        principal_from_session(accounts, token)


def test_disabled_user_cannot_access(accounts):
    token = accounts.login(
        "empresa-a", "alice", PASSWORD
    )

    accounts.disable("empresa-a", "alice")

    with pytest.raises(PermissionError):
        principal_from_session(accounts, token)

    with pytest.raises(PermissionError):
        accounts.login("empresa-a", "alice", PASSWORD)


def test_expired_session(accounts):
    token = accounts.login(
        "empresa-a", "alice", PASSWORD
    )

    with accounts.db() as conn:
        conn.execute(
            "UPDATE sessions SET expires=0"
        )

    with pytest.raises(PermissionError):
        principal_from_session(accounts, token)


@pytest.mark.parametrize(
    "token", [None, "", 123, "unknown-token"]
)
def test_invalid_session(accounts, token):
    with pytest.raises(PermissionError):
        principal_from_session(accounts, token)


class FakeEmbeddings:
    model = "atlas-test-embedding"

    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


def test_authenticated_rag_tenant_isolation(accounts, tmp_path):
    accounts.create(
        "empresa-b", "alice", PASSWORD,
        {"industrial"}, {"reader"},
    )

    a = principal_from_session(
        accounts,
        accounts.login("empresa-a", "alice", PASSWORD),
    )

    b = principal_from_session(
        accounts,
        accounts.login("empresa-b", "alice", PASSWORD),
    )

    knowledge = MultiDomainKnowledge(
        tmp_path / "knowledge.db",
        FakeEmbeddings(),
    )

    knowledge.ingest(
        a,
        "industrial",
        "manual.txt",
        b"Motor industrial: procedimento privado.",
        roles=("reader",),
    )

    assert knowledge.search(
        a, "industrial", "motor"
    )

    assert knowledge.search(
        b, "industrial", "motor"
    ) == []

    assert knowledge.documents(
        b, "industrial"
    ) == []

    with pytest.raises(PermissionError):
        knowledge.ingest(
            b, "industrial", "other.txt",
            b"Unauthorized document",
            roles=("reader",),
        )


def test_authenticated_domain_isolation(accounts, tmp_path):
    principal = principal_from_session(
        accounts,
        accounts.login("empresa-a", "alice", PASSWORD),
    )

    knowledge = MultiDomainKnowledge(
        tmp_path / "knowledge.db",
        FakeEmbeddings(),
    )

    with pytest.raises(PermissionError):
        knowledge.search(principal, "finance", "document")


def test_hmac_audit_reopen(accounts):
    key = secrets.token_bytes(32)
    audit = AuditedAccounts(accounts, key)

    audit.record(
        "empresa-a", "alice", "login", "success"
    )

    valid, head = audit.verify()
    assert valid
    assert head

    reopened = AuditedAccounts(accounts, key)

    assert reopened.verify(head) == (True, head)


def test_hmac_wrong_key_rejected(accounts):
    audit = AuditedAccounts(
        accounts, secrets.token_bytes(32)
    )

    audit.record(
        "empresa-a", "alice", "read", "success"
    )

    wrong = AuditedAccounts(
        accounts, secrets.token_bytes(32)
    )

    assert not wrong.verify()[0]


def test_hmac_tampering_detected(accounts):
    audit = AuditedAccounts(
        accounts, secrets.token_bytes(32)
    )

    audit.record(
        "empresa-a", "alice", "read", "success"
    )

    with accounts.db() as conn:
        conn.execute(
            "UPDATE audit_chain SET payload=?",
            ('{"seq":1,"outcome":"changed"}',),
        )

    assert not audit.verify()[0]


def test_hmac_malformed_payload_fails_closed(accounts):
    audit = AuditedAccounts(
        accounts, secrets.token_bytes(32)
    )

    audit.record(
        "empresa-a", "alice", "read", "success"
    )

    with accounts.db() as conn:
        conn.execute(
            "UPDATE audit_chain SET payload=?",
            ("invalid-json",),
        )

    assert not audit.verify()[0]


def test_external_head_detects_rollback(accounts):
    audit = AuditedAccounts(
        accounts, secrets.token_bytes(32)
    )

    audit.record(
        "empresa-a", "alice", "first", "success"
    )

    first_head = audit.verify()[1]

    audit.record(
        "empresa-a", "alice", "second", "success"
    )

    expected_head = audit.verify()[1]

    # Simulate rollback of both the chain and local head.
    with accounts.db() as conn:
        conn.execute(
            "DELETE FROM audit_chain WHERE seq=2"
        )

        conn.execute(
            "UPDATE audit_head SET seq=1,signature=?",
            (first_head,),
        )

    assert audit.verify()[0]
    assert not audit.verify(expected_head)[0]


def test_short_audit_key_rejected(accounts):
    with pytest.raises(ValueError):
        AuditedAccounts(accounts, b"short")
