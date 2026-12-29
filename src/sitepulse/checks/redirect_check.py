"""Redirect-chain check: follow a URL hop by hop instead of letting the
HTTP client hide the chain.

A long chain slows every visit and dilutes SEO; a loop makes the page
unreachable; an https -> http hop silently drops encryption; and a
temporary (302/307) redirect where a permanent (301/308) one belongs
keeps search engines indexing the old address. This check reports each
hop with its status and timing and flags those problems.
"""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlparse

from .http_check import USER_AGENT

REDIRECT_STATUSES = {301, 302, 303, 307, 308}
PERMANENT_STATUSES = {301, 308}


@dataclass
class RedirectHop:
    url: str
    status_code: int | None = None
    location: str | None = None  # absolute next URL, when redirecting
    response_ms: float | None = None
    error: str | None = None

    @property
    def is_redirect(self) -> bool:
        return self.status_code in REDIRECT_STATUSES and bool(self.location)

    @property
    def is_permanent(self) -> bool:
        return self.status_code in PERMANENT_STATUSES


@dataclass
class RedirectsResult:
    url: str
    ok: bool = False
    hops: list[RedirectHop] = field(default_factory=list)
    final_url: str | None = None
    final_status: int | None = None
    redirect_count: int = 0
    permanent_count: int = 0
    temporary_count: int = 0
    loop_detected: bool = False
    too_many_redirects: bool = False
    downgrade_detected: bool = False  # an https hop led to http
    total_ms: float | None = None
    error: str | None = None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse to follow redirects so each hop can be recorded."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _open_no_redirect(req: urllib.request.Request, timeout: float):
    host = (urlparse(req.full_url).hostname or "").lower()
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".localhost"):
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _NoRedirect()
        )
    else:
        opener = urllib.request.build_opener(_NoRedirect())
    return opener.open(req, timeout=timeout)


def check_redirects(
    url: str, timeout: float = 15.0, max_hops: int = 10
) -> RedirectsResult:
    """Walk the redirect chain starting at ``url``.

    ``max_hops`` bounds the number of redirects followed. The result is
    ``ok`` only when the chain ends in a 2xx/3xx-without-Location (or any
    status below 400) with no loop, no overflow and no https downgrade.
    """
    if max_hops < 0:
        raise ValueError("max_hops must be at least 0")
    if "://" not in url:
        url = "https://" + url
    result = RedirectsResult(url=url)
    current = url
    visited: list[str] = []
    started = time.perf_counter()

    while True:
        if current in visited:
            result.loop_detected = True
            result.final_url = current
            break
        visited.append(current)
        hop = RedirectHop(url=current)
        hop_start = time.perf_counter()
        req = urllib.request.Request(
            current, method="GET", headers={"User-Agent": USER_AGENT}
        )
        try:
            with _open_no_redirect(req, timeout) as resp:
                hop.status_code = resp.status
                location = resp.headers.get("Location")
                resp.read(1024)
        except urllib.error.HTTPError as exc:
            # With redirects disabled, 3xx responses arrive here too.
            hop.status_code = exc.code
            location = exc.headers.get("Location") if exc.headers else None
        except Exception as exc:  # DNS, TLS, timeout, refused...
            hop.error = f"{type(exc).__name__}: {exc}"
            hop.response_ms = round((time.perf_counter() - hop_start) * 1000, 1)
            result.hops.append(hop)
            result.error = hop.error
            result.final_url = current
            break
        hop.response_ms = round((time.perf_counter() - hop_start) * 1000, 1)
        if hop.status_code in REDIRECT_STATUSES and location:
            hop.location = urljoin(current, location)
        result.hops.append(hop)
        result.final_url = current
        result.final_status = hop.status_code

        if not hop.is_redirect:
            break
        result.redirect_count += 1
        if hop.is_permanent:
            result.permanent_count += 1
        else:
            result.temporary_count += 1
        if (
            urlparse(current).scheme.lower() == "https"
            and urlparse(hop.location).scheme.lower() == "http"
        ):
            result.downgrade_detected = True
        if result.redirect_count > max_hops:
            result.too_many_redirects = True
            result.final_url = hop.location
            break
        current = hop.location

    result.total_ms = round((time.perf_counter() - started) * 1000, 1)
    result.ok = (
        result.error is None
        and not result.loop_detected
        and not result.too_many_redirects
        and not result.downgrade_detected
        and result.final_status is not None
        and result.final_status < 400
    )
    return result
