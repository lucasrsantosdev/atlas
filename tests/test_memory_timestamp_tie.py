from dataclasses import replace

from atlas.memory import (
    JsonlMemoryStore,
    MemoryRecord,
    MemorySource,
    MemoryType,
)


def test_memory_timestamp_tie(tmp_path):
    store = JsonlMemoryStore(tmp_path)

    first = MemoryRecord.create(
        memory_type=MemoryType.PROJECTS,
        content="Memory one.",
        source=MemorySource.USER,
        authorized=True,
        tags=("atlas",),
    )

    second = MemoryRecord.create(
        memory_type=MemoryType.PROJECTS,
        content="Memory two.",
        source=MemorySource.USER,
        authorized=True,
        tags=("atlas",),
    )

    second = replace(second, created_at=first.created_at)

    store.save(first)
    store.save(second)

    reopened = JsonlMemoryStore(tmp_path)

    assert reopened.recent(limit=1)[0].id == second.id
    assert reopened.search_text("Memory", limit=1)[0].id == second.id
    assert reopened.search_tags(("atlas",), limit=1)[0].id == second.id
