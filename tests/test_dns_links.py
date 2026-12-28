"""Tests for the dns and links commands (v0.7.0)."""

import io
import json
import socket
import sys
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sitepulse.checks.dns_check import check_dns, extract_host  # noqa: E402
from sitepulse.checks.link_check import check_links, extract_links  # noqa: E402
from sitepulse.cli import main  # noqa: E402
from sitepulse.report import format_dns_report, format_links_report  # noqa: E402


class ExtractHostTests(unittest.TestCase):
    def test_url_host_port_and_path(self):
        self.assertEqual(extract_host("https://Example.com:8443/a?b=1"), "example.com")
        self.assertEqual(extract_host("example.com:8080/path"), "example.com")
        self.assertEqual(extract_host("example.com"), "example.com")

    def test_ip_literals(self):
        self.assertEqual(extract_host("127.0.0.1"), "127.0.0.1")
        self.assertEqual(extract_host("[::1]:8000/x"), "::1")
        self.assertEqual(extract_host("::1"), "::1")


class DnsCheckTests(unittest.TestCase):
    def test_resolves_v4_v6_and_dedupes(self):
        result = check_dns(
            "https://example.com/page",
            resolver=lambda host: ["93.184.216.34", "93.184.216.34", "2606:2800:21f:cb07:6820:80da:af6b:8b2c"],
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.host, "example.com")
        self.assertEqual(result.ipv4, ["93.184.216.34"])
        self.assertEqual(len(result.ipv6), 1)
        self.assertIsNotNone(result.resolve_ms)

    def test_expected_ip_present_and_missing(self):
        resolver = lambda host: ["1.2.3.4"]  # noqa: E731
        self.assertTrue(check_dns("example.com", expected_ip="1.2.3.4",
                                  resolver=resolver).ok)
        missing = check_dns("example.com", expected_ip="5.6.7.8", resolver=resolver)
        self.assertFalse(missing.ok)
        self.assertFalse(missing.expected_present)

    def test_resolution_failure(self):
        def boom(host):
            raise socket.gaierror("Name or service not known")
        result = check_dns("nope.invalid", expected_ip="1.2.3.4", resolver=boom)
        self.assertFalse(result.ok)
        self.assertIn("gaierror", result.error)
        self.assertFalse(result.expected_present)

    def test_ip_literal_and_invalid_expected(self):
        result = check_dns("127.0.0.1", expected_ip="127.0.0.1")
        self.assertTrue(result.ok)
        self.assertEqual(result.resolve_ms, 0.0)
        with self.assertRaises(ValueError):
            check_dns("example.com", expected_ip="not-an-ip",
                      resolver=lambda host: [])

    def test_report_fa_en(self):
        result = check_dns("example.com", expected_ip="5.6.7.8",
                           resolver=lambda host: ["1.2.3.4"])
        self.assertIn("آدرس مورد انتظار نیست", format_dns_report(result, "fa"))
        self.assertIn("Expected address missing", format_dns_report(result, "en"))


class ExtractLinksTests(unittest.TestCase):
    def test_dedupe_fragments_and_skipped_schemes(self):
        html = """
        <a href="/a">a</a><a href="/a#top">a again</a>
        <a href="b">b</a><a href="https://other.example/x">ext</a>
        <a href="mailto:x@example.com">mail</a><a href="#frag">frag</a>
        <a href="javascript:void(0)">js</a><a>no href</a>
        """
        self.assertEqual(
            extract_links(html, "https://example.com/dir/page"),
            ["https://example.com/a", "https://example.com/dir/b",
             "https://other.example/x"],
        )


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _page(self, body=b""):
        routes = {
            "/": (200, b'<a href="/ok">ok</a><a href="/gone">gone</a>'
                       b'<a href="/ok">dup</a><a href="mailto:a@b.c">m</a>'),
            "/ok": (200, b"fine"),
            "/gone": (404, b"nope"),
            "/head-shy": (200, b"get only"),
        }
        status, payload = routes.get(self.path, (404, b""))
        if self.path == "/head-shy" and self.command == "HEAD":
            status, payload = 405, b""
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if self.command == "GET":
            self.wfile.write(payload)

    do_GET = _page
    do_HEAD = _page


class LinksCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def test_broken_internal_link_found(self):
        result = check_links(self.base + "/")
        self.assertFalse(result.ok)
        self.assertEqual(result.total_found, 2)
        self.assertEqual(result.checked, 2)
        self.assertEqual(len(result.broken_internal), 1)
        self.assertEqual(result.broken[0].status_code, 404)
        self.assertIn("/gone", format_links_report(result, "en"))

    def test_limit_truncates(self):
        result = check_links(self.base + "/", limit=1)
        self.assertTrue(result.truncated)
        self.assertEqual(result.checked, 1)
        self.assertTrue(result.ok)  # only /ok was checked

    def test_missing_page_reports_error(self):
        result = check_links(self.base + "/no-such-page")
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 404)


class CliDnsLinksTests(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_dns_cli_ip_literal_json(self):
        code, out, _ = self.run_cli(
            ["dns", "127.0.0.1", "--expect-ip", "127.0.0.1", "--json"])
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["ok"])

    def test_dns_cli_invalid_expected_ip(self):
        code, _out, err = self.run_cli(["dns", "example.com", "--expect-ip", "bad"])
        self.assertEqual(code, 2)
        self.assertIn("❌", err)

    def test_links_cli_invalid_limit(self):
        code, _out, _err = self.run_cli(["links", "example.com", "--limit", "0"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
