# Sh.M SitePulse
![Sh.M SitePulse preview](docs/preview.svg)

**وب‌سایت زنده / Live website:** https://shayanmonavari1388.github.io/shm-sitepulse/
⬇**دانلود مستقیم ZIP / Download ZIP:** https://github.com/Shayanmonavari1388/shm-sitepulse/archive/refs/heads/main.zip

---

## فارسی

**Sh.M SitePulse** ابزار مانیتورینگ سلامت و سئوی سایت‌هاست؛ برای اینکه هر روز در چند ثانیه بفهمی سایت‌هایت سالم‌اند یا نه. دو نسخه دارد: نسخه وب (بدون نصب، در مرورگر) و نسخه CLI (کامل‌تر، روی کامپیوتر خودت).

### استفاده از وب‌سایت (بدون دانلود و نصب)
برو به https://shayanmonavari1388.github.io/shm-sitepulse/ ، آدرس سایتت را وارد کن و «بررسی کن» را بزن. آپ‌تایم، سرعت پاسخ، هدرهای امنیتی، robots و sitemap را همان‌جا می‌بینی. به‌خاطر محدودیت CORS مرورگر، کد دقیق وضعیت و تاریخ انقضای SSL در وب خوانا نیست؛ برای آن‌ها نسخه CLI را دانلود کن.

### دانلود
**روش ۱ — فایل ZIP:** از این لینک دانلود و از حالت فشرده خارج کن:
https://github.com/Shayanmonavari1388/shm-sitepulse/archive/refs/heads/main.zip

**روش ۲ — با Git:**
```bash
git clone https://github.com/Shayanmonavari1388/shm-sitepulse.git
cd shm-sitepulse
```

### پیش‌نیازها
- Python نسخه **3.12 یا بالاتر** (از https://www.python.org/downloads/ )
- هیچ وابستگی خارجی ندارد؛ فقط کتابخانه استاندارد پایتون.

### نصب
**روش ۱ — نصب با pip** (دستور `sitepulse` در کل سیستم در دسترس می‌شود):
```bash
pip install .
```

**روش ۲ — بدون نصب، اجرای مستقیم** از داخل پوشه پروژه:
```bash
PYTHONPATH=src python3 -m sitepulse check https://exploreworld.ir --lang fa
```
در ویندوز (PowerShell):
```powershell
$env:PYTHONPATH="src"; python -m sitepulse check https://exploreworld.ir --lang fa
```

### نحوه اجرا (مثال واقعی)
```bash
# بررسی کامل یک سایت به فارسی
sitepulse check https://exploreworld.ir --lang fa

# بررسی به انگلیسی
sitepulse check https://example.com --lang en

# تاریخچه چک‌های قبلی یک سایت (ذخیره‌شده در SQLite)
sitepulse history https://exploreworld.ir --lang fa

# چک همه سایت‌ها از فایل کانفیگ + گزارش خلاصه (سالم/مشکل‌دار، میانگین سرعت، هشدار SSL)
sitepulse check-all --config sites.example.json --lang fa
```
فایل کانفیگ می‌تواند JSON، TOML یا متن ساده باشد (نمونه آماده: `sites.example.json`؛ در JSON هر سایت یا یک آدرس است یا `{"name": "نام", "url": "آدرس"}`، در فایل متنی هر خط یک آدرس و خط‌های `#` توضیح‌اند). خروجی JSON با `--json` هم شامل بخش `summary` است و اگر سایتی مشکل داشته باشد کد خروج ۱ برمی‌گردد تا در اسکریپت‌ها و cron قابل استفاده باشد.
اگر بدون نصب اجرا می‌کنی، به‌جای `sitepulse` از `PYTHONPATH=src python3 -m sitepulse` استفاده کن.

### چه چیزهایی را چک می‌کند؟
- آپ‌تایم و وضعیت HTTP (GET و HEAD، مقایسه هر دو)
- گواهی SSL: تاریخ انقضا، روزهای باقی‌مانده، صادرکننده، نسخه TLS
- هدرهای امنیتی: HSTS، CSP، X-Frame-Options، nosniff، Referrer-Policy، Permissions-Policy + امتیاز امنیتی
- `robots.txt` و `sitemap.xml` (وجود و سلامت ساختار)
- ⏱سرعت پاسخ (میلی‌ثانیه)
- ذخیره تاریخچه چک‌ها در SQLite
- چک چند سایت از یک فایل کانفیگ (JSON/TOML/متن) با دستور `check-all`
- گزارش خلاصه همه سایت‌ها: تعداد سالم/مشکل‌دار، میانگین و کندترین سرعت پاسخ، هشدار نزدیک‌شدن انقضای SSL
- رابط فارسی (RTL) و انگلیسی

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
  config.py         # بارگذاری لیست سایت‌ها از JSON/TOML/متن
  report.py         # گزارش متنی + گزارش خلاصه همه سایت‌ها
  checks/
    http_check.py   # وضعیت، HEAD/GET، هدرهای امنیتی، robots/sitemap، سرعت
    ssl_check.py    # گواهی SSL و TLS
docs/index.html     # نسخه وب فارسی RTL / انگلیسی (GitHub Pages)
```

### نقشه راه
- [x] چک HTTP/HEAD/SSL/هدرها/robots/sitemap + SQLite + CLI فارسی/انگلیسی
- [x] نسخه وب روی GitHub Pages
- [x] چک چند سایت از فایل کانفیگ + گزارش خلاصه همه سایت‌ها
- [ ] چک دوره‌ای خودکار و هشدار (تلگرام/ایمیل)
- [ ] داشبورد وب RTL با نمودار آپ‌تایم و سرعت
- [ ] چک سئو: عنوان، متا، canonical، hreflang، schema
- [ ] گزارش روزانه خودکار برای همه سایت‌ها

بخشی از اکوسیستم **Sh.M** — ساخته‌شده توسط Shayan Monavari.

---

## English

**Sh.M SitePulse** is a website health & SEO monitoring tool: check in seconds whether your sites are healthy. It comes in two versions: a web version (no install, in your browser) and a fuller CLI version for your own computer.

### Use the website (no download or install)
Go to https://shayanmonavari1388.github.io/shm-sitepulse/ , enter your site's URL and hit "Check". You get uptime, response time, security headers, robots and sitemap right there. Due to browser CORS limits, the exact status code and SSL expiry date are not readable on the web; download the CLI for those.

### Download
**Option 1 — ZIP file:** download and extract:
https://github.com/Shayanmonavari1388/shm-sitepulse/archive/refs/heads/main.zip

**Option 2 — with Git:**
```bash
git clone https://github.com/Shayanmonavari1388/shm-sitepulse.git
cd shm-sitepulse
```

### Requirements
- **Python 3.12 or newer** (https://www.python.org/downloads/)
- Zero external dependencies — Python standard library only.

### Install
**Option 1 — install with pip** (makes the `sitepulse` command available system-wide):
```bash
pip install .
```

**Option 2 — run directly without installing**, from the project folder:
```bash
PYTHONPATH=src python3 -m sitepulse check https://example.com --lang en
```
On Windows (PowerShell):
```powershell
$env:PYTHONPATH="src"; python -m sitepulse check https://example.com --lang en
```

### Usage (real examples)
```bash
# Full check of a site, in English
sitepulse check https://example.com --lang en

# Check in Persian
sitepulse check https://exploreworld.ir --lang fa

# Previous check history for a site (stored in SQLite)
sitepulse history https://example.com --lang en

# Check every site from a config file + summary report (healthy/problems, avg speed, SSL warnings)
sitepulse check-all --config sites.example.json --lang en
```
The config file can be JSON, TOML or plain text (ready example: `sites.example.json`; in JSON each site is either a URL string or `{"name": "...", "url": "..."}`, in text files one URL per line and `#` lines are comments). `--json` output includes a `summary` block, and the exit code is 1 when any site has a problem, so it works in scripts and cron.
If you run without installing, replace `sitepulse` with `PYTHONPATH=src python3 -m sitepulse`.

### What it checks
- Uptime & HTTP status (GET and HEAD, compared)
- SSL certificate: expiry, days left, issuer, TLS version
- Security headers: HSTS, CSP, X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy + security score
- `robots.txt` and `sitemap.xml` (presence & basic validity)
- ⏱Response time (ms)
- Check history in SQLite
- Multi-site checks from one config file (JSON/TOML/text) via `check-all`
- All-sites summary report: healthy/problem counts, average & slowest response time, SSL-expiry warnings
- Persian (RTL) and English interface

### Test
```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

### Modular architecture
```
src/sitepulse/
  cli.py            # command-line interface
  db.py             # SQLite: sites and check history
  i18n.py           # Persian/English + RTL direction
  config.py         # load the site list from JSON/TOML/text
  report.py         # text report + all-sites summary report
  checks/
    http_check.py   # status, HEAD/GET, security headers, robots/sitemap, speed
    ssl_check.py    # SSL certificate and TLS
docs/index.html     # bilingual web version (GitHub Pages)
```

### Roadmap
- [x] HTTP/HEAD/SSL/headers/robots/sitemap checks + SQLite + FA/EN CLI
- [x] Web version on GitHub Pages
- [x] Multi-site config checks + all-sites summary report
- [ ] Automatic periodic checks and alerts (Telegram/email)
- [ ] RTL web dashboard with uptime/speed charts
- [ ] SEO checks: title, meta, canonical, hreflang, schema
- [ ] Automatic daily report for all sites

Part of the **Sh.M** ecosystem by Shayan Monavari.
