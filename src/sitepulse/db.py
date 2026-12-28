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

    def dashboard_data(self, points: int = 50) -> list[dict]:
        """Per-site aggregates for the dashboard: uptime, response times,
        latest status and the recent response-time series (oldest first)."""
        sites = self.conn.execute("SELECT id, url FROM sites ORDER BY url").fetchall()
        result: list[dict] = []
        for site in sites:
            agg = self.conn.execute(
                """SELECT COUNT(*) AS total,
                          COALESCE(SUM(ok), 0) AS ok_count,
                          AVG(response_ms) AS avg_ms
                   FROM checks WHERE site_id = ?""",
                (site["id"],),
            ).fetchone()
            if not agg["total"]:
                continue
            last = self.conn.execute(
                """SELECT checked_at, ok, status_code, response_ms,
                          security_score, ssl_days_left
                   FROM checks WHERE site_id = ? ORDER BY id DESC LIMIT 1""",
                (site["id"],),
            ).fetchone()
            series_rows = self.conn.execute(
                """SELECT response_ms, ok FROM checks
                   WHERE site_id = ? AND response_ms IS NOT NULL
                   ORDER BY id DESC LIMIT ?""",
                (site["id"], points),
            ).fetchall()
            result.append(
                {
                    "url": site["url"],
                    "total_checks": int(agg["total"]),
                    "ok_checks": int(agg["ok_count"]),
                    "uptime_percent": round(agg["ok_count"] / agg["total"] * 100, 2),
                    "avg_response_ms": (
                        round(agg["avg_ms"], 1) if agg["avg_ms"] is not None else None
                    ),
                    "last_checked_at": last["checked_at"],
                    "last_ok": bool(last["ok"]),
                    "last_status_code": last["status_code"],
                    "last_response_ms": last["response_ms"],
                    "last_security_score": last["security_score"],
                    "last_ssl_days_left": last["ssl_days_left"],
                    "series": [
                        {"response_ms": row["response_ms"], "ok": bool(row["ok"])}
                        for row in reversed(series_rows)
                    ],
                }
            )
        return result

    def checks_between(self, start: datetime, end: datetime) -> list[dict]:
        """All checks with ``start <= checked_at < end``, oldest first.

        Timestamps are stored as UTC ISO strings, so the bounds are
        compared as ISO strings too (both sides UTC, same format).
        """
        rows = self.conn.execute(
            """SELECT s.url, c.checked_at, c.ok, c.status_code, c.head_status,
                      c.response_ms, c.security_score, c.ssl_days_left
               FROM checks c JOIN sites s ON s.id = c.site_id
               WHERE c.checked_at >= ? AND c.checked_at < ?
               ORDER BY c.id""",
            (start.astimezone(timezone.utc).isoformat(),
             end.astimezone(timezone.utc).isoformat()),
        ).fetchall()
        return [dict(row) for row in rows]

    def recent_checks(
        self,
        since: datetime | None = None,
        url: str | None = None,
        limit: int | None = None,
    ) -> list[dict]:
        """Stored checks oldest first, optionally filtered.

        ``since`` keeps checks at or after that moment, ``url`` keeps
        one site, and ``limit`` keeps only the newest that many rows
        (still returned oldest first, ready for stats/export).
        """
        clauses: list[str] = []
        params: list = []
        if since is not None:
            clauses.append("c.checked_at >= ?")
            params.append(since.astimezone(timezone.utc).isoformat())
        if url is not None:
            clauses.append("s.url = ?")
            params.append(url)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = f"""SELECT c.id, s.url, c.checked_at, c.ok, c.status_code,
                           c.head_status, c.response_ms, c.security_score,
                           c.ssl_days_left
                    FROM checks c JOIN sites s ON s.id = c.site_id
                    {where} ORDER BY c.id"""
        if limit is not None:
            query += " DESC LIMIT ?"
            params.append(limit)
        rows = [dict(row) for row in self.conn.execute(query, params)]
        if limit is not None:
            rows.reverse()
        for row in rows:
            row.pop("id")
        return rows

    def history(self, url: str, limit: int = 10) -> list[sqlite3.Row]:
        return self.conn.execute(
            """SELECT c.checked_at, c.ok, c.status_code, c.head_status,
                      c.response_ms, c.security_score, c.ssl_days_left
               FROM checks c JOIN sites s ON s.id = c.site_id
               WHERE s.url = ? ORDER BY c.id DESC LIMIT ?""",
            (url, limit),
        ).fetchall()
