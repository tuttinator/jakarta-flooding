"""Flood-control infrastructure: PetaBencana floodgates + pumps, OSM reservoirs."""

from __future__ import annotations

from pathlib import Path

from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.ops import unary_union
from shapely.validation import make_valid

from .download import cached_get_json, overpass_query
from .geometries import DKI_BBOX

PETABENCANA = "https://data.petabencana.id/infrastructure"
RESERVOIR_SIMPLIFY_DEG = 0.0001  # ~10 m


def _fetch_petabencana(kind: str, cache_dir: Path) -> list[dict]:
    """Fetch one of floodgates/pumps/waterways from PetaBencana as GeoJSON features."""
    url = f"{PETABENCANA}/{kind}"
    payload = cached_get_json(url, cache_dir, params={"admin": "ID-JK", "geoformat": "geojson"})
    # API wraps the FeatureCollection inside { statusCode, result }.
    result = payload.get("result") or payload
    if isinstance(result, dict) and result.get("type") == "FeatureCollection":
        return result.get("features", [])
    return []


def fetch_floodgates(cache_dir: Path) -> list[dict]:
    """Return PetaBencana floodgate features, re-tagged with kind=floodgate."""
    out: list[dict] = []
    for f in _fetch_petabencana("floodgates", cache_dir):
        props = dict(f.get("properties") or {})
        name = props.get("name") or props.get("gate_name") or props.get("nama")
        out.append(
            {
                "type": "Feature",
                "properties": {
                    "name": name,
                    "kind": "floodgate",
                    "raw_type": props.get("type") or props.get("kind"),
                },
                "geometry": f.get("geometry"),
            }
        )
    return [f for f in out if f.get("geometry")]


def fetch_pumps(cache_dir: Path) -> list[dict]:
    """Return PetaBencana pump features, re-tagged with kind=pump."""
    out: list[dict] = []
    for f in _fetch_petabencana("pumps", cache_dir):
        props = dict(f.get("properties") or {})
        name = props.get("name") or props.get("pump_name") or props.get("nama")
        out.append(
            {
                "type": "Feature",
                "properties": {
                    "name": name,
                    "kind": "pump",
                    "raw_type": props.get("type") or props.get("kind"),
                },
                "geometry": f.get("geometry"),
            }
        )
    return [f for f in out if f.get("geometry")]


def fetch_reservoirs(cache_dir: Path) -> list[dict]:
    """OSM water reservoirs (waduk/situ) inside DKI Jakarta as polygon features."""
    lon_min, lat_min, lon_max, lat_max = DKI_BBOX
    query = (
        "[out:json][timeout:120];"
        "("
        f'way["water"~"reservoir|lake|pond"]({lat_min},{lon_min},{lat_max},{lon_max});'
        f'way["landuse"="reservoir"]({lat_min},{lon_min},{lat_max},{lon_max});'
        f'relation["water"~"reservoir|lake|pond"]({lat_min},{lon_min},{lat_max},{lon_max});'
        ");"
        "out geom;"
    )
    raw = overpass_query(query, cache_dir)
    features: list[dict] = []
    for el in raw.get("elements", []):
        tags = el.get("tags", {})
        name = tags.get("name") or tags.get("name:id")
        geom = _overpass_to_polygon(el)
        if geom is None or geom.area < 1e-7:  # ~~1000 m² floor
            continue
        geom = geom.simplify(RESERVOIR_SIMPLIFY_DEG, preserve_topology=True)
        if geom.is_empty:
            continue
        features.append(
            {
                "type": "Feature",
                "properties": {
                    "name": name,
                    "kind": "reservoir",
                    "raw_type": tags.get("water") or tags.get("landuse"),
                },
                "geometry": mapping(geom),
            }
        )
    return features


def _overpass_to_polygon(el: dict) -> Polygon | MultiPolygon | None:
    """Convert an Overpass element (way or relation) to a shapely (Multi)Polygon."""
    if el.get("type") == "way" and "geometry" in el:
        coords = [(pt["lon"], pt["lat"]) for pt in el["geometry"]]
        if len(coords) < 4 or coords[0] != coords[-1]:
            if len(coords) >= 3:
                coords = [*coords, coords[0]]
            else:
                return None
        try:
            poly = Polygon(coords)
        except Exception:
            return None
        return _validify(poly)
    if el.get("type") == "relation" and "members" in el:
        rings: list[Polygon] = []
        for m in el["members"]:
            if m.get("type") != "way" or "geometry" not in m or m.get("role") not in {"outer", ""}:
                continue
            pts = [(p["lon"], p["lat"]) for p in m["geometry"]]
            if len(pts) < 3:
                continue
            if pts[0] != pts[-1]:
                pts = [*pts, pts[0]]
            try:
                poly = Polygon(pts)
            except Exception:
                continue
            valid = _validify(poly)
            if valid is not None and not valid.is_empty:
                rings.append(valid)
        if not rings:
            return None
        try:
            merged = unary_union(rings)
        except Exception:
            # Last resort: take the largest valid ring.
            rings.sort(key=lambda r: r.area, reverse=True)
            merged = rings[0]
        return merged if not merged.is_empty else None
    return None


def _validify(poly):
    if poly.is_valid:
        return poly
    try:
        fixed = make_valid(poly)
    except Exception:
        return None
    # make_valid can return GeometryCollections; keep only polygons.
    if fixed.geom_type == "GeometryCollection":
        polys = [g for g in fixed.geoms if g.geom_type in ("Polygon", "MultiPolygon")]
        if not polys:
            return None
        fixed = unary_union(polys)
    if fixed.geom_type not in ("Polygon", "MultiPolygon") or fixed.is_empty:
        return None
    return fixed


def merge_infrastructure_features(
    floodgates: list[dict], pumps: list[dict], reservoirs: list[dict]
) -> list[dict]:
    """Order: reservoirs (polygons) drawn first, then pumps, then floodgates on top."""
    return [*reservoirs, *pumps, *floodgates]


def clip_to_outline(features: list[dict], outline_geom) -> list[dict]:
    """Drop features whose geometry doesn't intersect the DKI outline."""
    kept: list[dict] = []
    for f in features:
        try:
            g = shape(f["geometry"])
        except Exception:
            continue
        if g.is_empty:
            continue
        if not g.intersects(outline_geom):
            continue
        kept.append(f)
    return kept
