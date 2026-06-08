"""Sea-level shading: extract <=1m, <=2m, <=5m polygons from Copernicus DEM."""

import marimo

__generated_with = "0.10.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import sys
    from datetime import date
    from pathlib import Path

    REPO = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(REPO / "src"))

    from jakarta_flooding.coastline import COAST_BBOX
    from jakarta_flooding.elevation import build_features, extract_sea_level_polygons
    from jakarta_flooding.export import write_feature_collection
    from jakarta_flooding.geometries import dki_outline

    return (
        COAST_BBOX,
        REPO,
        build_features,
        date,
        dki_outline,
        extract_sea_level_polygons,
        write_feature_collection,
    )


@app.cell
def _(
    COAST_BBOX,
    REPO,
    build_features,
    date,
    dki_outline,
    extract_sea_level_polygons,
    write_feature_collection,
):
    GADM = REPO / "data" / "raw" / "gadm"
    PROCESSED = REPO / "data" / "processed"

    # Use a slightly tighter bbox than the coastline viewport to keep file size down.
    bbox = (COAST_BBOX[0], COAST_BBOX[1], COAST_BBOX[2], -6.05)
    print(f"Reading Copernicus GLO-30 window over {bbox}...")
    layers = extract_sea_level_polygons(bbox)
    for k, v in layers.items():
        n = len(v.get("coordinates", [])) if v.get("type") == "Polygon" else len(v.get("coordinates", []))
        print(f"  {k}: {v.get('type')} ({n} pieces)")

    # Clip to DKI Jakarta so we only colour the city, not Bekasi/Tangerang fringes.
    outline_geom = dki_outline(GADM).geometry.iloc[0]
    features = build_features(layers, outline_geom=outline_geom)
    print(f"Built {len(features)} elevation features")

    out = write_feature_collection(
        PROCESSED / "elevation.json",
        features,
        meta={
            "source": "Copernicus DEM GLO-30 (DSM)",
            "extracted_at": date.today().isoformat(),
            "bbox": list(bbox),
            "thresholds_m": [1.0, 2.0, 5.0],
            "attribution": "Contains modified Copernicus DEM data (2024)",
        },
    )
    print(f"Wrote {out} ({out.stat().st_size // 1024} KB)")
    return out


if __name__ == "__main__":
    app.run()
