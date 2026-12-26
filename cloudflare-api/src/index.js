// Sh.M SitePulse API — stateless Cloudflare Worker.
// Privacy by design: no D1/KV/R2 bindings, no storage, no logging of request
// bodies. Site URLs and Telegram credentials exist only in memory for the
// duration of one request and are then discarded.
import { ICON_WEBP_BASE64 } from "./icon.js";
import { ACCOUNTING_ICON_WEBP_BASE64 } from "./accounting-icon.js";

const VERSION = "1.0.0";
const ALLOWED_ORIGINS = new Set([
  "https://shayanmonavari1388.github.io",
  "https://shayanmonavari.ir",
  "https://www.shayanmonavari.ir",
]);
const buckets = new Map(); // hashed client key -> timestamps (memory only)

async function clientKey(request) {
  const ip = request.headers.get("cf-connecting-ip") || "unknown";
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(ip));
  return [...new Uint8Array(digest)].slice(0, 8).map((b) => b.toString(16).padStart(2, "0")).join("");
}
async function rateLimit(request, limit, windowMs = 60000) {
  const key = (await clientKey(request)) + ":" + limit;
  const now = Date.now();
  const hits = (buckets.get(key) || []).filter((t) => now - t < windowMs);
  if (hits.length >= limit) return false;
  hits.push(now);
  buckets.set(key, hits);
  if (buckets.size > 5000) buckets.clear();
  return true;
}
function cors(request) {
  const origin = request.headers.get("origin") || "";
  const allowed = ALLOWED_ORIGINS.has(origin) || /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origin);
  return allowed ? { "access-control-allow-origin": origin, "vary": "Origin" } : {};
}
const iconCache = new Map();
function iconResponse(request, base64 = ICON_WEBP_BASE64) {
  let bytes = iconCache.get(base64);
  if (!bytes) {
    const bin = atob(base64);
    bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    iconCache.set(base64, bytes);
  }
  return new Response(request.method === "HEAD" ? null : bytes, {
    status: 200,
    headers: {
      "content-type": "image/webp",
      "content-length": String(bytes.length),
      "cache-control": "public, max-age=31536000, immutable",
      "x-content-type-options": "nosniff",
      "access-control-allow-origin": "*",
    },
  });
}
function json(request, data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      "x-content-type-options": "nosniff",
      "referrer-policy": "no-referrer",
      ...cors(request),
    },
  });
}

// --- SSRF protection -------------------------------------------------------
function isPrivateIPv4(host) {
  const m = host.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/);
  if (!m) return false;
  const [a, b] = [Number(m[1]), Number(m[2])];
  return a === 0 || a === 10 || a === 127 || a >= 224 ||
    (a === 169 && b === 254) || (a === 172 && b >= 16 && b <= 31) ||
    (a === 192 && b === 168) || (a === 100 && b >= 64 && b <= 127) ||
    (a === 192 && b === 0) || (a === 198 && (b === 18 || b === 19));
}
function isPrivateIPv6(host) {
  const h = host.replace(/^\[|\]$/g, "").toLowerCase();
  if (!h.includes(":")) return false;
  return h === "::1" || h === "::" || h.startsWith("fe8") || h.startsWith("fe9") ||
    h.startsWith("fea") || h.startsWith("feb") || h.startsWith("fc") || h.startsWith("fd") ||
    h.startsWith("::ffff:127.") || h.startsWith("::ffff:10.") || h.startsWith("::ffff:192.168.");
}
export function validatePublicUrl(raw) {
  let url;
  try { url = new URL(raw); } catch { return { error: "invalid_url" }; }
  if (!["http:", "https:"].includes(url.protocol)) return { error: "only_http_https" };
  if (url.username || url.password) return { error: "credentials_not_allowed" };
  if (url.port && !["80", "443"].includes(url.port)) return { error: "port_not_allowed" };
  const host = url.hostname.toLowerCase();
  if (host === "localhost" || host.endsWith(".localhost") || host.endsWith(".local") ||
      host.endsWith(".internal") || host.endsWith(".home.arpa") || !host.includes(".")) {
    return { error: "private_host_blocked" };
  }
  if (isPrivateIPv4(host) || isPrivateIPv6(host)) return { error: "private_host_blocked" };
  url.hash = "";
  return { url };
}

async function fetchChecked(url, { method = "GET", timeoutMs = 10000, maxBytes = 262144 } = {}) {
  let current = url;
  for (let hop = 0; hop <= 5; hop++) {
    const started = Date.now();
    const res = await fetch(current.toString(), {
      method,
      redirect: "manual",
      signal: AbortSignal.timeout(timeoutMs),
      headers: { "user-agent": "Sh.M-SitePulse/1.0 (+https://shayanmonavari.ir)", accept: "text/html,*/*" },
      cf: { cacheTtl: 0, cacheEverything: false },
    });
    const ms = Date.now() - started;
    if ([301, 302, 303, 307, 308].includes(res.status)) {
      const loc = res.headers.get("location");
      if (!loc || hop === 5) return { res, finalUrl: current, ms, body: "" };
      const next = validatePublicUrl(new URL(loc, current).toString());
      if (next.error) throw Object.assign(new Error("redirect_blocked"), { code: "redirect_blocked" });
      current = next.url;
      continue;
    }
    let body = "";
    if (method === "GET" && res.body) {
      const reader = res.body.getReader();
      const chunks = [];
      let total = 0;
      while (total < maxBytes) {
        const { done, value } = await reader.read();
        if (done) break;
        chunks.push(value); total += value.length;
      }
      try { await reader.cancel(); } catch {}
      body = new TextDecoder().decode(
        chunks.reduce((acc, c) => { const n = new Uint8Array(acc.length + c.length); n.set(acc); n.set(c, acc.length); return n; }, new Uint8Array(0)));
    }
    return { res, finalUrl: current, ms, body };
  }
}

const SECURITY_HEADERS = ["strict-transport-security", "content-security-policy", "x-content-type-options",
  "x-frame-options", "referrer-policy", "permissions-policy"];
function pick(html, re) { const m = html.match(re); return m ? m[1].trim().slice(0, 300) : null; }

async function checkSite(rawUrl) {
  const v = validatePublicUrl(rawUrl);
  if (v.error) return { error: v.error, status: 400 };
  const url = v.url;
  let main;
  try { main = await fetchChecked(url); }
  catch (e) {
    return { ok: true, result: { url: url.toString(), online: false, error: e.code || "unreachable", checked_at: new Date().toISOString() } };
  }
  const { res, finalUrl, ms, body } = main;
  const headers = {};
  for (const h of SECURITY_HEADERS) headers[h] = res.headers.get(h) ? true : false;
  const headerScore = Math.round((Object.values(headers).filter(Boolean).length / SECURITY_HEADERS.length) * 100);
  const title = pick(body, /<title[^>]*>([^<]*)<\/title>/i);
  const description = pick(body, /<meta[^>]+name=["']description["'][^>]+content=["']([^"']*)["']/i) ||
                      pick(body, /<meta[^>]+content=["']([^"']*)["'][^>]+name=["']description["']/i);
  const canonical = pick(body, /<link[^>]+rel=["']canonical["'][^>]+href=["']([^"']*)["']/i);
  const seo = {
    title, title_length: title ? title.length : 0,
    meta_description: description, meta_description_length: description ? description.length : 0,
    canonical, h1_count: (body.match(/<h1[\s>]/gi) || []).length,
    viewport: /<meta[^>]+name=["']viewport["']/i.test(body),
    lang: pick(body, /<html[^>]+lang=["']([^"']*)["']/i),
    noindex: /<meta[^>]+name=["']robots["'][^>]+content=["'][^"']*noindex/i.test(body),
  };
  let seoScore = 0;
  if (seo.title && seo.title_length >= 10 && seo.title_length <= 70) seoScore += 25; else if (seo.title) seoScore += 12;
  if (seo.meta_description && seo.meta_description_length >= 50 && seo.meta_description_length <= 170) seoScore += 25; else if (seo.meta_description) seoScore += 12;
  if (seo.canonical) seoScore += 20;
  if (seo.h1_count === 1) seoScore += 15;
  if (seo.viewport) seoScore += 10;
  if (seo.lang) seoScore += 5;
  if (seo.noindex) seoScore = Math.max(0, seoScore - 30);

  const probe = async (path) => {
    try {
      const r = await fetchChecked(new URL(path, finalUrl), { method: "GET", timeoutMs: 6000, maxBytes: 65536 });
      return { exists: r.res.status >= 200 && r.res.status < 300, status: r.res.status };
    } catch { return { exists: false, status: null }; }
  };
  const [robots, sitemap] = await Promise.all([probe("/robots.txt"), probe("/sitemap.xml")]);

  return { ok: true, result: {
    url: url.toString(), final_url: finalUrl.toString(),
    online: res.status < 500, status: res.status, response_ms: ms,
    https: finalUrl.protocol === "https:",
    content_type: res.headers.get("content-type"),
    security_headers: headers, security_score: headerScore,
    robots_txt: robots, sitemap_xml: sitemap,
    seo, seo_score: seoScore,
    checked_at: new Date().toISOString(),
  }};
}

// --- Telegram (per-request credentials only, never stored/logged) ----------
async function sendTelegram(token, chatId, text) {
  if (typeof token !== "string" || !/^\d{5,}:[A-Za-z0-9_-]{20,}$/.test(token)) return { error: "invalid_bot_token" };
  if (!/^-?\d{1,20}$/.test(String(chatId ?? ""))) return { error: "invalid_chat_id" };
  if (typeof text !== "string" || !text.trim() || text.length > 4000) return { error: "invalid_message" };
  try {
    const res = await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ chat_id: String(chatId), text, disable_web_page_preview: true }),
      signal: AbortSignal.timeout(10000),
    });
    const data = await res.json().catch(() => ({}));
    return data.ok ? { sent: true } : { error: "telegram_rejected", status: res.status };
  } catch { return { error: "telegram_unreachable" }; }
}

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: {
        ...cors(request),
        "access-control-allow-methods": "GET,POST,OPTIONS",
        "access-control-allow-headers": "content-type",
        "access-control-max-age": "86400",
      }});
    }
    if (url.pathname === "/assets/icon.webp" || url.pathname === "/favicon.ico" || url.pathname === "/assets/accounting-icon.webp") {
      if (request.method !== "GET" && request.method !== "HEAD") return json(request, { error: "method_not_allowed" }, 405);
      return iconResponse(request, url.pathname === "/assets/accounting-icon.webp" ? ACCOUNTING_ICON_WEBP_BASE64 : ICON_WEBP_BASE64);
    }
    if (url.pathname === "/" || url.pathname === "/health") {
      return json(request, { service: "Sh.M SitePulse API", version: VERSION, status: "ok",
        storage: "none", privacy: "stateless; URLs and credentials are never stored or logged",
        endpoints: ["GET /health", "GET /assets/icon.webp", "POST /v1/check", "POST /v1/alert/telegram", "POST /v1/check-and-alert"] });
    }
    if (request.method !== "POST") return json(request, { error: "method_not_allowed" }, 405);
    if ((request.headers.get("content-length") || 0) > 16384) return json(request, { error: "body_too_large" }, 413);
    let body;
    try { body = await request.json(); } catch { return json(request, { error: "invalid_json" }, 400); }

    if (url.pathname === "/v1/check") {
      if (!(await rateLimit(request, 30))) return json(request, { error: "rate_limited" }, 429);
      const out = await checkSite(body?.url);
      return out.error ? json(request, { error: out.error }, out.status) : json(request, out.result);
    }
    if (url.pathname === "/v1/alert/telegram") {
      if (!(await rateLimit(request, 5))) return json(request, { error: "rate_limited" }, 429);
      const out = await sendTelegram(body?.bot_token, body?.chat_id, body?.message);
      return json(request, out, out.error ? 400 : 200);
    }
    if (url.pathname === "/v1/check-and-alert") {
      if (!(await rateLimit(request, 10))) return json(request, { error: "rate_limited" }, 429);
      const out = await checkSite(body?.url);
      if (out.error) return json(request, { error: out.error }, out.status);
      const r = out.result;
      const down = !r.online || r.status >= 400;
      let alert = { sent: false, reason: down ? null : "site_up" };
      if (down || body?.only_on_down === false) {
        const text = down
          ? `🔴 Sh.M SitePulse: ${r.url} is down (status ${r.status ?? r.error ?? "unreachable"})`
          : `🟢 Sh.M SitePulse: ${r.url} is up (HTTP ${r.status}, ${r.response_ms} ms)`;
        alert = await sendTelegram(body?.telegram?.bot_token, body?.telegram?.chat_id, text);
      }
      return json(request, { ...r, alert });
    }
    return json(request, { error: "not_found" }, 404);
  },
};
