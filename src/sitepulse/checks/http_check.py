"""HTTP checks: status (GET + HEAD), response time, security headers,
robots.txt and sitemap.xml presence."""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import urlparse

USER_AGENT = "ShM-SitePulse/0.1 (+https://github.com/shayanmonavari1388)"

SECURITY_HEADERS = [
    "Strict-Transport-Security",
    "Content-Security-Policy",
    "X-Frame-Options",
    "X-Content-Type-Options",
    "Referrer-Policy",
    "Permissions-Policy",
]


@dataclass
class HttpResult:
    url: str
    ok: bool = False
    status_code: int | None = None
    head_status: int | None = None
    final_url: str | None = None
    response_ms: float | None = None
    headers: dict[str, str] = field(default_factory=dict)
    missing_security_headers: list[str] = field(default_factory=list)
    security_score: int = 0  # 0..100
    robots_ok: bool = False
    sitemap_ok: bool = False
    error: str | None = None

    @property
    def head_mismatch(self) -> bool:
        return (
            self.status_code is not None
            and self.head_status is not None
            and self.status_code != self.head_status
        )


def _open(req: urllib.request.Request, timeout: float):
    """Open a request, bypassing any proxy for loopback hosts.

    Windows system proxy settings (and some CI environments) otherwise
    route http://127.0.0.1 checks through a proxy that cannot reach them.
    """
    host = (urlparse(req.full_url).hostname or "").lower()
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".localhost"):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        return opener.open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)


def _request(url: str, method: str, timeout: float) -> tuple[int, str, dict[str, str], bytes]:
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
    try:
        with _open(req, timeout) as resp:
            body = resp.read(65536) if method == "GET" else b""
            return resp.status, resp.geturl(), dict(resp.headers.items()), body
    except urllib.error.HTTPError as exc:
        return exc.code, exc.geturl() or url, dict(exc.headers.items()) if exc.headers else {}, b""


def score_security_headers(headers: dict[str, str]) -> tuple[int, list[str]]:
    """Return (score 0..100, missing header names). Case-insensitive."""
    lower = {k.lower(): v for k, v in headers.items()}
    missing: list[str] = []
    for name in SECURITY_HEADERS:
        if name == "X-Frame-Options":
            # CSP frame-ancestors is an accepted modern replacement.
            csp = lower.get("content-security-policy", "")
            if name.lower() not in lower and "frame-ancestors" not in csp:
                missing.append(name)
            continue
        if name.lower() not in lower:
            missing.append(name)
    present = len(SECURITY_HEADERS) - len(missing)
    score = round(present / len(SECURITY_HEADERS) * 100)
    return score, missing


def _origin(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"


def check_http(url: str, timeout: float = 15.0) -> HttpResult:
    if "://" not in url:
        url = "https://" + url
    result = HttpResult(url=url)
    start = time.perf_counter()
    try:
        status, final_url, headers, _body = _request(url, "GET", timeout)
        result.response_ms = round((time.perf_counter() - start) * 1000, 1)
        result.status_code = status
        result.final_url = final_url
        result.headers = headers
        result.ok = 200 <= status < 400
    except Exception as exc:  # DNS, TLS, timeout, refused...
        result.response_ms = round((time.perf_counter() - start) * 1000, 1)
        result.error = f"{type(exc).__name__}: {exc}"
        return result

    result.security_score, result.missing_security_headers = score_security_headers(headers)

    # HEAD must agree with GET; a 404 on HEAD while GET is 200 breaks
    # validators, crawlers and link previews.
    try:
        head_status, _f, _h, _b = _request(url, "HEAD", timeout)
        result.head_status = head_status
    except Exception:
        result.head_status = None

    origin = _origin(result.final_url or url)
    try:
        robots_status, _f, _h, _b = _request(origin + "/robots.txt", "GET", timeout)
        result.robots_ok = robots_status == 200
    except Exception:
        result.robots_ok = False
    try:
        sitemap_status, _f, _h, body = _request(origin + "/sitemap.xml", "GET", timeout)
        result.sitemap_ok = sitemap_status == 200 and (
            b"<urlset" in body or b"<sitemapindex" in body
        )
    except Exception:
        result.sitemap_ok = False

    return result
