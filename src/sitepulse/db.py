"""SQLite storage: sites + check history."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .checks.http_check import HttpResult
from .checks.ssl_check import SslResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS sites (
    id INTEGER PRIMARY KEY,
    url TEXT UNIQUE NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS checks (
    id INTEGER PRIMARY KEY,
    site_id INTEGER NOT NULL REFERENCES sites(id),
    checked_at TEXT NOT NULL,
    ok INTEGER NOT NULL,
    status_code INTEGER,
    head_status INTEGER,
    response_ms REAL,
    security_score INTEGER,
    ssl_days_left INTEGER,
    details_json TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: str | Path = "sitepulse.db"):
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def _site_id(self, url: str) -> int:
        now = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            "INSERT OR IGNORE INTO sites(url, created_at) VALUES (?, ?)", (url, now)
        )
        row = self.conn.execute("SELECT id FROM sites WHERE url = ?", (url,)).fetchone()
        return int(row["id"])

    def save_check(self, http: HttpResult, ssl_result: SslResult | None) -> None:
        site_id = self._site_id(http.url)
        details = {
            "http": asdict(http),
            "ssl": asdict(ssl_result) if ssl_result else None,
        }
        overall_ok = http.ok and (ssl_result.ok if ssl_result and ssl_result.error != "not-https" else True)
        self.conn.execute(
            """INSERT INTO checks(site_id, checked_at, ok, status_code, head_status,
                   response_ms, security_score, ssl_days_left, details_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                site_id,
                datetime.now(timezone.utc).isoformat(),
                int(overall_ok),
                http.status_code,
                http.head_status,
                http.response_ms,
                http.security_score,
                ssl_result.days_left if ssl_result else None,
                json.dumps(details, ensure_ascii=False),
            ),
        )
        self.conn.commit()

    def history(self, url: str, limit: int = 10) -> list[sqlite3.Row]:
        return self.conn.execute(
            """SELECT c.checked_at, c.ok, c.status_code, c.head_status,
                      c.response_ms, c.security_score, c.ssl_days_left
               FROM checks c JOIN sites s ON s.id = c.site_id
               WHERE s.url = ? ORDER BY c.id DESC LIMIT ?""",
            (url, limit),
        ).fetchall()
