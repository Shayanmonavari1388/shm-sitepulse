"""DNS resolution check: which addresses a hostname resolves to, how
long resolution took, and whether an expected address is present.

Useful after a hosting/CDN migration (is the domain pointing at the new
server yet?) and as a first diagnostic when a site looks down: if DNS
does not resolve, HTTP checks never even start.
"""

from __future__ import annotations

import ipaddress
import socket
import time
from dataclasses import dataclass, field
from urllib.parse import urlparse


@dataclass
class DnsResult:
    host: str
    ok: bool = False
    addresses: list[str] = field(default_factory=list)
    ipv4: list[str] = field(default_factory=list)
    ipv6: list[str] = field(default_factory=list)
    resolve_ms: float | None = None
    expected_ip: str | None = None
    expected_present: bool | None = None
    error: str | None = None


def extract_host(value: str) -> str:
    """Accept a bare hostname, host:port, or a full URL; return the host."""
    value = value.strip()
    if "://" in value:
        host = urlparse(value).hostname
        if not host:
            raise ValueError(f"could not parse host from {value!r}")
        return host
    # Drop any path, then a :port suffix (but keep bare IPv6 literals).
    value = value.split("/", 1)[0]
    if value.startswith("[") and "]" in value:
        return value[1:value.index("]")]
    try:
        ipaddress.ip_address(value)
        return value  # IP literal, possibly IPv6 with colons
    except ValueError:
        pass
    if value.count(":") == 1:
        value = value.split(":", 1)[0]
    if not value:
        raise ValueError("empty host")
    return value


def _default_resolver(host: str) -> list[str]:
    infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    return [info[4][0] for info in infos]


def check_dns(value: str, expected_ip: str | None = None, resolver=None) -> DnsResult:
    """Resolve ``value`` (hostname or URL) and report its addresses.

    ``resolver`` is injectable for tests: a callable taking a host and
    returning a list of address strings (raising OSError on failure).
    """
    host = extract_host(value)
    result = DnsResult(host=host, expected_ip=expected_ip)
    if expected_ip is not None:
        # Normalize (e.g. IPv6 compression) so comparison is exact.
        result.expected_ip = str(ipaddress.ip_address(expected_ip))

    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        result.addresses = [str(literal)]
        result.resolve_ms = 0.0
    else:
        resolve = resolver or _default_resolver
        start = time.perf_counter()
        try:
            found = resolve(host)
        except OSError as exc:
            result.resolve_ms = round((time.perf_counter() - start) * 1000, 1)
            result.error = f"{type(exc).__name__}: {exc}"
            if result.expected_ip is not None:
                result.expected_present = False
            return result
        result.resolve_ms = round((time.perf_counter() - start) * 1000, 1)
        seen: list[str] = []
        for addr in found:
            try:
                normalized = str(ipaddress.ip_address(addr))
            except ValueError:
                continue
            if normalized not in seen:
                seen.append(normalized)
        result.addresses = seen

    result.ipv4 = [a for a in result.addresses if ipaddress.ip_address(a).version == 4]
    result.ipv6 = [a for a in result.addresses if ipaddress.ip_address(a).version == 6]
    if result.expected_ip is not None:
        result.expected_present = result.expected_ip in result.addresses
    result.ok = bool(result.addresses) and result.expected_present is not False
    if not result.addresses and result.error is None:
        result.error = "no addresses returned"
    return result
