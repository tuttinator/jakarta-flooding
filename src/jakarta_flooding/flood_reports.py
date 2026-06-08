"""PetaBencana flood-report archive fetcher.

Walks the archive month-by-month (year windows return errors from the API),
de-duplicates, and produces three derived outputs:

  - daily aggregate counts (sparkline data)
  - monthly chunks of full report points (dots on the map)
  - auto-detected peak events (callout labels above the sparkline)
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from pathlib import Path

from .download import cached_get_json

PETABENCANA_ARCHIVE = "https://data.petabencana.id/reports/archive"

# Earliest reasonable start. PetaBencana adoption began mid-2016; 2015 returns 0
# and 2016 returns 2, so a 2016-01-01 floor lets us include the few outliers
# without spamming the API for empty months.
ARCHIVE_START = date(2016, 1, 1)

# Hand-curated event labels — merged onto auto-detected peaks so the famous ones
# get human-readable names instead of just a date. Keyed by approximate date.
CURATED_LABELS: dict[str, str] = {
    "2017-02-20": "Feb 2017 wet-season peak",
    "2020-01-01": "Jan 2020 New Year flood",
    "2020-02-25": "Feb 2020 mid-season",
    "2021-02-20": "Feb 2021 BKB overflow",
    "2024-03-09": "Mar 2024 late-season",
}


def fetch_month(year: int, month: int, cache_dir: Path) -> list[dict]:
    """Fetch one calendar month of reports. Returns trimmed GeoJSON features."""
    last_day = calendar.monthrange(year, month)[1]
    params = {
        "start": f"{year:04d}-{month:02d}-01T00:00:00+07:00",
        "end": f"{year:04d}-{month:02d}-{last_day:02d}T23:59:59+07:00",
        "geoformat": "geojson",
        "admin": "ID-JK",
    }
    payload = cached_get_json(PETABENCANA_ARCHIVE, cache_dir, params=params, timeout=180)
    result = payload.get("result") or payload
    if not isinstance(result, dict):
        return []
    raw = result.get("features", [])
    out: list[dict] = []
    for f in raw:
        props = f.get("properties") or {}
        if props.get("disaster_type") != "flood":
            continue
        geom = f.get("geometry")
        if not geom or geom.get("type") != "Point":
            continue
        coords = geom["coordinates"]
        coords = [round(coords[0], 4), round(coords[1], 4)]
        out.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": coords},
                "properties": {
                    "t": props.get("created_at"),
                    "src": props.get("source"),
                    "title": _clip(props.get("title"), 90),
                    "img": props.get("image_url"),
                    "url": props.get("url"),
                },
            }
        )
    return out


def iter_months(start: date, end: date) -> Iterable[tuple[int, int]]:
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        yield y, m
        m += 1
        if m == 13:
            y += 1
            m = 1


def daily_counts(features: list[dict]) -> dict[str, int]:
    """Bucket features by day-of-creation."""
    counts: dict[str, int] = defaultdict(int)
    for f in features:
        t = f["properties"].get("t")
        if not t:
            continue
        # ISO timestamp like "2020-01-05T06:38:46.000Z" → "2020-01-05"
        counts[t[:10]] += 1
    return dict(sorted(counts.items()))


def detect_peaks(
    counts: dict[str, int],
    min_count: int = 50,
    cluster_days: int = 4,
) -> list[dict]:
    """Find days whose count exceeds min_count; cluster nearby peaks into events.

    A peak event keeps the highest single-day count, but spans the contiguous
    window of days >= min_count/3 around it.
    """
    if not counts:
        return []
    items = sorted(counts.items())
    above = [(d, c) for d, c in items if c >= min_count]
    if not above:
        return []

    events: list[dict] = []
    current: list[tuple[str, int]] | None = None
    for d, c in above:
        d_obj = date.fromisoformat(d)
        if current is None:
            current = [(d, c)]
            continue
        last_d_obj = date.fromisoformat(current[-1][0])
        if (d_obj - last_d_obj).days <= cluster_days:
            current.append((d, c))
        else:
            events.append(_to_event(current, counts, min_count))
            current = [(d, c)]
    if current:
        events.append(_to_event(current, counts, min_count))

    # Sort by peak-day count desc, then by date.
    events.sort(key=lambda e: (-e["peak_count"], e["peak_date"]))
    return events


def _to_event(cluster: list[tuple[str, int]], all_counts: dict[str, int], min_count: int) -> dict:
    """Build a peak event from a clustered run of high-count days."""
    cluster.sort(key=lambda x: -x[1])
    peak_date, peak_count = cluster[0]
    # Expand window outward while neighbouring days still have ≥ min/3 reports.
    floor = max(5, min_count // 3)
    peak_obj = date.fromisoformat(peak_date)
    start_obj = peak_obj
    end_obj = peak_obj
    while True:
        prev = (start_obj - timedelta(days=1)).isoformat()
        if all_counts.get(prev, 0) >= floor:
            start_obj -= timedelta(days=1)
        else:
            break
    while True:
        nxt = (end_obj + timedelta(days=1)).isoformat()
        if all_counts.get(nxt, 0) >= floor:
            end_obj += timedelta(days=1)
        else:
            break
    total = sum(
        all_counts.get((start_obj + timedelta(days=i)).isoformat(), 0)
        for i in range((end_obj - start_obj).days + 1)
    )
    label = CURATED_LABELS.get(peak_date) or _auto_label(peak_obj)
    return {
        "peak_date": peak_date,
        "peak_count": peak_count,
        "start": start_obj.isoformat(),
        "end": end_obj.isoformat(),
        "total_count": total,
        "label": label,
    }


def _auto_label(d: date) -> str:
    months = [
        "",
        "Jan",
        "Feb",
        "Mar",
        "Apr",
        "May",
        "Jun",
        "Jul",
        "Aug",
        "Sep",
        "Oct",
        "Nov",
        "Dec",
    ]
    return f"{months[d.month]} {d.year}"


def _clip(s: str | None, n: int) -> str | None:
    if not s:
        return None
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def today() -> date:
    return datetime.now().date()
