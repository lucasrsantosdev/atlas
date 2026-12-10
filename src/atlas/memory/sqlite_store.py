from __future__ import annotations
from contextlib import closing
import json, sqlite3, math, re
from datetime import datetime, timezone
from pathlib import Path
from atlas.paths import data_root
from atlas.memory.models import MemoryRecord, MemorySource, MemoryType, MemoryVerification

def _terms(s): return set(re.findall(r'\w+',s.casefold(),re.UNICODE))
def _recency(created):
    try: days=max(0,(datetime.now(timezone.utc)-datetime.fromisoformat(created)).total_seconds()/86400); return math.exp(-days/180)
    except Exception:return .5
class SqliteMemoryStore:
    def __init__(self,path:str|Path|None=None)->None:self.path=Path(path) if path is not None else data_root() / 'data/memory/atlas.db';self.path.parent.mkdir(parents=True,exist_ok=True);self._init()
    def _connect(self):return sqlite3.connect(self.path)
    def _init(self):
        with closing(self._connect()) as c, c:
            c.execute("CREATE TABLE IF NOT EXISTS memories(id TEXT PRIMARY KEY,memory_type TEXT,content TEXT,source TEXT,created_at TEXT,verification TEXT,confidence REAL,authorized INTEGER,tags TEXT,metadata TEXT,status TEXT DEFAULT 'active',valid_from TEXT,valid_until TEXT,supersedes TEXT)")
            try:c.execute('CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts USING fts5(id UNINDEXED,content,tags)')
            except sqlite3.OperationalError:pass
    def _fts_available(self, connection):
        return connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name=?",
            ("memories_fts",),
        ).fetchone() is not None

    def _save(self, connection, record):
        if not record.authorized:
            raise ValueError("Memory is not authorized")

        metadata = record.metadata

        previous = connection.execute(
            "SELECT status FROM memories WHERE id=?",
            (record.id,),
        ).fetchone()

        if previous and previous[0] != "active":
            raise ValueError("Inactive memory cannot be overwritten")

        if metadata.get("status", "active") != "active":
            raise ValueError("New memory must be active")

        connection.execute(
            "INSERT OR REPLACE INTO memories VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                record.id,
                record.memory_type.value,
                record.content,
                record.source.value,
                record.created_at,
                record.verification.value,
                record.confidence,
                1,
                json.dumps(record.tags),
                json.dumps(metadata, ensure_ascii=False),
                "active",
                metadata.get("valid_from"),
                metadata.get("valid_until"),
                metadata.get("supersedes"),
            ),
        )

        if self._fts_available(connection):
            connection.execute(
                "DELETE FROM memories_fts WHERE id=?",
                (record.id,),
            )
            connection.execute(
                "INSERT INTO memories_fts VALUES(?,?,?)",
                (record.id, record.content, " ".join(record.tags)),
            )

    def save(self, record):
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            self._save(connection, record)

    def _record(self,row):return MemoryRecord(id=row[0],memory_type=MemoryType(row[1]),content=row[2],source=MemorySource(row[3]),created_at=row[4],verification=MemoryVerification(row[5]),confidence=row[6],authorized=bool(row[7]),tags=tuple(json.loads(row[8])),metadata=json.loads(row[9]))
    def get_by_id(self, memory_id):
        with closing(self._connect()) as connection, connection:
            row = connection.execute(
                "SELECT * FROM memories WHERE id=? AND status=? AND authorized=1",
                (memory_id, "active"),
            ).fetchone()
        return self._record(row) if row else None

    def search_text(self,query,*,memory_type=None,limit=10):
        sql="SELECT * FROM memories WHERE status='active' AND authorized=1";args=[]
        if memory_type:sql+=' AND memory_type=?';args.append(memory_type.value)
        with closing(self._connect()) as c, c:
            rows=c.execute(sql+' ORDER BY created_at DESC, rowid DESC',args).fetchall(); fts={}
            try:
                for rid,rank in c.execute("SELECT id,bm25(memories_fts) FROM memories_fts WHERE memories_fts MATCH ? LIMIT 100",(query,)): fts[rid]=1/(1+abs(float(rank)))
            except sqlite3.OperationalError: pass
        qt=_terms(query); ranked=[]
        for row in rows:
            r=self._record(row); terms=_terms(r.content+' '+' '.join(r.tags)); lexical=len(qt&terms)/max(1,len(qt)); importance=float(r.metadata.get('importance',.5)); score=.25*lexical+.20*fts.get(r.id,0.0)+.20*_recency(r.created_at)+.20*r.confidence+.15*importance
            if lexical>0 or query.casefold() in r.content.casefold():ranked.append((score,r))
        return tuple(r for _,r in sorted(ranked,key=lambda x:x[0],reverse=True)[:limit])
    def _deactivate(self, connection, memory_id, status):
        connection.execute(
            "UPDATE memories SET status=? WHERE id=? AND status=?",
            (status, memory_id, "active"),
        )

        if self._fts_available(connection):
            connection.execute(
                "DELETE FROM memories_fts WHERE id=?",
                (memory_id,),
            )

    def supersede(self, old_id, new_record):
        if old_id == new_record.id:
            raise ValueError("Replacement requires a new ID")

        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")

            exists = connection.execute(
                "SELECT 1 FROM memories WHERE id=? AND status=? AND authorized=1",
                (old_id, "active"),
            ).fetchone()

            if not exists:
                raise ValueError("Original active memory not found")

            if connection.execute(
                "SELECT 1 FROM memories WHERE id=?",
                (new_record.id,),
            ).fetchone():
                raise ValueError("Replacement ID already exists")

            self._save(connection, new_record)
            self._deactivate(connection, old_id, "superseded")

    def forget(self, memory_id):
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            self._deactivate(connection, memory_id, "forgotten")

    def search_tags(self,tags,*,memory_type=None,match_all=True,limit=10):
        records=self.recent(memory_type=memory_type,limit=1000);wanted={t.casefold() for t in tags};out=[r for r in records if (wanted<={t.casefold() for t in r.tags} if match_all else bool(wanted&{t.casefold() for t in r.tags}))];return tuple(out[:limit])
    def recent(self,*,memory_type=None,limit=10):
        sql="SELECT * FROM memories WHERE status='active' AND authorized=1";args=[]
        if memory_type:sql+=' AND memory_type=?';args.append(memory_type.value)
        sql+=' ORDER BY created_at DESC, rowid DESC LIMIT ?';args.append(limit)
        with closing(self._connect()) as c, c:rows=c.execute(sql,args).fetchall()
        return tuple(self._record(r) for r in rows)

    def consolidate(self, limit=1000):
        records=self.recent(limit=limit);seen={};merged=[]
        for r in records:
            key=(r.memory_type.value, r.content.strip().casefold())
            if key in seen:
                self.forget(r.id);merged.append(r.id)
            else:seen[key]=r.id
        return tuple(merged)
