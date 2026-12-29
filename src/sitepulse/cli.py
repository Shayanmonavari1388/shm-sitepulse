"""Command line interface: check / check-all / watch / seo / dashboard /
daily-report / stats / export / dns / links / redirects / keyword /
history / alert-test."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime, timedelta, timezone

from .alerts import (
    AlertError,
    collect_alerts,
    dispatch_alerts,
    email_config_from_env,
    send_email,
    send_telegram,
    telegram_config_from_env,
)
from .checks.content_check import check_keywords
from .checks.dns_check import check_dns
from .checks.http_check import check_http
from .checks.link_check import check_links
from .checks.redirect_check import check_redirects
from .checks.seo_check import check_seo
from .checks.ssl_check import check_ssl
from .daily import (
    DEFAULT_TZ,
    build_daily_report,
    day_bounds,
    format_daily_markdown,
    format_daily_report,
    parse_day,
)
from .dashboard import write_dashboard
from .config import SiteConfig, load_config, normalize_url
from .db import Database
from .i18n import t
from .report import (
    format_dns_report,
    format_keyword_report,
    format_links_report,
    format_redirects_report,
    format_report,
    format_seo_report,
    format_summary,
    summarize,
)
from .scheduler import run_watch
from .stats import build_stats, format_stats, rows_to_csv, rows_to_json


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sitepulse",
        description="Sh.M SitePulse — website health & SEO monitoring / مانیتورینگ سلامت سایت",
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--db", default="sitepulse.db", help="SQLite database path")
    common.add_argument("--lang", choices=["fa", "en"], default="fa")
    parser.add_argument("--db", default="sitepulse.db", help="SQLite database path")
    parser.add_argument("--lang", choices=["fa", "en"], default="fa")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", parents=[common], help="Check a site now / چک فوری سایت")
    check.add_argument("url")
    check.add_argument("--json", action="store_true", help="JSON output")
    check.add_argument("--no-save", action="store_true", help="Do not save to database")
    check.add_argument("--seo", action="store_true",
                       help="Also run the SEO check / چک سئو هم انجام شود")
    _add_alert_args(check)

    check_all = sub.add_parser(
        "check-all",
        parents=[common],
        help="Check every site in a config file / چک همه سایت‌های فایل کانفیگ",
    )
    check_all.add_argument(
        "--config",
        default="sites.json",
        help="Config file (.json/.toml/.txt), default: sites.json",
    )
    check_all.add_argument("--json", action="store_true", help="JSON output")
    check_all.add_argument("--no-save", action="store_true", help="Do not save to database")
    _add_alert_args(check_all)

    alert_test = sub.add_parser(
        "alert-test", parents=[common],
        help="Send a test alert / ارسال هشدار تستی",
    )
    alert_test.add_argument("--alert-telegram", action="store_true",
                            help="Send the test via Telegram")
    alert_test.add_argument("--alert-email", action="store_true",
                            help="Send the test via email (SMTP)")

    seo = sub.add_parser("seo", parents=[common],
                         help="SEO check: title, meta, canonical, hreflang, schema / چک سئو")
    seo.add_argument("url")
    seo.add_argument("--json", action="store_true", help="JSON output")

    dashboard = sub.add_parser(
        "dashboard", parents=[common],
        help="Build the RTL web dashboard from check history / ساخت داشبورد وب",
    )
    dashboard.add_argument("--output", default="dashboard.html",
                           help="Output HTML file (default: dashboard.html)")
    dashboard.add_argument("--points", type=int, default=50,
                           help="Response-time points per chart (default: 50)")

    watch = sub.add_parser(
        "watch", parents=[common],
        help="Check every site repeatedly on an interval / چک دوره‌ای خودکار",
    )
    watch.add_argument("--config", default="sites.json",
                       help="Config file (.json/.toml/.txt), default: sites.json")
    watch.add_argument("--interval", type=float, default=300.0,
                       help="Seconds between rounds, start to start (default: 300)")
    watch.add_argument("--iterations", type=int, default=None,
                       help="Stop after this many rounds (default: run until Ctrl+C)")
    watch.add_argument("--no-save", action="store_true",
                       help="Do not save checks to database")
    _add_alert_args(watch)

    daily = sub.add_parser(
        "daily-report", parents=[common],
        help="Daily report from stored checks / گزارش روزانه از تاریخچه چک‌ها",
    )
    daily.add_argument("--date", default=None,
                       help="Day to report, YYYY-MM-DD (default: today)")
    daily.add_argument("--tz", default=DEFAULT_TZ,
                       help=f"Timezone the day is counted in (default: {DEFAULT_TZ})")
    daily.add_argument("--output", default=None,
                       help="Write a Markdown report to this file instead of stdout")
    daily.add_argument("--json", action="store_true", help="JSON output")

    stats = sub.add_parser(
        "stats", parents=[common],
        help="Uptime and response-time percentiles per site / آمار آپ‌تایم و سرعت",
    )
    stats.add_argument("--days", type=int, default=7,
                       help="Window in days (default: 7)")
    stats.add_argument("--url", default=None, help="Only this site")
    stats.add_argument("--json", action="store_true", help="JSON output")

    export = sub.add_parser(
        "export", parents=[common],
        help="Export check history as CSV or JSON / خروجی تاریخچه چک‌ها",
    )
    export.add_argument("--format", choices=["csv", "json"], default="csv",
                        help="Export format (default: csv)")
    export.add_argument("--output", default=None,
                        help="Write to this file instead of stdout")
    export.add_argument("--url", default=None, help="Only this site")
    export.add_argument("--days", type=int, default=None,
                        help="Only checks from the last N days")
    export.add_argument("--limit", type=int, default=None,
                        help="Only the newest N checks")

    dns = sub.add_parser(
        "dns", parents=[common],
        help="DNS resolution check / چک حل DNS دامنه",
    )
    dns.add_argument("host", help="Hostname or URL")
    dns.add_argument("--expect-ip", default=None,
                     help="Fail unless this address is among the answers")
    dns.add_argument("--json", action="store_true", help="JSON output")

    links = sub.add_parser(
        "links", parents=[common],
        help="Broken-link check for a page / چک لینک‌های خراب صفحه",
    )
    links.add_argument("url")
    links.add_argument("--limit", type=int, default=100,
                       help="Check at most this many links (default: 100)")
    links.add_argument("--internal-only", action="store_true",
                       help="Only check links to the same host")
    links.add_argument("--json", action="store_true", help="JSON output")

    redirects = sub.add_parser(
        "redirects", parents=[common],
        help="Redirect chain check: hops, loops, https downgrade / چک زنجیره ریدایرکت",
    )
    redirects.add_argument("url")
    redirects.add_argument("--max-hops", type=int, default=10,
                           help="Fail when more redirects than this (default: 10)")
    redirects.add_argument("--json", action="store_true", help="JSON output")

    keyword = sub.add_parser(
        "keyword", parents=[common],
        help="Content check: expected/forbidden text on the page / چک محتوای صفحه",
    )
    keyword.add_argument("url")
    keyword.add_argument("--contains", action="append", default=[],
                         help="Text that must be on the page (repeatable)")
    keyword.add_argument("--not-contains", action="append", default=[],
                         help="Text that must NOT be on the page (repeatable)")
    keyword.add_argument("--ignore-case", action="store_true",
                         help="Match keywords case-insensitively")
    keyword.add_argument("--json", action="store_true", help="JSON output")

    history = sub.add_parser("history", parents=[common], help="Show check history / تاریخچه چک‌ها")
    history.add_argument("url")
    history.add_argument("--limit", type=int, default=10)
    return parser


def _add_alert_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--alert-telegram", action="store_true",
        help="Telegram alert when a site is down or SSL is expiring "
             "(SITEPULSE_TELEGRAM_BOT_TOKEN / SITEPULSE_TELEGRAM_CHAT_ID)",
    )
    parser.add_argument(
        "--alert-email", action="store_true",
        help="Email alert when a site is down or SSL is expiring "
             "(SITEPULSE_SMTP_* environment variables)",
    )
    parser.add_argument(
        "--ssl-warn-days", type=int, default=14,
        help="Alert when SSL expires within this many days (default: 14)",
    )


def _validate_alert_config(args) -> str | None:
    """Fail fast (before checking) when an alert channel is misconfigured."""
    try:
        if getattr(args, "alert_telegram", False):
            telegram_config_from_env()
        if getattr(args, "alert_email", False):
            email_config_from_env()
    except AlertError as exc:
        return str(exc)
    return None


def _run_alerts(results, args) -> tuple[list, list[dict]]:
    """Collect alerts for check results and deliver them if requested."""
    alerts = collect_alerts(results, ssl_warn_days=args.ssl_warn_days)
    delivery = dispatch_alerts(
        alerts, lang=args.lang,
        telegram=args.alert_telegram, email=args.alert_email,
    )
    return alerts, delivery


def _print_alert_result(alerts, delivery, args) -> None:
    if getattr(args, "json", False) or not (args.alert_telegram or args.alert_email):
        return
    if not alerts:
        print(t(args.lang, "alert_none"))
    for item in delivery:
        if item["ok"]:
            print(f"📨 {t(args.lang, 'alert_sent')}: {item['channel']}")
        else:
            print(f"❌ {t(args.lang, 'alert_failed')}: {item['channel']}"
                  f" — {item['error']}", file=sys.stderr)



def _check_one(site: SiteConfig):
    http = check_http(site.url)
    ssl_result = check_ssl(http.final_url or site.url)
    return http, ssl_result


def _check_all_round(sites, db):
    """Check every site once, saving to ``db`` when given."""
    results = []
    for site in sites:
        http, ssl_result = _check_one(site)
        results.append((site.label, http, ssl_result))
        if db is not None:
            db.save_check(http, ssl_result)
    return results


def main(argv: list[str] | None = None) -> int:
    # Windows consoles often default to a legacy code page that cannot
    # encode Persian text or emoji; force UTF-8 when the stream allows it.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass
    args = build_parser().parse_args(argv)

    if args.command == "check":
        config_error = _validate_alert_config(args)
        if config_error:
            print(f"❌ {config_error}", file=sys.stderr)
            return 2
        url = normalize_url(args.url)
        http, ssl_result = _check_one(SiteConfig(url=url))
        seo_result = check_seo(http.final_url or url) if args.seo else None
        alerts, delivery = _run_alerts([(url, http, ssl_result)], args)
        if args.json:
            payload = {"http": asdict(http), "ssl": asdict(ssl_result),
                       "alerts": [asdict(a) for a in alerts],
                       "alert_delivery": delivery}
            if seo_result is not None:
                payload["seo"] = asdict(seo_result)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(format_report(http, ssl_result, lang=args.lang))
            if seo_result is not None:
                print()
                print(format_seo_report(seo_result, lang=args.lang))
            _print_alert_result(alerts, delivery, args)
        if not args.no_save:
            db = Database(args.db)
            db.save_check(http, ssl_result)
            db.close()
            if not args.json:
                print(t(args.lang, "saved"))
        if any(not item["ok"] for item in delivery):
            return 2
        return 0 if http.ok and not http.head_mismatch else 1

    if args.command == "check-all":
        config_error = _validate_alert_config(args)
        if config_error:
            print(f"❌ {config_error}", file=sys.stderr)
            return 2
        try:
            sites = load_config(args.config)
        except (OSError, ValueError) as exc:
            print(f"❌ {exc}", file=sys.stderr)
            return 2
        db = None if args.no_save else Database(args.db)
        try:
            results = _check_all_round(sites, db)
        finally:
            if db is not None:
                db.close()
        stats = summarize(results)
        alerts, delivery = _run_alerts(results, args)
        if args.json:
            print(json.dumps(
                {
                    "summary": stats,
                    "alerts": [asdict(a) for a in alerts],
                    "alert_delivery": delivery,
                    "sites": [
                        {"label": label, "http": asdict(http), "ssl": asdict(ssl_result)}
                        for label, http, ssl_result in results
                    ],
                },
                ensure_ascii=False, indent=2,
            ))
        else:
            for label, http, ssl_result in results:
                print(format_report(http, ssl_result, lang=args.lang))
                print()
            print(format_summary(results, lang=args.lang))
            _print_alert_result(alerts, delivery, args)
            if not args.no_save:
                print(t(args.lang, "saved"))
        if any(not item["ok"] for item in delivery):
            return 2
        return 0 if stats["problems"] == 0 else 1

    if args.command == "alert-test":
        if not (args.alert_telegram or args.alert_email):
            print("❌ choose --alert-telegram and/or --alert-email", file=sys.stderr)
            return 2
        config_error = _validate_alert_config(args)
        if config_error:
            print(f"❌ {config_error}", file=sys.stderr)
            return 2
        message = t(args.lang, "alert_test")
        failed = False
        if args.alert_telegram:
            try:
                send_telegram(message, telegram_config_from_env())
                print(f"📨 {t(args.lang, 'alert_sent')}: telegram")
            except AlertError as exc:
                failed = True
                print(f"❌ {t(args.lang, 'alert_failed')}: telegram — {exc}",
                      file=sys.stderr)
        if args.alert_email:
            try:
                send_email(f"SitePulse — {t(args.lang, 'alert_title')}",
                           message, email_config_from_env())
                print(f"📨 {t(args.lang, 'alert_sent')}: email")
            except AlertError as exc:
                failed = True
                print(f"❌ {t(args.lang, 'alert_failed')}: email — {exc}",
                      file=sys.stderr)
        return 2 if failed else 0

    if args.command == "seo":
        url = normalize_url(args.url)
        seo_result = check_seo(url)
        if args.json:
            print(json.dumps(asdict(seo_result), ensure_ascii=False, indent=2))
        else:
            print(format_seo_report(seo_result, lang=args.lang))
        if seo_result.error and seo_result.status_code is None:
            return 1
        return 0 if seo_result.score >= 70 and not seo_result.noindex else 1

    if args.command == "dashboard":
        try:
            out = write_dashboard(args.db, args.output, lang=args.lang,
                                  points=args.points)
        except OSError as exc:
            print(f"❌ {exc}", file=sys.stderr)
            return 2
        print(f"📊 {t(args.lang, 'dashboard_saved')}: {out}")
        return 0

    if args.command == "watch":
        if args.interval <= 0:
            print("❌ --interval must be positive", file=sys.stderr)
            return 2
        if args.iterations is not None and args.iterations < 1:
            print("❌ --iterations must be at least 1", file=sys.stderr)
            return 2
        config_error = _validate_alert_config(args)
        if config_error:
            print(f"❌ {config_error}", file=sys.stderr)
            return 2
        try:
            sites = load_config(args.config)
        except (OSError, ValueError) as exc:
            print(f"❌ {exc}", file=sys.stderr)
            return 2
        interval_label = (
            str(int(args.interval)) if float(args.interval).is_integer()
            else str(args.interval)
        )
        print("⏱ " + t(args.lang, "watch_start").format(interval=interval_label),
              flush=True)
        db = None if args.no_save else Database(args.db)
        delivery_failed = False

        def one_round(_round_number):
            nonlocal delivery_failed
            results = _check_all_round(sites, db)
            alerts, delivery = _run_alerts(results, args)
            if any(not item["ok"] for item in delivery):
                delivery_failed = True
            summary = summarize(results)
            summary["_results"] = results
            summary["_alerts"] = alerts
            summary["_delivery"] = delivery
            return summary

        def show_round(round_number, summary, started_at):
            print()
            print(f"🔁 {t(args.lang, 'watch_round')} {round_number}"
                  f" — {started_at.strftime('%Y-%m-%d %H:%M:%S')} UTC", flush=True)
            print(format_summary(summary["_results"], lang=args.lang), flush=True)
            _print_alert_result(summary["_alerts"], summary["_delivery"], args)

        try:
            outcome = run_watch(
                one_round,
                interval_seconds=args.interval,
                iterations=args.iterations,
                on_round=show_round,
            )
        finally:
            if db is not None:
                db.close()
        if outcome.stopped_early:
            print(f"⏹ {t(args.lang, 'watch_stopped')}"
                  f" ({outcome.rounds} {t(args.lang, 'watch_rounds_done')})")
            return 0
        if delivery_failed:
            return 2
        last = outcome.round_summaries[-1] if outcome.round_summaries else None
        return 0 if last is None or last["problems"] == 0 else 1

    if args.command == "daily-report":
        try:
            day = parse_day(args.date, args.tz)
            start, end = day_bounds(day, args.tz)
        except ValueError as exc:
            print(f"❌ {exc}", file=sys.stderr)
            return 2
        db = Database(args.db)
        try:
            rows = db.checks_between(start, end)
        finally:
            db.close()
        report = build_daily_report(rows, day, args.tz)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0
        if args.output:
            try:
                with open(args.output, "w", encoding="utf-8") as handle:
                    handle.write(format_daily_markdown(report, lang=args.lang))
            except OSError as exc:
                print(f"❌ {exc}", file=sys.stderr)
                return 2
            print(f"🗓 {t(args.lang, 'daily_saved')}: {args.output}")
            return 0
        print(format_daily_report(report, lang=args.lang))
        return 0

    if args.command == "stats":
        if args.days < 1:
            print("❌ --days must be at least 1", file=sys.stderr)
            return 2
        since = datetime.now(timezone.utc) - timedelta(days=args.days)
        db = Database(args.db)
        try:
            rows = db.recent_checks(
                since=since,
                url=normalize_url(args.url) if args.url else None,
            )
        finally:
            db.close()
        report = build_stats(rows, days=args.days)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(format_stats(report, lang=args.lang))
        return 0

    if args.command == "export":
        if args.days is not None and args.days < 1:
            print("❌ --days must be at least 1", file=sys.stderr)
            return 2
        if args.limit is not None and args.limit < 1:
            print("❌ --limit must be at least 1", file=sys.stderr)
            return 2
        since = (
            datetime.now(timezone.utc) - timedelta(days=args.days)
            if args.days is not None else None
        )
        db = Database(args.db)
        try:
            rows = db.recent_checks(
                since=since,
                url=normalize_url(args.url) if args.url else None,
                limit=args.limit,
            )
        finally:
            db.close()
        text = rows_to_csv(rows) if args.format == "csv" else rows_to_json(rows)
        if args.output:
            try:
                with open(args.output, "w", encoding="utf-8", newline="") as handle:
                    handle.write(text)
            except OSError as exc:
                print(f"❌ {exc}", file=sys.stderr)
                return 2
            print(f"💾 {t(args.lang, 'export_saved')}: {args.output} ({len(rows)})")
        else:
            sys.stdout.write(text)
        return 0

    if args.command == "dns":
        try:
            dns_result = check_dns(args.host, expected_ip=args.expect_ip)
        except ValueError as exc:
            print(f"❌ {exc}", file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(asdict(dns_result), ensure_ascii=False, indent=2))
        else:
            print(format_dns_report(dns_result, lang=args.lang))
        return 0 if dns_result.ok else 1

    if args.command == "links":
        if args.limit < 1:
            print("❌ --limit must be at least 1", file=sys.stderr)
            return 2
        url = normalize_url(args.url)
        links_result = check_links(
            url, limit=args.limit, internal_only=args.internal_only
        )
        if args.json:
            payload = asdict(links_result)
            payload["broken"] = [asdict(link) for link in links_result.broken]
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(format_links_report(links_result, lang=args.lang))
        return 0 if links_result.ok else 1

    if args.command == "redirects":
        if args.max_hops < 0:
            print("❌ --max-hops must be at least 0", file=sys.stderr)
            return 2
        url = normalize_url(args.url)
        redirects_result = check_redirects(url, max_hops=args.max_hops)
        if args.json:
            payload = asdict(redirects_result)
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(format_redirects_report(redirects_result, lang=args.lang))
        return 0 if redirects_result.ok else 1

    if args.command == "keyword":
        url = normalize_url(args.url)
        try:
            keyword_result = check_keywords(
                url,
                contains=args.contains,
                not_contains=args.not_contains,
                ignore_case=args.ignore_case,
            )
        except ValueError as exc:
            print(f"❌ {exc}", file=sys.stderr)
            return 2
        if args.json:
            payload = asdict(keyword_result)
            payload["missing"] = keyword_result.missing
            payload["present_forbidden"] = keyword_result.present_forbidden
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            print(format_keyword_report(keyword_result, lang=args.lang))
        return 0 if keyword_result.ok else 1

    if args.command == "history":
        url = normalize_url(args.url)
        db = Database(args.db)
        rows = db.history(url, limit=args.limit)
        db.close()
        print(f"📜 {t(args.lang, 'history_title')}: {url}")
        if not rows:
            print(t(args.lang, "no_history"))
            return 0
        for row in rows:
            mark = "✅" if row["ok"] else "❌"
            print(
                f"{mark} {row['checked_at']}  HTTP {row['status_code']}"
                f"  HEAD {row['head_status']}  {row['response_ms']}ms"
                f"  security {row['security_score']}/100"
                f"  SSL {row['ssl_days_left']}d"
            )
        return 0

    return 2
