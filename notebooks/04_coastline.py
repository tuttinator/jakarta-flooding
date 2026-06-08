"""Fetch Jakarta Bay coastline from OSM; build sea/bay polygon."""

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

    from jakarta_flooding.coastline import COAST_BBOX, bay_polygon, fetch_coastline_features
    from jakarta_flooding.export import write_feature_collection

    return COAST_BBOX, REPO, bay_polygon, date, fetch_coastline_features, write_feature_collection


@app.cell
def _(COAST_BBOX, REPO, bay_polygon, date, fetch_coastline_features, write_feature_collection):
    OSM = REPO / "data" / "raw" / "overpass"
    PROCESSED = REPO / "data" / "processed"

    coast = fetch_coastline_features(OSM)
    print(f"  {len(coast)} coastline segments")

    bay = bay_polygon(coast)
    features = [
        *[{"type": "Feature", "properties": {"kind": "coastline"}, "geometry": f["geometry"]} for f in coast],
        {"type": "Feature", "properties": {"kind": "bay"}, "geometry": bay},
    ]

    out = write_feature_collection(
        PROCESSED / "coastline.json",
        features,
        meta={
            "source": "OpenStreetMap via Overpass (natural=coastline)",
            "extracted_at": date.today().isoformat(),
            "bbox": list(COAST_BBOX),
            "attribution": "© OpenStreetMap contributors (ODbL)",
        },
    )
    print(f"Wrote {out} ({out.stat().st_size // 1024} KB)")
    return out


if __name__ == "__main__":
    app.run()
