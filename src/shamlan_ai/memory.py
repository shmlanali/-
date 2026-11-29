"""SQLite-backed layered memory with explicit promotion and audit history."""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryStore:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path or os.getenv("SHAMLAN_MEMORY_PATH", "data/shamlan_memory.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS knowledge (
                id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
                content TEXT NOT NULL, sources_json TEXT NOT NULL DEFAULT '[]',
                confidence REAL NOT NULL CHECK(confidence >= 0 AND confidence <= 1),
                usefulness TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('candidate','verified','rejected','conflicted')),
                created_at TEXT NOT NULL, reviewed_at TEXT)""")
            conn.execute("""CREATE TABLE IF NOT EXISTS owner_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT, note TEXT NOT NULL, created_at TEXT NOT NULL)""")
            # Additive migration: preserve every existing knowledge and owner note row.
            columns = {r["name"] for r in conn.execute("PRAGMA table_info(knowledge)")}
            for name, declaration in (
                ("evidence_for_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("evidence_against_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("source_confidence", "REAL NOT NULL DEFAULT 0.0"),
            ):
                if name not in columns:
                    conn.execute(f"ALTER TABLE knowledge ADD COLUMN {name} {declaration}")
            # Upgrade the legacy CHECK constraint without losing any knowledge rows.
            schema = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='knowledge'").fetchone()[0]
            if "'conflicted'" not in schema:
                conn.execute("ALTER TABLE knowledge RENAME TO knowledge_legacy_migration")
                conn.execute("""CREATE TABLE knowledge (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
                    content TEXT NOT NULL, sources_json TEXT NOT NULL DEFAULT '[]',
                    confidence REAL NOT NULL CHECK(confidence >= 0 AND confidence <= 1),
                    usefulness TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('candidate','verified','rejected','conflicted')),
                    created_at TEXT NOT NULL, reviewed_at TEXT,
                    evidence_for_json TEXT NOT NULL DEFAULT '[]',
                    evidence_against_json TEXT NOT NULL DEFAULT '[]',
                    source_confidence REAL NOT NULL DEFAULT 0.0)""")
                conn.execute("""INSERT INTO knowledge
                    (id,title,content,sources_json,confidence,usefulness,status,created_at,reviewed_at,
                     evidence_for_json,evidence_against_json,source_confidence)
                    SELECT id,title,content,sources_json,confidence,usefulness,status,created_at,reviewed_at,
                     evidence_for_json,evidence_against_json,source_confidence
                    FROM knowledge_legacy_migration""")
                conn.execute("DROP TABLE knowledge_legacy_migration")
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS short_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                    role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS experiences (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, summary TEXT NOT NULL,
                    outcome TEXT NOT NULL, metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS errors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, error TEXT NOT NULL,
                    solution TEXT NOT NULL DEFAULT '', resolved INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS sources (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, url TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL DEFAULT '', source_type TEXT NOT NULL DEFAULT '',
                    accessed_at TEXT NOT NULL, metadata_json TEXT NOT NULL DEFAULT '{}');
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT NOT NULL,
                    details_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS idx_knowledge_status ON knowledge(status);
                CREATE INDEX IF NOT EXISTS idx_short_session ON short_memory(session_id);
            """)

    def _audit(self, event: str, details: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute("INSERT INTO audit_log(event,details_json,created_at) VALUES(?,?,?)",
                         (event, json.dumps(details, ensure_ascii=False), utc_now()))

    def add_candidate(self, title: str, content: str, sources: list[str],
                      confidence: float, usefulness: str,
                      evidence_for: list[str] | None = None,
                      evidence_against: list[str] | None = None) -> int:
        if not 0 <= confidence <= 1:
            raise ValueError("confidence must be between 0 and 1")
        with self._connect() as conn:
            cur = conn.execute("""INSERT INTO knowledge
                (title,content,sources_json,confidence,usefulness,status,created_at,
                 evidence_for_json,evidence_against_json,source_confidence)
                VALUES(?,?,?,?,?,'candidate',?,?,?,?)""",
                (title, content, json.dumps(sources, ensure_ascii=False), confidence,
                 usefulness, utc_now(), json.dumps(evidence_for or [], ensure_ascii=False),
                 json.dumps(evidence_against or [], ensure_ascii=False), confidence))
            item_id = int(cur.lastrowid)
        self._audit("knowledge.candidate", {"id": item_id})
        return item_id

    def review(self, item_id: int, approve: bool) -> None:
        with self._connect() as conn:
            cur = conn.execute("""UPDATE knowledge SET status=?,reviewed_at=?
                WHERE id=? AND status='candidate'""",
                ("verified" if approve else "rejected", utc_now(), item_id))
            if cur.rowcount == 0:
                raise KeyError(f"No pending candidate with id {item_id}")
        self._audit("knowledge.review", {"id": item_id, "approved": approve})

    def set_conflicted(self, item_id: int) -> None:
        with self._connect() as conn:
            cur = conn.execute("""UPDATE knowledge SET status='conflicted',reviewed_at=?
                WHERE id=? AND status='candidate'""", (utc_now(), item_id))
            if cur.rowcount == 0:
                raise KeyError(f"No pending candidate with id {item_id}")
        self._audit("knowledge.conflicted", {"id": item_id})

    def search(self, query: str = "", verified_only: bool = True) -> list[dict[str, Any]]:
        sql, params = "SELECT * FROM knowledge", []
        clauses = []
        if verified_only:
            clauses.append("status='verified'")
        if query.strip():
            clauses.append("(title LIKE ? OR content LIKE ?)")
            params.extend([f"%{query}%", f"%{query}%"])
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY id DESC"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [self._knowledge_dict(row) for row in rows]

    @staticmethod
    def _knowledge_dict(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        for field, target in (("sources_json", "sources"),
                              ("evidence_for_json", "evidence_for"),
                              ("evidence_against_json", "evidence_against")):
            item[target] = json.loads(item.pop(field, "[]") or "[]")
        return item

    def pending(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM knowledge WHERE status='candidate' ORDER BY id DESC").fetchall()
        return [self._knowledge_dict(row) for row in rows]

    def add_owner_note(self, note: str) -> None:
        with self._connect() as conn:
            conn.execute("INSERT INTO owner_notes(note,created_at) VALUES(?,?)", (note, utc_now()))
        self._audit("owner.instruction", {"length": len(note)})

    def owner_notes(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._connect() as conn:
            return [dict(r) for r in conn.execute(
                "SELECT * FROM owner_notes ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]

    def remember_short(self, session_id: str, role: str, content: str) -> None:
        with self._connect() as conn:
            conn.execute("INSERT INTO short_memory(session_id,role,content,created_at) VALUES(?,?,?,?)",
                         (session_id, role, content, utc_now()))

    def short_history(self, session_id: str, limit: int = 30) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("""SELECT * FROM (SELECT * FROM short_memory
                WHERE session_id=? ORDER BY id DESC LIMIT ?) ORDER BY id""",
                (session_id, limit)).fetchall()
        return [dict(r) for r in rows]

    def add_experience(self, summary: str, outcome: str, metadata: dict[str, Any] | None = None) -> int:
        with self._connect() as conn:
            cur = conn.execute("INSERT INTO experiences(summary,outcome,metadata_json,created_at) VALUES(?,?,?,?)",
                (summary, outcome, json.dumps(metadata or {}, ensure_ascii=False), utc_now()))
            return int(cur.lastrowid)

    def add_error(self, error: str, solution: str = "") -> int:
        with self._connect() as conn:
            cur = conn.execute("INSERT INTO errors(error,solution,created_at) VALUES(?,?,?)",
                               (error, solution, utc_now()))
            return int(cur.lastrowid)

    def record_source(self, url: str, title: str = "", source_type: str = "",
                      metadata: dict[str, Any] | None = None) -> None:
        with self._connect() as conn:
            conn.execute("""INSERT INTO sources(url,title,source_type,accessed_at,metadata_json)
                VALUES(?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET title=excluded.title,
                source_type=excluded.source_type,accessed_at=excluded.accessed_at,
                metadata_json=excluded.metadata_json""",
                (url, title, source_type, utc_now(), json.dumps(metadata or {}, ensure_ascii=False)))

    def stats(self) -> dict[str, int]:
        tables = ("knowledge", "short_memory", "experiences", "errors", "sources", "owner_notes")
        with self._connect() as conn:
            return {table: int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
                    for table in tables}
