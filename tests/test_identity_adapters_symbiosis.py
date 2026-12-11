
import json
import secrets
import sqlite3
import time

from contextlib import contextmanager

import jwt
import psycopg
import pytest

from cryptography.hazmat.primitives.asymmetric import rsa

from atlas.security.enterprise_accounts import Accounts
from atlas.security.audit_release import AuditedAccounts
from atlas.security.oidc090 import OIDCResolver
from atlas.security.postgres090 import PostgresAccounts
from atlas.security.release_identity import configured_oidc


ISSUER = "https://identity.example.invalid"
AUDIENCE = "atlas-enterprise-test"
JWKS = ISSUER + "/keys"
PASSWORD = "Synthetic-account-password-123"


@pytest.fixture(scope="module")
def rsa_key():

    return rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )


@pytest.fixture
def accounts(tmp_path):

    store = Accounts(tmp_path / "accounts.db")

    store.create(
        "empresa-a", "alice", PASSWORD,
        {"industrial"}, {"reader"},
    )

    return store


def signed_token(key, **overrides):

    now = int(time.time())

    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "subject-alice",
        "iat": now - 1,
        "exp": now + 300,
    }

    claims.update(overrides)

    return jwt.encode(
        claims,
        key,
        algorithm="RS256",
    )


def resolver(key, accounts):

    def lookup(issuer, subject):

        if (
            issuer != ISSUER
            or subject != "subject-alice"
        ):
            raise PermissionError("Unmapped identity")

        return accounts.principal(
            "empresa-a", "alice"
        )

    return OIDCResolver(
        ISSUER,
        AUDIENCE,
        JWKS,
        lookup,
        key_resolver=lambda token: key.public_key(),
    )


def test_oidc_requires_explicit_key_source():

    with pytest.raises(PermissionError):

        OIDCResolver(
            ISSUER,
            AUDIENCE,
            JWKS,
            lambda *args: None,
        )


def test_oidc_signed_token(rsa_key, accounts):

    identity = resolver(rsa_key, accounts)(
        signed_token(rsa_key)
    )

    assert identity == (
        "empresa-a",
        "alice",
        frozenset({"industrial"}),
        frozenset({"reader"}),
    )


def test_oidc_untrusted_role_claims_ignored(
    rsa_key, accounts
):

    token = signed_token(
        rsa_key,
        tenant="empresa-b",
        user="administrator",
        roles=["admin"],
        domains=["finance"],
    )

    identity = resolver(rsa_key, accounts)(token)

    assert identity[0] == "empresa-a"
    assert identity[1] == "alice"
    assert identity[2] == frozenset({"industrial"})
    assert identity[3] == frozenset({"reader"})


@pytest.mark.parametrize(
    "claims",
    [
        {"iss": "https://other.example.invalid"},
        {"aud": "other-app"},
        {"exp": 1},
        {"sub": "unknown"},
        {"sub": ""},
        {"iat": 4102444800},
    ],
)
def test_invalid_oidc_claims(
    rsa_key, accounts, claims
):

    with pytest.raises(PermissionError):

        resolver(rsa_key, accounts)(
            signed_token(rsa_key, **claims)
        )


def test_wrong_signature_rejected(rsa_key, accounts):

    other_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    with pytest.raises(PermissionError):

        resolver(rsa_key, accounts)(
            signed_token(other_key)
        )


def test_missing_required_claim(rsa_key, accounts):

    token = jwt.encode(
        {
            "iss": ISSUER,
            "aud": AUDIENCE,
            "sub": "subject-alice",
            "iat": int(time.time()) - 1,
        },
        rsa_key,
        algorithm="RS256",
    )

    with pytest.raises(PermissionError):
        resolver(rsa_key, accounts)(token)


def test_wrong_algorithm_rejected(rsa_key, accounts):

    token = jwt.encode(
        {"sub": "subject-alice"},
        secrets.token_bytes(32),
        algorithm="HS256",
    )

    with pytest.raises(PermissionError):
        resolver(rsa_key, accounts)(token)


def test_disabled_account_rejected(rsa_key, accounts):

    accounts.disable("empresa-a", "alice")

    with pytest.raises(PermissionError):

        resolver(rsa_key, accounts)(
            signed_token(rsa_key)
        )


@pytest.mark.parametrize(
    "url",
    [
        "http://identity.example.invalid",
        "https://user:pass@identity.example.invalid",
        "https://identity.example.invalid#fragment",
    ],
)
def test_invalid_identity_endpoint(url, rsa_key):

    with pytest.raises(ValueError):

        OIDCResolver(
            url,
            AUDIENCE,
            JWKS,
            lambda *args: None,
            key_resolver=lambda token: rsa_key.public_key(),
        )


def configure(monkeypatch, tmp_path, bindings):

    path = tmp_path / "bindings.json"

    path.write_text(
        json.dumps(bindings),
        encoding="utf-8",
    )

    monkeypatch.setenv("ATLAS_OIDC_ISSUER", ISSUER)
    monkeypatch.setenv("ATLAS_OIDC_AUDIENCE", AUDIENCE)
    monkeypatch.setenv("ATLAS_OIDC_JWKS_URL", JWKS)

    monkeypatch.setenv(
        "ATLAS_OIDC_BINDINGS_FILE", str(path)
    )


def test_configured_oidc_disabled(
    monkeypatch, accounts
):

    monkeypatch.delenv(
        "ATLAS_OIDC_ISSUER", raising=False
    )

    assert configured_oidc(accounts) is None


def test_configured_subject_mapping(
    monkeypatch, tmp_path, accounts, rsa_key
):

    configure(
        monkeypatch,
        tmp_path,
        {"subject-alice": ["empresa-a", "alice"]},
    )

    resolve = configured_oidc(
        accounts,
        key_resolver=lambda token: rsa_key.public_key(),
    )

    identity = resolve(signed_token(rsa_key))

    assert identity[0:2] == ("empresa-a", "alice")


@pytest.mark.parametrize(
    "bindings",
    [
        {"subject-alice": "empresa-a"},
        {"subject-alice": ["empresa-a"]},
        {"subject-alice": ["empresa-a", 123]},
        {"": ["empresa-a", "alice"]},
    ],
)
def test_invalid_subject_mapping(
    monkeypatch, tmp_path, accounts, rsa_key, bindings
):

    configure(monkeypatch, tmp_path, bindings)

    with pytest.raises(ValueError):

        configured_oidc(
            accounts,
            key_resolver=lambda token: rsa_key.public_key(),
        )


# SQLite-backed test double for the PostgreSQL driver.
# It checks the adapter contract, not real PostgreSQL.

class FakePgConnection:

    def __init__(self, connection, statements):

        self.connection = connection
        self.statements = statements

    def execute(self, sql, args=()):

        self.statements.append((sql, tuple(args)))

        translated = (
            sql.replace("%s", "?")
            .replace("BIGSERIAL PRIMARY KEY", "INTEGER PRIMARY KEY")
        )

        try:

            return self.connection.execute(
                translated,
                args,
            )

        except sqlite3.IntegrityError as exc:

            raise psycopg.errors.UniqueViolation(
                "synthetic duplicate"
            ) from exc


@pytest.fixture
def pg_store(tmp_path):

    statements = []
    database = tmp_path / "postgres-simulation.db"

    @contextmanager
    def connect(dsn, *, connect_timeout):

        assert dsn == "synthetic-test-dsn"
        assert connect_timeout == 5

        connection = sqlite3.connect(database)

        try:

            with connection:

                yield FakePgConnection(
                    connection, statements
                )

        finally:

            connection.close()

    store = PostgresAccounts(
        "synthetic-test-dsn",
        connect=connect,
    )

    return store, statements


def test_postgres_requires_explicit_connector():

    with pytest.raises(PermissionError):

        PostgresAccounts(
            "synthetic-test-dsn"
        )


def test_postgres_account_lifecycle(pg_store):

    store, _ = pg_store

    store.create(
        "empresa-a", "alice", PASSWORD,
        {"industrial"}, {"reader"},
    )

    token = store.login(
        "empresa-a", "alice", PASSWORD
    )

    assert store.resolve(token)[0:2] == (
        "empresa-a", "alice"
    )

    store.revoke(token)

    with pytest.raises(PermissionError):
        store.resolve(token)


def test_postgres_duplicate_account(pg_store):

    store, _ = pg_store

    for _ in range(1):

        store.create(
            "empresa-a", "alice", PASSWORD,
            {"industrial"}, {"reader"},
        )

    with pytest.raises(ValueError):

        store.create(
            "empresa-a", "alice", PASSWORD,
            {"industrial"}, {"reader"},
        )


def test_postgres_tenant_isolation(pg_store):

    store, _ = pg_store

    store.create(
        "empresa-a", "alice", PASSWORD,
        {"industrial"}, {"reader"},
    )

    store.create(
        "empresa-b", "alice", PASSWORD,
        {"finance"}, {"admin"},
    )

    token = store.login(
        "empresa-b", "alice", PASSWORD
    )

    identity = store.resolve(token)

    assert identity[0] == "empresa-b"
    assert identity[2] == frozenset({"finance"})
    assert identity[3] == frozenset({"admin"})


def test_postgres_parameterized_queries(pg_store):

    store, statements = pg_store

    username = "alice'--"

    store.create(
        "empresa-a", username, PASSWORD,
        {"industrial"}, {"reader"},
    )

    token = store.login(
        "empresa-a", username, PASSWORD
    )

    assert store.resolve(token)[1] == username

    assert any(
        "%s" in sql and username in args
        for sql, args in statements
    )

    assert all(
        username not in sql
        for sql, args in statements
    )


def test_postgres_hmac_contract(pg_store):

    store, _ = pg_store

    key = secrets.token_bytes(32)

    audit = AuditedAccounts(store, key)

    audit.record(
        "empresa-a", "alice", "test", "success"
    )

    valid, head = audit.verify()

    assert valid
    assert head

    assert AuditedAccounts(
        store, key
    ).verify(head) == (True, head)
