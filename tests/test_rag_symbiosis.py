from dataclasses import replace

import pytest

from atlas.domains import DOMAINS
from atlas.knowledge.enterprise import Principal
from atlas.knowledge.multidomain import (
    MultiDomainKnowledge,
    route_domain,
)


class FakeEmbeddings:
    model = "atlas-test-embedding"

    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


@pytest.fixture
def knowledge(tmp_path):
    return MultiDomainKnowledge(
        tmp_path / "enterprise.db",
        FakeEmbeddings(),
    )


@pytest.fixture
def alice():
    return Principal(
        tenant="empresa-a",
        domains=frozenset({"industrial"}),
        roles=frozenset({"reader", "ingest"}),
        user="alice",
    )


def ingest(knowledge, principal, users=()):
    return knowledge.ingest(
        principal,
        "industrial",
        "manual.txt",
        b"Motor industrial: procedimento de manutencao.",
        roles=("reader",),
        users=users,
    )


def test_domain_registry():
    assert len(DOMAINS) == 13
    assert "industrial" in DOMAINS
    assert "finance" in DOMAINS
    assert "corporate" in DOMAINS


def test_document_retrieval_and_catalog(knowledge, alice):
    assert ingest(knowledge, alice) > 0

    hits = knowledge.search(alice, "industrial", "motor")
    docs = knowledge.documents(alice, "industrial")

    assert hits
    assert "Motor industrial" in hits[0]["content"]
    assert hits[0]["document_id"] == docs[0]["id"]
    assert hits[0]["checksum"] == docs[0]["checksum"]
    assert len(docs[0]["checksum"]) == 64


def test_tenant_isolation(knowledge, alice):
    ingest(knowledge, alice)

    other = replace(alice, tenant="empresa-b")

    assert knowledge.search(other, "industrial", "motor") == []
    assert knowledge.documents(other, "industrial") == []


def test_domain_authorization(knowledge, alice):
    ingest(knowledge, alice)

    with pytest.raises(PermissionError):
        knowledge.search(alice, "finance", "motor")

    assert route_domain(alice, "motor", "auto") == "industrial"


def test_user_acl(knowledge, alice):
    ingest(knowledge, alice, users=("alice",))

    bob = replace(alice, user="bob")

    assert knowledge.search(alice, "industrial", "motor")
    assert knowledge.search(bob, "industrial", "motor") == []
    assert knowledge.documents(bob, "industrial") == []


def test_role_authorization(knowledge, alice):
    ingest(knowledge, alice)

    unauthorized = replace(
        alice,
        roles=frozenset({"ingest"}),
    )

    assert knowledge.search(
        unauthorized, "industrial", "motor"
    ) == []

    reader = replace(
        alice,
        roles=frozenset({"reader"}),
    )

    with pytest.raises(PermissionError):
        ingest(knowledge, reader)


def test_required_identity(knowledge, alice):
    ingest(knowledge, alice)

    for principal in (
        replace(alice, user=""),
        replace(alice, tenant=""),
    ):
        with pytest.raises(PermissionError):
            knowledge.search(
                principal, "industrial", "motor"
            )


def test_delete_requires_owner(knowledge, alice):
    ingest(knowledge, alice, users=("alice", "bob"))

    doc = knowledge.documents(alice, "industrial")[0]["id"]
    bob = replace(alice, user="bob")

    assert knowledge.search(bob, "industrial", "motor")

    with pytest.raises(PermissionError):
        knowledge.delete(bob, "industrial", doc)

    knowledge.delete(alice, "industrial", doc)

    assert knowledge.documents(alice, "industrial") == []
    assert knowledge.search(alice, "industrial", "motor") == []


def test_embedding_model_change_requires_reindex(knowledge, alice):
    ingest(knowledge, alice)

    knowledge.embeddings.model = "different-model"

    with pytest.raises(ValueError, match="reindex"):
        knowledge.search(alice, "industrial", "motor")


def test_query_limits(knowledge, alice):
    with pytest.raises(ValueError):
        knowledge.search(alice, "industrial", "")

    for limit in (0, -1, 31):
        with pytest.raises(ValueError):
            knowledge.search(
                alice, "industrial", "motor", limit=limit
            )
