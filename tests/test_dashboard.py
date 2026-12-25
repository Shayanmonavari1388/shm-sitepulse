"""Tests for the RTL web dashboard built from SQLite check history."""

import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from sitepulse.checks.http_check import HttpResult
from sitepulse.checks.ssl_check import SslResult
from sitepulse.cli import main
from sitepulse.dashboard import build_dashboard, write_dashboard
from sitepulse.db import Database


def _seed(db_path: str) -> None:
    """Two sites: one mostly healthy, one currently down."""
    db = Database(db_path)
    ssl_ok = SslResult(host="a.example", ok=True, days_left=90)
    for ms, ok in [(120.0, True), (180.0, True), (900.0, False), (150.0, True)]:
        db.save_check(
            HttpResult(url="https://a.example", ok=ok,
                       status_code=200 if ok else 503,
                       head_status=200 if ok else 503, response_ms=ms),
            ssl_ok,
        )
    db.save_check(
        HttpResult(url="https://b.example", ok=False, status_code=500,
                   head_status=500, response_ms=2000.0),
        SslResult(host="b.example", ok=True, days_left=60),
    )
    db.close()


class DashboardDataTests(unittest.TestCase):
    def test_aggregates(self):
        with TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "test.db")
            _seed(db_path)
            db = Database(db_path)
            sites = db.dashboard_data()
            db.close()
            self.assertEqual([s["url"] for s in sites],
                             ["https://a.example", "https://b.example"])
            a, b = sites
            self.assertEqual(a["total_checks"], 4)
            self.assertEqual(a["ok_checks"], 3)
            self.assertEqual(a["uptime_percent"], 75.0)
            self.assertEqual(a["avg_response_ms"], 337.5)
            self.assertTrue(a["last_ok"])
            self.assertEqual(a["last_response_ms"], 150.0)
            self.assertEqual([p["response_ms"] for p in a["series"]],
                             [120.0, 180.0, 900.0, 150.0])
            self.assertFalse(b["last_ok"])
            self.assertEqual(b["uptime_percent"], 0.0)

    def test_empty_database(self):
        with TemporaryDirectory() as tmp:
            db = Database(str(Path(tmp) / "empty.db"))
            self.assertEqual(db.dashboard_data(), [])
            db.close()


class BuildDashboardTests(unittest.TestCase):
    def test_rtl_dark_dashboard_with_charts(self):
        with TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "test.db")
            _seed(db_path)
            db = Database(db_path)
            page = build_dashboard(db.dashboard_data(), lang="fa")
            db.close()
            self.assertIn('<html lang="fa" dir="rtl">', page)
            self.assertIn("داشبورد سلامت سایت‌ها", page)
            self.assertIn("a.example", page)
            self.assertIn("75.00%", page)          # uptime of site a
            self.assertIn("337.5 ms", page)        # average response of a
            self.assertIn("<svg", page)            # inline chart, no library
            self.assertIn("<polyline", page)
            self.assertIn("#f87171", page)         # failed-check dot / down badge
            self.assertIn("مشکل دارد", page)       # site b is down
            self.assertNotIn("http://", page.replace("https://a.example", "")
                             .replace("https://b.example", ""))  # no external assets
            self.assertNotIn("<script", page)

    def test_english_dashboard_is_ltr(self):
        page = build_dashboard([], lang="en")
        self.assertIn('<html lang="en" dir="ltr">', page)
        self.assertIn("Site health dashboard", page)
        self.assertIn("No data yet", page)

    def test_empty_state_fa(self):
        page = build_dashboard([], lang="fa")
        self.assertIn("هنوز داده‌ای نیست", page)
        self.assertIn("sitepulse check", page)

    def test_url_is_escaped(self):
        site = {
            "url": "https://x.example/<script>alert(1)</script>",
            "total_checks": 1, "ok_checks": 1, "uptime_percent": 100.0,
            "avg_response_ms": 10.0, "last_checked_at": "2026-12-25T00:00:00+00:00",
            "last_ok": True, "last_status_code": 200, "last_response_ms": 10.0,
            "last_security_score": 100, "last_ssl_days_left": 90,
            "series": [{"response_ms": 10.0, "ok": True}],
        }
        page = build_dashboard([site], lang="fa")
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)


class DashboardCliTests(unittest.TestCase):
    def test_cli_writes_file(self):
        with TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "test.db")
            out_path = Path(tmp) / "dash.html"
            _seed(db_path)
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["dashboard", "--db", db_path,
                             "--output", str(out_path), "--lang", "fa"])
            self.assertEqual(code, 0)
            self.assertIn("داشبورد ساخته شد", out.getvalue())
            page = out_path.read_text(encoding="utf-8")
            self.assertIn('dir="rtl"', page)
            self.assertIn("b.example", page)

    def test_write_dashboard_creates_parent_content(self):
        with TemporaryDirectory() as tmp:
            db_path = str(Path(tmp) / "test.db")
            _seed(db_path)
            out = write_dashboard(db_path, Path(tmp) / "d.html", lang="en")
            self.assertTrue(out.exists())
            self.assertIn("Average uptime", out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
