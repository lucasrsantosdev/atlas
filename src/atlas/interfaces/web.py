"""Interface HTTP do ATLAS.IA; utiliza exclusivamente o Core oficial."""

import sqlite3
from functools import lru_cache
from pathlib import Path
from threading import RLock

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from atlas.__main__ import build_atlas
from atlas.paths import data_root
from atlas.interfaces.workspace_store import WorkspaceStore
from atlas.interfaces import project_artifacts
from atlas.interfaces.project_context import (
    ProjectContextStore,
    MemoryCreate,
    MemoryUpdate,
    AgentConfigUpdate,
)
from atlas.models.router import ModelRouterError
from atlas.models.runtime import OllamaRuntime
from atlas.memory import ConversationRole, SessionMemory

app = FastAPI(title="ATLAS.IA", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5174", "http://127.0.0.1:5174"],
    allow_methods=["*"],
    allow_headers=["*"],
)

lock = RLock()
atlas_instance = None
@lru_cache(maxsize=4)
def _workspace_store(root):
    return WorkspaceStore(root)


def get_workspace_store():
    return _workspace_store(Path(data_root()) / "data" / "web_workspace")


def get_atlas():
    global atlas_instance
    with lock:
        if atlas_instance is None:
            atlas_instance = build_atlas()
        return atlas_instance


class ConversationCreate(BaseModel):
    project_id: str | int | None = None
    title: str | None = None
    model_id: str | int | None = None


class ChatMessage(BaseModel):
    content: str


@app.get("/")
def root():
    return {"name": "ATLAS.IA", "status": "online", "core": "official"}


@app.get("/health")
def health():
    atlas = get_atlas()
    return {
        "name": atlas.identity.name,
        "version": atlas.identity.version,
        "status": "ready",
        "core": "atlas.core.app.Atlas",
    }


@app.get("/models")
def models():
    router = get_atlas().model_router

    if router is None:
        return []

    try:
        route = router.get_route("primary")
    except ModelRouterError:
        return []

    return [{
        "id": "primary",
        "name": f"Atlas - {route.model_name}",
        "model_name": route.model_name,
        "provider": route.runtime.provider,
        "enabled": True,
    }]


@app.get("/models/status")
def models_status():
    unavailable = {
        "provider": "ollama",
        "online": False,
        "installed_models": [],
        "running_models": [],
        "running_verified": False,
    }

    router = get_atlas().model_router

    if router is None:
        return unavailable

    try:
        route = router.get_route("primary")
    except ModelRouterError:
        return unavailable

    if not isinstance(route.runtime, OllamaRuntime):
        return unavailable

    return route.runtime.local_model_status()


@app.get("/models/{model_id}")
def get_model(model_id: str):
    for model in models():
        if model["id"] == model_id:
            return model

    raise HTTPException(404, "Modelo nao encontrado")


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    workspace: str | None = Field(default=None, max_length=500)
    metadata: dict = Field(default_factory=dict)
    state: dict = Field(default_factory=dict)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    metadata: dict | None = None
    state: dict | None = None


class ConversationUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    model_id: str | None = None


@app.get("/projects")
def projects():
    with lock:
        return get_workspace_store().list_projects()


@app.get("/projects/{project_id}")
def project(project_id: str):
    with lock:
        try:
            return get_workspace_store().get_project(project_id)
        except KeyError:
            raise HTTPException(404, "Projeto nao encontrado")


@app.post("/projects")
def create_project(payload: ProjectCreate):
    with lock:
        try:
            # Client-supplied workspace paths are not trusted.
            return get_workspace_store().create_project(
                name=payload.name,
                description=payload.description,
                metadata=payload.metadata,
                state=payload.state,
            )
        except (ValueError, TypeError):
            raise HTTPException(400, "Dados de projeto invalidos")


@app.patch("/projects/{project_id}")
def update_project(project_id: str, payload: ProjectUpdate):
    changes = payload.model_dump(exclude_unset=True)

    changes = {
        key: value for key, value in changes.items()
        if value is not None or key == "description"
    }

    with lock:
        try:
            return get_workspace_store().update_project(project_id, changes)
        except KeyError:
            raise HTTPException(404, "Projeto nao encontrado")
        except (ValueError, TypeError):
            raise HTTPException(400, "Dados de projeto invalidos")


@app.delete("/projects/{project_id}")
def delete_project(project_id: str):
    with lock:
        try:
            get_workspace_store().delete_project(project_id)
        except KeyError:
            raise HTTPException(404, "Projeto nao encontrado")
        except (ValueError, sqlite3.IntegrityError):
            raise HTTPException(409, "Projeto protegido ou com conversas")

        return {"deleted": True}


@app.get("/conversations")
def list_conversations():
    with lock:
        return get_workspace_store().list_conversations()


@app.post("/conversations")
def create_conversation(payload: ConversationCreate):
    if payload.model_id not in (None, "primary"):
        raise HTTPException(400, "Modelo nao configurado")

    with lock:
        pid = str(payload.project_id) if payload.project_id is not None else "atlas"

        try:
            get_workspace_store().get_project(pid)

            return get_workspace_store().create_conversation(
                pid,
                payload.title or "Nova conversa",
            )
        except KeyError:
            raise HTTPException(404, "Projeto nao encontrado")
        except ValueError:
            raise HTTPException(400, "Titulo invalido")


@app.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str):
    with lock:
        try:
            return get_workspace_store().get_conversation(conversation_id)
        except KeyError:
            raise HTTPException(404, "Conversa nao encontrada")


@app.patch("/conversations/{conversation_id}")
def update_conversation(conversation_id: str, payload: ConversationUpdate):
    if payload.model_id not in (None, "primary"):
        raise HTTPException(400, "Modelo nao configurado")

    with lock:
        try:
            return get_workspace_store().update_conversation(
                conversation_id,
                title=payload.title,
            )
        except KeyError:
            raise HTTPException(404, "Conversa nao encontrada")
        except ValueError:
            raise HTTPException(400, "Titulo invalido")


@app.get("/conversations/{conversation_id}/messages")
def get_messages(conversation_id: str):
    return get_conversation(conversation_id)["messages"]


@app.post("/conversations/{conversation_id}/chat")
def chat(conversation_id: str, payload: ChatMessage):
    message = payload.content.strip()

    if not message or len(message) > 32000:
        raise HTTPException(400, "Mensagem vazia ou acima do limite")

    with lock:
        conversation = get_conversation(conversation_id)
        memory = SessionMemory(max_turns=20)

        for turn in conversation["messages"][-20:]:
            memory.add(
                role=ConversationRole(turn["role"]),
                content=turn["content"],
            )

        project_context = ProjectContextStore(
            get_workspace_store()
        ).build_context(conversation["project_id"], message)

        result = get_atlas().process_message(
            message,
            session_memory=memory,
            project_context=project_context,
        )

        return get_workspace_store().append_turn(
            conversation_id,
            message,
            result.response,
        )


def get_project_context_store():
    return ProjectContextStore(get_workspace_store())


@app.get("/memories")
def list_memories(project_id: str):
    with lock:
        try:
            return get_project_context_store().list_memories(project_id)
        except KeyError:
            raise HTTPException(404, "Projeto nao encontrado")


@app.post("/memories")
def create_memory(payload: MemoryCreate):
    with lock:
        try:
            return get_project_context_store().create_memory(payload)
        except KeyError:
            raise HTTPException(404, "Projeto nao encontrado")


@app.get("/memories/{memory_id}")
def get_memory(memory_id: str):
    with lock:
        try:
            return get_project_context_store().get_memory(memory_id)
        except KeyError:
            raise HTTPException(404, "Memoria nao encontrada")


@app.patch("/memories/{memory_id}")
def update_memory(memory_id: str, payload: MemoryUpdate):
    with lock:
        try:
            return get_project_context_store().update_memory(
                memory_id, payload
            )
        except KeyError:
            raise HTTPException(404, "Memoria nao encontrada")
        except ValueError:
            raise HTTPException(400, "Dados ou escopo invalidos")


@app.delete("/memories/{memory_id}")
def delete_memory(memory_id: str):
    with lock:
        try:
            get_project_context_store().delete_memory(memory_id)
            return {"deleted": True}
        except KeyError:
            raise HTTPException(404, "Memoria nao encontrada")


@app.get("/projects/{project_id}/agent-config")
def get_agent_config(project_id: str):
    with lock:
        try:
            return get_project_context_store().get_config(project_id)
        except KeyError:
            raise HTTPException(404, "Projeto nao encontrado")


@app.put("/projects/{project_id}/agent-config")
def save_agent_config(project_id: str, payload: AgentConfigUpdate):
    with lock:
        try:
            return get_project_context_store().save_config(
                project_id, payload
            )
        except KeyError:
            raise HTTPException(404, "Projeto nao encontrado")
        except ValueError:
            raise HTTPException(400, "Configuracao invalida")


@app.get("/projects/{project_id}/artifacts")
def list_project_artifacts(project_id: str):
    with lock:
        try:
            return project_artifacts.inventory(
                get_workspace_store(), project_id
            )
        except KeyError:
            raise HTTPException(404, "Projeto nao encontrado")
        except (OSError, RuntimeError, ValueError):
            raise HTTPException(400, "Workspace invalido")


@app.get("/projects/{project_id}/artifacts/excerpt")
def read_project_artifact(
    project_id: str,
    path: str,
    start_line: int = 1,
    max_lines: int = 200,
):
    with lock:
        try:
            return project_artifacts.excerpt(
                get_workspace_store(),
                project_id,
                path,
                start_line,
                max_lines,
            )
        except KeyError:
            raise HTTPException(404, "Projeto nao encontrado")
        except (OSError, RuntimeError, ValueError):
            raise HTTPException(400, "Arquivo ou caminho invalido")


@app.get("/projects/{project_id}/artifacts/search")
def search_project_artifacts(
    project_id: str,
    q: str,
    max_results: int = 10,
):
    with lock:
        try:
            return project_artifacts.search_files(
                get_workspace_store(),
                project_id,
                q,
                max_results,
            )
        except KeyError:
            raise HTTPException(404, "Projeto nao encontrado")
        except (OSError, RuntimeError, ValueError):
            raise HTTPException(400, "Pesquisa invalida")


from atlas.interfaces.workspace_tasks import router as workspace_tasks_router

app.include_router(workspace_tasks_router)
