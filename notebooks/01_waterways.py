"""Fetch DKI Jakarta waterways from OSM Overpass; classify and export GeoJSON."""

import marimo

__generated_with = "0.10.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import sys
    from collections import Counter
    from datetime import date
    from pathlib import Path

    REPO = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(REPO / "src"))

    from jakarta_flooding.export import write_feature_collection
    from jakarta_flooding.geometries import DKI_BBOX
    from jakarta_flooding.waterways import fetch_waterways

    return REPO, Counter, DKI_BBOX, date, fetch_waterways, write_feature_collection


@app.cell
def _(REPO, Counter, DKI_BBOX, date, fetch_waterways, write_feature_collection):
    RAW = REPO / "data" / "raw" / "overpass"
    PROCESSED = REPO / "data" / "processed"

    features = fetch_waterways(RAW)

    classes = Counter(f["properties"]["class"] for f in features)
    print(f"Got {len(features)} waterway features:")
    for k, n in classes.most_common():
        print(f"  {k:8s}  {n}")

    out = write_feature_collection(
        PROCESSED / "waterways.json",
        features,
        meta={
            "source": "OpenStreetMap via Overpass API",
            "extracted_at": date.today().isoformat(),
            "bbox": list(DKI_BBOX),
            "class_counts": dict(classes),
            "attribution": "© OpenStreetMap contributors (ODbL)",
        },
    )
    print(f"Wrote {out} ({out.stat().st_size // 1024} KB)")
    return out


if __name__ == "__main__":
    app.run()
