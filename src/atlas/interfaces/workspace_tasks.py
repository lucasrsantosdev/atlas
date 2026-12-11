"""Bounded, local workspace task execution."""

import asyncio
import json
import time
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from atlas.interfaces.workspace_store import utc_now
from atlas.interfaces.project_context import ProjectContextStore
from atlas.interfaces.project_artifacts import search_files
from atlas.security import PolicyEngine, Permission, RiskLevel
from atlas.tools.registry import ToolRegistry, ToolManifest, ToolResult


router = APIRouter(tags=["workspace-tasks"])

TERMINAL = {"completed", "failed", "cancelled"}


class TaskStart(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    conversation_id: str
    project_id: str | None = None
    goal: str = Field(min_length=1, max_length=8000)
    type: Literal[
        "generic", "analysis", "report", "document", "code_project"
    ] = "generic"


class ToolDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]


class TaskStore:
    def __init__(self, workspace):
        self.workspace = workspace

        with workspace.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS workspace_tasks (
                    id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    project_id TEXT NOT NULL,
                    type TEXT NOT NULL,
                    mode TEXT NOT NULL DEFAULT 'agent',
                    status TEXT NOT NULL,
                    plan TEXT NOT NULL,
                    result TEXT,
                    call_id TEXT UNIQUE,
                    call_status TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id)
                        REFERENCES conversations(id) ON DELETE RESTRICT,
                    FOREIGN KEY(project_id)
                        REFERENCES projects(id) ON DELETE RESTRICT
                );

                CREATE TABLE IF NOT EXISTS workspace_task_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    status TEXT NOT NULL,
                    event_name TEXT NOT NULL,
                    message TEXT NOT NULL,
                    FOREIGN KEY(task_id)
                        REFERENCES workspace_tasks(id) ON DELETE CASCADE
                );
            """)

    def event(self, db, tid, status, event_name):
        db.execute(
            """INSERT INTO workspace_task_events
               (task_id,timestamp,status,event_name,message)
               VALUES (?,?,?,?,?)""",
            (tid, utc_now(), status, event_name, "Task: " + status),
        )

    @staticmethod
    def decode(row):
        if row is None:
            raise HTTPException(404, "Tarefa nao encontrada")

        item = dict(row)
        item["plan"] = json.loads(item["plan"])
        item["result"] = json.loads(item["result"]) if item["result"] else None
        return item

    def get(self, tid):
        with self.workspace.connect() as db:
            return self.decode(
                db.execute(
                    "SELECT * FROM workspace_tasks WHERE id=?",
                    (tid,),
                ).fetchone()
            )

    def list(self, conversation_id=None):
        with self.workspace.connect() as db:
            if conversation_id is None:
                rows = db.execute(
                    "SELECT * FROM workspace_tasks ORDER BY created_at,id"
                )
            else:
                rows = db.execute(
                    """SELECT * FROM workspace_tasks
                       WHERE conversation_id=? ORDER BY created_at,id""",
                    (conversation_id,),
                )

            return [self.decode(row) for row in rows]

    def create(self, payload):
        try:
            conversation = self.workspace.get_conversation(
                payload.conversation_id
            )
        except KeyError:
            raise HTTPException(404, "Conversa nao encontrada")

        pid = conversation["project_id"]

        if payload.project_id is not None and payload.project_id != pid:
            raise HTTPException(400, "Projeto incompatível com a conversa")

        goal = payload.goal.strip()

        is_search = goal.casefold().startswith("pesquisar:")
        query = goal.split(":", 1)[1].strip() if is_search else None

        if is_search and (not query or len(query) > 2000):
            raise HTTPException(400, "Pesquisa invalida")

        tid = str(uuid4())
        now = utc_now()
        status = "awaiting_approval" if is_search else "executing"

        plan = {
            "goal": goal,
            "operation": "artifact.search" if is_search else "analysis",
            "query": query,
        }

        with self.workspace.connect() as db:
            db.execute(
                """INSERT INTO workspace_tasks
                   (id,conversation_id,project_id,type,status,plan,
                    call_id,call_status,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    tid, conversation["id"], pid, payload.type,
                    status, json.dumps(plan, ensure_ascii=False),
                    str(uuid4()) if is_search else None,
                    "pending" if is_search else None,
                    now, now,
                ),
            )

            self.event(db, tid, status, "task.created")

        return self.get(tid)

    def transition(self, tid, expected, status, result=None, call_status=None):
        with self.workspace.connect() as db:
            db.execute("BEGIN IMMEDIATE")

            current = self.decode(
                db.execute(
                    "SELECT * FROM workspace_tasks WHERE id=?",
                    (tid,),
                ).fetchone()
            )

            if current["status"] not in expected:
                raise HTTPException(409, "Transicao de tarefa invalida")

            db.execute(
                """UPDATE workspace_tasks
                   SET status=?,result=?,updated_at=?,
                       call_status=COALESCE(?,call_status)
                   WHERE id=?""",
                (
                    status,
                    json.dumps(result, ensure_ascii=False) if result is not None else None,
                    utc_now(),
                    call_status,
                    tid,
                ),
            )

            self.event(db, tid, status, "task.status_changed")

        return self.get(tid)

    def events(self, tid, after_id=0, limit=100):
        task = self.get(tid)

        with self.workspace.connect() as db:
            rows = db.execute(
                """SELECT * FROM workspace_task_events
                   WHERE task_id=? AND id>? ORDER BY id LIMIT ?""",
                (tid, after_id, limit),
            )

            return [
                {
                    **dict(row),
                    "conversation_id": task["conversation_id"],
                    "project_id": task["project_id"],
                    "component": "workspace",
                    "level": "error" if row["status"] == "failed" else "info",
                    "metadata": {},
                }
                for row in rows
            ]

    def calls(self, conversation_id, task_id=None):
        items = self.list(conversation_id)
        calls = []

        for task in items:
            if task_id is not None and task["id"] != task_id:
                continue

            if task["call_id"] is None:
                continue

            result = task["result"] or {}
            results = []

            if task["call_status"] in {"completed", "failed"}:
                results.append({
                    "id": task["call_id"] + "-result",
                    "status": task["call_status"],
                    "data": result.get("data"),
                    "error": result.get("error"),
                    "created_at": task["updated_at"],
                })

            calls.append({
                "id": task["call_id"],
                "task_id": task["id"],
                "conversation_id": task["conversation_id"],
                "tool_name": "artifact.search",
                "arguments": {
                    "project_id": task["project_id"],
                    "query": task["plan"]["query"],
                },
                "status": task["call_status"],
                "results": results,
                "created_at": task["created_at"],
                "updated_at": task["updated_at"],
            })

        return calls


def task_store():
    from atlas.interfaces import web
    return TaskStore(web.get_workspace_store())


def finish(store, tid, status, result, call_status=None):
    try:
        return store.transition(
            tid, {"executing"}, status, result, call_status
        )
    except HTTPException as exc:
        if exc.status_code == 409 and store.get(tid)["status"] == "cancelled":
            return store.get(tid)
        raise


def run_analysis(store, tid):
    from atlas.interfaces import web

    try:
        with web.lock:
            task = store.get(tid)

            if task["status"] != "executing":
                return

            goal = task["plan"]["goal"]

            context = ProjectContextStore(
                store.workspace
            ).build_context(task["project_id"], goal)

            prompt = (
                "Analise o objetivo abaixo. Responda em texto. "
                "Nao alegue ter executado comandos ou criado arquivos. "
                "Contexto do projeto, nao verificado: "
                + context
                + ". Objetivo: "
                + goal
            )

            response = web.get_atlas().generate(prompt).response

        if not isinstance(response, str) or not response.strip():
            raise ValueError("Empty model response")

        finish(
            store, tid, "completed",
            {"output": response[:32000]},
        )

    except Exception:
        finish(
            store, tid, "failed",
            {"error": "Falha na analise pelo modelo local"},
        )


def approved_search(store, task):
    # The model cannot choose tools, paths, permissions or approval tokens.
    scope = "artifact.search." + task["id"]
    arguments = {
        "project_id": task["project_id"],
        "query": task["plan"]["query"],
    }

    policy = PolicyEngine(
        allowed={Permission.READ_FILE},
        strict_approvals=True,
    )

    registry = ToolRegistry(policy)

    def handler(project_id, query):
        if project_id != task["project_id"]:
            raise PermissionError("Invalid project scope")

        data = search_files(
            store.workspace, project_id, query, max_results=3
        )

        return ToolResult(
            True, json.dumps(data, ensure_ascii=False)
        )

    registry.register(
        ToolManifest(
            name=scope,
            description="Scoped workspace search",
            permission=Permission.READ_FILE,
            risk=RiskLevel.HIGH,
        ),
        handler,
    )

    token = policy.issue_approval(
        Permission.READ_FILE,
        scope,
        ttl_seconds=30,
        arguments=arguments,
    )

    result = registry.execute(
        scope,
        approval_token=token,
        **arguments,
    )

    if not result.success:
        raise PermissionError("Search denied or failed")

    data = json.loads(result.output)
    output = []

    for item in data["results"]:
        output.append(item["path"])

        for snippet in item["snippets"]:
            output.append(
                "Linhas "
                + str(snippet["start_line"])
                + "-"
                + str(snippet["end_line"])
                + ": "
                + snippet["content"]
            )

    return {
        "output": chr(10).join(output) or "Nenhum resultado encontrado.",
        "data": data,
    }


@router.post("/tasks/start", status_code=202)
def start_task(payload: TaskStart, background_tasks: BackgroundTasks):
    store = task_store()
    task = store.create(payload)

    if task["status"] == "executing":
        background_tasks.add_task(run_analysis, store, task["id"])

    return task


@router.get("/tasks")
def list_tasks():
    return task_store().list()


@router.get("/tasks/{task_id}")
def get_task(task_id: str):
    return task_store().get(task_id)


@router.get("/tasks/{task_id}/events")
def task_events(
    task_id: str,
    after_id: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
):
    return task_store().events(task_id, after_id, limit)


@router.get("/tasks/{task_id}/events/stream")
def stream_events(
    task_id: str,
    request: Request,
    after_id: int = Query(0, ge=0),
):
    store = task_store()
    store.get(task_id)

    try:
        cursor = max(after_id, int(request.headers.get("last-event-id", "0")))
    except ValueError:
        raise HTTPException(400, "Cursor invalido")

    async def generate():
        current = cursor
        deadline = time.monotonic() + 30

        while time.monotonic() < deadline:
            if await request.is_disconnected():
                return

            events = await asyncio.to_thread(
                store.events, task_id, current, 100
            )

            for event in events:
                current = event["id"]

                yield (
                    "id: " + str(current) + chr(10)
                    + "event: task_event" + chr(10)
                    + "data: " + json.dumps(event, ensure_ascii=False)
                    + chr(10) * 2
                )

            if not events:
                yield ": keep-alive" + chr(10) * 2

            await asyncio.sleep(1)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )


@router.get("/tool-calls")
def list_tool_calls(conversation_id: str, task_id: str | None = None):
    return task_store().calls(conversation_id, task_id)


@router.post("/tasks/{task_id}/cancel")
def cancel_task(task_id: str):
    return task_store().transition(
        task_id,
        {"executing", "awaiting_approval"},
        "cancelled",
        {"error": "Tarefa cancelada pelo operador"},
        "cancelled",
    )


@router.post("/tasks/{task_id}/tool-calls/{tool_call_id}/decision")
def decide_tool_call(task_id: str, tool_call_id: str, payload: ToolDecision):
    store = task_store()
    task = store.get(task_id)

    if task["call_id"] != tool_call_id:
        raise HTTPException(404, "Operacao nao encontrada")

    if task["status"] != "awaiting_approval":
        raise HTTPException(409, "Operacao nao esta aguardando aprovacao")

    if payload.decision == "reject":
        return store.transition(
            task_id, {"awaiting_approval"}, "failed",
            {"error": "Operacao recusada pelo operador"},
            "rejected",
        )

    task = store.transition(
        task_id, {"awaiting_approval"}, "executing",
        call_status="executing",
    )

    try:
        result = approved_search(store, task)
    except Exception:
        return finish(
            store, task_id, "failed",
            {"error": "Pesquisa recusada ou indisponivel"},
            "failed",
        )

    return finish(store, task_id, "completed", result, "completed")
