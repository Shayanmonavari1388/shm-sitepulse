"""Command line interface: check / history."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict

from .checks.http_check import check_http
from .checks.ssl_check import check_ssl
from .db import Database
from .i18n import t
from .report import format_report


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

    history = sub.add_parser("history", parents=[common], help="Show check history / تاریخچه چک‌ها")
    history.add_argument("url")
    history.add_argument("--limit", type=int, default=10)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    url = args.url if "://" in args.url else "https://" + args.url

    if args.command == "check":
        http = check_http(url)
        ssl_result = check_ssl(http.final_url or url)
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

    if args.command == "history":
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
