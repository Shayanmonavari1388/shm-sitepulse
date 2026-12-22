"""SSL/TLS certificate check (stdlib ssl)."""

from __future__ import annotations

import base64
import os
import socket
import ssl
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlparse


@dataclass
class SslResult:
    host: str
    ok: bool = False
    days_left: int | None = None
    expires_at: str | None = None
    issuer: str | None = None
    tls_version: str | None = None
    san_count: int = 0
    error: str | None = None


def parse_cert_date(value: str) -> datetime:
    """Parse OpenSSL date like 'Feb 23 12:00:00 2027 GMT'."""
    return datetime.strptime(value, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)


def _issuer_name(cert: dict) -> str | None:
    for rdn in cert.get("issuer", ()):  # tuple of ((key, value), ...)
        for key, value in rdn:
            if key in ("organizationName", "commonName"):
                return value
    return None


def _connect(host: str, port: int, timeout: float) -> socket.socket:
    """Direct connection, or HTTP CONNECT tunnel when HTTPS_PROXY is set."""
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if not proxy:
        return socket.create_connection((host, port), timeout=timeout)
    parsed = urlparse(proxy)
    sock = socket.create_connection((parsed.hostname, parsed.port or 3128), timeout=timeout)
    lines = [f"CONNECT {host}:{port} HTTP/1.1", f"Host: {host}:{port}"]
    if parsed.username:
        token = base64.b64encode(
            f"{parsed.username}:{parsed.password or ''}".encode()
        ).decode()
        lines.append(f"Proxy-Authorization: Basic {token}")
    sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
    response = b""
    while b"\r\n\r\n" not in response:
        chunk = sock.recv(4096)
        if not chunk:
            break
        response += chunk
    if b" 200 " not in response.split(b"\r\n", 1)[0]:
        sock.close()
        raise ConnectionError(f"proxy CONNECT failed: {response[:120]!r}")
    return sock


def check_ssl(url: str, timeout: float = 20.0) -> SslResult:
    if "://" not in url:
        url = "https://" + url
    parsed = urlparse(url)
    host = parsed.hostname or ""
    result = SslResult(host=host)
    if parsed.scheme != "https":
        result.error = "not-https"
        return result
    port = parsed.port or 443
    context = ssl.create_default_context()
    try:
        with _connect(host, port, timeout) as sock:
            with context.wrap_socket(sock, server_hostname=host) as tls:
                cert = tls.getpeercert()
                result.tls_version = tls.version()
        expires = parse_cert_date(cert["notAfter"])
        result.expires_at = expires.date().isoformat()
        result.days_left = (expires - datetime.now(timezone.utc)).days
        result.issuer = _issuer_name(cert)
        result.san_count = len(cert.get("subjectAltName", ()))
        result.ok = result.days_left is not None and result.days_left > 0
    except Exception as exc:
        result.error = f"{type(exc).__name__}: {exc}"
    return result
