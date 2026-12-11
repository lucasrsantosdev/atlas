"""Explicit, project-scoped context for the local Atlas workspace."""

import json
import re
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from atlas.interfaces.workspace_store import utc_now


MemoryKind = Literal[
    "user_fact",
    "user_preference",
    "user_claim",
    "project_state",
    "instruction",
]


class MemoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    project_id: str
    type: MemoryKind
    key: str = Field(min_length=1, max_length=200)
    value: str = Field(min_length=1, max_length=5000)
    source: str = Field(min_length=1, max_length=120)
    confidence: float | None = Field(default=None, ge=0, le=1)


class MemoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str | None = None
    type: MemoryKind | None = None
    key: str | None = None
    value: str | None = None
    source: str | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)


class AgentSkill(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=80)
    content: str = Field(default="", max_length=4000)
    enabled: StrictBool = True


class AgentConfigUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instructions: str = Field(default="", max_length=12000)
    skills: list[AgentSkill] = Field(default_factory=list, max_length=12)


class ProjectContextStore:
    def __init__(self, workspace):
        self.workspace = workspace

        with workspace.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS workspace_memories (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    type TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    source TEXT NOT NULL,
                    confidence REAL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(project_id) REFERENCES projects(id)
                        ON DELETE RESTRICT
                );

                CREATE INDEX IF NOT EXISTS idx_workspace_memories_project
                    ON workspace_memories(project_id, updated_at);

                CREATE TABLE IF NOT EXISTS workspace_agent_config (
                    project_id TEXT PRIMARY KEY,
                    instructions TEXT NOT NULL,
                    skills TEXT NOT NULL,
                    FOREIGN KEY(project_id) REFERENCES projects(id)
                        ON DELETE CASCADE
                );
            """)

    def list_memories(self, project_id):
        self.workspace.get_project(project_id)

        with self.workspace.connect() as db:
            rows = db.execute(
                """SELECT * FROM workspace_memories
                   WHERE project_id=?
                   ORDER BY updated_at DESC,id""",
                (project_id,),
            ).fetchall()

            return [dict(row) for row in rows]

    def get_memory(self, memory_id):
        with self.workspace.connect() as db:
            row = db.execute(
                "SELECT * FROM workspace_memories WHERE id=?",
                (memory_id,),
            ).fetchone()

            if row is None:
                raise KeyError("Memory not found")

            return dict(row)

    def create_memory(self, payload):
        self.workspace.get_project(payload.project_id)

        data = payload.model_dump()
        mid = str(uuid4())
        now = utc_now()

        with self.workspace.connect() as db:
            db.execute(
                """INSERT INTO workspace_memories
                   (id,project_id,type,key,value,source,
                    confidence,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    mid, data["project_id"], data["type"],
                    data["key"], data["value"], data["source"],
                    data["confidence"], now, now,
                ),
            )

        return self.get_memory(mid)

    def update_memory(self, memory_id, payload):
        current = self.get_memory(memory_id)
        changes = payload.model_dump(exclude_unset=True)

        if "project_id" in changes:
            if changes["project_id"] != current["project_id"]:
                raise ValueError("Memory scope cannot be changed")

        data = {
            key: current[key]
            for key in MemoryCreate.model_fields
        }

        data.update(changes)
        valid = MemoryCreate.model_validate(data)

        with self.workspace.connect() as db:
            cursor = db.execute(
                """UPDATE workspace_memories
                   SET type=?,key=?,value=?,source=?,
                       confidence=?,updated_at=?
                   WHERE id=? AND project_id=?""",
                (
                    valid.type, valid.key, valid.value,
                    valid.source, valid.confidence,
                    utc_now(), memory_id, current["project_id"],
                ),
            )

            if cursor.rowcount != 1:
                raise KeyError("Memory not found")

        return self.get_memory(memory_id)

    def delete_memory(self, memory_id):
        with self.workspace.connect() as db:
            cursor = db.execute(
                "DELETE FROM workspace_memories WHERE id=?",
                (memory_id,),
            )

            if cursor.rowcount != 1:
                raise KeyError("Memory not found")

    def get_config(self, project_id):
        self.workspace.get_project(project_id)

        with self.workspace.connect() as db:
            row = db.execute(
                """SELECT instructions,skills
                   FROM workspace_agent_config
                   WHERE project_id=?""",
                (project_id,),
            ).fetchone()

        return {
            "project_id": project_id,
            "instructions": row["instructions"] if row else "",
            "skills": json.loads(row["skills"]) if row else [],
            "instruction_file": None,
            "limits": {
                "instructions_chars": 12000,
                "skills": 12,
                "skill_content_chars": 4000,
                "enabled_skill_total_chars": 12000,
            },
        }

    def save_config(self, project_id, payload):
        self.workspace.get_project(project_id)

        skills = [item.model_dump() for item in payload.skills]
        names = set()

        for item in skills:
            name = item["name"].strip()
            folded = name.casefold()

            if not name or folded in names:
                raise ValueError("Invalid or duplicate skill name")

            names.add(folded)
            item["name"] = name

        enabled_total = sum(
            len(item["content"]) for item in skills
            if item["enabled"] is True
        )

        if enabled_total > 12000:
            raise ValueError("Enabled skill limit exceeded")

        with self.workspace.connect() as db:
            db.execute(
                """INSERT INTO workspace_agent_config
                   (project_id,instructions,skills)
                   VALUES (?,?,?)
                   ON CONFLICT(project_id) DO UPDATE SET
                       instructions=excluded.instructions,
                       skills=excluded.skills""",
                (
                    project_id,
                    payload.instructions,
                    json.dumps(skills, ensure_ascii=False),
                ),
            )

        return self.get_config(project_id)

    def build_context(self, project_id, query):
        config = self.get_config(project_id)

        terms = {
            term for term in re.findall(
                r"\w+", query.casefold()
            )
            if len(term) >= 3
        }

        records = []

        for item in self.list_memories(project_id):
            text = (item["key"] + " " + item["value"]).casefold()
            words = set(re.findall(r"\w+", text))
            score = len(terms & words)

            if score:
                records.append((score, item))

        records.sort(key=lambda item: -item[0])

        memories = [
            {
                "id": item["id"],
                "type": item["type"],
                "key": item["key"],
                "value": item["value"][:400],
                "source": item["source"],
            }
            for _, item in records[:4]
        ]

        skills = [
            {"name": item["name"], "content": item["content"][:500]}
            for item in config["skills"]
            if item["enabled"] is True
        ][:3]

        if not memories and not skills and not config["instructions"]:
            return ""

        return json.dumps(
            {
                "instructions": config["instructions"][:2000],
                "skills": skills,
                "memories": memories,
            },
            ensure_ascii=False,
        )
