"""JSON writers — single source of truth for the FeatureCollection shape the web vis consumes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def write_feature_collection(
    path: str | Path,
    features: list[dict],
    *,
    meta: dict[str, Any],
) -> Path:
    """Write a GeoJSON FeatureCollection with an extra top-level `meta` object.

    The `meta` field is non-standard GeoJSON but ignored by D3/d3-geo; it lets the web
    vis show source attribution without a second fetch.
    """
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "meta": meta,
        "type": "FeatureCollection",
        "features": features,
    }
    p.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
    return p


def write_json(path: str | Path, payload: Any) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
    return p
