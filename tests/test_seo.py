"""Tests for the SEO check (title, meta, canonical, hreflang, schema)."""

import io
import json
import threading
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer

from sitepulse.checks.seo_check import check_seo, parse_seo_html
from sitepulse.cli import main
from sitepulse.report import format_seo_report

GOOD_HTML = """<!DOCTYPE html>
<html lang="fa"><head>
<title>اکسپلور ورلد | اخبار فناوری و علم به زبان فارسی و انگلیسی</title>
<meta name="description" content="اکسپلور ورلد تازه‌ترین اخبار فناوری، هوش مصنوعی و علم را هر روز به فارسی و انگلیسی منتشر می‌کند تا همیشه از دنیای دیجیتال جلوتر باشید.">
<link rel="canonical" href="https://example.com/fa/">
<link rel="alternate" hreflang="fa" href="https://example.com/fa/">
<link rel="alternate" hreflang="en" href="https://example.com/en/">
<link rel="alternate" hreflang="x-default" href="https://example.com/">
<script type="application/ld+json">
{"@context": "https://schema.org", "@graph": [
  {"@type": "WebSite", "name": "Example"},
  {"@type": "Organization", "name": "Example"}
]}
</script>
</head><body>سلام</body></html>"""

BARE_HTML = "<html><head></head><body>hi</body></html>"

NOINDEX_HTML = """<html><head>
<title>Short</title>
<meta name="robots" content="noindex, nofollow">
<script type="application/ld+json">{not valid json</script>
</head><body></body></html>"""


class ParseSeoTests(unittest.TestCase):
    def test_good_page_scores_100(self):
        result = parse_seo_html(GOOD_HTML, "https://example.com/fa/")
        self.assertEqual(result.score, 100)
        self.assertTrue(result.title.startswith("اکسپلور ورلد"))
        self.assertTrue(30 <= result.title_length <= 60)
        self.assertTrue(70 <= result.description_length <= 160)
        self.assertEqual(result.canonical, "https://example.com/fa/")
        self.assertEqual([h["lang"] for h in result.hreflangs],
                         ["fa", "en", "x-default"])
        self.assertEqual(result.schema_types, ["WebSite", "Organization"])
        self.assertEqual(result.schema_blocks, 1)
        self.assertFalse(result.noindex)
        self.assertTrue(all(f["level"] == "ok" for f in result.findings))

    def test_bare_page_scores_only_indexable(self):
        result = parse_seo_html(BARE_HTML, "https://example.com/")
        self.assertEqual(result.score, 20)  # indexable only
        codes = {f["code"]: f["level"] for f in result.findings}
        self.assertEqual(codes["seo_title_missing"], "bad")
        self.assertEqual(codes["seo_description_missing"], "bad")
        self.assertEqual(codes["seo_canonical_missing"], "warn")
        self.assertEqual(codes["seo_hreflang_missing"], "warn")
        self.assertEqual(codes["seo_schema_missing"], "warn")
        self.assertEqual(codes["seo_indexable_ok"], "ok")

    def test_noindex_and_invalid_schema(self):
        result = parse_seo_html(NOINDEX_HTML, "https://example.com/")
        self.assertTrue(result.noindex)
        self.assertEqual(result.robots_meta, "noindex, nofollow")
        self.assertEqual(result.schema_blocks, 1)
        self.assertEqual(result.schema_invalid, 1)
        self.assertEqual(result.schema_types, [])
        codes = {f["code"] for f in result.findings}
        self.assertIn("seo_noindex", codes)
        self.assertIn("seo_schema_invalid", codes)
        self.assertIn("seo_title_short", codes)
        # Short title earns half of its 20 points; everything else fails.
        self.assertEqual(result.score, 10)

    def test_x_robots_tag_header_counts_as_noindex(self):
        result = parse_seo_html(GOOD_HTML, "https://example.com/",
                                x_robots_tag="noindex")
        self.assertTrue(result.noindex)
        self.assertEqual(result.score, 80)

    def test_schema_type_list_and_nested(self):
        html = """<html><head><title>t</title>
        <script type="application/ld+json">
        {"@type": ["Article", "NewsArticle"],
         "author": {"@type": "Person", "name": "Shayan"}}
        </script></head></html>"""
        result = parse_seo_html(html, "https://example.com/")
        self.assertEqual(result.schema_types, ["Article", "NewsArticle", "Person"])

    def test_report_fa_and_en(self):
        result = parse_seo_html(GOOD_HTML, "https://example.com/fa/")
        fa = format_seo_report(result, lang="fa")
        self.assertIn("گزارش سئو", fa)
        self.assertIn("امتیاز سئو: 100/100", fa)
        self.assertIn("WebSite, Organization", fa)
        en = format_seo_report(result, lang="en")
        self.assertIn("SEO score: 100/100", en)
        self.assertIn("Canonical link is set", en)


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/good":
            body = GOOD_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
        elif self.path == "/gone":
            body = BARE_HTML.encode("utf-8")
            self.send_response(404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
        else:
            body = BARE_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # keep test output clean
        pass


class CheckSeoNetworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), _Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def test_fetch_and_parse(self):
        result = check_seo(self.url("/good"))
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.score, 100)
        self.assertIsNone(result.error)

    def test_http_error_still_parsed_with_error_flag(self):
        result = check_seo(self.url("/gone"))
        self.assertEqual(result.status_code, 404)
        self.assertEqual(result.error, "HTTP 404")

    def test_unreachable_host(self):
        result = check_seo("http://127.0.0.1:1/", timeout=2)
        self.assertIsNotNone(result.error)
        self.assertIsNone(result.status_code)
        self.assertEqual(result.score, 0)

    def test_cli_seo_and_json(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["seo", self.url("/good"), "--lang", "fa"])
        self.assertEqual(code, 0)
        self.assertIn("امتیاز سئو: 100/100", out.getvalue())

        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["seo", self.url("/bare"), "--json"])
        self.assertEqual(code, 1)  # low score
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["score"], 20)
        self.assertIn("findings", payload)


if __name__ == "__main__":
    unittest.main()
