"""SQLite memory. Only reviewed knowledge can be promoted to trusted memory."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class MemoryStore:
    def __init__(self, path: str | Path = "data/shamlan_memory.sqlite3") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS knowledge (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    sources_json TEXT NOT NULL DEFAULT '[]',
                    confidence REAL NOT NULL CHECK(confidence >= 0 AND confidence <= 1),
                    usefulness TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('candidate', 'verified', 'rejected')),
                    created_at TEXT NOT NULL,
                    reviewed_at TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS owner_notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    note TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

    def add_candidate(
        self, title: str, content: str, sources: list[str],
        confidence: float, usefulness: str
    ) -> int:
        if not 0 <= confidence <= 1:
            raise ValueError("confidence must be between 0 and 1")
        with self._connect() as conn:
            cur = conn.execute(
                """INSERT INTO knowledge
                   (title, content, sources_json, confidence, usefulness, status, created_at)
                   VALUES (?, ?, ?, ?, ?, 'candidate', ?)""",
                (title, content, json.dumps(sources), confidence, usefulness, utc_now()),
            )
            return int(cur.lastrowid)

    def review(self, item_id: int, approve: bool) -> None:
        with self._connect() as conn:
            cur = conn.execute(
                """UPDATE knowledge SET status = ?, reviewed_at = ?
                   WHERE id = ? AND status = 'candidate'""",
                ("verified" if approve else "rejected", utc_now(), item_id),
            )
            if cur.rowcount == 0:
                raise KeyError(f"No pending candidate with id {item_id}")

    def search(self, query: str = "", verified_only: bool = True) -> list[dict[str, Any]]:
        sql = "SELECT * FROM knowledge"
        params: list[Any] = []
        clauses = []
        if verified_only:
            clauses.append("status = 'verified'")
        if query.strip():
            clauses.append("(title LIKE ? OR content LIKE ?)")
            params.extend([f"%{query}%", f"%{query}%"])
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY id DESC"
        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [
            {**dict(row), "sources": json.loads(row["sources_json"])}
            for row in rows
        ]

    def pending(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM knowledge WHERE status = 'candidate' ORDER BY id DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def add_owner_note(self, note: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO owner_notes(note, created_at) VALUES (?, ?)",
                (note, utc_now()),
            )
