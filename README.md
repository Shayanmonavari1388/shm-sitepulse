<div align="center">

# Sh.M SitePulse

<img src="https://shm-sitepulse-api.shayanmonavary1404.workers.dev/assets/icon.webp" alt="Sh.M SitePulse" width="160">

**Website health and SEO monitoring — uptime, SSL, security headers, SEO score, alerts, and daily reports.**

![Sh.M SitePulse preview](docs/preview.svg)

[Live website](https://shayanmonavari1388.github.io/shm-sitepulse/) · [Download v0.8.0](https://github.com/Shayanmonavari1388/shm-sitepulse/releases/latest) · [All releases](https://github.com/Shayanmonavari1388/shm-sitepulse/releases) · [Download ZIP](https://github.com/Shayanmonavari1388/shm-sitepulse/archive/refs/heads/main.zip)

| Latest release | Platform | Stack | Dependencies | License |
| --- | --- | --- | --- | --- |
| v0.8.0 | Windows · Linux · Web | Python 3.12+ · SQLite | None (standard library only) | MIT |

</div>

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

# چک سئو: عنوان، متا دیسکریپشن، canonical، hreflang، اسکیما JSON-LD و noindex + امتیاز از ۱۰۰
sitepulse seo https://exploreworld.ir --lang fa

# چک سلامت + سئو با هم در یک گزارش
sitepulse check https://exploreworld.ir --seo --lang fa

# داشبورد وب RTL از تاریخچه چک‌ها (یک فایل HTML مستقل با نمودار آپ‌تایم و سرعت)
sitepulse dashboard --output dashboard.html --lang fa

# چک دوره‌ای خودکار: هر ۵ دقیقه همه سایت‌های کانفیگ چک و ذخیره می‌شوند (توقف با Ctrl+C)
sitepulse watch --config sites.json --interval 300 --lang fa

# همان، ولی فقط ۱۲ دور و همراه هشدار تلگرام در هر دور
sitepulse watch --config sites.json --interval 300 --iterations 12 --alert-telegram --lang fa

# گزارش روزانه امروز (به وقت تهران): آپ‌تایم، قطعی‌ها، میانگین و کندترین پاسخ، SSL هر سایت
sitepulse daily-report --lang fa

# گزارش یک روز مشخص به‌صورت فایل Markdown (برای ارسال یا نگه‌داری در گیت)
sitepulse daily-report --date 2026-12-26 --output daily-2026-12-26.md --lang fa

# آمار ۷ روز گذشته هر سایت: آپ‌تایم ٪، تعداد قطعی، میانگین و صدک‌های p50/p95 سرعت پاسخ
sitepulse stats --days 7 --lang fa

# خروجی تاریخچه چک‌ها برای اکسل/ابزارهای دیگر (CSV یا JSON، با فیلتر سایت و بازه)
sitepulse export --format csv --days 30 --output history.csv --lang fa

# چک DNS: دامنه به چه آدرس‌هایی حل می‌شود؟ (بعد از مهاجرت هاست/CDN با --expect-ip مطمئن شو)
sitepulse dns example.com --lang fa
sitepulse dns example.com --expect-ip 93.184.216.34 --lang fa

# چک لینک‌های خراب یک صفحه: داخلی/خارجی جدا گزارش می‌شوند
sitepulse links https://example.com --lang fa
sitepulse links https://example.com --internal-only --limit 200 --lang fa

# چک زنجیره ریدایرکت: هر پرش با کد وضعیت و زمانش؛ حلقه، ریدایرکت زیاد و افت HTTPS به HTTP خطا می‌دهد
sitepulse redirects https://example.com --lang fa
sitepulse redirects http://example.com --max-hops 5 --lang fa

# چک محتوای صفحه: متن مورد انتظار باید باشد و متن ممنوع (مثل «در حال تعمیر») نباید باشد؛ حتی اگر سایت 200 بدهد
sitepulse keyword https://example.com --contains "نام فروشگاه" --not-contains "در حال تعمیر" --lang fa
```
فایل کانفیگ می‌تواند JSON، TOML یا متن ساده باشد (نمونه آماده: `sites.example.json`؛ در JSON هر سایت یا یک آدرس است یا `{"name": "نام", "url": "آدرس"}`، در فایل متنی هر خط یک آدرس و خط‌های `#` توضیح‌اند). خروجی JSON با `--json` هم شامل بخش `summary` است و اگر سایتی مشکل داشته باشد کد خروج ۱ برمی‌گردد تا در اسکریپت‌ها و cron قابل استفاده باشد.
اگر بدون نصب اجرا می‌کنی، به‌جای `sitepulse` از `PYTHONPATH=src python3 -m sitepulse` استفاده کن.

### هشدار تلگرام و ایمیل
اگر سایتی پایین باشد، HEAD با GET فرق داشته باشد یا SSL تا ۱۴ روز دیگر منقضی شود (قابل تنظیم با `--ssl-warn-days`)، SitePulse می‌تواند هشدار بفرستد. اطلاعات حساس فقط از متغیر محیطی خوانده می‌شود، نه از فایل کانفیگ؛ پس کانفیگ را می‌توانی با خیال راحت در گیت نگه داری و توکن/رمز هیچ‌جا چاپ نمی‌شود.

**تلگرام:** از [@BotFather](https://t.me/BotFather) یک ربات بساز، آن را به گروه/کانالت اضافه کن و آی‌دی چت را بگیر، بعد:
```bash
export SITEPULSE_TELEGRAM_BOT_TOKEN="توکن ربات"
export SITEPULSE_TELEGRAM_CHAT_ID="آی‌دی چت"
sitepulse alert-test --alert-telegram --lang fa   # اول تست کن
sitepulse check-all --config sites.json --alert-telegram --lang fa
```

**ایمیل (SMTP):**
```bash
export SITEPULSE_SMTP_HOST="smtp.gmail.com"
export SITEPULSE_SMTP_PORT="587"              # پیش‌فرض 587، با STARTTLS
export SITEPULSE_SMTP_USER="you@gmail.com"
export SITEPULSE_SMTP_PASSWORD="رمز برنامه (App Password)"
export SITEPULSE_SMTP_TO="you@example.com"    # چند گیرنده با کاما جدا می‌شوند
sitepulse alert-test --alert-email --lang fa
sitepulse check-all --config sites.json --alert-telegram --alert-email --lang fa
```
در ویندوز (PowerShell) به‌جای `export` از `$env:SITEPULSE_TELEGRAM_BOT_TOKEN="..."` استفاده کن. اگر همه سایت‌ها سالم باشند هیچ هشداری ارسال نمی‌شود؛ اگر ارسال هشدار ناموفق باشد کد خروج ۲ برمی‌گردد تا در cron متوجه شوی. خروجی `--json` هم بخش‌های `alerts` و `alert_delivery` دارد. ترکیب با cron یعنی مانیتورینگ خودکار: مثلاً هر ۱۵ دقیقه `check-all` با هر دو هشدار.


### API روی کلودفلر (بدون ذخیره‌سازی)

نسخه API روی Cloudflare Workers اجرا می‌شود: https://shm-sitepulse-api.shayanmonavary1404.workers.dev

- کاملاً stateless و بدون ذخیره‌سازی: هیچ D1/KV/R2 و هیچ لاگی نیست؛ لینک سایت، توکن ربات تلگرام و chat id فقط در حافظه همان درخواست پردازش و بعد دور انداخته می‌شوند.
- `GET /health` — وضعیت سرویس
- `POST /v1/check` با `{"url":"https://example.com"}` — آپ‌تایم، وضعیت HTTP، سرعت پاسخ، هدرهای امنیتی، robots/sitemap و سئوی پایه؛ محافظت SSRF (فقط http/https عمومی، مسدودسازی IP خصوصی و metadata)
- `POST /v1/alert/telegram` با `{"bot_token":"...","chat_id":"...","message":"..."}` — توکن فقط در همان درخواست استفاده می‌شود و هرگز ذخیره یا لاگ نمی‌شود
- `POST /v1/check-and-alert` — چک سایت و ارسال هشدار تلگرام هنگام قطعی
- محدودیت نرخ و CORS برای سایت SitePulse فعال است.

نصب روی اکانت کلودفلر خودت:

```bash
cd cloudflare-api
npm install -g wrangler
wrangler login
wrangler deploy
```

### چه چیزهایی را چک می‌کند؟
- آپ‌تایم و وضعیت HTTP (GET و HEAD، مقایسه هر دو)
- گواهی SSL: تاریخ انقضا، روزهای باقی‌مانده، صادرکننده، نسخه TLS
- هدرهای امنیتی: HSTS، CSP، X-Frame-Options، nosniff، Referrer-Policy، Permissions-Policy + امتیاز امنیتی
- `robots.txt` و `sitemap.xml` (وجود و سلامت ساختار)
- سرعت پاسخ (میلی‌ثانیه)
- ذخیره تاریخچه چک‌ها در SQLite
- چک چند سایت از یک فایل کانفیگ (JSON/TOML/متن) با دستور `check-all`
- گزارش خلاصه همه سایت‌ها: تعداد سالم/مشکل‌دار، میانگین و کندترین سرعت پاسخ، هشدار نزدیک‌شدن انقضای SSL
- هشدار تلگرام و ایمیل (SMTP) وقتی سایتی پایین است یا SSL نزدیک انقضاست + دستور `alert-test`
- چک سئو با دستور `seo`: عنوان و طول آن، متا دیسکریپشن، canonical، hreflang، اسکیمای JSON-LD (با `@type`ها)، متای robots/noindex + امتیاز سئو از ۱۰۰ و یافته‌های فارسی/انگلیسی؛ با `--seo` به گزارش `check` هم اضافه می‌شود
- داشبورد وب RTL با دستور `dashboard`: از تاریخچه SQLite یک فایل HTML مستقل و تیره می‌سازد؛ برای هر سایت آپ‌تایم ٪، میانگین و آخرین زمان پاسخ، آخرین وضعیت و نمودار زمان پاسخ (SVG داخلی، بدون کتابخانه و بدون اینترنت)
- چک دوره‌ای خودکار با دستور `watch`: همه سایت‌های کانفیگ سرِ فاصله دلخواه (پیش‌فرض ۳۰۰ ثانیه، شروع‌به‌شروع بدون جابه‌جایی برنامه) چک و در SQLite ذخیره می‌شوند، هشدار تلگرام/ایمیل در هر دور کار می‌کند، با `--iterations` بعد از چند دور خودش متوقف می‌شود و Ctrl+C تمیز متوقفش می‌کند
- گزارش روزانه با دستور `daily-report`: از تاریخچه ذخیره‌شده برای یک روز مشخص (پیش‌فرض امروز به وقت تهران، با `--tz` قابل تغییر) آپ‌تایم ٪، تعداد قطعی (هر رشته چک ناموفق = یک قطعی)، میانگین و کندترین زمان پاسخ، میانگین امنیت و کمترین روزهای SSL هر سایت؛ خروجی متنی، فایل Markdown با `--output` یا JSON با `--json`
- آمار بازه‌ای با دستور `stats`: برای هر سایت در N روز گذشته (پیش‌فرض ۷) آپ‌تایم ٪، تعداد قطعی، میانگین و صدک‌های p50/p95 و بیشترین زمان پاسخ، میانگین امنیت و کمترین روزهای SSL؛ بدترین آپ‌تایم اول لیست می‌آید و خروجی JSON هم دارد
- خروجی تاریخچه با دستور `export`: همه چک‌های ذخیره‌شده به‌صورت CSV (آماده اکسل) یا JSON، با فیلتر `--url`، `--days` و `--limit` و نوشتن در فایل با `--output` یا خروجی مستقیم
- چک DNS با دستور `dns`: آدرس‌های IPv4/IPv6 دامنه و زمان حل DNS؛ با `--expect-ip` اگر دامنه هنوز به سرور مورد نظر اشاره نکند (مثلاً بعد از مهاجرت هاست یا CDN) با کد خروج ۱ مشخص می‌شود
- چک لینک‌های خراب با دستور `links`: همه لینک‌های صفحه (بدون تکرار و بدون mailto/tel) چک می‌شوند و خراب‌ها با تفکیک داخلی/خارجی و کد وضعیت گزارش می‌شوند؛ `--limit` و `--internal-only` و خروجی JSON هم دارد
- چک زنجیره ریدایرکت با دستور `redirects`: هر پرش با کد وضعیت (دائمی 301/308 یا موقت 302/303/307) و زمان پاسخ گزارش می‌شود؛ حلقه ریدایرکت، بیشترشدن از `--max-hops` و افت HTTPS به HTTP با کد خروج ۱ مشخص می‌شود
- چک محتوای صفحه با دستور `keyword`: با `--contains` (قابل تکرار) مطمئن می‌شوی متن مورد انتظار روی صفحه هست و با `--not-contains` متن ممنوع مثل صفحه تعمیر/پارک دامنه نیست؛ `--ignore-case` و خروجی JSON هم دارد و حتی پاسخ 200 با محتوای اشتباه را می‌گیرد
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
  alerts.py         # هشدار تلگرام و ایمیل (SMTP) برای سایت پایین/SSL
  dashboard.py      # داشبورد وب RTL (HTML مستقل + نمودار SVG) از تاریخچه
  scheduler.py      # چک دوره‌ای خودکار (watch): فاصله شروع‌به‌شروع، توقف تمیز
  daily.py          # گزارش روزانه از تاریخچه (روز به وقت تهران، Markdown/JSON)
  stats.py          # آمار آپ‌تایم/صدک سرعت (stats) و خروجی CSV/JSON تاریخچه (export)
  report.py         # گزارش متنی + گزارش خلاصه همه سایت‌ها + گزارش سئو
  checks/
    http_check.py   # وضعیت، HEAD/GET، هدرهای امنیتی، robots/sitemap، سرعت
    ssl_check.py    # گواهی SSL و TLS
    seo_check.py    # عنوان، متا، canonical، hreflang، اسکیما، noindex + امتیاز
    dns_check.py    # حل DNS دامنه + بررسی آدرس مورد انتظار (--expect-ip)
    link_check.py   # لینک‌های خراب صفحه، تفکیک داخلی/خارجی
    redirect_check.py # زنجیره ریدایرکت: پرش‌ها، حلقه، افت HTTPS به HTTP
    content_check.py  # چک محتوای صفحه: متن مورد انتظار/ممنوع (keyword)
docs/index.html     # نسخه وب فارسی RTL / انگلیسی (GitHub Pages)
```

### نقشه راه
- [x] چک HTTP/HEAD/SSL/هدرها/robots/sitemap + SQLite + CLI فارسی/انگلیسی
- [x] نسخه وب روی GitHub Pages
- [x] چک چند سایت از فایل کانفیگ + گزارش خلاصه همه سایت‌ها
- [x] هشدار تلگرام و ایمیل (سایت پایین، HEAD خراب، SSL نزدیک انقضا) + alert-test
- [x] داشبورد وب RTL با نمودار آپ‌تایم و سرعت (دستور `dashboard`)
- [x] چک سئو: عنوان، متا، canonical، hreflang، schema (دستور `seo`)
- [x] چک دوره‌ای خودکار داخلی (دستور `watch`)
- [x] گزارش روزانه برای همه سایت‌ها (دستور `daily-report`)
- [x] آمار آپ‌تایم و صدک سرعت پاسخ (دستور `stats`) + خروجی CSV/JSON تاریخچه (دستور `export`)
- [x] چک DNS با آدرس مورد انتظار (دستور `dns`) + چک لینک‌های خراب صفحه (دستور `links`)
- [x] چک زنجیره ریدایرکت (دستور `redirects`) + چک محتوای صفحه (دستور `keyword`)

### عیب‌یابی
| مشکل | راه‌حل |
| --- | --- |
| دستور `sitepulse` پیدا نمی‌شود | یا `pip install .` را اجرا کن یا از اجرای مستقیم با `PYTHONPATH=src` استفاده کن |
| در وب، کد وضعیت یا انقضای SSL دیده نمی‌شود | محدودیت CORS مرورگر است؛ برای این دو نسخه CLI را اجرا کن |
| هشدار تلگرام/ایمیل نمی‌رسد | اول `sitepulse alert-test` را بزن و متغیرهای محیطی را بررسی کن؛ توکن و رمز در خروجی چاپ نمی‌شوند |
| خروجی فارسی در کنسول ویندوز به‌هم‌ریخته است | ترمینال را روی UTF-8 بگذار یا خروجی را با `--json` بگیر |

### امنیت و حریم خصوصی
توکن تلگرام و رمز SMTP فقط از متغیر محیطی خوانده می‌شوند و در فایل کانفیگ یا خروجی نیستند. تاریخچه چک‌ها محلی در SQLite می‌ماند. فقط سایت‌هایی را پایش کن که مالکشان هستی یا اجازه بررسی‌شان را داری. گزارش آسیب‌پذیری: [`SECURITY.md`](SECURITY.md).

### محدودیت‌ها
نسخه وب به‌خاطر CORS کد دقیق وضعیت و تاریخ انقضای SSL را نمی‌خواند. امتیاز سئو بررسی فنی صفحه است، نه تضمین رتبه. چک‌ها از شبکه دستگاه خودت انجام می‌شوند، پس قطعی اینترنت محلی شبیه قطعی سایت دیده می‌شود.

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

# SEO check: title, meta description, canonical, hreflang, JSON-LD schema, noindex + score /100
sitepulse seo https://example.com --lang en

# Health + SEO together in one report
sitepulse check https://example.com --seo --lang en

# RTL web dashboard from check history (one self-contained HTML file with uptime/speed charts)
sitepulse dashboard --output dashboard.html --lang en

# Periodic checks: every site in the config, every 5 minutes, saved to SQLite (Ctrl+C to stop)
sitepulse watch --config sites.json --interval 300 --lang en

# Same, but only 12 rounds, with a Telegram alert on any bad round
sitepulse watch --config sites.json --interval 300 --iterations 12 --alert-telegram --lang en

# Today's daily report (Asia/Tehran by default): uptime, incidents, avg/slowest response, SSL per site
sitepulse daily-report --lang en

# A specific day as a Markdown file (to send or keep in git)
sitepulse daily-report --date 2026-12-26 --output daily-2026-12-26.md --lang en

# Last 7 days per site: uptime %, incident count, avg and p50/p95 response time
sitepulse stats --days 7 --lang en

# Export check history for spreadsheets/other tools (CSV or JSON, site/window filters)
sitepulse export --format csv --days 30 --output history.csv --lang en

# DNS check: which addresses does the domain resolve to? (--expect-ip after a host/CDN move)
sitepulse dns example.com --lang en
sitepulse dns example.com --expect-ip 93.184.216.34 --lang en

# Broken-link check for a page: internal/external reported separately
sitepulse links https://example.com --lang en
sitepulse links https://example.com --internal-only --limit 200 --lang en

# Redirect-chain check: every hop with status and timing; loops, long chains and https->http drops fail
sitepulse redirects https://example.com --lang en
sitepulse redirects http://example.com --max-hops 5 --lang en

# Content check: expected text must be present, forbidden text (e.g. a maintenance page) must not — even on HTTP 200
sitepulse keyword https://example.com --contains "Shop name" --not-contains "under maintenance" --lang en
```
The config file can be JSON, TOML or plain text (ready example: `sites.example.json`; in JSON each site is either a URL string or `{"name": "...", "url": "..."}`, in text files one URL per line and `#` lines are comments). `--json` output includes a `summary` block, and the exit code is 1 when any site has a problem, so it works in scripts and cron.
If you run without installing, replace `sitepulse` with `PYTHONPATH=src python3 -m sitepulse`.

### Telegram & email alerts
When a site is down, HEAD disagrees with GET, or SSL expires within 14 days (tune with `--ssl-warn-days`), SitePulse can send an alert. Secrets are read only from environment variables, never from the config file, so the config is safe to commit and tokens/passwords are never printed.

**Telegram:** create a bot with [@BotFather](https://t.me/BotFather), add it to your group/channel, get the chat id, then:
```bash
export SITEPULSE_TELEGRAM_BOT_TOKEN="your bot token"
export SITEPULSE_TELEGRAM_CHAT_ID="your chat id"
sitepulse alert-test --alert-telegram --lang en   # test it first
sitepulse check-all --config sites.json --alert-telegram --lang en
```

**Email (SMTP):**
```bash
export SITEPULSE_SMTP_HOST="smtp.gmail.com"
export SITEPULSE_SMTP_PORT="587"              # default 587, STARTTLS on
export SITEPULSE_SMTP_USER="you@gmail.com"
export SITEPULSE_SMTP_PASSWORD="your app password"
export SITEPULSE_SMTP_TO="you@example.com"    # comma-separate several recipients
sitepulse alert-test --alert-email --lang en
sitepulse check-all --config sites.json --alert-telegram --alert-email --lang en
```
On Windows (PowerShell) use `$env:SITEPULSE_TELEGRAM_BOT_TOKEN="..."` instead of `export`. Nothing is sent while every site is healthy; if alert delivery fails the exit code is 2 so cron can notice. `--json` output includes `alerts` and `alert_delivery` blocks. Combined with cron this is automatic monitoring: e.g. run `check-all` with both alerts every 15 minutes.

### What it checks
- Uptime & HTTP status (GET and HEAD, compared)
- SSL certificate: expiry, days left, issuer, TLS version
- Security headers: HSTS, CSP, X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy + security score
- `robots.txt` and `sitemap.xml` (presence & basic validity)
- Response time (ms)
- Check history in SQLite
- Multi-site checks from one config file (JSON/TOML/text) via `check-all`
- All-sites summary report: healthy/problem counts, average & slowest response time, SSL-expiry warnings
- Telegram & email (SMTP) alerts when a site is down or SSL is expiring + `alert-test` command
- SEO check via `seo`: title and its length, meta description, canonical, hreflang, JSON-LD schema (with `@type`s), robots meta/noindex + SEO score /100 with FA/EN findings; `--seo` adds it to the `check` report
- RTL web dashboard via `dashboard`: one self-contained dark HTML file from the SQLite history, with per-site uptime %, average/last response time, latest status and an inline SVG response-time chart (no libraries, works offline)
- Periodic checks via `watch`: every configured site on your interval (default 300s, start-to-start with no schedule drift), saved to SQLite, Telegram/email alerts on every round, `--iterations` to stop after N rounds, clean Ctrl+C stop
- Daily report via `daily-report`: from stored history for one day (today in Asia/Tehran by default, `--tz` to change) — uptime %, incident count (a run of failed checks counts once), average and slowest response, average security score and lowest SSL days per site; text, Markdown file with `--output`, or JSON with `--json`
- Window statistics via `stats`: per site over the last N days (default 7) — uptime %, incident count, average plus p50/p95/max response time, average security score and lowest SSL days; worst uptime listed first, JSON output available
- History export via `export`: every stored check as spreadsheet-ready CSV or JSON, filtered by `--url`, `--days` and `--limit`, written to a file with `--output` or straight to stdout
- DNS check via `dns`: the domain's IPv4/IPv6 addresses and resolve time; with `--expect-ip` it exits 1 when the domain does not point at the expected server yet (e.g. after a hosting/CDN migration)
- Broken-link check via `links`: every link on the page (de-duplicated, mailto/tel skipped) is probed and broken ones are reported split internal/external with their status code; `--limit`, `--internal-only` and JSON output included
- Redirect-chain check via `redirects`: every hop is reported with its status (permanent 301/308 vs temporary 302/303/307) and timing; redirect loops, chains longer than `--max-hops` and https->http downgrades exit 1
- Page content check via `keyword`: repeatable `--contains` asserts expected text is on the page and `--not-contains` asserts forbidden text (maintenance/parked page) is absent; `--ignore-case` and JSON included, and it catches HTTP 200 with the wrong content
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
  alerts.py         # Telegram & email (SMTP) alerts for down sites/SSL
  dashboard.py      # RTL web dashboard (self-contained HTML + SVG charts)
  scheduler.py      # periodic checks (watch): start-to-start interval, clean stop
  daily.py          # daily report from history (Tehran day, Markdown/JSON)
  stats.py          # uptime/percentile stats (stats) + CSV/JSON history export
  report.py         # text report + all-sites summary + SEO report
  checks/
    http_check.py   # status, HEAD/GET, security headers, robots/sitemap, speed
    ssl_check.py    # SSL certificate and TLS
    seo_check.py    # title, meta, canonical, hreflang, schema, noindex + score
    dns_check.py    # DNS resolution + expected-address check (--expect-ip)
    link_check.py   # broken page links, split internal/external
    redirect_check.py # redirect chain: hops, loops, https->http downgrade
    content_check.py  # page content check: expected/forbidden text (keyword)
docs/index.html     # bilingual web version (GitHub Pages)
```

### Roadmap
- [x] HTTP/HEAD/SSL/headers/robots/sitemap checks + SQLite + FA/EN CLI
- [x] Web version on GitHub Pages
- [x] Multi-site config checks + all-sites summary report
- [x] Telegram & email alerts (site down, broken HEAD, SSL expiring) + alert-test
- [x] RTL web dashboard with uptime/speed charts (`dashboard` command)
- [x] SEO checks: title, meta, canonical, hreflang, schema (`seo` command)
- [x] Built-in periodic checks (`watch` command)
- [x] Daily report for all sites (`daily-report` command)
- [x] Uptime/response-percentile statistics (`stats`) + CSV/JSON history export (`export`)
- [x] DNS check with expected address (`dns`) + broken-link check (`links`)
- [x] Redirect-chain check (`redirects`) + page content check (`keyword`)

### Troubleshooting
| Problem | Fix |
| --- | --- |
| `sitepulse` command not found | Run `pip install .`, or use the direct `PYTHONPATH=src` form |
| Status code / SSL expiry missing on the web | Browser CORS limit; run the CLI for those two |
| Telegram/email alert not arriving | Run `sitepulse alert-test` first and check the environment variables; secrets are never printed |
| Persian output garbled in Windows console | Use a UTF-8 terminal or take `--json` output |

### Security and privacy
Telegram tokens and SMTP passwords are read only from environment variables and never appear in config files or output. Check history stays local in SQLite. Only monitor sites you own or are authorized to check. Vulnerability reports: [`SECURITY.md`](SECURITY.md).


### Cloudflare API (stateless, no storage)

The API runs on Cloudflare Workers: https://shm-sitepulse-api.shayanmonavary1404.workers.dev

- Completely stateless with zero storage: no D1/KV/R2 and no logs; the site URL, Telegram bot token and chat id are processed in memory for that single request only, then discarded.
- `GET /health` — service status
- `POST /v1/check` with `{"url":"https://example.com"}` — uptime, HTTP status, response time, security headers, robots/sitemap and basic SEO; SSRF protection (public http/https only, private/metadata IPs blocked)
- `POST /v1/alert/telegram` with `{"bot_token":"...","chat_id":"...","message":"..."}` — the token is used for that request only, never stored or logged
- `POST /v1/check-and-alert` — check a site and send a Telegram alert when it is down
- Rate limiting and CORS for the SitePulse website are built in.

Deploy it on your own Cloudflare account:

```bash
cd cloudflare-api
npm install -g wrangler
wrangler login
wrangler deploy
```

### Limitations
The web version cannot read exact status codes or SSL expiry dates because of CORS. The SEO score is a technical page check, not a ranking guarantee. Checks run from your own network, so a local outage can look like a site outage.

### Documentation
- [CHANGELOG.md](CHANGELOG.md) · [CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [LICENSE](LICENSE)
- Releases v0.1.0–v0.5.0: [Releases](https://github.com/Shayanmonavari1388/shm-sitepulse/releases) · CI: [Actions](https://github.com/Shayanmonavari1388/shm-sitepulse/actions)

Part of the **Sh.M** ecosystem by Shayan Monavari — [shayanmonavari.ir](https://shayanmonavari.ir).
