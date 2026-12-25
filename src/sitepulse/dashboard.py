"""Static RTL web dashboard generated from the SQLite check history.

One self-contained HTML file: inline CSS and inline SVG charts, no
external assets and no JavaScript, so it opens anywhere offline.
"""

from __future__ import annotations

import html
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from .db import Database
from .i18n import is_rtl, t

BRAND = "#14b8a6"
DANGER = "#f87171"

_CSS = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body {
  margin: 0; background: #10151c; color: #e6edf3;
  font-family: system-ui, -apple-system, "Segoe UI", Tahoma, Arial, sans-serif;
  line-height: 1.7;
}
.wrap { max-width: 1080px; margin: 0 auto; padding: 32px 20px 48px; }
header { display: flex; align-items: center; gap: 14px; margin-bottom: 6px; }
header .mark {
  width: 44px; height: 44px; border: 1px solid #232d3a; border-radius: 10px;
  background: #171e27; display: flex; align-items: center; justify-content: center;
  flex: none;
}
h1 { font-size: 24px; margin: 0; font-weight: 700; letter-spacing: -.2px; }
.subtitle { color: #8b98a9; margin: 0 0 4px; font-size: 14px; }
.generated { color: #5d6b7d; font-size: 12.5px; margin-bottom: 24px; }
.summary { display: flex; gap: 14px; flex-wrap: wrap; margin-bottom: 22px; }
.stat {
  background: #171e27; border: 1px solid #232d3a; border-radius: 12px;
  padding: 14px 20px; min-width: 170px; flex: 1;
}
.stat .value { font-size: 26px; font-weight: 700; color: #14b8a6; line-height: 1.3; }
.stat .label { color: #8b98a9; font-size: 13px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(460px, 1fr)); gap: 16px; }
@media (max-width: 560px) { .grid { grid-template-columns: 1fr; } }
.card {
  background: #171e27; border: 1px solid #232d3a; border-radius: 12px;
  padding: 18px 20px 14px;
}
.card-head { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
.dot { width: 10px; height: 10px; border-radius: 50%; flex: none; }
.dot.ok { background: #14b8a6; }
.dot.bad { background: #f87171; }
.site-name { font-weight: 700; font-size: 16px; word-break: break-all; }
.site-url { color: #8b98a9; font-size: 12.5px; direction: ltr; text-align: start; word-break: break-all; }
.badge {
  margin-inline-start: auto; font-size: 12px; padding: 2px 10px;
  border-radius: 999px; border: 1px solid #232d3a; color: #8b98a9; flex: none;
}
.badge.ok { color: #14b8a6; border-color: #134e45; }
.badge.bad { color: #f87171; border-color: #5b2a2a; }
.metrics { display: flex; gap: 22px; flex-wrap: wrap; margin-bottom: 8px; }
.metric .value { font-size: 19px; font-weight: 700; }
.metric .label { color: #8b98a9; font-size: 12px; }
.chart-title { color: #8b98a9; font-size: 12px; margin-top: 10px; }
svg.chart { width: 100%; height: auto; display: block; }
.meta { color: #5d6b7d; font-size: 12.5px; margin-top: 8px; }
.empty {
  background: #171e27; border: 1px dashed #2b3646; border-radius: 12px;
  padding: 28px; text-align: center; color: #8b98a9;
}
.empty code {
  direction: ltr; display: inline-block; background: #10151c;
  border: 1px solid #232d3a; border-radius: 8px; padding: 4px 12px; margin-top: 8px;
  color: #e6edf3; font-size: 13px;
}
footer { color: #5d6b7d; font-size: 12.5px; text-align: center; margin-top: 32px; }
.num { direction: ltr; unicode-bidi: embed; }
"""


def _fmt_ms(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value:,.0f}" if float(value).is_integer() else f"{value:,.1f}"


def _chart_svg(series: list[dict], lang: str) -> str:
    """Inline SVG line chart of response times; failed checks get red dots."""
    width, height, pad = 560, 140, 10
    values = [point["response_ms"] for point in series]
    if not values:
        return ""
    low, high = min(values), max(values)
    span = (high - low) or 1.0
    low -= span * 0.15
    high += span * 0.15

    def x_at(index: int) -> float:
        if len(values) == 1:
            return width / 2
        return pad + index * (width - 2 * pad) / (len(values) - 1)

    def y_at(value: float) -> float:
        return height - pad - (value - low) / (high - low) * (height - 2 * pad)

    points = [(x_at(i), y_at(v)) for i, v in enumerate(values)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    area = (
        f"{points[0][0]:.1f},{height - pad} " + line
        + f" {points[-1][0]:.1f},{height - pad}"
    )
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{DANGER}"/>'
        for (x, y), point in zip(points, series)
        if not point["ok"]
    )
    last_x, last_y = points[-1]
    return (
        f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{html.escape(t(lang, "dashboard_chart"))}">'
        f'<polygon points="{area}" fill="{BRAND}" fill-opacity="0.12"/>'
        f'<polyline points="{line}" fill="none" stroke="{BRAND}" '
        f'stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'
        f"{dots}"
        f'<circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="3.5" fill="{BRAND}"/>'
        f'<text x="{pad}" y="14" fill="#8b98a9" font-size="11" '
        f'direction="ltr">{_fmt_ms(max(values))} ms</text>'
        f'<text x="{pad}" y="{height - 2}" fill="#8b98a9" font-size="11" '
        f'direction="ltr">{_fmt_ms(min(values))} ms</text>'
        "</svg>"
    )


def _site_card(site: dict, lang: str) -> str:
    url = html.escape(site["url"])
    host = html.escape(urlparse(site["url"]).netloc or site["url"])
    status_class = "ok" if site["last_ok"] else "bad"
    status_text = t(lang, "dashboard_status_ok" if site["last_ok"] else "dashboard_status_bad")
    last_checked = html.escape(str(site["last_checked_at"])[:19].replace("T", " "))
    chart = _chart_svg(site["series"], lang)
    chart_block = (
        f'<div class="chart-title">{html.escape(t(lang, "dashboard_chart"))}</div>{chart}'
        if chart
        else ""
    )
    return f"""<section class="card">
  <div class="card-head">
    <span class="dot {status_class}"></span>
    <div>
      <div class="site-name">{host}</div>
      <div class="site-url">{url}</div>
    </div>
    <span class="badge {status_class}">{html.escape(status_text)}</span>
  </div>
  <div class="metrics">
    <div class="metric"><div class="value num">{site["uptime_percent"]:.2f}%</div>
      <div class="label">{html.escape(t(lang, "dashboard_uptime"))}</div></div>
    <div class="metric"><div class="value num">{_fmt_ms(site["avg_response_ms"])} ms</div>
      <div class="label">{html.escape(t(lang, "dashboard_avg_response"))}</div></div>
    <div class="metric"><div class="value num">{_fmt_ms(site["last_response_ms"])} ms</div>
      <div class="label">{html.escape(t(lang, "dashboard_last_response"))}</div></div>
    <div class="metric"><div class="value num">{site["total_checks"]}</div>
      <div class="label">{html.escape(t(lang, "dashboard_checks"))}</div></div>
  </div>
  {chart_block}
  <div class="meta">{html.escape(t(lang, "dashboard_last_check"))}:
    <span class="num">{last_checked} UTC</span></div>
</section>"""


def build_dashboard(sites: list[dict], lang: str = "fa") -> str:
    """Render the full dashboard HTML from Database.dashboard_data() rows."""
    direction = "rtl" if is_rtl(lang) else "ltr"
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    if sites:
        avg_uptime = sum(s["uptime_percent"] for s in sites) / len(sites)
        healthy_now = sum(1 for s in sites if s["last_ok"])
        summary = f"""<div class="summary">
  <div class="stat"><div class="value num">{len(sites)}</div>
    <div class="label">{html.escape(t(lang, "dashboard_sites"))}</div></div>
  <div class="stat"><div class="value num">{avg_uptime:.2f}%</div>
    <div class="label">{html.escape(t(lang, "dashboard_avg_uptime"))}</div></div>
  <div class="stat"><div class="value num">{healthy_now}/{len(sites)}</div>
    <div class="label">{html.escape(t(lang, "dashboard_healthy_now"))}</div></div>
</div>"""
        body = summary + '<div class="grid">' + "\n".join(
            _site_card(site, lang) for site in sites
        ) + "</div>"
    else:
        body = f"""<div class="empty">
  <p>{html.escape(t(lang, "dashboard_empty"))}</p>
  <code>sitepulse check https://example.com</code>
</div>"""

    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{direction}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(t(lang, "dashboard_title"))} — Sh.M SitePulse</title>
<style>{_CSS}</style>
</head>
<body>
<div class="wrap">
<header>
  <div class="mark"><svg width="26" height="26" viewBox="0 0 24 24" fill="none"
    stroke="{BRAND}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <polyline points="2,12 7,12 10,5 14,19 17,12 22,12"/></svg></div>
  <div>
    <h1>{html.escape(t(lang, "dashboard_title"))}</h1>
    <p class="subtitle">{html.escape(t(lang, "dashboard_subtitle"))}</p>
  </div>
</header>
<div class="generated">{html.escape(t(lang, "dashboard_generated"))}:
  <span class="num">{generated}</span></div>
{body}
<footer>{html.escape(t(lang, "dashboard_footer"))}</footer>
</div>
</body>
</html>
"""


def write_dashboard(
    db_path: str | Path = "sitepulse.db",
    output: str | Path = "dashboard.html",
    lang: str = "fa",
    points: int = 50,
) -> Path:
    """Read history from SQLite and write the dashboard HTML file."""
    db = Database(db_path)
    try:
        sites = db.dashboard_data(points=points)
    finally:
        db.close()
    out = Path(output)
    out.write_text(build_dashboard(sites, lang=lang), encoding="utf-8")
    return out
