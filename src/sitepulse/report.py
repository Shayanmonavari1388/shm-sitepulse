"""Human-readable report in Persian (RTL) or English."""

from __future__ import annotations

from .checks.http_check import HttpResult
from .checks.ssl_check import SslResult
from .i18n import t


def format_report(http: HttpResult, ssl_result: SslResult | None, lang: str = "fa") -> str:
    lines = [f"🩺 {t(lang, 'title')}: {http.url}"]
    if http.error:
        lines.append(f"❌ {t(lang, 'error')}: {http.error}")
        lines.append(t(lang, "overall_bad"))
        return "\n".join(lines)

    lines.append(f"{t(lang, 'status')}: {http.status_code}")
    lines.append(f"{t(lang, 'head_status')}: {http.head_status}")
    if http.head_mismatch:
        lines.append(t(lang, "head_mismatch"))
    if http.final_url and http.final_url != http.url:
        lines.append(f"{t(lang, 'final_url')}: {http.final_url}")
    lines.append(f"{t(lang, 'response_ms')}: {http.response_ms} {t(lang, 'ms')}")
    lines.append(f"{t(lang, 'security_score')}: {http.security_score}/100")
    if http.missing_security_headers:
        lines.append(
            f"{t(lang, 'missing_headers')}: {', '.join(http.missing_security_headers)}"
        )
    else:
        lines.append(f"{t(lang, 'missing_headers')}: {t(lang, 'none_missing')}")
    lines.append(f"{t(lang, 'robots')}: {t(lang, 'present' if http.robots_ok else 'missing')}")
    lines.append(f"{t(lang, 'sitemap')}: {t(lang, 'present' if http.sitemap_ok else 'missing')}")

    if ssl_result is not None:
        if ssl_result.error == "not-https":
            lines.append(f"{t(lang, 'ssl')}: {t(lang, 'ssl_not_https')}")
        elif ssl_result.error:
            lines.append(f"{t(lang, 'ssl')}: ❌ {ssl_result.error}")
        else:
            lines.append(
                f"{t(lang, 'ssl')}: {ssl_result.days_left} {t(lang, 'ssl_days_left')}"
                f" ({ssl_result.expires_at})"
            )
            lines.append(f"{t(lang, 'ssl_issuer')}: {ssl_result.issuer}")
            lines.append(f"{t(lang, 'tls_version')}: {ssl_result.tls_version}")

    healthy = http.ok and not http.head_mismatch and (
        ssl_result is None or ssl_result.ok or ssl_result.error == "not-https"
    )
    lines.append(t(lang, "overall_ok" if healthy else "overall_bad"))
    return "\n".join(lines)
