"""Tests for per-site statistics (stats) and history export (export)."""

import csv
import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from sitepulse.cli import main
from sitepulse.db import Database
from sitepulse.stats import build_stats, format_stats, percentile, rows_to_csv, rows_to_json


def row(url="https://a.example", ok=1, ms=100.0, at="2026-12-27T00:00:00+00:00",
        status=200, security=80, ssl=90):
    return {
        "url": url, "checked_at": at, "ok": ok, "status_code": status,
        "head_status": status, "response_ms": ms,
        "security_score": security, "ssl_days_left": ssl,
    }


def seed(db_path: str) -> None:
    """Insert checks directly so timestamps can be controlled."""
    db = Database(db_path)
    now = datetime.now(timezone.utc)
    samples = [
        ("https://a.example", 1, 100.0, now - timedelta(days=1)),
        ("https://a.example", 0, None, now - timedelta(hours=5)),
        ("https://a.example", 0, None, now - timedelta(hours=4)),
        ("https://a.example", 1, 300.0, now - timedelta(hours=1)),
        ("https://b.example", 1, 50.0, now - timedelta(hours=2)),
        ("https://old.example", 1, 10.0, now - timedelta(days=30)),
    ]
    for url, ok, ms, at in samples:
        site_id = db._site_id(url)
        db.conn.execute(
            """INSERT INTO checks(site_id, checked_at, ok, status_code,
                   head_status, response_ms, security_score, ssl_days_left,
                   details_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, '{}')""",
            (site_id, at.isoformat(), ok, 200 if ok else 503,
             200 if ok else 503, ms, 80, 90),
        )
    db.conn.commit()
    db.close()


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class PercentileTests(unittest.TestCase):
    def test_nearest_rank(self):
        values = [float(v) for v in range(1, 101)]
        self.assertEqual(percentile(values, 50), 50.0)
        self.assertEqual(percentile(values, 95), 95.0)
        self.assertEqual(percentile(values, 100), 100.0)

    def test_empty_and_invalid(self):
        self.assertIsNone(percentile([], 50))
        with self.assertRaises(ValueError):
            percentile([1.0], 0)


class BuildStatsTests(unittest.TestCase):
    def test_uptime_incidents_and_percentiles(self):
        rows = [
            row(ok=1, ms=100.0), row(ok=0, ms=None), row(ok=0, ms=None),
            row(ok=1, ms=200.0), row(ok=0, ms=None), row(ok=1, ms=400.0),
        ]
        site = build_stats(rows, days=7)["sites"][0]
        self.assertEqual(site["checks"], 6)
        self.assertEqual(site["uptime_percent"], 50.0)
        self.assertEqual(site["incidents"], 2)
        self.assertEqual(site["avg_response_ms"], 233.3)
        self.assertEqual(site["p50_response_ms"], 200.0)
        self.assertEqual(site["p95_response_ms"], 400.0)
        self.assertTrue(site["last_ok"])

    def test_worst_uptime_first_and_format(self):
        report = build_stats(
            [row(url="https://good.example"), row(url="https://bad.example", ok=0)],
            days=7,
        )
        self.assertEqual(report["sites"][0]["url"], "https://bad.example")
        self.assertIn("https://bad.example", format_stats(report, lang="en"))
        self.assertIn("آمار", format_stats(report, lang="fa"))

    def test_empty(self):
        self.assertEqual(build_stats([], days=7)["sites"], [])
        self.assertIn("No checks", format_stats(build_stats([], 7), lang="en"))


class ExportFormatTests(unittest.TestCase):
    def test_csv_header_and_empty_cells(self):
        text = rows_to_csv([row(), row(ok=0, ms=None, status=None)])
        parsed = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["url"], "https://a.example")
        self.assertEqual(parsed[1]["response_ms"], "")

    def test_json_bool_ok(self):
        parsed = json.loads(rows_to_json([row(ok=1), row(ok=0)]))
        self.assertIs(parsed[0]["ok"], True)
        self.assertIs(parsed[1]["ok"], False)


class CliStatsExportTests(unittest.TestCase):
    def test_stats_json_window_excludes_old(self):
        with TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "t.db")
            seed(db)
            code, out, _ = run_cli(
                ["stats", "--db", db, "--days", "7", "--json", "--lang", "en"])
            self.assertEqual(code, 0)
            sites = {s["url"]: s for s in json.loads(out)["sites"]}
            self.assertNotIn("https://old.example", sites)
            self.assertEqual(sites["https://a.example"]["uptime_percent"], 50.0)
            self.assertEqual(sites["https://a.example"]["incidents"], 1)
            self.assertEqual(sites["https://a.example"]["p95_response_ms"], 300.0)

    def test_stats_text_and_invalid_days(self):
        with TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "t.db")
            seed(db)
            code, out, _ = run_cli(["stats", "--db", db, "--lang", "fa"])
            self.assertEqual(code, 0)
            self.assertIn("آمار آپ‌تایم", out)
            code, _, err = run_cli(["stats", "--db", db, "--days", "0"])
            self.assertEqual(code, 2)
            self.assertIn("--days", err)

    def test_export_csv_file_with_url_and_limit(self):
        with TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "t.db")
            out_file = Path(tmp) / "history.csv"
            seed(db)
            code, out, _ = run_cli([
                "export", "--db", db, "--url", "a.example", "--limit", "2",
                "--output", str(out_file), "--lang", "en",
            ])
            self.assertEqual(code, 0)
            self.assertIn("History exported", out)
            parsed = list(csv.DictReader(io.StringIO(out_file.read_text())))
            self.assertEqual(len(parsed), 2)
            self.assertTrue(all(r["url"] == "https://a.example" for r in parsed))
            # Newest two, oldest first: the failed check, then recovery.
            self.assertEqual([r["ok"] for r in parsed], ["0", "1"])

    def test_export_json_stdout_and_invalid_limit(self):
        with TemporaryDirectory() as tmp:
            db = str(Path(tmp) / "t.db")
            seed(db)
            code, out, _ = run_cli(
                ["export", "--db", db, "--format", "json", "--days", "7"])
            self.assertEqual(code, 0)
            self.assertEqual(len(json.loads(out)), 5)
            code, _, err = run_cli(["export", "--db", db, "--limit", "0"])
            self.assertEqual(code, 2)
            self.assertIn("--limit", err)


if __name__ == "__main__":
    unittest.main()
