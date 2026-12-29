"""Keyword / content check: is the page really serving what it should?

A site can answer HTTP 200 while showing a maintenance page, a parked
domain, a defaced homepage or an error template from the CMS. Asserting
that expected text is present (and forbidden text such as "under
maintenance" is absent) catches those cases that a status check misses.
"""

from __future__ import annotations

import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .http_check import USER_AGENT, _open

MAX_BODY_BYTES = 2 * 1024 * 1024


@dataclass
class KeywordMatch:
    keyword: str
    found: bool = False
    count: int = 0


@dataclass
class KeywordResult:
    url: str
    ok: bool = False
    final_url: str | None = None
    status_code: int | None = None
    response_ms: float | None = None
    body_bytes: int = 0
    ignore_case: bool = False
    required: list[KeywordMatch] = field(default_factory=list)
    forbidden: list[KeywordMatch] = field(default_factory=list)
    error: str | None = None

    @property
    def missing(self) -> list[str]:
        return [m.keyword for m in self.required if not m.found]

    @property
    def present_forbidden(self) -> list[str]:
        return [m.keyword for m in self.forbidden if m.found]


def _clean(keywords: list[str] | None) -> list[str]:
    cleaned: list[str] = []
    for keyword in keywords or []:
        keyword = keyword.strip()
        if not keyword:
            raise ValueError("keyword must not be empty")
        if keyword not in cleaned:
            cleaned.append(keyword)
    return cleaned


def check_keywords(
    url: str,
    contains: list[str] | None = None,
    not_contains: list[str] | None = None,
    ignore_case: bool = False,
    timeout: float = 15.0,
) -> KeywordResult:
    """Fetch ``url`` and assert required/forbidden text in the body.

    At least one of ``contains`` / ``not_contains`` is required. The
    result is ``ok`` only on a status below 400 with every required
    keyword present and no forbidden keyword present.
    """
    required_words = _clean(contains)
    forbidden_words = _clean(not_contains)
    if not required_words and not forbidden_words:
        raise ValueError("give at least one --contains or --not-contains keyword")
    if "://" not in url:
        url = "https://" + url
    result = KeywordResult(url=url, ignore_case=ignore_case)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    start = time.perf_counter()
    try:
        with _open(req, timeout) as resp:
            result.status_code = resp.status
            result.final_url = resp.geturl()
            charset = resp.headers.get_content_charset() or "utf-8"
            raw = resp.read(MAX_BODY_BYTES)
    except urllib.error.HTTPError as exc:
        result.status_code = exc.code
        result.final_url = exc.geturl() or url
        charset = (
            exc.headers.get_content_charset() if exc.headers else None
        ) or "utf-8"
        try:
            raw = exc.read(MAX_BODY_BYTES)
        except Exception:
            raw = b""
    except Exception as exc:  # DNS, TLS, timeout, refused...
        result.response_ms = round((time.perf_counter() - start) * 1000, 1)
        result.error = f"{type(exc).__name__}: {exc}"
        result.required = [KeywordMatch(k) for k in required_words]
        result.forbidden = [KeywordMatch(k) for k in forbidden_words]
        return result
    result.response_ms = round((time.perf_counter() - start) * 1000, 1)
    result.body_bytes = len(raw)
    body = raw.decode(charset, errors="replace")
    haystack = body.casefold() if ignore_case else body

    def match(keyword: str) -> KeywordMatch:
        needle = keyword.casefold() if ignore_case else keyword
        count = haystack.count(needle)
        return KeywordMatch(keyword=keyword, found=count > 0, count=count)

    result.required = [match(k) for k in required_words]
    result.forbidden = [match(k) for k in forbidden_words]
    result.ok = (
        result.status_code is not None
        and result.status_code < 400
        and not result.missing
        and not result.present_forbidden
    )
    return result
