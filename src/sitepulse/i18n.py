"""Persian (RTL) / English strings."""

STRINGS: dict[str, dict[str, str]] = {
    "fa": {
        "title": "گزارش سلامت سایت",
        "url": "آدرس",
        "status": "وضعیت HTTP (GET)",
        "head_status": "وضعیت HEAD",
        "head_mismatch": "⚠️ HEAD با GET فرق دارد!",
        "response_ms": "سرعت پاسخ",
        "ms": "میلی‌ثانیه",
        "final_url": "آدرس نهایی",
        "security_score": "امتیاز هدرهای امنیتی",
        "missing_headers": "هدرهای امنیتی گمشده",
        "none_missing": "هیچ‌کدام — همه هدرهای اصلی هستند ✅",
        "robots": "robots.txt",
        "sitemap": "sitemap.xml",
        "present": "هست ✅",
        "missing": "نیست ❌",
        "ssl": "گواهی SSL",
        "ssl_days_left": "روز تا انقضا",
        "ssl_issuer": "صادرکننده",
        "tls_version": "نسخه TLS",
        "ssl_not_https": "سایت HTTPS نیست ⚠️",
        "overall_ok": "نتیجه کلی: سالم ✅",
        "overall_bad": "نتیجه کلی: مشکل دارد ❌",
        "error": "خطا",
        "history_title": "تاریخچه چک‌ها",
        "no_history": "هنوز چکی ثبت نشده است.",
        "saved": "در دیتابیس ذخیره شد.",
    },
    "en": {
        "title": "Site health report",
        "url": "URL",
        "status": "HTTP status (GET)",
        "head_status": "HEAD status",
        "head_mismatch": "⚠️ HEAD differs from GET!",
        "response_ms": "Response time",
        "ms": "ms",
        "final_url": "Final URL",
        "security_score": "Security headers score",
        "missing_headers": "Missing security headers",
        "none_missing": "None — all main headers present ✅",
        "robots": "robots.txt",
        "sitemap": "sitemap.xml",
        "present": "present ✅",
        "missing": "missing ❌",
        "ssl": "SSL certificate",
        "ssl_days_left": "days left",
        "ssl_issuer": "Issuer",
        "tls_version": "TLS version",
        "ssl_not_https": "Site is not HTTPS ⚠️",
        "overall_ok": "Overall: healthy ✅",
        "overall_bad": "Overall: problems found ❌",
        "error": "Error",
        "history_title": "Check history",
        "no_history": "No checks recorded yet.",
        "saved": "Saved to database.",
    },
}

RTL_LANGS = {"fa"}


def t(lang: str, key: str) -> str:
    return STRINGS.get(lang, STRINGS["en"]).get(key, key)


def is_rtl(lang: str) -> bool:
    return lang in RTL_LANGS
