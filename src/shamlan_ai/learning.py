"""Durable error and survival memory, separate from factual knowledge."""
from __future__ import annotations
import json, sqlite3
from pathlib import Path
from typing import Any
from .memory import utc_now

class LearningMemory:
    def __init__(self, memory_path: str | Path):
        self.path = Path(memory_path).with_name("shamlan_learning.sqlite3")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS error_memory(
              id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL, error TEXT NOT NULL,
              resolution TEXT NOT NULL DEFAULT '', occurrences INTEGER NOT NULL DEFAULT 1,
              resolved INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS survival_memory(
              id INTEGER PRIMARY KEY, capability TEXT NOT NULL, outcome TEXT NOT NULL,
              evidence_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS learning_events(
              id INTEGER PRIMARY KEY, event TEXT NOT NULL, details_json TEXT NOT NULL,
              created_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_error_fingerprint ON error_memory(fingerprint);
            """)
    def record_error(self, fingerprint: str, error: str, resolution: str = "") -> int:
        with sqlite3.connect(self.path) as db:
            row = db.execute("SELECT id,occurrences FROM error_memory WHERE fingerprint=?", (fingerprint,)).fetchone()
            if row:
                db.execute("UPDATE error_memory SET error=?,resolution=CASE WHEN ?='' THEN resolution ELSE ? END, occurrences=?, resolved=0, updated_at=? WHERE id=?",
                    (error,resolution,resolution,row[1]+1,utc_now(),row[0]))
                return int(row[0])
            cur = db.execute("INSERT INTO error_memory(fingerprint,error,resolution,updated_at) VALUES(?,?,?,?)",
                (fingerprint,error,resolution,utc_now()))
            return int(cur.lastrowid)
    def resolve_error(self, error_id: int, resolution: str) -> None:
        with sqlite3.connect(self.path) as db:
            cur=db.execute("UPDATE error_memory SET resolved=1,resolution=?,updated_at=? WHERE id=?",
                           (resolution,utc_now(),error_id))
            if not cur.rowcount: raise KeyError(error_id)
    def record_survival(self, capability: str, outcome: str, evidence: dict[str,Any] | None=None) -> int:
        with sqlite3.connect(self.path) as db:
            cur=db.execute("INSERT INTO survival_memory(capability,outcome,evidence_json,created_at) VALUES(?,?,?,?)",
                (capability,outcome,json.dumps(evidence or {},ensure_ascii=False),utc_now()))
            return int(cur.lastrowid)
    def recall(self, query: str="", limit: int=20) -> dict[str,Any]:
        like=f"%{query}%"
        with sqlite3.connect(self.path) as db:
            db.row_factory=sqlite3.Row
            errors=[dict(r) for r in db.execute("SELECT * FROM error_memory WHERE error LIKE ? OR fingerprint LIKE ? ORDER BY occurrences DESC LIMIT ?",(like,like,limit))]
            survival=[dict(r) for r in db.execute("SELECT * FROM survival_memory WHERE capability LIKE ? OR outcome LIKE ? ORDER BY id DESC LIMIT ?",(like,like,limit))]
        for x in survival: x["evidence"]=json.loads(x.pop("evidence_json"))
        return {"errors":errors,"survival":survival}
