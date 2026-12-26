"""Daily report: one day of stored checks, summarized per site.

Check timestamps are stored in UTC.  A "day" here is a calendar day in a
chosen timezone (Asia/Tehran by default, matching the Persian interface),
converted to UTC bounds for the database query, so a report for
``2026-12-26`` in Tehran covers exactly the checks a Tehran user would
call "today" even though they are stored in UTC.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .i18n import t

DEFAULT_TZ = "Asia/Tehran"


def _timezone(tz_name: str):
    if tz_name in {"UTC", "Etc/UTC", "GMT", "Etc/GMT"}:
        return timezone.utc
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        # Windows Python installs may not include the IANA database.
        # Iran has used a fixed UTC+03:30 offset since DST was abolished.
        if tz_name == DEFAULT_TZ:
            return timezone(timedelta(hours=3, minutes=30), tz_name)
        raise ValueError(f"unknown timezone: {tz_name!r}") from exc


def day_bounds(day: date, tz_name: str = DEFAULT_TZ) -> tuple[datetime, datetime]:
    """UTC ``[start, end)`` bounds of calendar ``day`` in ``tz_name``."""
    tz = _timezone(tz_name)
    start = datetime.combine(day, time.min, tzinfo=tz)
    end = start + timedelta(days=1)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def parse_day(value: str | None, tz_name: str = DEFAULT_TZ) -> date:
    """Parse ``YYYY-MM-DD``; ``None`` means today in ``tz_name``."""
    if value is None:
        return datetime.now(_timezone(tz_name)).date()
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"invalid date {value!r} (use YYYY-MM-DD)") from exc


def build_daily_report(rows: list[dict], day: date, tz_name: str = DEFAULT_TZ) -> dict:
    """Aggregate stored check rows (oldest first) into a daily report.

    Each row needs: url, checked_at, ok, status_code, response_ms,
    security_score, ssl_days_left.  An *incident* is a check that is down
    right after an up check (or down as the day's first check), so three
    down checks in a row count as one incident, not three.
    """
    by_site: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_site[row["url"]].append(row)

    sites = []
    for url in sorted(by_site):
        checks = by_site[url]
        total = len(checks)
        ok_count = sum(1 for c in checks if c["ok"])
        times = [c["response_ms"] for c in checks if c["response_ms"] is not None]
        ssl_days = [c["ssl_days_left"] for c in checks if c["ssl_days_left"] is not None]
        scores = [c["security_score"] for c in checks if c["security_score"] is not None]
        incidents = sum(
            1
            for i, c in enumerate(checks)
            if not c["ok"] and (i == 0 or checks[i - 1]["ok"])
        )
        last = checks[-1]
        sites.append(
            {
                "url": url,
                "total_checks": total,
                "ok_checks": ok_count,
                "down_checks": total - ok_count,
                "incidents": incidents,
                "uptime_percent": round(ok_count / total * 100, 2),
                "avg_response_ms": round(sum(times) / len(times), 1) if times else None,
                "min_response_ms": min(times) if times else None,
                "max_response_ms": max(times) if times else None,
                "avg_security_score": (
                    round(sum(scores) / len(scores), 1) if scores else None
                ),
                "min_ssl_days_left": min(ssl_days) if ssl_days else None,
                "first_checked_at": checks[0]["checked_at"],
                "last_checked_at": last["checked_at"],
                "last_ok": bool(last["ok"]),
                "last_status_code": last["status_code"],
            }
        )

    total_checks = sum(s["total_checks"] for s in sites)
    ok_checks = sum(s["ok_checks"] for s in sites)
    return {
        "date": day.isoformat(),
        "timezone": tz_name,
        "total_sites": len(sites),
        "total_checks": total_checks,
        "ok_checks": ok_checks,
        "down_checks": total_checks - ok_checks,
        "incidents": sum(s["incidents"] for s in sites),
        "uptime_percent": (
            round(ok_checks / total_checks * 100, 2) if total_checks else None
        ),
        "sites": sites,
    }


def _fmt(value, suffix: str = "") -> str:
    return "—" if value is None else f"{value}{suffix}"


def format_daily_report(report: dict, lang: str = "fa") -> str:
    """Plain-text daily report in Persian or English."""
    lines = [
        f"🗓 {t(lang, 'daily_title')} — {report['date']} ({report['timezone']})"
    ]
    if not report["total_checks"]:
        lines.append(t(lang, "daily_empty"))
        return "\n".join(lines)
    lines.append(
        f"{t(lang, 'daily_sites')}: {report['total_sites']}"
        f"  ·  {t(lang, 'dashboard_checks')}: {report['total_checks']}"
        f"  ·  {t(lang, 'dashboard_uptime')}: {report['uptime_percent']}%"
        f"  ·  {t(lang, 'daily_incidents')}: {report['incidents']}"
    )
    for site in report["sites"]:
        mark = "✅" if site["last_ok"] else "❌"
        lines.append(
            f"{mark} {site['url']}"
            f"  {t(lang, 'dashboard_uptime')} {site['uptime_percent']}%"
            f" ({site['ok_checks']}/{site['total_checks']})"
            f"  {t(lang, 'daily_incidents')} {site['incidents']}"
            f"  {t(lang, 'dashboard_avg_response')} "
            f"{_fmt(site['avg_response_ms'], ' ' + t(lang, 'ms'))}"
            f"  {t(lang, 'security_short')} {_fmt(site['avg_security_score'])}/100"
            f"  SSL {_fmt(site['min_ssl_days_left'], t(lang, 'days_short'))}"
        )
    return "\n".join(lines)


def format_daily_markdown(report: dict, lang: str = "fa") -> str:
    """Markdown daily report, ready to save, commit or send."""
    lines = [
        f"# {t(lang, 'daily_title')} — {report['date']} ({report['timezone']})",
        "",
    ]
    if not report["total_checks"]:
        lines.append(t(lang, "daily_empty"))
        lines.append("")
        lines.append(f"— Sh.M SitePulse")
        return "\n".join(lines) + "\n"
    lines += [
        f"- {t(lang, 'daily_sites')}: {report['total_sites']}",
        f"- {t(lang, 'dashboard_checks')}: {report['total_checks']}",
        f"- {t(lang, 'dashboard_uptime')}: {report['uptime_percent']}%",
        f"- {t(lang, 'daily_incidents')}: {report['incidents']}",
        "",
        "| Site | "
        + " | ".join(
            [
                t(lang, "dashboard_uptime"),
                t(lang, "dashboard_checks"),
                t(lang, "daily_incidents"),
                t(lang, "dashboard_avg_response"),
                t(lang, "daily_slowest"),
                t(lang, "security_short"),
                "SSL",
            ]
        )
        + " |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for site in report["sites"]:
        mark = "✅" if site["last_ok"] else "❌"
        lines.append(
            f"| {mark} {site['url']} | {site['uptime_percent']}% "
            f"| {site['ok_checks']}/{site['total_checks']} "
            f"| {site['incidents']} "
            f"| {_fmt(site['avg_response_ms'], ' ' + t(lang, 'ms'))} "
            f"| {_fmt(site['max_response_ms'], ' ' + t(lang, 'ms'))} "
            f"| {_fmt(site['avg_security_score'])}/100 "
            f"| {_fmt(site['min_ssl_days_left'], t(lang, 'days_short'))} |"
        )
    lines += ["", "— Sh.M SitePulse"]
    return "\n".join(lines) + "\n"
