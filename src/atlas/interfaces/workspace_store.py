"""Local single-user workspace persistence for the official Atlas Core."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def clean_name(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 200:
        raise ValueError("Invalid name or title")
    return value.strip()


def encode_object(value):
    if not isinstance(value, dict):
        raise ValueError("Object required")

    encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)

    if len(encoded.encode("utf-8")) > 100_000:
        raise ValueError("Metadata exceeds size limit")

    return encoded


class WorkspaceStore:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.database = self.root / "workspace_v0.sqlite3"

        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS projects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    description TEXT,
                    metadata TEXT NOT NULL DEFAULT '{}',
                    state TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    model_id TEXT NOT NULL CHECK(model_id = 'primary'),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY(project_id) REFERENCES projects(id)
                        ON DELETE RESTRICT
                );

                CREATE TABLE IF NOT EXISTS messages (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    id TEXT NOT NULL UNIQUE,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                    content TEXT NOT NULL CHECK(length(trim(content)) > 0),
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(conversation_id) REFERENCES conversations(id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_workspace_conversations
                    ON conversations(project_id);

                CREATE INDEX IF NOT EXISTS idx_workspace_messages
                    ON messages(conversation_id, seq);
            """)

            now = utc_now()

            db.execute(
                """INSERT OR IGNORE INTO projects
                   (id,name,description,created_at,updated_at)
                   VALUES (?,?,?,?,?)""",
                ("atlas", "ATLAS.IA", "Projeto oficial Atlas", now, now),
            )

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.database, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")

        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def project_dict(row):
        if row is None:
            raise KeyError("Project not found")

        item = dict(row)
        item["metadata"] = json.loads(item["metadata"])
        item["state"] = json.loads(item["state"])
        item["workspace"] = "workspaces/" + item["id"]
        return item

    def list_projects(self):
        with self.connect() as db:
            rows = db.execute(
                "SELECT * FROM projects ORDER BY created_at,id"
            ).fetchall()

            return [self.project_dict(row) for row in rows]

    def get_project(self, project_id):
        with self.connect() as db:
            row = db.execute(
                "SELECT * FROM projects WHERE id=?",
                (project_id,),
            ).fetchone()

            return self.project_dict(row)

    def create_project(self, name, description=None, metadata=None, state=None):
        pid = str(uuid4())
        now = utc_now()

        name = clean_name(name)
        metadata = encode_object({} if metadata is None else metadata)
        state = encode_object({} if state is None else state)

        with self.connect() as db:
            db.execute(
                """INSERT INTO projects
                   (id,name,description,metadata,state,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?)""",
                (pid,name,description,metadata,state,now,now),
            )

        return self.get_project(pid)

    def update_project(self, project_id, changes):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")

            row = db.execute(
                "SELECT * FROM projects WHERE id=?",
                (project_id,),
            ).fetchone()

            current = self.project_dict(row)
            current.update(changes)

            db.execute(
                """UPDATE projects
                   SET name=?,description=?,metadata=?,state=?,updated_at=?
                   WHERE id=?""",
                (
                    clean_name(current["name"]),
                    current["description"],
                    encode_object(current["metadata"]),
                    encode_object(current["state"]),
                    utc_now(),
                    project_id,
                ),
            )

        return self.get_project(project_id)

    def delete_project(self, project_id):
        if project_id == "atlas":
            raise ValueError("Default project is protected")

        with self.connect() as db:
            cursor = db.execute(
                "DELETE FROM projects WHERE id=?",
                (project_id,),
            )

            if cursor.rowcount != 1:
                raise KeyError("Project not found")

    @staticmethod
    def conversation_dict(row):
        if row is None:
            raise KeyError("Conversation not found")

        return {**dict(row), "mode": "chat"}

    def create_conversation(self, project_id, title):
        cid = str(uuid4())
        now = utc_now()

        with self.connect() as db:
            db.execute(
                """INSERT INTO conversations
                   (id,project_id,title,model_id,created_at,updated_at)
                   VALUES (?,?,?,?,?,?)""",
                (cid,project_id,clean_name(title),"primary",now,now),
            )

        return self.get_conversation(cid)

    def list_conversations(self):
        with self.connect() as db:
            rows = db.execute(
                """SELECT * FROM conversations
                   ORDER BY updated_at DESC,id"""
            ).fetchall()

            return [self.conversation_dict(row) for row in rows]

    def get_conversation(self, cid):
        with self.connect() as db:
            db.execute("BEGIN")

            row = db.execute(
                "SELECT * FROM conversations WHERE id=?",
                (cid,),
            ).fetchone()

            item = self.conversation_dict(row)

            item["messages"] = [
                dict(message)
                for message in db.execute(
                    """SELECT id,role,content,created_at
                       FROM messages WHERE conversation_id=?
                       ORDER BY seq""",
                    (cid,),
                )
            ]

            return item

    def update_conversation(self, cid, title=None):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")

            row = db.execute(
                "SELECT * FROM conversations WHERE id=?",
                (cid,),
            ).fetchone()

            current = self.conversation_dict(row)
            new_title = current["title"] if title is None else clean_name(title)

            db.execute(
                """UPDATE conversations SET title=?,updated_at=?
                   WHERE id=?""",
                (new_title,utc_now(),cid),
            )

        return self.get_conversation(cid)

    def append_turn(self, cid, user, assistant):
        now = utc_now()

        response = {
            "id": str(uuid4()),
            "role": "assistant",
            "content": assistant,
            "created_at": now,
        }

        # Both messages commit together or roll back together.
        with self.connect() as db:
            db.execute(
                """INSERT INTO messages
                   (id,conversation_id,role,content,created_at)
                   VALUES (?,?,?,?,?)""",
                (str(uuid4()),cid,"user",user,now),
            )

            db.execute(
                """INSERT INTO messages
                   (id,conversation_id,role,content,created_at)
                   VALUES (?,?,?,?,?)""",
                (response["id"],cid,"assistant",assistant,now),
            )

            db.execute(
                "UPDATE conversations SET updated_at=? WHERE id=?",
                (now,cid),
            )

        return response
