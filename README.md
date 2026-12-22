# Sh.M SitePulse

## فارسی

**Sh.M SitePulse** ابزار مانیتورینگ سلامت و سئوی سایت‌هاست؛ برای اینکه هر روز در چند ثانیه بفهمی سایت‌هایت سالم‌اند یا نه.

### چه چیزهایی را چک می‌کند؟
- ✅ آپ‌تایم و وضعیت HTTP (GET و HEAD، مقایسه هر دو)
- 🔒 گواهی SSL: تاریخ انقضا، روزهای باقی‌مانده، صادرکننده، نسخه TLS
- 🛡️ هدرهای امنیتی: HSTS، CSP، X-Frame-Options، nosniff، Referrer-Policy، Permissions-Policy + امتیاز امنیتی
- 🤖 `robots.txt` و `sitemap.xml` (وجود و سلامت ساختار)
- ⏱️ سرعت پاسخ (میلی‌ثانیه)
- 💾 ذخیره تاریخچه چک‌ها در SQLite
- 🌐 رابط فارسی (RTL) و انگلیسی

### اجرا
```bash
cd sitepulse
PYTHONPATH=src python3 -m sitepulse check https://exploreworld.ir --lang fa
PYTHONPATH=src python3 -m sitepulse check https://example.com --lang en
PYTHONPATH=src python3 -m sitepulse history https://exploreworld.ir --lang fa
```

### تست
```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

### معماری ماژولار
```
src/sitepulse/
  cli.py            # رابط خط فرمان
  db.py             # SQLite: سایت‌ها و تاریخچه چک‌ها
  i18n.py           # فارسی/انگلیسی + جهت RTL
  report.py         # گزارش متنی
  checks/
    http_check.py   # وضعیت، HEAD/GET، هدرهای امنیتی، robots/sitemap، سرعت
    ssl_check.py    # گواهی SSL و TLS
```
بدون وابستگی خارجی: فقط کتابخانه استاندارد Python 3.12+.

### نقشه راه
- [x] چک HTTP/HEAD/SSL/هدرها/robots/sitemap + SQLite + CLI فارسی/انگلیسی
- [ ] چک دوره‌ای خودکار و هشدار (تلگرام/ایمیل)
- [ ] داشبورد وب RTL با نمودار آپ‌تایم و سرعت
- [ ] چک سئو: عنوان، متا، canonical، hreflang، schema
- [ ] گزارش روزانه خودکار برای همه سایت‌ها

---

## English

**Sh.M SitePulse** is a website health & SEO monitoring tool: check in seconds whether your sites are healthy.

### What it checks
- ✅ Uptime & HTTP status (GET and HEAD, compared)
- 🔒 SSL certificate: expiry, days left, issuer, TLS version
- 🛡️ Security headers: HSTS, CSP, X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy + security score
- 🤖 `robots.txt` and `sitemap.xml` (presence & basic validity)
- ⏱️ Response time (ms)
- 💾 Check history in SQLite
- 🌐 Persian (RTL) and English interface

### Run
```bash
cd sitepulse
PYTHONPATH=src python3 -m sitepulse check https://example.com --lang en
PYTHONPATH=src python3 -m sitepulse history https://example.com --lang en
```

### Test
```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Modular architecture, zero external dependencies — Python 3.12+ standard library only.

Part of the **Sh.M** ecosystem by Shayan Monavari.

### وب‌سایت
نسخه وب (فارسی RTL / انگلیسی) در `docs/index.html` است و روی GitHub Pages منتشر می‌شود: https://shayanmonavari1388.github.io/shm-sitepulse/

## English

**Sh.M SitePulse** monitors website health and SEO basics: uptime (GET/HEAD), SSL expiry, security headers with a score, robots.txt, sitemap.xml and response time — CLI (Python 3.12+, stdlib only, SQLite history) plus a bilingual web version in `docs/index.html`, live at https://shayanmonavari1388.github.io/shm-sitepulse/
