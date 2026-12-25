"""Tests for multi-site config loading, the summary report and check-all."""

import io
import json
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from sitepulse.checks.http_check import HttpResult
from sitepulse.checks.ssl_check import SslResult
from sitepulse.cli import main
from sitepulse.config import load_config, normalize_url
from sitepulse.db import Database
from sitepulse.report import format_summary, summarize


class ConfigTests(unittest.TestCase):
    def _write(self, tmp: str, name: str, content: str) -> Path:
        path = Path(tmp) / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_json_object_with_names_and_dedupe(self):
        with TemporaryDirectory() as tmp:
            path = self._write(tmp, "sites.json", json.dumps({"sites": [
                {"name": "فروشگاه", "url": "shop.example.com"},
                "https://example.com",
                "https://example.com",
            ]}))
            sites = load_config(path)
            self.assertEqual(len(sites), 2)
            self.assertEqual(sites[0].label, "فروشگاه")
            self.assertEqual(sites[0].url, "https://shop.example.com")
            self.assertEqual(sites[1].label, "example.com")

    def test_json_bare_list(self):
        with TemporaryDirectory() as tmp:
            path = self._write(tmp, "sites.json", '["https://a.example"]')
            self.assertEqual(load_config(path)[0].url, "https://a.example")

    def test_toml(self):
        with TemporaryDirectory() as tmp:
            path = self._write(tmp, "sites.toml",
                               'sites = ["https://a.example"]\n')
            self.assertEqual(len(load_config(path)), 1)
            path = self._write(tmp, "sites2.toml",
                               '[[sites]]\nname = "وبلاگ"\nurl = "blog.example.com"\n')
            sites = load_config(path)
            self.assertEqual(sites[0].label, "وبلاگ")
            self.assertEqual(sites[0].url, "https://blog.example.com")

    def test_text_with_comments_and_names(self):
        with TemporaryDirectory() as tmp:
            path = self._write(tmp, "sites.txt",
                               "# my sites\n\nhttps://a.example\nوبلاگ = blog.example.com\n")
            sites = load_config(path)
            self.assertEqual([s.label for s in sites], ["a.example", "وبلاگ"])

    def test_invalid_configs_raise(self):
        with TemporaryDirectory() as tmp:
            for name, content in [
                ("bad.json", "{not json"),
                ("empty.json", '{"sites": []}'),
                ("nourl.json", '{"sites": [{"name": "x"}]}'),
                ("bad.toml", "sites = ["),
                ("sites.yaml", "sites: []"),
            ]:
                with self.assertRaises(ValueError, msg=name):
                    load_config(self._write(tmp, name, content))
            with self.assertRaises(FileNotFoundError):
                load_config(Path(tmp) / "missing.json")

    def test_normalize_url(self):
        self.assertEqual(normalize_url("example.com"), "https://example.com")
        self.assertEqual(normalize_url(" http://a.example "), "http://a.example")
        with self.assertRaises(ValueError):
            normalize_url("ftp://a.example")


def _result(label, ok=True, ms=100.0, ssl_days=90, error=None):
    http = HttpResult(url=f"https://{label}.example", ok=ok,
                      status_code=200 if ok else 500, head_status=200 if ok else 500,
                      response_ms=ms, security_score=83, error=error)
    ssl_result = SslResult(host=f"{label}.example", ok=ssl_days > 0,
                           days_left=ssl_days)
    return label, http, ssl_result


class SummaryTests(unittest.TestCase):
    def test_summarize_stats_and_ssl_warning(self):
        results = [_result("a", ms=100.0), _result("b", ok=False, ms=300.0, ssl_days=5)]
        stats = summarize(results)
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["healthy"], 1)
        self.assertEqual(stats["problems"], 1)
        self.assertEqual(stats["avg_response_ms"], 200.0)
        self.assertEqual(stats["slowest"]["label"], "b")
        self.assertEqual(stats["ssl_warnings"][0]["days_left"], 5)

    def test_format_summary_fa_and_en(self):
        results = [_result("a"), _result("b", ok=False, ssl_days=3)]
        fa = format_summary(results, lang="fa")
        en = format_summary(results, lang="en")
        self.assertIn("خلاصه همه سایت‌ها", fa)
        self.assertIn("سالم: 1/2", fa)
        self.assertIn("SSL نزدیک انقضاست", fa)
        self.assertIn("All-sites summary", en)
        self.assertIn("Healthy: 1/2", en)

    def test_format_summary_error_site(self):
        results = [_result("down", ok=False, error="URLError: refused")]
        self.assertIn("URLError: refused", format_summary(results, lang="en"))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self):
        body = b"<html>ok</html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(body)

    def do_GET(self):
        self._send()

    def do_HEAD(self):
        if self.path == "/broken-head":
            self.send_response(404)
            self.end_headers()
        else:
            self._send()


class CheckAllCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_check_all_json_saves_and_reports_problem(self):
        with TemporaryDirectory() as tmp:
            config = Path(tmp) / "sites.json"
            config.write_text(json.dumps({"sites": [
                {"name": "سالم", "url": self.base + "/"},
                {"name": "خراب", "url": self.base + "/broken-head"},
            ]}), encoding="utf-8")
            db_path = str(Path(tmp) / "pulse.db")
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["check-all", "--config", str(config),
                             "--db", db_path, "--json", "--lang", "fa"])
            self.assertEqual(code, 1)  # one site has a HEAD mismatch
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["summary"]["total"], 2)
            self.assertEqual(payload["summary"]["healthy"], 1)
            self.assertEqual(payload["summary"]["problems"], 1)
            db = Database(db_path)
            self.assertEqual(len(db.history(self.base + "/")), 1)
            self.assertEqual(len(db.history(self.base + "/broken-head")), 1)
            db.close()

    def test_check_all_text_summary_all_healthy(self):
        with TemporaryDirectory() as tmp:
            config = Path(tmp) / "sites.txt"
            config.write_text(f"# sites\n{self.base}/\n", encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                code = main(["check-all", "--config", str(config),
                             "--no-save", "--lang", "en"])
            self.assertEqual(code, 0)
            self.assertIn("All-sites summary", out.getvalue())

    def test_check_all_missing_config_exit_2(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = main(["check-all", "--config", "/nonexistent/sites.json"])
        self.assertEqual(code, 2)
        self.assertIn("❌", err.getvalue())


if __name__ == "__main__":
    unittest.main()
