"""HTTP helpers with on-disk caching keyed by URL."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import requests

OVERPASS_URLS = (
    os.environ.get("OVERPASS_URL", "").strip() or None,
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)


def _slug(url: str) -> str:
    return hashlib.sha1(url.encode()).hexdigest()[:12]


def cached_get_json(
    url: str, cache_dir: Path, *, params: dict | None = None, timeout: int = 120
) -> dict:
    """GET a URL and parse JSON; cache by URL hash so repeat runs are instant."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    full = url + ("?" + "&".join(f"{k}={v}" for k, v in (params or {}).items()) if params else "")
    cache_file = cache_dir / f"{_slug(full)}.json"
    if cache_file.exists() and cache_file.stat().st_size > 0:
        return json.loads(cache_file.read_text())
    print(f"  GET {url}" + (f" {params}" if params else ""))
    r = requests.get(url, params=params, timeout=timeout)
    r.raise_for_status()
    payload = r.json()
    cache_file.write_text(json.dumps(payload))
    return payload


def overpass_query(query: str, cache_dir: Path, *, timeout: int = 240) -> dict:
    """Run an Overpass QL query, trying mirrors in order. Cached by query hash."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"overpass_{_slug(query)}.json"
    if cache_file.exists() and cache_file.stat().st_size > 0:
        return json.loads(cache_file.read_text())

    last_err: Exception | None = None
    for url in OVERPASS_URLS:
        if not url:
            continue
        print(f"  Overpass POST {url} …")
        try:
            r = requests.post(url, data={"data": query}, timeout=timeout)
            r.raise_for_status()
            payload = r.json()
            cache_file.write_text(json.dumps(payload))
            return payload
        except (requests.RequestException, ValueError) as e:
            print(f"    failed: {e}")
            last_err = e
            continue
    raise RuntimeError(f"All Overpass mirrors failed; last error: {last_err}")
