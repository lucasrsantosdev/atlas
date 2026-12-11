import asyncio
from types import SimpleNamespace

import pytest
from fastapi import BackgroundTasks, HTTPException

from atlas.interfaces import web
from atlas.interfaces import workspace_tasks as tasks
from atlas.interfaces.workspace_store import WorkspaceStore
from atlas.interfaces.project_artifacts import project_directory


@pytest.fixture
def environment(tmp_path, monkeypatch):
    workspace = WorkspaceStore(tmp_path)

    monkeypatch.setattr(web, "get_workspace_store", lambda: workspace)

    a = workspace.create_project("A")["id"]
    b = workspace.create_project("B")["id"]

    c = workspace.create_conversation(a, "Teste")

    (project_directory(workspace, a) / "a.txt").write_text(
        "Python ALFA_EXCLUSIVO", encoding="utf-8"
    )

    (project_directory(workspace, b) / "b.txt").write_text(
        "Python BETA_EXCLUSIVO", encoding="utf-8"
    )

    return workspace, a, b, c["id"]


def start(environment, goal="pesquisar: Python"):
    workspace, a, b, cid = environment
    background = BackgroundTasks()

    task = tasks.start_task(
        tasks.TaskStart(conversation_id=cid, goal=goal),
        background,
    )

    return task, background


def test_search_requires_approval(environment):
    task, background = start(environment)

    assert task["status"] == "awaiting_approval"
    assert task["result"] is None
    assert len(background.tasks) == 0


def test_approved_search_is_scoped(environment):
    task, _ = start(environment)

    updated = tasks.decide_tool_call(
        task["id"], task["call_id"],
        tasks.ToolDecision(decision="approve"),
    )

    assert updated["status"] == "completed"
    assert "ALFA_EXCLUSIVO" in updated["result"]["output"]
    assert "BETA_EXCLUSIVO" not in updated["result"]["output"]


def test_approval_cannot_be_replayed(environment):
    task, _ = start(environment)

    decision = tasks.ToolDecision(decision="approve")

    tasks.decide_tool_call(task["id"], task["call_id"], decision)

    with pytest.raises(HTTPException) as error:
        tasks.decide_tool_call(task["id"], task["call_id"], decision)

    assert error.value.status_code == 409


def test_rejection_never_runs_search(environment, monkeypatch):
    task, _ = start(environment)

    def forbidden(*args, **kwargs):
        pytest.fail("Rejected search executed")

    monkeypatch.setattr(tasks, "search_files", forbidden)

    result = tasks.decide_tool_call(
        task["id"], task["call_id"],
        tasks.ToolDecision(decision="reject"),
    )

    assert result["status"] == "failed"
    assert result["call_status"] == "rejected"


def test_wrong_call_id_rejected(environment):
    task, _ = start(environment)

    with pytest.raises(HTTPException) as error:
        tasks.decide_tool_call(
            task["id"], "unknown",
            tasks.ToolDecision(decision="approve"),
        )

    assert error.value.status_code == 404


def test_cancelled_task_cannot_be_approved(environment):
    task, _ = start(environment)
    tasks.cancel_task(task["id"])

    with pytest.raises(HTTPException) as error:
        tasks.decide_tool_call(
            task["id"], task["call_id"],
            tasks.ToolDecision(decision="approve"),
        )

    assert error.value.status_code == 409


def test_analysis_uses_official_core(environment, monkeypatch):
    prompts = []

    def generate(prompt):
        prompts.append(prompt)
        return SimpleNamespace(response="Analise concluida")

    monkeypatch.setattr(
        web, "get_atlas",
        lambda: SimpleNamespace(generate=generate),
    )

    task, background = start(environment, "Analise o projeto")
    asyncio.run(background())

    result = tasks.get_task(task["id"])

    assert result["status"] == "completed"
    assert result["result"]["output"] == "Analise concluida"
    assert "Analise o projeto" in prompts[0]


def test_failed_analysis_is_not_completed(environment, monkeypatch):
    def generate(prompt):
        raise RuntimeError("Failure")

    monkeypatch.setattr(
        web, "get_atlas",
        lambda: SimpleNamespace(generate=generate),
    )

    task, background = start(environment, "Analise o projeto")
    asyncio.run(background())

    assert tasks.get_task(task["id"])["status"] == "failed"


def test_cancelled_analysis_not_started(environment, monkeypatch):
    task, background = start(environment, "Analise o projeto")

    tasks.cancel_task(task["id"])

    def forbidden():
        pytest.fail("Cancelled task executed")

    monkeypatch.setattr(web, "get_atlas", forbidden)
    asyncio.run(background())

    assert tasks.get_task(task["id"])["status"] == "cancelled"


def test_task_and_events_persist(environment):
    workspace, a, b, cid = environment
    task, _ = start(environment)

    tasks.cancel_task(task["id"])

    reopened = tasks.TaskStore(WorkspaceStore(workspace.root))

    assert reopened.get(task["id"])["status"] == "cancelled"

    events = reopened.events(task["id"])

    assert len(events) == 2
    assert reopened.events(task["id"], events[0]["id"]) == events[1:]


def test_mismatched_project_rejected(environment):
    workspace, a, b, cid = environment

    with pytest.raises(HTTPException) as error:
        tasks.start_task(
            tasks.TaskStart(
                conversation_id=cid, project_id=b, goal="Analise"
            ),
            BackgroundTasks(),
        )

    assert error.value.status_code == 400


def test_calls_are_conversation_scoped(environment):
    task, _ = start(environment)

    assert len(tasks.list_tool_calls(task["conversation_id"], task["id"])) == 1
    assert tasks.list_tool_calls("unknown", task["id"]) == []


def test_http_routes_registered():
    paths = web.app.openapi()["paths"]

    assert "/tasks/start" in paths
    assert "/tasks/{task_id}/events/stream" in paths
    assert "/tool-calls" in paths
