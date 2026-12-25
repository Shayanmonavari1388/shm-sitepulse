"""SEO checks: title, meta description, canonical, hreflang, JSON-LD
schema and robots meta / noindex. Standard library only."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser

from .http_check import USER_AGENT

# Healthy length ranges (characters) used for scoring.
TITLE_MIN, TITLE_MAX = 30, 60
DESCRIPTION_MIN, DESCRIPTION_MAX = 70, 160

# Score weights; they add up to 100.
WEIGHTS = {
    "title": 20,
    "description": 20,
    "canonical": 15,
    "hreflang": 10,
    "schema": 15,
    "indexable": 20,
}


@dataclass
class SeoResult:
    url: str
    final_url: str | None = None
    status_code: int | None = None
    title: str | None = None
    meta_description: str | None = None
    canonical: str | None = None
    hreflangs: list[dict[str, str]] = field(default_factory=list)
    schema_types: list[str] = field(default_factory=list)
    schema_blocks: int = 0
    schema_invalid: int = 0
    robots_meta: str | None = None
    x_robots_tag: str | None = None
    noindex: bool = False
    score: int = 0  # 0..100
    # Finding codes resolved through i18n, each {"code": ..., "level": ...}
    # where level is "ok", "warn" or "bad".
    findings: list[dict[str, str]] = field(default_factory=list)
    error: str | None = None

    @property
    def title_length(self) -> int:
        return len(self.title) if self.title else 0

    @property
    def description_length(self) -> int:
        return len(self.meta_description) if self.meta_description else 0


class _SeoParser(HTMLParser):
    """Collect the SEO-relevant tags from a page's HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self._in_title = False
        self._in_jsonld = False
        self.jsonld_blocks: list[str] = []
        self._jsonld_parts: list[str] = []
        self.meta_description: str | None = None
        self.robots_meta: str | None = None
        self.canonical: str | None = None
        self.hreflangs: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            name = attr.get("name", "").lower()
            if name == "description" and self.meta_description is None:
                self.meta_description = attr.get("content", "").strip() or None
            elif name == "robots" and self.robots_meta is None:
                self.robots_meta = attr.get("content", "").strip() or None
        elif tag == "link":
            rel = attr.get("rel", "").lower().split()
            href = attr.get("href", "").strip()
            if "canonical" in rel and href and self.canonical is None:
                self.canonical = href
            elif "alternate" in rel and attr.get("hreflang") and href:
                self.hreflangs.append(
                    {"lang": attr["hreflang"].strip(), "href": href}
                )
        elif tag == "script" and attr.get("type", "").lower() == "application/ld+json":
            self._in_jsonld = True
            self._jsonld_parts = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "script" and self._in_jsonld:
            self._in_jsonld = False
            self.jsonld_blocks.append("".join(self._jsonld_parts))

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        if self._in_jsonld:
            self._jsonld_parts.append(data)


def _collect_schema_types(node: object, found: list[str]) -> None:
    """Walk parsed JSON-LD (objects, lists, @graph) collecting @type values."""
    if isinstance(node, dict):
        type_value = node.get("@type")
        if isinstance(type_value, str) and type_value not in found:
            found.append(type_value)
        elif isinstance(type_value, list):
            for item in type_value:
                if isinstance(item, str) and item not in found:
                    found.append(item)
        for value in node.values():
            _collect_schema_types(value, found)
    elif isinstance(node, list):
        for item in node:
            _collect_schema_types(item, found)


def _score_and_findings(result: SeoResult) -> None:
    findings: list[dict[str, str]] = []
    score = 0

    if not result.title:
        findings.append({"code": "seo_title_missing", "level": "bad"})
    elif TITLE_MIN <= result.title_length <= TITLE_MAX:
        score += WEIGHTS["title"]
        findings.append({"code": "seo_title_ok", "level": "ok"})
    else:
        score += WEIGHTS["title"] // 2
        code = "seo_title_short" if result.title_length < TITLE_MIN else "seo_title_long"
        findings.append({"code": code, "level": "warn"})

    if not result.meta_description:
        findings.append({"code": "seo_description_missing", "level": "bad"})
    elif DESCRIPTION_MIN <= result.description_length <= DESCRIPTION_MAX:
        score += WEIGHTS["description"]
        findings.append({"code": "seo_description_ok", "level": "ok"})
    else:
        score += WEIGHTS["description"] // 2
        code = (
            "seo_description_short"
            if result.description_length < DESCRIPTION_MIN
            else "seo_description_long"
        )
        findings.append({"code": code, "level": "warn"})

    if result.canonical:
        score += WEIGHTS["canonical"]
        findings.append({"code": "seo_canonical_ok", "level": "ok"})
    else:
        findings.append({"code": "seo_canonical_missing", "level": "warn"})

    if result.hreflangs:
        score += WEIGHTS["hreflang"]
        findings.append({"code": "seo_hreflang_ok", "level": "ok"})
    else:
        findings.append({"code": "seo_hreflang_missing", "level": "warn"})

    if result.schema_types:
        score += WEIGHTS["schema"]
        findings.append({"code": "seo_schema_ok", "level": "ok"})
    elif result.schema_blocks:
        findings.append({"code": "seo_schema_invalid", "level": "bad"})
    else:
        findings.append({"code": "seo_schema_missing", "level": "warn"})

    if result.noindex:
        findings.append({"code": "seo_noindex", "level": "bad"})
    else:
        score += WEIGHTS["indexable"]
        findings.append({"code": "seo_indexable_ok", "level": "ok"})

    result.score = score
    result.findings = findings


def parse_seo_html(
    html: str,
    url: str,
    final_url: str | None = None,
    status_code: int | None = None,
    x_robots_tag: str | None = None,
) -> SeoResult:
    """Parse raw HTML into a scored SeoResult (no network access)."""
    parser = _SeoParser()
    parser.feed(html)
    parser.close()

    result = SeoResult(url=url, final_url=final_url, status_code=status_code)
    title = " ".join("".join(parser.title_parts).split())
    result.title = title or None
    result.meta_description = parser.meta_description
    result.canonical = parser.canonical
    result.hreflangs = parser.hreflangs
    result.robots_meta = parser.robots_meta
    result.x_robots_tag = x_robots_tag

    directives = " ".join(
        part for part in (result.robots_meta, result.x_robots_tag) if part
    ).lower()
    result.noindex = "noindex" in directives

    result.schema_blocks = len(parser.jsonld_blocks)
    for block in parser.jsonld_blocks:
        try:
            data = json.loads(block)
        except (ValueError, TypeError):
            result.schema_invalid += 1
            continue
        _collect_schema_types(data, result.schema_types)

    _score_and_findings(result)
    return result


def check_seo(url: str, timeout: float = 15.0) -> SeoResult:
    """Fetch a page with urllib and run the SEO checks on it."""
    if "://" not in url:
        url = "https://" + url
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(1024 * 1024)
            charset = resp.headers.get_content_charset() or "utf-8"
            html = raw.decode(charset, errors="replace")
            return parse_seo_html(
                html,
                url,
                final_url=resp.geturl(),
                status_code=resp.status,
                x_robots_tag=resp.headers.get("X-Robots-Tag"),
            )
    except urllib.error.HTTPError as exc:
        # An error page can still be parsed, but flag the status clearly.
        raw = exc.read(1024 * 1024) if exc.fp else b""
        charset = exc.headers.get_content_charset() if exc.headers else None
        html = raw.decode(charset or "utf-8", errors="replace")
        result = parse_seo_html(
            html,
            url,
            final_url=exc.geturl() or url,
            status_code=exc.code,
            x_robots_tag=exc.headers.get("X-Robots-Tag") if exc.headers else None,
        )
        result.error = f"HTTP {exc.code}"
        return result
    except Exception as exc:  # DNS, TLS, timeout, refused...
        return SeoResult(url=url, error=f"{type(exc).__name__}: {exc}")
