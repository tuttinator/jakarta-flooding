"""DKI Jakarta admin boundaries (GADM) + bounding boxes."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import geopandas as gpd
import requests

GADM_IDN_3_URL = "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_IDN_3.json.zip"

# Tight DKI Jakarta bbox — Overpass queries.
DKI_BBOX = (106.65, -6.40, 107.00, -6.05)
# Slightly wider viewport for the rendered map (includes coast + a touch of Bekasi/Tangerang edge).
MAP_BBOX = (106.62, -6.42, 107.04, -6.05)


def download_gadm_idn_3(cache_dir: Path) -> gpd.GeoDataFrame:
    """Download GADM Indonesia level-3 (kecamatan) and return a GeoDataFrame. Cached."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    json_path = cache_dir / "gadm41_IDN_3.json"
    if not json_path.exists():
        print(f"Downloading {GADM_IDN_3_URL} (~6 MB) …")
        r = requests.get(GADM_IDN_3_URL, timeout=180)
        r.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            target = next((m for m in z.namelist() if m.endswith(".json")), None)
            if target is None:
                raise RuntimeError(f"GADM ZIP has no JSON: {z.namelist()}")
            json_path.write_bytes(z.read(target))
    return gpd.read_file(json_path)


def dki_jakarta(cache_dir: Path) -> gpd.GeoDataFrame:
    """Return GADM level-3 polygons filtered to DKI Jakarta province (drops Kepulauan Seribu)."""
    gdf = download_gadm_idn_3(cache_dir)
    candidates = ("JakartaRaya", "Jakarta Raya", "Jakarta", "DKI Jakarta")
    mask = gdf["NAME_1"].isin(candidates)
    if mask.sum() == 0:
        raise RuntimeError("Couldn't find DKI Jakarta in GADM. Columns: " + ", ".join(gdf.columns))
    sub = gdf.loc[mask].copy()
    # Drop the offshore archipelago — it drags fitSize hundreds of km north.
    sub = sub[~sub["NAME_2"].str.contains("Seribu", case=False, na=False)]
    return sub.reset_index(drop=True)


def dki_outline(cache_dir: Path) -> gpd.GeoDataFrame:
    """Single-polygon DKI Jakarta outline (dissolved from level-3)."""
    sub = dki_jakarta(cache_dir)
    dissolved = sub.dissolve()
    return gpd.GeoDataFrame(
        {"name": ["DKI Jakarta"]},
        geometry=[dissolved.geometry.iloc[0]],
        crs=sub.crs,
    )
