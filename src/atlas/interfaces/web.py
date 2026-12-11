"""Interface HTTP do ATLAS.IA; utiliza exclusivamente o Core oficial."""

from copy import deepcopy
from datetime import datetime, timezone
from threading import RLock
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from atlas.__main__ import build_atlas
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
conversations = {}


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


@app.get("/projects")
def projects():
    return [{
        "id": "atlas",
        "name": "ATLAS.IA",
        "description": "Projeto oficial de inteligencia artificial brasileira",
    }]


@app.get("/projects/{project_id}")
def project(project_id: str):
    if project_id != "atlas":
        raise HTTPException(404, "Projeto nao encontrado")
    return projects()[0]


@app.get("/conversations")
def list_conversations():
    with lock:
        return deepcopy(list(conversations.values()))


@app.post("/conversations")
def create_conversation(payload: ConversationCreate):

    if payload.model_id not in (None, "primary"):
        raise HTTPException(400, "Modelo nao configurado")

    with lock:
        cid = str(uuid4())
        conversation = {
            "id": cid,
            "project_id": payload.project_id or "atlas",
            "title": payload.title or "Nova conversa",
            "model_id": "primary",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "messages": [],
        }
        conversations[cid] = conversation
        return deepcopy(conversation)


@app.get("/conversations/{conversation_id}")
def get_conversation(conversation_id: str):
    with lock:
        conversation = conversations.get(conversation_id)
        if conversation is None:
            raise HTTPException(404, "Conversa nao encontrada")
        return deepcopy(conversation)


@app.get("/conversations/{conversation_id}/messages")
def get_messages(conversation_id: str):
    return get_conversation(conversation_id)["messages"]


@app.post("/conversations/{conversation_id}/chat")
def chat(conversation_id: str, payload: ChatMessage):

    message = payload.content.strip()
    if not message:
        raise HTTPException(400, "Mensagem vazia")

    with lock:
        if conversation_id not in conversations:
            raise HTTPException(404, "Conversa nao encontrada")

        conversation = conversations[conversation_id]

        # Each request uses only the history of its own conversation.
        memory = SessionMemory(max_turns=20)

        for turn in conversation["messages"][-20:]:
            memory.add(
                role=ConversationRole(turn["role"]),
                content=turn["content"],
            )

        atlas = get_atlas()

        result = atlas.process_message(
            message,
            session_memory=memory,
        )

        response = result.response

        user_message = {
            "id": str(uuid4()),
            "role": "user",
            "content": message,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        assistant_message = {
            "id": str(uuid4()),
            "role": "assistant",
            "content": response,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        conversations[conversation_id]["messages"].extend(
            [user_message, assistant_message]
        )

        conversation["updated_at"] = datetime.now(timezone.utc).isoformat()

        return deepcopy(assistant_message)
