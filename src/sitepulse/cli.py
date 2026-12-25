"""Command line interface: check / check-all / seo / dashboard / history / alert-test."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from .alerts import (
    AlertError,
    collect_alerts,
    dispatch_alerts,
    email_config_from_env,
    send_email,
    send_telegram,
    telegram_config_from_env,
)
from .checks.http_check import check_http
from .checks.seo_check import check_seo
from .checks.ssl_check import check_ssl
from .dashboard import write_dashboard
from .config import SiteConfig, load_config, normalize_url
from .db import Database
from .i18n import t
from .report import format_report, format_seo_report, format_summary, summarize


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
    if args.json or not (args.alert_telegram or args.alert_email):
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


def main(argv: list[str] | None = None) -> int:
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
        results = []
        db = None if args.no_save else Database(args.db)
        try:
            for site in sites:
                http, ssl_result = _check_one(site)
                results.append((site.label, http, ssl_result))
                if db is not None:
                    db.save_check(http, ssl_result)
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
