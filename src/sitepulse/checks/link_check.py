"""Broken-link check: fetch a page, collect its <a href> links, and
verify each one answers. Internal and external links are reported
separately, since a broken internal link is the site owner's own bug
while an external one may just be someone else's outage.
"""

from __future__ import annotations

import urllib.error
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin, urlparse

from .http_check import USER_AGENT, _open

_SKIP_SCHEMES = {"mailto", "tel", "javascript", "data", "sms", "ftp"}


@dataclass
class LinkResult:
    url: str
    internal: bool
    ok: bool = False
    status_code: int | None = None
    error: str | None = None


@dataclass
class LinksResult:
    url: str
    ok: bool = False
    final_url: str | None = None
    status_code: int | None = None
    total_found: int = 0
    checked: int = 0
    truncated: bool = False
    links: list[LinkResult] = field(default_factory=list)
    error: str | None = None

    @property
    def broken(self) -> list[LinkResult]:
        return [link for link in self.links if not link.ok]

    @property
    def broken_internal(self) -> list[LinkResult]:
        return [link for link in self.broken if link.internal]


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        for name, value in attrs:
            if name == "href" and value:
                self.hrefs.append(value.strip())


def extract_links(html: str, base_url: str) -> list[str]:
    """Absolute http(s) link targets of a page, de-duplicated in order.

    Fragments are stripped (``/page#top`` and ``/page`` are one check),
    and non-web schemes (mailto:, tel:, javascript:, ...) are skipped.
    """
    parser = _LinkParser()
    parser.feed(html)
    seen: list[str] = []
    for href in parser.hrefs:
        if not href or href.startswith("#"):
            continue
        if urlparse(href).scheme.lower() in _SKIP_SCHEMES:
            continue
        absolute, _fragment = urldefrag(urljoin(base_url, href))
        if urlparse(absolute).scheme.lower() not in {"http", "https"}:
            continue
        if absolute not in seen:
            seen.append(absolute)
    return seen


def _probe(url: str, timeout: float) -> tuple[int | None, str | None]:
    """HEAD first; some servers refuse HEAD, so fall back to a tiny GET."""
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(
            url, method=method, headers={"User-Agent": USER_AGENT}
        )
        try:
            with _open(req, timeout) as resp:
                if method == "GET":
                    resp.read(1024)
                return resp.status, None
        except urllib.error.HTTPError as exc:
            if method == "HEAD" and exc.code in {405, 501}:
                continue
            return exc.code, None
        except Exception as exc:  # DNS, TLS, timeout, refused...
            if method == "HEAD":
                continue
            return None, f"{type(exc).__name__}: {exc}"
    return None, "unreachable"


def check_links(
    url: str,
    timeout: float = 15.0,
    limit: int = 100,
    internal_only: bool = False,
) -> LinksResult:
    if "://" not in url:
        url = "https://" + url
    result = LinksResult(url=url)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with _open(req, timeout) as resp:
            result.status_code = resp.status
            result.final_url = resp.geturl()
            charset = resp.headers.get_content_charset() or "utf-8"
            html = resp.read(2 * 1024 * 1024).decode(charset, errors="replace")
    except urllib.error.HTTPError as exc:
        result.status_code = exc.code
        result.final_url = exc.geturl() or url
        result.error = f"HTTP {exc.code}"
        return result
    except Exception as exc:
        result.error = f"{type(exc).__name__}: {exc}"
        return result

    page_host = (urlparse(result.final_url).hostname or "").lower()
    targets = extract_links(html, result.final_url)
    if internal_only:
        targets = [
            t for t in targets
            if (urlparse(t).hostname or "").lower() == page_host
        ]
    result.total_found = len(targets)
    if limit is not None and len(targets) > limit:
        result.truncated = True
        targets = targets[:limit]

    for target in targets:
        status, error = _probe(target, timeout)
        result.links.append(
            LinkResult(
                url=target,
                internal=(urlparse(target).hostname or "").lower() == page_host,
                ok=status is not None and 200 <= status < 400,
                status_code=status,
                error=error,
            )
        )
    result.checked = len(result.links)
    result.ok = not result.broken
    return result
