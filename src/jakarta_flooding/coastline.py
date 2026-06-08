"""Jakarta Bay coastline + sea polygon."""

from __future__ import annotations

from pathlib import Path

from shapely.geometry import LineString, MultiPolygon, Polygon, mapping, shape
from shapely.ops import linemerge, polygonize, unary_union

from .download import overpass_query

# Wider than DKI: includes the bay so we have something to fill blue.
COAST_BBOX = (106.50, -6.30, 107.10, -5.80)


def fetch_coastline_features(cache_dir: Path) -> list[dict]:
    """Return OSM natural=coastline lines clipped to the Jakarta Bay viewport."""
    lon_min, lat_min, lon_max, lat_max = COAST_BBOX
    query = (
        "[out:json][timeout:90];"
        f'way["natural"="coastline"]({lat_min},{lon_min},{lat_max},{lon_max});'
        "out geom;"
    )
    raw = overpass_query(query, cache_dir)
    features: list[dict] = []
    for el in raw.get("elements", []):
        if el.get("type") != "way" or "geometry" not in el:
            continue
        coords = [(pt["lon"], pt["lat"]) for pt in el["geometry"]]
        if len(coords) < 2:
            continue
        line = LineString(coords).simplify(0.0001, preserve_topology=False)
        if line.is_empty or len(list(line.coords)) < 2:
            continue
        features.append(
            {
                "type": "Feature",
                "properties": {},
                "geometry": mapping(line),
            }
        )
    return features


def bay_polygon(coast_features: list[dict]) -> dict:
    """Build a polygon for the sea/bay area inside the viewport.

    OSM coastline is the land/sea boundary, with sea on the right when you walk
    along it in OSM order. Polygonising the merged coastline + the viewport box
    gives two regions; we keep the one that is *not* land (i.e. doesn't contain
    a known on-land probe point).
    """
    from shapely.geometry import box

    lines = [shape(f["geometry"]) for f in coast_features]
    if not lines:
        return {"type": "Polygon", "coordinates": []}
    merged = linemerge(unary_union(lines))
    viewport = box(*COAST_BBOX)
    # Use the coast lines + viewport edges to polygonise.
    boundary_lines = list(merged.geoms) if merged.geom_type == "MultiLineString" else [merged]
    edges = unary_union([*boundary_lines, viewport.boundary])
    polygons = list(polygonize(edges))
    # Identify the sea polygon: the one that does NOT contain our land probe.
    land_probe = (106.83, -6.20)  # Central Jakarta — definitely land
    from shapely.geometry import Point

    sea_polys = [p for p in polygons if not p.contains(Point(*land_probe))]
    if not sea_polys:
        return {"type": "Polygon", "coordinates": []}
    sea = unary_union(sea_polys)
    if sea.geom_type == "Polygon":
        sea = MultiPolygon([sea])
    return mapping(sea)
