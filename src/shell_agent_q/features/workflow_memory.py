from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


_SCHEMA = """
CREATE TABLE IF NOT EXISTS patterns (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    command     TEXT NOT NULL,
    description TEXT DEFAULT '',
    frequency   INTEGER DEFAULT 1,
    last_used   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    tags        TEXT DEFAULT '',
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sessions (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    feature          TEXT NOT NULL,
    prompt           TEXT NOT NULL,
    response_summary TEXT DEFAULT '',
    cwd              TEXT DEFAULT '',
    timestamp        TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


class WorkflowMemory:
    def __init__(self, db_path: Path | str):
        self._db_path = str(db_path)
        self._conn: sqlite3.Connection | None = None

    def __enter__(self) -> "WorkflowMemory":
        self._conn = sqlite3.connect(self._db_path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()
        return self

    def __exit__(self, *args) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None

    def record_command(
        self,
        command: str,
        description: str = "",
        tags: list[str] | None = None,
    ) -> None:
        assert self._conn, "Use as context manager"
        existing = self._conn.execute(
            "SELECT id FROM patterns WHERE command = ?", (command,)
        ).fetchone()
        if existing:
            self._conn.execute(
                "UPDATE patterns SET frequency = frequency + 1, last_used = CURRENT_TIMESTAMP "
                "WHERE id = ?",
                (existing["id"],),
            )
        else:
            self._conn.execute(
                "INSERT INTO patterns (command, description, tags) VALUES (?, ?, ?)",
                (command, description, ",".join(tags or [])),
            )
        self._conn.commit()

    def record_session(
        self, feature: str, prompt: str, response_summary: str = "", cwd: str = ""
    ) -> None:
        assert self._conn, "Use as context manager"
        self._conn.execute(
            "INSERT INTO sessions (feature, prompt, response_summary, cwd) VALUES (?, ?, ?, ?)",
            (feature, prompt, response_summary, cwd),
        )
        self._conn.commit()

    def get_relevant_patterns(self, query: str, limit: int = 5) -> list[sqlite3.Row]:
        assert self._conn, "Use as context manager"
        words = [w for w in query.lower().split() if len(w) > 2]
        if not words:
            return self._conn.execute(
                "SELECT * FROM patterns ORDER BY frequency DESC LIMIT ?", (limit,)
            ).fetchall()

        conditions = " OR ".join(
            "(LOWER(command) LIKE ? OR LOWER(description) LIKE ?)" for _ in words
        )
        params: list[Any] = [f"%{w}%" for w in words for _ in range(2)]
        return self._conn.execute(
            f"SELECT * FROM patterns WHERE {conditions} ORDER BY frequency DESC LIMIT ?",
            params + [limit],
        ).fetchall()

    def format_for_context(self, patterns: list[sqlite3.Row]) -> str:
        if not patterns:
            return ""
        lines = ["<past_patterns>"]
        for p in patterns:
            desc = f" — {p['description']}" if p["description"] else ""
            lines.append(f"  {p['command']}  # used {p['frequency']}x{desc}")
        lines.append("</past_patterns>")
        return "\n".join(lines)
