"""Uptime/response-time statistics and history export (CSV/JSON).

Both features work purely from the stored check history, so they need
no network access: ``stats`` summarises a recent window per site and
``export`` dumps the raw rows for spreadsheets or other tools.
"""

from __future__ import annotations

import csv
import io
import json
import math
from collections import OrderedDict

from .i18n import t

EXPORT_FIELDS = [
    "url",
    "checked_at",
    "ok",
    "status_code",
    "head_status",
    "response_ms",
    "security_score",
    "ssl_days_left",
]


def percentile(values: list[float], percent: float) -> float | None:
    """Nearest-rank percentile; ``None`` for an empty sample."""
    if not values:
        return None
    if not 0 < percent <= 100:
        raise ValueError("percent must be in (0, 100]")
    ordered = sorted(values)
    rank = math.ceil(percent / 100 * len(ordered))
    return ordered[max(rank, 1) - 1]


def build_stats(rows: list[dict], days: int) -> dict:
    """Per-site statistics over ``rows`` (oldest first, as stored).

    A run of consecutive failed checks counts as one incident, the
    same convention as the daily report.
    """
    grouped: OrderedDict[str, list[dict]] = OrderedDict()
    for row in rows:
        grouped.setdefault(row["url"], []).append(row)

    sites = []
    for url, checks in grouped.items():
        total = len(checks)
        ok_count = sum(1 for c in checks if c["ok"])
        incidents = 0
        in_incident = False
        for check in checks:
            if not check["ok"] and not in_incident:
                incidents += 1
                in_incident = True
            elif check["ok"]:
                in_incident = False
        times = [c["response_ms"] for c in checks if c["response_ms"] is not None]
        security = [c["security_score"] for c in checks
                    if c["security_score"] is not None]
        ssl_days = [c["ssl_days_left"] for c in checks
                    if c["ssl_days_left"] is not None]
        last = checks[-1]
        sites.append(
            {
                "url": url,
                "checks": total,
                "ok_checks": ok_count,
                "uptime_percent": round(ok_count / total * 100, 2),
                "incidents": incidents,
                "avg_response_ms": round(sum(times) / len(times), 1) if times else None,
                "p50_response_ms": _round(percentile(times, 50)),
                "p95_response_ms": _round(percentile(times, 95)),
                "max_response_ms": _round(max(times)) if times else None,
                "avg_security_score": (
                    round(sum(security) / len(security), 1) if security else None
                ),
                "min_ssl_days_left": min(ssl_days) if ssl_days else None,
                "last_checked_at": last["checked_at"],
                "last_ok": bool(last["ok"]),
                "last_status_code": last["status_code"],
            }
        )
    # Worst uptime first: the site that needs attention leads the list.
    sites.sort(key=lambda s: (s["uptime_percent"], s["url"]))
    return {"days": days, "sites": sites}


def _round(value: float | None) -> float | None:
    return round(value, 1) if value is not None else None


def format_stats(report: dict, lang: str = "fa") -> str:
    lines = [f"📈 {t(lang, 'stats_title')} — {report['days']} {t(lang, 'stats_days')}"]
    if not report["sites"]:
        lines.append(t(lang, "stats_empty"))
        return "\n".join(lines)
    for site in report["sites"]:
        mark = "✅" if site["last_ok"] else "❌"
        lines.append("")
        lines.append(f"{mark} {site['url']}")
        lines.append(
            f"   {t(lang, 'dashboard_uptime')}: {site['uptime_percent']}%"
            f" ({site['ok_checks']}/{site['checks']} {t(lang, 'dashboard_checks')})"
            f" · {t(lang, 'daily_incidents')}: {site['incidents']}"
        )
        if site["avg_response_ms"] is not None:
            lines.append(
                f"   {t(lang, 'response_ms')}: avg {site['avg_response_ms']}"
                f" · p50 {site['p50_response_ms']} · p95 {site['p95_response_ms']}"
                f" · max {site['max_response_ms']} {t(lang, 'ms')}"
            )
        if site["avg_security_score"] is not None:
            ssl = site["min_ssl_days_left"]
            ssl_text = f" · SSL ≥ {ssl}{t(lang, 'days_short')}" if ssl is not None else ""
            lines.append(
                f"   {t(lang, 'security_short')}: {site['avg_security_score']}/100"
                f"{ssl_text}"
            )
    return "\n".join(lines)


def rows_to_csv(rows: list[dict]) -> str:
    """History rows as CSV with a stable header (spreadsheet-ready)."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EXPORT_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {field: ("" if row.get(field) is None else row.get(field))
             for field in EXPORT_FIELDS}
        )
    return buffer.getvalue()


def rows_to_json(rows: list[dict]) -> str:
    """History rows as a JSON array with the same fields as the CSV."""
    clean = [
        {field: (bool(row[field]) if field == "ok" else row.get(field))
         for field in EXPORT_FIELDS}
        for row in rows
    ]
    return json.dumps(clean, ensure_ascii=False, indent=2) + "\n"
