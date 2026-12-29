"""Tests for the redirects and keyword commands (v0.8.0)."""

import io
import json
import sys
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sitepulse.checks.content_check import check_keywords  # noqa: E402
from sitepulse.checks import redirect_check  # noqa: E402
from sitepulse.checks.redirect_check import check_redirects  # noqa: E402
from sitepulse.cli import main  # noqa: E402
from sitepulse.report import format_keyword_report, format_redirects_report  # noqa: E402


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        redirects = {
            "/old": (301, "/newer"),
            "/newer": (302, "/final"),
            "/loop-a": (302, "/loop-b"),
            "/loop-b": (302, "/loop-a"),
            "/to-missing": (301, "/gone"),
        }
        if self.path in redirects:
            status, location = redirects[self.path]
            self.send_response(status)
            self.send_header("Location", location)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        pages = {
            "/": (200, "Welcome to Sh.M SitePulse — welcome again"),
            "/final": (200, "final page"),
            "/maintenance": (200, "Sorry, under maintenance"),
            "/gone": (404, "not here"),
        }
        status, text = pages.get(self.path, (404, ""))
        payload = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


class _ServerCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()


class RedirectsCheckTests(_ServerCase):
    def test_chain_permanent_and_temporary(self):
        result = check_redirects(self.base + "/old")
        self.assertTrue(result.ok)
        self.assertEqual(result.redirect_count, 2)
        self.assertEqual(result.permanent_count, 1)
        self.assertEqual(result.temporary_count, 1)
        self.assertEqual([h.status_code for h in result.hops], [301, 302, 200])
        self.assertTrue(result.final_url.endswith("/final"))
        self.assertEqual(result.final_status, 200)
        self.assertFalse(result.downgrade_detected)
        self.assertIn("ریدایرکت موقت", format_redirects_report(result, "fa"))
        self.assertIn("Temporary redirect", format_redirects_report(result, "en"))

    def test_direct_answer_has_no_redirects(self):
        result = check_redirects(self.base + "/final")
        self.assertTrue(result.ok)
        self.assertEqual(result.redirect_count, 0)
        self.assertIn("بدون ریدایرکت", format_redirects_report(result, "fa"))

    def test_loop_detected(self):
        result = check_redirects(self.base + "/loop-a")
        self.assertFalse(result.ok)
        self.assertTrue(result.loop_detected)
        self.assertIn("حلقه ریدایرکت", format_redirects_report(result, "fa"))

    def test_max_hops_overflow(self):
        result = check_redirects(self.base + "/old", max_hops=1)
        self.assertFalse(result.ok)
        self.assertTrue(result.too_many_redirects)
        with self.assertRaises(ValueError):
            check_redirects(self.base + "/old", max_hops=-1)

    def test_https_to_http_downgrade_flagged(self):
        import email.message
        import urllib.error
        from unittest.mock import patch

        def fake_open(req, timeout):
            headers = email.message.Message()
            if req.full_url.startswith("https://"):
                headers["Location"] = "http://example.com/"
                raise urllib.error.HTTPError(
                    req.full_url, 301, "Moved", headers, None)
            class _Resp:
                status = 200
                headers = email.message.Message()
                def __enter__(self):
                    return self
                def __exit__(self, *args):
                    return False
                def read(self, _n=-1):
                    return b"ok"
            return _Resp()

        with patch.object(redirect_check, "_open_no_redirect", fake_open):
            result = check_redirects("https://example.com/")
        self.assertTrue(result.downgrade_detected)
        self.assertFalse(result.ok)
        self.assertIn("HTTPS به HTTP", format_redirects_report(result, "fa"))

    def test_chain_ending_in_404_is_not_ok(self):
        result = check_redirects(self.base + "/to-missing")
        self.assertFalse(result.ok)
        self.assertEqual(result.final_status, 404)


class KeywordCheckTests(_ServerCase):
    def test_required_present_with_count(self):
        result = check_keywords(self.base + "/", contains=["Welcome", "SitePulse"])
        self.assertTrue(result.ok)
        self.assertEqual(result.required[0].count, 1)
        self.assertEqual(result.missing, [])
        self.assertIn("پیدا شد", format_keyword_report(result, "fa"))

    def test_ignore_case_counts_both(self):
        result = check_keywords(
            self.base + "/", contains=["welcome"], ignore_case=True
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.required[0].count, 2)

    def test_missing_required_fails(self):
        result = check_keywords(self.base + "/", contains=["checkout"])
        self.assertFalse(result.ok)
        self.assertEqual(result.missing, ["checkout"])
        self.assertIn("پیدا نشد", format_keyword_report(result, "fa"))

    def test_forbidden_present_fails_despite_200(self):
        result = check_keywords(
            self.base + "/maintenance", not_contains=["under maintenance"]
        )
        self.assertEqual(result.status_code, 200)
        self.assertFalse(result.ok)
        self.assertEqual(result.present_forbidden, ["under maintenance"])
        self.assertIn("متن ممنوع", format_keyword_report(result, "fa"))

    def test_forbidden_absent_passes(self):
        result = check_keywords(
            self.base + "/", contains=["SitePulse"],
            not_contains=["under maintenance"],
        )
        self.assertTrue(result.ok)

    def test_error_status_is_not_ok(self):
        result = check_keywords(self.base + "/gone", contains=["not here"])
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 404)

    def test_no_keyword_and_empty_keyword_raise(self):
        with self.assertRaises(ValueError):
            check_keywords(self.base + "/")
        with self.assertRaises(ValueError):
            check_keywords(self.base + "/", contains=["  "])


class CliRedirectsKeywordTests(_ServerCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_redirects_cli_json(self):
        code, out, _ = self.run_cli(
            ["redirects", self.base + "/old", "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["redirect_count"], 2)
        self.assertEqual(len(payload["hops"]), 3)

    def test_redirects_cli_invalid_max_hops(self):
        code, _out, err = self.run_cli(
            ["redirects", self.base + "/old", "--max-hops", "-1"])
        self.assertEqual(code, 2)
        self.assertIn("❌", err)

    def test_keyword_cli_json_and_missing(self):
        code, out, _ = self.run_cli(
            ["keyword", self.base + "/", "--contains", "SitePulse", "--json"])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["ok"])
        code, out, _ = self.run_cli(
            ["keyword", self.base + "/", "--contains", "nope", "--json"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["missing"], ["nope"])

    def test_keyword_cli_without_keyword_is_usage_error(self):
        code, _out, err = self.run_cli(["keyword", self.base + "/"])
        self.assertEqual(code, 2)
        self.assertIn("❌", err)


if __name__ == "__main__":
    unittest.main()
