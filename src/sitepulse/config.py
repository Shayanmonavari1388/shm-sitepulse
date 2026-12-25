"""Multi-site config loading: JSON, TOML or plain text.

Supported formats
-----------------
JSON (``sites.json``)::

    {"sites": ["https://example.com",
               {"name": "فروشگاه", "url": "https://shop.example.com"}]}

A bare JSON list of the same entries works too.

TOML (``sites.toml``)::

    sites = ["https://example.com"]

    [[sites]]
    name = "فروشگاه"
    url = "https://shop.example.com"

Text (``sites.txt``): one URL per line, ``#`` starts a comment, and an
optional ``name = url`` form gives the site a display name.
"""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


@dataclass(frozen=True)
class SiteConfig:
    url: str
    name: str = ""

    @property
    def label(self) -> str:
        return self.name or urlparse(self.url).netloc or self.url


def normalize_url(url: str) -> str:
    url = url.strip()
    if "://" not in url:
        url = "https://" + url
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"invalid site URL: {url!r}")
    return url


def _entry_to_site(entry: object) -> SiteConfig:
    if isinstance(entry, str):
        return SiteConfig(url=normalize_url(entry))
    if isinstance(entry, dict):
        url = entry.get("url")
        if not isinstance(url, str) or not url.strip():
            raise ValueError(f"site entry is missing a 'url': {entry!r}")
        name = entry.get("name", "")
        if not isinstance(name, str):
            raise ValueError(f"site 'name' must be a string: {entry!r}")
        return SiteConfig(url=normalize_url(url), name=name.strip())
    raise ValueError(f"unsupported site entry: {entry!r}")


def _sites_from_data(data: object) -> list[SiteConfig]:
    if isinstance(data, dict):
        data = data.get("sites")
    if not isinstance(data, list):
        raise ValueError("config must contain a 'sites' list")
    return [_entry_to_site(entry) for entry in data]


def _sites_from_text(text: str) -> list[SiteConfig]:
    sites: list[SiteConfig] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line and "://" not in line.split("=", 1)[0]:
            name, _, url = line.partition("=")
            sites.append(SiteConfig(url=normalize_url(url), name=name.strip()))
        else:
            sites.append(SiteConfig(url=normalize_url(line)))
    return sites


def load_config(path: str | Path) -> list[SiteConfig]:
    """Load and validate the site list from a config file.

    Duplicate URLs are dropped (first occurrence wins). Raises
    ``ValueError`` with a readable message on any problem, and
    ``FileNotFoundError`` when the file does not exist.
    """
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON in {path}: {exc}") from exc
        sites = _sites_from_data(data)
    elif suffix == ".toml":
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise ValueError(f"invalid TOML in {path}: {exc}") from exc
        sites = _sites_from_data(data)
    elif suffix in (".txt", ".list", ""):
        sites = _sites_from_text(path.read_text(encoding="utf-8"))
    else:
        raise ValueError(
            f"unsupported config extension {suffix!r} (use .json, .toml or .txt)"
        )

    seen: set[str] = set()
    unique: list[SiteConfig] = []
    for site in sites:
        if site.url not in seen:
            seen.add(site.url)
            unique.append(site)
    if not unique:
        raise ValueError(f"no sites found in {path}")
    return unique
