"""Command line interface: check / check-all / history."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from .checks.http_check import check_http
from .checks.ssl_check import check_ssl
from .config import SiteConfig, load_config, normalize_url
from .db import Database
from .i18n import t
from .report import format_report, format_summary, summarize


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

    history = sub.add_parser("history", parents=[common], help="Show check history / تاریخچه چک‌ها")
    history.add_argument("url")
    history.add_argument("--limit", type=int, default=10)
    return parser


def _check_one(site: SiteConfig):
    http = check_http(site.url)
    ssl_result = check_ssl(http.final_url or site.url)
    return http, ssl_result


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "check":
        url = normalize_url(args.url)
        http, ssl_result = _check_one(SiteConfig(url=url))
        if args.json:
            print(json.dumps({"http": asdict(http), "ssl": asdict(ssl_result)},
                             ensure_ascii=False, indent=2))
        else:
            print(format_report(http, ssl_result, lang=args.lang))
        if not args.no_save:
            db = Database(args.db)
            db.save_check(http, ssl_result)
            db.close()
            if not args.json:
                print(t(args.lang, "saved"))
        return 0 if http.ok else 1

    if args.command == "check-all":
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
        if args.json:
            print(json.dumps(
                {
                    "summary": stats,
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
            if not args.no_save:
                print(t(args.lang, "saved"))
        return 0 if stats["problems"] == 0 else 1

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
