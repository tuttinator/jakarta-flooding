"""OSM waterway fetcher + classifier."""

from __future__ import annotations

from pathlib import Path

from shapely.geometry import LineString, mapping

from .download import overpass_query
from .geometries import DKI_BBOX

# Map OSM waterway=* tag values to four display classes.
WATERWAY_CLASS = {
    "river": "river",
    "canal": "canal",
    "drain": "drain",
    "ditch": "drain",
    "stream": "stream",
}

# Simplify tolerance in degrees ≈ ~15 m at Jakarta latitude. Keeps file size in check while
# preserving the visual shape of the rivers.
SIMPLIFY_DEG = 0.00015
MIN_POINTS = 3
# Skip very short segments (<~50 m) — usually OSM stub edits, not useful at our zoom.
MIN_LENGTH_DEG = 0.0005


def fetch_waterways(cache_dir: Path) -> list[dict]:
    """Pull Jakarta waterways from Overpass and return a list of GeoJSON features.

    Each feature has properties: name (optional), class (one of river/canal/drain/stream).
    """
    lon_min, lat_min, lon_max, lat_max = DKI_BBOX
    types = ",".join(WATERWAY_CLASS.keys())
    query = (
        "[out:json][timeout:120];"
        "("
        f'way["waterway"~"^({types.replace(",", "|")})$"]'
        f"({lat_min},{lon_min},{lat_max},{lon_max});"
        ");"
        "out geom;"
    )
    raw = overpass_query(query, cache_dir)

    features: list[dict] = []
    for el in raw.get("elements", []):
        if el.get("type") != "way" or "geometry" not in el:
            continue
        coords = [(pt["lon"], pt["lat"]) for pt in el["geometry"]]
        if len(coords) < MIN_POINTS:
            continue
        line = LineString(coords)
        if line.length < MIN_LENGTH_DEG:
            continue
        line = line.simplify(SIMPLIFY_DEG, preserve_topology=False)
        if line.is_empty or len(list(line.coords)) < 2:
            continue
        tags = el.get("tags", {})
        ww = tags.get("waterway", "")
        klass = WATERWAY_CLASS.get(ww)
        if klass is None:
            continue
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "name": tags.get("name"),
                    "class": klass,
                },
                "geometry": mapping(line),
            }
        )
    return features
