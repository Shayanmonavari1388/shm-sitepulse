"""Tests for periodic checks (watch) and the daily report."""

import io
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from sitepulse.cli import main
from sitepulse.daily import (
    build_daily_report,
    day_bounds,
    format_daily_markdown,
    format_daily_report,
    parse_day,
)
from sitepulse.db import Database
from sitepulse.scheduler import next_sleep, run_watch


class NextSleepTests(unittest.TestCase):
    def test_drift_compensation(self):
        self.assertEqual(next_sleep(300, 12), 288)
        self.assertEqual(next_sleep(300, 0), 300)

    def test_slow_round_sleeps_zero_not_negative(self):
        self.assertEqual(next_sleep(60, 95), 0.0)

    def test_invalid_interval(self):
        with self.assertRaises(ValueError):
            next_sleep(0, 1)


class RunWatchTests(unittest.TestCase):
    def test_iterations_and_sleep_between_rounds_only(self):
        rounds, sleeps = [], []

        def fake_round(number):
            rounds.append(number)
            return {"problems": 0}

        result = run_watch(
            fake_round, interval_seconds=10, iterations=3,
            sleep=sleeps.append, monotonic=lambda: 100.0,
        )
        self.assertEqual(rounds, [1, 2, 3])
        self.assertEqual(result.rounds, 3)
        self.assertFalse(result.stopped_early)
        # No sleep after the last round; elapsed 0 -> full interval.
        self.assertEqual(sleeps, [10, 10])

    def test_elapsed_time_shortens_sleep(self):
        clock = iter([0.0, 4.0, 10.0, 13.0])
        sleeps = []
        run_watch(
            lambda n: {"problems": 0}, interval_seconds=10, iterations=2,
            sleep=sleeps.append, monotonic=lambda: next(clock),
        )
        self.assertEqual(sleeps, [6.0])

    def test_keyboard_interrupt_stops_cleanly(self):
        def interrupting_round(number):
            if number == 2:
                raise KeyboardInterrupt
            return {"problems": 1}

        result = run_watch(
            interrupting_round, interval_seconds=5, iterations=None,
            sleep=lambda s: None, monotonic=lambda: 0.0,
        )
        self.assertTrue(result.stopped_early)
        self.assertEqual(result.rounds, 1)

    def test_interrupt_during_sleep_keeps_finished_rounds(self):
        def bad_sleep(_seconds):
            raise KeyboardInterrupt

        result = run_watch(
            lambda n: {"problems": 0}, interval_seconds=5, iterations=None,
            sleep=bad_sleep, monotonic=lambda: 0.0,
        )
        self.assertTrue(result.stopped_early)
        self.assertEqual(result.rounds, 1)

    def test_on_round_callback_and_validation(self):
        seen = []
        run_watch(
            lambda n: {"problems": n}, interval_seconds=1, iterations=2,
            sleep=lambda s: None, monotonic=lambda: 0.0,
            on_round=lambda n, summary, started: seen.append((n, summary, started)),
        )
        self.assertEqual([n for n, _s, _t in seen], [1, 2])
        self.assertIsInstance(seen[0][2], datetime)
        with self.assertRaises(ValueError):
            run_watch(lambda n: {}, interval_seconds=0)
        with self.assertRaises(ValueError):
            run_watch(lambda n: {}, iterations=0)


def _row(url, ok, ms=100.0, ssl=90, score=80, at="2026-12-26T08:00:00+00:00",
         status=None):
    return {
        "url": url, "checked_at": at, "ok": int(ok),
        "status_code": status if status is not None else (200 if ok else 503),
        "head_status": 200 if ok else 503, "response_ms": ms,
        "security_score": score, "ssl_days_left": ssl,
    }


class DailyReportTests(unittest.TestCase):
    def test_day_bounds_tehran_is_utc_plus_330(self):
        start, end = day_bounds(date(2026, 12, 26), "Asia/Tehran")
        self.assertEqual(start, datetime(2026, 12, 25, 20, 30, tzinfo=timezone.utc))
        self.assertEqual(end, datetime(2026, 12, 26, 20, 30, tzinfo=timezone.utc))

    def test_day_bounds_utc_and_bad_timezone(self):
        start, end = day_bounds(date(2026, 12, 26), "UTC")
        self.assertEqual((end - start).days, 1)
        with self.assertRaises(ValueError):
            day_bounds(date(2026, 12, 26), "Nowhere/Special")
        with self.assertRaises(ValueError):
            parse_day("26-12-2026")
        self.assertEqual(parse_day("2026-12-26"), date(2026, 12, 26))

    def test_aggregates_and_incidents_count_transitions(self):
        rows = [
            _row("https://a.example", True, ms=100.0),
            _row("https://a.example", False, ms=900.0),
            _row("https://a.example", False, ms=950.0),   # same incident
            _row("https://a.example", True, ms=150.0, ssl=12),
            _row("https://b.example", False, ms=2000.0),  # starts down
            _row("https://b.example", True, ms=300.0),
        ]
        report = build_daily_report(rows, date(2026, 12, 26))
        self.assertEqual(report["total_sites"], 2)
        self.assertEqual(report["total_checks"], 6)
        self.assertEqual(report["ok_checks"], 3)
        self.assertEqual(report["incidents"], 2)
        self.assertEqual(report["uptime_percent"], 50.0)
        a, b = report["sites"]
        self.assertEqual(a["uptime_percent"], 50.0)
        self.assertEqual(a["incidents"], 1)
        self.assertEqual(a["avg_response_ms"], 525.0)
        self.assertEqual(a["max_response_ms"], 950.0)
        self.assertEqual(a["min_ssl_days_left"], 12)
        self.assertTrue(a["last_ok"])
        self.assertEqual(b["incidents"], 1)

    def test_empty_day(self):
        report = build_daily_report([], date(2026, 12, 26))
        self.assertEqual(report["total_checks"], 0)
        self.assertIsNone(report["uptime_percent"])
        self.assertIn("هیچ چکی ثبت نشده", format_daily_report(report, lang="fa"))
        self.assertIn("No checks", format_daily_markdown(report, lang="en"))

    def test_formats_fa_en_and_markdown_table(self):
        report = build_daily_report(
            [_row("https://a.example", True), _row("https://a.example", False)],
            date(2026, 12, 26),
        )
        fa = format_daily_report(report, lang="fa")
        self.assertIn("گزارش روزانه سایت‌ها", fa)
        self.assertIn("50.0%", fa)
        md = format_daily_markdown(report, lang="en")
        self.assertIn("# Daily site report — 2026-12-26 (Asia/Tehran)", md)
        self.assertIn("| ❌ https://a.example | 50.0% | 1/2 | 1 |", md)


def _seed_day(db_path: str) -> None:
    """Checks on 2026-12-26 Tehran time (= 2026-12-25 20:30 UTC onwards),
    plus one the day before that must not leak into the report."""
    db = Database(db_path)
    site_id = db._site_id("https://a.example")
    rows = [
        ("2026-12-25T10:00:00+00:00", 1, 200, 100.0),   # 25th Tehran: excluded
        ("2026-12-25T21:00:00+00:00", 1, 200, 120.0),   # 26th 00:30 Tehran
        ("2026-12-26T08:00:00+00:00", 0, 503, 800.0),
        ("2026-12-26T09:00:00+00:00", 1, 200, 140.0),
    ]
    for checked_at, ok, status, ms in rows:
        db.conn.execute(
            """INSERT INTO checks(site_id, checked_at, ok, status_code,
                   head_status, response_ms, security_score, ssl_days_left,
                   details_json)
               VALUES (?, ?, ?, ?, ?, ?, 80, 45, '{}')""",
            (site_id, checked_at, ok, status, status, ms),
        )
    db.conn.commit()
    db.close()


class DailyCliTests(unittest.TestCase):
    def test_cli_json_respects_tehran_day(self):
        with TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "test.db")
            _seed_day(db_path)
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["daily-report", "--db", db_path,
                             "--date", "2026-12-26", "--json"])
            self.assertEqual(code, 0)
            report = json.loads(out.getvalue())
            self.assertEqual(report["total_checks"], 3)
            self.assertEqual(report["incidents"], 1)
            self.assertEqual(report["sites"][0]["uptime_percent"], 66.67)

    def test_cli_markdown_output_file(self):
        with TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "test.db")
            out_path = Path(tmp) / "daily.md"
            _seed_day(db_path)
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["daily-report", "--db", db_path,
                             "--date", "2026-12-26",
                             "--output", str(out_path), "--lang", "fa"])
            self.assertEqual(code, 0)
            self.assertIn("گزارش روزانه ذخیره شد", out.getvalue())
            text = out_path.read_text(encoding="utf-8")
            self.assertIn("# گزارش روزانه سایت‌ها — 2026-12-26", text)
            self.assertIn("a.example", text)

    def test_cli_bad_date_and_timezone_exit_2(self):
        for argv in (["daily-report", "--date", "nope"],
                     ["daily-report", "--tz", "Nowhere/Special"]):
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(argv), 2)


class WatchCliTests(unittest.TestCase):
    def test_cli_rejects_bad_interval_and_iterations(self):
        for argv in (["watch", "--interval", "0"],
                     ["watch", "--iterations", "0"]):
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(main(argv), 2)

    def test_cli_watch_two_rounds_against_local_server(self):
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self):
                body = b"<html><head><title>Demo</title></head></html>"
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command == "GET":
                    self.wfile.write(body)

            do_GET = _send
            do_HEAD = _send

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with TemporaryDirectory() as tmp:
                config = Path(tmp) / "sites.json"
                config.write_text(
                    json.dumps({"sites": [f"http://127.0.0.1:{server.server_port}"]}),
                    encoding="utf-8",
                )
                db_path = str(Path(tmp) / "watch.db")
                out = io.StringIO()
                with redirect_stdout(out):
                    code = main(["watch", "--config", str(config), "--db", db_path,
                                 "--interval", "0.05", "--iterations", "2",
                                 "--lang", "en"])
                self.assertEqual(code, 0)
                text = out.getvalue()
                self.assertIn("Round 1", text)
                self.assertIn("Round 2", text)
                # Both rounds were saved: the daily report sees 2 checks.
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(
                        main(["daily-report", "--db", db_path, "--json"]), 0)
                self.assertEqual(json.loads(out.getvalue())["total_checks"], 2)
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_missing_config_exit_2(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = main(["watch", "--config", "no-such-sites.json",
                         "--iterations", "1"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
