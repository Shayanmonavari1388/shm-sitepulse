"""Human-readable report in Persian (RTL) or English."""

from __future__ import annotations

from .checks.content_check import KeywordResult
from .checks.dns_check import DnsResult
from .checks.redirect_check import RedirectsResult
from .checks.http_check import HttpResult
from .checks.link_check import LinksResult
from .checks.seo_check import SeoResult
from .checks.ssl_check import SslResult
from .i18n import t

_LEVEL_MARKS = {"ok": "✅", "warn": "⚠️", "bad": "❌"}


def format_seo_report(seo: SeoResult, lang: str = "fa") -> str:
    """Human-readable SEO report with score and translated findings."""
    lines = [f"🔎 {t(lang, 'seo_title')}: {seo.final_url or seo.url}"]
    if seo.error and seo.status_code is None:
        lines.append(f"❌ {t(lang, 'error')}: {seo.error}")
        return "\n".join(lines)
    if seo.error:
        lines.append(f"⚠️ {t(lang, 'error')}: {seo.error}")
    lines.append(f"{t(lang, 'seo_score')}: {seo.score}/100")
    if seo.title:
        lines.append(
            f"{t(lang, 'seo_page_title')} ({seo.title_length} {t(lang, 'seo_chars')}): {seo.title}"
        )
    else:
        lines.append(f"{t(lang, 'seo_page_title')}: {t(lang, 'seo_not_set')}")
    if seo.meta_description:
        lines.append(
            f"{t(lang, 'seo_meta_description')} "
            f"({seo.description_length} {t(lang, 'seo_chars')}): {seo.meta_description}"
        )
    else:
        lines.append(f"{t(lang, 'seo_meta_description')}: {t(lang, 'seo_not_set')}")
    lines.append(
        f"{t(lang, 'seo_canonical')}: {seo.canonical or t(lang, 'seo_not_set')}"
    )
    if seo.hreflangs:
        langs = ", ".join(item["lang"] for item in seo.hreflangs)
        lines.append(f"{t(lang, 'seo_hreflang')}: {langs}")
    else:
        lines.append(f"{t(lang, 'seo_hreflang')}: {t(lang, 'seo_not_set')}")
    if seo.schema_types:
        lines.append(f"{t(lang, 'seo_schema')}: {', '.join(seo.schema_types)}")
    else:
        lines.append(f"{t(lang, 'seo_schema')}: {t(lang, 'seo_not_set')}")
    robots = seo.robots_meta or seo.x_robots_tag
    if robots:
        lines.append(f"{t(lang, 'seo_robots_meta')}: {robots}")
    for finding in seo.findings:
        mark = _LEVEL_MARKS.get(finding["level"], "•")
        lines.append(f"{mark} {t(lang, finding['code'])}")
    return "\n".join(lines)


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


# --- Summary report for a multi-site run -----------------------------------

SSL_WARN_DAYS = 14


def _is_healthy(http: HttpResult, ssl_result: SslResult | None) -> bool:
    return (
        http.ok
        and not http.head_mismatch
        and (ssl_result is None or ssl_result.ok or ssl_result.error == "not-https")
    )


def summarize(results: list[tuple[str, HttpResult, SslResult | None]]) -> dict:
    """Aggregate stats for a list of (label, http, ssl) check results."""
    total = len(results)
    healthy = sum(1 for _label, http, ssl_r in results if _is_healthy(http, ssl_r))
    times = [http.response_ms for _l, http, _s in results if http.response_ms is not None]
    slowest = None
    if times:
        label, http, _s = max(
            (r for r in results if r[1].response_ms is not None),
            key=lambda r: r[1].response_ms,
        )
        slowest = {"label": label, "url": http.url, "response_ms": http.response_ms}
    ssl_warnings = [
        {"label": label, "url": http.url, "days_left": ssl_r.days_left}
        for label, http, ssl_r in results
        if ssl_r is not None
        and ssl_r.days_left is not None
        and ssl_r.days_left <= SSL_WARN_DAYS
    ]
    return {
        "total": total,
        "healthy": healthy,
        "problems": total - healthy,
        "avg_response_ms": round(sum(times) / len(times), 1) if times else None,
        "slowest": slowest,
        "ssl_warnings": ssl_warnings,
    }


def format_summary(
    results: list[tuple[str, HttpResult, SslResult | None]], lang: str = "fa"
) -> str:
    """One line per site plus totals, average speed and SSL warnings."""
    stats = summarize(results)
    lines = [f"📋 {t(lang, 'summary_title')} ({stats['total']})"]
    for label, http, ssl_result in results:
        mark = "✅" if _is_healthy(http, ssl_result) else "❌"
        if http.error:
            lines.append(f"{mark} {label} — {http.url} — {t(lang, 'error')}: {http.error}")
            continue
        ssl_part = ""
        if ssl_result is not None and ssl_result.days_left is not None:
            ssl_part = f"  SSL {ssl_result.days_left}{t(lang, 'days_short')}"
        lines.append(
            f"{mark} {label} — HTTP {http.status_code}"
            f"  {http.response_ms}{t(lang, 'ms')}"
            f"  {t(lang, 'security_short')} {http.security_score}/100{ssl_part}"
            f"  {http.url}"
        )
    lines.append(
        f"{t(lang, 'summary_healthy')}: {stats['healthy']}/{stats['total']}"
        f"  ·  {t(lang, 'summary_problems')}: {stats['problems']}"
    )
    if stats["avg_response_ms"] is not None:
        lines.append(
            f"{t(lang, 'summary_avg')}: {stats['avg_response_ms']} {t(lang, 'ms')}"
            f"  ·  {t(lang, 'summary_slowest')}: {stats['slowest']['label']}"
            f" ({stats['slowest']['response_ms']} {t(lang, 'ms')})"
        )
    for warning in stats["ssl_warnings"]:
        lines.append(
            f"⚠️ {t(lang, 'summary_ssl_warn')}: {warning['label']}"
            f" — {warning['days_left']} {t(lang, 'ssl_days_left')}"
        )
    return "\n".join(lines)


# --- DNS and broken-link reports -------------------------------------------


def format_dns_report(dns: DnsResult, lang: str = "fa") -> str:
    lines = [f"🧭 {t(lang, 'dns_title')}: {dns.host}"]
    if dns.error and not dns.addresses:
        lines.append(f"❌ {t(lang, 'error')}: {dns.error}")
    if dns.addresses:
        lines.append(f"{t(lang, 'dns_addresses')}: {', '.join(dns.addresses)}")
    elif not dns.error:
        lines.append(t(lang, "dns_none"))
    if dns.resolve_ms is not None:
        lines.append(f"{t(lang, 'dns_resolve_ms')}: {dns.resolve_ms} {t(lang, 'ms')}")
    if dns.expected_ip is not None:
        lines.append(f"{t(lang, 'dns_expected')}: {dns.expected_ip}")
        lines.append(
            t(lang, "dns_expected_present" if dns.expected_present
              else "dns_expected_missing")
        )
    lines.append(t(lang, "overall_ok" if dns.ok else "overall_bad"))
    return "\n".join(lines)


def format_links_report(links: LinksResult, lang: str = "fa") -> str:
    lines = [f"🔗 {t(lang, 'links_title')}: {links.final_url or links.url}"]
    if links.error:
        lines.append(f"❌ {t(lang, 'error')}: {links.error}")
        lines.append(t(lang, "overall_bad"))
        return "\n".join(lines)
    broken = links.broken
    lines.append(
        f"{t(lang, 'links_checked')}: {links.checked}/{links.total_found}"
        f"  ·  {t(lang, 'links_broken')}: {len(broken)}"
        f" ({len(links.broken_internal)} {t(lang, 'links_internal')})"
    )
    if links.truncated:
        lines.append(f"⚠️ {t(lang, 'links_truncated')}")
    for link in broken:
        kind = t(lang, "links_internal" if link.internal else "links_external")
        detail = f"HTTP {link.status_code}" if link.status_code else link.error
        lines.append(f"❌ [{kind}] {link.url} — {detail}")
    if not broken:
        lines.append(t(lang, "links_all_ok"))
    lines.append(t(lang, "overall_ok" if links.ok else "overall_bad"))
    return "\n".join(lines)


# --- Redirect-chain and keyword/content reports ----------------------------


def format_redirects_report(result: RedirectsResult, lang: str = "fa") -> str:
    lines = [f"↪️ {t(lang, 'redirects_title')}: {result.url}"]
    for index, hop in enumerate(result.hops, start=1):
        detail = f"HTTP {hop.status_code}" if hop.status_code else hop.error
        line = f"{index}. {detail}  {hop.url}"
        if hop.response_ms is not None:
            line += f"  ({hop.response_ms} {t(lang, 'ms')})"
        lines.append(line)
        if hop.location:
            lines.append(f"   → {hop.location}")
    if result.redirect_count == 0 and not result.error:
        lines.append(t(lang, "redirects_none"))
    else:
        lines.append(
            f"{t(lang, 'redirects_count')}: {result.redirect_count}"
            f"  ·  {t(lang, 'redirects_permanent')}: {result.permanent_count}"
            f"  ·  {t(lang, 'redirects_temporary')}: {result.temporary_count}"
        )
    if result.final_url and result.final_url != result.url:
        lines.append(f"{t(lang, 'final_url')}: {result.final_url}")
    if result.loop_detected:
        lines.append(t(lang, "redirects_loop"))
    if result.too_many_redirects:
        lines.append(t(lang, "redirects_too_many"))
    if result.downgrade_detected:
        lines.append(t(lang, "redirects_downgrade"))
    if result.temporary_count and result.ok:
        lines.append(t(lang, "redirects_temporary_warn"))
    if result.error:
        lines.append(f"❌ {t(lang, 'error')}: {result.error}")
    lines.append(t(lang, "overall_ok" if result.ok else "overall_bad"))
    return "\n".join(lines)


def format_keyword_report(result: KeywordResult, lang: str = "fa") -> str:
    lines = [f"🔑 {t(lang, 'keyword_title')}: {result.final_url or result.url}"]
    if result.error:
        lines.append(f"❌ {t(lang, 'error')}: {result.error}")
        lines.append(t(lang, "overall_bad"))
        return "\n".join(lines)
    lines.append(
        f"{t(lang, 'status')}: {result.status_code}"
        f"  ·  {result.response_ms} {t(lang, 'ms')}"
    )
    for match in result.required:
        if match.found:
            lines.append(
                f"✅ {t(lang, 'keyword_required')}: «{match.keyword}»"
                f" — {t(lang, 'keyword_found')} ({match.count} {t(lang, 'keyword_times')})"
            )
        else:
            lines.append(
                f"❌ {t(lang, 'keyword_required')}: «{match.keyword}»"
                f" — {t(lang, 'keyword_missing')}"
            )
    for match in result.forbidden:
        if match.found:
            lines.append(
                f"❌ {t(lang, 'keyword_forbidden')}: «{match.keyword}»"
                f" — {t(lang, 'keyword_present_bad')}"
                f" ({match.count} {t(lang, 'keyword_times')})"
            )
        else:
            lines.append(
                f"✅ {t(lang, 'keyword_forbidden')}: «{match.keyword}»"
                f" — {t(lang, 'keyword_absent_ok')}"
            )
    lines.append(t(lang, "overall_ok" if result.ok else "overall_bad"))
    return "\n".join(lines)
