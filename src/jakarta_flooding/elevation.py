"""Sea-level shading from Copernicus DEM GLO-30 (no auth)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.windows import from_bounds
from shapely.geometry import mapping, shape
from shapely.ops import unary_union
from shapely.validation import make_valid

# Single 1°×1° tile covers DKI Jakarta (lat -7..-6, lon 106..107).
COP_TILE_URL = (
    "/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/"
    "Copernicus_DSM_COG_10_S07_00_E106_00_DEM/"
    "Copernicus_DSM_COG_10_S07_00_E106_00_DEM.tif"
)

# Thresholds (metres). Values in the DEM are metres above EGM2008 mean sea level.
# Three nested bands — the editorial story is the gradient: most of Jakarta sits
# below 5m, the central/north sits below 2m, and the worst pockets below 1m.
ELEV_CLASSES: list[tuple[str, float]] = [
    ("le_1m", 1.0),
    ("le_2m", 2.0),
    ("le_5m", 5.0),
]

# Shapely simplification (degrees) ≈ ~200 m. Page zoom is ~city scale so we can
# afford very coarse polygons to keep the JSON tractable with three layers.
SIMPLIFY_DEG = 0.002
MIN_AREA_DEG2 = 5e-6  # drop islands < ~50 ha


def extract_sea_level_polygons(
    bbox: tuple[float, float, float, float],
) -> dict[str, dict]:
    """For each (label, threshold), return a GeoJSON geometry of land ≤ threshold m."""
    lon_min, lat_min, lon_max, lat_max = bbox
    with rasterio.open(COP_TILE_URL) as ds:
        window = from_bounds(lon_min, lat_min, lon_max, lat_max, ds.transform)
        data = ds.read(1, window=window).astype("float32")
        transform = ds.window_transform(window)
        nodata = ds.nodata if ds.nodata is not None else -32768
        valid_mask = data != nodata

    out: dict[str, dict] = {}
    for label, thresh in ELEV_CLASSES:
        mask = (data <= thresh) & valid_mask
        if not mask.any():
            out[label] = {"type": "Polygon", "coordinates": []}
            continue
        polys: list = []
        for geom, value in shapes(mask.astype("uint8"), mask=mask, transform=transform):
            if value != 1:
                continue
            poly = shape(geom)
            if poly.area < MIN_AREA_DEG2:
                continue
            poly = poly.simplify(SIMPLIFY_DEG, preserve_topology=True)
            if not poly.is_valid:
                poly = make_valid(poly)
            if poly.is_empty:
                continue
            polys.append(poly)
        if not polys:
            out[label] = {"type": "Polygon", "coordinates": []}
            continue
        merged = unary_union(polys)
        out[label] = mapping(merged)
    return out


def build_features(layers: dict[str, dict], outline_geom=None) -> list[dict]:
    """Wrap each elevation layer as a single GeoJSON Feature, clipped to outline if given."""
    features: list[dict] = []
    label_map = {"le_1m": "<= 1 m", "le_2m": "<= 2 m", "le_5m": "<= 5 m"}
    for label, geom_dict in layers.items():
        if not geom_dict.get("coordinates"):
            continue
        g = shape(geom_dict)
        if outline_geom is not None:
            try:
                g = g.intersection(outline_geom)
            except Exception:
                pass
            if g.is_empty:
                continue
        features.append(
            {
                "type": "Feature",
                "properties": {"class": label, "label": label_map[label]},
                "geometry": mapping(g),
            }
        )
    return features
