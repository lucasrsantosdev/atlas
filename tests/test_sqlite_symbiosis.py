from dataclasses import replace

import pytest

from atlas.memory.models import MemoryRecord, MemorySource, MemoryType
from atlas.memory.service import MemoryService
from atlas.memory.store import JsonlMemoryStore
from atlas.memory.sqlite_store import SqliteMemoryStore
from atlas.memory.authorization import MemoryAuthorizationError


def record(content="Atlas memory", category=MemoryType.PROJECTS):
    return MemoryRecord.create(
        memory_type=category,
        content=content,
        source=MemorySource.USER,
        authorized=True,
        tags=("atlas",),
    )


def test_jsonl_remains_default():
    assert isinstance(MemoryService().store, JsonlMemoryStore)


def test_sqlite_authorization(tmp_path):
    store = SqliteMemoryStore(tmp_path / "memory.db")
    service = MemoryService(store=store)

    with pytest.raises(MemoryAuthorizationError):
        service.remember(
            memory_type=MemoryType.PROJECTS,
            content="Not authorized",
            source=MemorySource.USER,
        )

    with pytest.raises(ValueError):
        store.save(replace(record(), authorized=False))

    assert store.recent() == ()


def test_sqlite_timestamp_tie(tmp_path):
    path = tmp_path / "memory.db"
    store = SqliteMemoryStore(path)

    first = record("Atlas one")
    second = replace(record("Atlas two"), created_at=first.created_at)

    store.save(first)
    store.save(second)

    reopened = SqliteMemoryStore(path)
    assert reopened.recent(limit=1)[0].id == second.id
    assert reopened.search_tags(("atlas",), limit=1)[0].id == second.id


def test_sqlite_forget(tmp_path):
    store = SqliteMemoryStore(tmp_path / "memory.db")
    item = record()

    store.save(item)
    store.forget(item.id)

    assert store.get_by_id(item.id) is None
    assert store.recent() == ()
    assert store.search_text("Atlas") == ()
    assert store.search_tags(("atlas",)) == ()

    with pytest.raises(ValueError):
        store.save(item)


def test_sqlite_supersede(tmp_path):
    store = SqliteMemoryStore(tmp_path / "memory.db")

    old = record("Old memory")
    new = record("New memory")
    store.save(old)

    with pytest.raises(ValueError):
        store.supersede(old.id, replace(new, authorized=False))

    assert store.get_by_id(old.id) is not None
    assert store.get_by_id(new.id) is None

    store.supersede(old.id, new)

    assert store.get_by_id(old.id) is None
    assert store.get_by_id(new.id) is not None


def test_sqlite_transaction_rollback(tmp_path, monkeypatch):
    store = SqliteMemoryStore(tmp_path / "memory.db")

    old = record("Old")
    new = record("New")
    store.save(old)

    def fail(*args):
        raise RuntimeError("Simulated transaction failure")

    monkeypatch.setattr(store, "_deactivate", fail)

    with pytest.raises(RuntimeError):
        store.supersede(old.id, new)

    assert store.get_by_id(old.id) is not None
    assert store.get_by_id(new.id) is None


def test_sqlite_consolidation_categories(tmp_path):
    store = SqliteMemoryStore(tmp_path / "memory.db")

    project = record("Shared content", MemoryType.PROJECTS)
    decision = record("Shared content", MemoryType.DECISIONS)

    store.save(project)
    store.save(decision)

    assert store.consolidate() == ()
    assert len(store.recent()) == 2


def test_sqlite_memory_service(tmp_path):
    store = SqliteMemoryStore(tmp_path / "memory.db")
    service = MemoryService(store=store)

    item = service.remember(
        memory_type=MemoryType.PROJECTS,
        content="Atlas Symbiosis",
        source=MemorySource.USER,
        explicit_user_authorization=True,
    )

    assert service.recall_by_id(item.id).content == "Atlas Symbiosis"
    assert service.recall_text("Symbiosis")[0].id == item.id
