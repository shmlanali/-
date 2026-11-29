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
                CREATE TABLE IF NOT EXISTS semantic_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT NOT NULL,
                    key TEXT NOT NULL, value TEXT NOT NULL, confidence REAL NOT NULL DEFAULT 0.5,
                    source TEXT NOT NULL DEFAULT 'conversation', created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL, UNIQUE(category,key));
                CREATE TABLE IF NOT EXISTS survival_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, component TEXT NOT NULL,
                    version TEXT NOT NULL, backup_path TEXT NOT NULL DEFAULT '',
                    health TEXT NOT NULL, details_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS skills (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
                    description TEXT NOT NULL, procedure TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'candidate', success_count INTEGER NOT NULL DEFAULT 0,
                    failure_count INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS skill_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
                    description TEXT NOT NULL, procedure TEXT NOT NULL,
                    status TEXT NOT NULL, created_at TEXT NOT NULL, restored_at TEXT);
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


    def remember_semantic(self, category: str, key: str, value: str,
                          confidence: float = 0.5, source: str = "conversation") -> None:
        if not 0 <= confidence <= 1: raise ValueError("confidence must be between 0 and 1")
        now = utc_now()
        with self._connect() as conn:
            conn.execute("""INSERT INTO semantic_memory(category,key,value,confidence,source,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?) ON CONFLICT(category,key) DO UPDATE SET
                value=excluded.value,confidence=excluded.confidence,source=excluded.source,updated_at=excluded.updated_at""",
                (category, key, value, confidence, source, now, now))
        self._audit("memory.semantic_upsert", {"category": category, "key_length": len(key)})

    def retrieve_context(self, query: str, limit: int = 8) -> list[dict[str, str]]:
        terms = [x for x in query.split() if len(x) > 2][:8]
        found: list[dict[str, str]] = []
        with self._connect() as conn:
            rows = conn.execute("SELECT title,content FROM knowledge WHERE status='verified' ORDER BY confidence DESC,id DESC LIMIT 100").fetchall()
            for row in rows:
                text = f"{row['title']}: {row['content']}"
                if not terms or any(term.casefold() in text.casefold() for term in terms):
                    found.append({"kind":"verified_knowledge","text":text})
                    if len(found) >= limit: return found
            for row in conn.execute("SELECT category,key,value FROM semantic_memory ORDER BY confidence DESC,updated_at DESC LIMIT 100"):
                text = f"{row['category']} / {row['key']}: {row['value']}"
                if not terms or any(term.casefold() in text.casefold() for term in terms):
                    found.append({"kind":"semantic_memory","text":text})
                    if len(found) >= limit: return found
            for row in conn.execute("SELECT note FROM owner_notes ORDER BY id DESC LIMIT 30"):
                if not terms or any(term.casefold() in row["note"].casefold() for term in terms):
                    found.append({"kind":"owner_preference","text":row["note"]})
                    if len(found) >= limit: return found
            for row in conn.execute("SELECT error,solution FROM errors WHERE resolved=1 ORDER BY id DESC LIMIT 30"):
                text = f"خطأ سابق: {row['error']}؛ الحل: {row['solution']}"
                if not terms or any(term.casefold() in text.casefold() for term in terms):
                    found.append({"kind":"resolved_error","text":text})
                    if len(found) >= limit: return found
            for row in conn.execute("SELECT summary,outcome,metadata_json FROM experiences ORDER BY id DESC LIMIT 40"):
                text = f"تجربة سابقة: {row['summary']}؛ النتيجة: {row['outcome']}؛ التفاصيل: {row['metadata_json']}"
                if not terms or any(term.casefold() in text.casefold() for term in terms):
                    found.append({"kind":"past_experience","text":text})
                    if len(found) >= limit: return found
            for row in conn.execute("SELECT component,version,health,details_json FROM survival_memory ORDER BY id DESC LIMIT 40"):
                text = "سجل النجاة: " + row["component"] + "؛ النسخة: " + row["version"] + "؛ الحالة: " + row["health"] + "؛ التفاصيل: " + row["details_json"]
                if not terms or any(term.casefold() in text.casefold() for term in terms):
                    found.append({"kind":"survival_memory","text":text})
                    if len(found) >= limit: return found
            for row in conn.execute("SELECT name,description,success_count,failure_count FROM skills WHERE status='active' ORDER BY success_count DESC LIMIT 30"):
                text = "مهارة معتمدة: " + row["name"] + "؛ " + row["description"] + "؛ نجاحات: " + str(row["success_count"]) + "؛ إخفاقات: " + str(row["failure_count"])
                if not terms or any(term.casefold() in text.casefold() for term in terms):
                    found.append({"kind":"approved_skill","text":text})
                    if len(found) >= limit: return found
            for row in conn.execute("SELECT title,url,source_type FROM sources ORDER BY accessed_at DESC LIMIT 40"):
                text = "مصدر سابق: " + row["title"] + "؛ " + row["source_type"] + "؛ " + row["url"]
                if not terms or any(term.casefold() in text.casefold() for term in terms):
                    found.append({"kind":"source_reference","text":text})
                    if len(found) >= limit: return found
        return found[:limit]

    def resolve_error(self, error_id: int, solution: str) -> None:
        with self._connect() as conn:
            cur = conn.execute("UPDATE errors SET solution=?,resolved=1 WHERE id=?", (solution,error_id))
            if not cur.rowcount: raise KeyError(error_id)
        self._audit("memory.error_resolved", {"id":error_id})

    def record_survival(self, component: str, version: str, health: str,
                        backup_path: str = "", details: dict[str, Any] | None = None) -> int:
        with self._connect() as conn:
            cur = conn.execute("""INSERT INTO survival_memory(component,version,backup_path,health,details_json,created_at)
                VALUES(?,?,?,?,?,?)""", (component,version,backup_path,health,
                json.dumps(details or {},ensure_ascii=False),utc_now()))
            return int(cur.lastrowid)

    def add_skill(self, name: str, description: str, procedure: str = "") -> int:
        now = utc_now()
        with self._connect() as conn:
            previous = conn.execute("SELECT * FROM skills WHERE name=?", (name,)).fetchone()
            if previous:
                conn.execute("""INSERT INTO skill_versions(name,description,procedure,status,created_at)
                    VALUES(?,?,?,?,?)""", (previous["name"],previous["description"],previous["procedure"],
                    previous["status"],now))
                conn.execute("""UPDATE skills SET description=?,procedure=?,status='candidate',updated_at=?
                    WHERE name=?""", (description,procedure,now,name))
                skill_id = int(previous["id"])
            else:
                cur = conn.execute("""INSERT INTO skills(name,description,procedure,status,updated_at)
                    VALUES(?,?,?,'candidate',?)""", (name,description,procedure,now))
                skill_id = int(cur.lastrowid)
        self._audit("skill.proposed", {"id":skill_id,"name":name})
        return skill_id

    def rollback_skill(self, name: str) -> None:
        now = utc_now()
        with self._connect() as conn:
            current = conn.execute("SELECT * FROM skills WHERE name=?", (name,)).fetchone()
            if not current: raise KeyError(name)
            previous = conn.execute("""SELECT * FROM skill_versions
                WHERE name=? AND restored_at IS NULL ORDER BY id DESC LIMIT 1""", (name,)).fetchone()
            if not previous: raise KeyError(f"No prior version for skill {name}")
            conn.execute("""INSERT INTO skill_versions(name,description,procedure,status,created_at,restored_at)
                VALUES(?,?,?,?,?,?)""", (current["name"],current["description"],current["procedure"],
                current["status"],now,now))
            conn.execute("""UPDATE skills SET description=?,procedure=?,status=?,updated_at=?
                WHERE name=?""", (previous["description"],previous["procedure"],previous["status"],now,name))
            conn.execute("UPDATE skill_versions SET restored_at=? WHERE id=?", (now,previous["id"]))
        self._audit("skill.rollback", {"name":name,"version_id":int(previous["id"])})

    def skill_history(self, name: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM skill_versions WHERE name=? ORDER BY id DESC", (name,)).fetchall()
        return [dict(row) for row in rows]

    def record_skill_outcome(self, name: str, success: bool) -> None:
        column = "success_count" if success else "failure_count"
        with self._connect() as conn:
            cur = conn.execute(f"UPDATE skills SET {column}={column}+1,updated_at=? WHERE name=?",
                               (utc_now(),name))
            if not cur.rowcount: raise KeyError(name)
        self._audit("skill.outcome", {"name":name,"success":success})

    def deactivate_skill(self, name: str) -> None:
        with self._connect() as conn:
            cur = conn.execute("UPDATE skills SET status='rejected',updated_at=? WHERE name=? AND status='active'",
                               (utc_now(),name))
            if not cur.rowcount: raise KeyError(name)
        self._audit("skill.deactivated", {"name":name})

    def review_skill(self, skill_id: int, approve: bool) -> None:
        with self._connect() as conn:
            cur = conn.execute("UPDATE skills SET status=?,updated_at=? WHERE id=? AND status='candidate'",
                               ("active" if approve else "rejected", utc_now(), skill_id))
            if not cur.rowcount: raise KeyError(f"No candidate skill with id {skill_id}")
        self._audit("skill.review", {"id":skill_id,"approved":approve})

    def search_skills(self, query: str = "", active_only: bool = True, limit: int = 30) -> list[dict[str, Any]]:
        sql = "SELECT * FROM skills"
        clauses, params = [], []
        if active_only: clauses.append("status='active'")
        if query.strip():
            clauses.append("(name LIKE ? OR description LIKE ? OR procedure LIKE ?)")
            params.extend([f"%{query}%"] * 3)
        if clauses: sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY success_count DESC,updated_at DESC LIMIT ?"
        params.append(limit)
        with self._connect() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def stats(self) -> dict[str, int]:
        tables = ("knowledge", "short_memory", "experiences", "errors", "sources", "owner_notes",
                  "semantic_memory", "survival_memory", "skills", "skill_versions", "audit_log")
        with self._connect() as conn:
            return {table: int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
                    for table in tables}
